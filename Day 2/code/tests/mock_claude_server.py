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
    return [{"type": "tool_use", "id": "toolu_mock_" + uuid.uuid4().hex[:12], "name": n, "input": i} for n, i in calls]


def build_reply(body: dict) -> dict:
    messages = body.get("messages", [])
    last = messages[-1] if messages else {"content": ""}
    tools = [t.get("name") for t in body.get("tools", []) if isinstance(t, dict)]
    content: list[dict]
    stop = "end_turn"

    last_blocks = last.get("content") if isinstance(last.get("content"), list) else []
    tool_results = [b for b in last_blocks if isinstance(b, dict) and b.get("type") == "tool_result"]
    fmt = (body.get("output_config") or {}).get("format")

    if tool_results:
        # second turn of a tool loop: maybe chain another tool, else answer
        first_q = _text_of(messages[0]["content"])
        used = {b.get("name") for m in messages if m["role"] == "assistant" and isinstance(m["content"], list)
                for b in m["content"] if isinstance(b, dict) and b.get("type") == "tool_use"}
        remaining = [c for c in _decide_tools(first_q, tools) if c["name"] not in used]
        if remaining and "then" in first_q.lower():
            content, stop = remaining[:1], "tool_use"
        else:
            summary = "; ".join(str(r.get("content"))[:160] for r in tool_results)
            content = [{"type": "text", "text": f"[MOCK] Using the tool results ({summary}) here is the answer."}]
    elif fmt and fmt.get("type") == "json_schema":
        content = [{"type": "text", "text": json.dumps(_sample(fmt["schema"]))}]
    elif tools:
        q = _text_of(last.get("content", ""))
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
        content = [{"type": "text", "text": f"[MOCK] Response to a {len(q)}-character prompt. "
                    "category=security; priority=high; reason=mock. <summary>Mock summary.</summary>"}]

    in_tok = len(json.dumps(body)) // 4
    return {"id": "msg_mock_" + uuid.uuid4().hex[:16], "type": "message", "role": "assistant",
            "model": body.get("model"), "content": content, "stop_reason": stop,
            "stop_sequence": None, "stop_details": None,
            "usage": {"input_tokens": in_tok, "output_tokens": 40}}


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("content-length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        if self.path.startswith("/v1/messages/count_tokens"):
            payload = {"input_tokens": len(json.dumps(body)) // 4}
        elif self.path.startswith("/v1/messages"):
            if "temperature" in body:
                return self._send(400, {"type": "error", "error": {"type": "invalid_request_error",
                                  "message": "temperature: Extra inputs are not permitted"}})
            payload = build_reply(body)
        else:
            return self._send(404, {"type": "error", "error": {"type": "not_found_error", "message": "mock"}})
        self._send(200, payload)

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
