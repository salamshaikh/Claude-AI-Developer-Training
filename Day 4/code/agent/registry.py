"""Tool registry + execution engine + approval queue (Lesson 10, Sections B, E and F).

The model only ever PROPOSES a tool call (a tool_use block). Everything in this file runs in
YOUR application and decides whether that proposal becomes a real action:

    tool_use from Claude
        |  1. known tool?                    -> else error result
        |  2. role allowed to use it?        -> else error result   (authorization)
        |  3. per-run call limit for tool?   -> else error result
        |  4. arguments valid (Pydantic)?    -> else error result   (validation)
        |  5. business rules (in handler)    -> else error result
        |  6. needs human approval?          -> queue it, tell Claude "pending_approval"
        |  7. run with timeout + retries     -> structured result or error result
        v
    tool_result back to Claude   (+ an audit-log line for every step)

Every failure becomes a tool_result with is_error=True instead of an exception, so Claude can
read what went wrong and recover (fix the argument, try another tool, or explain to the user).
"""
from __future__ import annotations

import concurrent.futures
import json
import secrets
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

from pydantic import BaseModel, ValidationError

from common import config
from security.audit import audit


class ToolInputError(ValueError):
    """Bad arguments or a broken business rule: tell Claude, do not retry."""


class TransientToolError(RuntimeError):
    """Temporary failure (network, timeout of a backend): the APPLICATION may retry."""


@dataclass
class ToolContext:
    """Who is running the agent. Comes from authentication, NEVER from the model."""
    user_id: str
    role: str
    access_level: str = "internal"
    run_id: str = ""
    calls_per_tool: dict[str, int] = field(default_factory=dict)


@dataclass
class ToolSpec:
    name: str
    description: str
    input_model: type[BaseModel]
    handler: Callable[[BaseModel, ToolContext], Any]
    roles: set[str]                      # who may use it
    risk: str = "read"                   # read | write | sensitive
    requires_approval: bool = False      # sensitive actions: a human must approve
    max_calls_per_run: int = 5
    timeout_s: float = config.TOOL_TIMEOUT_S
    retries: int = 0                     # retries for TransientToolError only

    def definition(self) -> dict:
        """The JSON tool definition Claude sees. Generated from the Pydantic model, so the schema
        Claude follows and the validation we apply can never drift apart."""
        schema = self.input_model.model_json_schema()
        schema.pop("title", None)
        for prop in schema.get("properties", {}).values():
            prop.pop("title", None)
        schema["additionalProperties"] = False
        return {"name": self.name, "description": self.description, "input_schema": schema}


@dataclass
class ToolOutcome:
    content: Any                 # str (usually JSON) or a list of search_result blocks
    is_error: bool = False
    status: str = "ok"           # ok | error | denied | invalid | pending_approval | limit | timeout
    duration_ms: int = 0


@dataclass
class PendingAction:
    approval_id: str
    tool: str
    arguments: dict
    requested_by: str
    role: str
    run_id: str
    created: str
    status: str = "pending"      # pending | approved | rejected | executed | failed
    decided_by: str | None = None
    result: Any = None


class ApprovalQueue:
    """Human-in-the-loop store. In production: a database table + a notification to approvers."""

    def __init__(self):
        self.items: dict[str, PendingAction] = {}
        self._lock = threading.Lock()

    def add(self, tool: str, args: dict, ctx: ToolContext) -> PendingAction:
        with self._lock:
            pa = PendingAction(f"APR-{secrets.token_hex(4)}", tool, args, ctx.user_id, ctx.role, ctx.run_id,
                               datetime.now(timezone.utc).isoformat(timespec="seconds"))
            self.items[pa.approval_id] = pa
            return pa

    def pending(self) -> list[PendingAction]:
        return [p for p in self.items.values() if p.status == "pending"]


