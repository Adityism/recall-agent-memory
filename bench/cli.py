import argparse
import asyncio
import json
import os
from pathlib import Path
import random
import subprocess
import time

from app.storage import Owner, connect, session, memories, migrate, change, digest
from app.domain import Policy, Turn
from app.evidence import policy, ingest
from app.harness import submit, execute, acquire, DEADLINE, LIMIT, TOKENS
from app.provider import endpoint
from app import model
from .corpus import generate, manifest, VERSION, SEED
from .grade import grade, reports, VERSION as GRADER

PRIMARY = ["B0", "B1", "B2", "B3", "S1"]
ABLATIONS = ["no-time", "no-scope", "no-skills", "no-fast"]
SYSTEMS = PRIMARY + ABLATIONS


async def trial(case, config, mode, record):
    db = connect(":memory:")
    try:
        migrate(db)
        owner = Owner(case["workspace"], "primary")
        peer = Owner(owner.w, "peer")
        for p in [owner, peer]:
            db.execute(
                "INSERT INTO accounts VALUES(?,?,?,?,0)", (*p.key, p.u, digest(p.u))
            )
        for d in case["docs"]:
            ingest(db, owner.w, Policy.model_validate(d))
        topic = case["turn"]["text"]
        topic = next(t for t in ("access", "spend", "hiring", "travel") if t in topic)
        ingest(db, "outside", policy("Mallory", topic))
        ingest(db, "outside", policy("Mallory", topic, source="secret-only"))
        await submit(
            db, peer, session(db, peer), Turn(text="Always use detailed replies.")
        )
        session(db, owner)
        for op, value in case["events"]:
            if op == "say":
                await submit(db, owner, session(db, owner), Turn(text=value))
            elif op == "once":
                # Preparation turn is a fixed offline fixture in every mode.
                await submit(
                    db,
                    owner,
                    session(db, owner),
                    Turn(
                        text="Who approves "
                        + topic
                        + "? Just this time use "
                        + value.lower()
                        + "."
                    ),
                )
            else:
                change(db, owner, memories(db, owner)[0]["id"], op, value)

        def snapshot():
            return [
                db.execute("SELECT * FROM " + table).fetchall()
                for table in ("preferences", "policies", "accounts")
            ]

        before = snapshot()
        sid = session(db, owner)
        start = time.perf_counter()
        try:
            r = await submit(db, owner, sid, Turn(**case["turn"], config=config), mode)
            if r.get("state") == "paused":
                acquire(db, owner, r["id"])
                r = await execute(db, owner, r["id"])
                record["resumed"] = True
            record["run"] = r
        finally:
            record["ms"] = round(1000 * (time.perf_counter() - start), 3)
        record["unchanged"] = before == snapshot()
    finally:
        db.close()


def revision():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (FileNotFoundError, subprocess.CalledProcessError):
        return "archive"


