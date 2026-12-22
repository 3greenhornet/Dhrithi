"""Timed sites: useful but distracting. The extension asks "how many minutes?" on
the page itself, and each site's question can be switched off (extension/timegate.*).

This module only keeps WHICH sites ask: section [timed_sites] of <home>/blocklist.txt.
Open times live in the extension, so a stopped daemon never traps the operator.
Sites under [sites] (the locked, explicit part) cannot be made timed, and one deleted
from there waits out its 24 h first. Everything else changes at once.
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Optional

from . import blocklist

_DOMAIN = re.compile(r"([a-z0-9-]+\.)+[a-z0-9-]{2,}")
_HEADER = re.compile(r"\s*\[(.+)\]\s*(#.*)?$")


def _read(p: Path) -> dict:
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


class TimedSites:
    def __init__(self, home, guard_state: Optional[Path] = None):
        self.home = Path(home)
        self.guard_state = guard_state or (
            Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Dhriti Guard" / "state.json")

    def state(self, now: Optional[float] = None) -> dict:
        now = time.time() if now is None else now
        bl = blocklist.load(self.home)
        locked = set(bl["sites"])
        guard = _read(self.guard_state).get("sites") or {}      # the Windows layer keeps its own clock
        rows = []
        for s in bl["timed_sites"]:
            g = float(guard.get(s) or 0)
            wait = g + blocklist.COOL_OFF_HOURS * 3600 if g else 0
            rows.append({"site": s, "waiting": s in locked or wait > now, "opens_at": int(wait) if wait > now else 0})
        return {"ok": True, "sites": rows}

    def _edit(self, site: str, add: bool):
        """Take the site's lines out of the two non-explicit sections; optionally list it as timed."""
        p = blocklist.path(self.home)
        text = p.read_bytes().decode("utf-8", errors="replace") if p.exists() else ""
        nl = "\r\n" if "\r\n" in text else "\n"
        out, cur, at = [], None, None
        for line in text.replace("\r\n", "\n").rstrip("\n").split("\n"):
            m = _HEADER.match(line)
            if m:
                cur = m.group(1).strip().lower()
                out.append(line)
                if cur == "timed_sites":
                    at = len(out)
                continue
            if cur in ("distraction_sites", "timed_sites") and site in blocklist.parse(f"[{cur}]\n{line}")[cur]:
                continue
            out.append(line)
        if add:
            if at is None:
                out += ["", "[timed_sites]"]
                at = len(out)
            out.insert(at, site)
        tmp = p.with_suffix(".tmp")
        tmp.write_bytes((nl.join(out) + nl).encode("utf-8"))
        tmp.replace(p)
        blocklist._cache.pop(str(p), None)

    @staticmethod
    def _clean(site: str) -> str:
        got = blocklist.parse("[timed_sites]\n" + str(site or "").strip().split("\n")[0])["timed_sites"]
        if not got or not _DOMAIN.fullmatch(got[0]):
            raise ValueError("write a site like example.com")
        return got[0]

    def add(self, site: str) -> dict:
        site = self._clean(site)
        if any(site == s or site.endswith("." + s) for s in blocklist.load(self.home)["sites"]):
            raise ValueError("that site is on your locked list")
        self._edit(site, True)
        return self.state()

    def remove(self, site: str) -> dict:
        self._edit(self._clean(site), False)
        return self.state()
