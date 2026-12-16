import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from fastapi import HTTPException
from mcp.shared.memory import create_connected_server_and_client_session
from . import model
from .domain import Answer, Plan, Policy, TITLES, TODAY, candidate, parse
from .evidence import Reads, resolve
from .storage import (
    atomic,
    checkpoint,
    get_run,
    message,
    now,
    owned,
    require,
    revision,
    save,
    uid,
)
from .provider import endpoint
from .tools import context, invoke, server

LIMIT = 4
DEADLINE = 20
TOKENS = 3200
SKILLS = {
    name: (Path(__file__).parent / "skills" / name / "SKILL.md").read_text()
    for name in ("resolve-policy-version", "resolve-source-conflict")
}


class Budget(Exception):
    pass


class Transient(Exception):
    pass


class Paused(Exception):
    pass


class ToolError(Exception):
    pass


def verify(reads, plan, proposal, seen):
    """Re-read every citation against the authorized data and both time axes."""
    if proposal.status != "answered":
        return (proposal.status, []) if not proposal.claims else ("invalid_output", [])
    if [c.date for c in proposal.claims] != plan.dates:
        return "invalid_output", []
    docs = reads.records(plan.topic)
    chosen = []
    for claim in proposal.claims:
        candidates = resolve(docs, claim.date)
        if len({d.person for d in candidates}) > 1:
            return "clarify", []
        match = next(
            (d for d in candidates if d.id == claim.id and d.person == claim.person),
            None,
        )
        if (
            not match
            or seen.get(claim.id) != match
            or claim.person + " approves " + plan.topic + " requests"
            not in match.excerpt
        ):
            return "abstain", []
        chosen.append(match)
    return "answered", chosen


def render(plan, claims, style, docs, forward, clock):
    lines = []
    for claim, doc in zip(claims, docs):
        person = claim.person
        day = f"{claim.date:%B} {claim.date.day}"
        if claim.date.isoformat() == clock:
            line = f"{person} approves {plan.topic} requests now."
        else:
            line = f"{person} was the {plan.topic} approver on {day}."
        if style == "Detailed":
            line += f" {doc.label} {doc.version} took effect on {doc.start:%B} {doc.start.day}, {doc.start.year} and was recorded on {doc.recorded:%B} {doc.recorded.day}, {doc.recorded.year}."
        if style == "Concise":
            line = f"{day} — {person}."
        lines.append(line)
    if style == "Three bullets":
        if len(lines) == 1:
            lines.append(
                f"The policy took effect on {docs[0].start:%B} {docs[0].start.day}, {docs[0].start.year}."
            )
        lines.append(
            f"The {forward.recorded:%B} {forward.recorded.day} forward is a copy of the earlier policy."
            if forward
            else f"The answer reflects records available on {plan.known:%B} {plan.known.day}, {plan.known.year}."
        )
        return "\n".join("• " + line for line in lines)
    return ("\n\n" if style == "Detailed" else " ").join(lines)


EXPLANATIONS = {
    "clarify": "Two authoritative policies name different approvers. Can you confirm which policy governs this request?",
    "abstain": "I couldn’t verify an approver from the available records for that date.",
    "provider_failure": "The live provider is unavailable. Try again later.",
    "budget_exhausted": "The run reached its limit before the answer could be verified.",
    "invalid_output": "The proposed answer failed validation. No claim was released.",
    "tool_failure": "Evidence retrieval failed. Please retry the request.",
}


