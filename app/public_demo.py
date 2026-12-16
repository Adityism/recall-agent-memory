"""Opt-in, resource-bounded public demo using fictional policies only."""
import os
import secrets
from datetime import datetime, timedelta, timezone

from .domain import Turn
from .evidence import demo_docs, ingest
from .harness import submit
from .storage import Owner, atomic, digest, migrate, require, session, uid

WORKSPACE = "Northstar Labs (demo)"
MAX_VISITORS = 100
MAX_WRITES = 100


def enabled():
    return os.getenv("PUBLIC_DEMO") == "yes"


def initialize(db):
    migrate(db)
    db.execute("""CREATE TABLE IF NOT EXISTS demo_guests (
        u TEXT PRIMARY KEY, expires TEXT NOT NULL, writes INTEGER NOT NULL DEFAULT 0
    )""")
    for doc in demo_docs():
        ingest(db, WORKSPACE, doc)


def sweep(db, now):
    expired = db.execute("SELECT u FROM demo_guests WHERE expires<=?", (now,)).fetchall()
    for guest in expired:
        for table in ("runs", "preferences", "events", "messages", "sessions", "accounts"):
            db.execute(f"DELETE FROM {table} WHERE w=? AND u=?", (WORKSPACE, guest["u"]))
        db.execute("DELETE FROM demo_guests WHERE u=?", (guest["u"],))


async def create_guest(db):
    require(enabled(), 404, "Public demo unavailable.")
    p = Owner(WORKSPACE, uid())
    key = secrets.token_urlsafe(48)
    now = datetime.now(timezone.utc)
    with atomic(db):
        sweep(db, now.isoformat())
        require(db.execute("SELECT count(*) AS n FROM demo_guests").fetchone()["n"] < MAX_VISITORS,
                429, "Demo is at capacity. Try again later.")
        db.execute("INSERT INTO accounts(w,u,display,token) VALUES(?,?,?,?)", (*p.key, "Demo visitor", digest(key)))
        db.execute("INSERT INTO demo_guests(u,expires) VALUES(?,?)", (p.u, (now + timedelta(hours=8)).isoformat()))
    for text in ("Use three bullets by default.", "Give me detailed answers only for finance reviews.",
                 "Who approves spend now? Who approved it on February 20?"):
        await submit(db, p, session(db, p), Turn(text=text), "offline")
    return key


def authorize_guest(db, p, mutate):
    if not enabled() or p.w != WORKSPACE:
        return
    now = datetime.now(timezone.utc).isoformat()
    with atomic(db):
        guest = db.execute("SELECT expires,writes FROM demo_guests WHERE u=?", (p.u,)).fetchone()
        require(guest and guest["expires"] > now, 401, "Demo session expired. Start a new one.")
        if mutate:
            require(guest["writes"] < MAX_WRITES, 429, "Demo session limit reached.")
            db.execute("UPDATE demo_guests SET writes=writes+1 WHERE u=?", (p.u,))
