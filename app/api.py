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
from . import public_demo, accounts, model, context
from .storage import message, uid, atomic
from .domain import candidate

@asynccontextmanager
async def lifespan(_app):
    if accounts.enabled():
        if os.getenv("REQUIRE_CLOUD_DB") == "yes" and not os.getenv("TURSO_DATABASE_URL"):
            raise RuntimeError("Account mode requires a durable cloud database.")
        db = connect()
        try:
            accounts.initialize(db)
        finally:
            db.close()
    elif public_demo.enabled():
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
    p = accounts.authenticate(db, key) if accounts.enabled() else authenticate(db, key)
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
    return {"enabled": public_demo.enabled() and not accounts.enabled(), "accounts": accounts.enabled()}


@app.post("/api/demo")
async def demo_login(response: Response, db=Depends(database)):
    require(MODE == "offline" and not accounts.enabled(), 404, "Public demo unavailable.")
    token = await public_demo.create_guest(db)
    response.set_cookie("recall", token, max_age=28800,
                        secure=os.getenv("COOKIE_SECURE", "yes") != "no",
                        httponly=True, samesite="strict")
    return {"ok": True}


@app.post("/api/login")
async def login(body: Login, response: Response, db=Depends(database)):
    require(not accounts.enabled(), 404)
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
async def logout(response: Response, request: Request, db=Depends(database)):
    if accounts.enabled():
        accounts.logout(db, request.cookies.get("recall"))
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
        workspace="Personal workspace" if accounts.enabled() else p.w,
        account=accounts.enabled(),
        provider=accounts.model_status(db, p) if accounts.enabled() else None,
        facts=accounts.facts(db, p) if accounts.enabled() else [],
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
    receipts = {}
    if accounts.enabled():
        receipts = {r["message"]: json.loads(r["payload"]) for r in db.execute(
            "SELECT c.message,c.payload FROM context_receipts c JOIN messages m ON c.w=m.w AND c.u=m.u AND c.message=m.id WHERE c.w=? AND c.u=? AND m.session=?",
            (*p.key, sid),
        ).fetchall()}
    run_groups = {}
    for row in db.execute(
        "SELECT id,state,created,session,message,checkpoint FROM runs WHERE w=? AND u=? AND session=? ORDER BY rowid",
        (*p.key, sid),
    ).fetchall():
        checkpoint = json.loads(row.pop("checkpoint"))
        run_groups.setdefault(row["message"], []).append({**row, **checkpoint})
    for m in messages:
        if m["id"] in receipts:
            m["receipt"] = receipts[m["id"]]
        m["runs"] = run_groups.get(m["id"], [])
    return messages


def supplied_key(request, owner, db):
    if accounts.enabled():
        return accounts.model_key(db, owner)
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
    key, provider = supplied_key(request, auth[1], auth[0])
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
    key, provider = supplied_key(request, auth[1], auth[0])
    mode = r.get("mode", MODE)
    require(mode != "live" or key or MODE == "live", 409, "Reconnect the original model provider.")
    with visitor_provider(key if mode == "live" else None, provider):
        return await submit(*auth, r["session"], Turn(text="compare", config=body.config), mode, rid)


@app.post("/api/runs/{rid}/resume")
async def resume(rid: str, request: Request, auth=Depends(authorized)):
    run = get_run(*auth, rid)
    key, provider = supplied_key(request, auth[1], auth[0])
    mode = run.get("mode", MODE)
    require(mode != "live" or key or MODE == "live", 409, "Restore the original run mode before resuming.")
    with visitor_provider(key if mode == "live" else None, provider):
        acquire(*auth, rid)
        return await execute(*auth, rid)



class AccountLogin(Strict):
    username: str = Field(min_length=3, max_length=32)
    password: SecretStr = Field(min_length=10, max_length=128)


class AccountRegister(AccountLogin):
    name: str = Field(min_length=2, max_length=60)


class ModelSettings(Strict):
    provider: Literal["openai", "gemini"]
    key: SecretStr = Field(min_length=24, max_length=512)


class Fact(Strict):
    text: str = Field(min_length=1, max_length=400)


class Conversation(Strict):
    text: str = Field(min_length=1, max_length=8000)
    route: Literal["auto", "general", "workspace"] = "general"
    use_memory: bool = True
    workflow: Literal["general", "finance", "engineering", "legal"] = "general"
    request_id: str | None = Field(None, pattern=r"^[a-zA-Z0-9_-]{10,64}$")


class ProfileName(Strict):
    name: str = Field(min_length=2, max_length=60)


def account_cookie(response, token):
    response.set_cookie("recall", token, max_age=30 * 86400,
        secure=os.getenv("COOKIE_SECURE", "yes") != "no", httponly=True, samesite="strict")


@app.post("/api/account/register")
async def register_account(body: AccountRegister, request: Request, response: Response, db=Depends(database)):
    token = accounts.register(db, body.name, body.username, body.password.get_secret_value(),
                              request.client.host if request.client else "unknown")
    account_cookie(response, token)
    return {"ok": True}


@app.post("/api/account/login")
async def login_account(body: AccountLogin, request: Request, response: Response, db=Depends(database)):
    token = accounts.login(db, body.username, body.password.get_secret_value(),
                           request.client.host if request.client else "unknown")
    account_cookie(response, token)
    return {"ok": True}


@app.patch("/api/account/profile")
async def edit_profile(body: ProfileName, auth=Depends(authorized)):
    require(accounts.enabled(), 404)
    db, p = auth
    db.execute("UPDATE accounts SET display=? WHERE w=? AND u=?", (body.name, *p.key))
    return {"ok": True}


