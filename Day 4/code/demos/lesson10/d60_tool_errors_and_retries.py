"""Demo 60 - Validation errors, empty results, transient failures, retries and timeouts.

Lesson 10, Sections C and E. We call the registry DIRECTLY (no model) so every case is
deterministic. In a real run these outcomes go back to Claude as tool_result blocks.

Run:  python -m demos.lesson10.d60_tool_errors_and_retries
"""
import time

from pydantic import BaseModel

from agent.registry import ToolContext, ToolSpec, TransientToolError
from agent.tools import build_registry
from common.claude import banner

reg = build_registry()
ctx = ToolContext("demo.user", "support_agent")

cases = [
    ("valid call", "customer_lookup", {"customer_id": "CUST-1002"}),
    ("EMPTY result (unknown id)", "customer_lookup", {"customer_id": "CUST-9999"}),
    ("INVALID format", "customer_lookup", {"customer_id": "1002"}),
    ("EXTRA field (schema forbids)", "customer_lookup", {"customer_id": "CUST-1002", "admin": True}),
    ("unsafe calculator input", "calculator", {"expression": "__import__('os').system('dir')"}),
    ("tool not allowed for role", "send_email", {"draft_id": "DRAFT-abcdef"}),
    ("unknown tool", "delete_database", {}),
]
ctx_employee = ToolContext("demo.employee", "employee")
for label, tool, args in cases:
    use_ctx = ctx_employee if tool == "send_email" else ctx
    o = reg.execute(tool, args, use_ctx)
    print(f"{label:<30} status={o.status:<9} error={o.is_error!s:<5} {str(o.content)[:110]}")

banner("Transient failure: application-controlled retry with backoff")
attempts = {"n": 0}


class PingInput(BaseModel):
    host: str


def flaky(args, ctx):
    attempts["n"] += 1
    if attempts["n"] < 3:
        raise TransientToolError("connection reset")
    return {"host": args.host, "status": "reachable", "attempts": attempts["n"]}


def slow(args, ctx):
    time.sleep(3)
    return {"never": "returned"}


reg.register(ToolSpec("ping", "Check a host.", PingInput, flaky, {"support_agent"}, retries=2))
reg.register(ToolSpec("slow_report", "Slow report.", PingInput, slow, {"support_agent"}, timeout_s=1))
print(reg.execute("ping", {"host": "wms"}, ctx).content)
banner("Timeout: the tool is abandoned after 1 s")
o = reg.execute("slow_report", {"host": "x"}, ctx)
print(o.status, o.content)

banner("Per-run call limit: customer_lookup allows 5 calls per request")
for i in range(6):
    o = reg.execute("customer_lookup", {"customer_id": "CUST-1001"}, ctx)
print("6th call:", o.status, o.content[:100])
