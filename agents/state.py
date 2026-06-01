"""
MedAgent LangGraph State Schema
Typed state that flows through every node in the graph.
"""
from typing import TypedDict, Annotated, Optional
from langgraph.graph.message import add_messages


class PatientContext(TypedDict):
    age: Optional[int]
    sex: Optional[str]                  # male / female / other
    symptoms: list[str]
    symptom_duration: Optional[str]
    current_medications: list[str]
    allergies: list[str]
    medical_history: list[str]
    vital_signs: dict                   # e.g. {"bp": "120/80", "hr": 72}


class Citation(TypedDict):
    source: str                         # "pubmed" | "guideline" | "openfda"
    title: str
    url: Optional[str]
    pmid: Optional[str]
    snippet: str


class DiagnosisResult(TypedDict):
    differentials: list[dict]           # [{"condition", "icd10", "probability", "reasoning"}]
    red_flags: list[str]
    requires_urgent_care: bool
    citations: list[Citation]


class TreatmentResult(TypedDict):
    primary_condition: str
    treatment_steps: list[dict]         # [{"step", "rationale", "evidence_level"}]
    lifestyle_advice: list[str]
    follow_up: str
    citations: list[Citation]


class DrugResult(TypedDict):
    interactions_found: list[dict]      # [{"drug_a", "drug_b", "severity", "description"}]
    contraindications: list[str]
    recommendations: list[str]
    citations: list[Citation]


class SafetyResult(TypedDict):
    is_emergency: bool
    emergency_reason: Optional[str]
    red_flags_detected: list[str]
    triage_level: str                   # "emergency" | "urgent" | "routine"
    action_required: str


class MedAgentState(TypedDict):
    # Conversation
    messages: Annotated[list, add_messages]
    user_query: str
    session_id: str

    # Patient data
    patient: PatientContext

    # Routing
    intent: str                         # "diagnosis" | "treatment" | "drug_check" | "general" | "multi"
    agents_to_run: list[str]

    # Agent outputs
    diagnosis_result: Optional[DiagnosisResult]
    treatment_result: Optional[TreatmentResult]
    drug_result: Optional[DrugResult]
    safety_result: Optional[SafetyResult]

    # RAG retrieved chunks
    retrieved_chunks: list[dict]        # [{"text", "source", "score"}]

    # Final output
    final_report: Optional[str]
    all_citations: list[Citation]

    # Control flow
    iteration_count: int
    error: Optional[str]
