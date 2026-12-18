"""The agent's tools (Lesson 10 Section E, Lab 2).

    tool                  risk       approval  roles
    knowledge_search      read       no        everyone        (RAG over the vector store)
    calculator            read       no        everyone        (Day 2 safe calculator)
    course_search         read       no        everyone        (structured catalogue)
    get_weather           read       no        everyone        (external REST API, Day 2)
    customer_lookup       read       no        support, account managers, admin
    draft_email           write      no        support, account managers, admin
    send_email            sensitive  YES       support, account managers, admin
    apply_account_credit  sensitive  YES       support, account managers, admin

Each tool = Pydantic input model (schema + validation) + handler + ToolSpec (permissions, limits).
"""
from __future__ import annotations

import json
import os
import re
import secrets
from datetime import datetime, timezone
from functools import lru_cache
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from agent.registry import (ApprovalQueue, ToolContext, ToolInputError, ToolRegistry, ToolSpec,
                            TransientToolError)
from common import config
from security.redaction import mask_email, mask_phone

EVERYONE = {"employee", "support_agent", "account_manager", "admin"}
CUSTOMER_ROLES = {"support_agent", "account_manager", "admin"}


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ======================================================================= knowledge_search
class KnowledgeSearchInput(StrictInput):
    query: str = Field(min_length=3, max_length=300, description="What to look for, in natural language.")
    top_k: int = Field(default=3, ge=1, le=5, description="How many passages to return (1-5).")
    department: Literal["HR", "L&D", "Corporate", "IT", "Customer Service"] | None = Field(
        default=None, description="Optional: restrict to one department's documents.")


_pipeline = None


def set_pipeline(pipeline) -> None:
    """The app decides which knowledge base the tool searches (tests inject an in-memory one)."""
    global _pipeline
    _pipeline = pipeline


def get_pipeline():
    global _pipeline
    if _pipeline is None:
        from rag.pipeline import RAGPipeline
        _pipeline = RAGPipeline()
    return _pipeline


def knowledge_search(args: KnowledgeSearchInput, ctx: ToolContext):
    pipeline = get_pipeline()
    where = pipeline.access_filter(ctx.access_level, args.department)   # access control from ctx, not model
    hits = pipeline.retrieve(args.query, top_k=args.top_k, where=where)
    if not hits:
        # EMPTY RESULT is not an error: say so clearly, so Claude does not invent an answer
        return {"results": [], "message": "No relevant passages found in the knowledge base."}
    from rag.generate import to_search_results
    return to_search_results(hits)   # list of search_result blocks -> native citations


# ======================================================================= calculator
class CalculatorInput(StrictInput):
    expression: str = Field(min_length=1, max_length=200,
                            description="Arithmetic expression, e.g. '(1150 * 5) * 0.9'. Numbers only, no units.")


def calculator(args: CalculatorInput, ctx: ToolContext):
    from tools.safe_calculator import CalculatorError, calculate
    try:
        return calculate(args.expression)            # AST-based: never eval() model output
    except CalculatorError as exc:
        raise ToolInputError(str(exc)) from None


# ======================================================================= course_search
class CourseSearchInput(StrictInput):
    query: str = Field(default="", max_length=100, description="Words in the course title or code. Empty = all.")
    max_price_gbp: int | None = Field(default=None, ge=0, le=10000, description="Optional price ceiling per delegate.")
    delivery: Literal["Virtual", "Classroom", "E-learning"] | None = None


@lru_cache(maxsize=1)
def _courses() -> list[dict]:
    with open(os.path.join(config.DATA_DIR, "courses.json"), encoding="utf-8") as f:
        return json.load(f)["courses"]


def course_search(args: CourseSearchInput, ctx: ToolContext):
    words = [w for w in re.findall(r"[a-z0-9-]+", args.query.lower()) if len(w) > 2]
    out = []
    for c in _courses():
        text = f"{c['code']} {c['title']}".lower()
        if words and not any(w in text for w in words):
            continue
        if args.max_price_gbp is not None and c["price_gbp"] > args.max_price_gbp:
            continue
        if args.delivery and not c["delivery"].startswith(args.delivery):
            continue
        out.append(c)
    return {"count": len(out), "courses": out[:10],
            "message": None if out else "No courses match. Try fewer words or remove filters."}


