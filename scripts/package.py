"""Produce a source and prebuilt UI ZIP from a clean, reviewed Git checkout."""

import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo

EXCLUDE = {".git", ".demo", ".venv", "node_modules", "data", "results", "__pycache__"}


def paths():
    if subprocess.check_output(["git", "status", "--porcelain"]).strip():
        raise SystemExit("Review and commit the source before packaging.")
    tracked = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")
    files = {Path(f) for f in tracked if f}
    files.update(f for f in Path("web/dist").rglob("*") if f.is_file())
    files.add(Path("START_HERE.html"))
    for name in (
        "demo.py",
        "README.md",
        "web/dist/index.html",
    ):
        if Path(name) not in files:
            raise SystemExit(f"Missing release file {name}")
    for f in sorted(files):
        if (
            not f.is_file()
            or f.is_symlink()
            or EXCLUDE.intersection(f.parts)
            or (f.name.startswith(".env") and f.name != ".env.example")
            or f.suffix in {".db", ".key", ".pem", ".zip", ".sqlite", ".log", ".pyc"}
        ):
            raise SystemExit(f"Unexpected package path {f}")
        yield f


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    files = list(paths())
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(args.output, "x") as out:
        for f in files:
            entry = ZipInfo("agent-memory/" + f.as_posix())
            entry.create_system = 3
            entry.external_attr = (0o100755 if f.suffix == ".sh" else 0o100644) << 16
            out.writestr(
                entry, f.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9
            )
    with ZipFile(args.output) as out:
        if out.testzip() is not None:
            raise SystemExit("Bad archive CRC")
    print(
        len(files), "files", sha256(args.output.read_bytes()).hexdigest(), args.output
    )


if __name__ == "__main__":
    main()