def _jsonable(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump()
    return value


class ToolRegistry:
    def __init__(self, approvals: ApprovalQueue | None = None):
        self.tools: dict[str, ToolSpec] = {}
        self.approvals = approvals or ApprovalQueue()
        self._pool = concurrent.futures.ThreadPoolExecutor(max_workers=4, thread_name_prefix="tool")

    def register(self, spec: ToolSpec) -> None:
        self.tools[spec.name] = spec

    def definitions_for(self, role: str) -> list[dict]:
        """LEAST PRIVILEGE: Claude is only told about tools this user's role may use."""
        return [s.definition() for s in self.tools.values() if role in s.roles]

    # -------------------------------------------------------------- execution
    def execute(self, name: str, raw_input: Any, ctx: ToolContext) -> ToolOutcome:
        started = time.monotonic()
        outcome = self._execute(name, raw_input, ctx)
        outcome.duration_ms = int((time.monotonic() - started) * 1000)
        audit("tool_call", run_id=ctx.run_id, user=ctx.user_id, role=ctx.role, tool=name,
              arguments=json.dumps(raw_input, default=str)[:300], status=outcome.status,
              duration_ms=outcome.duration_ms)
        return outcome

    def _execute(self, name: str, raw_input: Any, ctx: ToolContext) -> ToolOutcome:
        spec = self.tools.get(name)
        if spec is None:
            return ToolOutcome(f"Error: unknown tool '{name}'.", True, "error")
        if ctx.role not in spec.roles:
            return ToolOutcome(f"Error: your role '{ctx.role}' is not permitted to use '{name}'.", True, "denied")
        used = ctx.calls_per_tool.get(name, 0)
        if used >= spec.max_calls_per_run:
            return ToolOutcome(f"Error: '{name}' may be called at most {spec.max_calls_per_run} times per "
                               "request. Use the results you already have.", True, "limit")
        ctx.calls_per_tool[name] = used + 1
        try:
            args = spec.input_model.model_validate(raw_input if isinstance(raw_input, dict) else {})
        except ValidationError as exc:
            problems = "; ".join(f"{'.'.join(map(str, e['loc'])) or 'input'}: {e['msg']}" for e in exc.errors()[:5])
            return ToolOutcome(f"Error: invalid arguments for {name}: {problems}", True, "invalid")

        if spec.requires_approval:
            try:                                               # the handler itself runs only after approval
                precheck = getattr(spec.handler, "precheck", None)
                if precheck:
                    precheck(args, ctx)                        # business rules BEFORE queueing
            except ToolInputError as exc:
                return ToolOutcome(f"Error: {exc}", True, "invalid")
            pa = self.approvals.add(name, args.model_dump(), ctx)
            audit("approval_requested", run_id=ctx.run_id, approval_id=pa.approval_id, tool=name,
                  user=ctx.user_id)
            return ToolOutcome(json.dumps({
                "status": "pending_approval", "approval_id": pa.approval_id,
                "message": "Not executed. A human approver must approve this action first. Tell the user it "
                           "is awaiting approval; do not say it has been done."}), False, "pending_approval")
        return self._run_with_limits(spec, args, ctx)

    def _run_with_limits(self, spec: ToolSpec, args: BaseModel, ctx: ToolContext) -> ToolOutcome:
        attempt = 0
        while True:
            future = self._pool.submit(spec.handler, args, ctx)
            try:
                result = future.result(timeout=spec.timeout_s)
                content = result if isinstance(result, list) else json.dumps(_jsonable(result), default=str)
                return ToolOutcome(content)
            except concurrent.futures.TimeoutError:
                future.cancel()
                err = ToolOutcome(f"Error: '{spec.name}' timed out after {spec.timeout_s}s.", True, "timeout")
            except ToolInputError as exc:
                return ToolOutcome(f"Error: {exc}", True, "invalid")
            except TransientToolError as exc:
                err = ToolOutcome(f"Error: temporary failure in '{spec.name}': {exc}", True, "error")
            except Exception as exc:          # never let a tool crash the agent; never leak a traceback
                return ToolOutcome(f"Error: '{spec.name}' failed unexpectedly ({type(exc).__name__}).", True, "error")
            if attempt >= spec.retries:
                return err
            attempt += 1
            time.sleep(min(0.5 * 2 ** attempt, 4))    # exponential backoff, application-controlled

    # -------------------------------------------------------------- approvals
    def decide(self, approval_id: str, approver: str, approve: bool, approver_role: str = "") -> PendingAction:
        pa = self.approvals.items.get(approval_id)
        if pa is None:
            raise KeyError(approval_id)
        if pa.status != "pending":
            raise ValueError(f"{approval_id} is already {pa.status}")
        if approver == pa.requested_by:
            raise PermissionError("Separation of duties: you cannot approve your own request.")
        pa.decided_by = approver
        if not approve:
            pa.status = "rejected"
        else:
            spec = self.tools[pa.tool]
            ctx = ToolContext(pa.requested_by, pa.role, run_id=pa.run_id)
            outcome = self._run_with_limits(spec, spec.input_model.model_validate(pa.arguments), ctx)
            pa.status = "failed" if outcome.is_error else "executed"
            pa.result = outcome.content
        audit("approval_decision", approval_id=approval_id, tool=pa.tool, approver=approver,
              approver_role=approver_role, decision=pa.status)
        return pa
