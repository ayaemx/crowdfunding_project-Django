"""Minimal client for Cloudflare Workers AI (REST API), with strict JSON output.

The model is treated as an untrusted source: callers validate everything it
returns. When no credentials are configured, or the call fails, `ask_json`
raises `AIUnavailable` and callers fall back to rule-based behaviour.
"""

import json
import logging

import requests
from django.conf import settings

log = logging.getLogger(__name__)
TIMEOUT_SECONDS = 25


class AIUnavailable(Exception):
    pass


def configured() -> bool:
    return bool(settings.AI_ACCOUNT_ID and settings.AI_API_TOKEN)


def ask_json(system: str, messages: list[dict], schema: dict, max_tokens: int = 700) -> dict:
    if not configured():
        raise AIUnavailable("not configured")
    url = f"https://api.cloudflare.com/client/v4/accounts/{settings.AI_ACCOUNT_ID}/ai/run/{settings.AI_MODEL}"
    try:
        response = requests.post(
            url,
            headers={"Authorization": f"Bearer {settings.AI_API_TOKEN}"},
            json={
                "messages": [{"role": "system", "content": system}, *messages],
                "response_format": {"type": "json_schema", "json_schema": schema},
                "max_tokens": max_tokens,
                "temperature": 0.4,
            },
            timeout=TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        result = response.json().get("result", {})
    except (requests.RequestException, ValueError) as exc:
        log.warning("AI request failed: %s", exc.__class__.__name__)
        raise AIUnavailable("request failed") from exc

    raw = result.get("response", result)
    if isinstance(raw, dict):
        return raw
    text = str(raw or "")
    try:
        return json.loads(text[text.index("{") : text.rindex("}") + 1])
    except ValueError as exc:
        raise AIUnavailable("unparseable response") from exc


def text(value, limit: int) -> str:
    """Untrusted model text → plain, single-spaced, length-capped string."""
    if not isinstance(value, str):
        return ""
    value = "".join(ch for ch in value if ch == "\n" or ord(ch) >= 32)
    return "\n".join(" ".join(line.split()) for line in value.strip().splitlines())[:limit].strip()


def text_list(value, limit_items: int, limit_chars: int) -> list[str]:
    if not isinstance(value, list):
        return []
    items = [text(v, limit_chars) for v in value]
    return [i for i in items if i][:limit_items]
