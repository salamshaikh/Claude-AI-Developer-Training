"""Demo 6.3 + 6.4 - Define a calculator tool and watch Claude REQUEST a call.

Run:  python -m demos.lesson6.d15_calculator_tool_request

This script stops after the first response on purpose, so you can inspect
what Claude sends back: stop_reason == "tool_use" and a tool_use block with
an id, a name and an input that matches our input_schema.
Claude has NOT calculated anything. It is asking our app to do it.
"""
import json

from common.claude import banner, create_message
from tools.registry import CALCULATOR_TOOL

banner("TOOL DEFINITION SENT TO CLAUDE")
print(json.dumps(CALCULATOR_TOOL, indent=2))

QUESTION = "Q3 revenue was GBP 18.4m against a GBP 19.0m target. By what percentage did we miss?"
response = create_message(tools=[CALCULATOR_TOOL],
                          messages=[{"role": "user", "content": QUESTION}])

banner("CLAUDE'S RESPONSE")
print("stop_reason:", response.stop_reason)
for block in response.content:
    if block.type == "text":
        print(f"[text]     {block.text!r}")
    elif block.type == "tool_use":
        print(f"[tool_use] id={block.id}\n           name={block.name}\n           input={json.dumps(block.input)}")
    else:
        print(f"[{block.type}] (not shown)")

print("\nIf stop_reason is 'end_turn', Claude decided it did not need the tool.\n"
      "Make the tool description say WHEN to use it, then try again.")