@app.put("/api/account/model")
async def set_model(body: ModelSettings, auth=Depends(authorized)):
    require(accounts.enabled(), 404)
    accounts.save_provider(*auth, body.provider, body.key.get_secret_value())
    return {"ok": True}


@app.delete("/api/account/model")
async def clear_model(auth=Depends(authorized)):
    require(accounts.enabled(), 404)
    db, p = auth
    db.execute("DELETE FROM model_settings WHERE w=? AND u=?", p.key)
    return {"ok": True}


@app.post("/api/account/facts")
async def remember_fact(body: Fact, auth=Depends(authorized)):
    require(accounts.enabled(), 404)
    accounts.add_fact(*auth, body.text)
    return {"ok": True}


@app.delete("/api/account/facts/{fid}")
async def forget_fact(fid: str, auth=Depends(authorized)):
    require(accounts.enabled(), 404)
    db, p = auth
    require(db.execute("DELETE FROM personal_facts WHERE w=? AND u=? AND id=?", (*p.key, fid)).rowcount)
    return {"ok": True}


@app.post("/api/sessions/{sid}/conversation")
async def general_conversation(sid: str, body: Conversation, auth=Depends(authorized)):
    require(accounts.enabled(), 404)
    db, p = auth
    owned(db, p, "sessions", sid)
    text = body.text
    mid = body.request_id or uid()
    existing = db.execute("SELECT session,text FROM messages WHERE w=? AND u=? AND id=?", (*p.key, mid)).fetchone()
    if existing:
        require(existing["session"] == sid and existing["text"] == text, 409, "Request already belongs to another message.")
        return {"ok": True}
    # Exact preference commands remain handled by the existing scoped memory engine.
    if len(text) <= 900 and candidate(text) and re.search(r"\b(?:always|default|remember|prefer|from now|every time|going forward)\b", text, re.IGNORECASE):
        return await submit(db, p, sid, Turn(text=text, request_id=body.request_id, workflow=body.workflow), "offline")
    if text.lower().startswith("remember that "):
        with atomic(db):
            accounts.add_fact(db, p, text[14:])
            message(db, p, sid, text, "Personal memory", mid, "Saved to your personal memory.")
        return {"ok": True}
    if body.route == "auto" and context.policy_question(text):
        result = await submit(db, p, sid, Turn(text=text, workflow=body.workflow, request_id=body.request_id), "offline")
        return result
    # A named-person lookup after verified research uses actual sample sources, not model guesses.
    person = re.fullmatch(r"who is ([A-Za-z][A-Za-z .'-]{0,40})[?]?", text.strip(), re.IGNORECASE)
    if body.route in ("auto", "workspace") and person:
        recent = db.execute("SELECT id FROM runs WHERE w=? AND u=? AND session=? AND state='complete' ORDER BY rowid DESC LIMIT 1", (*p.key, sid)).fetchone()
        if recent or body.route == "workspace":
            docs = [d for d in Reads(db, p, date.fromisoformat(TODAY)).records() if d.person.lower() == person.group(1).strip().lower() and d.authority > 0]
            if docs:
                answer = "In the fictional Recall workspace, " + docs[0].person + " appears in these authoritative policy records:\n\n" + "\n".join(
                    f"- {d.label} ({d.version}): effective {d.start.isoformat()}; {d.excerpt}" for d in docs
                ) + "\n\nThis describes the recorded policies, not necessarily who approves today."
                receipt = {"route": "workspace", "source_ids": [d.id for d in docs], "history": 0, "fact_ids": [], "styles": [], "withheld": 0, "memory_enabled": False}
                with atomic(db):
                    message(db, p, sid, text, text[:48], mid, answer)
                    db.execute("INSERT INTO context_receipts VALUES(?,?,?,?)", (*p.key, mid, json.dumps(receipt)))
                return {"ok": True}
        if body.route == "workspace":
            with atomic(db):
                message(db, p, sid, text, text[:48], mid, "No authorized sample policy record matched that person. I cannot verify their role.")
                db.execute("INSERT INTO context_receipts VALUES(?,?,?,?)", (*p.key, mid, json.dumps({"route": "workspace", "source_ids": [], "history": 0, "fact_ids": [], "styles": [], "withheld": 0, "memory_enabled": False})))
            return {"ok": True}
    require(body.route != "workspace", 422, "Ask a named-person question or use the verified research engine.")
    key, provider = accounts.model_key(db, p)
    require(key, 422, "Connect your Gemini or OpenAI key before using general chat.")
    history = db.execute("""SELECT text,response FROM messages WHERE w=? AND u=? AND session=?
        AND response IS NOT NULL ORDER BY rowid DESC LIMIT 12""", (*p.key, sid)).fetchall()[::-1]
    all_facts = accounts.facts(db, p)
    chosen = context.select_facts(text, all_facts, body.use_memory)
    facts = [f["fact"] for f in chosen]
    styles = [{"scope": v["scope"], "style": v["style"]} for v in memories(db, p)
              if body.use_memory and v["status"] == "active" and v["scope"] in ("global", body.workflow)]
    receipt = {"route": "general", "fact_ids": [f["id"] for f in chosen],
               "withheld": len(all_facts) - len(chosen), "history": len(history),
               "styles": styles, "memory_enabled": body.use_memory}
    try:
        with visitor_provider(key, provider):
            answer = await model.converse(text, history, facts, styles)
    except model.ProviderError:
        require(False, 502, "The model provider could not respond. Check its key, quota and availability.")
    with atomic(db):
        message(db, p, sid, text, text[:48], mid, answer)
        db.execute("INSERT INTO context_receipts VALUES(?,?,?,?)", (*p.key, mid, json.dumps(receipt)))
    return {"ok": True}

dist = Path(__file__).resolve().parents[1] / "web/dist"
if dist.exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="ui")
