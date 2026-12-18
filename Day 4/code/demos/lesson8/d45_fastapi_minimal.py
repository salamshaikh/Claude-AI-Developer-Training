"""Demo 45 - The smallest useful FastAPI + Claude backend: one endpoint, typed request/response,
validation, error mapping and logging. Lab 3 grows this into a chatbot.

Run:   uvicorn demos.lesson8.d45_fastapi_minimal:app --reload
Try:   http://127.0.0.1:8000/docs   (interactive Swagger UI)
       curl -X POST http://127.0.0.1:8000/api/summarise -H "Content-Type: application/json" \
            -d '{"text": "Our WMS returned 429 errors all Thursday afternoon...", "style": "executive"}'
Test:  python -m demos.lesson8.d45_fastapi_minimal --selftest   (no server needed)
"""
from __future__ import annotations

import logging
import sys
import time
import uuid
from typing import Literal

import anthropic
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from common.claude import create_message, text_of

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("summariser")
app = FastAPI(title="Summariser API", version="1.0.0")

STYLES = {"plain": "one paragraph, max 80 words", "executive": "bottom line + 3 bullets, max 90 words",
          "key_points": "5 bullets, max 15 words each"}


class SummariseRequest(BaseModel):                    # FastAPI validates the JSON body for us (422 if wrong)
    text: str = Field(min_length=20, max_length=50_000)
    style: Literal["plain", "executive", "key_points"] = "plain"


class SummariseResponse(BaseModel):
    summary: str
    request_id: str
    input_tokens: int
    output_tokens: int


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/summarise", response_model=SummariseResponse)
def summarise(req: SummariseRequest):                 # sync def: FastAPI runs it in a thread pool
    rid = uuid.uuid4().hex[:8]
    t = time.time()
    try:
        r = create_message(max_tokens=600, messages=[{"role": "user", "content":
            f"<text>\n{req.text}\n</text>\nSummarise the text: {STYLES[req.style]}."}])
    except anthropic.RateLimitError:
        raise HTTPException(503, "AI service busy, retry shortly") from None
    except anthropic.APIConnectionError:
        raise HTTPException(502, "AI service unreachable") from None
    except anthropic.APIStatusError as e:
        log.error("rid=%s claude_status=%s", rid, e.status_code)
        raise HTTPException(502, "AI service error") from None
    log.info("rid=%s style=%s in=%s out=%s %.1fs", rid, req.style, r.usage.input_tokens,
             r.usage.output_tokens, time.time() - t)          # log metadata, never the user's text
    return SummariseResponse(summary=text_of(r), request_id=rid,
                             input_tokens=r.usage.input_tokens, output_tokens=r.usage.output_tokens)


if __name__ == "__main__" and "--selftest" in sys.argv:
    from fastapi.testclient import TestClient
    c = TestClient(app)
    print("GET /health ->", c.get("/health").json())
    bad = c.post("/api/summarise", json={"text": "too short"})
    print("POST short text ->", bad.status_code, bad.json()["detail"][0]["msg"])
    ok = c.post("/api/summarise", json={"text": "Our WMS returned 429 errors all Thursday afternoon and "
                                               "6 orders were delayed.", "style": "executive"})
    print("POST valid ->", ok.status_code, ok.json())
