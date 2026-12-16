import argparse
import asyncio
import os
from .storage import connect, migrate, digest, Owner, atomic, session, uid
from .domain import Turn
from .evidence import ingest, demo_docs
from .harness import submit


def add(db, p, name, key):
    if len(key) < 32:
        raise ValueError("Provide at least 32 random characters in MEMORY_KEY")
    db.execute(
        "INSERT INTO accounts(w,u,display,token) VALUES(?,?,?,?)",
        (*p.key, name, digest(key)),
    )


async def seed(db, key):
    if os.getenv("ALLOW_DEMO") != "yes":
        raise SystemExit("Demo seeding requires ALLOW_DEMO=yes")
    p = Owner("Northstar Labs", "priya")
    with atomic(db):
        for table in ["accounts", "policies"]:
            if db.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone():
                raise SystemExit("Refusing to seed a populated database.")
        add(db, p, "Priya Shah", key)
        add(db, Owner(p.w, "sam"), "Sam Lin", uid() + uid())
    for d in demo_docs():
        ingest(db, p.w, d)
    for text in [
        "Use three bullets by default.",
        "Give me detailed answers only for finance reviews.",
        "Who approves spend now? Who approved it on February 20?",
    ]:
        await submit(db, p, session(db, p), Turn(text=text))
    print("Fictional workspace ready.")


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("action", choices=["migrate", "seed", "add", "rotate", "backup"])
    cli.add_argument("--workspace")
    cli.add_argument("--user")
    cli.add_argument("--name")
    cli.add_argument("--output")
    args = cli.parse_args()
    db = connect()
    if args.action == "migrate":
        migrate(db)
    elif args.action == "backup":
        with open(args.output, "xb"):
            pass
        target = connect(args.output)
        db.backup(target)
        assert (
            target.execute("PRAGMA integrity_check").fetchone()["integrity_check"]
            == "ok"
        )
        target.close()
    elif args.action == "seed":
        asyncio.run(seed(db, os.environ["MEMORY_KEY"]))
    else:
        key = os.environ["MEMORY_KEY"]
        if not args.workspace or not args.user or len(key) < 32:
            cli.error("Set workspace, user and a random key of 32+ characters")
        p = Owner(args.workspace, args.user)
        if args.action == "add":
            add(db, p, args.name or p.u, key)
        elif not db.execute(
            "UPDATE accounts SET token=?,rev=rev+1 WHERE w=? AND u=?",
            (digest(key), *p.key),
        ).rowcount:
            cli.error("No account")
    db.close()


if __name__ == "__main__":
    main()
