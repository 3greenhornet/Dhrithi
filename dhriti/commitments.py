"""What is coming, and what it asks of the person before it arrives.

A commitment is one larger matter — "the technical interview on Friday" — not six reminders.
It has a day, and under it the areas that want preparing (the job description's own subjects:
SQL, core Java, aptitude, the projects), each with the words that count as working on it.
What it never does:

- It never invents one. `found` reads the person's own words and proposes; only `keep`
  makes it promised, and only promised ones are ever spoken about.
- Time is not accomplishment, and not every hour counts: a step belongs to an area only
  when its words meet that area's own subjects with some depth — the job description's
  Java, not any Java. An area is done only by the person's own word (`done`), never by
  minutes crossing a line.
- It asks once a day at most, and says nothing at all while the day left is roomy
  (urgency: one area a day is the quiet plan behind the words).

Plain counting, no request: days left, areas open, how often "later" was the answer.
The wordings themselves live in the butler (butler.py), which chooses the manner.
"""
from __future__ import annotations

import datetime as _dt
import json
import re
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Tuple

AUTHORITY = ("promised", "considered", "suggested")   # kept by the person | tentatively theirs | only Dhriti's proposal
IMPORTANCE = ("high", "normal")
ASK_FILE = "commitments.json"

# what a coming obligation sounds like in the person's own words (laptop only, and only a proposal)
COMING = re.compile(r"\b(interview|exam(ination)?|test|viva|submission|deadline|appointment|wedding|flight|trip"
                   r"|results? (are |come )?out|callback)\b", re.I)
# a coming matter already spoken of as over, either order: "was my interview" | "my test was on friday"
PAST_DONE = re.compile(r"\b(was|had|gave|took|attended|passed|wrote)\s+(my|the|an|his|her|their|our)?\s*"
                       r"(interview|exam(ination)?|test|viva|submission|appointment)\b"
                       r"|\b(interview|exam(ination)?|test|viva|submission|appointment)\s+"
                       r"(was|were|had been|got (over|done|held|cancelled|canceled|rescheduled|postponed)|is (over|done|cancelled|canceled|rescheduled|postponed))\b", re.I)
DAY_WORDS = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6}
ISO_DAY = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
IN_DAYS = re.compile(r"\bin\s+(\d{1,2})\s+(day|days|week|weeks)\b")
IN_WORD_DAYS = re.compile(r"\bin\s+(a|an|one|two|three|four|five|six|seven|eight|nine|ten)\s+(day|days|week|weeks)\b")
NUMBER_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
NUM_DAY = re.compile(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?\b")
DAY_MONTH = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", re.I)
MONTH_DAY = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b", re.I)
MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")

_lock = __import__("threading").RLock()


def _iso(d: _dt.date) -> str:
    return d.isoformat()


def _day_from(text: str, today: str) -> Optional[str]:
    """A day the person's own sentence names: uses dateparser (BSD-3, languages=['en'], ~1.9 ms/call)
    as the primary parser; falls back to lightweight regexes only if dateparser is unavailable."""
    s, t = " ".join(str(text or "").lower().split()), _dt.date.fromisoformat(today)
    if re.search(r"\b(day after tomorrow)\b", s):
        return _iso(t + _dt.timedelta(days=2))
    try:
        from dateparser.search import search_dates
        hits = search_dates(
            s,
            languages=["en"],
            settings={
                "RELATIVE_BASE": _dt.datetime(t.year, t.month, t.day),
                "PREFER_DATES_FROM": "future",
                "DATE_ORDER": "DMY",
                "STRICT_PARSING": False,
            },
        )
        if hits:
            return _iso(hits[0][1].date())
    except Exception:
        pass
    if re.search(r"\btomorrow\b", s):
        return _iso(t + _dt.timedelta(days=1))
    if re.search(r"\btoday\b", s):
        return _iso(t)
    m = IN_DAYS.search(s)
    if m:
        n, unit = int(m.group(1)), m.group(2)
        return _iso(t + _dt.timedelta(days=n * (7 if unit.startswith("week") else 1)))
    m = IN_WORD_DAYS.search(s)
    if m:
        n, unit = NUMBER_WORDS[m.group(1)], m.group(2)
        return _iso(t + _dt.timedelta(days=n * (7 if unit.startswith("week") else 1)))
    if re.search(r"\bnext week\b", s):
        return _iso(t + _dt.timedelta(days=7))
    m = ISO_DAY.search(s)
    if m:
        try:
            return _iso(_dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))))
        except ValueError:
            return None
    m = NUM_DAY.search(s)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), m.group(3)
        yy = int(y) if len(y or "") > 2 else (2000 + int(y) if y else None)
        if yy is None:
            yy = t.year + (1 if (mo, d) < (t.month, t.day) else 0)
        try:
            return _iso(_dt.date(yy, mo, d))
        except ValueError:
            return None
    m = DAY_MONTH.search(s)
    if m:
        mo = MONTHS.index(m.group(2).lower()[:3]) + 1
        try:
            return _iso(_dt.date(t.year if (mo, int(m.group(1))) >= (t.month, t.day) else t.year + 1, mo, int(m.group(1))))
        except ValueError:
            return None
    m = MONTH_DAY.search(s)
    if m:
        mo = MONTHS.index(m.group(1).lower()[:3]) + 1
        try:
            return _iso(_dt.date(t.year if (mo, int(m.group(2))) >= (t.month, t.day) else t.year + 1, mo, int(m.group(2))))
        except ValueError:
            return None
    for w, n in DAY_WORDS.items():
        if re.search(rf"\b{w}\b", s):
            return _iso(t + _dt.timedelta(days=(n - t.weekday()) % 7 or 7))
    return None


