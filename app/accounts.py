"""Account, revocable login session, encrypted provider credential and personal memory."""
import hashlib
import hmac
import os
import re
import secrets
import time
import sqlite3
from pathlib import Path
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from .storage import Owner, atomic, digest, require, uid, migrate
from .evidence import demo_docs, ingest

SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (
  w TEXT, u TEXT, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL,
  PRIMARY KEY(w,u), FOREIGN KEY(w,u) REFERENCES accounts
);
CREATE TABLE IF NOT EXISTS login_sessions (
  token TEXT PRIMARY KEY, w TEXT NOT NULL, u TEXT NOT NULL, expires INTEGER NOT NULL,
  FOREIGN KEY(w,u) REFERENCES accounts
);
CREATE TABLE IF NOT EXISTS model_settings (
  w TEXT, u TEXT, provider TEXT NOT NULL, secret TEXT NOT NULL,
  PRIMARY KEY(w,u), FOREIGN KEY(w,u) REFERENCES accounts
);
CREATE TABLE IF NOT EXISTS personal_facts (
  w TEXT, u TEXT, id TEXT, fact TEXT NOT NULL, created INTEGER NOT NULL,
  PRIMARY KEY(w,u,id), FOREIGN KEY(w,u) REFERENCES accounts
);
CREATE TABLE IF NOT EXISTS context_receipts (
  w TEXT, u TEXT, message TEXT, payload TEXT NOT NULL,
  PRIMARY KEY(w,u,message), FOREIGN KEY(w,u,message) REFERENCES messages
);
CREATE TABLE IF NOT EXISTS auth_attempts (
  bucket TEXT PRIMARY KEY, count INTEGER NOT NULL, until INTEGER NOT NULL
);
"""


def enabled():
    return os.getenv("ACCOUNT_MODE") == "yes"


def initialize(db):
    migrate(db)
    db.executescript(SCHEMA)


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    result = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
    return salt + ":" + result.hex()


def limit(db, bucket, maximum=12, seconds=900):
    stamp = int(time.time())
    key = digest(bucket)
    with atomic(db):
        db.execute("DELETE FROM auth_attempts WHERE until<=?", (stamp,))
        row = db.execute("SELECT count FROM auth_attempts WHERE bucket=?", (key,)).fetchone()
        require(not row or row["count"] < maximum, 429, "Too many attempts. Try again later.")
        db.execute("""INSERT INTO auth_attempts VALUES(?,1,?)
          ON CONFLICT(bucket) DO UPDATE SET count=count+1""", (key, stamp + seconds))


def issue(db, p):
    token = secrets.token_urlsafe(48)
    with atomic(db):
        db.execute("DELETE FROM login_sessions WHERE expires<=?", (int(time.time()),))
        db.execute("INSERT INTO login_sessions VALUES(?,?,?,?)",
                   (digest(token), *p.key, int(time.time()) + 30 * 86400))
    return token


def register(db, name, username, password, ip):
    require(enabled(), 404)
    username = username.lower().strip()
    require(re.fullmatch(r"[a-z0-9][a-z0-9_.-]{2,31}", username), 422,
            "Choose a username of 3–32 letters, numbers, dots or dashes.")
    limit(db, "signup:" + ip, 5, 3600)
    p = Owner("workspace-" + uid(), uid())
    hashed = password_hash(password)
    try:
        with atomic(db):
            db.execute("INSERT INTO accounts(w,u,display,token) VALUES(?,?,?,?)",
                       (*p.key, name, digest(secrets.token_urlsafe(48))))
            db.execute("INSERT INTO profiles VALUES(?,?,?,?)", (*p.key, username, hashed))
    except sqlite3.IntegrityError:
        raise HTTPException(409, "That username is unavailable.") from None
    for doc in demo_docs():
        ingest(db, p.w, doc)
    return issue(db, p)


def login(db, username, password, ip):
    require(enabled(), 404)
    username = username.lower().strip()
    limit(db, "login-ip:" + ip, 30)
    limit(db, "login-user:" + username, 12)
    row = db.execute("SELECT w,u,password FROM profiles WHERE username=?", (username,)).fetchone()
    stored = row["password"] if row else password_hash("unavailable", "0" * 32)
    computed = password_hash(password, stored.split(":")[0])
    require(row and hmac.compare_digest(stored, computed), 401, "Incorrect username or password.")
    return issue(db, Owner(row["w"], row["u"]))


def authenticate(db, token):
    row = db.execute("SELECT w,u FROM login_sessions WHERE token=? AND expires>?",
                     (digest(token), int(time.time()))).fetchone() if token else None
    return Owner(**require(row, 401, "Sign in to your account."))


def logout(db, token):
    if token:
        db.execute("DELETE FROM login_sessions WHERE token=?", (digest(token),))


def cipher():
    # Hosted deployment must use a stable secret independent of its DB.
    configured = os.getenv("RECALL_KEY_ENCRYPTION")
    if configured:
        require(len(configured) >= 32, 503, "Model key encryption is not configured.")
        return Fernet(base64_key(configured))
    require(not os.getenv("TURSO_DATABASE_URL"), 503, "Model key encryption is not configured.")
    path = Path(os.getenv("MEMORY_DB", "data/memory.db") + ".encryption")
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(Fernet.generate_key())
    except FileExistsError:
        pass
    return Fernet(path.read_bytes())


def base64_key(value):
    import base64
    return base64.urlsafe_b64encode(hashlib.sha256(value.encode()).digest())


def valid_provider(provider, key):
    require(provider in ("openai", "gemini"), 422, "Choose OpenAI or Gemini.")
    pattern = r"sk-[A-Za-z0-9_-]{16,512}" if provider == "openai" else r"(?!sk-)[A-Za-z0-9_.~+\/=-]{24,512}"
    require(re.fullmatch(pattern, key), 422, "Enter a valid API key for the selected provider.")


def save_provider(db, p, provider, key):
    valid_provider(provider, key)
    encrypted = cipher().encrypt(key.encode()).decode()
    db.execute("""INSERT INTO model_settings VALUES(?,?,?,?)
        ON CONFLICT(w,u) DO UPDATE SET provider=excluded.provider, secret=excluded.secret""",
        (*p.key, provider, encrypted))


def model_status(db, p):
    row = db.execute("SELECT provider FROM model_settings WHERE w=? AND u=?", p.key).fetchone()
    return row["provider"] if row else None


def model_key(db, p):
    row = db.execute("SELECT provider,secret FROM model_settings WHERE w=? AND u=?", p.key).fetchone()
    if not row:
        return None, "openai"
    try:
        return cipher().decrypt(row["secret"].encode()).decode(), row["provider"]
    except InvalidToken:
        require(False, 503, "Stored model credential cannot be decrypted. Reconnect your key.")


def facts(db, p):
    return db.execute("SELECT id,fact,created FROM personal_facts WHERE w=? AND u=? ORDER BY created DESC", p.key).fetchall()


def add_fact(db, p, fact):
    fact = fact.strip()
    require(1 <= len(fact) <= 400, 422, "Memory must be between 1 and 400 characters.")
    require(not re.search(r"\b(?:sk-[\w-]{16,}|AIza[\w-]{20,})", fact), 422, "Never save API keys in memory.")
    require(len(facts(db, p)) < 100, 429, "Memory limit reached. Remove old memories first.")
    db.execute("INSERT INTO personal_facts VALUES(?,?,?,?,?)", (*p.key, uid(), fact, int(time.time())))
