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
        assert facts == (["I like Python"] if "Python" in text and "without" not in text else [])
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
            "text": "What should I work on in Python?", "route": "auto"
        }).status_code == 200
        assert "Let's work on Python." in a.get(f"/api/sessions/{sid}").text
        receipt = a.get(f"/api/sessions/{sid}").json()[-1]["receipt"]
        assert receipt["route"] == "general" and len(receipt["fact_ids"]) == 1
        assert a.post("/api/account/facts", headers=headers, json={"text": "I enjoy tennis"}).status_code == 200
        assert a.post(f"/api/sessions/{sid}/conversation", headers=headers, json={
            "text": "Explain Python without personalization", "route": "general", "use_memory": False,
            "request_id": "test-receipt-1234"
        }).status_code == 200
        receipt = a.get(f"/api/sessions/{sid}").json()[-1]["receipt"]
        assert receipt["fact_ids"] == [] and receipt["withheld"] == 2 and not receipt["memory_enabled"]
        assert a.post(f"/api/sessions/{sid}/conversation", headers=headers, json={
            "text": "Who approves spending now? Who approved it on February 20?", "route": "auto"
        }).status_code == 200
        run = a.get(f"/api/sessions/{sid}").json()[-1]["runs"][0]
        assert run["check"] == "verified"
        assert a.post(f"/api/sessions/{sid}/conversation", headers=headers, json={
            "text": "Who is Maya?", "route": "auto"
        }).status_code == 200
        lookup = a.get(f"/api/sessions/{sid}").json()[-1]
        assert "fictional Recall workspace" in lookup["response"] and lookup["receipt"]["source_ids"] == ["spend-v1"]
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
        assert "I like Python" in [f["fact"] for f in home["facts"]]
        assert home["sessions"][0]["id"] == sid
        db = connect()
        try:
            assert key not in db.execute("SELECT secret FROM model_settings").fetchone()["secret"]
            assert password not in db.execute("SELECT password FROM profiles").fetchone()["password"]
        finally:
            db.close()


def test_cloud_schema_marker_and_persistence(monkeypatch):
    import json
    import sqlite3
    import httpx
    from app.cloud_db import CloudDB, decode, encode
    from app.accounts import initialize, register, authenticate, save_provider, model_key
    from app.storage import session, message

    database = sqlite3.connect(":memory:", isolation_level=None)
    original = httpx.Client

    def reply(request):
        results = []
        payload = json.loads(request.content)
        for item in payload["requests"]:
            if item["type"] == "close":
                results.append({"type": "ok", "response": {"type": "close"}})
                continue
            stmt = item["stmt"]
            # Simulate hosted libSQL rejecting PRAGMA user_version writes.
            assert not stmt["sql"].strip().lower().startswith("pragma user_version=")
            cursor = database.execute(stmt["sql"], [decode(v) for v in stmt["args"]])
            results.append({"type": "ok", "response": {"type": "execute", "result": {
                "cols": [{"name": col[0]} for col in cursor.description or []],
                "rows": [[encode(v) for v in row] for row in cursor.fetchall()],
                "affected_row_count": max(cursor.rowcount, 0),
                "last_insert_rowid": str(cursor.lastrowid or 0),
            }}})
        return httpx.Response(200, json={"baton": "mock-stream", "results": results})

    monkeypatch.setattr(httpx, "Client", lambda **kw: original(transport=httpx.MockTransport(reply), **kw))
    monkeypatch.setenv("ACCOUNT_MODE", "yes")
    monkeypatch.setenv("RECALL_KEY_ENCRYPTION", "test-only-secret-" * 4)
    db = CloudDB("libsql://mock.turso.io", "mock-token")
    try:
        initialize(db)
        assert db.execute("PRAGMA user_version").fetchone()["user_version"] == 1
        token = register(db, "Test", "testname", "safe-test-password", "test")
        owner = authenticate(db, token)
        save_provider(db, owner, "gemini", "A" * 39)
        assert model_key(db, owner) == ("A" * 39, "gemini")
        sid = session(db, owner)
        message(db, owner, sid, "hello", "Chat", "test-id", "hi")
        assert db.execute("SELECT response FROM messages WHERE id=?", ("test-id",)).fetchone()["response"] == "hi"
        assert db.execute("SELECT count(*) AS n FROM words").fetchone()["n"] > 0
        initialize(db)
        assert db.execute("PRAGMA user_version").fetchone()["user_version"] == 1
    finally:
        db.close()
        database.close()


def test_context_selector_is_bounded_and_conservative():
    from app.context import policy_question, select_facts
    records = [{"id": str(i), "fact": "Python example " + str(i)} for i in range(10)]
    records.append({"id": "unrelated", "fact": "I enjoy tennis"})
    assert len(select_facts("Help me learn Python", records)) == 6
    assert "unrelated" not in [r["id"] for r in select_facts("Help me learn Python", records)]
    assert select_facts("Help me learn Python", records, False) == []
    assert select_facts("hello", records) == []
    assert policy_question("Who approves spending now?")
    assert not policy_question("How do I design a travel approval policy?")
    assert not policy_question("Who approves spend at Google?")
    assert not policy_question("Who approves spend and travel?")
