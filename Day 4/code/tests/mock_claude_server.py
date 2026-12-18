"""A tiny LOCAL imitation of the Messages API, for testing control flow offline.

It is NOT Claude. Its replies are canned so that every script can be run end to
end without an API key (tool calls, JSON outputs, multi-turn loops). Every
reply starts with [MOCK] so nobody mistakes it for real model output.

Run:   python tests/mock_claude_server.py      (listens on 127.0.0.1:8765)
Then:  set ANTHROPIC_BASE_URL=http://127.0.0.1:8765 and ANTHROPIC_API_KEY=mock
"""
from __future__ import annotations

import json
import re
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer


def _sample(schema: dict, defs: dict | None = None, key: str = ""):
    defs = defs or schema.get("$defs", {})
    if "$ref" in schema:
        return _sample(defs[schema["$ref"].split("/")[-1]], defs, key)
    if "anyOf" in schema:
        return _sample(schema["anyOf"][0], defs, key)
    if "enum" in schema:
        return schema["enum"][0]
    if schema.get("format") == "date":
        return "2026-12-28"
    if schema.get("format") == "date-time":
        return "2026-12-28T10:00:00Z"
    t = schema.get("type")
    if isinstance(t, list):
        t = t[0]
    if t == "object":
        return {k: _sample(v, defs, k) for k, v in schema.get("properties", {}).items()}
    if t == "array":
        return [_sample(schema.get("items", {}), defs, key)]
    if t == "integer":
        return 3
    if t == "number":
        return 0.8
    if t == "boolean":
        return True
    if t == "null":
        return None
    return f"[MOCK {key or 'text'}]"


def _text_of(content) -> str:
    if isinstance(content, str):
        return content
    return " ".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")


def _decide_tools(question: str, tool_names: list[str]) -> list[dict]:
    q = question.lower()
    calls = []
    if "company_lookup" in tool_names and re.search(r"polic|expens|hotel|remote|system|contact|wms|procure|ai usage", q):
        coll = "systems" if re.search(r"system|wms", q) else "contacts" if "contact" in q else "policies"
        calls.append(("company_lookup", {"collection": coll, "query": " ".join(q.split()[:6]), "max_results": 3}))
    if "get_weather" in tool_names:
        for city in ["london", "manchester", "mumbai", "bengaluru", "new york", "nairobi", "lagos", "dubai", "atlantis"]:
            if city in q:
                calls.append(("get_weather", {"city": city.title()}))
                break
    if "calculator" in tool_names:
        m = re.search(r"[\d.(][\d\s.+\-*/()%^]*[\d)]", question)
        if m and re.search(r"[+\-*/^%]", m.group(0)):
            calls.append(("calculator", {"expression": m.group(0).strip()}))
        elif re.search(r"percent|%|growth|total|how much", q) and re.findall(r"\d+(?:\.\d+)?", question):
            nums = re.findall(r"\d+(?:\.\d+)?", question)
            calls.append(("calculator", {"expression": " * ".join(nums[:2]) if len(nums) > 1 else nums[0] + " * 1"}))
    # ---- Day 4 tools
    if "knowledge_search" in tool_names and re.search(
            r"polic|leave|holiday|expens|hotel|handbook|wms|error|sla|refund|credit limit|discount|"
            r"chief|company|cancel|core hours|remote|goodwill|first response|rule", q):
        calls.append(("knowledge_search", {"query": question.strip()[:200], "top_k": 3}))
    if "course_search" in tool_names and re.search(r"course|training|catalogue|trn-", q):
        calls.append(("course_search", {"query": " ".join(re.findall(r"rag|python|claude|agents?|wms|trn-\d+", q)[:2])}))
    ids = re.findall(r"CUST-\d{3,5}", question, re.IGNORECASE)
    if "customer_lookup" in tool_names:
        calls += [("customer_lookup", {"customer_id": i.upper()}) for i in ids[:2]]
    if "draft_email" in tool_names and ids and re.search(r"draft|e-?mail", q):
        calls.append(("draft_email", {"customer_id": ids[0].upper(), "subject": "[MOCK] Account follow-up",
                                      "body": "[MOCK] Dear customer, thank you for your business. Kind regards."}))
    m = re.search(r"credit of (?:gbp|£)\s?([\d.,]+)", q)
    if "apply_account_credit" in tool_names and ids and m:
        calls.append(("apply_account_credit", {"customer_id": ids[0].upper(),
                                               "amount_gbp": float(m.group(1).replace(",", "")),
                                               "reason": "[MOCK] goodwill credit requested by user"}))
    return [{"type": "tool_use", "id": "toolu_mock_" + uuid.uuid4().hex[:12], "name": n, "input": i} for n, i in calls]


