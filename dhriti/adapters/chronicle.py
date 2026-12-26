"""Canonical adapter for Chronicle JSON-LD records (synthesized from chronicle-app/chronicle schema v0.4.0).

Accepts records posted by:
    chronicle extract <source> --loader http \\
        --endpoint http://127.0.0.1:7311/api/ingest/chronicle \\
        --token <bridge_token>

Maps Chronicle's shared Base/Action/Entity fields (@type, source, sourceId, @id,
name/query/text/description, url, startTime/dateCreated/@assertedAt) into Dhriti's
local Record.item() format. Never sends anything online; empty records are skipped.
"""
from __future__ import annotations

import hashlib
from typing import Iterable, List, Optional

from ..record import Record


def _first_str(rec: dict, *keys: str) -> str:
    for k in keys:
        v = rec.get(k)
        if isinstance(v, str) and v.strip():
            return " ".join(v.split())
    return ""


def _kind_of(rec: dict) -> str:
    typ = str(rec.get("@type") or "").lower()
    src = str(rec.get("source") or "").lower()
    if "searchaction" in typ or rec.get("query"):
        return "search"
    if "listenaction" in typ or src in ("spotify", "lastfm", "apple-podcasts", "shazam"):
        return "music"
    if "watchaction" in typ or src == "youtube":
        return "video"
    if src in ("claude-code", "chatgpt", "claude", "gemini"):
        return "ask"
    return "page"


def _url_of(rec: dict) -> str:
    for k in ("url", "sameAs", "target"):
        v = rec.get(k)
        if isinstance(v, str) and v.startswith(("http://", "https://")):
            return v[:500]
    return ""


def _entry_id(rec: dict) -> str:
    raw = _first_str(rec, "@id") or f"{rec.get('source', '')}:{rec.get('sourceId', '')}"
    if raw and raw != ":":
        return "chr-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
    return ""


def map_record(rec: dict) -> Optional[dict]:
    """Convert one Chronicle JSON-LD object to a Dhriti Record.item payload, or None."""
    if not isinstance(rec, dict):
        return None
    text = _first_str(rec, "query", "name", "headline", "text", "description")
    if not text:
        return None
    src = _first_str(rec, "source") or "chronicle"
    return {
        "text": text[:400],
        "kind": _kind_of(rec),
        "surface": f"chronicle:{src}"[:60],
        "url": _url_of(rec),
        "entry": _entry_id(rec),
    }


def ingest(home, records: Iterable[dict], private: bool = False) -> dict:
    """Ingest one Chronicle record or a batch into <home>/record.sqlite3."""
    rec_store = Record(home)
    accepted = skipped = 0
    ids: List[str] = []
    for raw in records:
        mapped = map_record(raw)
        if not mapped:
            skipped += 1
            continue
        rid = rec_store.item(
            mapped["text"],
            mapped["kind"],
            mapped["surface"],
            private,
            mapped["url"],
            entry=mapped["entry"],
        )
        accepted += 1
        ids.append(rid)
    return {"accepted": accepted, "skipped": skipped, "ids": ids}
