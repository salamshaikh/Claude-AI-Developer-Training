"""Demo 64 - Conversation state across turns (memory) for an agent.

Lesson 10, Sections A and B. The Agent keeps self.messages between run() calls, so a follow-up
("and that one?") can refer to earlier turns. History is trimmed only at turn boundaries, so a
tool_use is never separated from its tool_result.

Run:  python -m demos.lesson10.d64_conversation_state
"""
from agent.loop import Agent
from agent.registry import ToolContext
from agent.tools import build_registry, set_pipeline
from common.claude import banner
from rag.demo_kb import demo_pipeline

set_pipeline(demo_pipeline(quiet=True))
agent = Agent(build_registry(), ToolContext("demo.user", "support_agent"))
for turn in ["Look up customer CUST-1004. What tier are they?",
             "What first-response time do we owe customers of that tier?",
             "Thanks. Summarise both answers in one sentence."]:
    banner(f"User: {turn}")
    r = agent.run(turn)
    print("Assistant:", r.answer[:400])
    print(f"(messages in history: {len(agent.messages)}; {r.summary()})")
