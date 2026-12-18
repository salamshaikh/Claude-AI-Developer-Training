"""Demo 62 - Planning and multi-step execution of a real business task.

Lesson 10, Section D. One request needs four tools with dependencies:
  course_search (price) -> knowledge_search (group discount + cancellation rules)
  -> calculator (5 delegates, 10% discount) -> customer_lookup -> draft_email
Watch Claude state a plan, run steps, and stop when the goal is met.

Run:  python -m demos.lesson10.d62_multi_step_business_task
"""
from agent.loop import Agent
from agent.registry import ToolContext
from agent.tools import build_registry, set_pipeline
from common.claude import banner
from rag.demo_kb import demo_pipeline

set_pipeline(demo_pipeline(quiet=True))
agent = Agent(build_registry(), ToolContext("sam.patel", "account_manager"), verbose=True)
request = ("Customer CUST-1002 wants to send 5 people on the RAG training course. Find the course and "
           "its price, check our group discount and cancellation rules, then calculate the total, then "
           "draft an email to the customer with the quote.")
banner("Request")
print(request)
r = agent.run(request)
banner("Final answer")
print(r.answer)
banner("Execution trace (task state)")
for s in r.steps:
    print(f"  iter {s.iteration}  {s.kind:<5} {s.detail[:90]:<92} {s.status}")
print(r.summary())
