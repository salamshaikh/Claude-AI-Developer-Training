"""Demo 52 - A basic Claude + RAG workflow, every step printed.

Lesson 9, Sections D and E: question -> query embedding -> top-k search -> context -> Claude ->
grounded answer with citations.

Run:  python -m demos.lesson9.d52_basic_rag "What is the cancellation charge 7 days before a course?"
"""
import json
import sys

from common.claude import banner
from rag.demo_kb import demo_pipeline
from rag.generate import to_search_results

question = " ".join(sys.argv[1:]) or "What is charged if I cancel a training course 7 working days before it starts?"
kb = demo_pipeline()

banner(f"1. Retrieve top-3 for: {question}")
hits = kb.retrieve(question, top_k=3)
for h in hits:
    print(f"  {h.score:.3f}  {h.citation:<34} {h.text[:80]!r}")

banner("2. What we send to Claude (first search_result block)")
print(json.dumps(to_search_results(hits)[:1], indent=2)[:900])

banner("3. Grounded answer")
ans = kb.ask(question, top_k=3)
print(ans.answer)
print("Sources:", ans.sources, "| found:", ans.found, "| usage:", ans.usage)
