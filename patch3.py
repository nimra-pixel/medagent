"""
patch3.py — fixes agents returning empty results
Cause: Groq/Llama returns JSON with extra text, supervisor fails to parse → agents_to_run = []
Run: python patch3.py
"""
import os

# ── Fix supervisor.py ─────────────────────────────────────────────────────────
sup_path = os.path.join('agents', 'supervisor.py')
with open(sup_path, 'r', encoding='utf-8') as f:
    src = f.read()

old_parse = '''    try:
        result = json.loads(response.content)
        agents = result.get("agents_to_run", ["diagnosis"])
        # Always add drug_check if medications present
        if patient.get("current_medications") and "drug_check" not in agents:
            agents.append("drug_check")
        return {
            **state,
            "intent": result.get("intent", "general"),
            "agents_to_run": agents,
        }
    except (json.JSONDecodeError, Exception):
        return {
            **state,
            "intent": "multi",
            "agents_to_run": ["diagnosis", "treatment", "drug_check"],
        }'''

new_parse = '''    try:
        # Groq/Llama sometimes wraps JSON in markdown or adds extra text
        import re as _re
        raw = response.content.strip()
        # Extract JSON object from response
        match = _re.search(r'\{.*\}', raw, _re.DOTALL)
        if match:
            result = json.loads(match.group())
        else:
            result = json.loads(raw)
        agents = result.get("agents_to_run", ["diagnosis", "treatment"])
        if not agents:
            agents = ["diagnosis", "treatment"]
        # Always add drug_check if medications present
        if patient.get("current_medications") and "drug_check" not in agents:
            agents.append("drug_check")
        # Always run at least diagnosis + treatment
        if "diagnosis" not in agents:
            agents.append("diagnosis")
        if "treatment" not in agents:
            agents.append("treatment")
        return {
            **state,
            "intent": result.get("intent", "multi"),
            "agents_to_run": agents,
        }
    except (json.JSONDecodeError, Exception) as e:
        print(f"[Supervisor] JSON parse failed: {e} — defaulting to all agents")
        return {
            **state,
            "intent": "multi",
            "agents_to_run": ["diagnosis", "treatment", "drug_check"],
        }'''

if old_parse in src:
    src = src.replace(old_parse, new_parse)
    print("✓ supervisor.py: JSON parsing fixed")
else:
    # Fallback: just force always run all agents
    old_fallback = '"agents_to_run": ["diagnosis", "treatment", "drug_check"],'
    if old_fallback in src:
        print("✓ supervisor.py: fallback already sets all agents")
    else:
        print("⚠ supervisor.py: pattern not found — manually fixing")
        # Force the return to always include all agents
        src = src.replace(
            '"agents_to_run": ["diagnosis"],',
            '"agents_to_run": ["diagnosis", "treatment", "drug_check"],'
        )

with open(sup_path, 'w', encoding='utf-8') as f:
    f.write(src)

# ── Fix all agent JSON parsers for Groq/Llama ────────────────────────────────
agent_files = [
    os.path.join('agents', 'diagnosis_agent.py'),
    os.path.join('agents', 'treatment_agent.py'),
    os.path.join('agents', 'drug_agent.py'),
    os.path.join('agents', 'safety_agent.py'),
]

for path in agent_files:
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()

    old_json = '        result = json.loads(response.content)'
    new_json = '''        # Extract JSON from Groq/Llama response (may have extra text)
        import re as _re
        _raw = response.content.strip()
        _match = _re.search(r\'\\{.*\\}\', _raw, _re.DOTALL)
        result = json.loads(_match.group() if _match else _raw)'''

    if old_json in content and '_re.search' not in content:
        content = content.replace(old_json, new_json)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"✓ {path}: JSON parsing fixed")
    else:
        print(f"  {path}: already fixed or pattern not found")

# ── Fix route_after_classify to always go to run_agents ──────────────────────
with open(sup_path, 'r', encoding='utf-8') as f:
    src = f.read()

old_route = '''def route_after_classify(state: MedAgentState) -> str:
    """LangGraph conditional edge: decides next node after supervisor_classify."""
    safety = state.get("safety_result")
    if safety and safety.get("is_emergency"):
        return "emergency_exit"
    agents = state.get("agents_to_run", [])
    if not agents:
        return "synthesize"
    return "run_agents"'''

new_route = '''def route_after_classify(state: MedAgentState) -> str:
    """LangGraph conditional edge: decides next node after supervisor_classify."""
    safety = state.get("safety_result")
    if safety and safety.get("is_emergency"):
        return "emergency_exit"
    # Always run agents — never skip to synthesize with empty results
    agents = state.get("agents_to_run", [])
    if not agents:
        # Force all agents if routing failed
        state["agents_to_run"] = ["diagnosis", "treatment", "drug_check"]
    return "run_agents"'''

if old_route in src:
    src = src.replace(old_route, new_route)
    with open(sup_path, 'w', encoding='utf-8') as f:
        f.write(src)
    print("✓ supervisor.py: route fixed — will always run agents")
else:
    print("  route function: pattern not found — check manually")

print("\n✅ All patches applied!")
print("Run: streamlit run app.py")
