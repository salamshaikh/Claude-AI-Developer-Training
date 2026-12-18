"""Lab 1 - Enterprise Knowledge Base RAG: FastAPI service (no authentication yet: Lab 3 adds it).

Run from code/:   uvicorn labs.d4_lab1_rag_kb.api:app --reload --port 8041
Then open:        http://127.0.0.1:8041/docs

    POST   /documents        upload one or more PDF / .txt / .md files (multipart, field "files")
    GET    /documents        list indexed documents
    DELETE /documents/{id}   remove a document and all its chunks
    POST   /ask              {"question": "...", "top_k": 5, "department": null}
"""
from __future__ import annotations

from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from common import config
from common.claude import ClaudeServiceError
from rag.ingest import IngestError
from rag.pipeline import RAGPipeline

MAX_BYTES = int(config.MAX_UPLOAD_MB * 1024 * 1024)
app = FastAPI(title="Lab 1 - Knowledge Base RAG")
kb = RAGPipeline()


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=10)
    department: str | None = None


@app.post("/documents", status_code=201)
def upload(files: list[UploadFile] = File(...), department: str = "General"):
    results = []
    for f in files:
        data = f.file.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            results.append({"file": f.filename, "status": "rejected", "reason": "file too large"})
            continue
        try:
            r = kb.ingest_bytes(data, f.filename or "upload.pdf", {"department": department})
            results.append({"file": f.filename, **r.__dict__})
        except IngestError as exc:
            results.append({"file": f.filename, "status": "rejected", "reason": str(exc)})
    return {"results": results}


@app.get("/documents")
def list_documents():
    return kb.store.list_documents()


@app.delete("/documents/{doc_id}")
def delete(doc_id: str):
    n = kb.delete(doc_id)
    if not n:
        raise HTTPException(404, "Document not found")
    return {"doc_id": doc_id, "chunks_removed": n}


@app.post("/ask")
def ask(body: AskIn):
    where = kb.access_filter("internal", body.department)
    try:
        answer = kb.ask(body.question, top_k=body.top_k, where=where)
    except ClaudeServiceError as exc:
        raise HTTPException(503 if exc.retryable else 502, "The AI service is unavailable.") from None
    return answer.public()
