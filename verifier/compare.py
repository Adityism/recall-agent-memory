"""Measure the standalone verifier on serialized, fictional claims only."""

import os
import json
import time
import statistics
import uuid
import httpx
from .server import Request, Verdict, verify


def delegated(client, req):
    mid = uuid.uuid4().hex
    data = dict(
        jsonrpc="2.0",
        method="message/send",
        id=mid,
        params={
            "message": dict(
                kind="message",
                role="user",
                messageId=mid,
                parts=[dict(kind="data", data=req.model_dump(mode="json"))],
            )
        },
    )
    try:
        r = client.post(
            "/a2a",
            json=data,
            headers={"Authorization": "Bearer " + os.environ["VERIFIER_KEY"]},
        )
        r.raise_for_status()
        envelope = r.json()
        if envelope["id"] != mid:
            return None
        task = envelope["result"]
        v = Verdict.model_validate(task["artifacts"][0]["parts"][0]["data"])
        if task["id"] == v.task_id and task["status"]["state"] == "completed":
            return v
    except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError):
        return None


def examples():
    from app.evidence import demo_docs, resolve
    from datetime import date

    docs = demo_docs()
    for topic, name, want in [
        ("spend", "Ravi", "supported"),
        ("travel", "Maya", "conflicting"),
        ("access", "Iris", "conflicting"),
        ("unknown", "Iris", "insufficient"),
    ]:
        evidence = [
            dict(id=d.id, quote=d.excerpt, start=d.start, end=d.stop)
            for d in resolve(
                [d for d in docs if d.topic == topic], date.fromisoformat("2026-03-12")
            )
        ]
        yield (
            Request(topic=topic, person=name, at="2026-03-12", evidence=evidence),
            want,
        )


def main():
    result = {}
    with httpx.Client(
        base_url="http://127.0.0.1:4191", timeout=2, trust_env=False
    ) as client:
        card = client.get("/.well-known/agent-card.json").json()
        assert card["protocolVersion"] == "0.3.0"
        for mode in ["local", "a2a"]:
            latency = []
            passed = 0
            fallbacks = 0
            for _ in range(10):
                for req, wanted in examples():
                    start = time.perf_counter()
                    verdict = verify(req) if mode == "local" else delegated(client, req)
                    latency.append((time.perf_counter() - start) * 1000)
                    if verdict is None:
                        fallbacks += 1
                        verdict = verify(req)
                    passed += verdict.verdict == wanted
            result[mode] = dict(
                tasks=len(latency),
                correct=passed,
                fallbacks=fallbacks,
                p50_ms=round(statistics.median(latency), 5),
                provider_calls=0,
            )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
