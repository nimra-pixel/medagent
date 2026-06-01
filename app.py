"""
MedAgent — AI Clinical Decision Support
Web App UI (no sidebar — full page layout)
"""
import streamlit as st
import uuid, json, os, time, threading
from datetime import datetime

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="MedAgent — Clinical AI",
    page_icon="⚕️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# SESSION STATE - must be before any widget
if "session_id" not in st.session_state:
    import uuid as _uuid
    st.session_state["session_id"] = _uuid.uuid4().hex[:8]
if "results" not in st.session_state:
    st.session_state["results"] = None
if "run_count" not in st.session_state:
    st.session_state["run_count"] = 0
if "show_results" not in st.session_state:
    st.session_state["show_results"] = False


# -- Session state init --
if "session_id" not in st.session_state:
    import uuid
    st.session_state.session_id = uuid.uuid4().hex[:8]
if "results" not in st.session_state:
    st.session_state.results = None
if "run_count" not in st.session_state:
    st.session_state.run_count = 0
if "show_results" not in st.session_state:
    st.session_state.show_results = False



# ── CSS ───────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=DM+Serif+Display&display=swap');

html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
.stApp { background: #F0F4F8; }

/* Hide sidebar toggle */
[data-testid="collapsedControl"] { display: none !important; }
section[data-testid="stSidebar"] { display: none !important; }

/* ── Top nav bar ── */
.topnav {
    background: linear-gradient(135deg, #0F2744 0%, #1A3A5C 100%);
    border-radius: 14px;
    padding: 1rem 2rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 1.5rem;
    box-shadow: 0 4px 20px rgba(15,39,68,0.3);
}
.topnav-left { display: flex; align-items: center; gap: 0.8rem; }
.topnav-logo { font-size: 1.8rem; }
.topnav-title { font-family: 'DM Serif Display', serif; font-size: 1.6rem; color: white; margin: 0; line-height: 1; }
.topnav-sub { color: #7BAFD4; font-size: 0.78rem; margin-top: 2px; }
.topnav-badges { display: flex; gap: 0.4rem; flex-wrap: wrap; }
.nbadge {
    background: rgba(255,255,255,0.1);
    border: 1px solid rgba(255,255,255,0.18);
    color: #A8D4F0;
    border-radius: 20px;
    padding: 0.18rem 0.65rem;
    font-size: 0.7rem;
    font-weight: 500;
}

/* ── Section headings ── */
.section-head {
    font-size: 0.7rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: #64748B;
    margin: 0 0 0.6rem;
    display: flex;
    align-items: center;
    gap: 0.4rem;
}

/* ── Input card ── */
.input-card {
    background: white;
    border-radius: 14px;
    padding: 1.5rem 1.75rem;
    box-shadow: 0 1px 4px rgba(0,0,0,0.06);
    margin-bottom: 1rem;
}
.input-card-title {
    font-size: 0.8rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #1A3A5C;
    margin-bottom: 0.9rem;
    padding-bottom: 0.6rem;
    border-bottom: 2px solid #EFF3F7;
}

/* Inputs */
.stTextInput input, .stTextArea textarea, .stNumberInput input,
.stSelectbox > div > div {
    background: #F8FAFC !important;
    border: 1.5px solid #E2E8F0 !important;
    border-radius: 9px !important;
    font-size: 0.9rem !important;
    color: #1E293B !important;
    font-family: 'Inter', sans-serif !important;
}
.stTextInput input:focus, .stTextArea textarea:focus {
    border-color: #1A3A5C !important;
    box-shadow: 0 0 0 3px rgba(26,58,92,0.08) !important;
}
label {
    font-size: 0.78rem !important;
    font-weight: 600 !important;
    color: #475569 !important;
    text-transform: uppercase !important;
    letter-spacing: 0.05em !important;
}

/* ── Analyze button ── */
.stButton > button {
    background: linear-gradient(135deg, #1A3A5C, #0F2744) !important;
    color: white !important;
    border: none !important;
    border-radius: 11px !important;
    font-size: 1rem !important;
    font-weight: 600 !important;
    padding: 0.75rem 2rem !important;
    letter-spacing: 0.02em !important;
    transition: all 0.2s !important;
    box-shadow: 0 4px 14px rgba(15,39,68,0.25) !important;
}
.stButton > button:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 8px 20px rgba(15,39,68,0.3) !important;
}

/* ── Metric strip ── */
.metric-strip { display: flex; gap: 0.75rem; margin-bottom: 1.2rem; flex-wrap: wrap; }
.metric-box {
    background: white;
    border-radius: 11px;
    padding: 0.9rem 1.2rem;
    flex: 1; min-width: 110px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.06);
    border-top: 3px solid #1A3A5C;
}
.metric-val { font-size: 1.5rem; font-weight: 700; color: #1A3A5C; line-height: 1; }
.metric-lbl { font-size: 0.68rem; color: #64748B; text-transform: uppercase; letter-spacing: 0.05em; margin-top: 3px; }

/* ── Triage card ── */
.triage-card {
    border-radius: 12px; padding: 1.1rem 1.4rem;
    margin-bottom: 1.2rem; display: flex;
    align-items: flex-start; gap: 1rem;
    box-shadow: 0 1px 4px rgba(0,0,0,0.07);
}
.triage-emergency { background:#FEF2F2; border-left:5px solid #DC2626; }
.triage-urgent    { background:#FFFBEB; border-left:5px solid #D97706; }
.triage-routine   { background:#F0FDF4; border-left:5px solid #16A34A; }
.tbadge { display:inline-block; padding:0.2rem 0.65rem; border-radius:20px; font-size:0.7rem; font-weight:700; text-transform:uppercase; letter-spacing:0.08em; }
.tbadge-emergency{background:#FEE2E2;color:#DC2626;}
.tbadge-urgent{background:#FEF3C7;color:#D97706;}
.tbadge-routine{background:#DCFCE7;color:#16A34A;}

/* ── Tabs ── */
.stTabs [data-baseweb="tab-list"] {
    background: #F1F5F9; border-radius: 10px; padding: 4px; gap: 2px;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 8px; font-weight: 500; font-size: 0.87rem; padding: 0.4rem 1rem;
}
.stTabs [aria-selected="true"] {
    background: white !important;
    box-shadow: 0 1px 4px rgba(0,0,0,0.1) !important;
    color: #1A3A5C !important; font-weight: 600 !important;
}

/* ── Report white card ── */
.report-wrap {
    background: white; border-radius: 14px;
    padding: 2rem 2.2rem;
    box-shadow: 0 1px 4px rgba(0,0,0,0.07);
}

/* ── Citation ── */
.cit { background:#F8FAFC; border-radius:8px; padding:0.6rem 0.9rem; margin-bottom:0.45rem; font-size:0.84rem; border-left:3px solid #7BAFD4; }

/* ── Disclaimer ── */
.disclaimer {
    background:#FFFBEB; border:1px solid #FCD34D; border-radius:10px;
    padding:0.8rem 1.1rem; font-size:0.82rem; color:#92400E; margin-top:1.2rem;
}

/* ── Welcome ── */
.welcome { background:white; border-radius:16px; padding:3rem 2rem; text-align:center; box-shadow:0 1px 4px rgba(0,0,0,0.06); }
.feat-grid { display:grid; grid-template-columns:repeat(3,1fr); gap:0.75rem; margin-top:1.5rem; text-align:left; }
.feat { background:#F8FAFC; border-radius:10px; padding:0.85rem 1rem; border:1px solid #E2E8F0; font-size:0.83rem; color:#334155; }
.feat strong { color:#1A3A5C; display:block; margin-bottom:0.2rem; font-size:0.85rem; }

/* Expander */
.streamlit-expanderHeader { font-weight: 600 !important; }
</style>
""", unsafe_allow_html=True)

# ── TOP NAV ───────────────────────────────────────────────────────────────────
st.markdown("""
<div class="topnav">
  <div class="topnav-left">
    <div class="topnav-logo">⚕️</div>
    <div>
      <div class="topnav-title">MedAgent</div>
      <div class="topnav-sub">AI Clinical Decision Support · LangGraph + RAG</div>
    </div>
  </div>
  <div class="topnav-badges">
    <span class="nbadge">🛡 Safety Triage</span>
    <span class="nbadge">🔬 Differential Dx</span>
    <span class="nbadge">💊 Treatment</span>
    <span class="nbadge">⚗️ Drug Interactions</span>
    <span class="nbadge">📚 PubMed RAG</span>
  </div>
</div>
""", unsafe_allow_html=True)

# ── INPUT FORM ────────────────────────────────────────────────────────────────
with st.container():
    # Row 1: Demographics + Clinical Presentation + Medications
    c1, c2, c3 = st.columns([1, 1.4, 1.4])

    with c1:
        st.markdown('<div class="input-card">', unsafe_allow_html=True)
        st.markdown('<div class="input-card-title">👤 Patient Demographics</div>', unsafe_allow_html=True)
        col_age, col_sex = st.columns(2)
        with col_age:
            age = st.number_input("Age", min_value=0, max_value=120, value=0)
        with col_sex:
            sex = st.selectbox("Sex", ["—", "male", "female", "other"])
        col_bp, col_hr = st.columns(2)
        with col_bp:
            bp = st.text_input("BP (mmHg)", placeholder="120/80")
        with col_hr:
            hr_val = st.number_input("HR (bpm)", min_value=0, max_value=300, value=0)
        col_t, col_o = st.columns(2)
        with col_t:
            temp = st.text_input("Temp", placeholder="37.5°C")
        with col_o:
            spo2 = st.text_input("SpO₂", placeholder="98%")
        st.markdown('</div>', unsafe_allow_html=True)

    with c2:
        st.markdown('<div class="input-card">', unsafe_allow_html=True)
        st.markdown('<div class="input-card-title">🩺 Clinical Presentation</div>', unsafe_allow_html=True)
        symptoms_raw = st.text_area("Symptoms", placeholder="e.g. chest pain, shortness of breath, fever", height=90)
        duration = st.text_input("Duration", placeholder="e.g. 2 days, 3 hours, 1 week")
        history_raw = st.text_area("Medical History", placeholder="e.g. T2DM, hypertension, prior MI", height=78)
        st.markdown('</div>', unsafe_allow_html=True)

    with c3:
        st.markdown('<div class="input-card">', unsafe_allow_html=True)
        st.markdown('<div class="input-card-title">💊 Medications & Allergies</div>', unsafe_allow_html=True)
        meds_raw = st.text_area("Current Medications", placeholder="e.g. metformin 500mg, aspirin 75mg, lisinopril 10mg", height=110)
        allergies_raw = st.text_input("Allergies", placeholder="e.g. penicillin, sulfa drugs, NSAIDs")
        uploaded_pdf = st.file_uploader("📄 Upload Clinical Guideline PDF", type=["pdf"])
        if uploaded_pdf:
            if st.button("📥 Index PDF"):
                with st.spinner("Indexing..."):
                    import tempfile
                    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
                        tmp.write(uploaded_pdf.read())
                        tmp_path = tmp.name
                    try:
                        from rag.rag_router import get_rag_router
                        n = get_rag_router().add_pdf(tmp_path, uploaded_pdf.name)
                        st.success(f"✓ {n} chunks indexed")
                    except Exception as e:
                        st.error(f"Error: {e}")
                    finally:
                        os.unlink(tmp_path)
        st.markdown('</div>', unsafe_allow_html=True)

    # Row 2: Clinical Query + Button
    st.markdown('<div class="input-card" style="margin-top:0">', unsafe_allow_html=True)
    st.markdown('<div class="input-card-title">🔍 Clinical Query</div>', unsafe_allow_html=True)
    query = st.text_area(
        "Describe the clinical scenario",
        placeholder=(
            "e.g. 45-year-old male with acute chest pain radiating to left arm, diaphoresis, and dyspnea for 2 hours. "
            "Currently on metformin 500mg and lisinopril 10mg. Allergic to penicillin. What is the likely diagnosis and management?"
        ),
        height=90,
        label_visibility="collapsed",
    )
    col_btn, col_clr = st.columns([7, 1])
    with col_btn:
        run_btn = st.button("🔬 Analyze with MedAgent", type="primary", use_container_width=True)
    with col_clr:
        if st.button("🗑️ Clear", use_container_width=True):
            st.session_state.results = None
            st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)

# ── RUN PIPELINE ──────────────────────────────────────────────────────────────
if run_btn:
    if not query.strip():
        st.warning("⚠️ Please enter a clinical query.")
    else:
        def parse_list(raw):
            return [x.strip() for x in raw.replace(";", ",").split(",") if x.strip()] if raw else []

        vital_signs = {}
        if bp: vital_signs["blood_pressure"] = bp
        if hr_val and hr_val > 0: vital_signs["heart_rate"] = hr_val
        if temp: vital_signs["temperature"] = temp
        if spo2: vital_signs["spo2"] = spo2

        patient_data = {
            "age": int(age) if age else None,
            "sex": sex if sex != "—" else None,
            "symptoms": parse_list(symptoms_raw),
            "symptom_duration": duration or None,
            "current_medications": parse_list(meds_raw),
            "allergies": parse_list(allergies_raw),
            "medical_history": parse_list(history_raw),
            "vital_signs": vital_signs,
        }

        progress = st.progress(0, text="🛡 Running safety triage...")
        result_holder, error_holder = {}, {}

        _session_id = st.session_state.get("session_id", "default")

        def _run():
            try:
                from graph import run_medagent
                result_holder["state"] = run_medagent(
                    user_query=query,
                    patient_data=patient_data,
                    session_id=_session_id,
                )
            except Exception as e:
                error_holder["err"] = e

        steps = [
            (15, "🔍 Retrieving evidence from PubMed + guidelines..."),
            (30, "🧠 Supervisor classifying intent..."),
            (50, "🔬 Running diagnosis agent..."),
            (68, "💊 Running treatment agent..."),
            (82, "⚗️ Checking drug interactions..."),
            (93, "📝 Synthesizing clinical report..."),
        ]

        t = threading.Thread(target=_run)
        t.start()
        for pct, msg in steps:
            time.sleep(1.8)
            if not t.is_alive():
                break
            progress.progress(pct, text=msg)
        t.join(timeout=120)

        progress.progress(100, text="✅ Analysis complete!")
        time.sleep(0.4)
        progress.empty()

        if error_holder:
            st.error(f"Pipeline error: {error_holder['err']}")
            st.code(error_holder.get("tb", str(error_holder["err"])))
        else:
            st.session_state.results = result_holder["state"]
            st.session_state.run_count += 1
            st.rerun()

# ── RESULTS ───────────────────────────────────────────────────────────────────
if st.session_state.results:
    state = st.session_state.results
    dx    = state.get("diagnosis_result") or {}
    tx    = state.get("treatment_result") or {}
    drug  = state.get("drug_result") or {}
    sr    = state.get("safety_result") or {}

    n_dx   = len(dx.get("differentials", []))
    n_tx   = len(tx.get("treatment_steps", []))
    n_ix   = len(drug.get("interactions_found", []))
    n_refs = len(state.get("all_citations", []))
    triage = sr.get("triage_level", "routine")
    ix_color = "#DC2626" if n_ix > 0 else "#16A34A"
    tr_color = {"emergency":"#DC2626","urgent":"#D97706","routine":"#16A34A"}.get(triage,"#16A34A")

    # Metric strip
    st.markdown(f"""
    <div class="metric-strip">
      <div class="metric-box"><div class="metric-val">{n_dx}</div><div class="metric-lbl">Differentials</div></div>
      <div class="metric-box"><div class="metric-val">{n_tx}</div><div class="metric-lbl">Treatment Steps</div></div>
      <div class="metric-box" style="border-top-color:{ix_color}">
        <div class="metric-val" style="color:{ix_color}">{n_ix}</div>
        <div class="metric-lbl">Drug Interactions</div>
      </div>
      <div class="metric-box"><div class="metric-val">{n_refs}</div><div class="metric-lbl">References</div></div>
      <div class="metric-box" style="border-top-color:{tr_color}">
        <div class="metric-val" style="font-size:0.95rem;color:{tr_color}">{triage.upper()}</div>
        <div class="metric-lbl">Triage Level</div>
      </div>
    </div>
    """, unsafe_allow_html=True)

    # Triage banner
    is_em  = sr.get("is_emergency", False)
    icon   = "🚨" if triage=="emergency" else "⚠️" if triage=="urgent" else "✅"
    flags  = " · ".join(sr.get("red_flags_detected", [])) or "None detected"
    action = sr.get("action_required", "Proceed with clinical assessment.")
    em_html = f'<div style="color:#DC2626;font-weight:600;margin-bottom:0.25rem">⚠️ {sr.get("emergency_reason","")}</div>' if is_em else ""
    title_txt = "EMERGENCY — Immediate action required" if is_em else "Triage Assessment"
    triage_html = (
        f'<div class="triage-card triage-' + triage + '">'
        f'<div style="font-size:1.8rem;line-height:1;margin-top:2px">' + icon + '</div>'
        f'<div style="flex:1">'
        f'<div style="display:flex;align-items:center;gap:0.6rem;margin-bottom:0.3rem">'
        f'<span class="tbadge tbadge-' + triage + '">' + triage + '</span>'
        f'<strong>' + title_txt + '</strong></div>'
        + em_html +
        f'<div style="font-size:0.85rem;color:#475569"><strong>Action:</strong> ' + action + '</div>'
        f'<div style="font-size:0.8rem;color:#64748B;margin-top:0.2rem"><strong>Red flags:</strong> ' + flags + '</div>'
        f'</div></div>'
    )
    st.markdown(triage_html, unsafe_allow_html=True)

    # Tabs
    tab_report, tab_dx, tab_tx, tab_drug, tab_refs, tab_raw = st.tabs([
        "📋 Full Report","🔬 Diagnosis","💊 Treatment","⚗️ Drug Check","📚 References","🔧 Debug"
    ])

    with tab_report:
        report = state.get("final_report","")
        if report:
            st.markdown(
                '<div class="report-wrap">' + report + '</div>',
                unsafe_allow_html=True
            )
        col1, col2, col3 = st.columns(3)
        with col1:
            try:
                from utils.report_exporter import export_report
                st.download_button("📥 Download .docx", data=export_report(state),
                    file_name=f"medagent_{datetime.now().strftime('%Y%m%d_%H%M')}.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    use_container_width=True)
            except Exception as e:
                st.warning(f"Export: {e}")
        with col2:
            st.download_button("📥 Download JSON",
                data=json.dumps({k:v for k,v in state.items() if k!="messages"}, indent=2, default=str),
                file_name=f"medagent_{datetime.now().strftime('%Y%m%d_%H%M')}.json",
                mime="application/json", use_container_width=True)
        with col3:
            if st.button("🔄 New Analysis", use_container_width=True):
                st.session_state.results = None
                st.rerun()
        st.markdown('<div class="disclaimer">⚕️ <strong>Disclaimer:</strong> AI-generated decision support only. Must be reviewed by a qualified clinician before any medical action.</div>', unsafe_allow_html=True)

    with tab_dx:
        if dx.get("differentials"):
            st.markdown(f"### 🔬 {n_dx} Differential Diagnoses")
            for i, d in enumerate(dx["differentials"], 1):
                prob = d.get("probability","unknown").lower()
                dot  = {"high":"🔴","moderate":"🟡","low":"🟢"}.get(prob,"⚪")
                with st.expander(f"**{i}. {d.get('condition','?')}** · [{d.get('icd10','?')}] · {dot} {prob.upper()}", expanded=(i==1)):
                    st.markdown(f"**Reasoning:** {d.get('reasoning','N/A')}")
                    if d.get("key_features"):
                        st.markdown("**Key Features:** " + " · ".join(d["key_features"]))
                    if d.get("ruling_out"):
                        st.info(f"**Rule Out:** {d['ruling_out']}")
            if dx.get("suggested_workup"):
                st.markdown("### 🧪 Suggested Workup")
                cols = st.columns(3)
                for i, item in enumerate(dx["suggested_workup"]):
                    cols[i%3].markdown(f'<div style="background:#F0F9FF;border:1px solid #BAE6FD;border-radius:7px;padding:0.4rem 0.7rem;margin-bottom:0.4rem;font-size:0.85rem">🧫 {item}</div>', unsafe_allow_html=True)
        else:
            st.info("No diagnosis data.")

    with tab_tx:
        if tx.get("treatment_steps"):
            st.markdown(f"### 💊 {tx.get('primary_condition','')}")
            for i, step in enumerate(tx["treatment_steps"], 1):
                ev = step.get("evidence_level","C")
                with st.expander(f"**Step {i}:** {step.get('step','')}  `[{ev}]`", expanded=(i<=2)):
                    if step.get("specific_agent"):
                        st.markdown(f'<div style="background:#F0FDF4;border:1px solid #86EFAC;border-radius:8px;padding:0.5rem 0.8rem;font-family:monospace;margin-bottom:0.5rem">💊 {step["specific_agent"]}</div>', unsafe_allow_html=True)
                    st.markdown(f"**Rationale:** {step.get('rationale','N/A')}")
                    if step.get("contraindications_to_check"):
                        st.warning("⚠️ Check: " + " · ".join(step["contraindications_to_check"]))
            c1, c2 = st.columns(2)
            with c1:
                if tx.get("lifestyle_advice"):
                    st.markdown("**🏃 Lifestyle**")
                    for a in tx["lifestyle_advice"]: st.markdown(f"• {a}")
            with c2:
                if tx.get("monitoring_parameters"):
                    st.markdown("**📊 Monitor**")
                    for m in tx["monitoring_parameters"]: st.markdown(f"• {m}")
            if tx.get("follow_up"):
                st.markdown(f'<div style="background:#F0F9FF;border-left:4px solid #0EA5E9;border-radius:8px;padding:0.75rem 1rem;margin-top:1rem"><strong>📅 Follow-up:</strong> {tx["follow_up"]}</div>', unsafe_allow_html=True)
        else:
            st.info("No treatment plan.")

    with tab_drug:
        interactions = drug.get("interactions_found", [])
        if interactions:
            st.markdown(f"### ⚗️ {len(interactions)} Interaction(s)")
            sev_order = {"contraindicated":0,"major":1,"moderate":2,"minor":3}
            for ix in sorted(interactions, key=lambda x: sev_order.get(x.get("severity","minor"),3)):
                sev  = ix.get("severity","minor")
                icon_map = {"contraindicated":"🔴","major":"🟠","moderate":"🟡","minor":"🟢"}
                with st.expander(f"{icon_map.get(sev,'⚪')} **[{sev.upper()}]** {ix.get('drug_a','?')} ↔ {ix.get('drug_b','?')}", expanded=(sev in ["contraindicated","major"])):
                    if ix.get("mechanism"): st.markdown(f"**Mechanism:** {ix['mechanism']}")
                    st.markdown(f"**Effect:** {ix.get('description','N/A')}")
                    if ix.get("management"): st.info(f"**Management:** {ix['management']}")
        else:
            st.success("✅ No significant drug interactions detected.")
        if drug.get("contraindications"):
            st.markdown("### 🚫 Contraindications")
            for c in drug["contraindications"]: st.error(c)
        if drug.get("recommendations"):
            st.markdown("### 💡 Recommendations")
            for r in drug["recommendations"]: st.markdown(f"• {r}")

    with tab_refs:
        citations = state.get("all_citations", [])
        chunks    = state.get("retrieved_chunks", [])
        if citations:
            st.markdown(f"### 📚 {len(citations)} Citation(s)")
            for i, c in enumerate(citations, 1):
                url  = c.get("url","")
                link = f' <a href="{url}" target="_blank" style="color:#2563EB">↗</a>' if url else ""
                pmid_str = f'<br><small style="color:#94A3B8">PMID: {c["pmid"]}</small>' if c.get("pmid") else ""
                st.markdown(f'<div class="cit"><strong>[{i}]</strong> {c.get("title","?")} <em style="color:#64748B">({c.get("source","?").upper()})</em>{link}{pmid_str}<br><small style="color:#475569">{c.get("snippet","")[:200]}</small></div>', unsafe_allow_html=True)
        if chunks:
            with st.expander(f"📦 {len(chunks)} RAG Chunks"):
                for i, c in enumerate(chunks, 1):
                    st.markdown(f'<div style="background:#F8FAFC;border-radius:8px;padding:0.6rem;margin-bottom:0.5rem;border-left:3px solid #94A3B8"><strong>[{i}] {c.get("source","?")} · score: {c.get("score",0):.3f}</strong><pre style="font-size:0.77rem;white-space:pre-wrap;margin:0.4rem 0 0">{c.get("text","")[:400]}</pre></div>', unsafe_allow_html=True)
        if not citations and not chunks:
            st.info("No references retrieved. Upload a clinical guideline PDF to improve results.")

    with tab_raw:
        st.json({k:v for k,v in state.items() if k!="messages"})

# ── WELCOME ───────────────────────────────────────────────────────────────────
elif not run_btn:
    st.markdown("""
    <div class="welcome">
      <div style="font-size:3.5rem">🩺</div>
      <h3 style="font-family:'DM Serif Display',serif;color:#1A3A5C;font-size:1.6rem;margin:0.75rem 0 0.4rem">Ready to Analyze</h3>
      <p style="color:#64748B;font-size:0.95rem">Fill in the patient details above, enter your clinical query, then click <strong>Analyze with MedAgent</strong>.</p>
      <div class="feat-grid">
        <div class="feat"><strong>🛡 Safety Triage</strong>Detects emergencies & red flags before anything else</div>
        <div class="feat"><strong>🔬 Diagnosis Agent</strong>Ranked differentials with ICD-10 codes + reasoning</div>
        <div class="feat"><strong>💊 Treatment Agent</strong>Evidence-graded protocols (Level A–D) per patient</div>
        <div class="feat"><strong>⚗️ Drug Agent</strong>Polypharmacy interaction check via OpenFDA</div>
        <div class="feat"><strong>📚 RAG Pipeline</strong>FAISS guidelines + live PubMed + OpenFDA</div>
        <div class="feat"><strong>📄 Export</strong>Download .docx clinical report + JSON audit trail</div>
      </div>
    </div>
    """, unsafe_allow_html=True)
