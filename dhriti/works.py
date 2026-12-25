"""What Dhriti is doing, so that it can be seen: the page /now, the mark on every page and the popup read from here.

Every job that runs by itself tells here when it starts, what came of it and why it failed. Numbers only, never words of what
was read: those are taken from the record when the page asks (now()), hidden where they are hidden there.
A job never fails silently: job() keeps the reason, says it in plain words and lets the loop go on.
"""
from __future__ import annotations

import datetime as _dt
import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Dict, List

KEEP, SAVE = 200, 20            # notes of today; seconds between two writes to the disk
# id: name, what it does, seconds between two runs (0 = when something happens), the switches it needs (all of them)
JOBS: Dict[str, tuple] = {
    "browser": ("The browser", "tells Dhriti what you search, ask, open and click", 60, ()),
    "daemon": ("Dhriti itself", "keeps all the parts going", 60, ()),
    "record": ("The record", "keeps it as it is, on this laptop", 0, ("full_record",)),
    "screen": ("Screen time", "looks which window is in front", 5, ("screen_time",)),
    "model": ("The model on this laptop", "compares meanings", 0, ()),
    "ideas": ("Where words came from", "looks whether you had seen a word before you typed it", 120, ("full_record",)),
    "observer": ("The observer", "works out what led to what", 120, ("full_record", "observer")),
    "chats": ("Your AI chats", "puts questions and answers together", 120, ("full_record", "chat_record")),
    "sentence": ("The sentence about a line", "asks Groq what a line of thought seems to be about", 600, ("full_record", "observer", "trail_links")),
    "pieces": ("What belongs together", "sorts searches, chats and pages into what you were on", 0, ("full_record", "observer")),
    "links": ("What led to what", "asks Groq which step came from which", 0, ("trail_links",)),
    "history": ("Browser history", "looks for searches that were missed", 600, ("full_record", "record_history")),
    "pictures": ("Pictures", "checks pictures on pages", 0, ("image_blur",)),
    "library": ("Your saved videos", "brings in what you saved on YouTube, when you press the button", 0, ()),
    "sorting": ("Sorting your videos", "reads what YouTube says about each saved video and finds its shelf", 600, ("library_sort",)),
    "fresh": ("New every day", "fetches a painting, a poem and a sentence", 86400, ("daily_new",)),
    "check": ("Self-check", "tests Dhriti's own parts once a day", 86400, ("self_check",)),
    "copy": ("Daily copy", "copies your data to a second file, seven days kept", 86400, ()),
}
_lock = threading.RLock()
_state: Dict[str, dict] = {}


def _mind(home) -> dict:
    p = Path(home) / "works.json"
    if str(p) not in _state:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            d = {}
        d = d if isinstance(d, dict) else {}
        _state[str(p)] = {"jobs": d.get("jobs") if isinstance(d.get("jobs"), dict) else {}, "notes": d.get("notes") if isinstance(d.get("notes"), list) else [], "saved": 0.0, "since": time.time()}
        for j in _state[str(p)]["jobs"].values():
            j["busy"] = False               # it was cut off by a restart
    return _state[str(p)]


def _save(home, m: dict, now: float) -> None:
    if now - m["saved"] < SAVE:
        return
    m["saved"], p = now, Path(home) / "works.json"
    try:
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps({"jobs": m["jobs"], "notes": m["notes"][-KEEP:]}), encoding="utf-8")
        tmp.replace(p)
    except OSError:
        pass                                # seen again in twenty seconds


def plain(e: BaseException) -> str:
    """Why something failed, for somebody who does not read code."""
    n, code = type(e).__name__, getattr(e, "code", "")
    if n == "SidecarUnavailable":
        return "the model on this laptop did not answer"
    if n == "Busy":
        return "Groq's limit is reached for now"
    if code or n in ("URLError", "HTTPError"):
        return f"the internet service did not answer properly{f' ({code})' if code else ''}"
    if n in ("OperationalError", "DatabaseError"):
        return "its data file was busy or could not be read"
    if isinstance(e, OSError):
        return "a file or a connection was not reachable"
    return f"an error in Dhriti itself ({n})"


def did(home, which: str, said: str = "", n: int = 1, failed: str = "", quiet: bool = False, now=time.time) -> None:
    """Something came of a job, or it failed. said: a few plain words, no content; "" = it ran and there was nothing to do. quiet: counted, no line of its own."""
    with _lock:
        m, t = _mind(home), now()
        j, day = m["jobs"].setdefault(which, {}), _dt.date.fromtimestamp(t).isoformat()
        if j.get("day") != day:
            j.update(day=day, n=0)
        j["at"] = t
        if failed:
            j.update(failed=failed, failed_at=t, row=j.get("row", 0) + 1)
        else:
            j.update(failed="", row=0)
        if said:
            j.update(n=j["n"] + n, said=said, said_at=t)
        last = m["notes"][-1] if m["notes"] else {}
        if (said and not quiet) or failed:
            if last.get("job") == which and last.get("failed") == bool(failed) and last.get("said") == (failed or said):
                last["at"] = t              # the same again: one line, not twenty
            else:
                m["notes"] = [*[x for x in m["notes"] if x["at"] > t - 86400][-KEEP:], {"at": t, "job": which, "said": failed or said, "failed": bool(failed)}]
        _save(home, m, t)


