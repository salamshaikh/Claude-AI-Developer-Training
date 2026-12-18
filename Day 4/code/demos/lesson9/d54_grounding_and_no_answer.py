"""Demo 54 - Source attribution, insufficient context, and unsupported answers.

Lesson 9, Section D. Three questions:
  1. answerable            -> answer + citations
  2. not in the KB         -> retrieval finds nothing above the threshold -> no Claude call at all
     (a borderline question can still pass the threshold: then rule 2 of RAG_SYSTEM makes
     Claude answer NOT_FOUND. Two layers, because thresholds are never perfect.)
  3. JSON mode             -> the app validates that cited source ids were really retrieved

Run:  python -m demos.lesson9.d54_grounding_and_no_answer
"""
from common.claude import banner
from rag.demo_kb import demo_pipeline

kb = demo_pipeline()
print(f"Relevance threshold (min similarity): {kb.min_score}")

for q in ["Who approves an expense claim above GBP 500?", "Who won the football match last night?"]:
    banner(q)
    a = kb.ask(q)
    print(a.answer)
    print("found:", a.found, "| sources:", a.sources, "| notes:", a.notes)

banner("JSON mode with source-id validation")
a = kb.ask("What does WMS error E409 mean?", mode="json")
print(a.answer)
print("found:", a.found, "| sources:", a.sources, "| notes:", a.notes)
