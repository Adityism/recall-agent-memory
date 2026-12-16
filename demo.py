"""Offline-by-default launcher for the bundled fictional workspace."""

import argparse
import asyncio
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def ensure_frontend(rebuild: bool):
    ui = ROOT / "web"
    if (ui / "dist/index.html").is_file() and not rebuild:
        return
    npm = shutil.which("npm")
    if not npm:
        raise SystemExit(
            "Install Node.js 22.12+ with npm to build the UI, or use the prebuilt project ZIP."
        )
    for args in (["ci"], ["run", "build"]):
        subprocess.run([npm, *args], cwd=ui, check=True)


def prepare(folder: Path):
    from app.admin import seed
    from app.storage import authenticate, connect, migrate

    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    dbfile = folder / "memory.db"
    keyfile = folder / "access.key"
    os.environ.update(MEMORY_DB=str(dbfile), COOKIE_SECURE="no", ALLOW_DEMO="yes")
    if dbfile.exists() and not keyfile.exists():
        raise SystemExit(
            "The demo database exists but its access key is missing. See docs/SETUP.md for recovery."
        )
    if not keyfile.exists():
        with open(
            keyfile, "x", opener=lambda path, flags: os.open(path, flags, 0o600)
        ) as f:
            f.write(secrets.token_hex(32))
    key = keyfile.read_text().strip()
    db = connect()
    try:
        migrate(db)
        if not db.execute("SELECT 1 FROM accounts LIMIT 1").fetchone():
            asyncio.run(seed(db, key))
        authenticate(db, key)
    finally:
        db.close()
    return key


def check_port(port: int):
    # Match asyncio's POSIX address reuse so recently closed demo connections
    # do not falsely mark the port as occupied during an immediate restart.
    with socket.create_server(("127.0.0.1", port)):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=3100)
    parser.add_argument(
        "--rebuild", action="store_true", help="Rebuild the React UI from source"
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Send model inputs to the configured provider. May incur charges.",
    )
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("Choose a port between 1024 and 65535.")
    try:
        check_port(args.port)
    except OSError:
        parser.error("That port is busy. Use --port 3101 or another free port.")
    os.chdir(ROOT)
    os.environ["MEMORY_MODE"] = "live" if args.live else "offline"
    if args.live:
        from app.provider import endpoint

        try:
            print("Live provider selected:", endpoint().id)
        except ValueError as exc:
            parser.error(str(exc))
    ensure_frontend(args.rebuild)
    key = prepare(ROOT / ".demo")
    print(f"\nOpen http://127.0.0.1:{args.port} in a browser on this computer.")
    print("Local demo access key (keep private):", key)
    print("Stop with Ctrl+C. The next launch reuses this workspace.\n", flush=True)
    import uvicorn

    uvicorn.run("app.api:app", host="127.0.0.1", port=args.port, access_log=False)


if __name__ == "__main__":
    try:
        main()
    except ModuleNotFoundError as exc:
        sys.exit(
            f"Missing dependency {exc.name}. Start with uv run --frozen python demo.py"
        )
