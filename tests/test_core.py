def ask(c, q, **kwargs):
    sid = c.post("/api/sessions").json()["id"]
    res = c.post("/api/sessions/" + sid + "/messages", json={"text": q, **kwargs})
    assert res.status_code == 200, res.text
    return res.json()


def test_demo(client):
    q = "Who approves this now? Who approved it on 20 February?"
    r = ask(client, q)
    assert [c["person"] for c in r["answer"]["claims"]] == ["Ravi", "Maya"]
    assert r["answer"]["text"].count("•") == 3
    assert r["answer"]["excluded"] == ["spend-forward"]
    assert ask(client, q, workflow="finance")["answer"]["style"] == "Detailed"
    b = ask(client, q, config="B2")
    assert "spend-forward" in b["rejected"] and not b["answer"]["claims"]
    pid = next(
        m["id"] for m in client.get("/api/memory").json() if m["scope"] == "global"
    )
    assert client.delete("/api/memory/" + pid).is_success
    assert client.get("/api/runs/" + r["id"]).status_code == 404
    assert ask(client, q)["answer"]["style"] is None
