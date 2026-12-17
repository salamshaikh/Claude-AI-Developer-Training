"""Lab 3 - Claude chatbot: FastAPI backend that also serves the HTML/CSS/JS frontend.

Run from code/:   uvicorn labs.d3_lab3_chatbot.app:app --reload
Open:             http://127.0.0.1:8000           (chat UI)
                  http://127.0.0.1:8000/docs      (API explorer)

Architecture:  Browser (static/) --JSON over HTTP--> FastAPI endpoints (this file)
               --> service.chat() --> Claude Messages API
The API key lives ONLY in the server's environment. The browser never sees it.
"""
from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from common import config
from common.sessions import SessionStore
from labs.d3_lab3_chatbot import service
from labs.d3_lab3_chatbot.models import (ChatRequest, ChatResponse, ErrorResponse, HistoryItem,
                                         HistoryResponse, SessionCreated, Usage)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
STATIC = Path(__file__).parent / "static"

app = FastAPI(title="AsterBot - Claude chatbot", version="1.0.0")
# CORS is only needed if the frontend is served from a DIFFERENT origin (e.g. a React dev server
# on :5173). List exact origins; never use "*" together with credentials.
app.add_middleware(CORSMiddleware, allow_origins=config.ALLOWED_ORIGINS,
                   allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type"])
app.mount("/static", StaticFiles(directory=STATIC), name="static")
sessions = SessionStore()


@app.exception_handler(service.ChatServiceError)
def service_error(_: Request, exc: service.ChatServiceError):
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "model": config.MODEL, "prompt_version": service.SYSTEM_PROMPT_VERSION}


@app.post("/api/sessions", response_model=SessionCreated, status_code=201)
def new_session():
    return SessionCreated(session_id=sessions.create().id)


@app.post("/api/chat", response_model=ChatResponse,
          responses={404: {"model": ErrorResponse}, 503: {"model": ErrorResponse}})
def chat(req: ChatRequest):                      # sync def: FastAPI runs it in a worker thread
    message = req.message.strip()
    if not message:
        raise HTTPException(422, "Message is empty.")
    session = sessions.get(req.session_id) if req.session_id else sessions.create()
    if session is None:
        raise HTTPException(404, "Session not found or expired. Start a new conversation.")
    reply, usage = service.chat(session, message)
    return ChatResponse(session_id=session.id, reply=reply, turn=len(session.messages) // 2,
                        usage=Usage(input_tokens=usage.input_tokens, output_tokens=usage.output_tokens))


@app.get("/api/sessions/{session_id}/history", response_model=HistoryResponse)
def history(session_id: str):
    session = sessions.get(session_id)
    if session is None:
        raise HTTPException(404, "Session not found or expired.")
    return HistoryResponse(session_id=session_id,
                           messages=[HistoryItem(role=m["role"], content=m["content"]) for m in session.messages])


@app.delete("/api/sessions/{session_id}", status_code=204)
def end_session(session_id: str):
    sessions.delete(session_id)                  # idempotent: deleting twice is fine
