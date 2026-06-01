"""
MedAgent Graph
Assembles the full LangGraph StateGraph with all nodes and edges.

Graph flow:
  START
    → safety_agent          (always first — emergency short-circuit)
    → rag_retrieve          (fetch evidence from FAISS + PubMed)
    → supervisor_classify   (intent + routing)
    → [conditional]
        emergency_exit      (if emergency detected)
        run_agents          (parallel: diagnosis + treatment + drug)
        supervisor_synthesize (if no agents needed)
    → supervisor_synthesize (final report)
  END
"""
import asyncio
import concurrent.futures
from langgraph.graph import StateGraph, END
from agents.state import MedAgentState
from agents.safety_agent import safety_agent
from agents.supervisor import supervisor_classify, supervisor_synthesize, route_after_classify
from agents.diagnosis_agent import diagnosis_agent
from agents.treatment_agent import treatment_agent
from agents.drug_agent import drug_agent
from rag.rag_router import rag_retrieve_node


def run_agents_node(state: MedAgentState) -> MedAgentState:
    """
    Fan-out node: runs requested specialist agents.
    Diagnosis and drug_check run in parallel threads;
    treatment runs after diagnosis (needs differential).
    """
    agents_to_run = state.get("agents_to_run", [])
    updated = state.copy()

    run_diagnosis = "diagnosis" in agents_to_run
    run_drug = "drug_check" in agents_to_run
    run_treatment = "treatment" in agents_to_run

    # Step 1: Run diagnosis and drug_check in parallel (independent)
    parallel_results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        futures = {}
        if run_diagnosis:
            futures["diagnosis"] = executor.submit(diagnosis_agent, updated)
        if run_drug:
            futures["drug_check"] = executor.submit(drug_agent, updated)

        for name, future in futures.items():
            try:
                result = future.result(timeout=60)
                parallel_results[name] = result
                print(f"[Graph] ✓ {name} agent done")
            except Exception as e:
                print(f"[Graph] ✗ {name} agent error: {e}")

    # Merge parallel results into state
    if "diagnosis" in parallel_results:
        updated = {**updated, "diagnosis_result": parallel_results["diagnosis"].get("diagnosis_result")}
    if "drug_check" in parallel_results:
        updated = {**updated, "drug_result": parallel_results["drug_check"].get("drug_result")}

    # Step 2: Treatment runs after diagnosis (uses differential)
    if run_treatment:
        try:
            result = treatment_agent(updated)
            updated = {**updated, "treatment_result": result.get("treatment_result")}
            print("[Graph] ✓ treatment agent done")
        except Exception as e:
            print(f"[Graph] ✗ treatment agent error: {e}")

    return updated


def emergency_exit_node(state: MedAgentState) -> MedAgentState:
    """Fast-path: skip all agents, emit emergency report directly."""
    sr = state.get("safety_result", {})
    flags = sr.get("red_flags_detected", [])
    flags_md = "\n".join(f"- {f}" for f in flags) if flags else "- Critical presentation detected"

    emergency_report = f"""# ⚠️ EMERGENCY — IMMEDIATE ACTION REQUIRED

**Triage Level**: {sr.get("triage_level", "EMERGENCY").upper()}

**Reason**: {sr.get("emergency_reason", "Critical red flags detected in patient presentation")}

## Red Flags Detected
{flags_md}

## Immediate Action Required
{sr.get("action_required", "Call emergency services (115/1122) immediately. Do not delay.")}

---

> ⚕️ **This patient requires immediate clinical attention.**
> Do not wait for further AI analysis — act now.

*AI-generated triage alert — not a substitute for clinical judgment.*
"""
    return {**state, "final_report": emergency_report}


def build_graph() -> StateGraph:
    """Build and compile the MedAgent LangGraph."""
    graph = StateGraph(MedAgentState)

    # Nodes
    graph.add_node("safety_agent", safety_agent)
    graph.add_node("rag_retrieve", rag_retrieve_node)
    graph.add_node("supervisor_classify", supervisor_classify)
    graph.add_node("run_agents", run_agents_node)
    graph.add_node("supervisor_synthesize", supervisor_synthesize)
    graph.add_node("emergency_exit", emergency_exit_node)

    # Edges
    graph.set_entry_point("safety_agent")
    graph.add_edge("safety_agent", "rag_retrieve")
    graph.add_edge("rag_retrieve", "supervisor_classify")

    graph.add_conditional_edges(
        "supervisor_classify",
        route_after_classify,
        {
            "emergency_exit": "emergency_exit",
            "run_agents": "run_agents",
            "synthesize": "supervisor_synthesize",
        },
    )

    graph.add_edge("run_agents", "supervisor_synthesize")
    graph.add_edge("supervisor_synthesize", END)
    graph.add_edge("emergency_exit", END)

    return graph.compile()


# Compiled once at import time
medagent_graph = build_graph()


def run_medagent(
    user_query: str,
    patient_data: dict,
    session_id: str = "default",
) -> dict:
    """
    Main entry point for running the full MedAgent pipeline.

    Args:
        user_query:    The clinician's question or patient presentation text
        patient_data:  Dict matching PatientContext schema
        session_id:    Session ID for multi-turn / audit tracking

    Returns:
        Final state dict with final_report, all agent results, and citations
    """
    initial_state: MedAgentState = {
        "messages": [],
        "user_query": user_query,
        "session_id": session_id,
        "patient": {
            "age": patient_data.get("age"),
            "sex": patient_data.get("sex"),
            "symptoms": patient_data.get("symptoms", []),
            "symptom_duration": patient_data.get("symptom_duration"),
            "current_medications": patient_data.get("current_medications", []),
            "allergies": patient_data.get("allergies", []),
            "medical_history": patient_data.get("medical_history", []),
            "vital_signs": patient_data.get("vital_signs", {}),
        },
        "intent": "",
        "agents_to_run": [],
        "diagnosis_result": None,
        "treatment_result": None,
        "drug_result": None,
        "safety_result": None,
        "retrieved_chunks": [],
        "final_report": None,
        "all_citations": [],
        "iteration_count": 0,
        "error": None,
    }

    return medagent_graph.invoke(initial_state)
