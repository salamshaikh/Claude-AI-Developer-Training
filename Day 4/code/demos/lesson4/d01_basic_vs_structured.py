"""Demo 4.1 - Basic prompt versus well-structured prompt.

Run from the code/ folder:   python -m demos.lesson4.d01_basic_vs_structured
Prerequisites: ANTHROPIC_API_KEY set; pip install -r requirements.txt

What to point out:
  * The basic prompt gives Claude no audience, length, format or source rules,
    so it has to guess and the result varies run to run.
  * The structured prompt states role, task, audience, constraints and output
    format, and separates the data with XML tags.
"""
from common.claude import ask, banner
from common.config import DATA_DIR

report = open(f"{DATA_DIR}/business_report.txt", encoding="utf-8").read()

BASIC = f"Summarise this.\n\n{report}"

STRUCTURED = f"""You are briefing the Chief Operating Officer of a logistics company,
who has two minutes before a board meeting.

<task>
Summarise the quarterly report below.
</task>

<requirements>
- Start with one sentence on overall performance against target.
- Then exactly three bullet points: the biggest problem, its business impact
  (with the figures from the report), and the decision needed.
- Maximum 90 words. Use only facts from the report; do not speculate.
</requirements>

<report>
{report}
</report>"""

banner("BASIC PROMPT")
print(ask(BASIC))

banner("STRUCTURED PROMPT")
print(ask(STRUCTURED))