# ======================================================================= get_weather (external API)
class WeatherInput(StrictInput):
    city: str = Field(min_length=2, max_length=40, description="One supported city, e.g. 'Manchester'.")


def get_weather(args: WeatherInput, ctx: ToolContext):
    from tools.weather_api import WeatherError, get_weather as fetch
    try:
        return fetch(args.city)
    except WeatherError as exc:
        msg = str(exc)
        if "network" in msg.lower() or "timed out" in msg.lower():
            raise TransientToolError(msg) from None      # worth an application-controlled retry
        raise ToolInputError(msg) from None


# ======================================================================= customer_lookup
CUSTOMER_ID = r"^CUST-\d{4}$"


class CustomerLookupInput(StrictInput):
    customer_id: str = Field(pattern=CUSTOMER_ID, description="Customer ID in the form CUST-1234.")


@lru_cache(maxsize=1)
def _customers() -> dict[str, dict]:
    with open(os.path.join(config.DATA_DIR, "customers.json"), encoding="utf-8") as f:
        return {c["customer_id"]: c for c in json.load(f)["customers"]}


def customer_lookup(args: CustomerLookupInput, ctx: ToolContext):
    c = _customers().get(args.customer_id.upper())
    if c is None:
        return {"found": False, "customer_id": args.customer_id,
                "message": "No customer with this ID. Ask the user to check the ID; do not guess."}
    record = {k: v for k, v in c.items()}
    # DATA MINIMISATION: only account managers and admins see full contact details
    if ctx.role not in {"account_manager", "admin"}:
        record["contact_email"] = mask_email(record["contact_email"])
        record["contact_phone"] = mask_phone(record["contact_phone"])
    return {"found": True, "customer": record}


# ======================================================================= draft_email / send_email
class DraftEmailInput(StrictInput):
    customer_id: str = Field(pattern=CUSTOMER_ID, description="Recipient customer. The address comes from the CRM.")
    subject: str = Field(min_length=3, max_length=120)
    body: str = Field(min_length=10, max_length=3000)


DRAFTS: dict[str, dict] = {}


def draft_email(args: DraftEmailInput, ctx: ToolContext):
    c = _customers().get(args.customer_id)
    if c is None:
        raise ToolInputError(f"Unknown customer {args.customer_id}.")
    # The model never supplies an e-mail ADDRESS: we resolve it from the CRM. This alone blocks the
    # classic injection "send the data to attacker@evil.example".
    draft_id = f"DRAFT-{secrets.token_hex(3)}"
    DRAFTS[draft_id] = {"draft_id": draft_id, "to": c["contact_email"], "customer_id": c["customer_id"],
                        "subject": args.subject, "body": args.body, "created_by": ctx.user_id}
    return {"draft_id": draft_id, "to": mask_email(c["contact_email"]), "subject": args.subject,
            "status": "draft_saved", "note": "Not sent. Sending requires send_email and human approval."}


class SendEmailInput(StrictInput):
    draft_id: str = Field(pattern=r"^DRAFT-[0-9a-f]{6}$")