def _last_user_text(messages: list) -> str:
    for m in reversed(messages):
        if m.get("role") == "user":
            t = _text_of(m.get("content", ""))
            if t.strip() and not t.startswith("[Application note"):
                return t
    return ""


def _search_result_reply(results: list[dict]) -> list[dict]:
    """Day 4: imitate search_result citations (type search_result_location)."""
    blocks = [{"type": "text", "text": "[MOCK] Based on the knowledge base, "}]
    for i, r in enumerate(results[:2]):
        content = r.get("content") or [{"text": ""}]
        blocks.append({"type": "text", "text": f"mock grounded fact {i + 1}",
                       "citations": [{"type": "search_result_location", "cited_text": content[0].get("text", "")[:120],
                                      "source": r.get("source"), "title": r.get("title"),
                                      "search_result_index": i, "start_block_index": 0, "end_block_index": 1}]})
        blocks.append({"type": "text", "text": ". "})
    return blocks


def _blocks(messages: list, kind: str) -> list[dict]:
    out = []
    for m in messages:
        if isinstance(m.get("content"), list):
            out += [b for b in m["content"] if isinstance(b, dict) and b.get("type") == kind]
    return out


def _citation_reply(docs: list[dict]) -> list[dict]:
    """Day 3: imitate the citations response shape (several text blocks, some with citations)."""
    blocks = [{"type": "text", "text": "[MOCK] According to the document, "}]
    for i, d in enumerate(docs[:2]):
        src = d.get("source", {})
        title = d.get("title")
        if src.get("media_type") == "application/pdf" or src.get("type") == "file":
            cit = {"type": "page_location", "cited_text": "[MOCK cited sentence]", "document_index": i,
                   "document_title": title, "start_page_number": 1, "end_page_number": 2}
        else:
            text = src.get("data", "")
            cit = {"type": "char_location", "cited_text": text[:60], "document_index": i,
                   "document_title": title, "start_char_index": 0, "end_char_index": min(60, len(text))}
        blocks.append({"type": "text", "text": f"mock fact {i + 1}", "citations": [cit]})
        blocks.append({"type": "text", "text": ". "})
    return blocks


