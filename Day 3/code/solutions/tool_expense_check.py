"""Reference solution - Tool-use challenge: an expense_check tool for the Lab 3 assistant.

Run:  python -m solutions.tool_expense_check
Test: pytest -q tests/test_expense_check.py
"""
from __future__ import annotations

import json

from common.claude import banner
from common.tool_loop import run_tool_loop
from tools.registry import CALCULATOR_TOOL, LOOKUP_TOOL, run_tool as base_run_tool

# Limits copied from POL-001 in data/company_kb.json. In production, read them from the
# approved source instead of hard-coding them.
HOTEL_CAP_GBP = {"london": 160.0}
HOTEL_CAP_ELSEWHERE_GBP = 110.0
MILEAGE_RATE_GBP = 0.45


class ExpenseError(ValueError):
    """Bad input: reported to Claude as an is_error tool_result."""


EXPENSE_TOOL = {
    "name": "expense_check",
    "description": (
        "Check whether an expense claim is within Aster Freight's expenses policy. "
        "Use for hotel or mileage claims. For hotels give the nightly amount and the city. "
        "For mileage give the miles driven and the amount claimed. Use 0 or an empty string "
        "for fields that do not apply."
    ),
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "category": {"type": "string", "enum": ["hotel", "mileage"]},
            "amount_gbp": {"type": "number", "description": "Amount claimed in GBP (per night for hotels)."},
            "city": {"type": "string", "description": "Hotel city, or empty string for mileage."},
            "miles": {"type": "number", "description": "Miles driven, or 0 for hotels."},
        },
        # Every field required (strict tools): the description says what to send when a field does not apply.
        "required": ["category", "amount_gbp", "city", "miles"],
        "additionalProperties": False,
    },
}


def expense_check(category: str, amount_gbp: float, city: str = "", miles: float = 0) -> dict:
    if category not in {"hotel", "mileage"}:
        raise ExpenseError("category must be 'hotel' or 'mileage'")
    if not isinstance(amount_gbp, (int, float)) or amount_gbp <= 0 or amount_gbp > 100_000:
        raise ExpenseError("amount_gbp must be a positive number below 100,000")
    if category == "hotel":
        if not city.strip():
            raise ExpenseError("city is required for hotel claims")
        cap = HOTEL_CAP_GBP.get(city.strip().lower(), HOTEL_CAP_ELSEWHERE_GBP)
        return {"category": "hotel", "city": city, "claimed_gbp": amount_gbp, "limit_gbp": cap,
                "within_policy": amount_gbp <= cap, "policy": "POL-001"}
    if not isinstance(miles, (int, float)) or miles <= 0 or miles > 10_000:
        raise ExpenseError("miles must be between 0 and 10,000 for mileage claims")
    allowed = round(miles * MILEAGE_RATE_GBP, 2)
    return {"category": "mileage", "miles": miles, "claimed_gbp": amount_gbp, "allowed_gbp": allowed,
            "within_policy": amount_gbp <= allowed, "policy": "POL-001"}


TOOLS = [CALCULATOR_TOOL, LOOKUP_TOOL, EXPENSE_TOOL]
ALLOWED = {t["name"] for t in TOOLS}


def run_tool(name: str, tool_input: dict, allowed: set[str] = ALLOWED) -> tuple[str, bool]:
    """Dispatcher: permission check first, never raises."""
    if name not in allowed:
        return f"Tool '{name}' is not permitted here.", True
    if name != "expense_check":
        return base_run_tool(name, tool_input, allowed)
    try:
        return json.dumps(expense_check(**tool_input)), False
    except ExpenseError as e:
        return f"Invalid input: {e}", True
    except TypeError:
        return "Invalid input: unexpected or missing fields.", True
    except Exception:  # noqa: BLE001 - a tool must never crash the loop
        return "expense_check failed unexpectedly.", True


SYSTEM = ("You are Aster Freight's internal assistant. Use expense_check for any question about "
          "whether a hotel or mileage claim is allowed. Do not do arithmetic yourself.")

if __name__ == "__main__":
    banner("TOOL-USE CHALLENGE - expense_check")
    msgs = [{"role": "user", "content": "I spent GBP 175 on a London hotel, is that allowed?"}]
    answer, msgs = run_tool_loop(msgs, TOOLS, run_tool, system=SYSTEM)
    print(answer)
