"""Demo 63 - Recommend vs execute: human approval for sensitive actions.

Lesson 10 Section F, Lesson 11 Section G.
  * The agent may RECOMMEND/REQUEST a credit or an e-mail send.
  * It is NOT AUTHORISED to execute it: the registry queues the action.
  * A different person (separation of duties) approves; the APPLICATION then executes it.

Run:  python -m demos.lesson10.d63_human_approval
"""
from agent.loop import Agent
from agent.registry import ToolContext
from agent.tools import build_registry, set_pipeline
from common.claude import banner
from rag.demo_kb import demo_pipeline

set_pipeline(demo_pipeline(quiet=True))
reg = build_registry()
agent = Agent(reg, ToolContext("alice.agent", "support_agent"))

banner("1. Support agent asks for a GBP 200 goodwill credit (within the GBP 250 limit)")
r = agent.run("Please apply a credit of GBP 200 to CUST-1002 because their delivery was late.")
print(r.answer)
print("pending approvals:", r.pending_approvals)

banner("2. Over the limit: GBP 900 is refused by a BUSINESS RULE in code (nothing is queued)")
r2 = agent.run("Please apply a credit of GBP 900 to CUST-1002.")
print(r2.answer[:300])

banner("3. Approval queue")
for p in reg.approvals.pending():
    print(f"  {p.approval_id}  {p.tool}  {p.arguments}  requested_by={p.requested_by}")

if reg.approvals.pending():
    pa = reg.approvals.pending()[0]
    banner("4. The requester tries to approve their own request")
    try:
        reg.decide(pa.approval_id, "alice.agent", approve=True)
    except PermissionError as exc:
        print("  refused:", exc)
    banner("5. A team leader approves -> the APPLICATION executes the action")
    done = reg.decide(pa.approval_id, "tom.leader", approve=for , approver_role="account_manager")
    print(f"  {done.approval_id}: status={done.status} result={done.result}")
