"""Two-phase API assertions for a disposable Docker stack."""

import sys
import os
from pathlib import Path
import httpx

client = httpx.Client(
    base_url=os.environ.get("TEST_URL", "http://127.0.0.1:3100"),
    headers={"Authorization": "Bearer " + os.environ["MEMORY_KEY"]},
    trust_env=False,
)
assert client.get("/readyz").json()["mode"] == "offline"
assert client.get("/livez").is_success


def ask(**kw):
    sid = client.post("/api/sessions").json()["id"]
    return (
        client.post(
            "/api/sessions/" + sid + "/messages",
            json={"text": "Who approves spend?", **kw},
        )
        .raise_for_status()
        .json()
    )


file = Path(sys.argv[2])
if sys.argv[1] == "before":
    assert ask()["answer"]["style"] == "Three bullets"
    default = next(
        p for p in client.get("/api/memory").json() if p["scope"] == "global"
    )
    assert client.delete("/api/memory/" + default["id"]).is_success
    paused = ask(fault="pause")
    assert paused["state"] == "paused"
    file.write_text(paused["id"])
else:
    assert ask()["answer"]["style"] is None
    assert ask(workflow="finance")["answer"]["style"] == "Detailed"
    r = (
        client.post("/api/runs/" + file.read_text() + "/resume")
        .raise_for_status()
        .json()
    )
    assert r["answer"]["claims"][0]["person"] == "Ravi"
    assert r["answer"]["style"] is None
    assert [e["status"] for e in r["events"]] == ["ok", "transient", "ok"]
    print("Restart, deletion and cross-process resume verified")
