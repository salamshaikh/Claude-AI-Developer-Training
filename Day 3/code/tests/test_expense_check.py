import json

import pytest

# Trainer-only: skipped when the solutions/ folder has been removed for participants.
_mod = pytest.importorskip("solutions.tool_expense_check")
expense_check, run_tool = _mod.expense_check, _mod.run_tool


def test_london_hotel_over_cap():
    r = expense_check("hotel", 175, "London", 0)
    assert r["limit_gbp"] == 160 and r["within_policy"] is False


def test_mileage_within_policy():
    r = expense_check("mileage", 171, "", 380)
    assert r["allowed_gbp"] == 171.0 and r["within_policy"] is True


def test_bad_input_is_error_not_crash():
    content, is_error = run_tool("expense_check", {"category": "hotel", "amount_gbp": -5, "city": "", "miles": 0})
    assert is_error and "Invalid input" in content


def test_tool_not_offered_is_refused():
    content, is_error = run_tool("expense_check", {"category": "hotel", "amount_gbp": 50, "city": "Leeds", "miles": 0},
                                 allowed={"calculator"})
    assert is_error and "not permitted" in content


def test_dispatch_returns_json():
    content, is_error = run_tool("expense_check", {"category": "hotel", "amount_gbp": 100, "city": "Leeds", "miles": 0})
    assert not is_error and json.loads(content)["within_policy"] is True
