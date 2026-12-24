"""The full record of the testing stage: what the operator typed or opened, word for word,
next to every step Dhriti took with it. Asked for on 2026-12-24: without the words a wrong
reading cannot be checked, only noticed.

One item = one search, AI question (with its answer), video or page. Its steps say what was
decided, by whom, from what and how sure. File <home>/record.sqlite3, page /record,
scripts/read_record.py prints it for a review.

- Switches: full_record, and record_private for private windows.
- Nothing here is ever sent anywhere, and it is not in the daily copy, so deleting deletes.
- Only search boxes, AI chats and what a page shows. Never other boxes, and only the name of
  mail, bank, payment, message and sign-in pages. Key-like strings and card numbers are cut out.
- What was blocked is kept (that is where the checks go wrong) but marked hidden: no page shows its words.
- Older than KEEP_DAYS goes by itself.
"""
from __future__ import annotations

import datetime as _dt
import json
import re
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import List, Optional
from urllib.parse import parse_qsl, urlencode, urlsplit

KEEP_DAYS = 30
TEXT, ANSWER, PAGE = 6000, 6000, 1500
SAME = 1800             # the same address again within half an hour is the same visit
_lock = threading.RLock()
_pruned: dict = {}
_SECRET = re.compile(r"\b(?:sk|gsk|pk|ghp|gho|xox[abp]|AKIA|AIza)[-_A-Za-z0-9]{12,}|(?<!\d)(?:\d[ -]?){13,19}(?!\d)|\beyJ[\w-]{10,}\.[\w-]+\.[\w-]+")
_PARAMS = {"q", "query", "search", "search_query", "v", "list", "k", "keyword", "udm", "tbm", "p"}
# only the name of these is kept, nothing of what they show
PERSONAL = re.compile(r"(^|\.)(accounts\.google\.com|mail\.|outlook\.|web\.whatsapp\.com|web\.telegram\.org|messages\.google\.com|paypal\.|paytm\.|phonepe\.|razorpay\.|digilocker\.|incometax\.)|bank|passport|uidai|login\.|signin\.|auth\.", re.I)
FIELDS = "id, at, private, surface, place, text, answer, title, url, page, secs, hidden, entry, verdict, said"


def cut(s, n: int) -> str:
    s = re.sub(r"[ \t\r\f\v\u00a0]+", " ", str(s or ""))
    return _SECRET.sub("[left out]", re.sub(r"\s*\n\s*", "\n", s).strip())[:n]


def address(url: str) -> str:
    """An address without what may sign someone in: of the part after ? only what was searched."""
    try:
        u = urlsplit(str(url or "")[:4000])
    except ValueError:
        return ""
    if u.scheme not in ("http", "https"):
        return ""
    if PERSONAL.search(u.hostname or ""):
        return f"{u.scheme}://{u.hostname}/"
    q = urlencode([(k, v[:300]) for k, v in parse_qsl(u.query) if k in _PARAMS])
    return cut(f"{u.scheme}://{u.hostname}{u.path}" + (f"?{q}" if q else ""), 700)


def wanted(levels: Optional[dict], private: bool) -> bool:
    lv = levels or {}
    return lv.get("full_record", "on") == "on" and (not private or lv.get("record_private", "on") == "on")