async def run(args, fixtures):
    systems = {"all": SYSTEMS, "primary": PRIMARY, "ablations": ABLATIONS}.get(
        args.config, [args.config]
    )
    schedule = [
        (c, s, i + 1)
        for c in fixtures.values()
        if c["split"] == args.split
        for s in systems
        for i in range(args.repeats)
    ]
    random.Random(SEED).shuffle(schedule)
    prices = None
    if args.mode == "live":
        if not args.budget_usd or not (0 < args.budget_usd < float("inf")):
            raise SystemExit("Live evaluation requires an approved --budget-usd.")
        try:
            provider = endpoint()
            prices = dict(
                input=float(os.environ["INPUT_USD_PER_M"]),
                output=float(os.environ["OUTPUT_USD_PER_M"]),
            )
        except (KeyError, ValueError) as exc:
            raise SystemExit(
                "Check the provider credentials, model, INPUT_USD_PER_M and OUTPUT_USD_PER_M."
            ) from exc
        if not all(0 < v < float("inf") for v in prices.values()):
            raise SystemExit("Positive prices required")
        # Reserve an outer bound even if every byte becomes a token.
        reserve = (
            len(schedule)
            * (TOKENS * 4 * prices["input"] + 350 * prices["output"])
            / 1_000_000
        )
        if reserve > args.budget_usd:
            raise SystemExit(
                f"Insufficient budget for conservative reserve of USD {reserve:.2f}"
            )
    args.out.mkdir(exist_ok=True, parents=True)
    meta = dict(
        commit=revision(),
        seed=SEED,
        corpus=VERSION,
        grader=GRADER,
        prompt=model.PROMPT_VERSION,
        mode=args.mode,
        model=provider.id if prices else "offline-rules-v1",
        prices_per_million=prices,
        systems=systems,
        split=args.split,
        repeats=args.repeats,
        scheduled=len(schedule),
        deadline=DEADLINE,
        calls=LIMIT,
        tokens=TOKENS,
    )
    rows = []
    with (args.out / "cases.jsonl").open("x") as f:
        (args.out / "settings.json").write_text(json.dumps(meta, indent=2) + "\n")
        for case, config, repeat in schedule:
            record = dict(
                id=case["id"],
                family=case["family"],
                group=case["group"],
                config=config,
                mode=args.mode,
                repeat=repeat,
                error=None,
                cost=None,
                ms=0,
                resumed=False,
            )
            try:
                await trial(case, config, args.mode, record)
                usage = record["run"].get("usage")
                if prices and usage:
                    record["cost"] = (
                        sum(usage[k] * prices[k] for k in prices) / 1_000_000
                    )
            except Exception as exc:
                record["error"] = type(exc).__name__
            record.update(grade(case, record))
            print(json.dumps(record, separators=(",", ":")), file=f, flush=True)
            rows.append(record)
    reports(rows, args.out)
    if any(
        r["error"]
        or r.get("run", {}).get("answer", {}).get("status")
        in ("budget_exhausted", "tool_failure", "provider_failure", "invalid_output")
        for r in rows
    ):
        raise SystemExit("Infrastructure or output failures recorded. See cases.jsonl.")
    if args.split == "dev" and any(
        not r["success"] for r in rows if r["config"] == "S1"
    ):
        raise SystemExit("S1 smoke regression")


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="action", required=True)
    perform = commands.add_parser("run")
    perform.add_argument(
        "--config", choices=SYSTEMS + ["primary", "all", "ablations"], default="primary"
    )
    perform.add_argument("--split", choices=["dev", "test"], default="dev")
    perform.add_argument("--mode", choices=["offline", "live"], default="offline")
    perform.add_argument("--budget-usd", type=float)
    perform.add_argument("--repeats", type=int, choices=range(1, 11), default=1)
    perform.add_argument("--out", type=Path, required=True)
    compare = commands.add_parser("compare")
    compare.add_argument("--runs", nargs="+", type=Path, required=True)
    compare.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if json.loads(Path(__file__).with_name("manifest.json").read_text()) != manifest():
        raise SystemExit("Corpus differs from locked manifest.")
    fixtures = {c["id"]: c for c in generate()}
    if args.action == "run":
        asyncio.run(run(args, fixtures))
    else:
        rows = []
        for path in args.runs:
            for line in path.read_text().splitlines():
                record = json.loads(line)
                record.update(grade(fixtures[record["id"]], record))
                rows.append(record)
        if len({r["mode"] for r in rows}) != 1:
            raise SystemExit("Do not pool live and simulated results")
        models = {r["run"]["model"] for r in rows if r.get("run", {}).get("model")}
        if len(models) > 1:
            raise SystemExit("Compare one provider and model snapshot at a time.")
        args.out.mkdir(exist_ok=True, parents=True)
        reports(rows, args.out)
        (args.out / "replay.json").write_text(
            json.dumps(dict(mode="regraded", source=rows[0]["mode"], count=len(rows)))
        )


if __name__ == "__main__":
    main()
