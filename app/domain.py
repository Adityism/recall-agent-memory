import re
from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


Workflow = Literal["general", "finance", "engineering", "legal"]
Scope = Literal["global", "finance", "engineering", "legal"]
Style = Literal["Three bullets", "Detailed", "Concise", "Paragraph"]
Topic = Literal["spend", "travel", "hiring", "access", "unknown"]
Config = Literal[
    "B0", "B1", "B2", "B3", "S1", "no-time", "no-scope", "no-skills", "no-fast"
]
Status = Literal[
    "answered",
    "clarify",
    "abstain",
    "tool_failure",
    "provider_failure",
    "budget_exhausted",
    "invalid_output",
]
TODAY = "2026-03-12"
TOPICS = {
    "travel": r"travel|trip|flight",
    "hiring": r"hir(?:e|ing)|recruit|headcount",
    "access": r"access|permissions?",
    "spend": r"spend(?:ing)?|purchases?|invoices?|procurement|expenses?|budget|expenditure",
}
TITLES = {
    "spend": "Spend approvals",
    "travel": "Travel approvals",
    "access": "Access approvals",
    "hiring": "Hiring approvals",
    "unknown": "Policy question",
}


class Turn(Strict):
    text: str = Field(min_length=1, max_length=900)
    workflow: Workflow = "general"
    valid_at: date | None = None
    known_at: date | None = None
    fault: Literal["none", "retry", "pause", "repeat"] = "none"
    config: Config = "S1"
    request_id: str | None = Field(None, pattern=r"^[a-zA-Z0-9_-]{10,64}$")


class Plan(Strict):
    topic: Topic
    dates: list[date] = Field(min_length=1, max_length=2)
    known: date
    workflow: Workflow
    override: Style | None = None


class Policy(Strict):
    id: str = Field(pattern="^[a-zA-Z0-9_-]{1,64}$")
    doc: str
    topic: Topic
    label: str
    version: str
    person: str = Field(pattern=r"^[A-Za-z .'-]{1,48}$")
    start: date
    stop: date | None = None
    recorded: date
    authority: Literal[0, 1, 2]
    replaces: str | None = None
    excerpt: str = Field(max_length=750)
    origin: str
    actor: str
    embedding: str = "concept-v1"

    @model_validator(mode="after")
    def bounds(self):
        if self.stop and self.stop <= self.start:
            raise ValueError("Empty interval")
        return self


class Preference(Strict):
    id: str
    scope: Scope
    style: Style


class Claim(Strict):
    date: date
    person: str
    id: str


class Proposal(Strict):
    status: Literal["answered", "clarify", "abstain"]
    claims: list[Claim] = Field(max_length=2)
    style: Style | None


class Answer(Strict):
    status: Status
    claims: list[Claim]
    style: Style | None
    text: str
    citations: list[Policy]
    excluded: list[str] = []
    trace_id: str


def style_of(s):
    for pattern, style in [
        (r"(?:three|3) (?:short )?(?:bullet|point)", "Three bullets"),
        (r"detail|in.depth|thorough", "Detailed"),
        (r"brief|concise|short", "Concise"),
        (r"paragraph|prose", "Paragraph"),
    ]:
        if re.search(pattern, s):
            return style


def candidate(text):
    s = text.lower()
    style = style_of(s)
    if not style or re.search(
        r"just (?:this|for)|this (?:time|answer|once)|for (?:this|now)|only once|\bwho\b|\?|\b(?:never|don.t|not|avoid|no|forget|delete|stop)\b",
        s,
    ):
        return
    scope = next((w for w in ["finance", "engineering", "legal"] if w in s), "global")
    explicit = bool(
        re.search(
            r"always|default|remember|from now|every time|i prefer|going forward|all (?:future|my)|usually use|for (?:all )?(?:finance|engineering|legal)",
            s,
        )
    )
    unsure = bool(re.search(r"maybe|might|sometimes|perhaps|i think", s))
    return scope, style, unsure or not explicit


def parse(turn, clock=TODAY):
    s = turn.text.lower()
    current = date.fromisoformat(clock)
    known = turn.known_at or current
    if known > current:
        raise ValueError("Knowledge ends on " + clock)
    topics = [
        key
        for key, pattern in TOPICS.items()
        if re.search(r"\b(?:" + pattern + r")\b", s)
    ]
    if (
        not topics
        and not re.search(r"payroll|marketing|lunch|holiday|leave|vacation|bonuses", s)
        and re.search(r"approv\w* (?:this|it|now|on)|in charge|responsible", s)
    ):
        topics = ["spend"]
    topic = topics[0] if len(topics) == 1 else "unknown"
    if not re.search(
        r"who|approv|responsible|sign.off|signs off|authoriz|owner|in charge", s
    ):
        topic = "unknown"
    month = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
    step = r"\d{1,2}(?:st|nd|rd|th)?"
    matches = re.findall(
        r"\b(?:\d{4}-\d{2}-\d{2}|(?:"
        + month
        + " "
        + step
        + "|"
        + step
        + " "
        + month
        + r")(?:,? \d{4})?|now|today|current(?:ly)?)\b",
        s,
    )
    dates = []
    for part in matches:
        if part in ("now", "today", "current", "currently"):
            d = current
        elif "-" in part:
            d = date.fromisoformat(part)
        else:
            clean = re.sub(r"(?<=\d)(?:st|nd|rd|th)|,", "", part)
            if len(clean.split()) == 2:
                clean += " " + str(current.year)
            for fmt in ["%B %d %Y", "%d %B %Y", "%b %d %Y", "%d %b %Y"]:
                try:
                    d = datetime.strptime(clean, fmt).date()
                    break
                except ValueError:
                    continue
            else:
                raise ValueError("Invalid date")
        if d not in dates:
            dates.append(d)
    if turn.valid_at:
        dates = [turn.valid_at]
    if (
        re.search(
            r"\b(?:january|february|march|april|may|june|july|august|september|october|november|december)\b",
            s,
        )
        and not dates
    ):
        topic = "unknown"
    if not dates and re.search(
        r"\b(?:yesterday|last|ago|tomorrow|before|after|\d{1,2}/\d{1,2})\b", s
    ):
        topic = "unknown"
    if (
        re.search(r"known|\bknow\b|\bknew\b|as of|at the time", s)
        and len(dates) == 1
        and not turn.known_at
    ):
        known = min(dates[0], current)
    workflow = next(
        (w for w in ["finance", "engineering", "legal"] if w + " review" in s),
        turn.workflow,
    )
    return Plan(
        topic=topic,
        dates=dates or [current],
        known=known,
        workflow=workflow,
        override=style_of(s),
    )
