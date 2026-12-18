"""Demo 53 - Metadata filtering and access control inside the vector search.

Lesson 9 Section D, Lesson 11 Section C. The salary-bands PDF is 'confidential'. An employee's
search must never return it - and the filter must run IN THE SEARCH, not in the prompt.

Run:  python -m demos.lesson9.d53_metadata_filtering
"""
from common.claude import banner
from rag.demo_kb import demo_pipeline

kb = demo_pipeline()
q = "What is the salary range for band B?"

for role_level in ["internal", "confidential"]:
    where = kb.access_filter(role_level)
    banner(f"access_level={role_level}  filter={where}")
    for h in kb.retrieve(q, top_k=3, where=where, min_score=-1):
        print(f"  {h.score:.3f}  {h.citation:<30} access={h.metadata['access_level']}")

banner("Department filter: only IT documents")
for h in kb.retrieve("What does error 429 mean?", top_k=3, where=kb.access_filter("internal", "IT"), min_score=-1):
    print(f"  {h.score:.3f}  {h.citation}")
