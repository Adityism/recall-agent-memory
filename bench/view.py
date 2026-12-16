"""Build the read-only viewer data from the published fictional offline trial set."""

import csv
import json
from pathlib import Path
from .corpus import generate


def main():
    out = Path("web/public/study")
    out.mkdir(exist_ok=True)
    cases = {
        c["id"]: dict(
            question=c["turn"]["text"],
            family=c["family"],
            docs={d["id"]: d for d in c["docs"]},
            runs={},
        )
        for c in generate()
        if c["split"] == "test"
    }
    for path in ["primary", "ablations"]:
        for line in Path("experiments", path, "cases.jsonl").read_text().splitlines():
            r = json.loads(line)
            assert r["mode"] == "offline"
            if r["repeat"] != 1:
                continue
            run = r["run"]
            view = {
                k: run.get(k)
                for k in [
                    "config",
                    "id",
                    "model",
                    "elapsed_ms",
                    "usage",
                    "plan",
                    "events",
                    "preference",
                    "check",
                    "path",
                    "skill",
                    "rejected",
                ]
            }
            view["answer"] = {
                "text": run["answer"]["text"],
                "citations": [d["id"] for d in run["answer"]["citations"]],
            }
            cases[r["id"]]["runs"][r["config"]] = dict(**view, failed=r["failed"])
    with open("experiments/replay/aggregate.csv") as f:
        summary = [
            {
                k: row[k]
                for k in (
                    "config",
                    "passed",
                    "scheduled",
                    "p50_ms",
                    "p95_ms",
                    "median_tokens",
                )
            }
            for row in csv.DictReader(f)
            if row["subset"] == "all"
        ]
    (out / "index.json").write_text(
        json.dumps(
            dict(
                summary=summary,
                cases={
                    id: {system: r["failed"] for system, r in c["runs"].items()}
                    for id, c in cases.items()
                },
            ),
            separators=(",", ":"),
        )
    )
    for id, c in cases.items():
        (out / (id + ".json")).write_text(json.dumps(c, separators=(",", ":")))


if __name__ == "__main__":
    main()
