"""Chat Completions with server credentials or opt-in request-scoped BYOK."""

from dataclasses import dataclass, field
from urllib.parse import urlsplit
import os
import re
from contextvars import ContextVar
from contextlib import contextmanager

DEFAULT_MODEL = "gpt-4.1-mini-2025-04-14"
DEFAULT_BASE = "https://api.openai.com/v1"
GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta/openai"
GEMINI_MODEL = "gemini-3.1-flash-lite"


@dataclass(frozen=True)
class Endpoint:
    base: str
    model: str
    key: str = field(repr=False)
    max_field: str

    @property
    def id(self):
        return f"{urlsplit(self.base).netloc}/{self.model}"

    @property
    def url(self):
        return self.base + "/chat/completions"


_visitor = ContextVar("visitor_provider", default=None)


@contextmanager
def visitor_provider(key, provider="openai"):
    chosen = None
    if key:
        if provider == "gemini":
            chosen = Endpoint(GEMINI_BASE, GEMINI_MODEL, key, "max_tokens")
        elif provider == "openai":
            chosen = Endpoint(DEFAULT_BASE, DEFAULT_MODEL, key, "max_completion_tokens")
        else:
            raise ValueError("Unknown visitor provider.")
    marker = _visitor.set(chosen)
    try:
        yield
    finally:
        _visitor.reset(marker)


def endpoint() -> Endpoint:
    """Keep custom-provider secrets separate from the default OpenAI credential."""
    if _visitor.get() is not None:
        return _visitor.get()
    custom = os.getenv("RECALL_BASE_URL", "").strip().rstrip("/")
    model = os.getenv("RECALL_MODEL", "").strip()
    if custom:
        parsed = urlsplit(custom)
        loopback = parsed.hostname in ("localhost", "127.0.0.1", "::1")
        if (
            not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
            or "\\" in custom
            or any(ch.isspace() for ch in custom)
            or (parsed.scheme != "https" and not (loopback and parsed.scheme == "http"))
        ):
            raise ValueError(
                "Use a trusted HTTPS API base, or HTTP on loopback, without credentials or query parameters."
            )
        try:
            _ = parsed.port
        except ValueError:
            raise ValueError("Invalid provider port") from None
        key = os.getenv("RECALL_API_KEY", "").strip()
        if not key or not model:
            raise ValueError(
                "A custom endpoint requires RECALL_API_KEY and RECALL_MODEL."
            )
    else:
        model = model or DEFAULT_MODEL
        key = os.getenv("OPENAI_API_KEY", "").strip()
        if not key:
            raise ValueError("Set OPENAI_API_KEY for live OpenAI use.")
    field_name = os.getenv("RECALL_TOKEN_FIELD", "max_completion_tokens")
    if field_name not in ("max_tokens", "max_completion_tokens"):
        raise ValueError(
            "RECALL_TOKEN_FIELD must be max_tokens or max_completion_tokens."
        )
    if not re.fullmatch(r"[a-zA-Z0-9.][a-zA-Z0-9._:/@-]{0,159}", model):
        raise ValueError("Invalid model ID.")
    return Endpoint(custom or DEFAULT_BASE, model, key, field_name)
