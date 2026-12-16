"""Single-host store. All user data operations bind both parts of the principal."""

import hashlib
import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException


def now():
    return datetime.now(timezone.utc).isoformat()


def uid():
    return secrets.token_hex(12)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def require(test, code=404, text="Record unavailable"):
    if not test:
        raise HTTPException(code, text)
    return test


@dataclass(frozen=True)
class Owner:
    w: str
    u: str

    @property
    def key(self):
        return self.w, self.u


def connect(path=None):
    if path is None and os.getenv("TURSO_DATABASE_URL"):
        from .cloud_db import CloudDB
        return CloudDB(os.environ["TURSO_DATABASE_URL"], os.environ["TURSO_AUTH_TOKEN"])
    path = path or os.environ.get("MEMORY_DB", "data/memory.db")
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, isolation_level=None, timeout=2)
    db.row_factory = lambda cur, row: dict(zip([c[0] for c in cur.description], row))
    db.executescript("PRAGMA foreign_keys=ON; PRAGMA secure_delete=ON;")
    return db


def migrate(db):
    version = db.execute("PRAGMA user_version").fetchone()["user_version"]
    if version > 1:
        raise ValueError("Database is newer than this release")
    if version == 0:
        if isinstance(db, sqlite3.Connection):
            db.execute("PRAGMA journal_mode=WAL")
        db.executescript(Path(__file__).with_name("schema.sql").read_text())


@contextmanager
def atomic(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def authenticate(db, token):
    account = (
        db.execute(
            "SELECT w,u FROM accounts WHERE token=?", (digest(token),)
        ).fetchone()
        if token
        else None
    )
    return Owner(**require(account, 401, "Sign in with your access key."))


def event(db, p, kind, origin):
    db.execute(
        "INSERT INTO events VALUES(?,?,?,?,?,?)", (*p.key, uid(), kind, origin, now())
    )


def revision(db, p):
    row = db.execute(
        "SELECT rev FROM accounts WHERE w=? AND u=? AND token IS NOT NULL", p.key
    ).fetchone()
    return require(row, 403, "Access revoked")["rev"]


def owned(db, p, table, id):
    assert table in ("runs", "messages", "sessions", "preferences")
    return require(
        db.execute(
            f"SELECT * FROM {table} WHERE w=? AND u=? AND id=?", (*p.key, id)
        ).fetchone()
    )


def session(db, p):
    sid = uid()
    db.execute(
        "INSERT INTO sessions VALUES(?,?,?,?,?)", (*p.key, sid, "New chat", now())
    )
    return sid


def message(db, p, sid, text, title, mid, response=None):
    owned(db, p, "sessions", sid)
    db.execute(
        "INSERT INTO messages VALUES(?,?,?,?,?,?,?)",
        (*p.key, mid, sid, text, response, now()),
    )
    db.execute(
        "UPDATE sessions SET title=? WHERE w=? AND u=? AND id=? AND title='New chat'",
        (title, *p.key, sid),
    )
    event(db, p, "message", mid)


def memories(db, p):
    return db.execute(
        """SELECT id,scope,style,status,source,start,stop,recorded,replaces,deleted
    FROM preferences WHERE w=? AND u=? AND status!='deleted' ORDER BY rowid DESC""",
        p.key,
    ).fetchall()


def save(db, p, scope, style, source, pending=False):
    t = now()
    pid = uid()
    old = None
    if not pending:
        prev = db.execute(
            """SELECT id FROM preferences WHERE w=? AND u=? AND scope=? AND status='active'""",
            (*p.key, scope),
        ).fetchone()
        old = prev and prev["id"]
        if old:
            db.execute(
                "UPDATE preferences SET status='superseded',stop=? WHERE w=? AND u=? AND id=?",
                (t, *p.key, old),
            )
    db.execute(
        "INSERT INTO preferences VALUES(?,?,?,?,?,?,?,?,?,?,?,NULL)",
        (
            *p.key,
            pid,
            scope,
            style,
            "pending" if pending else "active",
            source,
            None if pending else t,
            None,
            t,
            old,
        ),
    )
    event(db, p, "candidate" if pending else "save", pid)
    invalidate(db, p)
    return pid


def invalidate(db, p):
    db.execute("UPDATE accounts SET rev=rev+1 WHERE w=? AND u=?", p.key)
    db.execute(
        "UPDATE runs SET state='invalidated',checkpoint='{}' WHERE w=? AND u=? AND state IN ('paused','running')",
        p.key,
    )


def change(db, p, pid, action, style=None):
    with atomic(db):
        pref = owned(db, p, "preferences", pid)
        status = pref["status"]
        require(status != "deleted")
        if action == "edit":
            require(
                status == "active" and style,
                409,
                "Only active preferences can be edited.",
            )
            return save(db, p, pref["scope"], style, pref["source"])
        if action == "confirm":
            require(status == "pending", 409, "Already resolved")
            db.execute(
                "UPDATE preferences SET status='confirmed',stop=? WHERE w=? AND u=? AND id=?",
                (now(), *p.key, pid),
            )
            return save(db, p, pref["scope"], pref["style"], pref["source"])
        if action == "revoke":
            require(status in ("active", "pending"), 409, "Already inactive")
            db.execute(
                "UPDATE preferences SET status='revoked',stop=? WHERE w=? AND u=? AND id=?",
                (now(), *p.key, pid),
            )
        elif action == "delete":
            # Remove all edits sharing the original message. No snapshot may rehydrate this memory.
            source = pref["source"]
            db.execute(
                """UPDATE preferences SET style=NULL,scope=NULL,status='deleted',stop=coalesce(stop,?),deleted=?
                WHERE w=? AND u=? AND source=?""",
                (now(), now(), *p.key, source),
            )
            db.execute(
                """UPDATE messages SET text=NULL,response='Preference deleted.' WHERE w=? AND u=? AND id=?""",
                (*p.key, source),
            )
            # History inputs are ephemeral. Remove the whole comparison group if any
            # stored result used this preference, including an interrupted run.
            linked = db.execute(
                """SELECT DISTINCT message FROM runs WHERE w=? AND u=? AND (
               json_extract(checkpoint,'$.preference.id') IN
                  (SELECT id FROM preferences WHERE w=? AND u=? AND source=?)
               OR state IN ('running','paused'))""",
                (*p.key, *p.key, source),
            ).fetchall()
            for row in linked:
                args = (*p.key, row["message"])
                db.execute(
                    "UPDATE messages SET text=NULL,response='Run cleared after memory deletion.' WHERE w=? AND u=? AND id=?",
                    args,
                )
                db.execute("DELETE FROM runs WHERE w=? AND u=? AND message=?", args)
        else:
            raise HTTPException(422, "Unknown action")
        event(db, p, action, pid)
        invalidate(db, p)


def get_run(db, p, rid):
    row = owned(db, p, "runs", rid)
    return dict(
        id=rid,
        state=row["state"],
        created=row["created"],
        session=row["session"],
        message=row["message"],
        **json.loads(row["checkpoint"]),
    )


def checkpoint(db, p, rid, rev, cp, state):
    updated = db.execute(
        """UPDATE runs SET checkpoint=?,state=?,updated=?
      WHERE w=? AND u=? AND id=? AND rev=? AND state='running'
      AND EXISTS(SELECT 1 FROM accounts WHERE w=? AND u=? AND rev=? AND token IS NOT NULL)""",
        (json.dumps(cp), state, now(), *p.key, rid, rev, *p.key, rev),
    )
    require(updated.rowcount, 409, "Memory or access changed. Start a new run.")
