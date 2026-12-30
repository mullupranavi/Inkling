"""Thin LLM client for any OpenAI-compatible chat-completions API.

- Prompts live in app/prompts/*.md and use $placeholders (string.Template).
- Output is forced to JSON, validated with a Pydantic model, and retried once
  with the validation error fed back if the first answer is invalid.
"""
import json
import logging
from pathlib import Path
from string import Template
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import get_settings

log = logging.getLogger(__name__)
PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    pass


def render_prompt(name: str, **values: str) -> str:
    template = Template((PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8"))
    return template.safe_substitute(**values)


def _chat(messages: list[dict]) -> str:
    s = get_settings()
    resp = httpx.post(
        f"{s.llm_base_url.rstrip('/')}/chat/completions",
        headers={"Authorization": f"Bearer {s.llm_api_key}"},
        json={
            "model": s.llm_model,
            "messages": messages,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
        },
        timeout=s.llm_timeout_seconds,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def _parse(raw: str, schema: type[T]) -> T:
    text = raw.strip()
    if text.startswith("```"):  # some providers wrap JSON in a code fence anyway
        text = text.strip("`").removeprefix("json").strip()
    return schema.model_validate(json.loads(text))


def complete_json(prompt: str, schema: type[T]) -> T:
    """Ask the model for JSON matching `schema`; one corrective retry on invalid output."""
    if not get_settings().llm_enabled:
        raise LLMError("LLM_API_KEY is not set")
    messages = [
        {"role": "system", "content": "You reply with a single valid JSON object and nothing else."},
        {"role": "user", "content": prompt},
    ]
    try:
        raw = _chat(messages)
    except httpx.HTTPError as exc:
        raise LLMError(f"LLM request failed: {exc}") from exc
    try:
        return _parse(raw, schema)
    except (json.JSONDecodeError, ValidationError) as first_err:
        log.info("LLM returned invalid JSON, retrying once: %s", first_err)
        messages += [
            {"role": "assistant", "content": raw},
            {"role": "user", "content": f"That was invalid ({first_err}). Return ONLY the corrected JSON object."},
        ]
        try:
            return _parse(_chat(messages), schema)
        except (httpx.HTTPError, json.JSONDecodeError, ValidationError) as exc:
            raise LLMError(f"LLM output invalid after retry: {exc}") from exc
