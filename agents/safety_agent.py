"""
Safety Agent
Always runs first. Detects emergencies and red flags before other agents proceed.
"""
import json
from langchain_core.messages import HumanMessage, SystemMessage
from agents.state import MedAgentState, SafetyResult
from utils.config import get_settings
from utils.llm import get_llm

settings = get_settings()
llm = get_llm()

SAFETY_SYSTEM = """You are a clinical triage safety AI. Your ONLY job is to detect emergencies and red flags.

Analyze the patient data and return ONLY valid JSON:
{
  "is_emergency": true/false,
  "emergency_reason": "string or null",
  "red_flags_detected": ["list of specific red flags found"],
  "triage_level": "emergency" | "urgent" | "routine",
  "action_required": "string describing what clinician should do immediately"
}

Emergency red flags (auto-classify as emergency):
- Chest pain + dyspnea / diaphoresis / radiation to arm/jaw
- Signs of stroke (FAST: Face drooping, Arm weakness, Speech difficulty, Time)
- Severe abdominal pain + rigid abdomen
- Altered mental status / LOC
- Anaphylaxis signs (throat swelling, diffuse urticaria + hypotension)
- Sepsis signs (fever + tachycardia + hypotension + confusion)
- Suicidal ideation with plan
- Pediatric: bulging fontanelle, non-blanching rash, stridor

Urgent (not immediate emergency but needs same-day care):
- High fever > 39.4°C (103°F) in adults
- Sudden severe headache ("thunderclap")
- Signs of dehydration in elderly/pediatric patients
- Uncontrolled bleeding
- Severe pain (8-10/10)

Return ONLY JSON. No preamble.
"""


def safety_agent(state: MedAgentState) -> MedAgentState:
    """Run safety screening on all patient data before any specialist agent."""
    patient = state["patient"]
    query = state["user_query"]

    vitals = patient.get("vital_signs", {})
    vitals_str = ", ".join(f"{k}: {v}" for k, v in vitals.items()) if vitals else "not provided"

    prompt = f"""
Query: {query}
Age: {patient.get('age', 'unknown')}, Sex: {patient.get('sex', 'unknown')}
Symptoms: {', '.join(patient.get('symptoms', []))}
Duration: {patient.get('symptom_duration', 'not specified')}
Vital signs: {vitals_str}
Medical history: {', '.join(patient.get('medical_history', []))}
Current medications: {', '.join(patient.get('current_medications', []))}
Allergies: {', '.join(patient.get('allergies', []))}
"""

    response = llm.invoke([
        SystemMessage(content=SAFETY_SYSTEM),
        HumanMessage(content=prompt),
    ])

    try:
        # Extract JSON from Groq/Llama response (may have extra text)
        import re as _re
        _raw = response.content.strip()
        _match = _re.search(r'\{.*\}', _raw, _re.DOTALL)
        result = json.loads(_match.group() if _match else _raw)
        safety_result: SafetyResult = {
            "is_emergency": result.get("is_emergency", False),
            "emergency_reason": result.get("emergency_reason"),
            "red_flags_detected": result.get("red_flags_detected", []),
            "triage_level": result.get("triage_level", "routine"),
            "action_required": result.get("action_required", "Continue clinical assessment."),
        }
    except (json.JSONDecodeError, Exception):
        safety_result: SafetyResult = {
            "is_emergency": False,
            "emergency_reason": None,
            "red_flags_detected": [],
            "triage_level": "routine",
            "action_required": "Safety check inconclusive — proceed with full clinical assessment.",
        }

    return {**state, "safety_result": safety_result}
