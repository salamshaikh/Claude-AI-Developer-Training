"""Demo 59 - Several tool requests in one turn, answered together.

Lesson 10, Section C. Claude may return several tool_use blocks in one response. Execute each one
and return ALL tool_result blocks in ONE user message (splitting them across messages teaches
Claude to stop making parallel calls).

Run:  python -m demos.lesson10.d59_parallel_tool_calls
"""
from agent.loop import Agent
from agent.registry import ToolContext
from agent.tools import build_registry, set_pipeline
from common.claude import banner
from rag.demo_kb import demo_pipeline

set_pipeline(demo_pipeline())
agent = Agent(build_registry(), ToolContext("demo.user", "account_manager"), verbose=True)
banner("Two independent lookups -> expect two tool_use blocks in one response")
result = agent.run("Compare customers CUST-1001 and CUST-1004: which one is over its credit limit?")
banner("Answer")
print(result.answer)
print(result.summary())
