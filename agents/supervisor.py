"""
Supervisor Agent
Classifies intent, routes to specialist agents, and synthesizes final output.
"""
import json
from langchain_core.messages import HumanMessage, SystemMessage
from agents.state import MedAgentState
from utils.config import get_settings
from utils.llm import get_llm

settings = get_settings()
llm = get_llm()

INTENT_SYSTEM = """You are the supervisor of a clinical decision support system.
Analyze the user query and patient context, then return a JSON object with:
{
  "intent": "diagnosis" | "treatment" | "drug_check" | "general" | "multi",
  "agents_to_run": ["diagnosis", "treatment", "drug_check"],  // subset needed
  "reasoning": "brief explanation"
}

Rules:
- Always include "drug_check" if current_medications is non-empty.
- "multi" intent = run all agents.
- Safety agent ALWAYS runs regardless of intent (handled separately).
- Return ONLY valid JSON, no preamble.
"""

SYNTHESIS_SYSTEM = """You are a senior clinical decision support AI.
Synthesize the outputs from specialist agents into a clear, structured clinical report.

Format the report with these sections (use markdown):
## Clinical Assessment
## Differential Diagnoses  
## Recommended Treatment Plan
## Drug Interaction Summary
## Safety Flags & Triage
## References

Rules:
- Always add a disclaimer: "This is AI-generated decision support, not a substitute for clinical judgment."
- Use evidence levels: [A] RCT, [B] observational, [C] expert opinion, [D] case report
- Highlight urgent findings with ⚠️
- Keep language clinical but readable.
"""


def supervisor_classify(state: MedAgentState) -> MedAgentState:
    """Classify intent and decide which agents to invoke."""
    patient = state["patient"]
    query = state["user_query"]

    patient_summary = f"""
Patient: {patient.get('age', 'unknown')} y/o {patient.get('sex', 'unknown')}
Symptoms: {', '.join(patient.get('symptoms', []))}
Duration: {patient.get('symptom_duration', 'not specified')}
Medications: {', '.join(patient.get('current_medications', []))}
Allergies: {', '.join(patient.get('allergies', []))}
History: {', '.join(patient.get('medical_history', []))}
Query: {query}
"""

    response = llm.invoke([
        SystemMessage(content=INTENT_SYSTEM),
        HumanMessage(content=patient_summary),
    ])

    try:
        # Groq/Llama sometimes wraps JSON in markdown or adds extra text
        import re as _re
        raw = response.content.strip()
        # Extract JSON object from response
        match = _re.search(r'\{.*\}', raw, _re.DOTALL)
        if match:
            result = json.loads(match.group())
        else:
            result = json.loads(raw)
        agents = result.get("agents_to_run", ["diagnosis", "treatment"])
        if not agents:
            agents = ["diagnosis", "treatment"]
        # Always add drug_check if medications present
        if patient.get("current_medications") and "drug_check" not in agents:
            agents.append("drug_check")
        # Always run at least diagnosis + treatment
        if "diagnosis" not in agents:
            agents.append("diagnosis")
        if "treatment" not in agents:
            agents.append("treatment")
        return {
            **state,
            "intent": result.get("intent", "multi"),
            "agents_to_run": agents,
        }
    except (json.JSONDecodeError, Exception) as e:
        print(f"[Supervisor] JSON parse failed: {e} — defaulting to all agents")
        return {
            **state,
            "intent": "multi",
            "agents_to_run": ["diagnosis", "treatment", "drug_check"],
        }


def supervisor_synthesize(state: MedAgentState) -> MedAgentState:
    """Synthesize all agent outputs into a final clinical report."""
    parts = [f"**User Query**: {state['user_query']}\n"]

    patient = state["patient"]
    parts.append(
        f"**Patient**: {patient.get('age', '?')}y {patient.get('sex', '?')} | "
        f"Symptoms: {', '.join(patient.get('symptoms', []))}\n"
    )

    if state.get("safety_result"):
        sr = state["safety_result"]
        if sr.get("is_emergency"):
            parts.append(f"⚠️ **EMERGENCY DETECTED**: {sr.get('emergency_reason')}\n")
        parts.append(f"**Triage**: {sr.get('triage_level', 'routine').upper()}\n")

    if state.get("diagnosis_result"):
        dr = state["diagnosis_result"]
        parts.append("\n**Diagnosis agent output**:")
        for d in dr.get("differentials", []):
            parts.append(
                f"- {d.get('condition')} [{d.get('icd10', '?')}] "
                f"— {d.get('probability', '?')} probability\n  {d.get('reasoning', '')}"
            )

    if state.get("treatment_result"):
        tr = state["treatment_result"]
        parts.append(f"\n**Treatment agent output** for: {tr.get('primary_condition')}")
        for step in tr.get("treatment_steps", []):
            parts.append(f"- {step.get('step')} [{step.get('evidence_level', 'C')}]")

    if state.get("drug_result"):
        drug = state["drug_result"]
        interactions = drug.get("interactions_found", [])
        if interactions:
            parts.append(f"\n**Drug interactions found** ({len(interactions)}):")
            for ix in interactions:
                parts.append(
                    f"- {ix.get('drug_a')} ↔ {ix.get('drug_b')}: "
                    f"{ix.get('severity', '?').upper()} — {ix.get('description', '')}"
                )
        else:
            parts.append("\n**Drug interactions**: None detected.")

    # Deduplicate citations
    all_citations = []
    seen = set()
    for result_key in ["diagnosis_result", "treatment_result", "drug_result"]:
        result = state.get(result_key)
        if result and isinstance(result, dict):
            for c in result.get("citations", []):
                key = c.get("pmid") or c.get("title", "")
                if key and key not in seen:
                    seen.add(key)
                    all_citations.append(c)

    context_str = "\n".join(parts)
    citations_str = "\n".join(
        f"[{i+1}] {c.get('title')} — {c.get('source')} {c.get('url', '')}"
        for i, c in enumerate(all_citations)
    )
    if citations_str:
        context_str += f"\n\n**Retrieved evidence**:\n{citations_str}"

    response = llm.invoke([
        SystemMessage(content=SYNTHESIS_SYSTEM),
        HumanMessage(content=context_str),
    ])

    return {
        **state,
        "final_report": response.content,
        "all_citations": all_citations,
    }


def route_after_classify(state: MedAgentState) -> str:
    """LangGraph conditional edge: decides next node after supervisor_classify."""
    safety = state.get("safety_result")
    if safety and safety.get("is_emergency"):
        return "emergency_exit"
    # Always run agents — never skip to synthesize with empty results
    agents = state.get("agents_to_run", [])
    if not agents:
        # Force all agents if routing failed
        state["agents_to_run"] = ["diagnosis", "treatment", "drug_check"]
    return "run_agents"
