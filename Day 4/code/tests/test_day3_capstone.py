"""Knowledge Assistant v3.0 web API, end to end against the LOCAL mock Claude server.

Run:  python -m pytest -q tests/test_day3_capstone.py
"""
import os
import threading
from http.server import HTTPServer
from pathlib import Path

import pytest

from tests.mock_claude_server import Handler

SAMPLES = Path(__file__).resolve().parents[1] / "data" / "samples"


@pytest.fixture(scope="module")
def client():
    server = HTTPServer(("127.0.0.1", 8766), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    os.environ["ANTHROPIC_BASE_URL"] = "http://127.0.0.1:8766"
    os.environ["ANTHROPIC_API_KEY"] = "mock"
    import importlib

    import common.claude
    importlib.reload(common.claude)                       # rebuild the SDK client with the mock URL
    from fastapi.testclient import TestClient
    import knowledge_assistant.web.server as srv
    for mod in ("knowledge_assistant.chains", "knowledge_assistant.documents", "common.tool_loop",
                "common.extraction", "knowledge_assistant.web.server"):
        importlib.reload(importlib.import_module(mod))
    import knowledge_assistant.web.server as srv
    yield TestClient(srv.app)
    server.shutdown()


@pytest.fixture
def sid(client):
    return client.post("/api/sessions").json()["session_id"]


def upload(client, sid, name):
    with open(SAMPLES / name, "rb") as f:
        return client.post(f"/api/sessions/{sid}/documents", files={"file": (name, f)})


def test_health(client):
    assert client.get("/api/health").json()["version"] == "4.0.0"


def test_upload_pdf_and_image(client, sid):
    r = upload(client, sid, "invoice_INV-2026-0412.pdf")
    assert r.status_code == 201 and r.json()["kind"] == "pdf" and r.json()["pages"] == 1
    r = upload(client, sid, "receipt_hotel.png")
    assert r.status_code == 201 and r.json()["kind"] == "image"
    assert len(client.get(f"/api/sessions/{sid}/documents").json()) == 2


def test_reject_fake_pdf(client, sid):
    r = client.post(f"/api/sessions/{sid}/documents", files={"file": ("evil.pdf", b"MZ\x90\x00 not a pdf")})
    assert r.status_code == 422


def test_summary_extract_and_qa(client, sid):
    doc = upload(client, sid, "contract_msa_brightwave.pdf").json()
    assert "MOCK" in client.post(f"/api/sessions/{sid}/documents/{doc['id']}/summary").json()["summary"]
    ex = client.post(f"/api/sessions/{sid}/documents/{doc['id']}/extract").json()
    assert ex["classification"]["category"] and ex["schema"]
    r = client.post("/api/chat", json={"session_id": sid, "message": "When does it start?", "mode": "documents"})
    assert r.status_code == 200 and r.json()["grounded"] is True and r.json()["sources"]


def test_policy_and_tools_modes(client, sid):
    assert client.post("/api/chat", json={"session_id": sid, "message": "Hotel limit in Leeds?"}).status_code == 200
    r = client.post("/api/chat", json={"session_id": sid, "message": "Calculate 3 * 110", "mode": "tools"})
    assert r.status_code == 200


def test_secret_rejected(client, sid):
    r = client.post("/api/chat", json={"session_id": sid, "message": "my key is sk-ant-abcdefghijklmnop"})
    assert r.status_code == 422


def test_history_and_reset(client, sid):
    client.post("/api/chat", json={"session_id": sid, "message": "Hotel limit in Leeds?"})
    assert len(client.get(f"/api/sessions/{sid}/history").json()["transcript"]) == 1
    client.delete(f"/api/sessions/{sid}")
    assert client.get(f"/api/sessions/{sid}/history").status_code == 404
