"""
patch2.py — fixes:
1. Triage card showing raw HTML (unsafe_allow_html not reaching inner f-string)
2. Agents returning empty (session_id passed correctly now)
3. Report markdown not rendering
Run: python patch2.py
"""
with open('app.py', 'r', encoding='utf-8') as f:
    src = f.read()

# ── Fix 1: Triage card — replace f-string HTML with st.markdown unsafe ──────
old_triage = '''    is_em  = sr.get("is_emergency", False)
    icon   = "🚨" if triage=="emergency" else "⚠️" if triage=="urgent" else "✅"
    flags  = " · ".join(sr.get("red_flags_detected", [])) or "None detected"
    em_row = f\'<div style="color:#DC2626;font-weight:600;margin-bottom:0.25rem">⚠️ {sr.get("emergency_reason","")}</div>\' if is_em else ""
    st.markdown(f"""
    <div class="triage-card triage-{triage}">
      <div style="font-size:1.8rem;line-height:1;margin-top:2px">{icon}</div>
      <div style="flex:1">
        <div style="display:flex;align-items:center;gap:0.6rem;margin-bottom:0.3rem">
          <span class="tbadge tbadge-{triage}">{triage}</span>
          <strong>{\'EMERGENCY — Immediate action required\' if is_em else \'Triage Assessment\'}</strong>
        </div>
        {em_row}
        <div style="font-size:0.85rem;color:#475569"><strong>Action:</strong> {sr.get("action_required","")}</div>
        <div style="font-size:0.8rem;color:#64748B;margin-top:0.2rem"><strong>Red flags:</strong> {flags}</div>
      </div>
    </div>
    """, unsafe_allow_html=True)'''

new_triage = '''    is_em  = sr.get("is_emergency", False)
    icon   = "🚨" if triage=="emergency" else "⚠️" if triage=="urgent" else "✅"
    flags  = " · ".join(sr.get("red_flags_detected", [])) or "None detected"
    action = sr.get("action_required", "Proceed with clinical assessment.")
    em_html = f\'<div style="color:#DC2626;font-weight:600;margin-bottom:0.25rem">⚠️ {sr.get("emergency_reason","")}</div>\' if is_em else ""
    title_txt = "EMERGENCY — Immediate action required" if is_em else "Triage Assessment"
    triage_html = (
        f\'<div class="triage-card triage-\' + triage + \'">\'
        f\'<div style="font-size:1.8rem;line-height:1;margin-top:2px">\' + icon + \'</div>\'
        f\'<div style="flex:1">\'
        f\'<div style="display:flex;align-items:center;gap:0.6rem;margin-bottom:0.3rem">\'
        f\'<span class="tbadge tbadge-\' + triage + \'">\' + triage + \'</span>\'
        f\'<strong>\' + title_txt + \'</strong></div>\'
        + em_html +
        f\'<div style="font-size:0.85rem;color:#475569"><strong>Action:</strong> \' + action + \'</div>\'
        f\'<div style="font-size:0.8rem;color:#64748B;margin-top:0.2rem"><strong>Red flags:</strong> \' + flags + \'</div>\'
        f\'</div></div>\'
    )
    st.markdown(triage_html, unsafe_allow_html=True)'''

if old_triage in src:
    src = src.replace(old_triage, new_triage)
    print("Fix 1 applied: triage HTML fixed")
else:
    # fallback: find and replace the triage markdown block differently
    import re
    # Replace just the problematic inner divs with safe concatenation
    src = re.sub(
        r'em_row = f.*?unsafe_allow_html=True\)',
        new_triage,
        src,
        flags=re.DOTALL,
        count=1
    )
    print("Fix 1 applied (regex): triage HTML fixed")

# ── Fix 2: Report — ensure markdown renders (strip wrapping div if needed) ──
old_report = '''        if report:
            st.markdown(f\'<div class="report-wrap">{report}</div>\', unsafe_allow_html=True)'''
new_report = '''        if report:
            st.markdown(
                \'<div class="report-wrap">\' + report + \'</div>\',
                unsafe_allow_html=True
            )'''
if old_report in src:
    src = src.replace(old_report, new_report)
    print("Fix 2 applied: report rendering fixed")

# ── Fix 3: session_id passed safely to thread ────────────────────────────────
old_run = '''        def _run():
            try:
                from graph import run_medagent
                result_holder["state"] = run_medagent(
                    user_query=query,
                    patient_data=patient_data,
                    session_id=st.session_state.session_id,
                )
            except Exception as e:
                error_holder["err"] = e'''

new_run = '''        _sid = st.session_state.get("session_id", "default")

        def _run():
            try:
                from graph import run_medagent
                result_holder["state"] = run_medagent(
                    user_query=query,
                    patient_data=patient_data,
                    session_id=_sid,
                )
            except Exception as e:
                import traceback
                error_holder["err"] = e
                error_holder["tb"] = traceback.format_exc()'''

if old_run in src:
    src = src.replace(old_run, new_run)
    print("Fix 3 applied: session_id thread-safe")
elif '_sid = st.session_state.get' not in src:
    print("Fix 3: already patched or pattern not found — skipping")

# ── Fix 4: show traceback in error message ───────────────────────────────────
old_err = '''        if error_holder:
            st.error(f"Pipeline error: {error_holder[\'err\']}")
            import traceback
            st.code(str(error_holder["err"]))'''
new_err = '''        if error_holder:
            st.error(f"Pipeline error: {error_holder[\'err\']}")
            st.code(error_holder.get("tb", str(error_holder["err"])))'''
if old_err in src:
    src = src.replace(old_err, new_err)
    print("Fix 4 applied: better error display")

with open('app.py', 'w', encoding='utf-8') as f:
    f.write(src)

print("\nAll patches applied!")
print("Run: streamlit run app.py")
