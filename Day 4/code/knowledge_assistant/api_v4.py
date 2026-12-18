"""Enterprise AI Knowledge Assistant v4.0 - secure API with RAG, agent and human approval.

Day 4 capstone (enhancements 1-12) and the target of Lab 3.

Run from code/ (keys are "key:role" pairs; generate real keys, never reuse these):
    PowerShell:  $env:APP_API_KEYS = "emp-key-0123456789abcdef:employee,agent-key-0123456789abcd:support_agent,mgr-key-0123456789abcdef:account_manager,adm-key-0123456789abcdef:admin"
    bash:        export APP_API_KEYS="emp-key-0123456789abcdef:employee,..."
    uvicorn knowledge_assistant.api_v4:app --port 8004
    open http://127.0.0.1:8004/docs  and use "Authorize" with one of the keys

How Day 4 plugs into Days 1-3 (nothing is thrown away):
  Day 1  common/claude.py         client, model, effort, error chain, refusal fallbacks
  Day 2  tools/safe_calculator    calculator tool;  validation.py: secrets / card-number check
  Day 3  FastAPI + sessions       web/server.py keeps serving the v3 chat UI on its own port
  Day 4  rag/                     ingestion, chunking, Voyage/offline embeddings, Chroma, citations
         agent/                   tool registry, bounded loop, approval queue
         security/                auth + RBAC, rate limit, uploads, guardrails, redaction, audit log
         this file                the secure HTTP surface that wires them together
"""
from __future__ import annotations

import logging
import os
import secrets
import time
from typing import Literal

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from agent.loop import Agent
from agent.registry import ToolContext
from agent.tools import build_registry, set_pipeline
from common import config
from common.claude import ClaudeServiceError
from common.sessions import SessionStore
from knowledge_assistant import VERSION
from knowledge_assistant.validation import InputRejected
from rag.embeddings import EmbeddingError
from rag.ingest import IngestError
from rag.pipeline import RAGPipeline
from security.audit import audit, read_audit
from security.auth import Authenticator, Principal, RateLimiter, require
from security.guardrails import SAFE_FALLBACK, check_input, check_output
from security.uploads import MAX_BYTES, UploadRejected, validate_upload

log = logging.getLogger("knowledge_assistant.v4")
MAX_FILES_PER_UPLOAD = 10


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    department: Literal["HR", "L&D", "Corporate", "IT", "Customer Service"] | None = None
    mode: Literal["citations", "json"] = "citations"


class AgentIn(BaseModel):
    session_id: str = Field(min_length=10, max_length=64)
    message: str = Field(min_length=1, max_length=2000)


class DecisionIn(BaseModel):
    approve: bool
    comment: str = Field(default="", max_length=300)


