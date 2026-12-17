"""Demo 46 - Integrating Claude into an EXISTING application without breaking it.

The existing helpdesk code creates tickets. We add AI enrichment (category + suggested reply)
behind a feature flag, with a timeout and a fallback: if Claude is slow or down, the ticket is
still created exactly as before. AI is an enhancement, never a new single point of failure.

Run:  python -m demos.lesson8.d46_integrate_existing_app
      AI_ENRICHMENT=0 python -m demos.lesson8.d46_integrate_existing_app   (flag off)
"""
from __future__ import annotations

import os
from dataclasses import asdict, dataclass, field
from typing import Literal

import anthropic
from pydantic import BaseModel

from common import config
from common.claude import client, text_of
from common.extraction import strict_schema

AI_ENABLED = os.environ.get("AI_ENRICHMENT", "1") == "1"


# ----------------------------------------------------------- the EXISTING app (unchanged contract)
@dataclass
class Ticket:
    id: int
    customer: str
    body: str
    category: str = "uncategorised"
    suggested_reply: str | None = None
    tags: list[str] = field(default_factory=list)


_DB: list[Ticket] = []


def create_ticket(customer: str, body: str) -> Ticket:          # existing function, same signature
    ticket = Ticket(id=len(_DB) + 1, customer=customer, body=body)
    if AI_ENABLED:
        enrich(ticket)                                         # the ONLY new line in the old code path
    _DB.append(ticket)
    return ticket


# ----------------------------------------------------------- the NEW, isolated AI adapter
class Enrichment(BaseModel):
    category: Literal["delivery", "billing", "damage", "sales", "other"]
    suggested_reply: str


def enrich(ticket: Ticket) -> None:
    try:
        r = client.with_options(timeout=20.0, max_retries=1).messages.create(   # tight budget for an inline call
            model=config.MODEL, max_tokens=500, output_config={
                "effort": "low", "format": {"type": "json_schema", "schema": strict_schema(Enrichment)}},
            messages=[{"role": "user", "content": f"<ticket>\n{ticket.body}\n</ticket>\nCategorise and draft a "
                                                  "two-sentence holding reply. Promise nothing specific."}])
        e = Enrichment.model_validate_json(text_of(r))
        ticket.category, ticket.suggested_reply = e.category, e.suggested_reply
        ticket.tags.append("ai-enriched")                      # humans can see AI was involved
    except (anthropic.APIError, ValueError) as err:            # timeout, 5xx, bad JSON ...
        ticket.tags.append("ai-unavailable")                   # degrade gracefully, log, carry on
        print(f"  [enrichment skipped: {type(err).__name__}]")


if __name__ == "__main__":
    print(f"AI enrichment {'ON' if AI_ENABLED else 'OFF'}")
    for cust, body in [("Halden Retail", "Invoice AF-INV-55821 charged next-day on 4 pallets but we booked standard."),
                       ("Speke site", "your driver damaged our loading bay door this morning")]:
        t = create_ticket(cust, body)
        print(asdict(t))
