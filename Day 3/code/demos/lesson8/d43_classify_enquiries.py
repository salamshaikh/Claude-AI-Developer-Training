"""Demo 43 - Classification + extraction app: triage incoming customer enquiries.

For each enquiry: category, urgency, customer details, order IDs -> validated in Python ->
routed to a team queue. Low-confidence or invalid results go to a human.

Run:  python -m demos.lesson8.d43_classify_enquiries
"""
import json
import re
from collections import Counter
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from common import config
from common.claude import banner
from common.extraction import ExtractionFailed, extract

ROUTES = {"delivery_status": "customer-service", "new_business": "sales", "billing": "accounts-receivable",
          "damage_or_complaint": "claims", "compliance_request": "governance", "other": "manual-review"}


class Customer(BaseModel):
    name: str | None
    company: str | None
    email: str | None
    phone: str | None


class Triage(BaseModel):
    category: Literal["delivery_status", "new_business", "billing", "damage_or_complaint",
                      "compliance_request", "other"]
    urgency: Literal["high", "normal", "low"]
    confidence: Literal["high", "medium", "low"]
    customer: Customer
    order_or_invoice_ids: list[str]
    summary: str = Field(description="One line, max 20 words")


EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.I)


def validate(t: Triage, original: str) -> list[str]:
    problems = []
    if t.customer.email and not EMAIL.match(t.customer.email):
        problems.append(f"bad email {t.customer.email!r}")
    for ident in t.order_or_invoice_ids:            # every ID must literally appear in the enquiry
        if ident not in original:
            problems.append(f"ID {ident} not in original text (hallucinated?)")
    if t.confidence == "low":
        problems.append("low confidence")
    return problems


enquiries = json.loads(Path(config.SAMPLES_DIR, "customer_enquiries.json").read_text(encoding="utf-8"))
queues = Counter()
for e in enquiries:
    try:
        t, _ = extract(Triage, [{"type": "text", "text": f"<enquiry channel=\"{e['channel']}\">\n{e['text']}\n</enquiry>"}],
                       "Triage this customer enquiry. Urgency high = delivery today at risk, damage, or angry customer.",
                       max_tokens=800)
    except ExtractionFailed:
        queues["manual-review"] += 1
        print(f"{e['id']}: extraction failed -> manual-review")
        continue
    problems = validate(t, e["text"])
    queue = "manual-review" if problems else ROUTES[t.category]
    queues[queue] += 1
    banner(f"{e['id']} -> {queue}")
    print(f"{t.category} | urgency {t.urgency} | conf {t.confidence} | {t.summary}")
    print(f"customer: {t.customer.model_dump(exclude_none=True)} ids: {t.order_or_invoice_ids}")
    if problems:
        print("validation:", "; ".join(problems))
banner("Queue totals")
print(dict(queues))
