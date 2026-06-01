import re

with open('app.py', 'r', encoding='utf-8') as f:
    content = f.read()

init_code = """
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
"""

# Remove any existing session state blocks
content = re.sub(
    r'# ── Session state.*?st\.session_state\.show_results = False\n',
    '', content, flags=re.DOTALL
)
content = re.sub(
    r'if "session_id" not in st\.session_state:.*?st\.session_state\.show_results = False\n',
    '', content, flags=re.DOTALL
)

# Insert right after set_page_config block
content = content.replace(
    'initial_sidebar_state="collapsed",\n)',
    'initial_sidebar_state="collapsed",\n)' + init_code
)

with open('app.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Done! Now run: streamlit run app.py")