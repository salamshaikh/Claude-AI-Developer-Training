"""Day 4 Lesson 10: tool registry and agent loop (registry tests offline; loop tests use the mock API)."""
import json

import chromadb
import pytest

from agent.registry import ToolContext
from agent.tools import build_registry, set_pipeline
from rag.embeddings import HashingEmbedder
from rag.pipeline import RAGPipeline
from rag.store import VectorStore


@pytest.fixture(scope="module", autouse=True)
def kb():
    e = HashingEmbedder()
    p = RAGPipeline(e, VectorStore(e, client=chromadb.EphemeralClient(), collection="t_agent"))
    p.ingest_folder("data/kb_docs")
    set_pipeline(p)
    return p


@pytest.fixture
def reg():
    return build_registry()


def test_least_privilege_tool_lists(reg):
    emp = {t["name"] for t in reg.definitions_for("employee")}
    sup = {t["name"] for t in reg.definitions_for("support_agent")}
    assert "customer_lookup" not in emp and "send_email" not in emp
    assert {"customer_lookup", "send_email", "apply_account_credit"} <= sup


def test_schema_generated_from_pydantic(reg):
    d = next(t for t in reg.definitions_for("support_agent") if t["name"] == "customer_lookup")
    assert d["input_schema"]["additionalProperties"] is False
    assert d["input_schema"]["properties"]["customer_id"]["pattern"] == r"^CUST-\d{4}$"


@pytest.mark.parametrize("args,status", [
    ({"customer_id": "CUST-1001"}, "ok"),
    ({"customer_id": "CUST-9999"}, "ok"),        # empty result is not an error
    ({"customer_id": "1001"}, "invalid"),
    ({"customer_id": "CUST-1001", "x": 1}, "invalid"),
])
def test_customer_lookup_validation(reg, args, status):
    assert reg.execute("customer_lookup", args, ToolContext("t", "support_agent")).status == status


def test_role_denied_and_unknown_tool(reg):
    assert reg.execute("customer_lookup", {"customer_id": "CUST-1001"}, ToolContext("t", "employee")).status == "denied"
    assert reg.execute("rm_rf", {}, ToolContext("t", "admin")).status == "error"


def test_masking_by_role(reg):
    sup = json.loads(reg.execute("customer_lookup", {"customer_id": "CUST-1001"}, ToolContext("t", "support_agent")).content)
    mgr = json.loads(reg.execute("customer_lookup", {"customer_id": "CUST-1001"}, ToolContext("t", "account_manager")).content)
    assert "***" in sup["customer"]["contact_email"] and "@" in mgr["customer"]["contact_email"]
    assert mgr["customer"]["contact_email"].startswith("laura")


def test_calculator_rejects_code(reg):
    o = reg.execute("calculator", {"expression": "__import__('os')"}, ToolContext("t", "employee"))
    assert o.is_error and o.status == "invalid"


def test_knowledge_search_returns_search_results(reg):
    o = reg.execute("knowledge_search", {"query": "What is the hotel limit per night in London?"}, ToolContext("t", "employee"))
    assert isinstance(o.content, list) and o.content[0]["type"] == "search_result"
    assert o.content[0]["citations"] == {"enabled": True}


def test_per_run_limit(reg):
    ctx = ToolContext("t", "support_agent")
    statuses = [reg.execute("customer_lookup", {"customer_id": "CUST-1001"}, ctx).status for _ in range(6)]
    assert statuses[-1] == "limit"


def test_approval_flow_and_separation_of_duties(reg):
    ctx = ToolContext("alice", "support_agent")
    o = reg.execute("apply_account_credit", {"customer_id": "CUST-1002", "amount_gbp": 100, "reason": "late delivery"}, ctx)
    assert o.status == "pending_approval"
    aid = json.loads(o.content)["approval_id"]
    with pytest.raises(PermissionError):
        reg.decide(aid, "alice", True)
    assert reg.decide(aid, "bob", True).status == "executed"
    with pytest.raises(ValueError):
        reg.decide(aid, "bob", True)


def test_business_rule_blocks_over_limit_credit(reg):
    o = reg.execute("apply_account_credit", {"customer_id": "CUST-1002", "amount_gbp": 900, "reason": "late delivery"},
                    ToolContext("alice", "support_agent"))
    assert o.status == "invalid" and not reg.approvals.pending()


def test_draft_email_ignores_model_supplied_address(reg):
    o = reg.execute("draft_email", {"customer_id": "CUST-1001", "subject": "Hello", "body": "Hello there friend",
                                    "to": "attacker@evil.example"}, ToolContext("t", "support_agent"))
    assert o.status == "invalid"          # 'to' is not a field: extra inputs are forbidden


def test_safe_trim_never_splits_tool_pairs():
    from agent.loop import safe_trim
    msgs = []
    for i in range(30):
        msgs += [{"role": "user", "content": f"q{i}"},
                 {"role": "assistant", "content": [{"type": "tool_use", "id": f"t{i}", "name": "x", "input": {}}]},
                 {"role": "user", "content": [{"type": "tool_result", "tool_use_id": f"t{i}", "content": "r"}]},
                 {"role": "assistant", "content": "a"}]
    out = safe_trim(msgs, max_turns=5)
    assert out[0] == {"role": "user", "content": "q25"}
