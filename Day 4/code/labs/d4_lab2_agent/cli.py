"""Lab 2 - Build a Claude AI agent: interactive command line.

Run from code/:
    python -m labs.d4_lab2_agent.cli                       # chat as a support agent, 3 core tools
    python -m labs.d4_lab2_agent.cli --role employee        # fewer permissions
    python -m labs.d4_lab2_agent.cli --all-tools            # + course_search, email, credit, weather
    python -m labs.d4_lab2_agent.cli --demo                 # 6 scripted tasks, then exits
    python -m labs.d4_lab2_agent.cli --max-tool-calls 2     # see the limit trip

Commands inside the chat:  /trace  /approvals  /approve APR-xxxx  /reject APR-xxxx  /reset  /quit
"""
from __future__ import annotations

import argparse

from agent.loop import Agent, AgentLimits
from agent.registry import ToolContext
from agent.tools import build_registry, set_pipeline
from rag.pipeline import RAGPipeline
from security.guardrails import check_input, check_output
from knowledge_assistant.validation import InputRejected

CORE_TOOLS = {"knowledge_search", "calculator", "customer_lookup"}
DEMO_TASKS = [
    "How many days of annual leave does an employee with 6 years of service get?",          # knowledge
    "What is 18% of GBP 18,250?",                                                           # calculator
    "Look up customer CUST-1003 and tell me when their contract renews.",                  # lookup
    "Is CUST-1004 over its credit limit, and by how much? Use the calculator.",            # lookup + calc
    "Look up CUST-9999.",                                                                   # empty result
    "What first-response time do we owe CUST-1001, based on their tier and our playbook?",  # multi-step
]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--role", default="support_agent",
                    choices=["employee", "support_agent", "account_manager", "admin"])
    ap.add_argument("--all-tools", action="store_true")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--max-tool-calls", type=int, default=None)
    args = ap.parse_args(argv)

    kb = RAGPipeline()
    if kb.store.count() == 0:
        print("Knowledge base is empty: indexing data/kb_docs first ...")
        kb.ingest_folder()
    set_pipeline(kb)
    registry = build_registry(include=None if args.all_tools else CORE_TOOLS)
    limits = AgentLimits() if args.max_tool_calls is None else AgentLimits(max_tool_calls=args.max_tool_calls)
    agent = Agent(registry, ToolContext("lab.user", args.role, "internal"), limits=limits,
                  verbose=True, output_filter=check_output)
    print(f"Agent ready. role={args.role} tools={[t['name'] for t in registry.definitions_for(args.role)]}")

    def turn(text: str):
        try:
            verdict = check_input(text)
        except InputRejected as exc:
            print("Rejected:", exc)
            return
        if verdict.flagged:
            print(f"[guardrail] input flagged as possible prompt injection: {verdict.signals}")
        r = agent.run(verdict.text)
        print(f"\nAssistant: {r.answer}\n({r.summary()})")
        if r.pending_approvals:
            print("Awaiting human approval:", ", ".join(r.pending_approvals))
        agent.last = r

    if args.demo:
        for t in DEMO_TASKS:
            print("\n" + "=" * 80 + f"\nUSER: {t}")
            turn(t)
        return
    while True:
        try:
            text = input("\nYou> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not text:
            continue
        if text == "/quit":
            break
        if text == "/reset":
            agent.messages = []
            print("Conversation cleared.")
        elif text == "/trace":
            for s in getattr(agent, "last", None).steps if getattr(agent, "last", None) else []:
                print(f"  iter {s.iteration} {s.kind:<5} {s.detail[:80]} {s.status}")
        elif text == "/approvals":
            for p in registry.approvals.pending():
                print(f"  {p.approval_id} {p.tool} {p.arguments} by {p.requested_by}")
        elif text.startswith(("/approve ", "/reject ")):
            cmd, _, aid = text.partition(" ")
            try:
                pa = registry.decide(aid.strip(), "lab.approver", cmd == "/approve")
                print(f"  {pa.approval_id}: {pa.status} {pa.result or ''}")
            except (KeyError, ValueError, PermissionError) as exc:
                print("  cannot decide:", exc)
        else:
            turn(text)


if __name__ == "__main__":
    main()