def create_app(api_keys: str | None = None, pipeline: RAGPipeline | None = None,
               rate_limit_per_minute: int = config.RATE_LIMIT_PER_MINUTE) -> FastAPI:
    env = os.environ.get("APP_ENV", "dev")
    spec = api_keys if api_keys is not None else config.APP_API_KEYS
    if not spec:
        if env != "dev":
            raise RuntimeError("APP_API_KEYS must be set outside dev.")
        demo = {r: f"dev-{r}-{secrets.token_urlsafe(12)}" for r in ("employee", "support_agent", "account_manager", "admin")}
        spec = ",".join(f"{k}:{r}" for r, k in demo.items())
        print("APP_API_KEYS not set: generated DEV keys for this process only:")
        for r, k in demo.items():
            print(f"  {r:<16} {k}")

    authenticate = Authenticator(spec)
    limiter = RateLimiter(rate_limit_per_minute)
    kb = pipeline or RAGPipeline()
    if pipeline is None and os.environ.get("KA_PRELOAD_KB", "1") == "1":
        kb.ingest_folder(config.KB_DOCS_DIR)           # idempotent: unchanged files are skipped
    set_pipeline(kb)                                   # the agent's knowledge_search uses the same KB
    registry = build_registry()
    sessions = SessionStore()

    app = FastAPI(title="Enterprise AI Knowledge Assistant", version=VERSION,
                  docs_url="/docs" if env == "dev" else None, redoc_url=None)
    app.add_middleware(CORSMiddleware, allow_origins=config.ALLOWED_ORIGINS,
                       allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type", "X-API-Key"])
    app.state.kb, app.state.registry = kb, registry

    # ------------------------------------------------------------------ middleware
    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request.state.request_id = secrets.token_hex(6)
        started = time.monotonic()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        log.info("%s %s -> %s in %dms rid=%s", request.method, request.url.path, response.status_code,
                 (time.monotonic() - started) * 1000, request.state.request_id)
        return response

    def limited(permission: str):
        checker = require(permission, authenticate)

        def dep(request: Request, principal: Principal = Depends(checker)) -> Principal:
            limiter.check(principal.key_id)            # rate limit per authenticated caller
            request.state.principal = principal
            return principal
        return dep

    # ------------------------------------------------------------------ error handling
    def _err(status: int, detail: str):
        return JSONResponse(status_code=status, content={"detail": detail})

    @app.exception_handler(InputRejected)
    def _input(_: Request, exc: InputRejected):
        return _err(422, str(exc))

    @app.exception_handler(UploadRejected)
    def _upload(_: Request, exc: UploadRejected):
        return _err(422, str(exc))

    @app.exception_handler(IngestError)
    def _ingest(_: Request, exc: IngestError):
        return _err(422, str(exc))

    @app.exception_handler(ClaudeServiceError)
    def _claude(request: Request, exc: ClaudeServiceError):
        audit("claude_error", request_id=getattr(request.state, "request_id", ""), status=exc.status_code)
        return _err(503 if exc.retryable else 502, "The AI service is unavailable. Please try again.")

    @app.exception_handler(EmbeddingError)
    def _embed(request: Request, exc: EmbeddingError):
        audit("embedding_error", request_id=getattr(request.state, "request_id", ""), error=str(exc))
        return _err(503, "The search service is unavailable. Please try again.")

    @app.exception_handler(Exception)
    def _unexpected(request: Request, exc: Exception):        # never leak stack traces to clients
        log.exception("unhandled error rid=%s", getattr(request.state, "request_id", ""))
        return _err(500, "Internal error. Quote the X-Request-ID header when reporting it.")

    # ------------------------------------------------------------------ endpoints
    @app.get("/api/v4/health")
    def health():
        return {"status": "ok", "version": VERSION, "model": config.MODEL, "embedder": kb.embedder.name,
                "chunks": kb.store.count()}

    @app.post("/api/v4/documents", status_code=201)
    def upload_documents(request: Request, files: list[UploadFile] = File(...),
                         department: str = "General", access_level: Literal["public", "internal", "confidential"] = "internal",
                         principal: Principal = Depends(limited("ingest"))):
        if len(files) > MAX_FILES_PER_UPLOAD:
            raise HTTPException(413, f"At most {MAX_FILES_PER_UPLOAD} files per upload.")
        reports = []
        for f in files:
            data = f.file.read(MAX_BYTES + 1)                       # never read more than the limit
            try:
                v = validate_upload(f.filename or "upload", data)
            except UploadRejected as exc:
                audit("upload_rejected", request_id=request.state.request_id, user=principal.key_id,
                      filename=f.filename, reason=str(exc))
                reports.append({"file": f.filename, "status": "rejected", "reason": str(exc)})
                continue
            r = kb.ingest_bytes(v.data, v.safe_name, {"department": department[:40], "access_level": access_level,
                                                      "uploaded_by": principal.key_id})
            audit("document_ingested", request_id=request.state.request_id, user=principal.key_id,
                  doc_id=r.doc_id, status=r.status, chunks=r.chunks, quarantined=r.quarantined)
            reports.append({"file": v.safe_name, **r.__dict__})
        return {"results": reports}

    @app.get("/api/v4/documents")
    def list_documents(principal: Principal = Depends(limited("ask"))):
        from rag.pipeline import ACCESS_ORDER
        visible = ACCESS_ORDER[: ACCESS_ORDER.index(principal.access_level) + 1]
        return [d for d in kb.store.list_documents() if d.get("access_level") in visible]

    @app.delete("/api/v4/documents/{doc_id}")
    def delete_document(doc_id: str, request: Request, principal: Principal = Depends(limited("delete"))):
        removed = kb.delete(doc_id)
        if not removed:
            raise HTTPException(404, "Document not found.")
        audit("document_deleted", request_id=request.state.request_id, user=principal.key_id, doc_id=doc_id)
        return {"doc_id": doc_id, "chunks_removed": removed}

    @app.post("/api/v4/ask")
    def ask(body: AskIn, request: Request, principal: Principal = Depends(limited("ask"))):
        verdict = check_input(body.question)
        where = kb.access_filter(principal.access_level, body.department)   # RBAC inside retrieval
        answer = kb.ask(verdict.text, where=where, mode=body.mode)
        out = check_output(answer.answer, principal.role)
        audit("rag_answer", request_id=request.state.request_id, user=principal.key_id, role=principal.role,
              question=verdict.text, flagged=verdict.flagged, signals=verdict.signals, found=answer.found,
              sources=answer.sources, output_guard=out.reasons, usage=answer.usage)
        result = answer.public()
        result["answer"] = out.text if not out.blocked else SAFE_FALLBACK
        result["input_flagged"] = verdict.flagged
        return result

    @app.post("/api/v4/agent/sessions", status_code=201)
    def new_agent_session(principal: Principal = Depends(limited("agent"))):
        s = sessions.create()
        s.data["owner"] = principal.key_id                        # bind the session to its caller
        s.data["agent"] = Agent(registry, ToolContext(principal.key_id, principal.role, principal.access_level),
                                output_filter=check_output)
        return {"session_id": s.id}

    @app.post("/api/v4/agent")
    def agent_chat(body: AgentIn, request: Request, principal: Principal = Depends(limited("agent"))):
        s = sessions.get(body.session_id)
        if s is None or s.data.get("owner") != principal.key_id:  # same 404 either way: no session probing
            raise HTTPException(404, "Session not found or expired.")
        verdict = check_input(body.message)
        agent: Agent = s.data["agent"]
        if verdict.flagged:
            # Suspicious input: continue, but read-only tools only for this turn
            agent.ctx.role = "employee" if principal.role != "employee" else principal.role
        try:
            run = agent.run(verdict.text)
        finally:
            agent.ctx.role = principal.role
        audit("agent_turn", request_id=request.state.request_id, user=principal.key_id, run_id=run.run_id,
              flagged=verdict.flagged, stop=run.stop, tool_calls=run.tool_calls, cost_usd=round(run.cost_usd, 5))
        return {"answer": run.answer, "stop": run.stop, "run_id": run.run_id, "tool_calls": run.tool_calls,
                "pending_approvals": run.pending_approvals, "citations": run.citations,
                "steps": [s_.__dict__ for s_ in run.steps], "input_flagged": verdict.flagged}

    @app.get("/api/v4/approvals")
    def list_approvals(principal: Principal = Depends(limited("approve"))):
        return [p.__dict__ for p in registry.approvals.pending()]

    @app.post("/api/v4/approvals/{approval_id}")
    def decide(approval_id: str, body: DecisionIn, principal: Principal = Depends(limited("approve"))):
        try:
            pa = registry.decide(approval_id, principal.key_id, body.approve, principal.role)
        except KeyError:
            raise HTTPException(404, "Approval not found.") from None
        except PermissionError as exc:
            raise HTTPException(403, str(exc)) from None
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None
        return {"approval_id": pa.approval_id, "status": pa.status, "result": pa.result}

    @app.get("/api/v4/audit")
    def audit_log(limit: int = 50, principal: Principal = Depends(limited("audit"))):
        return read_audit(min(max(limit, 1), 200))

    return app


app = None
if os.environ.get("KA_V4_NO_AUTOSTART") != "1":
    try:
        app = create_app()
    except Exception as exc:   # pragma: no cover - surfaced when uvicorn imports the module
        logging.getLogger(__name__).error("could not start: %s", exc)
        raise
