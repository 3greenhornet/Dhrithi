"""Centralised soft-delete / showcase redaction for Dhriti.

When the user wants to hide a sensitive chat, search, or video (for example
while showcasing Dhriti to someone else), we do NOT fake the clock or leave
a silent hole:
  - The text, title, snippet, and URL are hidden everywhere (`trail`, `day`,
    `time`, `ActivityClassifier`, `ProjectStories`).
  - The honest placeholder ("Deleted ChatGPT conversation", "Deleted search",
    "Deleted video") keeps the timestamp, duration (`secs`), and app/surface
    visible so totals remain truthful.
  - Backed by one central JSON file (`~/.dhriti/redactions.json`) so every
    read path agrees and any entry can be restored later.
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Dict, Optional

_LOCK = threading.Lock()

_SURFACE_LABEL = {
    "chat": "conversation",
    "search": "search",
    "youtube": "video",
    "video": "video",
    "page": "page",
}


def placeholder(surface: str = "", place: str = "") -> str:
    """Honest, non-leaky display label for a redacted entry."""
    kind = _SURFACE_LABEL.get(str(surface or "").lower(), "entry")
    where = str(place or "").strip()
    if where:
        return f"Deleted {where} {kind}"
    return f"Deleted {kind}"


class Redactions:
    """Single source of truth for redacted entry IDs (`<home>/redactions.json`)."""

    def __init__(self, home):
        self.home = Path(home)
        self.path = self.home / "redactions.json"

    def all(self) -> Dict[str, dict]:
        try:
            if not self.path.exists():
                return {}
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError, TypeError):
            return {}

    def ids(self) -> set:
        return set(self.all().keys())

    def get(self, entry_id: str) -> Optional[dict]:
        return self.all().get(str(entry_id or ""))

    def is_redacted(self, entry_id: str) -> bool:
        return str(entry_id or "") in self.all()

    def redact(self, entry_id: str, *, surface: str = "", place: str = "", secs: float = 0.0, at: float = 0.0) -> dict:
        eid = str(entry_id or "").strip()
        if not eid:
            raise ValueError("entry id required")
        with _LOCK:
            data = self.all()
            meta = {
                "id": eid,
                "surface": str(surface or "")[:24],
                "place": str(place or "")[:60],
                "secs": round(float(secs or 0), 1),
                "at": float(at or 0),
                "deleted_at": time.time(),
                "label": placeholder(surface, place),
            }
            data[eid] = meta
            self.home.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
            tmp.replace(self.path)
            return meta

    def restore(self, entry_id: str) -> bool:
        eid = str(entry_id or "").strip()
        with _LOCK:
            data = self.all()
            if eid not in data:
                return False
            data.pop(eid, None)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
            tmp.replace(self.path)
            return True
