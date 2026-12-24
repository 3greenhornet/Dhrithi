"""What the operator stands for: sentences that stay, also on a day without a goal.

A conviction is a compass, not a rule: it blocks nothing. It is put beside what was
done (my_day.py) on the page /word, and nudge.py may show it.

- Dhriti looks for such sentences in AI questions, parked thoughts and lines written
  about goals, on this laptop only, and proposes them. Only the operator keeps one.
- `toward` = what it asks more of: make | join | less (less audience) | "" (only words).
- Each one can be changed (the earlier wording stays), rested or let go.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import re
import threading
import time
import uuid
from pathlib import Path
from typing import Dict, List, Optional

from .doing import JOIN, MAKE, WATCH
from .semantic import dot, normalize

TOWARD = (MAKE, JOIN, "less", "")
MINE = re.compile(r"\b(i (really |also |just |truly )*(want|need|wish|hope|would like|wanna|have) to (be|become|stop|start|learn|build|make|get|keep|stay|create|live|do|spend|focus|actually|turn|finish|not|remain)"
                  r"|i (really |also )*(don'?t|do not|dont) want (to|my)|i (value|believe|care about|stand for|refuse to)|my (goal|dream|aim|ambition) (is|in life)|i should (stop|start|not|be)|i (will|must) (never|always|stop|become))\b", re.I)
NOT = re.compile(r"\b(i want you|you to|please|can you|could you|this (code|file|query|page|function|button)|the (code|file|query|error|button))\b", re.I)
EXAMPLES = {
    "own": ["i want to become someone who can actually build software", "i do not want to spend my life watching other people live", "i value honesty more than comfort", "i want to turn what i learn into something i can do",
            "i should stop wasting my mornings", "i believe in doing small things every day", "i want to be healthy when i am old", "i want to stay curious without becoming a passive consumer"],
    "task": ["i want to buy a phone under 20000", "i want to learn the difference between inner join and left join", "i want to make this text shorter", "i want to do a trip to goa in december", "i need to get the second highest salary",
             "i want to be able to click the button", "i have to do my homework for tomorrow", "i want to start the server on another port"],
}
WAY = {
    MAKE: ["i want to build and make things myself", "become able to do it, practise, write code, create", "turn knowledge into skill"],
    "less": ["i do not want to watch and scroll all day", "stop consuming, less videos, less social media", "not be a passive audience"],
    JOIN: ["i want to talk to people more", "ask questions and discuss instead of staying silent"],
}
_lock = threading.RLock()
_ex: Dict[str, list] = {}


def _today() -> str:
    return _dt.date.today().isoformat()


def sentences(text: str) -> List[str]:
    """First-person sentences that could be a conviction."""
    out = []
    for s in re.split(r"(?<=[.!?\n])\s+|\n+|\s(?=(?:but|and) i (?:also |really )*(?:want|don))", str(text or "")):
        s = " ".join(s.split()).strip(" .\"'“”*-")
        if 5 <= len(s.split()) <= 32 and MINE.search(s) and not NOT.search(s) and not s.endswith("?"):
            out.append(s[:220])
    return out


class Beliefs:
    def __init__(self, home, client=None):
        self.home, self.client, self.path = Path(home), client, Path(home) / "beliefs.json"

    def load(self) -> dict:
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            return {"beliefs": d.get("beliefs", []), "no": d.get("no", [])}
        except (OSError, ValueError, AttributeError):
            return {"beliefs": [], "no": []}

    def _save(self, d: dict) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    def all(self) -> List[dict]:
        return [b for b in self.load()["beliefs"] if b["state"] != "gone"]

    def active(self) -> List[dict]:
        return [b for b in self.load()["beliefs"] if b["state"] == "on"]

    def _examples(self) -> Dict[str, list]:
        if not _ex:
            for k, t in {**EXAMPLES, **WAY}.items():
                _ex[k] = [normalize(v) for v in self.client.embed(t, kind="plain")]
        return _ex

    def way(self, text: str) -> str:
        """What a sentence asks more of; "" when it is about something screen time cannot show."""
        try:
            v, ex = normalize(self.client.embed([text], kind="plain")[0]), self._examples()
        except Exception:
            return ""
        s = {k: max(dot(v, x) for x in ex[k]) for k in WAY}
        best = max(s, key=s.get)
        return best if s[best] >= 0.62 else ""

    def add(self, text: str, source: str = "written by you", said: str = "") -> dict:
        text = " ".join(str(text or "").split())[:240]
        if len(text) < 4:
            raise ValueError("write a sentence")
        with _lock:
            d = self.load()
            if any(b["text"].lower() == text.lower() and b["state"] != "gone" for b in d["beliefs"]):
                raise ValueError("that is already there")
            b = {"id": uuid.uuid4().hex[:8], "text": text, "since": _today(), "said": said or _today(), "source": source[:60], "state": "on", "toward": self.way(text), "before": [], "shown": 0}
            d["beliefs"].append(b)
            self._save(d)
        return b

    def change(self, bid: str, text: Optional[str] = None, state: Optional[str] = None, toward: Optional[str] = None) -> dict:
        with _lock:
            d = self.load()
            b = next((x for x in d["beliefs"] if x["id"] == bid), None)
            if not b:
                raise ValueError("that sentence is gone")
            if text is not None and " ".join(text.split()) and " ".join(text.split()) != b["text"]:
                b["before"].append({"text": b["text"], "until": _today()})
                b["text"] = " ".join(text.split())[:240]
            if state in ("on", "rest", "gone"):
                b["state"] = state
            if toward in TOWARD:
                b["toward"] = toward
            self._save(d)
        return b

    def shown(self, bid: str) -> None:
        with _lock:
            d = self.load()
            for b in d["beliefs"]:
                if b["id"] == bid:
                    b["shown"] = time.time()
            self._save(d)

    # ------------------------------------------------------------ found
    @staticmethod
    def key(text: str) -> str:
        return hashlib.sha256(re.sub(r"\W+", "", text.lower()).encode()).hexdigest()[:16]

    def found(self, texts: List[tuple], clean=lambda t: True, n: int = 3) -> List[dict]:
        """texts: (words, day, where). Sentences that sound like a conviction, said more than once first."""
        d = self.load()
        no, seen = set(d["no"]) | {self.key(b["text"]) for b in d["beliefs"]}, {}
        for words, day, where in texts:
            for s in sentences(words):
                k = self.key(s)
                if k not in no and k not in seen and clean(s):
                    seen[k] = {"key": k, "text": s, "day": day, "where": where}
        rows = list(seen.values())[-60:]
        if not rows:
            return []
        try:
            ex = self._examples()
            vs = [normalize(v) for i in range(0, len(rows), 12) for v in self.client.embed([r["text"] for r in rows[i:i + 12]], kind="plain")]
            kept = [normalize(v) for v in self.client.embed([b["text"] for b in d["beliefs"]], kind="plain")] if d["beliefs"] else []
        except Exception:
            return []
        out = []
        for r, v in zip(rows, vs):
            own, task = max(dot(v, x) for x in ex["own"]), max(dot(v, x) for x in ex["task"])
            if own <= task or any(dot(v, k) >= 0.85 for k in kept):
                continue
            twin = next((o for o in out if dot(o["v"], v) >= 0.80), None)
            if twin:
                twin["times"] += 1
                continue
            out.append({**r, "v": v, "score": own - task, "times": 1})
        out.sort(key=lambda o: (-o["times"], -o["score"]))
        return [{k: o[k] for k in ("key", "text", "day", "where", "times")} for o in out[:n]]

    def refuse(self, key: str) -> None:
        with _lock:
            d = self.load()
            d["no"] = (d["no"] + [str(key)[:16]])[-500:]
            self._save(d)

    # ---------------------------------------------------------- compared
    @staticmethod
    def beside(b: dict, week: dict, before: Optional[dict]) -> dict:
        """The last 7 days beside the sentence: numbers, no verdict. before: the 7 days earlier, None when not recorded."""
        k = {MAKE: MAKE, JOIN: JOIN, "less": WATCH}.get(b["toward"], "")
        return {"what": k, "secs": week.get(k, 0), "before": before.get(k, 0) if before else None} if k else {"what": ""}
