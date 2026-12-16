import httpx
from fastapi.testclient import TestClient
from verifier.compare import examples, delegated
from verifier.server import app, verify


def test_verifier(monkeypatch):
    monkeypatch.setenv("VERIFIER_KEY", "d" * 48)
    client = TestClient(app)
    assert (
        client.get("/.well-known/agent-card.json").json()["skills"][0]["id"] == "verify"
    )
    for req, want in examples():
        expected = verify(req)
        got = delegated(client, req)
        assert got.verdict == expected.verdict == want
        assert got.sources == expected.sources

    def timeout(*a, **kw):
        raise httpx.ReadTimeout("test")

    monkeypatch.setattr(client, "post", timeout)
    assert delegated(client, req) is None
    assert verify(req).verdict == want
