"""Demo 47 - Why RAG? The same question with and without retrieved company knowledge.

Lesson 9, Section A. Claude was trained on public data up to a cutoff date. It has never seen
Aster Freight's 2027 leave policy, so without retrieval it can only answer generically (or guess).

Run:  python -m demos.lesson9.d47_why_rag
"""
from common.claude import ask, banner
from rag.demo_kb import demo_pipeline

QUESTION = "How many days of annual leave do Aster Freight employees get, and how many can be carried over?"

banner("1. NO retrieval: Claude only has its training data")
print(ask(QUESTION, system="Answer briefly. If you do not know a company-specific fact, say so."))

banner("2. WITH retrieval: the app finds the policy passage and gives it to Claude")
kb = demo_pipeline()
answer = kb.ask(QUESTION)
print(answer.answer)
print("\nSources:", ", ".join(answer.sources) or "(none)")
for c in answer.citations:
    print(f"  [{c.n}] {c.source} p.{c.page}: \"{c.cited_text[:110]}...\"")

print("\nTake-away: same model, same question. The difference is the CONTEXT the application supplied.")
