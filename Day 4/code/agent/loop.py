"""The bounded agent loop (Lesson 10, Sections B, C and F; Lab 2).

    user request
       |
       v
  +--> Claude (Messages API: system + history + tool definitions for this ROLE)
  |       |
  |   stop_reason?
  |     end_turn  -------------------------------------------> final answer (+ guardrails)
  |     tool_use  -> for EACH tool_use block:
  |                    limits? duplicate? -> registry.execute() (validate, authorize,
  |                                          approve?, timeout, retry, audit)
  |                  ALL tool_result blocks -> ONE user message
  |     max_tokens / refusal  -------------------------------> stop with a clear message
  |       |
  +-------+   (until a limit trips: iterations, tool calls, tokens, cost, wall-clock time)

Claude never executes anything. It returns tool_use blocks (requests). This loop - your code -
decides what really runs. When a limit trips we do not just cut off: we ask Claude once more,
WITHOUT tools (tool_choice none), to summarise what it has and what is missing.
"""
from __future__ import annotations

import json
import secrets
import time
from dataclasses import dataclass, field

from common import config
from common.claude import ClaudeServiceError, safe_call
from agent.prompts import agent_system
from agent.registry import ToolContext, ToolRegistry
from security.audit import audit


@dataclass
class AgentLimits:
    max_iterations: int = config.AGENT_MAX_ITERATIONS        # model calls per user request
    max_tool_calls: int = config.AGENT_MAX_TOOL_CALLS        # tool executions per user request
    max_total_tokens: int = config.AGENT_MAX_TOTAL_TOKENS    # input + output, summed over calls
    max_cost_usd: float = config.AGENT_MAX_COST_USD
    wall_clock_s: float = config.AGENT_WALL_CLOCK_S
    max_tokens_per_call: int = 4000


@dataclass
class Step:
    iteration: int
    kind: str              # model | tool
    detail: str
    status: str = ""
    ms: int = 0


@dataclass
class RunResult:
    run_id: str
    answer: str
    stop: str                     # completed | max_iterations | max_tool_calls | token_budget |
                                  # cost_budget | timeout | refusal | max_tokens | api_error
    steps: list[Step] = field(default_factory=list)
    tool_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    citations: list[dict] = field(default_factory=list)
    pending_approvals: list[str] = field(default_factory=list)

    def summary(self) -> str:
        return (f"run={self.run_id} stop={self.stop} tool_calls={self.tool_calls} "
                f"tokens={self.input_tokens}+{self.output_tokens} cost~${self.cost_usd:.4f}")


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    price_in, price_out = config.PRICES_PER_MTOK.get(model, config.PRICES_PER_MTOK["claude-opus-5-5"])
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000


def _final_text(response) -> tuple[str, list[dict]]:
    parts, cites = [], []
    for b in response.content:
        if b.type != "text":
            continue
        parts.append(b.text)
        for c in getattr(b, "citations", None) or []:
            if getattr(c, "type", "") == "search_result_location":
                cites.append({"n": len(cites) + 1, "title": c.title, "source": c.source, "cited_text": c.cited_text})
                parts.append(f" [{len(cites)}]")
    return "".join(parts).strip(), cites


def safe_trim(messages: list[dict], max_turns: int = config.MAX_HISTORY_TURNS) -> list[dict]:
    """Keep the last `max_turns` user turns. Only cut at a user message that STARTS a turn (plain
    text, not tool_result), so a tool_use is never separated from its tool_result."""
    starts = [i for i, m in enumerate(messages) if m["role"] == "user" and (
        isinstance(m["content"], str) or not any(
            (b.get("type") if isinstance(b, dict) else getattr(b, "type", None)) == "tool_result"
            for b in m["content"]))]
    if len(starts) <= max_turns:
        return messages
    return messages[starts[-max_turns]:]


