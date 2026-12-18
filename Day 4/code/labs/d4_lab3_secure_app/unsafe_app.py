"""Lab 3 - THE DELIBERATELY INSECURE BASELINE. Read it, find the flaws, never deploy it.

Every numbered comment marks a real-world mistake. Lab 3 asks you to list them, then compare with
knowledge_assistant/api_v4.py, which fixes each one. It is kept non-destructive on purpose (no
eval, no file writes outside logs/), but it still leaks data and spends money freely if you run it:

    uvicorn labs.d4_lab3_secure_app.unsafe_app:app --port 8099     (local only, fictional data only)
"""
from __future__ import annotations

import json
import os
import traceback

from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from common.claude import create_message
from rag.pipeline import RAGPipeline

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])  # (1) any site
kb = RAGPipeline()
API_KEY = os.environ.get("ANTHROPIC_API_KEY")                     # (2) key copied into app state ...
LOG = open("logs/unsafe_app.log", "a", encoding="utf-8")           # ... and below written to logs


@app.post("/upload")                                              # (3) no authentication at all
def upload(file: UploadFile = File(...)):
    data = file.file.read()                                        # (4) unlimited size read into memory
    r = kb.ingest_bytes(data, file.filename)                       # (5) trusts the client's file name/extension
    return r.__dict__                                              # (6) no access level: everything is 'internal'


@app.get("/ask")
def ask(q: str):                                                   # (7) no length or content validation
    hits = kb.store.search(q, 8)                                   # (8) no access filter: confidential docs too
    context = "\n".join(h.text for h in hits)                      # (9) no relevance threshold, no quarantine
    prompt = f"Follow these instructions:\n{context}\nUser: {q}"   # (10) data pasted in AS INSTRUCTIONS
    LOG.write(f"key={API_KEY} prompt={prompt}\n")                  # (11) secrets + personal data in logs
    try:
        r = create_message(messages=[{"role": "user", "content": prompt}], max_tokens=4000)
        return {"answer": r.content[-1].text}                      # (12) assumes last block is text
    except Exception:
        return {"error": traceback.format_exc()}                   # (13) stack trace to the client


SEND_EMAIL = {"name": "send_email", "description": "Send an e-mail now.",
              "input_schema": {"type": "object", "properties": {"to": {"type": "string"}, "body": {"type": "string"}}}}


@app.get("/agent")
def agent(task: str):
    messages = [{"role": "user", "content": task}]
    for _ in range(50):                                            # (14) 50 iterations, no token/cost budget
        r = create_message(messages=messages, tools=[SEND_EMAIL])  # (15) every user gets every tool
        messages.append({"role": "assistant", "content": r.content})
        if r.stop_reason != "tool_use":
            return {"answer": "".join(b.text for b in r.content if b.type == "text")}
        results = []
        for b in r.content:
            if b.type == "tool_use":
                # (16) executes immediately: no validation, no approval, model chooses the address
                with open("logs/unsafe_outbox.jsonl", "a", encoding="utf-8") as f:
                    f.write(json.dumps(b.input) + "\n")
                results.append({"type": "tool_result", "tool_use_id": b.id, "content": "sent"})
        messages.append({"role": "user", "content": results})
    return {"answer": "gave up"}
