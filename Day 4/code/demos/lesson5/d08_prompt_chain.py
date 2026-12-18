"""Demo 5.2 - Multi-stage prompt chaining workflow.

Run:  python -m demos.lesson5.d08_prompt_chain

Stage 1  extract   : customer complaints -> list of issues        (narrow task)
Stage 2  prioritise: issues -> ranked issues with impact            (uses stage 1 output)
Stage 3  draft     : top issues -> reply email to the customer      (uses stage 2 output)

Between stages the APPLICATION checks the output (a 'gate'). If a gate
fails we stop early instead of passing garbage downstream.
"""
from common.claude import ask, banner

COMPLAINTS = """1. Halden Retail: three late deliveries in September, no proactive updates.
2. Brightwell Pharma: temperature-controlled pallet arrived 9 hours late on 22 Aug.
3. Brightwell Pharma: invoice for August double-charged fuel surcharge.
4. Halden Retail: driver was polite and helpful (positive)."""


def gate(name: str, text: str, must_contain: str) -> str:
    if must_contain.lower() not in text.lower():
        raise SystemExit(f"Gate after {name} failed: expected '{must_contain}'. Output was:\n{text}")
    print(f"[gate ok] {name}")
    return text


banner("STAGE 1 - extract issues")
issues = ask(f"""<instructions>List each distinct PROBLEM in the complaints as one line:
customer | issue | date-if-given. Ignore positive feedback. Wrap the list in <issues> tags.
</instructions>
<complaints>
{COMPLAINTS}
</complaints>""")
print(issues)
gate("extract", issues, "<issues>")

banner("STAGE 2 - prioritise")
ranked = ask(f"""<instructions>Rank these issues by business risk to Aster Freight (consider
contract value: Brightwell GBP 2.1m renewing 31 Jan 2027). For each: rank, issue, impact in one
sentence. Wrap in <ranked> tags.</instructions>
{issues}""")
print(ranked)
gate("prioritise", ranked, "<ranked>")

banner("STAGE 3 - draft customer email (Brightwell only)")
email = ask(f"""<instructions>Write a short, sincere email from the Account Director to
Brightwell Pharma addressing ONLY their issues from the ranked list. Acknowledge, explain the
fix (WMS fix due 15 November), and offer a call. No promises of compensation.
Max 150 words.</instructions>
{ranked}""")
print(email)
