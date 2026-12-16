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
