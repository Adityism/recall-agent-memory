"""Authorization and time filtering live below both the agent and protocol adapters."""

import math
import re
from collections import Counter
from datetime import date
from .domain import Policy, Preference, TOPICS
from .storage import atomic, require


def ingest(db, w, doc: Policy, published=True):
    if not published:
        return False
    with atomic(db):
        values = doc.model_dump(mode="json")
        inserted = db.execute(
            "INSERT INTO policies(w,"
            + ",".join(values)
            + ") VALUES(?,"
            + ",".join("?" for _ in values)
            + ") ON CONFLICT(w,origin) DO NOTHING",
            (w, *values.values()),
        )
        if inserted.rowcount:
            db.execute(
                "INSERT INTO words(rowid,content) VALUES(?,?)",
                (inserted.lastrowid, doc.topic + " " + doc.label + " " + doc.excerpt),
            )
            return True
        return False


def vector(text):
    s = text.lower()
    for key, pattern in TOPICS.items():
        s = re.sub(r"\b(?:" + pattern + r")\b", key, s)
    s = re.sub(r"\b(?:approve\w*|signs off|authorizes|approval)\b", "approval", s)
    return Counter(re.findall("[a-z]+", s))


def cosine(a, b):
    return sum(v * b[k] for k, v in a.items()) / max(
        1, math.hypot(*a.values()) * math.hypot(*b.values())
    )


def resolve(records, at):
    active = [
        d
        for d in records
        if d.authority > 0 and d.start <= at and (not d.stop or at < d.stop)
    ]
    highest = max((d.authority for d in active), default=0)
    replaced = set()
    links = {
        d.id: d.replaces for d in records if d.start <= at and d.authority >= highest
    }
    for link in links.values():
        while link and link not in replaced:
            replaced.add(link)
            link = links.get(link)
    return [d for d in active if d.authority == highest and d.id not in replaced]


class Reads:
    def __init__(self, db, p, known: date, session=None, mode="S1"):
        self.db, self.p, self.known, self.session, self.mode = (
            db,
            p,
            known,
            session,
            mode,
        )
        self.token = self.db.execute(
            "SELECT token FROM accounts WHERE w=? AND u=?", p.key
        ).fetchone()["token"]

    def authorized(self):
        row = self.db.execute(
            "SELECT token FROM accounts WHERE w=? AND u=?", self.p.key
        ).fetchone()
        require(
            row and row["token"] and row["token"] == self.token, 403, "Access expired"
        )

    def preference(self, workflow):
        self.authorized()
        clauses = ["w=?", "u=?", "status='active'"]
        args = list(self.p.key)
        if self.mode not in ("B1", "B2", "B3", "no-scope"):
            clauses.append("scope IN ('global',?)")
            args.append(workflow)
        if self.mode == "B0":
            clauses.append(
                "source IN (SELECT id FROM messages WHERE w=? AND u=? AND session=?)"
            )
            args.extend((*self.p.key, self.session))
        order = (
            "rowid DESC"
            if self.mode in ("B1", "B2", "B3", "no-scope")
            else "(scope='global') ASC,rowid DESC"
        )
        rows = self.db.execute(
            "SELECT id,scope,style FROM preferences WHERE "
            + " AND ".join(clauses)
            + " ORDER BY "
            + order,
            args,
        ).fetchall()
        return Preference(**rows[0]) if rows else None

    def records(self, topic=None, source=None):
        self.authorized()
        args = [self.p.w, self.known.isoformat()]
        sql = "SELECT * FROM policies WHERE w=? AND recorded<=?"
        if topic:
            sql += " AND topic=?"
            args.append(topic)
        if source:
            sql += " AND id=?"
            args.append(source)
        rows = self.db.execute(sql + " ORDER BY recorded DESC,id DESC", args).fetchall()
        return [
            Policy.model_validate({k: v for k, v in r.items() if k != "w"})
            for r in rows
        ]

    def read(self, source):
        docs = self.records(source=source)
        return docs[0] if docs else None

    def search(self, topic, query, limit=3):
        docs = self.records(topic)
        terms = vector(query)
        if not terms:
            return []
        # Rank within an authorized slice so another tenant cannot affect corpus statistics.
        matches = self.db.execute(
            """SELECT p.id FROM words JOIN policies p ON p.rowid=words.rowid
          WHERE words MATCH ? AND p.w=? AND p.recorded<=? AND p.topic=?""",
            (
                " OR ".join('"' + x + '"' for x in terms),
                self.p.w,
                self.known.isoformat(),
                topic,
            ),
        ).fetchall()
        hits = {r["id"] for r in matches}

        def score(d):
            semantic = cosine(terms, vector(d.label + " " + d.excerpt))
            return (d.id in hits) + round(semantic, 1)

        return sorted([d for d in docs if score(d) > 0], key=score, reverse=True)[
            :limit
        ]

    def lookup(self, topic, dates):
        docs = self.records(topic)
        if self.mode in ("B3", "no-time"):
            return docs[:3]
        ids = {d.id for t in dates for d in resolve(docs, t)}
        return [d for d in docs if d.id in ids]


def policy(
    person="Maya",
    topic="spend",
    version="v1",
    start="2026-01-01",
    recorded=None,
    replaces=None,
    authority=2,
    extra="",
    stop=None,
    source=None,
):
    pid = source or topic + "-" + version
    return Policy(
        id=pid,
        doc=topic,
        topic=topic,
        label=topic.title() + " policy",
        version=version,
        person=person,
        start=start,
        stop=stop,
        recorded=recorded or start,
        authority=authority,
        replaces=replaces,
        excerpt=f"{person} approves {topic} requests effective {start}." + extra,
        origin=pid,
        actor="Office of Finance"
        if authority == 2
        else ("Operations" if authority else "Email forward"),
    )


def demo_docs():
    return [
        policy(),
        policy("Ravi", version="v2", start="2026-03-01", replaces="spend-v1"),
        policy(version="forward", recorded="2026-03-10", authority=0),
        policy("Elena", topic="travel"),
        policy("Noah", topic="access"),
        policy("Iris", topic="access", version="parallel"),
        policy("Jon", topic="hiring"),
        policy(
            "Ada",
            topic="hiring",
            version="v2",
            start="2026-02-15",
            recorded="2026-03-07",
            replaces="hiring-v1",
        ),
    ]
