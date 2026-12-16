import asyncio
import os
import sys
from datetime import date
from fastapi.testclient import TestClient
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from app.admin import add
from app.api import app
from app.domain import TODAY, Proposal, Claim
from app.evidence import Reads, ingest, policy
from app.storage import Owner, connect, digest
from app import model
from .test_core import ask
from .conftest import KEY


def test_scopes_and_pending(client):
    r = ask(client, "Maybe concise replies would work.")
    assert r["pending"]
    assert ask(client, "Who approves spend?")["answer"]["style"] == "Three bullets"
    assert client.patch(
        "/api/memory/" + r["preference_id"], json={"action": "confirm"}
    ).is_success
    r = ask(client, "Who approves spend?")
    assert r["answer"]["style"] == "Concise"
    assert (
        ask(
            client, "Who approves spend? Use a paragraph this time.", workflow="finance"
        )["answer"]["style"]
        == "Paragraph"
    )
    assert (
        ask(client, "Who approves spend?", workflow="finance")["answer"]["style"]
        == "Detailed"
    )
    pid = r["preference"]["id"]
    updated = client.patch(
        "/api/memory/" + pid, json={"action": "edit", "style": "Paragraph"}
    ).json()[0]
    assert updated["replaces"] == pid
    assert ask(client, "Who approves travel?")["answer"]["style"] == "Paragraph"
    assert client.patch(
        "/api/memory/" + updated["id"], json={"action": "revoke"}
    ).is_success
    assert ask(client, "Who approves spend?")["answer"]["style"] is None


def test_dates(client):
    for q, name in [
        ("Who approves spend on 2026-02-28?", "Maya"),
        ("Who approves spend on March 1?", "Ravi"),
        ("Who approves hiring on 20 February?", "Ada"),
        ("Who approves hiring as of 20 February?", "Jon"),
    ]:
        r = ask(client, q)
        assert r["answer"]["claims"][0]["person"] == name
    assert ask(client, "Who approves access?")["answer"]["status"] == "clarify"
    assert ask(client, "Who approves vacation?")["answer"]["status"] == "abstain"
    assert (
        ask(client, "Who approves travel?", valid_at="2025-12-31")["answer"]["status"]
        == "abstain"
    )
    assert ask(client, "Who approves travel?")["path"] == "fast"


def test_storage(client):
    db = connect()
    p = Owner("Northstar Labs", "priya")
    assert not ingest(db, p.w, policy())
    assert not ingest(db, p.w, policy(version="draft"), published=False)
    assert not Reads(db, p, date.fromisoformat(TODAY)).read("spend-draft")
    assert not Reads(db, p, date(2026, 2, 20)).read("hiring-v2")
    sid = client.post("/api/sessions").json()["id"]
    body = {"request_id": "request-123456", "text": "Always use concise replies."}
    url = "/api/sessions/" + sid + "/messages"
    for _ in range(2):
        assert client.post(url, json=body).is_success
    assert len(client.get("/api/sessions/" + sid).json()) == 1
    assert (
        client.post(
            url, json={"text": "Who approves spend?", "user": "sam"}
        ).status_code
        == 422
    )


def test_auth_and_isolation(client):
    db = connect()
    a = Owner("Northstar Labs", "priya")
    b = Owner("Elsewhere", "priya")
    add(db, b, "R", "r" * 48)
    ingest(db, b.w, policy("Mallory"))
    ingest(db, b.w, policy("Mallory", source="private"))
    db.execute(
        "UPDATE accounts SET token=? WHERE w=? AND u=?", (digest("b" * 48), a.w, "sam")
    )
    r = ask(client, "Who approves travel?", fault="pause")
    pid = client.get("/api/memory").json()[0]["id"]
    assert client.get("/api/sources/private").status_code == 404
    assert all(
        d.person != "Mallory"
        for d in Reads(db, a, date.fromisoformat(TODAY)).search("spend", "spend")
    )
    assert client.get("/api/sources/spend-v1").json()["person"] == "Maya"
    for key in ["b" * 48, "r" * 48]:
        with TestClient(app, headers={"Authorization": "Bearer " + key}) as c:
            assert c.get("/api/memory").json() == []
            assert c.get("/api/runs").json() == []
            assert c.get("/api/sessions/" + r["session"]).status_code == 404
            assert c.get("/api/runs/" + r["id"]).status_code == 404
            assert c.post("/api/runs/" + r["id"] + "/resume").status_code == 404
            assert (
                c.post(
                    "/api/runs/" + r["id"] + "/compare", json={"config": "B2"}
                ).status_code
                == 404
            )
            assert c.delete("/api/memory/" + pid).status_code == 404
    with TestClient(app) as c:
        assert c.get("/api/home").status_code == 401
        assert c.post("/api/login", json={"key": KEY}).status_code == 403
        assert (
            c.post(
                "/api/login", headers={"X-Recall": "1"}, json={"key": "bad" * 15}
            ).status_code
            == 401
        )
    assert len(client.get("/api/memory").json()) == 2


