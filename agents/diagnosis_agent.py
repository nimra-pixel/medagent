"""
Diagnosis Agent
Generates differential diagnoses with ICD-10 codes using RAG-retrieved evidence.
"""
import json
from langchain_core.messages import HumanMessage, SystemMessage
from agents.state import MedAgentState, DiagnosisResult
from rag.rag_router import RAGRouter
from utils.config import get_settings
from utils.llm import get_llm

settings = get_settings()
llm = get_llm()

DIAGNOSIS_SYSTEM = """You are an expert diagnostician AI. Generate a differential diagnosis list.

Return ONLY valid JSON:
{
  "differentials": [
    {
      "condition": "Full condition name",
      "icd10": "ICD-10 code (e.g. J18.9)",
      "probability": "high | moderate | low",
      "reasoning": "Key supporting evidence from symptoms/history",
      "key_features": ["feature1", "feature2"],
      "ruling_out": "What would rule this out"
    }
  ],
  "red_flags": ["specific red flags in this presentation"],
  "requires_urgent_care": true/false,
  "suggested_workup": ["CBC", "CMP", "etc"],
  "citations": [
    {
      "source": "pubmed | guideline | openfda",
      "title": "title",
      "url": null,
      "pmid": null,
      "snippet": "relevant snippet"
    }
  ]
}

Rules:
- List 3-5 differentials, most likely first.
- Include at least one "must not miss" diagnosis even if low probability.
- Base reasoning on the retrieved evidence provided.
- ICD-10 codes must be valid.
- Return ONLY JSON.
"""


def diagnosis_agent(state: MedAgentState) -> MedAgentState:
    """Generate differential diagnosis using patient data + RAG evidence."""
    patient = state["patient"]
    chunks = state.get("retrieved_chunks", [])

    # Build evidence context from RAG chunks
    evidence = "\n\n".join(
        f"[Source: {c.get('source', 'unknown')}]\n{c.get('text', '')}"
        for c in chunks[:6]  # top 6 chunks
    )

    prompt = f"""
PATIENT PRESENTATION:
Age: {patient.get('age', 'unknown')}, Sex: {patient.get('sex', 'unknown')}
Chief complaint: {state.get('user_query', '')}
Symptoms: {', '.join(patient.get('symptoms', []))}
Duration: {patient.get('symptom_duration', 'not specified')}
Vital signs: {patient.get('vital_signs', {})}
Medical history: {', '.join(patient.get('medical_history', []))}
Current medications: {', '.join(patient.get('current_medications', []))}
Allergies: {', '.join(patient.get('allergies', []))}

RETRIEVED EVIDENCE:
{evidence if evidence else "No specific evidence retrieved — use clinical knowledge."}

Generate the differential diagnosis.
"""

    response = llm.invoke([
        SystemMessage(content=DIAGNOSIS_SYSTEM),
        HumanMessage(content=prompt),
    ])

    try:
        # Extract JSON from Groq/Llama response (may have extra text)
        import re as _re
        _raw = response.content.strip()
        _match = _re.search(r'\{.*\}', _raw, _re.DOTALL)
        result = json.loads(_match.group() if _match else _raw)
        dx_result: DiagnosisResult = {
            "differentials": result.get("differentials", []),
            "red_flags": result.get("red_flags", []),
            "requires_urgent_care": result.get("requires_urgent_care", False),
            "citations": result.get("citations", []),
        }
        # Attach suggested workup to state message for UI display
        workup = result.get("suggested_workup", [])
        if workup:
            dx_result["suggested_workup"] = workup
    except (json.JSONDecodeError, Exception) as e:
        dx_result: DiagnosisResult = {
            "differentials": [],
            "red_flags": [],
            "requires_urgent_care": False,
            "citations": [],
            "error": str(e),
        }

    return {**state, "diagnosis_result": dx_result}
