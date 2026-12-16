"""Standalone A2A 0.3 JSON-RPC verifier. It has no database or workspace tools."""

import os
import secrets
import uuid
from datetime import date
from typing import Literal
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Excerpt(Strict):
    id: str = Field(max_length=64)
    quote: str = Field(max_length=750)
    start: date
    end: date | None = None


class Request(Strict):
    topic: str = Field(max_length=32)
    person: str = Field(max_length=48)
    at: date
    evidence: list[Excerpt] = Field(max_length=4)


class Part(Strict):
    kind: Literal["data"]
    data: Request


class Message(Strict):
    kind: Literal["message"]
    role: Literal["user"]
    messageId: str
    parts: list[Part] = Field(min_length=1, max_length=1)


class Parameters(Strict):
    message: Message


class RPC(Strict):
    jsonrpc: Literal["2.0"]
    method: Literal["message/send"]
    id: str | int
    params: Parameters


class Verdict(Strict):
    verdict: Literal["supported", "conflicting", "insufficient"]
    sources: list[str]
    task_id: str


def verify(req: Request):
    """Check the leading factual sentence of prefiltered fictional excerpts."""
    suffix = " approves " + req.topic + " requests effective "
    records = {}
    for d in req.evidence:
        if d.start <= req.at and (not d.end or req.at < d.end) and suffix in d.quote:
            name, _, tail = d.quote.partition(suffix)
            if tail.startswith(d.start.isoformat() + "."):
                records[d.id] = name
    verdict = "insufficient"
    if records:
        verdict = (
            "supported" if set(records.values()) == {req.person} else "conflicting"
        )
    return Verdict(verdict=verdict, sources=list(records), task_id=uuid.uuid4().hex)


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/.well-known/agent-card.json")
async def card():
    return dict(
        name="Policy excerpt verifier",
        description="Check a dated approval claim against supplied excerpts.",
        protocolVersion="0.3.0",
        version="1.0.0",
        preferredTransport="JSONRPC",
        url="http://127.0.0.1:4191/a2a",
        capabilities={"streaming": False},
        defaultInputModes=["application/json"],
        defaultOutputModes=["application/json"],
        securitySchemes={"access": {"type": "http", "scheme": "bearer"}},
        security=[{"access": []}],
        skills=[
            dict(
                id="verify",
                name="Check approval",
                description="Compare a claim with eligible source text.",
                tags=["verification"],
            )
        ],
    )


@app.post("/a2a")
async def handle(rpc: RPC, authorization: str = Header(default="")):
    key = os.environ.get("VERIFIER_KEY", "")
    if len(key) < 32 or not secrets.compare_digest(authorization, "Bearer " + key):
        raise HTTPException(401)
    verdict = verify(rpc.params.message.parts[0].data)
    result = dict(
        kind="task",
        id=verdict.task_id,
        contextId=uuid.uuid4().hex,
        status={"state": "completed"},
        artifacts=[
            dict(
                artifactId=uuid.uuid4().hex,
                parts=[dict(kind="data", data=verdict.model_dump())],
            )
        ],
    )
    return dict(jsonrpc="2.0", id=rpc.id, result=result)
