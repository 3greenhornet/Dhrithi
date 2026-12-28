"""One small switchboard for online model requests (docs/PLAN.md).

Zero external dependencies. Replaces duplicated HTTP, JSON-parsing, header-counting,
and silent provider-fallback logic across focus.py, intent.py, trail_links.py, and
video_sort.py:

- Groq-only by default for a person's texts (no silent fallback to OpenRouter/OpenAI).
- One IPv4-first HTTPS opener so dead IPv6 routes never stall requests for 17 s.
- Tracks Groq's remaining-requests headers in caching.Requests (persisted across restarts).
- Tracks per-model 429 cooldowns and rotates across allowed Groq models automatically.
- Optionally reads/writes caching.AnswerCache by fingerprint before calling online.
"""
from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODELS: Tuple[str, ...] = (
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
)

_lock = threading.Lock()
_cooldown: Dict[str, float] = {}
LEFT: Dict[str, Tuple[int, int, float]] = {}


class Busy(Exception):
    """Raised when every allowed model is rate-limited right now."""

    def __init__(self, wait: float = 20.0):
        super().__init__(f"rate limited, retry after {wait:.0f}s")
        self.wait = wait


def parse_json(text: str) -> dict:
    """Extract the outermost JSON object from a model reply, or {}."""
    s, e = text.find("{"), text.rfind("}")
    if s < 0 or e <= s:
        return {}
    got = json.loads(text[s:e + 1])
    return got if isinstance(got, dict) else {}


def _record_headers(home: Optional[Path], model: str, headers) -> None:
    if not headers:
        return
    try:
        left = int(headers.get("x-ratelimit-remaining-requests"))
        limit = int(headers.get("x-ratelimit-limit-requests"))
    except (TypeError, ValueError, AttributeError):
        return
    now = time.time()
    from .constants import DEFAULT_HOME
    if home is None or Path(home) == DEFAULT_HOME:
        with _lock:
            LEFT[model] = (left, limit, now)
    if home is not None:
        try:
            from .caching import Requests
            Requests(home).seen_left(model, left, limit, at=now)
        except Exception:
            pass


def left_today(model: str, home: Optional[Path] = None) -> Optional[Tuple[int, int, float]]:
    """(requests left, allowed a day, when seen) across restarts; yesterday's are ignored."""
    with _lock:
        row = LEFT.get(model)
    if row and row[2]:
        return row
    from datetime import date
    if home is None:
        from .constants import DEFAULT_HOME
        home = DEFAULT_HOME
    try:
        from .caching import Requests
        row = Requests(home).left_of(model)
    except Exception:
        return None
    if row and row[2] is not None and date.fromtimestamp(row[2]) >= date.today():
        return row
    return None


def _retry_after(headers) -> float:
    try:
        wait = float(headers.get("retry-after") or 20)
    except (TypeError, ValueError):
        wait = 20.0
    return max(2.0, min(wait, 1800.0))


def available_models(models: Sequence[str] = GROQ_MODELS, now: Optional[float] = None) -> List[str]:
    now = time.time() if now is None else now
    with _lock:
        return [m for m in models if now >= _cooldown.get(m, 0.0)]


def call_json(
    *,
    env_file: str,
    prompt: str,
    part: str,
    home: Optional[Path] = None,
    models: Sequence[str] = GROQ_MODELS,
    max_tokens: int = 400,
    timeout: float = 9.0,
    json_mode: bool = False,
    cache_version: str = "",
    cache_key: str = "",
    changed_fn: Optional[Callable[[dict], bool]] = None,
    opener: Optional[Callable] = None,
) -> Tuple[Optional[dict], str, int, int, bool]:
    """Send a JSON prompt through the Groq-only switchboard.

    Returns (parsed_dict | None, model_used, prompt_chars, elapsed_ms, from_cache).
    Never falls back to non-Groq providers (OpenRouter/OpenAI) for user text.
    """
    from .focus import _env_keys, open_online

    keys = _env_keys(env_file)
    key = keys.get("GROQ_API_KEY")
    if not key:
        return None, "none", 0, 0, False

    if opener is None:
        opener = open_online

    ac = None
    diary = None
    if home is not None:
        try:
            from .caching import AnswerCache, Requests
            ac = AnswerCache(home) if cache_key and cache_version else None
            diary = Requests(home)
        except Exception:
            ac = None
            diary = None

    now = time.time()
    candidates = [m for m in models if now >= _cooldown.get(m, 0.0)]
    if not candidates:
        candidates = list(models)

    last_wait = 0.0
    for model in candidates:
        tag = f"groq:{model}"
        if ac is not None:
            cached = ac.get(part, cache_version, tag, cache_key)
            if cached is not None:
                if diary is not None:
                    diary.sent(part, "cache", 0, 0, cached=True,
                               changed=bool(changed_fn(cached)) if changed_fn else False)
                return cached, tag, 0, 0, True

        payload: dict = {
            "model": model,
            "temperature": 0,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        if "gpt-oss" in model:
            payload["reasoning_effort"] = "low"
        elif "qwen" in model:
            payload["reasoning_effort"] = "none"

        req = urllib.request.Request(
            GROQ_URL,
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {key}",
                "User-Agent": "dhriti/0.7",
            },
        )
        began = time.time()
        try:
            with opener(req, timeout) as r:
                _record_headers(home, model, getattr(r, "headers", None))
                raw = json.loads(r.read())["choices"][0]["message"]["content"]
            ms = int(1000 * (time.time() - began))
            parsed = parse_json(raw)
            if not parsed:
                if diary is not None:
                    diary.sent(part, tag, len(prompt), ms, ok=False)
                continue
            if diary is not None:
                diary.sent(part, tag, len(prompt), ms, ok=True, cached=False,
                           changed=bool(changed_fn(parsed)) if changed_fn else False)
            if ac is not None:
                ac.put(part, cache_version, tag, cache_key, parsed)
            return parsed, tag, len(prompt), ms, False
        except urllib.error.HTTPError as e:
            ms = int(1000 * (time.time() - began))
            if e.code == 429:
                _record_headers(home, model, getattr(e, "headers", None))
                last_wait = _retry_after(getattr(e, "headers", None))
                with _lock:
                    _cooldown[model] = time.time() + last_wait
                if diary is not None:
                    diary.sent(part, tag, len(prompt), ms, ok=False)
                continue
            if diary is not None:
                diary.sent(part, tag, len(prompt), ms, ok=False)
            continue
        except Exception:
            ms = int(1000 * (time.time() - began))
            if diary is not None:
                diary.sent(part, tag, len(prompt), ms, ok=False)
            continue

    if last_wait > 0:
        raise Busy(last_wait)
    return None, "none", 0, 0, False


