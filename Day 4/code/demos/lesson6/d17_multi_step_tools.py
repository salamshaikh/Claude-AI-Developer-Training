"""Demo 6.7 - Multi-step tool-use workflow.

Run:  python -m demos.lesson6.d17_multi_step_tools

The question needs a lookup FIRST (the hotel cap) and a calculation SECOND
(using the number the lookup returned). Claude chains the calls across
iterations of the loop. Watch the iteration counter and the tool_use ids.
The second question may produce two tool calls in ONE response (parallel).
"""
from common.claude import banner
from common.tool_loop import run_tool_loop
from tools.registry import CALCULATOR_TOOL, LOOKUP_TOOL, run_tool

SYSTEM = ("You are Aster Freight's internal assistant. Use company_lookup for policy facts and "
          "calculator for all arithmetic. Never guess policy numbers.")
TOOLS = [LOOKUP_TOOL, CALCULATOR_TOOL]

for question in [
    "Look up our hotel limit outside London, then work out the maximum I can claim for 4 nights in Manchester.",
    "What's the status of the warehouse management system, and what is 82% of 1,250 trucks?",
]:
    banner(f"USER: {question}")
    answer, history = run_tool_loop([{"role": "user", "content": question}], TOOLS, run_tool, system=SYSTEM)
    print(f"\nFINAL ({len(history)} messages in history):\n{answer}")
