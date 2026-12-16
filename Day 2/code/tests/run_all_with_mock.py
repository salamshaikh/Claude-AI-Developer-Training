"""Smoke-test every demo, lab and the Knowledge Assistant against the LOCAL mock API.

Run:  python -m tests.run_all_with_mock
This proves the control flow works (requests are accepted, tool loops close,
JSON parses). It says NOTHING about the quality of real Claude answers.
"""
import os
import subprocess
import sys
import threading
import time
from http.server import HTTPServer

from tests.mock_claude_server import Handler

SCRIPTS = [
    "demos.lesson4.d01_basic_vs_structured", "demos.lesson4.d02_zero_vs_few_shot",
    "demos.lesson4.d03_role_system", "demos.lesson4.d04_xml_tags",
    "demos.lesson4.d05_templates", "demos.lesson4.d06_iteration_compare",
    "demos.lesson5.d07_decomposition", "demos.lesson5.d08_prompt_chain",
    "demos.lesson5.d09_long_doc_staged", "demos.lesson5.d10_context_vs_none",
    "demos.lesson5.d11_grounding_hallucination", "demos.lesson5.d12_eval_framework",
    "demos.lesson6.d13_json_output", "demos.lesson6.d14_validate_json",
    "demos.lesson6.d15_calculator_tool_request", "demos.lesson6.d16_execute_and_return",
    "demos.lesson6.d17_multi_step_tools", "demos.lesson6.d18_rest_api_tool",
    "labs.lab1_prompt_playground --demo", "labs.lab2_multistage_workflow",
    "labs.lab3_tool_assistant --demo", "knowledge_assistant.app --demo",
    "solutions.cc1_review_code", "solutions.cc2_eval_harness", "solutions.tool_expense_check",
]

server = HTTPServer(("127.0.0.1", 8765), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
env = {**os.environ, "ANTHROPIC_BASE_URL": "http://127.0.0.1:8765", "ANTHROPIC_API_KEY": "mock",
       "OFFLINE_MODE": "1"}
failed = 0
for s in SCRIPTS:
    t = time.time()
    p = subprocess.run([sys.executable, "-m", *s.split()], env=env, capture_output=True, text=True, timeout=120)
    ok = p.returncode == 0 and "Traceback" not in p.stderr
    failed += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {s:<48} {time.time() - t:4.1f}s")
    if not ok:
        print(p.stdout[-1500:], p.stderr[-3000:])
server.shutdown()
print(f"\n{len(SCRIPTS) - failed}/{len(SCRIPTS)} scripts completed against the mock.")
sys.exit(1 if failed else 0)