class Commitments:
    def __init__(self, home, today=None):
        self.home, self.today_fn = Path(home), today or (lambda: _iso(_dt.date.today()))
        self.file = self.home / ASK_FILE

    # ------------------------------------------------------------ the store
    def load(self) -> dict:
        try:
            d = json.loads(self.file.read_text(encoding="utf-8"))
            d = d if isinstance(d, dict) and isinstance(d.get("commitments"), list) else {"commitments": []}
        except (OSError, ValueError):
            d = {"commitments": []}
        # a card written before an area knew "chosen" is not refused — it is simply filled in
        for c in d["commitments"]:
            c.setdefault("chosen", {})
            c.setdefault("asked", {})
            for r in c.get("requirements") or []:
                r.setdefault("chosen", {})
                r.setdefault("later_on", [])
                r.setdefault("minutes", {})
                r.setdefault("done_on", None)
                r.setdefault("topics", [])
        return d

    def _save(self, d: dict) -> None:
        self.home.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.file)

    def _find(self, d: dict, cid: str) -> Optional[dict]:
        return next((c for c in d["commitments"] if c["id"] == cid), None)

    # ------------------------------------------------------------ the person's word
    def add(self, title: str, day: str, requirements: List[Tuple[str, List[str], str]] = (),
            source: str = "written by you", authority: str = "promised") -> dict:
        """title, day, and the areas under it: (label, the words that count as working on it, importance)."""
        title, day = " ".join(str(title or "").split())[:120], str(day or "").strip()
        if len(title) < 4:
            raise ValueError("say what is coming, in your own words")
        try:
            _dt.date.fromisoformat(day)
        except ValueError:
            raise ValueError("which day does it come")
        if authority not in AUTHORITY:
            raise ValueError("promised, considered or suggested — nothing else is a commitment")
        with _lock:
            d = self.load()
            if any(c["title"].lower() == title.lower() and c["state"] == "open" for c in d["commitments"]):
                raise ValueError("that one is already on the list")
            c = {"id": uuid.uuid4().hex[:8], "title": title, "day": day, "authority": authority,
                 "source": str(source)[:120], "made_on": self.today_fn(), "state": "open", "note": "",
                 "requirements": [{"id": uuid.uuid4().hex[:6], "label": " ".join(str(l or "").split())[:80],
                                   "topics": [str(t).lower()[:40] for t in (tops or [])][:12],
                                   "importance": i if i in IMPORTANCE else "normal",
                                   "minutes": {}, "done_on": None, "later_on": [], "chosen": {}}
                                  for l, tops, i in requirements if l],
                 "chosen": {}, "asked": {}}
            d["commitments"].append(c)
            self._save(d)
        return c

    def keep(self, cid: str) -> dict:
        """The person's yes: a proposal becomes promised. Nothing else gives Dhriti the right to speak of it.
        A lifted one is gone for good — it is never kept again."""
        with _lock:
            d = self.load()
            c = self._find(d, cid)
            if not c or c["state"] != "open":
                raise ValueError("that one is gone")
            c["authority"], c["made_on"] = "promised", self.today_fn()
            self._save(d)
        return c

    def lift(self, cid: str, note: str = "") -> dict:
        """Off the list: done, cancelled by the person, or it passed. Off means off — lifting twice
        is refused, keeping a lifted one is refused; the observations stay on the card."""
        with _lock:
            d = self.load()
            c = self._find(d, cid)
            if not c or c["state"] != "open":
                raise ValueError("that one is gone")
            c["state"], c["note"] = "lifted", str(note)[:200]
            self._save(d)
        return c

    def open_(self, today: Optional[str] = None) -> List[dict]:
        today = today or self.today_fn()
        return [c for c in self.load()["commitments"] if c["state"] == "open" and c["day"] >= today]

    # ------------------------------------------------------------ counting, no judgement
    def urgency(self, c: dict, today: Optional[str] = None) -> dict:
        """Days left, areas open, and how near it is: one area a day is the quiet plan behind the words."""
        today = today or self.today_fn()
        days = (_dt.date.fromisoformat(c["day"]) - _dt.date.fromisoformat(today)).days
        out = [r for r in c["requirements"] if not r["done_on"]]
        if days < 0 or not out:
            level = "passed" if days < 0 else "calm"
        elif days <= 1:
            level = "critical"
        elif days <= len(out):
            level = "serious"
        elif days <= 3 * len(out) or days <= 7:
            level = "attentive"
        else:
            level = "quiet"
        return {"days": days, "outstanding": out, "level": level}

    def record(self, cid: str, rid: str, minutes: float, today: Optional[str] = None) -> Optional[dict]:
        """Time on an area counts only when the words match what the area is about — the job description's
        own subjects, not any Java. And it is time, never accomplishment: done is the person's word."""
        today = today or self.today_fn()
        with _lock:
            d = self.load()
            c, r = self._find(d, cid), None
            if c:
                r = next((x for x in c["requirements"] if x["id"] == rid), None)
            if not r:
                raise ValueError("no such area")
            r["minutes"][today] = round(r["minutes"].get(today, 0) + max(0.0, float(minutes)), 2)
            self._save(d)
        return r

    def counted(self, cid: str, words: str, minutes: float, today: Optional[str] = None) -> List[str]:
        """Which areas a step belongs to, by its own words. Only those minutes are kept; nothing is marked done.
        A lone word among many subjects is not the subject — "java memes" is not core java revision;
        two of the area's own words are, or the one word the area was named by when it has only that one."""
        today = today or self.today_fn()
        s = " ".join(str(words or "").lower().split())
        out = []
        for c in self.open_(today):
            for r in c["requirements"]:
                met = [t for t in r["topics"] if t and re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", s)]
                if met and (len(met) >= 2 or len(r["topics"]) == 1):
                    self.record(c["id"], r["id"], minutes, today)
                    out.append(r["label"])
        return out

    def done(self, cid: str, rid: str, today: Optional[str] = None) -> dict:
        today = today or self.today_fn()
        with _lock:
            d = self.load()
            c = self._find(d, cid)
            r = next((x for x in c["requirements"] if x["id"] == rid), None) if c else None
            if not r:
                raise ValueError("no such area")
            r["done_on"] = today
            self._save(d)
        return c

    # ------------------------------------------------------------ today's proposal
    def propose(self, cid: str, today: Optional[str] = None, at_most: int = 2) -> dict:
        """One or two areas for today, not the whole list: the most important first, then the one that has
        heard 'later' the longest. The rest are named as kept for tomorrow, not dropped."""
        today = today or self.today_fn()
        with _lock:
            d = self.load()
            c = self._find(d, cid)
            if not c or c["state"] != "open":
                return {"commitment": (c or {}).get("title", ""), "pick": [], "kept_for_tomorrow": []}
            out = [r for r in c["requirements"] if not r["done_on"]]
            out.sort(key=lambda r: (r["importance"] != "high", -len(r["later_on"])))
            pick = [r["label"] for r in out[:at_most]]
            keep = [r["label"] for r in out[at_most:]]
            c["asked"][today] = "proposed"
            self._save(d)
        return {"commitment": c["title"], "pick": pick, "kept_for_tomorrow": keep}

    def answer(self, cid: str, labels: List[str], today: Optional[str] = None) -> dict:
        """The person's answer to today's proposal: chosen ones become today's commitment, and every
        outstanding area that stands below a chosen one in the person's own order hears one more day
        of later — that count, not a feeling, is what firms the butler's word. The areas standing
        above the choice are not postponed by it; they still stand ahead."""
        today = today or self.today_fn()
        with _lock:
            d = self.load()
            c = self._find(d, cid)
            if not c:
                raise ValueError("that one is gone")
            said = {str(l).strip().lower() for l in labels if str(l).strip()}
            reqs = c["requirements"]
            chosen_at = [i for i, r in enumerate(reqs)
                         if r["label"].lower() in said and not r["done_on"]]
            for i, r in enumerate(reqs):
                if r["done_on"]:
                    continue
                if i in chosen_at:
                    r["chosen"][today] = True
                elif any(j < i for j in chosen_at):     # a chosen area stood above it: it slid one more day
                    r["later_on"] = sorted({*r["later_on"], today})
            self._save(d)
        return c

    # ------------------------------------------------------------ the day's notice (a draft, not a message)
    def notice(self, today: Optional[str] = None, at: Optional[str] = None) -> List[dict]:
        """What deserves a word today, as facts for the butler to word. Asked once a day at most; quiet
        while the days are roomy; never a word about a mere proposal or a considered one."""
        today = today or self.today_fn()
        out = []
        for c in self.open_(today):
            u = self.urgency(c, today)
            if u["level"] in ("quiet", "calm", "passed") or c["authority"] != "promised":
                continue
            if c["asked"].get(today):
                continue
            out.append({"id": c["id"], "title": c["title"], "day": c["day"], "days": u["days"], "level": u["level"],
                        "outstanding": [r["label"] for r in u["outstanding"]],
                        "high": [r["label"] for r in u["outstanding"] if r["importance"] == "high"],
                        "later": max((len(r["later_on"]) for r in u["outstanding"]), default=0)})
        out.sort(key=lambda n: (-{"critical": 3, "serious": 2, "attentive": 1}.get(n["level"], 0), -n["later"]))
        with _lock:
            d = self.load()
            for n in out:
                c = self._find(d, n["id"])
                if c:
                    c["asked"][today] = "noticed"
            self._save(d)
        return out

    # ------------------------------------------------------------ proposals from the person's own words
    def found(self, texts: List[Tuple[str, str, str]], today: Optional[str] = None) -> List[dict]:
        """texts: (the person's words, the day they were said, where). A coming matter is only proposed,
        never kept: the sentence must name it and the day, and must not speak of it as already over.
        The areas are never invented — the person fills them."""
        today = today or self.today_fn()
        seen, out = set(), []
        for words, day, where in texts:
            s = " ".join(str(words or "").split())
            if not COMING.search(s) or PAST_DONE.search(s):
                continue
            d = _day_from(s, today)
            if not d or d <= today:
                continue
            key = (COMING.search(s).group(0).lower(), d)
            if key in seen:
                continue
            seen.add(key)
            m = COMING.search(s)
            label = s[max(0, m.start() - 60):m.end() + 60].strip(" .,;")
            if len(label) < 4:
                continue
            out.append({"what": m.group(0).lower(), "day": d, "the sentence": label[:160],
                        "said": day, "where": str(where)[:80]})
        return out

    def report(self, cid: str, today: Optional[str] = None) -> dict:
        """The whole matter on one card: the day, the areas, their hours, their laters, today's chosen."""
        today = today or self.today_fn()
        c = self._find(self.load(), cid)
        if not c:
            raise ValueError("that one is gone")
        u = self.urgency(c, today)
        return {"id": c["id"], "title": c["title"], "day": c["day"], "days": u["days"], "level": u["level"],
                "authority": c["authority"], "source": c["source"],
                "areas": [{"id": r["id"], "label": r["label"], "importance": r["importance"],
                           "minutes": round(sum(r["minutes"].values()), 1),
                           "days_on": len(r["minutes"]), "done": r["done_on"], "later": len(r["later_on"]),
                           "chosen_today": bool(r["chosen"].get(today))} for r in c["requirements"]],
                "asked_days": sorted(c["asked"])[-10:]}
