"""Offline unit tests: no API key, no network. Run: python -m pytest -q"""
import json

import pytest

from common.prompts import get_template
from knowledge_assistant.schemas import Answer, strict_schema
from knowledge_assistant.validation import InputRejected, validate_path, validate_question
from tools.info_lookup import LookupError_, lookup
from tools.registry import run_tool
from tools.safe_calculator import CalculatorError, calculate


@pytest.mark.parametrize("expr,expected", [("2+3*4", 14), ("(19.0-18.4)/19.0*100", 3.1578947368),
                                           ("sqrt(144)", 12.0), ("2^10", 1024), ("1,250 * 0.82", 1025.0)])
def test_calculator_ok(expr, expected):
    assert calculate(expr)["result"] == pytest.approx(expected)


@pytest.mark.parametrize("expr", ["__import__('os').system('ls')", "open('x')", "1/0", "9**99999",
                                  "", "a" * 300, "2 +", "[1,2]"])
def test_calculator_rejects(expr):
    with pytest.raises(CalculatorError):
        calculate(expr)


def test_lookup_structured():
    out = lookup("policies", "hotel limit")
    assert out["count"] >= 1 and out["results"][0]["id"] == "POL-001"
    with pytest.raises(LookupError_):
        lookup("payroll", "salaries")


def test_run_tool_errors_are_returned_not_raised():
    content, is_error = run_tool("calculator", {"expression": "1/0"})
    assert is_error and "Division by zero" in content
    content, is_error = run_tool("delete_database", {})
    assert is_error and "unknown tool" in content
    content, is_error = run_tool("get_weather", {"city": "London"}, allowed={"calculator"})
    assert is_error and "not permitted" in content
    content, is_error = run_tool("calculator", {"expression": "6*7"})
    assert not is_error and json.loads(content)["result"] == 42


def test_template_validation():
    tpl = get_template("summarise")
    assert set(tpl.required) == {"audience", "document", "max_words"}
    with pytest.raises(ValueError):
        tpl.render(document="x", audience="y")


def test_input_validation():
    assert validate_question("  hello ") == "hello"
    for bad in ["", "x" * 3000, "my key sk-ant-api03-abcdefghijklmnop"]:
        with pytest.raises(InputRejected):
            validate_question(bad)
    with pytest.raises(InputRejected):
        validate_path("../../etc/passwd.txt")


def test_strict_schema_shape():
    s = strict_schema(Answer)
    assert s["additionalProperties"] is False
    assert set(s["required"]) == set(s["properties"])
