"""
Drug Interaction Agent
Checks polypharmacy interactions via OpenFDA + LLM analysis.
"""
import json
import requests
from langchain_core.messages import HumanMessage, SystemMessage
from agents.state import MedAgentState, DrugResult
from utils.config import get_settings
from utils.llm import get_llm

settings = get_settings()
llm = get_llm()

OPENFDA_BASE = "https://api.fda.gov/drug"

DRUG_SYSTEM = """You are a clinical pharmacist AI specializing in drug interactions.

Analyze the patient's medication list and return ONLY valid JSON:
{
  "interactions_found": [
    {
      "drug_a": "Drug name",
      "drug_b": "Drug name",
      "severity": "contraindicated | major | moderate | minor",
      "mechanism": "Pharmacokinetic/pharmacodynamic mechanism",
      "description": "Clinical significance and what happens",
      "management": "How to manage this interaction"
    }
  ],
  "contraindications": ["List of absolute contraindications given patient history"],
  "allergy_alerts": ["Drug-allergy cross-reactions to flag"],
  "recommendations": ["Clinical recommendations for the prescriber"],
  "citations": [
    {
      "source": "openfda | pubmed | guideline",
      "title": "title",
      "url": null,
      "pmid": null,
      "snippet": "relevant snippet"
    }
  ]
}

Severity levels:
- contraindicated: should NEVER be used together
- major: potentially life-threatening, usually avoid combination
- moderate: may require dose adjustment or monitoring
- minor: minimal clinical significance

Consider the patient's renal/hepatic function from history if mentioned.
Return ONLY JSON.
"""


def _fetch_openfda_label(drug_name: str) -> dict:
    """Fetch drug label from OpenFDA."""
    try:
        url = f"{OPENFDA_BASE}/label.json"
        params = {
            "search": f'openfda.brand_name:"{drug_name}" OR openfda.generic_name:"{drug_name}"',
            "limit": 1,
        }
        if settings.OPENFDA_API_KEY:
            params["api_key"] = settings.OPENFDA_API_KEY

        resp = requests.get(url, params=params, timeout=8)
        if resp.status_code == 200:
            data = resp.json()
            results = data.get("results", [])
            if results:
                label = results[0]
                return {
                    "drug": drug_name,
                    "warnings": label.get("warnings_and_cautions", [""])[0][:500] if label.get("warnings_and_cautions") else "",
                    "drug_interactions": label.get("drug_interactions", [""])[0][:800] if label.get("drug_interactions") else "",
                    "contraindications": label.get("contraindications", [""])[0][:400] if label.get("contraindications") else "",
                }
    except Exception:
        pass
    return {"drug": drug_name, "warnings": "", "drug_interactions": "", "contraindications": ""}


def drug_agent(state: MedAgentState) -> MedAgentState:
    """Check drug interactions for patient's current medication list."""
    patient = state["patient"]
    medications = patient.get("current_medications", [])

    # Also consider any new drugs suggested in treatment plan
    tx = state.get("treatment_result") or {}
    new_drugs = []
    for step in (tx.get("treatment_steps") or []):
        agent = step.get("specific_agent", "")
        if agent:
            new_drugs.append(agent.split()[0])  # first word = drug name

    all_meds = list(set(medications + new_drugs))

    if not all_meds:
        return {
            **state,
            "drug_result": {
                "interactions_found": [],
                "contraindications": [],
                "recommendations": ["No medications listed — add current medications for interaction checking."],
                "citations": [],
            },
        }

    # Fetch OpenFDA labels for each medication (parallel-friendly, kept serial here)
    fda_data = {}
    for med in all_meds[:6]:  # cap at 6 to avoid rate limiting
        label_info = _fetch_openfda_label(med)
        fda_data[med] = label_info

    fda_context = "\n\n".join(
        f"=== {med.upper()} ===\n"
        f"Warnings: {info.get('warnings', 'N/A')[:300]}\n"
        f"Interactions: {info.get('drug_interactions', 'N/A')[:400]}\n"
        f"Contraindications: {info.get('contraindications', 'N/A')[:200]}"
        for med, info in fda_data.items()
    )

    prompt = f"""
PATIENT MEDICATION LIST: {', '.join(all_meds)}
NEW DRUGS PROPOSED IN TREATMENT: {', '.join(new_drugs) if new_drugs else 'None'}

PATIENT CONTEXT:
Age: {patient.get('age', 'unknown')}, Sex: {patient.get('sex', 'unknown')}
Allergies: {', '.join(patient.get('allergies', ['None']))}
Medical history: {', '.join(patient.get('medical_history', ['None']))}

OPENFDA DRUG LABEL DATA:
{fda_context if fda_context.strip() else "No FDA data retrieved — use clinical knowledge."}

Check all pairwise interactions and generate the drug safety report.
"""

    response = llm.invoke([
        SystemMessage(content=DRUG_SYSTEM),
        HumanMessage(content=prompt),
    ])

    try:
        # Extract JSON from Groq/Llama response (may have extra text)
        import re as _re
        _raw = response.content.strip()
        _match = _re.search(r'\{.*\}', _raw, _re.DOTALL)
        result = json.loads(_match.group() if _match else _raw)
        drug_result: DrugResult = {
            "interactions_found": result.get("interactions_found", []),
            "contraindications": result.get("contraindications", []),
            "recommendations": result.get("recommendations", []),
            "citations": result.get("citations", []),
        }
        if result.get("allergy_alerts"):
            drug_result["allergy_alerts"] = result["allergy_alerts"]
    except (json.JSONDecodeError, Exception) as e:
        drug_result: DrugResult = {
            "interactions_found": [],
            "contraindications": [],
            "recommendations": [f"Drug check error: {str(e)}. Manual review required."],
            "citations": [],
        }

    return {**state, "drug_result": drug_result}
