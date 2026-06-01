"""
Patch app.py to fix the session_state thread bug.
Run: python patch.py
"""
with open('app.py', 'r', encoding='utf-8') as f:
    src = f.read()

# Fix 1: pass session_id as local var before thread starts
src = src.replace(
    '''        def _run():
            try:
                from graph import run_medagent
                result_holder["state"] = run_medagent(
                    user_query=query,
                    patient_data=patient_data,
                    session_id=st.session_state.session_id,
                )
            except Exception as e:
                error_holder["err"] = e''',
    '''        _session_id = st.session_state.get("session_id", "default")

        def _run():
            try:
                from graph import run_medagent
                result_holder["state"] = run_medagent(
                    user_query=query,
                    patient_data=patient_data,
                    session_id=_session_id,
                )
            except Exception as e:
                error_holder["err"] = e'''
)

# Fix 2: make sure session state is initialized at very top after imports
session_init = '''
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

'''

# Insert after set_page_config block (find the closing paren)
insert_after = 'initial_sidebar_state="collapsed",\n)'
if insert_after in src and '# SESSION STATE' not in src:
    src = src.replace(insert_after, insert_after + '\n' + session_init)

with open('app.py', 'w', encoding='utf-8') as f:
    f.write(src)

print("Patched successfully!")
print("Now run: streamlit run app.py")
