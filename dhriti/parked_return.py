"""Parked thoughts come back when the operator reaches a related subject.

A new trail entry is compared with the open parked thoughts and the parked
branches by the local model; nothing is sent anywhere. Each one returns at most
once a day, not within two hours of parking, and never in a private window.
"""
from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path
from typing import Dict, Optional

from .semantic import dot, normalize

# 24 related and 192 unrelated pairs (2026-12-24): 0.68 finds 21 and is never wrong; 0.62 finds 23 with 3 wrong
NEAR = 0.68
REST = 2 * 3600
_vecs: Dict[str, list] = {}


class Parked:
    def __init__(self, home: Path, lot, trail, client, now):
        self.path, self.lot, self.trail, self.client, self.now = Path(home) / "parked_shown.json", lot, trail, client, now

    def _shown(self) -> dict:
        today = _dt.date.fromtimestamp(self.now()).isoformat()
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            if d["day"] == today and isinstance(d["ids"], list):
                return d
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return {"day": today, "ids": []}

    def _items(self, entry: dict) -> list:
        out = []
        now_dt = _dt.datetime.fromtimestamp(self.now(), tz=_dt.timezone.utc)
        for r in self.lot.pending()[-200:]:
            if r.get("returned_at"):
                continue
            if hasattr(self.lot, "_window_open") and not self.lot._window_open(r, now_dt):
                continue
            at = _dt.datetime.fromisoformat(r["created_at"].replace("Z", "+00:00")).timestamp()
            out.append({"id": r["id"], "kind": "thought", "text": r["question"], "at": at})
        for r in self.trail.parked():
            rows = self.trail.branch(r["id"])
            if entry["id"] in {x["id"] for x in rows}:
                continue
            b = self.trail._about(rows)
            out.append({"id": b["id"], "kind": "branch", "text": (b["title"] or b["name"]) + (": " + b["guess"] if b["guess"] else ""), "at": b["end"],
                        "day": _dt.date.fromtimestamp(b["start"]).isoformat(), "name": b["name"]})
        return [x for x in out if self.now() - x["at"] > REST]

    def match(self, entry: dict, vec, clean=lambda t: True) -> Optional[dict]:
        shown = self._shown()
        items = [x for x in self._items(entry) if x["id"] not in shown["ids"]]
        new = [x["text"] for x in items if x["text"] not in _vecs]
        if new:
            if len(_vecs) > 1000:
                _vecs.clear()
                new = [x["text"] for x in items]
            _vecs.update(zip(new, (normalize(v) for v in self.client.embed(new, kind="plain"))))
        best = max(((dot(vec, _vecs[x["text"]]), i) for i, x in enumerate(items)), default=(0, 0))
        if best[0] < NEAR or not clean(items[best[1]]["text"]):
            return None
        hit = items[best[1]]
        shown["ids"].append(hit["id"])
        self.path.write_text(json.dumps(shown), encoding="utf-8")
        return hit
