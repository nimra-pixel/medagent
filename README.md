# MedAgent — AI Clinical Decision Support

A production-grade multi-agent clinical decision support system built with **LangGraph**, **RAG**, and **Streamlit**.

**Built by Nimra Tariq** | AI Engineer & Assistant Professor, Superior University Pakistan  
GitHub: [@nimra-pixel](https://github.com/nimra-pixel)

---

## Architecture

```
Streamlit UI
    └── LangGraph StateGraph
            ├── SafetyAgent        (triage, emergency detection — always first)
            ├── RAGRouter          (query rewrite → FAISS + PubMed + OpenFDA)
            ├── SupervisorAgent    (intent classify + route)
            │       ├── DiagnosisAgent     (differential Dx + ICD-10)
            │       ├── TreatmentAgent     (evidence-based protocol)
            │       └── DrugAgent          (interaction check via OpenFDA)
            └── Synthesizer        (final clinical report + citations)
```

---

## Setup

### 1. Clone & install dependencies

```bash
git clone https://github.com/nimra-pixel/medagent
cd medagent
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env and add your keys:
# ANTHROPIC_API_KEY=sk-ant-...
# NCBI_EMAIL=your@email.com        # free, required for PubMed
# NCBI_API_KEY=...                  # optional, increases PubMed rate limits
# OPENFDA_API_KEY=...               # optional, increases OpenFDA rate limits
```

### 3. Run locally

```bash
streamlit run app.py
```

### 4. Deploy to Streamlit Cloud

1. Push to GitHub
2. Go to [share.streamlit.io](https://share.streamlit.io)
3. Add secrets in the Streamlit Cloud dashboard (same as `.env`)
4. Deploy from `app.py`

---

## Features

| Feature | Description |
|---------|-------------|
| 🚨 Safety Triage | Always-on emergency detection (STEMI, stroke, sepsis, etc.) |
| 🔬 Differential Diagnosis | Ranked differentials with ICD-10 codes + evidence |
| 💊 Treatment Planning | Evidence-based protocols with graded evidence levels |
| ⚗️ Drug Interactions | OpenFDA-powered polypharmacy checking |
| 📚 RAG Pipeline | FAISS (PDFs) + PubMed live search + OpenFDA |
| 📄 Report Export | Downloadable .docx clinical report |
| 🔁 LangGraph State | Full typed state with audit trail |

---

## Project Structure

```
medagent/
├── app.py                    # Streamlit UI
├── graph.py                  # LangGraph graph builder
├── requirements.txt
├── .env.example
├── agents/
│   ├── state.py              # TypedDict state schema
│   ├── supervisor.py         # Supervisor + synthesizer
│   ├── safety_agent.py       # Emergency triage
│   ├── diagnosis_agent.py    # Differential diagnosis
│   ├── treatment_agent.py    # Treatment planning
│   └── drug_agent.py         # Drug interactions
├── rag/
│   └── rag_router.py         # Multi-source RAG
├── utils/
│   ├── config.py             # Settings (pydantic-settings)
│   └── report_exporter.py    # .docx export
└── data/
    ├── vector_store/         # FAISS index (auto-created)
    └── guidelines/           # Place PDF guidelines here
```

---

## Adding Clinical Guidelines

Upload PDFs through the Streamlit sidebar (indexed to FAISS), or place them in `data/guidelines/` and run:

```python
from rag.rag_router import get_rag_router
rag = get_rag_router()
rag.add_pdf("data/guidelines/who_hypertension_2023.pdf", "WHO Hypertension Guidelines 2023")
```

---

## Clinical Disclaimer

> ⚠️ MedAgent is an **AI decision support tool** — NOT a medical device. It must be reviewed by a qualified clinician before any clinical action is taken. AI systems can make errors. Always apply professional judgment.

---

## Tech Stack

- **LangGraph** `0.2+` — agent orchestration
- **LangChain + Anthropic** — LLM backbone (claude-sonnet-4)
- **FAISS + sentence-transformers** — local vector search
- **PubMed Entrez API** — live medical literature
- **OpenFDA API** — drug interaction data
- **Streamlit** — UI + deployment
- **python-docx** — report export
