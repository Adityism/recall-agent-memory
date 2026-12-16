"""SQLite-compatible Turso HTTP connection. No extra runtime dependency."""
import base64
import sqlite3
from urllib.parse import urlsplit
import httpx


class Cursor:
    def __init__(self, result):
        names = [c["name"] for c in result["cols"]]
        self.rows = iter(dict(zip(names, map(decode, row))) for row in result["rows"])
        self.rowcount = result["affected_row_count"]
        self.lastrowid = int(result["last_insert_rowid"] or 0)

    def fetchone(self):
        return next(self.rows, None)

    def fetchall(self):
        return list(self.rows)


def encode(value):
    if value is None:
        return {"type": "null"}
    if isinstance(value, int):
        return {"type": "integer", "value": str(value)}
    if isinstance(value, float):
        return {"type": "float", "value": value}
    if isinstance(value, bytes):
        return {"type": "blob", "base64": base64.b64encode(value).decode()}
    return {"type": "text", "value": str(value)}


def decode(value):
    kind = value["type"]
    if kind == "null":
        return None
    if kind == "integer":
        return int(value["value"])
    if kind == "blob":
        return base64.b64decode(value["base64"])
    return value["value"]


class CloudDB:
    def __init__(self, url, token):
        url = url.replace("libsql://", "https://", 1).rstrip("/")
        parsed = urlsplit(url)
        if (parsed.scheme != "https" or not parsed.hostname or
            not parsed.hostname.endswith(".turso.io") or parsed.username or
            parsed.password or parsed.path or parsed.query or parsed.fragment):
            raise ValueError("Use a Turso HTTPS database URL.")
        self.url = url + "/v2/pipeline"
        self.domain = parsed.hostname
        self.baton = None
        self.client = httpx.Client(headers={"Authorization": "Bearer " + token},
                                   timeout=10, follow_redirects=False, trust_env=False)
        self.execute("PRAGMA foreign_keys=ON")

    def _request(self, requests):
        try:
            r = self.client.post(self.url, json={"baton": self.baton, "requests": requests})
            r.raise_for_status()
            data = r.json()
            self.baton = data.get("baton")
            if data.get("base_url"):
                parsed = urlsplit(data["base_url"])
                if parsed.scheme != "https" or not parsed.hostname or not parsed.hostname.endswith(".turso.io"):
                    raise ValueError("Unexpected database redirect")
                self.url = data["base_url"].rstrip("/") + "/v2/pipeline"
            return data["results"]
        except (httpx.HTTPError, ValueError, KeyError):
            raise sqlite3.OperationalError("Cloud database unavailable") from None

    def execute(self, sql, args=()):
        res = self._request([{"type": "execute", "stmt": {"sql": sql, "args": [encode(x) for x in args]}}])[0]
        if res["type"] != "ok":
            code = res.get("error", {}).get("code", "")
            if "CONSTRAINT" in code:
                raise sqlite3.IntegrityError("Constraint failed")
            raise sqlite3.OperationalError("Database statement failed")
        return Cursor(res["response"]["result"])

    def executescript(self, script):
        statement = ""
        for line in script.splitlines(True):
            statement += line
            if sqlite3.complete_statement(statement):
                self.execute(statement)
                statement = ""
        if statement.strip():
            self.execute(statement)

    def commit(self):
        self.execute("COMMIT")

    def rollback(self):
        self.execute("ROLLBACK")

    def close(self):
        try:
            if self.baton:
                self._request([{"type": "close"}])
        except sqlite3.Error:
            pass
        finally:
            self.client.close()
