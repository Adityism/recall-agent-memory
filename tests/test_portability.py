import asyncio
import json
import socket
import httpx
import pytest
from app import model
from app.provider import endpoint
from app.harness import submit, acquire
from app.domain import Turn
from app.storage import connect, authenticate, session, memories, change
from demo import prepare, check_port


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    for name in [
        "RECALL_BASE_URL",
        "RECALL_API_KEY",
        "RECALL_MODEL",
        "RECALL_TOKEN_FIELD",
        "OPENAI_API_KEY",
        "MEMORY_DB",
        "COOKIE_SECURE",
        "ALLOW_DEMO",
    ]:
        monkeypatch.setenv(name, "")
        monkeypatch.delenv(name, raising=False)


def test_local_launcher_reuses_state(tmp_path):
    key = prepare(tmp_path)
    db = connect()
    p = authenticate(db, key)
    change(
        db,
        p,
        next(m["id"] for m in memories(db, p) if m["scope"] == "global"),
        "delete",
    )
    db.close()
    assert prepare(tmp_path) == key
    db = connect()
    assert [m["scope"] for m in memories(db, p)] == ["finance"]
    db.close()


@pytest.mark.parametrize(
    "url",
    [
        "http://example.test/api",
        "https://key@host.test/v1",
        "https://host.test/v1?secret=1",
        "https://host.test/v1#bad",
        "file:///demo",
    ],
)
def test_provider_rejects_unsafe_destinations(monkeypatch, url):
    monkeypatch.setenv("RECALL_BASE_URL", url)
    monkeypatch.setenv("RECALL_MODEL", "snapshot-1")
    monkeypatch.setenv("RECALL_API_KEY", "custom-token")
    with pytest.raises(ValueError):
        endpoint()


def test_custom_provider_contract(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENAI_API_KEY", "do-not-forward")
    monkeypatch.setenv("RECALL_BASE_URL", "http://127.0.0.1:11434/v1/")
    monkeypatch.setenv("RECALL_MODEL", "acme/model-1")
    monkeypatch.setenv("RECALL_TOKEN_FIELD", "max_tokens")
    with pytest.raises(ValueError):
        endpoint()
    monkeypatch.setenv("RECALL_API_KEY", "custom-token")
    assert "custom-token" not in repr(endpoint())

    def reply(req):
        payload = json.loads(req.content)
        assert req.headers["authorization"] == "Bearer custom-token"
        assert str(req.url) == "http://127.0.0.1:11434/v1/chat/completions"
        assert payload["model"] == "acme/model-1" and payload["max_tokens"] == 350
        assert "max_completion_tokens" not in payload
        proposal = {
            "status": "answered",
            "claims": [{"date": "2026-03-12", "person": "Ravi", "id": "spend-v2"}],
            "style": "Three bullets",
        }
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": json.dumps(proposal)}}],
                "usage": {"prompt_tokens": 350, "completion_tokens": 42},
            },
        )

    key = prepare(tmp_path)
    db = connect()
    p = authenticate(db, key)
    original = httpx.AsyncClient
    monkeypatch.setattr(
        model.httpx,
        "AsyncClient",
        lambda **kw: original(transport=httpx.MockTransport(reply), **kw),
    )
    r = asyncio.run(
        submit(db, p, session(db, p), Turn(text="Who approves spend?"), mode="live")
    )
    assert r["answer"]["claims"][0]["person"] == "Ravi"
    assert (
        r["model"] == "127.0.0.1:11434/acme/model-1"
        and r["usage"]["estimated"] is False
    )
    assert "custom-token" not in json.dumps(r)
    paused = asyncio.run(
        submit(
            db,
            p,
            session(db, p),
            Turn(text="Who approves spend?", fault="pause"),
            mode="live",
        )
    )
    monkeypatch.setenv("RECALL_MODEL", "acme/model-2")
    from fastapi import HTTPException

    with pytest.raises(HTTPException):
        acquire(db, p, paused["id"])
    db.close()


def test_port_probe_allows_restart_but_rejects_active_server():
    with socket.create_server(("127.0.0.1", 0)) as listener:
        address = listener.getsockname()
        with pytest.raises(OSError):
            check_port(address[1])
        with socket.create_connection(address, timeout=3) as client:
            conn, _ = listener.accept()
            conn.close()
            assert not client.recv(1)
    check_port(address[1])
