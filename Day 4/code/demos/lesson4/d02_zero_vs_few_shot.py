"""Demo 4.2 - Zero-shot versus few-shot prompting.

Run:  python -m demos.lesson4.d02_zero_vs_few_shot

Task: classify helpdesk tickets. Zero-shot relies on the instruction alone.
Few-shot adds worked examples, which pin down the label set, the output
format and the edge cases (e.g. a phishing email is 'security', not 'it').
"""
from common.claude import ask, banner

TICKETS = [
    "I clicked a link in an email and typed my password. Now I'm worried.",
    "Payroll shows the wrong overtime for November.",
    "Monitor flickers sometimes, not urgent.",
]

ZERO_SHOT = """Classify this helpdesk ticket by category and priority.

Ticket: {ticket}"""

FEW_SHOT = """Classify helpdesk tickets. Categories: it, hr, finance, security.
Priorities: low, medium, high. Reply with exactly one line in the format shown.

<examples>
<example>
<ticket>My laptop won't connect to the VPN and I have a client call in 10 minutes.</ticket>
<answer>category=it; priority=high</answer>
</example>
<example>
<ticket>Can I carry over unused holiday into next year?</ticket>
<answer>category=hr; priority=low</answer>
</example>
<example>
<ticket>Someone called claiming to be from IT and asked for my MFA code.</ticket>
<answer>category=security; priority=high</answer>
</example>
</examples>

<ticket>{ticket}</ticket>"""

for ticket in TICKETS:
    banner(f"TICKET: {ticket}")
    print("Zero-shot:", ask(ZERO_SHOT.format(ticket=ticket)))
    print("Few-shot: ", ask(FEW_SHOT.format(ticket=ticket)))
