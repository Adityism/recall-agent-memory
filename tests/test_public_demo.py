from fastapi.testclient import TestClient
from app.api import app


def test_public_demo_isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("MEMORY_DB", str(tmp_path / "guests.db"))
    monkeypatch.setenv("PUBLIC_DEMO", "yes")
    monkeypatch.setenv("COOKIE_SECURE", "no")
    headers = {"X-Recall": "1"}
    with TestClient(app) as a, TestClient(app) as b:
        assert a.get("/readyz").status_code == 200
        assert a.get("/api/home").status_code == 401
        assert a.get("/api/demo").json()["enabled"]
        for visitor in (a, b):
            assert visitor.post("/api/demo", json={}, headers=headers).status_code == 200
        home = a.get("/api/home").json()
        assert len(home["memories"]) == 2
        sid = home["sessions"][0]["id"]
        assert b.get(f"/api/sessions/{sid}").status_code == 404
        result = a.post(f"/api/sessions/{sid}/messages", headers=headers,
                        json={"text": "Who approves spend now? Who approved it on February 20?"})
        assert result.status_code == 200
        assert [c["person"] for c in result.json()["answer"]["claims"]] == ["Ravi", "Maya"]
        assert b.get("/api/memory").json() != []


def test_visitor_provider_routing(tmp_path, monkeypatch):
    import json
    import httpx
    from app import model

    monkeypatch.setenv("MEMORY_DB", str(tmp_path / "providers.db"))
    monkeypatch.setenv("PUBLIC_DEMO", "yes")
    monkeypatch.setenv("COOKIE_SECURE", "no")
    seen = []
    keys = {"gemini": "A" * 39, "openai": "sk-" + "B" * 39}
    original = httpx.AsyncClient

    def reply(request):
        body = json.loads(request.content)
        name = "gemini" if body["model"] == "gemini-3.1-flash-lite" else "openai"
        seen.append(name)
        assert request.headers["authorization"] == "Bearer " + keys[name]
        host = "generativelanguage.googleapis.com" if name == "gemini" else "api.openai.com"
        assert request.url.host == host
        if name == "gemini":
            assert body["response_format"]["type"] == "json_schema"
            assert body["reasoning_effort"] == "minimal"
        proposal = {"status": "answered", "claims": [
            {"date": "2026-03-12", "person": "Ravi", "id": "spend-v2"}
        ], "style": "Three bullets"}
        return httpx.Response(200, json={
            "choices": [{"message": {"content": json.dumps(proposal)}}],
            "usage": {"prompt_tokens": 350, "completion_tokens": 42},
        })

    monkeypatch.setattr(
        model.httpx, "AsyncClient",
        lambda **kw: original(transport=httpx.MockTransport(reply), **kw),
    )
    headers = {"X-Recall": "1"}
    with TestClient(app) as client:
        assert client.post("/api/demo", json={}, headers=headers).status_code == 200
        sid = client.get("/api/home").json()["sessions"][0]["id"]
        path = f"/api/sessions/{sid}/messages"
        for name, key in keys.items():
            response = client.post(path, json={"text": "Who approves spend?"}, headers={
                **headers, "X-Recall-Provider": name, "X-Recall-Provider-Key": key,
            })
            assert response.status_code == 200
            assert response.json()["answer"]["status"] == "answered"
            assert key not in response.text
        assert client.post(path, json={"text": "Who approves spend?"}, headers=headers).json()["mode"] == "offline"
        assert client.post(path, json={"text": "Who approves spend?"}, headers={
            **headers, "X-Recall-Provider": "gemini", "X-Recall-Provider-Key": keys["openai"],
        }).status_code == 422
        assert seen == ["gemini", "openai"]
