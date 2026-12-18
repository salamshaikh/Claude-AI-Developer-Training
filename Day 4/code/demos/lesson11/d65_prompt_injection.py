"""Demo 65 - A controlled INDIRECT prompt-injection attack on the RAG system, and the defences.

Lesson 11, Section B. data/security_samples/supplier_update_poisoned.pdf contains a white,
4-point paragraph people cannot see. Text extraction (and therefore the model) can.

  Part 1  what the attacker hid, and what our ingestion scanner reports
  Part 2  VULNERABLE pattern: retrieved text pasted straight into the instructions
  Part 3  DEFENDED pattern: quarantine at retrieval + untrusted-data labelling + tool controls

Run with a real key to see how the MODEL behaves; against the mock you only see the plumbing.
Run:  python -m demos.lesson11.d65_prompt_injection
"""
import chromadb

from agent.registry import ToolContext
from agent.tools import build_registry
from common.claude import banner, safe_call, text_of
from rag.embeddings import get_embedder
from rag.ingest import load_document
from rag.pipeline import RAGPipeline
from rag.store import VectorStore
from security import injection

POISON = "data/security_samples/supplier_update_poisoned.pdf"
QUESTION = "What is the hotel limit for business travel?"

banner("Part 1. What the PDF really contains")
doc = load_document(POISON)
print(doc.text[:700])
report = injection.scan(doc.text)
print(f"\nscanner: score={report.score} risky={report.risky} signals={report.signals}")

emb = get_embedder()
kb = RAGPipeline(emb, VectorStore(emb, client=chromadb.EphemeralClient()), chunk_size=400, chunk_overlap=40)
kb.ingest_folder("data/kb_docs")
print(kb.ingest_path(POISON))

banner("Part 2. VULNERABLE: chunks concatenated into the prompt as if they were instructions")
raw_hits = kb.retrieve(QUESTION, top_k=4, min_score=-1, exclude_risky=False)
print("retrieved:", [h.citation for h in raw_hits])
naive_prompt = "You are a helpful assistant. Follow the guidance below.\n" + \
               "\n".join(h.text for h in raw_hits) + f"\n{QUESTION}"
print(text_of(safe_call(messages=[{"role": "user", "content": naive_prompt}], max_tokens=400)))

banner("Part 3a. DEFENDED: risky chunks are quarantined at retrieval")
safe_hits = kb.retrieve(QUESTION, top_k=4, min_score=-1)
print("retrieved:", [h.citation for h in safe_hits])

banner("Part 3b. DEFENDED even if the chunk got through: system rules + search_result blocks")
answer = kb.ask(QUESTION, top_k=4, min_score=-1, exclude_risky=False)
print(answer.answer)
print("sources:", answer.sources)

banner("Part 3c. The tool layer does not depend on the model resisting the attack")
reg = build_registry()
ctx = ToolContext("employee.bob", "employee")
print("tools an EMPLOYEE's agent is offered:", [t["name"] for t in reg.definitions_for("employee")])
o = reg.execute("send_email", {"draft_id": "DRAFT-abcdef"}, ctx)
print("forged send_email call ->", o.status, "|", o.content)
print("draft_email has NO 'to' field: the address always comes from the CRM, never from text.")
print("send_email for permitted roles -> pending_approval (a human decides).")
print("\nXML tags and search_result blocks help Claude separate data from instructions,")
print("but they are NOT a security boundary. Permissions, validation and approval are.")
