import json
import logging
import os
import re
import sqlite3
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from time import perf_counter
from typing import Literal
from fastapi import Depends, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field, SecretStr
from .storage import (
    connect,
    authenticate,
    session,
    owned,
    memories,
    change,
    get_run,
    require,
)
from .domain import Turn, Strict, Style, Config, TODAY
from .provider import endpoint, visitor_provider
from .harness import submit, execute, acquire
from .evidence import Reads
from . import public_demo

@asynccontextmanager
async def lifespan(_app):
    if public_demo.enabled():
        if MODE != "offline":
            raise RuntimeError("Public demos must use offline mode.")
        db = connect()
        try:
            public_demo.initialize(db)
        finally:
            db.close()
    yield


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
logger = logging.getLogger("uvicorn.error")
MODE = os.getenv("MEMORY_MODE", "offline")
if MODE not in ("offline", "live"):
    raise RuntimeError("MEMORY_MODE must be offline or live.")
if MODE == "live":
    endpoint()


class Login(Strict):
    key: SecretStr = Field(min_length=32, max_length=256)


class Edit(Strict):
    action: Literal["confirm", "edit", "revoke"]
    style: Style | None = None


class Compare(Strict):
    config: Config


@app.middleware("http")
async def headers(request: Request, call_next):
    start = perf_counter()
    if (
        request.method not in ("GET", "HEAD")
        and request.headers.get("x-recall") != "1"
        and not request.headers.get("authorization")
    ):
        return JSONResponse({"detail": "Missing request header"}, status_code=403)
    try:
        response = await call_next(request)
    except sqlite3.Error:
        response = JSONResponse(
            {"detail": "Database unavailable. Retry shortly."}, status_code=503
        )
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": "default-src 'self'; font-src 'self' data:; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'self'",
        }
    )
    route = request.scope.get("route")
    logger.info(
        json.dumps(
            dict(
                route=getattr(route, "path", "static"),
                method=request.method,
                status=response.status_code,
                ms=round((perf_counter() - start) * 1000, 1),
            )
        )
    )
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, error):
    return JSONResponse({"detail": "Check your input and try again."}, status_code=422)


async def database():
    db = connect()
    try:
        yield db
    finally:
        db.close()


async def authorized(request: Request, db=Depends(database)):
    auth = request.headers.get("authorization", "")
    key = auth[7:] if auth.startswith("Bearer ") else request.cookies.get("recall")
    p = authenticate(db, key)
    public_demo.authorize_guest(db, p, request.method not in ("GET", "HEAD"))
    return db, p


@app.get("/livez")
async def live():
    return {"status": "alive"}


@app.get("/readyz")
async def ready(db=Depends(database)):
    require(
        db.execute("PRAGMA user_version").fetchone()["user_version"] == 1,
        503,
        "Run migrations",
    )
    db.execute("SELECT id FROM runs LIMIT 1")
    return {"status": "ready", "mode": MODE}


@app.get("/api/demo")
async def demo_status():
    return {"enabled": public_demo.enabled()}


@app.post("/api/demo")
async def demo_login(response: Response, db=Depends(database)):
    require(MODE == "offline", 404, "Public demo unavailable.")
    token = await public_demo.create_guest(db)
    response.set_cookie("recall", token, max_age=28800,
                        secure=os.getenv("COOKIE_SECURE", "yes") != "no",
                        httponly=True, samesite="strict")
    return {"ok": True}


@app.post("/api/login")
async def login(body: Login, response: Response, db=Depends(database)):
    token = body.key.get_secret_value()
    authenticate(db, token)
    response.set_cookie(
        "recall",
        token,
        max_age=28800,
        secure=os.getenv("COOKIE_SECURE", "yes") != "no",
        httponly=True,
        samesite="strict",
    )
    return {"ok": True}


@app.post("/api/logout")
async def logout(response: Response):
    response.delete_cookie("recall")
    return {"ok": True}


@app.get("/api/home")
async def home(auth=Depends(authorized)):
    db, p = auth
    name = db.execute(
        "SELECT display FROM accounts WHERE w=? AND u=?", p.key
    ).fetchone()["display"]
    chats = db.execute(
        "SELECT id,title,created FROM sessions WHERE w=? AND u=? ORDER BY rowid DESC",
        p.key,
    ).fetchall()
    return dict(
        name=name,
        workspace=p.w,
        mode=MODE,
        clock=TODAY,
        sessions=chats,
        memories=memories(db, p),
    )


