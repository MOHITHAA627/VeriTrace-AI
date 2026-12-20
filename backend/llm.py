"""Provider-neutral structured generation. Never propagate SDK payloads."""
import os
import re
from dataclasses import dataclass, field
from typing import Literal

import httpx
from dotenv import dotenv_values
from pydantic import BaseModel, ConfigDict, SecretStr, ValidationError

from .store import ROOT

Status = Literal["answered", "partially_answered", "conflicting_evidence", "insufficient_evidence"]


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["fact", "interpretation"]
    text: str
    sources: list[str]


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Status
    claims: list[Claim]
    limitations: list[Literal["missing_details", "incomplete_records", "disputed", "inference"]]


class Failure(Exception):
    def __init__(self, code, detail):
        self.code = code
        self.detail = detail
        super().__init__(detail)


@dataclass(frozen=True)
class Settings:
    provider: str
    model: str
    key: SecretStr = field(repr=False)
    timeout: int = 30
    tokens: int = 1024

    @classmethod
    def load(cls, env=None):
        if env is None:
            env = {**dotenv_values(ROOT / ".env", interpolate=False), **os.environ}
        name = (env.get("LLM_PROVIDER") or "").strip().lower()
        if name not in ("openai", "gemini"):
            raise Failure(503, "Set LLM_PROVIDER to gemini or openai.")
        prefix = name.upper()
        model = (env.get(prefix + "_MODEL") or "").strip()
        key = (env.get(prefix + "_API_KEY") or "").strip()
        if not key or not re.fullmatch(r"[a-zA-Z0-9_.:/-]{1,160}", model) or key in model:
            raise Failure(503, "Configure the selected provider's API key and model.")
        try:
            timeout = int(env.get("LLM_TIMEOUT") or 30)
            tokens = int(env.get("LLM_MAX_OUTPUT_TOKENS") or 1024)
            if not 1 <= timeout <= 180 or not 128 <= tokens <= 8192:
                raise ValueError
        except (ValueError, TypeError):
            raise Failure(503, "Invalid LLM timeout or output budget.") from None
        return cls(name, model, SecretStr(key), timeout, tokens)


def openai_text(cfg, system, payload, schema=Draft):
    from openai import OpenAI

    with OpenAI(api_key=cfg.key.get_secret_value(), timeout=cfg.timeout, max_retries=0,
                base_url="https://api.openai.com/v1") as client:
        response = client.responses.create(
            model=cfg.model, instructions=system, input=payload, store=False,
            max_output_tokens=cfg.tokens,
            text={"format": {"type": "json_schema", "name": "evidence_answer",
                             "strict": True, "schema": schema.model_json_schema()}})
        if response.status != "completed":
            raise Failure(502, "Provider response was incomplete.")
        return response.output_text


def gemini_text(cfg, system, payload, schema=Draft):
    from google import genai
    from google.genai import types

    options = types.HttpOptions(timeout=cfg.timeout * 1000,
                                retry_options=types.HttpRetryOptions(attempts=1))
    with genai.Client(api_key=cfg.key.get_secret_value(), vertexai=False, http_options=options) as client:
        response = client.models.generate_content(
            model=cfg.model, contents=payload,
            config=types.GenerateContentConfig(
                system_instruction=system, response_mime_type="application/json",
                response_json_schema=schema.model_json_schema(), max_output_tokens=cfg.tokens))
        return response.text


def generate(cfg, system, payload):
    adapter = openai_text if cfg.provider == "openai" else gemini_text
    try:
        raw = adapter(cfg, system, payload)
    except Failure:
        raise
    except Exception as exc:
        code = getattr(exc, "status_code", None) or getattr(exc, "code", None)
        if isinstance(exc, (TimeoutError, httpx.TimeoutException)) or "timeout" in type(exc).__name__.lower() or code in (408, 504):
            raise Failure(504, "LLM request timed out.") from None
        if code == 429:
            raise Failure(429, "Provider rate limit exceeded.") from None
        if code in (401, 403):
            raise Failure(503, "Provider rejected credentials or permissions.") from None
        if cfg.provider == "gemini" and code == 404:
            raise Failure(502, "Gemini returned HTTP 404. Check GEMINI_MODEL availability for this key and API version.") from None
        if code in (400, 404, 422):
            raise Failure(502, "Provider rejected the model or request configuration.") from None
        raise Failure(502, "LLM network or provider failure.") from None
    try:
        if not raw or cfg.key.get_secret_value() in raw:
            raise ValueError
        return Draft.model_validate_json(raw)
    except (ValueError, ValidationError):
        raise Failure(502, "Invalid structured LLM response.") from None