def begin(db, p, sid, turn, mode="offline", compare=None, clock=TODAY):
    mid = turn.request_id or uid()
    rid = uid()
    with atomic(db):
        rev = revision(db, p)
        owned(db, p, "sessions", sid)
        if compare:
            original = get_run(db, p, compare)
            require(original["session"] == sid and "plan" in original, 409)
            mid = original["message"]
            plan = Plan.model_validate(original["plan"])
        else:
            existing = db.execute(
                "SELECT response,session FROM messages WHERE w=? AND u=? AND id=?",
                (*p.key, mid),
            ).fetchone()
            require(
                not existing or existing["session"] == sid,
                409,
                "Request ID already used",
            )
            if existing:
                row = db.execute(
                    "SELECT id FROM runs WHERE w=? AND u=? AND message=? ORDER BY rowid LIMIT 1",
                    (*p.key, mid),
                ).fetchone()
                return None, get_run(db, p, row["id"]) if row else existing
            pref = candidate(turn.text)
            if pref:
                scope, style, pending = pref
                message_text = (
                    "Confirm this suggestion in Memory before I use it."
                    if pending
                    else f"Saved {style.lower()} as your "
                    + (
                        "default style."
                        if scope == "global"
                        else scope + " review style."
                    )
                )
                message(
                    db,
                    p,
                    sid,
                    turn.text,
                    "Default response style"
                    if scope == "global"
                    else scope.title() + " review style",
                    mid,
                    message_text,
                )
                pid = save(db, p, scope, style, mid, pending)
                return None, dict(
                    response=message_text, preference_id=pid, pending=pending
                )
            try:
                plan = parse(turn, clock)
            except ValueError:
                raise HTTPException(
                    422,
                    "Check the dates. Choose at most two dates and a knowledge cutoff within the demo.",
                ) from None
            message(db, p, sid, turn.text, TITLES[plan.topic], mid)
        cp = dict(
            plan=plan.model_dump(mode="json"),
            clock=clock,
            config=turn.config,
            mode=mode,
            model=endpoint().id if mode == "live" else "offline-rules-v1",
            context_version=model.PROMPT_VERSION,
            path="baseline",
            skill=None,
            events=[],
            completed={},
            fault=turn.fault,
            usage=None,
            elapsed_ms=0,
            limits=dict(calls=LIMIT, seconds=DEADLINE, tokens=TOKENS),
            comparison=compare,
        )
        timestamp = now()
        db.execute(
            "INSERT INTO runs VALUES(?,?,?,?,?,?,'running',?,?,?)",
            (*p.key, rid, sid, mid, rev, json.dumps(cp), timestamp, timestamp),
        )
    return rid, None


def acquire(db, p, rid):
    with atomic(db):
        row = owned(db, p, "runs", rid)
        require(
            row["rev"] == revision(db, p), 409, "Memory changed since this checkpoint."
        )
        saved = json.loads(row["checkpoint"])
        if saved.get("mode") == "live":
            require(
                saved["model"] == endpoint().id,
                409,
                "Restore the original provider before resuming.",
            )
        stale = (
            datetime.now(timezone.utc) - datetime.fromisoformat(row["updated"])
        ).total_seconds() > DEADLINE + 2
        require(
            row["state"] == "paused" or row["state"] == "running" and stale,
            409,
            "Run cannot be resumed.",
        )
        db.execute(
            "UPDATE runs SET state='running',updated=? WHERE w=? AND u=? AND id=?",
            (now(), *p.key, rid),
        )


def session_history(db, p, sid, recent):
    rows = db.execute(
        """SELECT m.created,r.checkpoint,pref.style,pref.scope FROM messages m
      LEFT JOIN runs r ON m.w=r.w AND m.u=r.u AND m.id=r.message AND r.state='complete'
      LEFT JOIN preferences pref ON m.w=pref.w AND m.u=pref.u AND m.id=pref.source AND pref.status='active'
      WHERE m.w=? AND m.u=? AND (?=0 OR m.session=?) ORDER BY m.rowid""",
        (*p.key, recent, sid),
    ).fetchall()
    history = []
    for row in rows:
        if row["style"]:
            history.append({"style": row["style"], "scope": row["scope"]})
        if row["checkpoint"]:
            cp = json.loads(row["checkpoint"])
            history.append(
                {
                    "plan": cp["plan"],
                    "sources": [d["id"] for d in cp["answer"]["citations"]],
                }
            )
    return history


