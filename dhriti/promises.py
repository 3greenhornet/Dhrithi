"""The mast: something the operator ties while calm, and Dhriti holds until it ends.

"No films until my test on Friday." Dhriti never ties one by itself, never guesses a
site into it, and shows the whole list of sites before it is tied. The knot is chosen
with it:
    reason   opens for 30 minutes with a typed reason
    wait     opens for 30 minutes, 20 minutes after asking
    hold     does not open before the end (14 days at most)
The first 10 minutes any knot can be undone, a slip must not cost a day. The rules are
set in the browser by the extension from this list, with their end, so they hold and
end also when this program is not running. A pause does not lift a promise.
"""
from __future__ import annotations

import json
import re
import threading
import time
import uuid
from pathlib import Path
from typing import Dict, List

GROUPS: Dict[str, dict] = {
    "films": {"name": "Films and series", "sites": ["netflix.com", "primevideo.com", "hotstar.com", "jiohotstar.com", "sonyliv.com", "zee5.com", "aha.video", "sunnxt.com", "mxplayer.in", "disneyplus.com", "max.com", "hulu.com", "mubi.com", "crunchyroll.com"]},
    "youtube": {"name": "YouTube", "sites": ["youtube.com", "youtu.be"]},
    "feeds": {"name": "Social feeds", "sites": ["instagram.com", "facebook.com", "x.com", "twitter.com", "reddit.com", "threads.net", "tiktok.com", "snapchat.com", "pinterest.com", "quora.com"]},
    "news": {"name": "News and cricket", "sites": ["cricbuzz.com", "espncricinfo.com", "ndtv.com", "timesofindia.indiatimes.com", "hindustantimes.com", "thehindu.com", "indianexpress.com", "greatandhra.com", "eenadu.net", "sakshi.com"]},
    "games": {"name": "Games", "sites": ["poki.com", "crazygames.com", "chess.com", "lichess.org", "store.steampowered.com", "roblox.com", "miniclip.com"]},
}
KNOTS = ("reason", "wait", "hold")
SLIP, WAIT, OPEN = 600, 1200, 1800
LONGEST = {"reason": 60 * 86400, "wait": 60 * 86400, "hold": 14 * 86400}
NEVER = re.compile(r"^(localhost|127\.0\.0\.1|.*\.(gov|gov\.in|bank)|(www\.)?google\.com)$")
SITE = re.compile(r"^(?=.{4,100}$)([a-z0-9-]+\.)+[a-z]{2,}$")
_lock = threading.RLock()


class Promises:
    def __init__(self, home, now=time.time):
        self.path, self.now = Path(home) / "promises.json", now

    def load(self) -> List[dict]:
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            return d["promises"] if isinstance(d.get("promises"), list) else []
        except (OSError, ValueError, KeyError, AttributeError):
            return []

    def _save(self, ps: List[dict]) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"promises": ps[-200:]}, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    def tie(self, text: str, groups: List[str], sites: List[str], until: float, knot: str) -> dict:
        now, text = self.now(), " ".join(str(text or "").split())[:200]
        if len(text) < 4:
            raise ValueError("say it in your own words, that is what the block page shows")
        if knot not in KNOTS:
            raise ValueError("choose how it may open")
        groups = [g for g in groups or [] if g in GROUPS]
        own = []
        for s in sites or []:
            s = re.sub(r"^(https?://)?(www\.)?", "", str(s).strip().lower()).split("/")[0]
            if s and (not SITE.match(s) or NEVER.match(s)):
                raise ValueError(f"{s} cannot be used, write a site like example.com")
            if s and s not in own:
                own.append(s)
        if not groups and not own:
            raise ValueError("choose what it is about")
        until = float(until)
        if until < now + 300:
            raise ValueError("the end must be later than now")
        if until > now + LONGEST[knot] + 60:
            raise ValueError(f"at most {LONGEST[knot] // 86400} days for this knot")
        p = {"id": uuid.uuid4().hex[:8], "text": text, "groups": groups, "sites": list(dict.fromkeys([s for g in groups for s in GROUPS[g]["sites"]] + own)),
             "at": now, "until": until, "knot": knot, "asked": 0, "open": 0, "log": [], "ended": 0}
        with _lock:
            self._save(self.load() + [p])
        return p

    def view(self, p: dict) -> dict:
        now = self.now()
        opens = p["asked"] + WAIT if p["knot"] == "wait" and p["asked"] else 0
        return {**p, "on": not p["ended"] and now < p["until"], "open": p["open"] if p["open"] > now else 0,
                "opens_at": opens if opens > now else 0, "slip": max(0, round(p["at"] + SLIP - now)) if not p["ended"] else 0, "group_names": [GROUPS[g]["name"] for g in p["groups"] if g in GROUPS]}

    def all(self) -> List[dict]:
        with _lock:
            ps, now = self.load(), self.now()
            for p in ps:            # a waiting time that is over opens by itself
                if p["knot"] == "wait" and p["asked"] and now >= p["asked"] + WAIT:
                    p["open"], p["asked"] = p["asked"] + WAIT + OPEN, 0
                    self._save(ps)
            return [self.view(p) for p in ps]

    def active(self) -> List[dict]:
        return [p for p in self.all() if p["on"]]

    def _one(self, ps: List[dict], pid: str) -> dict:
        p = next((x for x in ps if x["id"] == pid), None)
        if not p or p["ended"] or self.now() >= p["until"]:
            raise ValueError("that promise is over")
        return p

    def ask(self, pid: str, why: str) -> dict:
        """Open it for a while, by the knot it was tied with."""
        why = " ".join(str(why or "").split())[:300]
        with _lock:
            ps = self.load()
            p, now = self._one(ps, pid), self.now()
            if p["knot"] == "hold":
                raise ValueError("tied without a way out until its end")
            if len(why) < 10:
                raise ValueError("write why, a few words")
            p["log"].append({"at": now, "why": why})
            if p["knot"] == "reason":
                p["open"] = now + OPEN
            elif not p["asked"]:
                p["asked"] = now
            self._save(ps)
            return self.view(p)

    def stay(self, pid: str) -> dict:
        """Asked to open, and thought better of it."""
        with _lock:
            ps = self.load()
            p = self._one(ps, pid)
            p["asked"] = p["open"] = 0
            self._save(ps)
            return self.view(p)

    def end(self, pid: str) -> dict:
        """End it for good: by a slip in the first ten minutes, or while it is open."""
        with _lock:
            ps = self.load()
            p, now = self._one(ps, pid), self.now()
            if now > p["at"] + SLIP and not p["open"] > now:
                raise ValueError("tied without a way out until its end" if p["knot"] == "hold" else "it can be ended while it is open")
            p["ended"] = now
            self._save(ps)
            return self.view(p)

    def longer(self, pid: str, until: float) -> dict:
        with _lock:
            ps = self.load()
            p = self._one(ps, pid)
            if float(until) <= p["until"] or float(until) > self.now() + LONGEST[p["knot"]] + 60:
                raise ValueError("it can only be made longer, within its limit")
            p["until"] = float(until)
            self._save(ps)
            return self.view(p)
