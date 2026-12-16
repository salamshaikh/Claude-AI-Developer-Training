"""Lesson 2: the same API call without the SDK, using only the standard library."""
import _path  # noqa: F401
import json
import os
import urllib.error
import urllib.request

from common import MODEL

key = os.getenv("ANTHROPIC_API_KEY")
if not key:
    raise SystemExit("ANTHROPIC_API_KEY is not set.")

body = {"model": MODEL, "max_tokens": 1024,
        "messages": [{"role": "user", "content": "Explain JSON in one sentence."}]}
request = urllib.request.Request(
    "https://api.anthropic.com/v1/messages",
    data=json.dumps(body).encode("utf-8"),
    headers={"x-api-key": key,                      # who is calling
             "anthropic-version": "2026-10-21",     # which API contract
             "content-type": "application/json"},   # format of the body
    method="POST",
)
try:
    with urllib.request.urlopen(request, timeout=60) as response:
        print("HTTP", response.status, "| request-id:", response.headers.get("request-id"))
        print(json.dumps(json.load(response), indent=2))
except urllib.error.HTTPError as err:
    print("HTTP", err.code, err.read().decode("utf-8"))
except urllib.error.URLError as err:
    print("Network problem:", err.reason)