@app.post("/api/sessions")
async def new_chat(auth=Depends(authorized)):
    db, p = auth
    return dict(id=session(db, p))


@app.get("/api/sessions/{sid}")
async def chat(sid: str, auth=Depends(authorized)):
    db, p = auth
    owned(db, p, "sessions", sid)
    messages = db.execute(
        "SELECT id,text,response,created FROM messages WHERE w=? AND u=? AND session=? ORDER BY rowid",
        (*p.key, sid),
    ).fetchall()
    for m in messages:
        rows = db.execute(
            "SELECT id FROM runs WHERE w=? AND u=? AND message=? ORDER BY rowid",
            (*p.key, m["id"]),
        ).fetchall()
        m["runs"] = [get_run(db, p, r["id"]) for r in rows]
    return messages


def supplied_key(request, owner):
    key = request.headers.get("X-Recall-Provider-Key")
    if key is None:
        return None, "openai"
    require(public_demo.enabled() and owner.w == public_demo.WORKSPACE,
            403, "Visitor API keys are only supported in the public demo.")
    provider = request.headers.get("X-Recall-Provider", "openai")
    require(provider in ("openai", "gemini"), 422, "Choose OpenAI or Gemini.")
    pattern = r"sk-[A-Za-z0-9_-]{16,512}" if provider == "openai" else r"(?!sk-)[A-Za-z0-9_.~+\/=-]{24,512}"
    require(re.fullmatch(pattern, key), 422, "Enter a valid API key for the selected provider.")
    return key, provider


@app.post("/api/sessions/{sid}/messages")
async def send(sid: str, turn: Turn, request: Request, auth=Depends(authorized)):
    key, provider = supplied_key(request, auth[1])
    with visitor_provider(key, provider):
        return await submit(*auth, sid, turn, "live" if key else MODE)


@app.get("/api/memory")
async def memory(auth=Depends(authorized)):
    return memories(*auth)


@app.patch("/api/memory/{pid}")
async def edit(pid: str, body: Edit, auth=Depends(authorized)):
    change(*auth, pid, body.action, body.style)
    return memories(*auth)


@app.delete("/api/memory/{pid}")
async def delete(pid: str, auth=Depends(authorized)):
    change(*auth, pid, "delete")
    return memories(*auth)


@app.get("/api/sources")
async def sources(auth=Depends(authorized)):
    return Reads(*auth, date.fromisoformat(TODAY)).records()


@app.get("/api/sources/{id}")
async def source(id: str, auth=Depends(authorized)):
    return require(Reads(*auth, date.fromisoformat(TODAY)).read(id))


@app.get("/api/runs")
async def runs(auth=Depends(authorized)):
    db, p = auth
    return db.execute(
        """SELECT r.id,r.session,r.message,m.text,json_extract(r.checkpoint,'$.config') as config
       FROM runs r JOIN messages m ON r.w=m.w AND r.u=m.u AND r.message=m.id
       WHERE r.w=? AND r.u=? AND r.state='complete' AND json_extract(r.checkpoint,'$.comparison') IS NULL
       ORDER BY r.rowid DESC""",
        p.key,
    ).fetchall()


@app.get("/api/runs/{rid}")
async def run(rid: str, auth=Depends(authorized)):
    return get_run(*auth, rid)


@app.post("/api/runs/{rid}/compare")
async def compare(rid: str, body: Compare, request: Request, auth=Depends(authorized)):
    r = get_run(*auth, rid)
    require(r["state"] == "complete", 409, "Finish the original run first.")
    key, provider = supplied_key(request, auth[1])
    with visitor_provider(key, provider):
        return await submit(*auth, r["session"], Turn(text="compare", config=body.config), "live" if key else MODE, rid)


@app.post("/api/runs/{rid}/resume")
async def resume(rid: str, request: Request, auth=Depends(authorized)):
    run = get_run(*auth, rid)
    key, provider = supplied_key(request, auth[1])
    require(run.get("mode") == ("live" if key else MODE), 409, "Restore the original run mode before resuming.")
    with visitor_provider(key, provider):
        acquire(*auth, rid)
        return await execute(*auth, rid)


dist = Path(__file__).resolve().parents[1] / "web/dist"
if dist.exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="ui")
