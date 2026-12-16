"""Demo 6.5 + 6.6 - Execute the tool in Python and return the result to Claude.

Run:  python -m demos.lesson6.d16_execute_and_return

One complete round trip written out by hand (no loop helper), so every
message is visible:

  request 1: user question + tools           -> Claude: tool_use (id=toolu_...)
  our code : run calculate(expression)        -> result dict
  request 2: question + Claude's tool_use + our tool_result(tool_use_id=...)
             -> Claude: final answer, stop_reason end_turn
"""
import json

from common.claude import banner, create_message, text_of
from tools.registry import CALCULATOR_TOOL
from tools.safe_calculator import CalculatorError, calculate

messages = [{"role": "user", "content":
             "Q3 revenue was GBP 18.4m against a GBP 19.0m target. By what percentage did we miss?"}]

r1 = create_message(tools=[CALCULATOR_TOOL], messages=messages)
print("request 1 stop_reason:", r1.stop_reason)
if r1.stop_reason != "tool_use":
    raise SystemExit("Claude answered without the tool:\n" + text_of(r1))

tool_use = next(b for b in r1.content if b.type == "tool_use")
print(f"Claude asked for: {tool_use.name}({json.dumps(tool_use.input)})")

# --- OUR application executes the tool, with validation --------------------
try:
    result = json.dumps(calculate(tool_use.input["expression"]))
    is_error = False
except (CalculatorError, KeyError) as err:
    result, is_error = f"Error: {err}", True
print("Our code computed:", result)

# --- send the result back -------------------------------------------------
messages.append({"role": "assistant", "content": r1.content})          # includes the tool_use block
messages.append({"role": "user", "content": [{
    "type": "tool_result",
    "tool_use_id": tool_use.id,        # MUST match the id Claude gave us
    "content": result,
    "is_error": is_error,
}]})

r2 = create_message(tools=[CALCULATOR_TOOL], messages=messages)
banner(f"FINAL ANSWER (stop_reason={r2.stop_reason})")
print(text_of(r2))

banner("THE MESSAGE HISTORY WE SENT IN REQUEST 2")
for m in messages:
    kinds = [m["content"]] if isinstance(m["content"], str) else [getattr(b, "type", None) or b["type"] for b in m["content"]]
    print(f"{m['role']:<9} {kinds}")