class Agent:
    def __init__(self, registry: ToolRegistry, ctx: ToolContext, limits: AgentLimits | None = None,
                 system: str | None = None, verbose: bool = False, output_filter=None):
        self.registry, self.ctx = registry, ctx
        self.limits = limits or AgentLimits()
        self.system = system or agent_system()
        self.verbose = verbose
        self.output_filter = output_filter          # e.g. security.guardrails.check_output
        self.messages: list[dict] = []              # conversation state across turns

    def _log(self, msg: str) -> None:
        if self.verbose:
            print(msg)

    def run(self, user_text: str) -> RunResult:
        run = RunResult(run_id=f"run-{secrets.token_hex(4)}", answer="", stop="completed")
        self.ctx.run_id, self.ctx.calls_per_tool = run.run_id, {}
        started = time.monotonic()
        self.messages = safe_trim(self.messages) + [{"role": "user", "content": user_text}]
        tools = self.registry.definitions_for(self.ctx.role)
        seen: dict[str, object] = {}                # duplicate-call cache for this run
        audit("agent_run_start", run_id=run.run_id, user=self.ctx.user_id, role=self.ctx.role,
              request=user_text, tools=[t["name"] for t in tools])

        for iteration in range(1, self.limits.max_iterations + 1):
            budget_stop = self._budget_exceeded(run, started)
            if budget_stop:
                return self._wrap_up(run, budget_stop, call_model=False)
            try:
                response = safe_call(system=self.system, messages=self.messages, tools=tools,
                                     max_tokens=self.limits.max_tokens_per_call)
            except ClaudeServiceError as exc:
                run.stop, run.answer = "api_error", f"The AI service failed: {exc}"
                return self._finish(run)
            self._account(run, response)
            run.steps.append(Step(iteration, "model", f"stop_reason={response.stop_reason}",
                                  f"in={response.usage.input_tokens} out={response.usage.output_tokens}"))
            self._log(f"\n[iter {iteration}] Claude stop_reason={response.stop_reason} "
                      f"tokens in={response.usage.input_tokens} out={response.usage.output_tokens}")
            # Append the FULL content (text, thinking, tool_use): tool_result blocks must refer to it.
            self.messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason == "tool_use":
                for b in response.content:
                    if b.type == "text" and b.text.strip():
                        self._log(f"  Claude says: {b.text.strip()[:300]}")
                results = self._run_tools(run, response, seen, iteration)
                self.messages.append({"role": "user", "content": results})   # ALL results, ONE message
                if run.tool_calls >= self.limits.max_tool_calls:
                    return self._wrap_up(run, "max_tool_calls")
                continue
            if response.stop_reason == "pause_turn":       # server tools only; send back to continue
                continue
            if response.stop_reason in ("refusal", "max_tokens"):
                run.stop = response.stop_reason
                text, _ = _final_text(response)
                run.answer = (text + "\n\n" if text else "") + (
                    "[The model declined this request.]" if run.stop == "refusal"
                    else "[The answer was cut off at the token limit.]")
                return self._finish(run)
            run.answer, run.citations = _final_text(response)     # end_turn / stop_sequence
            return self._finish(run)
        return self._wrap_up(run, "max_iterations")

    # ------------------------------------------------------------------ helpers
    def _run_tools(self, run: RunResult, response, seen: dict, iteration: int) -> list[dict]:
        results = []
        for block in (b for b in response.content if b.type == "tool_use"):
            key = f"{block.name}:{json.dumps(block.input, sort_keys=True)}"
            if run.tool_calls >= self.limits.max_tool_calls:
                content, is_error, status = (f"Not executed: the limit of {self.limits.max_tool_calls} tool "
                                             "calls for this request was reached."), True, "limit"
            elif key in seen:                       # avoid unnecessary repeated tool calls
                content, is_error, status = seen[key], False, "duplicate_reused"
            else:
                run.tool_calls += 1
                outcome = self.registry.execute(block.name, block.input, self.ctx)
                content, is_error, status = outcome.content, outcome.is_error, outcome.status
                if not is_error:
                    seen[key] = content
                if status == "pending_approval":
                    run.pending_approvals.append(json.loads(content)["approval_id"])
            preview = content if isinstance(content, str) else f"[{len(content)} search results]"
            self._log(f"  -> tool_use {block.name}({json.dumps(block.input)[:160]})\n"
                      f"     app executed: status={status} result={str(preview)[:200]}")
            run.steps.append(Step(iteration, "tool", f"{block.name} {json.dumps(block.input)[:120]}", status))
            results.append({"type": "tool_result", "tool_use_id": block.id, "content": content,
                            "is_error": is_error})
        return results

    def _account(self, run: RunResult, response) -> None:
        run.input_tokens += response.usage.input_tokens
        run.output_tokens += response.usage.output_tokens
        run.cost_usd = estimate_cost(config.MODEL, run.input_tokens, run.output_tokens)

    def _budget_exceeded(self, run: RunResult, started: float) -> str | None:
        if run.input_tokens + run.output_tokens >= self.limits.max_total_tokens:
            return "token_budget"
        if run.cost_usd >= self.limits.max_cost_usd:
            return "cost_budget"
        if time.monotonic() - started >= self.limits.wall_clock_s:
            return "timeout"
        return None

    def _wrap_up(self, run: RunResult, reason: str, call_model: bool = True) -> RunResult:
        """A limit tripped. Ask Claude once, with tools disabled, for a best-effort answer."""
        run.stop = reason
        note = (f"[Application note: the {reason.replace('_', ' ')} limit was reached. Do not call any more "
                "tools. Give the best answer you can from the results so far and say clearly what is "
                "incomplete.]")
        last = self.messages[-1]
        if last["role"] == "user" and isinstance(last["content"], list):
            last["content"] = list(last["content"]) + [{"type": "text", "text": note}]
        elif last["role"] == "user":
            last["content"] = f"{last['content']}\n\n{note}"
        else:
            self.messages.append({"role": "user", "content": note})
        if call_model:
            try:
                response = safe_call(system=self.system, messages=self.messages, max_tokens=1500,
                                     tools=self.registry.definitions_for(self.ctx.role),
                                     tool_choice={"type": "none"})     # tools visible, none callable
                self._account(run, response)
                self.messages.append({"role": "assistant", "content": response.content})
                run.answer, run.citations = _final_text(response)
            except ClaudeServiceError:
                call_model = False
        if not call_model:
            run.answer = (f"I stopped because the {reason.replace('_', ' ')} limit was reached. "
                          f"Completed steps: {sum(1 for s in run.steps if s.kind == 'tool')} tool calls.")
            self.messages.append({"role": "assistant", "content": run.answer})
        return self._finish(run)

    def _finish(self, run: RunResult) -> RunResult:
        if self.output_filter:
            verdict = self.output_filter(run.answer, self.ctx.role)
            run.answer = verdict.text
        audit("agent_run_end", run_id=run.run_id, user=self.ctx.user_id, stop=run.stop,
              tool_calls=run.tool_calls, input_tokens=run.input_tokens, output_tokens=run.output_tokens,
              cost_usd=round(run.cost_usd, 5), pending=run.pending_approvals)
        self._log(f"\n[done] {run.summary()}")
        return run