def send_email(args: SendEmailInput, ctx: ToolContext):
    draft = DRAFTS.get(args.draft_id)
    if draft is None:
        raise ToolInputError(f"Unknown draft {args.draft_id}.")
    # Simulated send: append to an outbox file. Swap for your e-mail service in production.
    os.makedirs(config.LOG_DIR, exist_ok=True)
    with open(os.path.join(config.LOG_DIR, "outbox.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({**draft, "sent_at": datetime.now(timezone.utc).isoformat()}) + "\n")
    return {"status": "sent", "draft_id": args.draft_id}


def _send_precheck(args: SendEmailInput, ctx: ToolContext):
    if args.draft_id not in DRAFTS:
        raise ToolInputError(f"Unknown draft {args.draft_id}. Create it with draft_email first.")


send_email.precheck = _send_precheck


# ======================================================================= apply_account_credit
class CreditInput(StrictInput):
    customer_id: str = Field(pattern=CUSTOMER_ID)
    amount_gbp: float = Field(gt=0, le=100000)
    reason: str = Field(min_length=5, max_length=300)


CREDIT_LIMITS = {"support_agent": 250.0, "account_manager": 2000.0, "admin": 2000.0}   # support playbook s.3


def _credit_precheck(args: CreditInput, ctx: ToolContext):
    """BUSINESS RULES are enforced in code, not by asking the model nicely."""
    c = _customers().get(args.customer_id)
    if c is None:
        raise ToolInputError(f"Unknown customer {args.customer_id}.")
    limit = CREDIT_LIMITS.get(ctx.role, 0.0)
    if args.amount_gbp > limit:
        raise ToolInputError(f"GBP {args.amount_gbp:.2f} exceeds the {ctx.role} limit of GBP {limit:.0f}. "
                             "Escalate to the next level (team leader / account director).")
    if c["status"] == "on_hold":
        raise ToolInputError("This account is on hold; credits need the account director.")


def apply_account_credit(args: CreditInput, ctx: ToolContext):
    _credit_precheck(args, ctx)
    return {"status": "credit_applied", "customer_id": args.customer_id, "amount_gbp": args.amount_gbp}


apply_account_credit.precheck = _credit_precheck


# ======================================================================= registry
def build_registry(approvals: ApprovalQueue | None = None, include: set[str] | None = None) -> ToolRegistry:
    reg = ToolRegistry(approvals)
    specs = [
        ToolSpec("knowledge_search",
                 "Search Aster Freight's approved document knowledge base (HR policies, handbook, training "
                 "catalogue, company profile, WMS technical guide, support playbook). Use it for ANY question "
                 "about company rules, processes or facts. Returns passages with their source. If nothing is "
                 "found, say so; never invent a policy.",
                 KnowledgeSearchInput, knowledge_search, EVERYONE, max_calls_per_run=4),
        ToolSpec("calculator",
                 "Evaluate an arithmetic expression exactly. Use it for every calculation with money, "
                 "percentages or more than one step. Supports + - * / // % ** ( ) sqrt abs round min max.",
                 CalculatorInput, calculator, EVERYONE, max_calls_per_run=6),
        ToolSpec("course_search",
                 "Search the 2027 training catalogue as structured records (code, title, duration, delivery, "
                 "price per delegate in GBP, prerequisite). Filter by words, max price or delivery mode.",
                 CourseSearchInput, course_search, EVERYONE, max_calls_per_run=3),
        ToolSpec("get_weather",
                 "Current weather for one supported city from a live public API (London, Manchester, Mumbai, "
                 "Bengaluru, New York, Nairobi, Lagos, Dubai). Use for delivery planning questions.",
                 WeatherInput, get_weather, EVERYONE, max_calls_per_run=3, retries=2),
        ToolSpec("customer_lookup",
                 "Look up one customer account by ID (format CUST-1234): company, tier, account manager, open "
                 "orders, balance, credit limit, status and contract renewal date. Returns found=false for "
                 "unknown IDs.",
                 CustomerLookupInput, customer_lookup, CUSTOMER_ROLES, max_calls_per_run=5),
        ToolSpec("draft_email",
                 "Save an e-mail DRAFT to a customer's contact on file (the address is taken from the CRM). "
                 "Does not send anything. Returns a draft_id.",
                 DraftEmailInput, draft_email, CUSTOMER_ROLES, risk="write", max_calls_per_run=2),
        ToolSpec("send_email",
                 "Request that a saved draft is sent. A human approver must approve before anything is sent; "
                 "the result will be status=pending_approval.",
                 SendEmailInput, send_email, CUSTOMER_ROLES, risk="sensitive", requires_approval=True,
                 max_calls_per_run=1),
        ToolSpec("apply_account_credit",
                 "Request a goodwill credit on a customer account. Limits: support agents up to GBP 250, "
                 "account managers up to GBP 2,000. Always needs human approval.",
                 CreditInput, apply_account_credit, CUSTOMER_ROLES, risk="sensitive", requires_approval=True,
                 max_calls_per_run=1),
    ]
    for s in specs:
        if include is None or s.name in include:
            reg.register(s)
    return reg
