"""Tool definitions (what Claude sees) + dispatcher (what your app runs).

Keeping the JSON schema and the Python function side by side in one registry
is the single most useful pattern for real tool-use apps.
"""
from __future__ import annotations

import json

from tools.info_lookup import LookupError_, lookup
from tools.safe_calculator import CalculatorError, calculate
from tools.weather_api import WeatherError, get_weather

CALCULATOR_TOOL = {
    "name": "calculator",
    "description": (
        "Evaluate an arithmetic expression exactly. Use this for ANY calculation "
        "involving money, percentages or more than one step, instead of doing "
        "maths in your head. Supports + - * / // % ** parentheses and the "
        "functions sqrt, abs, round, log10, min, max. Input is a single "
        "expression such as '18.4 * 1.06'. It does not know units or currencies."
    ),
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "expression": {"type": "string",
                           "description": "Arithmetic expression, e.g. '(19.0 - 18.4) / 19.0 * 100'"}
        },
        "required": ["expression"],
        "additionalProperties": False,
    },
}

LOOKUP_TOOL = {
    "name": "company_lookup",
    "description": (
        "Search Aster Freight's approved internal knowledge base. Use it whenever "
        "the user asks about a company policy, an internal system's status or a "
        "team contact. Returns JSON with matching records. If count is 0, tell "
        "the user nothing was found; never invent a policy."
    ),
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "collection": {"type": "string", "enum": ["policies", "systems", "contacts"],
                           "description": "Which dataset to search."},
            "query": {"type": "string", "description": "Keywords, e.g. 'hotel expenses limit'."},
            "max_results": {"type": "integer", "description": "1 to 5. Default 3."},
        },
        "required": ["collection", "query", "max_results"],
        "additionalProperties": False,
    },
}

WEATHER_TOOL = {
    "name": "get_weather",
    "description": (
        "Get the current weather for one supported city from a live public API. "
        "Supported cities: London, Manchester, Mumbai, Bengaluru, New York, "
        "Nairobi, Lagos, Dubai. Use for delivery planning questions."
    ),
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {"city": {"type": "string", "description": "City name"}},
        "required": ["city"],
        "additionalProperties": False,
    },
}

# name -> (python function, exceptions that mean "bad input, tell Claude")
_HANDLERS = {
    "calculator": (lambda a: calculate(a["expression"]), CalculatorError),
    "company_lookup": (lambda a: lookup(a["collection"], a["query"], a.get("max_results", 3)), LookupError_),
    "get_weather": (lambda a: get_weather(a["city"]), WeatherError),
}

# Permission control: the app decides which tools a given user/session may use.
DEFAULT_ALLOWED = {"calculator", "company_lookup", "get_weather"}


def run_tool(name: str, tool_input: dict, allowed: set[str] = DEFAULT_ALLOWED) -> tuple[str, bool]:
    """Execute one tool call. Returns (content_for_tool_result, is_error).

    Errors are RETURNED to Claude with is_error=True rather than raised, so
    Claude can apologise, fix its input, or try another approach.
    """
    if name not in _HANDLERS:
        return f"Error: unknown tool '{name}'.", True
    if name not in allowed:
        return f"Error: tool '{name}' is not permitted for this user.", True
    if not isinstance(tool_input, dict):
        return "Error: tool input must be a JSON object.", True
    func, input_error = _HANDLERS[name]
    try:
        return json.dumps(func(tool_input)), False
    except KeyError as exc:
        return f"Error: missing required field {exc}.", True
    except input_error as exc:
        return f"Error: {exc}", True
    except Exception as exc:  # never let a tool crash the whole conversation
        return f"Error: tool failed unexpectedly ({type(exc).__name__}).", True
