from fastapi.testclient import TestClient
from app.api import app
from app import model
from app.storage import connect


def test_private_accounts_and_persistence(tmp_path, monkeypatch):
    monkeypatch.setenv("ACCOUNT_MODE", "yes")
    monkeypatch.setenv("PUBLIC_DEMO", "no")
    monkeypatch.setenv("COOKIE_SECURE", "no")
    monkeypatch.setenv("MEMORY_DB", str(tmp_path / "accounts.db"))
    monkeypatch.setenv("RECALL_KEY_ENCRYPTION", "test-only-secret-" * 4)
    headers = {"X-Recall": "1"}
    key = "A" * 39
    password = "a-long-test-password"

    async def reply(text, history, facts, styles):
        assert "I like Python" in facts
        return "Let's work on Python."

    monkeypatch.setattr(model, "converse", reply)
    with TestClient(app) as a, TestClient(app) as b:
        for client, username in [(a, "alice"), (b, "bob")]:
            assert client.post("/api/account/register", headers=headers, json={
                "name": username.capitalize(), "username": username, "password": password
            }).status_code == 200
        assert a.put("/api/account/model", headers=headers, json={
            "provider": "gemini", "key": key
        }).status_code == 200
        assert a.post("/api/account/facts", headers=headers, json={"text": "I like Python"}).status_code == 200
        sid = a.post("/api/sessions", headers=headers, json={}).json()["id"]
        assert b.get(f"/api/sessions/{sid}").status_code == 404
        assert b.get("/api/home").json()["facts"] == []
        assert b.get("/api/home").json()["provider"] is None
        assert a.post(f"/api/sessions/{sid}/conversation", headers=headers, json={
            "text": "What should I work on?"
        }).status_code == 200
        assert "Let's work on Python." in a.get(f"/api/sessions/{sid}").text
        assert key not in a.get("/api/home").text
        old = a.cookies.get("recall")
        assert a.post("/api/logout", headers=headers, json={}).status_code == 200
        assert a.get("/api/home", headers={"Authorization": "Bearer " + old}).status_code == 401
    with TestClient(app) as a:
        assert a.post("/api/account/login", headers=headers, json={
            "username": "alice", "password": password
        }).status_code == 200
        home = a.get("/api/home").json()
        assert home["provider"] == "gemini"
        assert home["facts"][0]["fact"] == "I like Python"
        assert home["sessions"][0]["id"] == sid
        db = connect()
        try:
            assert key not in db.execute("SELECT secret FROM model_settings").fetchone()["secret"]
            assert password not in db.execute("SELECT password FROM profiles").fetchone()["password"]
        finally:
            db.close()
