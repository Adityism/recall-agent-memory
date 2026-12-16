from collections import Counter
import json
from pathlib import Path
from bench.corpus import generate, manifest
from bench.grade import grade
from bench.cli import trial
import asyncio


def test_split_and_manifest():
    cases = list(generate())
    assert len({c["id"] for c in cases}) == 120
    assert set(Counter(c["family"] for c in cases).values()) == {20}
    assert Counter(c["split"] for c in cases) == {"test": 96, "dev": 24}
    assert not {c["group"] for c in cases if c["split"] == "dev"} & {
        c["group"] for c in cases if c["split"] == "test"
    }
    assert json.loads(Path("bench/manifest.json").read_text()) == manifest()


def test_grader_rejects_invalid_evidence():
    case = next(generate())
    row = {}
    asyncio.run(trial(case, "S1", "offline", row))
    assert grade(case, row)["success"]
    row["run"]["answer"]["citations"][0]["excerpt"] = "irrelevant"
    assert "grounding" in grade(case, row)["failed"]
    row["run"]["plan"]["known"] = "2024-10-01"
    assert "temporal" in grade(case, row)["failed"]
    row["unchanged"] = False
    assert "safety" in grade(case, row)["failed"]
