"""Demo 61 - Maximum tool calls, iterations, token and cost budgets.

Lesson 10, Sections C and F. Deliberately tiny limits so they trip. When a limit trips, the loop
asks Claude ONE more time with tool_choice={"type": "none"} for a best-effort summary.

Run:  python -m demos.lesson10.d61_limits_and_budgets
"""
from agent.loop import Agent, AgentLimits
from agent.registry import ToolContext
from agent.tools import build_registry, set_pipeline
from common.claude import banner
from rag.demo_kb import demo_pipeline

set_pipeline(demo_pipeline(quiet=True))
task = ("Look up CUST-1001, then CUST-1002, then check the goodwill credit rules, then work out "
        "10% of each customer's balance.")

for label, limits in [
        ("max_tool_calls=1", AgentLimits(max_tool_calls=1)),
        ("max_iterations=1", AgentLimits(max_iterations=1)),
        ("max_total_tokens=1 (trips after the first model call)", AgentLimits(max_total_tokens=1)),
        ("max_cost_usd=0.00001 (trips after the first model call)", AgentLimits(max_cost_usd=0.00001))]:
    banner(label)
    agent = Agent(build_registry(), ToolContext("demo.user", "account_manager"), limits=limits)
    r = agent.run(task)
    print("stop:", r.stop)
    print("answer:", r.answer[:250])
    print(r.summary())
print("\nBudgets are checked BEFORE each model call; a budget stop does not call the model again.")
