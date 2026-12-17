"""A calculator that is safe to expose to an LLM.

NEVER use eval() on model output: eval("__import__('os').system('rm -rf /')")
would run. We parse the expression into a syntax tree and allow only numbers
and a short list of arithmetic operators and functions.
"""
from __future__ import annotations

import ast
import math
import operator

MAX_LEN = 200            # reject absurdly long input
MAX_EXPONENT = 1000      # stop 9**9**9 style resource attacks

_BIN_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod, ast.Pow: operator.pow,
}
_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_FUNCS = {"sqrt": math.sqrt, "abs": abs, "round": round, "log10": math.log10,
          "min": min, "max": max}
_CONSTS = {"pi": math.pi, "e": math.e}


class CalculatorError(ValueError):
    """Raised for any input the calculator refuses to evaluate."""


def _eval(node):
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.Name) and node.id in _CONSTS:
        return _CONSTS[node.id]
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > MAX_EXPONENT:
            raise CalculatorError("Exponent too large.")
        return _BIN_OPS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval(node.operand))
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id in _FUNCS and not node.keywords):
        return _FUNCS[node.func.id](*[_eval(a) for a in node.args])
    raise CalculatorError(f"Unsupported element: {type(node).__name__}")


def calculate(expression: str) -> dict:
    """Validate and evaluate an arithmetic expression. Returns a dict for the tool_result."""
    if not isinstance(expression, str) or not expression.strip():
        raise CalculatorError("Expression must be a non-empty string.")
    if len(expression) > MAX_LEN:
        raise CalculatorError(f"Expression longer than {MAX_LEN} characters.")
    cleaned = expression.replace("^", "**").replace(",", "")
    try:
        tree = ast.parse(cleaned, mode="eval")
    except SyntaxError as exc:
        raise CalculatorError(f"Not a valid expression: {exc.msg}") from None
    try:
        value = _eval(tree)
    except CalculatorError:
        raise
    except ZeroDivisionError:
        raise CalculatorError("Division by zero.") from None
    except (OverflowError, ValueError, TypeError) as exc:
        raise CalculatorError(f"Math error: {exc}") from None
    if isinstance(value, float):
        value = round(value, 10)
    return {"expression": expression, "result": value}


if __name__ == "__main__":
    for expr in ["2 + 3 * 4", "18.4 * 1.06", "sqrt(144) / 3", "__import__('os')", "1/0"]:
        try:
            print(expr, "->", calculate(expr))
        except CalculatorError as err:
            print(expr, "-> REFUSED:", err)