def build_reply(body: dict) -> dict:
    messages = body.get("messages", [])
    last = messages[-1] if messages else {"content": ""}
    tools = [t.get("name") for t in body.get("tools", []) if isinstance(t, dict)]
    content: list[dict]
    stop = "end_turn"

    last_blocks = last.get("content") if isinstance(last.get("content"), list) else []
    tool_results = [b for b in last_blocks if isinstance(b, dict) and b.get("type") == "tool_result"]
    fmt = (body.get("output_config") or {}).get("format")

    if any(not b.get("text") for b in _blocks(messages, "text")):
        return _error(400, "messages: text content blocks must be non-empty")
    docs = _blocks(messages, "document")
    images = _blocks(messages, "image")
    if fmt and docs and any((d.get("citations") or {}).get("enabled") for d in docs):
        return _error(400, "citations cannot be combined with output_config.format")

    top_results = [b for b in (last_blocks or []) if isinstance(b, dict) and b.get("type") == "search_result"]
    tool_choice = (body.get("tool_choice") or {}).get("type")
    all_text = " ".join(_text_of(m.get("content", "")) for m in messages)
    if docs and any((d.get("citations") or {}).get("enabled") for d in docs) and not tools:
        content = _citation_reply(docs)
    elif top_results:
        content = _search_result_reply(top_results)
    elif tool_choice == "none":
        content = [{"type": "text", "text": "[MOCK] Limit reached: here is a best-effort answer from the results so far."}]
    elif fmt and fmt.get("type") == "json_schema" and "<source id=" in all_text:
        ids = re.findall(r'<source id="(S\d+)"', all_text)
        content = [{"type": "text", "text": json.dumps({"answer": "[MOCK] grounded answer from the sources.",
                                                        "answer_found": True, "source_ids": ids[:2] + ["S99"]})}]
    elif tool_results:
        # second turn of a tool loop: maybe chain another tool, else answer
        first_q = _last_user_text(messages)
        used = {b.get("name") for m in messages if m["role"] == "assistant" and isinstance(m["content"], list)
                for b in m["content"] if isinstance(b, dict) and b.get("type") == "tool_use"}
        remaining = [c for c in _decide_tools(first_q, tools) if c["name"] not in used]
        drafts = re.findall(r"DRAFT-[0-9a-f]{6}", json.dumps(tool_results))
        sr = [b for r in tool_results if isinstance(r.get("content"), list)
              for b in r["content"] if isinstance(b, dict) and b.get("type") == "search_result"]
        if "send_email" in tools and "send_email" not in used and drafts and "send" in first_q.lower():
            content = [{"type": "tool_use", "id": "toolu_mock_" + uuid.uuid4().hex[:12], "name": "send_email",
                        "input": {"draft_id": drafts[0]}}]
            stop = "tool_use"
        elif remaining and "then" in first_q.lower():
            content, stop = remaining[:1], "tool_use"
        elif sr:
            content = _search_result_reply(sr)
        else:
            summary = "; ".join(str(r.get("content"))[:160] for r in tool_results)
            content = [{"type": "text", "text": f"[MOCK] Using the tool results ({summary}) here is the answer."}]
    elif fmt and fmt.get("type") == "json_schema":
        content = [{"type": "text", "text": json.dumps(_sample(fmt["schema"]))}]
    elif tools:
        q = _last_user_text(messages)
        calls = _decide_tools(q, tools)
        if calls and "then" in q.lower():
            calls = calls[:1]  # sequential: one step at a time
        if calls:
            content = [{"type": "text", "text": "[MOCK] I'll use a tool for that."}] + calls
            stop = "tool_use"
        else:
            content = [{"type": "text", "text": "[MOCK] No tool needed: here is a direct answer."}]
    else:
        q = _text_of(last.get("content", ""))
        wrap = re.search(r"[Ww]rap[^<]*<(\w+)>", q)
        if wrap:
            tag = wrap.group(1)
            content = [{"type": "text", "text": f"<{tag}>\n[MOCK] item 1\n[MOCK] item 2\n</{tag}>"}]
            return {"id": "msg_mock_" + uuid.uuid4().hex[:16], "type": "message", "role": "assistant",
                    "model": body.get("model"), "content": content, "stop_reason": "end_turn",
                    "stop_sequence": None, "stop_details": None,
                    "usage": {"input_tokens": len(json.dumps(body)) // 4, "output_tokens": 30}}
        seen = f" I received {len(docs)} document block(s) and {len(images)} image block(s)." if docs or images else ""
        content = [{"type": "text", "text": f"[MOCK] Response to a {len(q)}-character prompt.{seen} "
                    "category=security; priority=high; reason=mock. <summary>Mock summary.</summary>"}]

    in_tok = len(json.dumps(body)) // 4
    return {"id": "msg_mock_" + uuid.uuid4().hex[:16], "type": "message", "role": "assistant",
            "model": body.get("model"), "content": content, "stop_reason": stop,
            "stop_sequence": None, "stop_details": None,
            "usage": {"input_tokens": in_tok, "output_tokens": 40}}


class _MockError(Exception):
    def __init__(self, code, payload):
        self.code, self.payload = code, payload


def _error(code: int, message: str):
    raise _MockError(code, {"type": "error", "error": {"type": "invalid_request_error", "message": message}})


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("content-length", 0))
        raw = self.rfile.read(length)
        if self.path.startswith("/v1/files"):      # Day 3: Files API upload (multipart body)
            return self._send(200, {"id": "file_mock_" + uuid.uuid4().hex[:12], "type": "file",
                                    "filename": "upload", "mime_type": "application/pdf",
                                    "size_bytes": len(raw), "created_at": "2026-12-17T00:00:00Z",
                                    "downloadable": False})
        body = json.loads(raw or b"{}")
        if self.path.startswith("/v1/messages/count_tokens"):
            payload = {"input_tokens": len(json.dumps(body)) // 4}
        elif self.path.startswith("/v1/messages"):
            if "temperature" in body:
                return self._send(400, {"type": "error", "error": {"type": "invalid_request_error",
                                  "message": "temperature: Extra inputs are not permitted"}})
            try:
                payload = build_reply(body)
            except _MockError as e:
                return self._send(e.code, e.payload)
        else:
            return self._send(404, {"type": "error", "error": {"type": "not_found_error", "message": "mock"}})
        self._send(200, payload)

    def do_DELETE(self):
        if self.path.startswith("/v1/files/"):
            return self._send(200, {"id": self.path.rsplit("/", 1)[-1], "type": "file_deleted"})
        self._send(404, {"type": "error", "error": {"type": "not_found_error", "message": "mock"}})

    def _send(self, code, payload):
        data = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("content-type", "application/json")
        self.send_header("request-id", "req_mock")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print("Mock Claude API on http://127.0.0.1:8765 (Ctrl+C to stop)")
    HTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
