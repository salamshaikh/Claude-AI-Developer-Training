"""A tiny fake of the Messages API, for practising errors safely and for free.
Run in a second terminal:  python tools/mock_api.py
The model name in the request chooses the scenario."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ERRORS = {
    "mock-429": (429, "rate_limit_error", "Number of requests has exceeded your rate limit."),
    "mock-529": (529, "overloaded_error", "Overloaded."),
    "mock-500": (500, "api_error", "Internal server error."),
    "mock-too-long": (400, "invalid_request_error", "prompt is too long"),
    "mock-too-large": (413, "request_too_large", "Request exceeds the maximum size."),
}


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))) or b"{}")
        model = body.get("model", "")
        if model in ERRORS:
            status, kind, text = ERRORS[model]
            payload = {"type": "error", "error": {"type": kind, "message": text},
                       "request_id": "req_mock"}
        else:
            status = 200
            payload = {"id": "msg_mock", "type": "message", "role": "assistant", "model": model,
                       "content": [{"type": "text", "text": "Hello from the mock server."}],
                       "stop_reason": "end_turn", "stop_sequence": None,
                       "usage": {"input_tokens": 12, "output_tokens": 7}}
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.send_header("request-id", "req_mock")
        if status == 429:
            self.send_header("retry-after", "2")
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    print("Mock API on http://127.0.0.1:8765  (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
