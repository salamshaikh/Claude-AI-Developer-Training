"""Lab 3 - request and response models: the JSON contract between frontend and backend."""
from __future__ import annotations

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    session_id: str | None = Field(default=None, description="Omit to start a new conversation")
    message: str = Field(min_length=1, max_length=4000)


class Usage(BaseModel):
    input_tokens: int
    output_tokens: int


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    turn: int
    usage: Usage


class SessionCreated(BaseModel):
    session_id: str


class HistoryItem(BaseModel):
    role: str
    content: str


class HistoryResponse(BaseModel):
    session_id: str
    messages: list[HistoryItem]


class ErrorResponse(BaseModel):
    detail: str
