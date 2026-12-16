"""Demo 4.3 - Role prompting with system instructions.

Run:  python -m demos.lesson4.d03_role_system

The same user question goes to three different system prompts. The system
prompt is where the APPLICATION (not the end user) sets role, tone, scope
and rules. Users cannot see or override it through the normal UI.
"""
from common.claude import ask, banner
from common.prompts import SYSTEM_PROMPTS

QUESTION = """Here is a function from our expenses service:

def hotel_ok(city, amount):
    limit = 160 if city == "London" else 110
    return amount < limit
"""

for role in ["default", "code_reviewer", "governance_analyst"]:
    banner(f"SYSTEM PROMPT: {role}")
    print(SYSTEM_PROMPTS[role][:120] + "...\n")
    print(ask(QUESTION, system=SYSTEM_PROMPTS[role]))