class Record:
    def __init__(self, home, now=time.time):
        self.home, self.now = Path(home), now
        self.path = self.home / "record.sqlite3"

    def run(self, sql: str, args=()) -> List[dict]:
        with _lock:
            c = sqlite3.connect(self.path, timeout=10)
            try:
                c.row_factory = sqlite3.Row
                c.execute("PRAGMA secure_delete=ON")
                c.execute("CREATE TABLE IF NOT EXISTS item (id TEXT PRIMARY KEY, at REAL, private INTEGER, surface TEXT, place TEXT, text TEXT, answer TEXT, title TEXT, url TEXT,"
                          " page TEXT, secs REAL, hidden INTEGER, entry TEXT, verdict TEXT, said TEXT)")
                c.execute("CREATE TABLE IF NOT EXISTS step (item TEXT, at REAL, what TEXT, by TEXT, said TEXT, saw TEXT, score REAL)")
                c.execute("CREATE INDEX IF NOT EXISTS item_at ON item (at)")
                c.execute("CREATE INDEX IF NOT EXISTS item_entry ON item (entry)")
                c.execute("CREATE INDEX IF NOT EXISTS step_item ON step (item)")
                day = int(self.now() // 86400)
                if _pruned.get(str(self.path)) != day:
                    _pruned[str(self.path)] = day
                    old = self.now() - KEEP_DAYS * 86400
                    c.execute("DELETE FROM step WHERE item IN (SELECT id FROM item WHERE at<?)", (old,))
                    c.execute("DELETE FROM item WHERE at<?", (old,))
                rows = [dict(r) for r in c.execute(sql, args).fetchall()]
                c.commit()
                return rows
            finally:
                c.close()

    # ------------------------------------------------------------ writing
    def _find(self, private: bool, text: str = "", url: str = "") -> Optional[dict]:
        """The item this belongs to: the checks, the trail and the page report the same search separately."""
        got = []
        if text:
            got = self.run(f"SELECT {FIELDS} FROM item WHERE private=? AND text=? AND at>? ORDER BY at DESC LIMIT 1", (int(private), text, self.now() - 600))
        if not got and url:
            got = self.run(f"SELECT {FIELDS} FROM item WHERE private=? AND url=? AND at>? ORDER BY at DESC LIMIT 1", (int(private), url, self.now() - SAME))
        return got[0] if got else None

    def item(self, text: str, surface: str, place: str = "", private: bool = False, url: str = "", entry: str = "", title: str = "", hidden: bool = False) -> str:
        text, url = cut(text, TEXT), address(url)
        with _lock:
            if entry:
                same = self.run("SELECT id FROM item WHERE entry=?", (entry,))      # the same page reloaded
                if same:
                    return same[0]["id"]
            was = self._find(private, text, url if surface in ("page", "youtube") else "")
            if was and not (entry and was["entry"]):        # the same words twice in a chat are two messages
                self.run("UPDATE item SET text=?, surface=?, place=?, url=?, entry=?, title=?, hidden=? WHERE id=?",
                         (text or was["text"], surface if surface != "page" else was["surface"], place or was["place"], url or was["url"], entry or was["entry"],
                          cut(title, 300) or was["title"], int(hidden or was["hidden"]), was["id"]))
                return was["id"]
            iid = uuid.uuid4().hex[:12]
            self.run(f"INSERT INTO item ({FIELDS}) VALUES ({','.join('?' * 15)})",
                     (iid, self.now(), int(private), surface, place, text, "", cut(title, 300), url, "", 0, int(hidden), entry, "", ""))
            return iid

    def step(self, item: str, what: str, by: str, said: str, saw: str = "", score=None) -> None:
        """what: subject | kind | led here | goal | sentence | guess | block. by: laptop | groq | browser | list | you | ..."""
        if item:
            self.run("INSERT INTO step VALUES (?,?,?,?,?,?,?)", (item, self.now(), what, by, cut(said, 600), cut(saw, 1500), None if score is None else round(float(score), 3)))

    def of(self, entry: str) -> str:
        r = self.run("SELECT id FROM item WHERE entry=?", (entry,)) if entry else []
        return r[0]["id"] if r else ""

    def answer(self, entry: str, text: str) -> None:
        if text and entry:
            self.run("UPDATE item SET answer=? WHERE entry=?", (cut(text, ANSWER), entry))

    def seen(self, d: dict, private: bool, listed=lambda t, host: False) -> str:
        """A page that stood in front for a while (extension/record_page.js), or more seconds on it."""
        secs = max(0.0, min(600.0, float(d.get("secs") or 0)))
        with _lock:
            if d.get("wall"):           # a block that was shown; one the checks reported already is the same item
                url = address(d.get("url", ""))
                was = self._find(private, "", url)
                iid = was["id"] if was and was["hidden"] else self.item("", "page", str(d.get("label", ""))[:200], private, url, hidden=True)
                if not (was and was["hidden"]):
                    self.step(iid, "block", "list" if "list" in str(d["wall"]) else "laptop", f"blocked: {d['wall']}")
                return iid
            if isinstance(d.get("chat"), list):         # an older chat that was opened: what stands on the page, each exchange once
                n = 0
                for x in d["chat"][-60:]:
                    q = cut(x.get("q"), TEXT) if isinstance(x, dict) else ""
                    if len(q) < 2 or self.run("SELECT id FROM item WHERE private=? AND surface='chat' AND text=?", (int(private), q)):
                        continue
                    n += 1
                    self.run(f"INSERT INTO item ({FIELDS}) VALUES ({','.join('?' * 15)})",
                             (uuid.uuid4().hex[:12], self.now() + n / 1000, int(private), "chat", f"{str(d.get('place', ''))[:40]}, already in the chat", q, cut(x.get("a"), ANSWER), "", address(d.get("url", "")), "", 0,
                              int(bool(listed(q, ""))), "", "", ""))
                return str(n)
            if d.get("said"):           # a question in an AI chat, later the same with its answer
                iid = self.item(str(d["said"]), "chat", str(d.get("place", ""))[:60], private, str(d.get("url", "")), hidden=listed(str(d["said"]), ""))
                if d.get("answer"):
                    self.run("UPDATE item SET answer=? WHERE id=?", (cut(d["answer"], ANSWER), iid))
                return iid
            if d.get("id"):
                old = self.run("SELECT id FROM item WHERE id=?", (str(d["id"])[:20],))
                if old:
                    self.run("UPDATE item SET secs=secs+? WHERE id=?", (secs, old[0]["id"]))
                    if d.get("answer"):
                        self.run("UPDATE item SET answer=? WHERE id=?", (cut(d["answer"], ANSWER), old[0]["id"]))
                    return old[0]["id"]
                return ""
            url = address(d.get("url", ""))
            if not url:
                return ""
            host = (urlsplit(url).hostname or "").replace("www.", "", 1)
            own = bool(d.get("personal")) or bool(PERSONAL.search(host))
            title, page, q = ("", "", "") if own else (cut(d.get("title"), 300), cut(d.get("page"), PAGE), cut(d.get("q"), TEXT))
            if own:
                url = f"https://{host}/"
            hidden = not own and listed(" ".join((q, title, page)), host)
            was = self._find(private, q, url)
            iid = was["id"] if was else self.item(q, "site search" if q else "page", host, private, url)
            self.run("UPDATE item SET title=?, page=?, secs=secs+?, hidden=MAX(hidden,?), answer=CASE WHEN ?<>'' THEN ? ELSE answer END, url=? WHERE id=?",
                     (title or ("(a personal page, not read)" if own else ""), page, secs, int(hidden), "" if own else cut(d.get("answer"), ANSWER), cut(d.get("answer"), ANSWER), url, iid))
            return iid

    def checked(self, text: str, res: dict, private: bool, engine: str = "", url: str = "") -> None:
        """What the block check said about a search or a page."""
        page, bad = engine == "page", res.get("verdict") == "block"
        if engine == "google-ai-answer" and not bad:
            return
        iid = self.item("" if page or engine == "google-ai-answer" else text, "page" if page or engine == "google-ai-answer" else "search",
                        "" if page else {"google-ai-prompt": "Google AI"}.get(engine, f"{engine.capitalize()} search" if engine else ""), private, url, hidden=bad)
        if page and bad:
            self.run("UPDATE item SET page=? WHERE id=?", (cut(text, PAGE), iid))
        why = str(res.get("reason") or "")
        self.step(iid, "block", "list" if "your block list" in why else "groq" if "online" in why else "laptop", ("blocked: " if bad else "let through: ") + (why or "nothing found"), "", res.get("adult_margin"))

    # ------------------------------------------------------------ reading
    def day(self, day: str = "", private: Optional[bool] = None) -> List[dict]:
        d = _dt.date.fromisoformat(day) if day else _dt.date.fromtimestamp(self.now())
        a = _dt.datetime.combine(d, _dt.time()).timestamp()
        b = _dt.datetime.combine(d + _dt.timedelta(days=1), _dt.time()).timestamp()
        rows = self.run(f"SELECT {FIELDS} FROM item WHERE at>=? AND at<?" + ("" if private is None else f" AND private={int(private)}") + " ORDER BY at", (a, b))
        steps: dict = {}
        for s in self.run("SELECT s.* FROM step s JOIN item i ON i.id=s.item WHERE i.at>=? AND i.at<? ORDER BY s.at, s.rowid", (a, b)):
            steps.setdefault(s.pop("item"), []).append(s)
        return [{**r, "steps": steps.get(r["id"], [])} for r in rows]

    def days(self) -> List[str]:
        return sorted({_dt.date.fromtimestamp(r["at"]).isoformat() for r in self.run("SELECT at FROM item")})

    def say(self, iid: str, verdict: str, said: str = "") -> None:
        if verdict not in ("right", "wrong", ""):
            raise ValueError("right or wrong")
        if not self.run("SELECT id FROM item WHERE id=?", (iid,)):
            raise ValueError("that line is gone")
        self.run("UPDATE item SET verdict=?, said=? WHERE id=?", (verdict, cut(said, 500), iid))

    def forget(self, iid: str = "", private: bool = False, all_: bool = False) -> int:
        where, args = ("1=1", ()) if all_ else ("private=1", ()) if private else ("id=?", (iid,))
        n = self.run(f"SELECT COUNT(*) AS n FROM item WHERE {where}", args)[0]["n"]
        self.run(f"DELETE FROM step WHERE item IN (SELECT id FROM item WHERE {where})", args)
        self.run(f"DELETE FROM item WHERE {where}", args)
        return n

    def score(self) -> dict:
        r = {x["verdict"]: x["n"] for x in self.run("SELECT verdict, COUNT(*) AS n FROM item WHERE verdict<>'' GROUP BY verdict")}
        return {"right": r.get("right", 0), "wrong": r.get("wrong", 0)}


# ---------------------------------------------------------------- the trail's steps
KIND = {"try": "doing", "read": "reading up", "know": "wanting to know"}
STEP = {"start": "a new start", "same": "the same subject as before", "close": "close to what came before", "jump": "a jump away", "unclear": "not clear how far from before", "back": "a return"}


def trail_steps(rec: Record, iid: str, e: dict, live: dict, topics, names, before: Optional[dict], parent: Optional[dict]) -> None:
    """How a trail entry was read on this laptop. topics/names: the 84 fixed subjects; live["vec"]: this text."""
    from .semantic import dot
    from .trail import NAME_FROM, name
    near = sorted(((dot(live["vec"], t), n) for t, n in zip(topics, names)), reverse=True)[:3] if live.get("vec") and topics else []
    rec.step(iid, "subject", "laptop", e["topic"], "closest of 84 fixed subjects: " + ", ".join(f"{n} {s * 100:.0f}" for s, n in near) + f" (below {NAME_FROM * 100:.0f} it is a guess)" if near else "", near[0][0] if near else None)
    if e["kind"]:
        rec.step(iid, "kind", "laptop", KIND.get(e["kind"].rstrip("!"), e["kind"]))
    rec.step(iid, "led here", "browser" if e["sure"] == "fact" else "laptop",
             f"from \"{name(parent)}\": {e['link']}" if parent else "nothing before it fits", f"compared with the one before, \"{name(before)}\": {STEP.get(e['step'], e['step'])}" if before else "nothing before it")
