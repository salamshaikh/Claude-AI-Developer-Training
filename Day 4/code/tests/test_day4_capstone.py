"""Knowledge Assistant v4 API end to end against the LOCAL mock Claude API (control flow only)."""
import os
import threading
from http.server import HTTPServer

import chromadb
import pytest

os.environ["KA_V4_NO_AUTOSTART"] = "1"


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    from tests.mock_claude_server import Handler
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    from common import claude
    claude.client = claude.client.with_options(base_url=f"http://127.0.0.1:{server.server_port}", api_key="mock")
    from common import config
    config.LOG_DIR = str(tmp_path_factory.mktemp("logs"))
    from fastapi.testclient import TestClient
    from knowledge_assistant.api_v4 import create_app
    from rag.embeddings import HashingEmbedder
    from rag.pipeline import RAGPipeline
    from rag.store import VectorStore
    e = HashingEmbedder()
    kb = RAGPipeline(e, VectorStore(e, client=chromadb.EphemeralClient(), collection="t_cap"))
    kb.ingest_folder("data/kb_docs")
    app = create_app("emp-key-000000000001:employee,mgr-key-000000000001:account_manager,"
                     "sup-key-000000000001:support_agent,adm-key-000000000001:admin", kb)
    yield TestClient(app, raise_server_exceptions=False)
    server.shutdown()


H = {r: {"X-API-Key": f"{r[:3]}-key-000000000001"} for r in ("employee", "mgr", "support", "admin")}


def test_health(client):
    j = client.get("/api/v4/health").json()
    assert j["version"] == "4.0.0" and j["chunks"] > 0


def test_ask_requires_key(client):
    assert client.post("/api/v4/ask", json={"question": "hi"}).status_code == 401


def test_ask_grounded(client):
    j = client.post("/api/v4/ask", headers=H["employee"], json={"question": "What are the core working hours?"}).json()
    assert j["found"] and any("employee_handbook" in s for s in j["sources"])


def test_agent_and_approval(client):
    sid = client.post("/api/v4/agent/sessions", headers=H["support"]).json()["session_id"]
    j = client.post("/api/v4/agent", headers=H["support"],
                    json={"session_id": sid, "message": "Please apply a credit of GBP 120 to CUST-1001"}).json()
    assert j["pending_approvals"]
    aid = j["pending_approvals"][0]
    assert client.post(f"/api/v4/approvals/{aid}", headers=H["support"], json={"approve": True}).status_code == 403
    r = client.post(f"/api/v4/approvals/{aid}", headers=H["mgr"], json={"approve": True}).json()
    assert r["status"] == "executed"


def test_audit_admin_only(client):
    assert client.get("/api/v4/audit", headers=H["employee"]).status_code == 403
    assert isinstance(client.get("/api/v4/audit", headers=H["admin"]).json(), list)