class job:
    """with job(home, "chats") as j: j.said = "2 chats taken over"   A failure is kept with its reason and does not end the loop."""

    def __init__(self, home, which: str):
        self.home, self.which, self.said, self.n = home, which, "", 1

    def __enter__(self):
        with _lock:
            _mind(self.home)["jobs"].setdefault(self.which, {}).update(busy=True, began=time.time())
        return self

    def __exit__(self, kind, e, tb):
        with _lock:
            _mind(self.home)["jobs"][self.which]["busy"] = False
        did(self.home, self.which, self.said, self.n, plain(e) if e else "")
        return isinstance(e, Exception)


def _jobs(home, lv: dict, paused: bool, t: float) -> List[dict]:
    from .tester import FEATURES
    names, m, out = {f["id"]: f["name"] for f in FEATURES}, _mind(home), []
    for i, (name, what, every, needs) in JOBS.items():
        j = m["jobs"].get(i, {})
        off = [names.get(f, f) for f in needs if lv.get(f, "off") == "off"]
        at, busy = j.get("at", 0), bool(j.get("busy")) and t - j.get("began", 0) < 900
        late = every and t - max(at, m["since"]) > (max(180, every * 3) if every < 3600 else every * 2)
        state = "off" if off else "busy" if busy else "trouble" if j.get("failed") and j.get("row", 0) >= 2 or late else "again" if j.get("failed") else "ready" if at else "first"
        today = j.get("day") == _dt.date.fromtimestamp(t).isoformat()
        out.append({"id": i, "name": name, "what": what, "state": state, "at": at, "every": every, "off": off, "switch": next((f for f in needs if lv.get(f, "off") == "off"), ""), "failed": j.get("failed", ""), "late": bool(late),
                    "said": j.get("said", "") if today else "", "said_at": j.get("said_at", 0), "n": j.get("n", 0) if today else 0})
    return out


def pulse(home) -> dict:
    """For the mark on every page: working, or what is wrong."""
    from .tester import TesterStore
    s = TesterStore(home).load()
    with _lock:
        jobs = _jobs(home, s["features"], s.get("master") == "paused", time.time())
    bad = [j for j in jobs if j["state"] == "trouble"]
    return {"busy": [j["name"] for j in jobs if j["state"] == "busy"], "trouble": [{"id": j["id"], "name": j["name"], "why": j["failed"] or "not heard of for a while"} for j in bad],
            "paused": s.get("master") == "paused", "at": max([j["at"] for j in jobs] or [0])}


def _count(db: Path, sql: str, since: float) -> int:
    if not db.exists():
        return 0
    try:
        c = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=5)
        try:
            return c.execute(sql, (since,)).fetchone()[0]
        finally:
            c.close()
    except sqlite3.Error:
        return 0                            # no such table yet


SHOW = 30
_VERB = {"search": "You searched", "chat": "You asked", "ask": "You asked", "video": "You opened the video", "page": "You read"}


def now(home, bad=lambda t: False) -> dict:
    """The page /now: the jobs, what they just did with what you just did, and the requests that are left online."""
    from .record import FIELDS, Record, blocked, marked
    from .tester import TesterStore
    from .trail_links import LEFT
    s, t = TesterStore(home).load(), time.time()
    lv = s["features"]
    with _lock:
        jobs, notes = _jobs(home, lv, False, t), list(_mind(home)["notes"])
    feed = [{"at": n["at"], "kind": "job", "job": JOBS.get(n["job"], (n["job"],))[0], "said": n["said"], "failed": n["failed"]} for n in notes if n["at"] > t - 43200][-SHOW:]
    if (Path(home) / "record.sqlite3").exists():
        r = Record(home)
        for x in r.run(f"SELECT {FIELDS} FROM item WHERE at>? ORDER BY at DESC LIMIT ?", (t - 43200, SHOW)):
            x["steps"] = r.run("SELECT at, what, by, said FROM step WHERE item=? ORDER BY at, rowid", (x["id"],))
            hide = bool(x["hidden"] or x["private"]) or bad(x["text"] or x["title"])      # a private window is only named: this page may stand open
            seen = {}
            for p in x["steps"]:
                if not hide and p["what"] != "block" and not bad(p["said"]):
                    seen[p["what"]] = {"what": p["what"], "by": p["by"], "said": p["said"]}     # the last word on it counts
            feed.append({"at": x["at"], "kind": "you", "verb": _VERB.get(x["surface"], "You opened"), "place": "" if hide else x["place"], "private": bool(x["private"]), "hidden": hide, "blocked": blocked(x), "marked": marked(x),
                         "text": "" if hide else (x["text"] or x["title"])[:160], "answer": bool(x["answer"]), "read": list(seen.values())})
    feed.sort(key=lambda x: -x["at"])
    today = _dt.datetime.combine(_dt.date.today(), _dt.time()).timestamp()
    count = lambda db, sql: _count(Path(home) / db, sql, today)
    sums = {"kept": count("record.sqlite3", "SELECT COUNT(*) FROM item WHERE at>?"), "linked": count("observer.sqlite3", "SELECT COUNT(*) FROM step WHERE at>? AND parent<>''"),
            "lines": count("observer.sqlite3", "SELECT COUNT(DISTINCT line) FROM step WHERE at>?"), "changed": count("observer.sqlite3", "SELECT COUNT(*) FROM was WHERE at>?"), "chats": count("chats.sqlite3", "SELECT COUNT(*) FROM conv WHERE last>?")}
    return {"ok": True, "now": t, "paused": s.get("master") == "paused", "testing": lv.get("mark_only") == "on", "recording": lv.get("full_record") == "on", "today": sums, "jobs": jobs, "feed": feed[:SHOW + 10],
            "groq": [{"left": a, "of": b, "at": at} for a, b, at in LEFT.values()]}
