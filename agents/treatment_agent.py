"""
Treatment Agent
Generates evidence-based treatment protocols from clinical guidelines.
"""
import json
from langchain_core.messages import HumanMessage, SystemMessage
from agents.state import MedAgentState, TreatmentResult
from utils.config import get_settings
from utils.llm import get_llm

settings = get_settings()
llm = get_llm()

TREATMENT_SYSTEM = """You are a clinical pharmacotherapy and treatment planning AI.

Return ONLY valid JSON:
{
  "primary_condition": "Condition being treated",
  "treatment_steps": [
    {
      "step": "Action to take",
      "drug_class": "If applicable",
      "specific_agent": "e.g. Amoxicillin 500mg TID x 7 days",
      "rationale": "Why this step",
      "evidence_level": "A | B | C | D",
      "contraindications_to_check": ["allergy to penicillin", "renal dosing"]
    }
  ],
  "lifestyle_advice": ["List of non-pharmacological interventions"],
  "monitoring_parameters": ["What to monitor during treatment"],
  "follow_up": "When and why to follow up",
  "patient_education": ["Key points to tell the patient"],
  "citations": [
    {
      "source": "guideline | pubmed",
      "title": "Guideline/paper title",
      "url": null,
      "pmid": null,
      "snippet": "Relevant excerpt"
    }
  ]
}

Evidence levels: A=RCT meta-analysis, B=single RCT/observational, C=expert consensus, D=case report
Account for patient allergies and current medications in your recommendations.
Return ONLY JSON.
"""


def treatment_agent(state: MedAgentState) -> MedAgentState:
    """Generate treatment plan for the most likely diagnosis."""
    patient = state["patient"]
    dx = state.get("diagnosis_result", {})
    chunks = state.get("retrieved_chunks", [])

    # Get top differential for treatment targeting
    differentials = dx.get("differentials", [])
    primary_dx = differentials[0].get("condition", "unspecified condition") if differentials else "presenting condition"

    # Filter chunks relevant to treatment
    treatment_chunks = [c for c in chunks if "treatment" in c.get("text", "").lower() or "therapy" in c.get("text", "").lower()]
    all_chunks = treatment_chunks or chunks

    evidence = "\n\n".join(
        f"[{c.get('source', 'guideline')}]: {c.get('text', '')}"
        for c in all_chunks[:5]
    )

    prompt = f"""
PRIMARY DIAGNOSIS TO TREAT: {primary_dx}

PATIENT:
Age: {patient.get('age', 'unknown')}, Sex: {patient.get('sex', 'unknown')}
Known allergies: {', '.join(patient.get('allergies', ['None']))}
Current medications: {', '.join(patient.get('current_medications', ['None']))}
Medical history: {', '.join(patient.get('medical_history', ['None']))}
Symptoms: {', '.join(patient.get('symptoms', []))}

ALL DIFFERENTIALS FOR CONTEXT:
{json.dumps([d.get('condition') for d in differentials], indent=2)}

RETRIEVED TREATMENT GUIDELINES:
{evidence if evidence else "Use standard clinical guidelines."}

Generate the treatment protocol.
"""

    response = llm.invoke([
        SystemMessage(content=TREATMENT_SYSTEM),
        HumanMessage(content=prompt),
    ])

    try:
        # Extract JSON from Groq/Llama response (may have extra text)
        import re as _re
        _raw = response.content.strip()
        _match = _re.search(r'\{.*\}', _raw, _re.DOTALL)
        result = json.loads(_match.group() if _match else _raw)
        tx_result: TreatmentResult = {
            "primary_condition": result.get("primary_condition", primary_dx),
            "treatment_steps": result.get("treatment_steps", []),
            "lifestyle_advice": result.get("lifestyle_advice", []),
            "follow_up": result.get("follow_up", "As clinically indicated."),
            "citations": result.get("citations", []),
        }
        # Extra fields passed through
        for extra in ["monitoring_parameters", "patient_education"]:
            if result.get(extra):
                tx_result[extra] = result[extra]
    except (json.JSONDecodeError, Exception) as e:
        tx_result: TreatmentResult = {
            "primary_condition": primary_dx,
            "treatment_steps": [],
            "lifestyle_advice": [],
            "follow_up": "Clinical assessment required.",
            "citations": [],
            "error": str(e),
        }

    return {**state, "treatment_result": tx_result}
