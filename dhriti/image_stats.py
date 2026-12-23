"""How the picture check is doing: counts per day, nothing else.

A picture that could not be checked looks exactly like a harmless one on the
page, so failures are counted and named. No addresses and no site names are
kept. "Skipped" = icons, drawings and tracking dots, which are not judged.
"""
from __future__ import annotations

import datetime as _dt
import json
import threading
from pathlib import Path

KEEP_DAYS = 14
REASONS = {"load": "the site did not hand them over", "read": "the file could not be read", "model": "the picture model did not answer"}
_lock = threading.Lock()


class ImageStats:
    def __init__(self, home: Path, today=lambda: _dt.date.today().isoformat()):
        self.path, self.today = Path(home) / "image_stats.json", today

    def _load(self) -> dict:
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def add(self, checked=0, blurred=0, skipped=0, failed=None, wrong_blur=0, missed=0) -> None:
        """failed: {"load"|"read"|"model": n}"""
        with _lock:
            d = self._load()
            t = d.setdefault(self.today(), {})
            for k, n in {"checked": checked, "blurred": blurred, "skipped": skipped, "wrong_blur": wrong_blur, "missed": missed}.items():
                t[k] = t.get(k, 0) + int(n)
            for k, n in (failed or {}).items():
                f = t.setdefault("failed", {})
                k = k if k in REASONS else "read"
                f[k] = f.get(k, 0) + int(n)
            for old in sorted(d)[:-KEEP_DAYS]:
                del d[old]
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(d), encoding="utf-8")
            tmp.replace(self.path)

    def day(self) -> dict:
        t = self._load().get(self.today(), {})
        f = t.get("failed", {})
        return {**{k: t.get(k, 0) for k in ("checked", "blurred", "skipped", "wrong_blur", "missed")}, "failed": sum(f.values()),
                "why": [REASONS[k] for k in sorted(f, key=lambda k: -f[k])]}


def sort_out(results: list, blur_at: float, count: int) -> dict:
    """The sidecar's answer in numbers for add(); `again` = positions worth a second try with the browser's own copy."""
    out = {"checked": 0, "blurred": 0, "skipped": 0, "failed": {}, "again": []}
    got = {r.get("i"): r for r in results if isinstance(r, dict)}
    for i in range(count):
        r = got.get(i) or {"error": "none"}
        if r.get("score") is not None:
            out["checked"] += 1
            out["blurred"] += r["score"] >= blur_at
        elif r.get("skip"):
            out["skipped"] += 1
        else:
            k = "read" if r.get("error") in ("UnidentifiedImageError", "DecompressionBombError", "SyntaxError") else "load"
            out["failed"][k] = out["failed"].get(k, 0) + 1
            out["again"].append(i)
    return out
