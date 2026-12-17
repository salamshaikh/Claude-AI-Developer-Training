"""Day 3 web tests: FastAPI endpoints with the Claude call replaced by a fake (offline, no key).

Run:  python -m pytest -q tests/test_day3_web.py
"""
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from labs.d3_lab3_chatbot import app as chatbot_app
from labs.d3_lab3_chatbot import service


def fake_response(text="Hello from the fake", stop="end_turn"):
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], stop_reason=stop,
                           usage=SimpleNamespace(input_tokens=10, output_tokens=5))


@pytest.fixture
def client(monkeypatch):
    calls = []

    def fake_create(**params):
        calls.append(params)
        return fake_response(f"reply {len(calls)}")
    monkeypatch.setattr(service, "create_message", fake_create)
    c = TestClient(chatbot_app.app)
    c.calls = calls
    return c


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_index_served(client):
    r = client.get("/")
    assert r.status_code == 200 and "AsterBot" in r.text


def test_chat_keeps_history(client):
    r1 = client.post("/api/chat", json={"message": "Hi, I'm Amira"}).json()
    r2 = client.post("/api/chat", json={"session_id": r1["session_id"], "message": "What's my name?"}).json()
    assert r2["turn"] == 2
    sent = client.calls[-1]["messages"]
    assert [m["role"] for m in sent] == ["user", "assistant", "user"]       # full history sent
    assert sent[0]["content"] == "Hi, I'm Amira"


def test_system_prompt_is_server_side(client):
    client.post("/api/chat", json={"message": "hello"})
    assert client.calls[-1]["system"] == service.SYSTEM_PROMPT


def test_validation_errors(client):
    assert client.post("/api/chat", json={"message": ""}).status_code == 422
    assert client.post("/api/chat", json={"message": "x" * 4001}).status_code == 422
    assert client.post("/api/chat", json={}).status_code == 422


def test_unknown_session_404(client):
    r = client.post("/api/chat", json={"session_id": "nope", "message": "hi"})
    assert r.status_code == 404


def test_reset(client):
    sid = client.post("/api/chat", json={"message": "hi"}).json()["session_id"]
    assert client.delete(f"/api/sessions/{sid}").status_code == 204
    assert client.get(f"/api/sessions/{sid}/history").status_code == 404


def test_api_failure_maps_to_503(monkeypatch):
    import anthropic
    import httpx

    def boom(**_):
        raise anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com"))
    monkeypatch.setattr(service, "create_message", boom)
    c = TestClient(chatbot_app.app)
    r = c.post("/api/chat", json={"message": "hi"})
    assert r.status_code == 503 and "try again" in r.json()["detail"].lower()


def test_failed_call_does_not_change_history(monkeypatch, client):
    sid = client.post("/api/chat", json={"message": "first"}).json()["session_id"]
    import anthropic
    import httpx

    def boom(**_):
        raise anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com"))
    monkeypatch.setattr(service, "create_message", boom)
    client.post("/api/chat", json={"session_id": sid, "message": "second"})
    hist = client.get(f"/api/sessions/{sid}/history").json()["messages"]
    assert len(hist) == 2


def test_lab1_api_rejects_non_pdf():
    from labs.d3_lab1_pdf_analyzer.api import app as lab1
    r = TestClient(lab1).post("/api/analyze", files={"file": ("x.pdf", b"not a pdf at all")})
    assert r.status_code == 422 and "not a PDF" in r.json()["detail"]


def test_lab2_api_rejects_bad_profile_and_type():
    from labs.d3_lab2_image_analyzer.api import app as lab2
    c = TestClient(lab2)
    assert c.post("/api/images/analyze", data={"profile": "nope"},
                  files={"file": ("a.png", b"x")}).status_code == 422
    assert c.post("/api/images/analyze", files={"file": ("a.png", b"GIF? no")}).status_code == 422
