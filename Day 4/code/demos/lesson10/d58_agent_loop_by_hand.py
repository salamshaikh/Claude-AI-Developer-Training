"""Demo 58 - The agent loop written out by hand, with the raw requests and responses.

Lesson 10, Sections B and C. ONE tool (calculator), no helpers, so every step is visible:
  Claude REQUESTS a tool (tool_use block)  ->  OUR CODE executes it  ->  we send a tool_result.
Claude never runs the calculator itself.

Run:  python -m demos.lesson10.d58_agent_loop_by_hand
"""
import json

from common.claude import banner, safe_call
from tools.safe_calculator import CalculatorError, calculate

TOOLS = [{
    "name": "calculator",
    "description": "Evaluate an arithmetic expression exactly. Use for every calculation.",
    "strict": True,   # Claude's tool input is guaranteed to match the schema
    "input_schema": {"type": "object", "properties": {"expression": {"type": "string"}},
                     "required": ["expression"], "additionalProperties": False},
}]
messages = [{"role": "user", "content": "5 delegates on a GBP 1,150 course with a 10% group discount: total cost?"}]
MAX_ITERATIONS = 5                                      # ALWAYS bound the loop

for iteration in range(1, MAX_ITERATIONS + 1):
    banner(f"Iteration {iteration}: send {len(messages)} message(s) + tool definitions")
    response = safe_call(messages=messages, tools=TOOLS, max_tokens=1000)
    print("stop_reason:", response.stop_reason)
    for b in response.content:
        if b.type == "text":
            print("  text     :", b.text[:200])
        elif b.type == "tool_use":
            print(f"  tool_use : id={b.id} name={b.name} input={json.dumps(b.input)}   <- a REQUEST only")
    messages.append({"role": "assistant", "content": response.content})   # keep the tool_use blocks

    if response.stop_reason != "tool_use":
        banner("Final answer")
        print("".join(b.text for b in response.content if b.type == "text"))
        break

    results = []
    for b in response.content:
        if b.type != "tool_use":
            continue
        try:
            output, is_error = json.dumps(calculate(b.input["expression"])), False   # OUR code runs it
        except CalculatorError as exc:
            output, is_error = f"Error: {exc}", True
        print(f"  app executed calculator -> {output}")
        results.append({"type": "tool_result", "tool_use_id": b.id, "content": output, "is_error": is_error})
    messages.append({"role": "user", "content": results})               # all results in ONE message
else:
    print("Stopped: iteration limit reached.")