def test_recovery(client):
    q = "Who approves spend?"
    r = ask(client, q, fault="pause")
    assert r["state"] == "paused"
    url = "/api/runs/" + r["id"] + "/resume"
    res = client.post(url).json()
    assert res["answer"]["status"] == "answered"
    assert [e["status"] for e in res["events"]] == ["ok", "transient", "ok"]
    assert client.post(url).status_code == 409
    failed = ask(client, q, fault="repeat")
    assert failed["answer"]["status"] == "tool_failure"
    assert len(failed["events"]) == 3
    paused = ask(client, q, fault="pause")
    ask(client, "Always use concise replies.")
    assert client.post("/api/runs/" + paused["id"] + "/resume").status_code == 409


def test_provider_and_support(client, monkeypatch):
    async def fail(*a):
        raise model.ProviderError()

    monkeypatch.setattr(model, "propose", fail)
    assert ask(client, "Who approves spend?")["answer"]["status"] == "provider_failure"

    async def invalid(*a):
        raise ValueError()

    monkeypatch.setattr(model, "propose", invalid)
    assert ask(client, "Who approves spend?")["answer"]["status"] == "invalid_output"

    async def unsupported(*a):
        return Proposal(
            status="answered",
            claims=[Claim(date=TODAY, person="Mallory", id="spend-v2")],
            style="Three bullets",
        ), {"input": 5, "output": 5}

    monkeypatch.setattr(model, "propose", unsupported)
    r = ask(client, "Who approves spend?")
    assert not r["answer"]["claims"] and r["rejected"] == ["spend-v2"]


def test_mcp_stdio(client):
    async def other_client():
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "app.tools"],
            env={"MEMORY_DB": os.environ["MEMORY_DB"], "MEMORY_KEY": KEY},
        )
        async with stdio_client(params) as (reader, writer):
            async with ClientSession(reader, writer) as m:
                await m.initialize()
                tools = (await m.list_tools()).tools
                assert len(tools) == 4 and all(
                    t.annotations.readOnlyHint for t in tools
                )
                assert all(not t.inputSchema["additionalProperties"] for t in tools)
                r = await m.call_tool("read_evidence", {"source": "spend-v2"})
                assert r.structuredContent["records"][0]["person"] == "Ravi"
                for name, args in [
                    (
                        "search_evidence",
                        {"topic": "spend", "query": "spend", "w": "Elsewhere"},
                    ),
                    (
                        "get_effective_preference",
                        {"workflow": "general", "user": "sam"},
                    ),
                    ("delete_memory", {}),
                    ("lookup_policy_at_time", {"topic": "spend", "dates": []}),
                ]:
                    assert (await m.call_tool(name, args)).isError

    asyncio.run(other_client())


def test_token_and_time_limits(client, monkeypatch):
    from app import harness

    monkeypatch.setattr(harness, "TOKENS", 10)
    assert ask(client, "Who approves travel?")["answer"]["status"] == "budget_exhausted"
    monkeypatch.setattr(harness, "TOKENS", 3200)

    async def slow(*args):
        await asyncio.sleep(1)

    monkeypatch.setattr(harness, "DEADLINE", 0.08)
    monkeypatch.setattr(model, "propose", slow)
    r = ask(client, "Who approves travel?")
    assert r["answer"]["status"] == "budget_exhausted"
    assert len(r["events"]) <= 4


def test_live_adapter_wire_contract(monkeypatch):
    import httpx
    import json
    import pytest

    monkeypatch.setenv("OPENAI_API_KEY", "test-only-token")
    http_client = httpx.AsyncClient

    def fake(request):
        assert request.url.path == "/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer test-only-token"
        content = json.loads(request.content)
        assert content["model"] == model.MODEL
        assert "tools" not in content
        return httpx.Response(
            200,
            json={
                "usage": {"prompt_tokens": 11, "completion_tokens": 6},
                "choices": [
                    {
                        "message": {
                            "content": '{"status":"abstain","claims":[],"style":null}'
                        }
                    }
                ],
            },
        )

    def timeout(request):
        raise httpx.ReadTimeout("simulated")

    for transport in [fake, timeout]:
        monkeypatch.setattr(
            model.httpx,
            "AsyncClient",
            lambda **kwargs: http_client(
                transport=httpx.MockTransport(transport), **kwargs
            ),
        )
        if transport == fake:
            a, u = asyncio.run(model.propose({}, "live"))
            assert a.status == "abstain" and u == {
                "input": 11,
                "output": 6,
                "estimated": False,
            }
        else:
            with pytest.raises(model.ProviderError):
                asyncio.run(model.propose({}, "live"))


def test_rotated_credentials_and_fresh_reads(client):
    from fastapi import HTTPException
    import pytest

    p = Owner("Northstar Labs", "priya")
    db = connect()
    reads = Reads(db, p, date.fromisoformat(TODAY))
    assert reads.preference("general").style == "Three bullets"
    paused = ask(client, "Who approves travel?", fault="pause")
    db.execute(
        "UPDATE accounts SET token=?,rev=rev+1 WHERE w=? AND u=?",
        (digest("y" * 48), *p.key),
    )
    with pytest.raises(HTTPException):
        reads.preference("general")
    assert client.get("/api/memory").status_code == 401
    with TestClient(app, headers={"Authorization": "Bearer " + "y" * 48}) as c:
        assert c.post("/api/runs/" + paused["id"] + "/resume").status_code == 409
    db.close()