# Multi-provider OpenAI/REST endpoints for unified classification & reasoning tasks
# (separate from the Groq-only call_json() contract above).
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

DEFAULT_MULTI_CHAIN: Tuple[Tuple[str, str], ...] = (
    ("groq", "openai/gpt-oss-20b"),
    ("groq", "openai/gpt-oss-120b"),
    ("gemini", "gemini-2.5-flash"),
    ("openrouter", "google/gemini-2.0-flash-001"),
)


def call_multi_json(
    *,
    env_file: str,
    prompt: str,
    part: str,
    home: Optional[Path] = None,
    chain: Sequence[Tuple[str, str]] = DEFAULT_MULTI_CHAIN,
    max_tokens: int = 350,
    temperature: float = 0.0,
    timeout: float = 12.0,
    cache_version: str = "",
    cache_key: str = "",
    opener: Optional[Callable] = None,
) -> Tuple[Optional[dict], str, int, int, bool]:
    """Send a JSON prompt through Groq -> Gemini -> OpenRouter with unified AnswerCache.

    Returns (parsed_dict | None, provider_tag, prompt_chars, elapsed_ms, from_cache).
    Only intended for non-private, non-blocked inputs (caller must enforce privacy).
    """
    from .focus import _env_keys, open_online

    ac = None
    diary = None
    if home is not None:
        try:
            from .caching import AnswerCache, Requests
            ac = AnswerCache(home) if cache_key and cache_version else None
            diary = Requests(home)
        except Exception:
            ac = None
            diary = None

    if ac is not None:
        cached = ac.get(part, cache_version, "multi", cache_key)
        if cached is not None:
            if diary is not None:
                diary.sent(part, "cache", 0, 0, cached=True)
            return cached, "cache", 0, 0, True

    keys = _env_keys(env_file) if env_file else {}
    if not keys:
        return None, "none", 0, 0, False
    if opener is None:
        opener = open_online

    now = time.time()
    for provider, model in chain:
        tag = f"{provider}:{model}"
        if now < _cooldown.get(tag, 0.0):
            continue

        if provider == "groq":
            key = keys.get("GROQ_API_KEY")
            if not key:
                continue
            url = GROQ_URL
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {key}",
                "User-Agent": "dhriti/0.7",
            }
            payload: dict = {
                "model": model,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "user", "content": prompt}],
            }
            if "gpt-oss" in model:
                payload["reasoning_effort"] = "low"
        elif provider == "gemini":
            key = keys.get("GEMINI_API_KEY") or keys.get("GOOGLE_API_KEY")
            if not key:
                continue
            url = f"{GEMINI_URL.format(model=model)}?key={key}"
            headers = {"Content-Type": "application/json", "User-Agent": "dhriti/0.7"}
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": temperature,
                    "maxOutputTokens": max_tokens,
                    "responseMimeType": "application/json",
                },
            }
        elif provider == "openrouter":
            key = keys.get("OPENROUTER_API_KEY")
            if not key:
                continue
            url = OPENROUTER_URL
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {key}",
                "User-Agent": "dhriti/0.7",
            }
            payload = {
                "model": model,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "user", "content": prompt}],
            }
        else:
            continue

        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers=headers,
        )
        began = time.time()
        try:
            with opener(req, timeout) as r:
                if provider == "groq":
                    _record_headers(home, model, getattr(r, "headers", None))
                body = json.loads(r.read())
            if provider == "gemini":
                cands = body.get("candidates") or []
                parts = ((cands[0].get("content") or {}).get("parts") or []) if cands else []
                raw = parts[0].get("text", "") if parts else ""
            else:
                raw = body["choices"][0]["message"]["content"]
            ms = int(1000 * (time.time() - began))
            parsed = parse_json(raw)
            if not parsed:
                if diary is not None:
                    diary.sent(part, tag, len(prompt), ms, ok=False)
                continue
            if diary is not None:
                diary.sent(part, tag, len(prompt), ms, ok=True, cached=False)
            if ac is not None:
                ac.put(part, cache_version, "multi", cache_key, parsed)
            return parsed, tag, len(prompt), ms, False
        except urllib.error.HTTPError as e:
            ms = int(1000 * (time.time() - began))
            if e.code == 429:
                wait = _retry_after(getattr(e, "headers", None))
                with _lock:
                    _cooldown[tag] = time.time() + wait
            if diary is not None:
                diary.sent(part, tag, len(prompt), ms, ok=False)
            continue
        except Exception:
            ms = int(1000 * (time.time() - began))
            if diary is not None:
                diary.sent(part, tag, len(prompt), ms, ok=False)
            continue

    return None, "none", 0, 0, False