async def execute(db, p, rid):
    row = owned(db, p, "runs", rid)
    rev = row["rev"]
    cp = json.loads(row["checkpoint"])
    plan = Plan.model_validate(cp["plan"])
    config = cp["config"]
    reads = Reads(db, p, plan.known, row["session"], config)
    start = perf_counter()
    past = cp["elapsed_ms"]
    events = cp["events"]
    done = cp["completed"]

    def elapsed():
        return round(past + (perf_counter() - start) * 1000, 2)

    def persist(state="running"):
        cp["elapsed_ms"] = elapsed()
        checkpoint(db, p, rid, rev, cp, state)

    async def call(name, **args):
        key = json.dumps([name, args], sort_keys=True)
        if key in done:
            return done[key]
        if sum(e["status"] == "transient" for e in events) > 1:
            raise ToolError()
        while True:
            if len(events) >= LIMIT:
                raise Budget()
            if elapsed() > DEADLINE * 1000:
                raise Budget()
            tick = perf_counter()
            event = {
                "tool": name,
                "args": args,
                "step": len(events) + 1,
                "transport": "mcp",
            }
            try:
                if (
                    cp["fault"] != "none"
                    and name != "get_effective_preference"
                    and (
                        cp["fault"] == "repeat"
                        or not any(e["status"] == "transient" for e in events)
                    )
                ):
                    raise Transient()
                res = await invoke(client, name, args)
                event.update(status="ok", ids=[d["id"] for d in res.get("records", [])])
                done[key] = res
            except Transient:
                event.update(status="transient", ids=[])
            except asyncio.CancelledError:
                event.update(status="timeout", ids=[])
                raise
            except Exception:
                event.update(status="failed", ids=[])
                raise ToolError() from None
            finally:
                event["ms"] = round((perf_counter() - tick) * 1000, 2)
                events.append(event)
                persist()
            if event["status"] == "ok":
                return res
            if sum(e["status"] == "transient" for e in events) > 1:
                raise ToolError()
            if cp["fault"] == "pause":
                raise Paused()

    async def loop():
        pref = (await call("get_effective_preference", workflow=plan.workflow))[
            "preference"
        ]
        cp["preference"] = pref
        style = plan.override or (pref and pref["style"])
        query = plan.topic + " approval"
        docs = []
        history = []
        strategy = "flat"
        time_args = dict(topic=plan.topic, dates=cp["plan"]["dates"])
        if config in ("B0", "B1"):
            history = session_history(db, p, row["session"], config == "B0")
            if config == "B1":
                docs = reads.records(plan.topic)
                history = [
                    {
                        "recorded": d.recorded.isoformat(),
                        "document": d.id,
                        "excerpt": d.excerpt,
                    }
                    for d in reversed(reads.records())
                ] + history
            else:
                recent = {id for turn in history for id in turn.get("sources", [])}
                docs = [d for d in reads.records(plan.topic) if d.id in recent]
        elif config == "B2":
            result = await call(
                "search_evidence", topic=plan.topic, query=query, limit=3
            )
            docs = [Policy.model_validate(d) for d in result["records"]]
        else:
            fast = (
                config not in ("no-fast", "B3")
                and cp["plan"]["dates"] == [cp["clock"]]
                and plan.known.isoformat() == cp["clock"]
            )
            cp["path"] = "fast" if fast else "deliberative"
            if fast:
                selection = await call("lookup_policy_at_time", **time_args)
                picks = selection["records"]
                if len(picks) != 1 or picks[0]["authority"] != 2:
                    cp["path"] = "deliberative"
                    cp["escalated"] = True
            if cp["path"] == "deliberative":
                search = await call(
                    "search_evidence", topic=plan.topic, query=query, limit=3
                )
                selection = await call("lookup_policy_at_time", **time_args)
                picks = selection["records"]
                if search["records"] and len(events) < LIMIT:
                    investigate = next(
                        (d for d in search["records"] if not d["authority"]),
                        search["records"][0],
                    )
                    await call("read_evidence", source=investigate["id"])
                if config not in ("no-skills", "B3"):
                    conflict = not picks or len(picks) > len(plan.dates)
                    cp["skill"] = (
                        "resolve-source-conflict"
                        if conflict
                        else "resolve-policy-version"
                    ) + "@1.0"
            docs = [Policy.model_validate(d) for d in picks]
            if config == "B3":
                # Flat retrieval followed by a basic source quality check.
                docs = [d for d in docs if d.authority > 0]
            elif config != "no-time":
                strategy = "resolved"
        all_seen = {
            d["id"]: Policy.model_validate(d)
            for result in done.values()
            for d in result.get("records", [])
        }
        all_seen.update({d.id: d for d in docs})
        cp["sources"] = list(all_seen)
        payload = dict(
            plan=cp["plan"],
            style=style,
            strategy=strategy,
            documents=[d.model_dump(mode="json") for d in docs],
            history=history,
        )
        if cp["skill"]:
            payload["instructions"] = SKILLS[cp["skill"].split("@")[0]]
        while model.estimate([model.SYSTEM, payload]) + 350 > TOKENS:
            if history:
                history.pop(0)
            elif config == "B1" and payload["documents"]:
                payload["documents"].pop()
            else:
                raise Budget()
        cp["context_estimate"] = model.estimate([model.SYSTEM, payload])
        if (
            cp["mode"] == "live"
            and len(json.dumps([model.SYSTEM, payload]).encode()) + 400 > TOKENS
        ):
            raise Budget()
        cp["proposed_ids"] = []
        proposal, usage = await model.propose(payload, cp["mode"])
        cp["usage"] = usage
        if usage["input"] + usage["output"] > TOKENS:
            raise Budget()
        cp["proposed_ids"] = [c.id for c in proposal.claims]
        if proposal.style != style:
            raise ValueError("Invalid style")
        if proposal.status == "clarify" and not any(
            len({d.person for d in resolve(reads.records(plan.topic), t)}) > 1
            for t in plan.dates
        ):
            raise ValueError("Unverified conflict")
        status, cited = verify(reads, plan, proposal, all_seen)
        if (
            proposal.status == "answered"
            and status != "answered"
            and cp["path"] == "fast"
            and len(events) < LIMIT
        ):
            cp["path"] = "deliberative"
            cp["escalated"] = True
            check = await call(
                "search_evidence", topic=plan.topic, query=query, limit=3
            )
            all_seen.update(
                {d["id"]: Policy.model_validate(d) for d in check["records"]}
            )
            cp["sources"] = list(all_seen)
            status, cited = verify(reads, plan, proposal, all_seen)
        denied = [id for id in cp["proposed_ids"] if id not in [d.id for d in cited]]
        cp["rejected"] = denied
        forward = next(
            (
                d
                for d in all_seen.values()
                if not d.authority and d.start < max(plan.dates)
            ),
            None,
        )
        claims = proposal.claims if status == "answered" else []
        text = (
            render(plan, claims, style, cited, forward, cp["clock"])
            if claims
            else EXPLANATIONS[status]
        )
        if plan.topic == "unknown" and not claims:
            text = "I can check spend, travel, hiring or access approvals. Ask about one policy and include a date if needed."
        return Answer(
            status=status,
            claims=claims,
            style=style,
            text=text,
            citations=cited,
            excluded=[forward.id] if forward else [],
            trace_id=rid,
        )

    token = context.set(reads)
    outcome = None
    try:
        async with asyncio.timeout(max(0, DEADLINE - past / 1000)):
            async with create_connected_server_and_client_session(server) as client:
                # Unwind MCP streams before propagating application exceptions.
                error = None
                try:
                    outcome = await loop()
                except Exception as exc:
                    error = exc
            if error:
                raise error
        if elapsed() > DEADLINE * 1000:
            outcome = None
            raise Budget()
    except Paused:
        persist("paused")
        return get_run(db, p, rid)
    except (Budget, TimeoutError):
        status = "budget_exhausted"
    except model.ProviderError:
        status = "provider_failure"
    except ValueError:
        status = "invalid_output"
    except HTTPException:
        raise
    except (ToolError, ExceptionGroup):
        status = "tool_failure"
    finally:
        context.reset(token)
    if not outcome:
        outcome = Answer(
            status=status,
            text=EXPLANATIONS[status],
            claims=[],
            citations=[],
            style=None,
            trace_id=rid,
        )
    cp["answer"] = outcome.model_dump(mode="json")
    cp["check"] = (
        "verified"
        if outcome.claims
        else ("blocked" if cp.get("rejected") else outcome.status)
    )
    cp.pop("completed", None)
    persist("complete")
    return get_run(db, p, rid)


async def submit(db, p, sid, turn, mode="offline", compare=None, clock=TODAY):
    rid, result = begin(db, p, sid, turn, mode, compare, clock)
    return result if not rid else await execute(db, p, rid)
