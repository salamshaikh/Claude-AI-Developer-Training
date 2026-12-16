"""Demo 5: a business workflow. Triage a support ticket, route it in code,
draft a reply, and keep a human in charge of sending it."""
import _path  # noqa: F401
from typing import Literal

from pydantic import BaseModel

from common import FAST_MODEL, MODEL, get_client, text_of


class Triage(BaseModel):
    category: Literal["billing", "technical", "account", "other"]
    urgency: Literal["low", "medium", "high"]
    summary: str


TICKET = ("We were charged twice for our March invoice and our finance close is "
          "tomorrow. Please fix this urgently. - Arjun, Meridian Foods")
ROUTES = {"billing": "Finance Ops", "technical": "L2 Support",
          "account": "Customer Success", "other": "Front Desk"}

client = get_client()

# Step 1: a small, cheap model classifies.
triage = client.messages.parse(
    model=FAST_MODEL, max_tokens=4096, output_format=Triage,
    messages=[{"role": "user", "content": f"Triage this ticket:\n<ticket>{TICKET}</ticket>"}],
).parsed_output
if triage is None:
    raise SystemExit("Triage failed. Send the ticket to a person.")

# Step 2: ordinary code applies the business rule. No AI needed here.
team = ROUTES[triage.category]
print(f"Route to: {team} | urgency: {triage.urgency} | {triage.summary}")

# Step 3: a stronger model drafts the reply.
draft = client.messages.create(
    model=MODEL, max_tokens=4096,
    system=("Draft a short support reply. Do not promise refunds, dates or "
            "actions that the ticket does not confirm."),
    messages=[{"role": "user", "content": f"Team: {team}\n<ticket>{TICKET}</ticket>"}],
)
print("\n--- DRAFT ---\n" + text_of(draft))

# Step 4: human approval.
approved = input("\nSend this draft? (y/N): ").strip().lower() == "y"
print("Marked as approved (nothing is really sent)." if approved else "Held for editing.")
