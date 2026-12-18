"""Enterprise AI Knowledge Assistant v3.0 - web backend (Day 3 enhancements 7-9).

Run from code/:   uvicorn knowledge_assistant.web.server:app --reload
Open:             http://127.0.0.1:8000

How Day 3 plugs into Days 1-2 (nothing is thrown away):
  Day 1  common/claude.py      client, model, effort, error chain, fallbacks
  Day 2  chains.ask_grounded   "policies" mode: rewrite -> retrieve -> grounded JSON answer
         tool_loop + registry  "tools" mode: calculator, company_lookup, weather
         validation.py         secrets/PII check on every message
  Day 3  documents.py          upload, summarise, extract, image understanding, document Q&A
         common/sessions.py    server-side history per browser session
         this file + static/   the web chatbot interface
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from common import config
from common.claude import ClaudeServiceError
from common.documents import DocumentError
from common.extraction import ExtractionFailed
from common.sessions import Session, SessionStore, trim_history
from common.tool_loop import run_tool_loop
from knowledge_assistant import VERSION, chains, prompts
from knowledge_assistant.documents import DocumentLibrary
from knowledge_assistant.validation import InputRejected, validate_question
from tools.registry import CALCULATOR_TOOL, LOOKUP_TOOL, run_tool

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("knowledge_assistant")
STATIC = Path(__file__).parent / "static"
TOOLS = [LOOKUP_TOOL, CALCULATOR_TOOL]
ALLOWED_TOOLS = {t["name"] for t in TOOLS}
MAX_BYTES = int(config.MAX_UPLOAD_MB * 1024 * 1024)

app = FastAPI(title="Enterprise AI Knowledge Assistant", version=VERSION)
app.add_middleware(CORSMiddleware, allow_origins=config.ALLOWED_ORIGINS,
                   allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type"])
app.mount("/static", StaticFiles(directory=STATIC), name="static")
store = SessionStore()


class ChatIn(BaseModel):
    session_id: str
    message: str = Field(min_length=1, max_length=2000)
    mode: Literal["policies", "documents", "tools"] = "policies"
    doc_ids: list[str] = []


class ChatOut(BaseModel):
    reply: str
    mode: str
    sources: list[str] = []
    grounded: bool | None = None


def _session(session_id: str) -> Session:
    s = store.get(session_id)
    if s is None:
        raise HTTPException(404, "Session not found or expired. Start a new conversation.")
    s.data.setdefault("library", DocumentLibrary())
    s.data.setdefault("transcript", [])
    return s


@app.exception_handler(DocumentError)
def doc_error(_: Request, exc: DocumentError):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(InputRejected)
def input_rejected(_: Request, exc: InputRejected):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(ExtractionFailed)
def extraction_failed(_: Request, exc: ExtractionFailed):
    log.warning("extraction failed validation")
    return JSONResponse(status_code=502, content={"detail": "The AI output did not validate. Please try again."})


@app.exception_handler(ClaudeServiceError)   # raised by common.claude.safe_call on API failures
def api_failure(_: Request, exc: ClaudeServiceError):
    log.error("Claude API failure status=%s: %s", exc.status_code, exc)
    msg = "The AI service is busy or unavailable. Please try again." if exc.retryable else \
          "The AI service could not process this request."
    return JSONResponse(status_code=503 if exc.retryable else 502, content={"detail": msg})


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "version": VERSION, "model": config.MODEL, "prompt": prompts.SYSTEM_PROMPT_VERSION}


@app.post("/api/sessions", status_code=201)
def new_session():
    return {"session_id": store.create().id}


@app.delete("/api/sessions/{session_id}", status_code=204)
def end_session(session_id: str):
    store.delete(session_id)


@app.get("/api/sessions/{session_id}/history")
def history(session_id: str):
    return {"transcript": _session(session_id).data["transcript"]}


# ------------------------------------------------------------------ documents
@app.post("/api/sessions/{session_id}/documents", status_code=201)
def upload(session_id: str, file: UploadFile = File(...)):
    s = _session(session_id)
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, f"File larger than {config.MAX_UPLOAD_MB} MB")
    rec = s.data["library"].add(data, file.filename or "upload")
    log.info("upload session=%s… doc=%s kind=%s size=%d", session_id[:6], rec.id, rec.kind, rec.size_bytes)
    return rec.public()


@app.get("/api/sessions/{session_id}/documents")
def list_documents(session_id: str):
    return [d.public() for d in _session(session_id).data["library"].docs.values()]


@app.delete("/api/sessions/{session_id}/documents/{doc_id}", status_code=204)
def remove_document(session_id: str, doc_id: str):
    _session(session_id).data["library"].remove(doc_id)


def _doc_call(session_id: str, doc_id: str, fn: str):
    lib = _session(session_id).data["library"]
    try:
        return getattr(lib, fn)(doc_id)
    except KeyError:
        raise HTTPException(404, "Document not found") from None


@app.post("/api/sessions/{session_id}/documents/{doc_id}/summary")
def summarise(session_id: str, doc_id: str):
    return {"summary": _doc_call(session_id, doc_id, "summarise")}


@app.post("/api/sessions/{session_id}/documents/{doc_id}/extract")
def extract_doc(session_id: str, doc_id: str):
    return _doc_call(session_id, doc_id, "extract")


# ------------------------------------------------------------------ chat (three modes)
@app.post("/api/chat", response_model=ChatOut)
def chat(req: ChatIn):
    s = _session(req.session_id)
    question = validate_question(req.message)                     # Day 2: block secrets, card numbers
    transcript: list[str] = s.data["transcript"]
    recent = "\n".join(transcript[-4:])
    if req.mode == "documents":
        try:
            result = s.data["library"].ask(question, req.doc_ids or None, recent)
        except KeyError:
            raise HTTPException(404, "One of the selected documents no longer exists") from None
        out = ChatOut(reply=result["answer"], mode=req.mode, sources=result["sources"], grounded=result["grounded"])
    elif req.mode == "tools":
        s.messages = trim_history(s.messages) + [{"role": "user", "content": question}]
        answer, s.messages = run_tool_loop(s.messages, TOOLS, lambda n, i: run_tool(n, i, ALLOWED_TOOLS),
                                           system=prompts.TOOL_SYSTEM, verbose=False)
        out = ChatOut(reply=answer, mode=req.mode)
    else:
        ans, trace = chains.ask_grounded(question, recent or "(none)")
        reply = ans.answer + ("" if ans.answer_found else "\n(Not found in the policy knowledge base.)")
        out = ChatOut(reply=reply, mode=req.mode, sources=ans.sources, grounded=ans.answer_found)
    transcript.append(f"Q ({req.mode}): {question}\nA: {out.reply[:500]}")
    log.info("chat session=%s… mode=%s turn=%d", req.session_id[:6], req.mode, len(transcript))
    return out
