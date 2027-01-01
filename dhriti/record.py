"""The full record of the testing stage: what the operator typed or opened, word for word,
next to every step Dhriti took with it. Asked for on 2026-12-24: without the words a wrong
reading cannot be checked, only noticed.

One item = one search, AI question (with its answer), video or page. Its steps say what was
decided, by whom, from what and how sure. File <home>/record.sqlite3, page /record,
scripts/read_record.py prints it for a review.

- Switches: full_record, and record_private for private windows.
- Nothing here is ever sent anywhere, and it is not in the daily copy, so deleting deletes.
- Table "typed" is the raw log (asked for on 2026-12-24: "every time i type something anywhere and send"): any box on any
  site, nothing judged, merged or skipped (extension/record_typed.js). It is what the readings are checked against,
  so nothing in Dhriti may write to it but typed(). Password, card and code boxes, sign-in, bank and payment pages are never read.
- Table "moves" is the way between pages, just as raw: what was clicked, how a page was opened, from where, tab switches,
  leaving the browser. Of mail and message sites the address's site only, no titles or link texts.
- The items: only search boxes, AI chats and what a page shows, and only the name of
  mail, bank, payment, message and sign-in pages. Key-like strings and card numbers are cut out.
- A Google AI chat is one item per message (seen(turns=...)): its address keeps the first question only.
- "hidden" is not "blocked": hidden words may have been on an opened page. blocked() tells which.
- What was blocked is kept (that is where the checks go wrong) but marked hidden: no page shows its words.
- Older than KEEP_DAYS goes by itself.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import re
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import List, Optional
from urllib.parse import parse_qsl, urlencode, urlsplit

KEEP_DAYS = 90                  # the operator, 2026-12-24: do not delete yet, it is work. finish() is the end of it, by hand
TEXT, ANSWER, PAGE = 20000, 40000, 6000
SAME = 1800             # the same address again within half an hour is the same visit
_lock = threading.RLock()
_pruned: dict = {}
_SECRET = re.compile(r"\b(?:sk|gsk|pk|ghp|gho|xox[abp]|AKIA|AIza)[-_A-Za-z0-9]{12,}|(?<!\d)(?:\d[ -]?){13,19}(?!\d)|\beyJ[\w-]{10,}\.[\w-]+\.[\w-]+")
# Of the part after ? everything stays (it says which page of a site it was), but not what may sign someone in or only follows a visitor.
_KEYS = re.compile(r"token|secret|passw|pwd|session|(^|_)sid$|auth|signature|(^|_)sig$|api_?key|(^|_)key$|^code$|^state$|nonce|csrf|otp|e?mail|phone|credential|^(ei|ved|sca_esv|gs_lp|gs_lcrp|sxsrf|iflsig|oq|aqs|sclient|biw|bih|dpr|pp|si|fbclid|gclid|gbraid|wbraid|srsltid|mstk|csuir|cs|atvm|fir|vet)$|^utm_", re.I)
_LONG = re.compile(r"^(?=.*\d)(?=.*[A-Za-z])[\w-]{32,}$")
# only the name of these is kept, nothing of what they show
PERSONAL = re.compile(r"(^|\.)(accounts\.google\.com|mail\.|outlook\.|web\.whatsapp\.com|web\.telegram\.org|messages\.google\.com|paypal\.|paytm\.|phonepe\.|razorpay\.|digilocker\.|incometax\.)|bank|passport|uidai|login\.|signin\.|auth\.", re.I)
# not even what is typed there
MONEY = re.compile(r"(^|\.)(accounts\.google\.com|paypal\.|paytm\.|phonepe\.|razorpay\.|digilocker\.|incometax\.)|bank|passport|uidai|login\.|signin\.|auth\.", re.I)
FIELDS = "id, at, private, surface, place, text, answer, title, url, page, secs, hidden, entry, verdict, said"


def _hide(m) -> str:
    """A long number is left out only when it adds up like a card number: the number of a picture or a post stays."""
    d = re.sub(r"\D", "", m[0])
    if re.fullmatch(r"[\d -]+", m[0]):
        total = sum(sum(divmod(int(c) * (1 + i % 2), 10)) for i, c in enumerate(reversed(d)))
        if total % 10:
            return m[0]
    return "[left out]"


def cut(s, n: int) -> str:
    s = re.sub(r"[ \t\r\f\v\u00a0]+", " ", str(s or ""))
    return _SECRET.sub(_hide, re.sub(r"\s*\n\s*", "\n", s).strip())[:n]


def address(url: str) -> str:
    """An address without what may sign someone in: of the part after ? not the keys."""
    try:
        u = urlsplit(str(url or "")[:4000])
    except ValueError:
        return ""
    if u.scheme not in ("http", "https"):
        return ""
    if PERSONAL.search(u.hostname or ""):
        return f"{u.scheme}://{u.hostname}/"
    q = urlencode([(k, v[:300]) for k, v in parse_qsl(u.query) if not _KEYS.search(k) and not _LONG.match(v)][:20])
    return cut(f"{u.scheme}://{u.hostname}{u.path}" + (f"?{q}" if q else ""), 2000)


def wanted(levels: Optional[dict], private: bool) -> bool:
    lv = levels or {}
    return lv.get("full_record", "off") == "on" and (not private or lv.get("record_private", "off") == "on")


def blocked(item: dict) -> bool:
    """True when a block was shown for it; a hidden item without one was opened."""
    return any(s["what"] == "block" and str(s["said"]).startswith("blocked") for s in item.get("steps", []))


def marked(item: dict) -> bool:
    """True when it was opened with a mark: in the testing mode (switch mark_only) nothing is blocked."""
    return any(s["what"] == "block" and str(s["said"]).startswith("would block") for s in item.get("steps", []))


# What "Finish the teaching" empties besides the record itself: tests/test_deletion.py sends a marked word through every door and looks for it in every file.
RECORDING = ("full_record", "record_private", "record_history", "chat_record")       # the switches of everything that keeps words
RAW = ("chats.sqlite3", "trail.sqlite3", "guard_content.sqlite3")
CACHED = ("answers.sqlite3",)        # the goal and safety checks' answers, by fingerprint (caching.py): a reason can quote the words
NOTED = ("tester_watch.jsonl", "observer_labels.json", "hypotheses.json", "patterns.json", "butler_dialogue.json", "butler_pulse.json", "redactions.json")
MAIN, SEARCHES = "dhriti.sqlite3", ("query_eval_log",)


def emptied(path, tables=()) -> int:
    """Every row out of these tables (or all of them), and out of the file: overwritten, not only marked as free."""
    c, n = sqlite3.connect(path, timeout=20), 0
    try:
        c.execute("PRAGMA secure_delete=ON")
        for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND sql NOT LIKE 'CREATE VIRTUAL%'").fetchall():
            if not tables or t in tables:
                n += c.execute(f'DELETE FROM "{t}"').rowcount
        c.commit()
        c.execute("VACUUM")
        c.execute("PRAGMA wal_checkpoint(TRUNCATE)")        # with a write-ahead log the old pages stay in the file while somebody has it open
    finally:
        c.close()
    return n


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
                c.execute("CREATE TABLE IF NOT EXISTS typed (id TEXT PRIMARY KEY, at REAL, private INTEGER, browser TEXT, place TEXT, how TEXT, text TEXT, url TEXT, title TEXT, after TEXT)")
                c.execute("CREATE TABLE IF NOT EXISTS moves (id TEXT PRIMARY KEY, at REAL, private INTEGER, browser TEXT, tab TEXT, how TEXT, label TEXT, came TEXT, url TEXT, title TEXT, detail TEXT DEFAULT '')")
                if "detail" not in [x[1] for x in c.execute("PRAGMA table_info(moves)")]:
                    c.execute("ALTER TABLE moves ADD COLUMN detail TEXT DEFAULT ''")
                c.execute("CREATE INDEX IF NOT EXISTS moves_at ON moves (at)")
                if (old := [x[1] for x in c.execute("PRAGMA table_info(history)")]) and "how" not in old:
                    c.execute("DROP TABLE history")         # the first version, a copy: read again from the browsers with how and from where
                c.execute("CREATE TABLE IF NOT EXISTS history (id TEXT PRIMARY KEY, at REAL, who TEXT, term TEXT, title TEXT, url TEXT, how TEXT, came TEXT)")
                c.execute("CREATE INDEX IF NOT EXISTS history_at ON history (at)")
                c.execute("CREATE INDEX IF NOT EXISTS typed_at ON typed (at)")
                c.execute("CREATE INDEX IF NOT EXISTS item_at ON item (at)")
                c.execute("CREATE INDEX IF NOT EXISTS item_entry ON item (entry)")
                c.execute("CREATE INDEX IF NOT EXISTS step_item ON step (item)")
                day = int(self.now() // 86400)
                if _pruned.get(str(self.path)) != day:
                    _pruned[str(self.path)] = day
                    old = self.now() - KEEP_DAYS * 86400
                    c.execute("DELETE FROM step WHERE item IN (SELECT id FROM item WHERE at<?)", (old,))
                    c.execute("DELETE FROM item WHERE at<?", (old,))
                    c.execute("DELETE FROM typed WHERE at<?", (old,))
                    c.execute("DELETE FROM history WHERE at<?", (old,))
                    c.execute("DELETE FROM moves WHERE at<?", (old,))
                    if c.execute("SELECT 1 FROM sqlite_master WHERE name='idea'").fetchone():
                        c.execute("DELETE FROM idea WHERE at<?", (old,))
                rows = [dict(r) for r in c.execute(sql, args).fetchall()]
                c.commit()
                return rows
            finally:
                c.close()

    def many(self, sql: str, rows: list) -> int:
        self.run("SELECT 1")            # makes the tables
        with _lock:
            c = sqlite3.connect(self.path, timeout=10)
            try:
                n = c.total_changes
                c.executemany(sql, rows)
                c.commit()
                return c.total_changes - n
            finally:
                c.close()

    def history_on(self, day: str = "") -> List[dict]:
        d = _dt.date.fromisoformat(day) if day else _dt.date.fromtimestamp(self.now())
        a, b = (_dt.datetime.combine(d + _dt.timedelta(days=n), _dt.time()).timestamp() for n in (0, 1))
        return self.run("SELECT * FROM history WHERE at>=? AND at<? ORDER BY at", (a, b))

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
                url, q = address(d.get("url", "")), cut(d.get("q"), TEXT)
                was = self._find(private, q, url)
                iid = was["id"] if was else self.item(q, "search" if q else "page", str(d.get("label", ""))[:200], private, url)
                self.run("UPDATE item SET hidden=1 WHERE id=?", (iid,))
                say = "would block" if d.get("mark") else "blocked"
                if not self.run("SELECT 1 AS x FROM step WHERE item=? AND what='block' AND said LIKE ? AND at>?", (iid, say + "%", self.now() - 5)):      # each try counts, the check's own note a moment ago does not
                    self.step(iid, "block", "list" if "list" in str(d["wall"]) else "laptop", f"{say}: {d['wall']}")
                return iid
            if isinstance(d.get("turns"), list):
                return self._turns(d, private, secs, listed)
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
            title, page, q = ("", "", "") if own else (cut(d.get("title"), 1500), cut(d.get("page"), PAGE), cut(d.get("q"), TEXT))
            if own:
                url = f"https://{host}/"
            hidden = not own and listed(" ".join((q, title, page)), host)
            was = self._find(private, q, url)
            iid = was["id"] if was else self.item(q, "site search" if q else "page", host, private, url)
            self.run("UPDATE item SET title=?, page=?, secs=secs+?, hidden=MAX(hidden,?), answer=CASE WHEN ?<>'' THEN ? ELSE answer END, url=? WHERE id=?",
                     (title or ("(a personal page, not read)" if own else ""), page, secs, int(hidden), "" if own else cut(d.get("answer"), ANSWER), cut(d.get("answer"), ANSWER), url, iid))
            return iid

    def typed(self, d: dict, private: bool) -> bool:
        """One text that was typed and sent, as it is; later the same with what came back."""
        iid = re.sub(r"[^\w-]", "", str(d.get("id", "")))[:40]
        if not iid:
            return False
        if d.get("text"):
            url = address(d.get("url", ""))
            host = (urlsplit(url).hostname or "").replace("www.", "", 1)
            if MONEY.search(host):
                return False
            at = min(self.now(), max(self.now() - KEEP_DAYS * 86400, float(d.get("at") or self.now())))
            self.run("INSERT OR IGNORE INTO typed VALUES (?,?,?,?,?,?,?,?,?,'')", (iid, at, int(private), str(d.get("browser", ""))[:20], host, str(d.get("how", ""))[:20], cut(d["text"], ANSWER), url, cut(d.get("title"), 300)))
        if d.get("after"):
            self.run("UPDATE typed SET after=? WHERE id=?", (cut(d["after"], ANSWER), iid))
        return True

    def move(self, d: dict, private: bool) -> bool:
        """One step: a click, a page that opened, another tab. Later the same id with the page's title."""
        iid = re.sub(r"[^\w-]", "", str(d.get("id", "")))[:40]
        site = lambda u: (urlsplit(u).hostname or "").replace("www.", "", 1)
        url, came = address(d.get("url", "")), address(d.get("came", ""))
        if not iid or MONEY.search(site(url)):
            return False
        if came and MONEY.search(site(came)):
            came = ""
        own = lambda u: bool(PERSONAL.search(site(u)))
        title = "" if own(url) else cut(d.get("title"), 1500)
        if d.get("how"):
            at = min(self.now(), max(self.now() - KEEP_DAYS * 86400, float(d.get("at") or self.now())))
            label = "" if own(came if d["how"] in ("clicked", "copied") else url) else cut(d.get("label"), 1500)
            self.run("INSERT OR IGNORE INTO moves (id,at,private,browser,tab,how,label,came,url,title) VALUES (?,?,?,?,?,?,?,?,?,?)", (iid, at, int(private), str(d.get("browser", ""))[:20], str(d.get("tab", ""))[:20], str(d["how"])[:40], label, came, url, title))
        elif title:
            self.run("UPDATE moves SET title=? WHERE id=?", (title, iid))
        det = dict(d.get("detail")) if isinstance(d.get("detail"), dict) else {}
        for flag in ("auto_redirect", "from_opener"):
            if d.get(flag) is not None:
                det[flag] = bool(d.get(flag))
        if det and not own(url) and not (d.get("how") in ("clicked", "copied") and own(came)):
            with _lock:             # how long and how far is told apart from what the page says: one does not wipe the other
                was = self.run("SELECT detail FROM moves WHERE id=?", (iid,))
                if was:
                    self.run("UPDATE moves SET detail=? WHERE id=?", (json.dumps({**json.loads(was[0]["detail"] or "{}"), **self._detail(det)}, ensure_ascii=False), iid))
        return True

    @staticmethod
    def _detail(d: dict) -> dict:
        """What a page said about itself, or what kind of click it was: texts and lists of texts, nothing else."""
        out = {}
        for k, v in list(d.items())[:20]:
            v = [cut(x, 600) for x in v[:200] if isinstance(x, str) and x.strip()] if isinstance(v, list) else cut(v, 12000)
            if v:
                out[str(k)[:20]] = v
        return out

    def steps_on(self, day: str = "") -> List[dict]:
        """The moves with their detail opened, and for each page what the hand did just before it. Worked out on reading: the rows stay raw."""
        rows, typed = self.moves_on(day), [t for t in self.typed_on(day) if t["how"] != "address"]
        clicks = []
        for x in rows:
            x["detail"] = json.loads(x["detail"] or "{}")
            x["by"] = ""
            if x["how"] == "copied":
                continue
            if x["how"] == "clicked":
                clicks.append(x)
            elif x["how"] in ("link", "form", "inside the site", "new tab from a link", "redirect"):
                same = lambda y: y["browser"] == x["browser"] and y["private"] == x["private"] and -1.5 <= x["at"] - y["at"] <= 6
                c = next((y for y in reversed(clicks[-12:]) if same(y) and (y["tab"] == x["tab"] or y["url"] == x["url"])), None)
                t = next((y for y in reversed(typed) if same(y) and urlsplit(y["url"]).hostname == urlsplit(x["came"] or x["url"]).hostname), None)
                if t and (not c or t["at"] >= c["at"] - 1.5):
                    x["by"] = "typed: " + cut(t["text"], 120)
                elif c:
                    x["by"] = "clicked: " + (c["detail"].get("kind") or "link")
                else:
                    x["by"] = "no click or typing seen before it"
        return rows

    def moves_on(self, day: str = "") -> List[dict]:
        d = _dt.date.fromisoformat(day) if day else _dt.date.fromtimestamp(self.now())
        a, b = (_dt.datetime.combine(d + _dt.timedelta(days=n), _dt.time()).timestamp() for n in (0, 1))
        return self.run("SELECT * FROM moves WHERE at>=? AND at<? ORDER BY at", (a, b))

    def typed_on(self, day: str = "") -> List[dict]:
        d = _dt.date.fromisoformat(day) if day else _dt.date.fromtimestamp(self.now())
        a, b = (_dt.datetime.combine(d + _dt.timedelta(days=n), _dt.time()).timestamp() for n in (0, 1))
        return self.run("SELECT * FROM typed WHERE at>=? AND at<? ORDER BY at", (a, b))

    def _turns(self, d: dict, private: bool, secs: float, listed) -> str:
        """Messages of a Google AI chat, each with its answer. The first is the search that opened it ("of")."""
        url, day, last = address(d.get("url", "")), _dt.date.fromtimestamp(self.now()).isoformat(), ""
        for x in d["turns"][:60]:
            q, a, i = cut(x.get("q"), TEXT), cut(x.get("a"), ANSWER), int(x.get("i") or 0)
            if not q:
                continue
            iid = str(d.get("of", ""))[:20] if i == 0 else "g" + hashlib.sha1(f"{int(private)}|{day}|{d.get('first', '')}|{i}|{q}".encode()).hexdigest()[:11]
            if not self.run("SELECT id FROM item WHERE id=?", (iid,)):
                if i == 0:
                    continue
                was = self._find(private, q)
                # the check or the trail reported it a moment earlier; an older "yes", or one in another chat, is another message
                if was and not was["id"].startswith("g") and was["place"] in ("Google AI", "Google search", "") and not was["answer"] and was["at"] > self.now() - 20:
                    self.run("UPDATE item SET id=? WHERE id=?", (iid, was["id"]))
                    self.run("UPDATE step SET item=? WHERE item=?", (iid, was["id"]))
                else:
                    self.run(f"INSERT INTO item ({FIELDS}) VALUES ({','.join('?' * 15)})", (iid, self.now() + i / 1000, int(private), "chat", "", q, "", "", url, "", 0, 0, "", "", ""))
            self.run("UPDATE item SET surface='chat', place='Google AI', answer=CASE WHEN ?<>'' THEN ? ELSE answer END, hidden=MAX(hidden,?) WHERE id=?", (a, a, int(bool(listed(q + " " + a, ""))), iid))
            last = iid
            if a and x is d["turns"][-1] and x.get("fresh") and not self.run("SELECT id FROM typed WHERE text=? AND private=? AND at>?", (q, int(private), self.now() - 900)):
                # it stands in the chat, so it was sent; the box did not say so (a button drawn by the page, dictation)
                self.typed({"id": "c" + iid, "text": q, "how": "seen in the chat", "url": d.get("url", ""), "after": a}, private)
        if last and secs:
            self.run("UPDATE item SET secs=secs+? WHERE id=?", (secs, last))
        return last

    def checked(self, text: str, res: dict, private: bool, engine: str = "", url: str = "", walls: bool = True) -> None:
        """What the block check said about a search or a page."""
        page, bad = engine == "page", res.get("verdict") == "block"
        if engine == "google-ai-answer" and not bad:
            return
        iid = self.item("" if page or engine == "google-ai-answer" else text, "page" if page or engine == "google-ai-answer" else "search",
                        "" if page else {"google-ai-prompt": "Google AI"}.get(engine, f"{engine.capitalize()} search" if engine else ""), private, url, hidden=bad)
        if page and bad:
            self.run("UPDATE item SET page=? WHERE id=?", (cut(text, PAGE), iid))
        why = str(res.get("reason") or "")
        self.step(iid, "block", "list" if "your block list" in why else "groq" if "online" in why else "laptop", (("blocked: " if walls else "would block: ") if bad else "let through: ") + (why or "nothing found"), "", res.get("adult_margin"))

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
        return sorted({_dt.date.fromtimestamp(r["at"]).isoformat() for r in self.run("SELECT at FROM item UNION SELECT at FROM typed UNION SELECT at FROM moves")})

    def say(self, iid: str, verdict: str, said: str = "") -> None:
        if verdict not in ("right", "wrong", ""):
            raise ValueError("right or wrong")
        if not self.run("SELECT id FROM item WHERE id=?", (iid,)):
            raise ValueError("that line is gone")
        self.run("UPDATE item SET verdict=?, said=? WHERE id=?", (verdict, cut(said, 500), iid))

    def forget(self, iid: str = "", private: bool = False, all_: bool = False, drop_chats: bool = True) -> int:
        from .observer import Observer
        Observer(self.home).forget(private, all_, iid)           # its notebook holds the same words
        if drop_chats and (self.home / "chats.sqlite3").exists():
            from .chats import Chats
            ch = Chats(self.home)
            if private or all_:
                ch.forget_private()
            elif iid:
                for x in self.run("SELECT text, entry FROM item WHERE id=? UNION SELECT text, '' FROM typed WHERE id=?", (iid, iid)):
                    for u in ch.run("SELECT id FROM unit WHERE h=? OR id=?", (ch._h(x["text"]), x["entry"])):
                        ch.drop(u["id"])
        where, args = ("1=1", ()) if all_ else ("private=1", ()) if private else ("id=?", (iid,))
        n = self.run(f"SELECT COUNT(*) AS n FROM item WHERE {where}", args)[0]["n"]
        self.run(f"DELETE FROM step WHERE item IN (SELECT id FROM item WHERE {where})", args)
        self.run(f"DELETE FROM item WHERE {where}", args)
        if self.run("SELECT name FROM sqlite_master WHERE name='idea'"):
            self.run("DELETE FROM idea" if all_ else f"DELETE FROM idea WHERE row IN (SELECT id FROM typed WHERE {where}) OR row IN (SELECT id FROM moves WHERE {where})", () if all_ else tuple(args) * 2)
        for t in ("typed", "moves"):
            n += self.run(f"SELECT COUNT(*) AS n FROM {t} WHERE {where}", args)[0]["n"]
            self.run(f"DELETE FROM {t} WHERE {where}", args)
        if all_:
            self.run("DELETE FROM history")
            self.run("CREATE TABLE IF NOT EXISTS mark (name TEXT PRIMARY KEY, at REAL)")
            self.run("INSERT OR REPLACE INTO mark VALUES ('wiped', ?)", (self.now(),))       # or the browsers' own history would be copied in again
        return n

    def wiped(self) -> float:
        if not self.run("SELECT name FROM sqlite_master WHERE name='mark'"):
            return 0.0
        return (self.run("SELECT at FROM mark WHERE name='wiped'") or [{"at": 0.0}])[0]["at"]

    def finish(self) -> dict:
        """The teaching is over: everything raw goes, here and in the copies. Settings, goals and the word stay."""
        import os
        import tempfile
        import zipfile
        from .daily_copy import copies
        gone = {"record": self.forget(all_=True), "copies": 0}
        for name in RAW:
            if (self.home / name).exists():
                gone[name.split(".")[0]] = emptied(self.home / name)
        try:                                          # the cached answers of the checks go too, overwritten
            from .caching import AnswerCache
            gone["answers"] = AnswerCache(self.home).wipe()
        except Exception:
            pass
        if (self.home / MAIN).exists():
            emptied(self.home / MAIN, SEARCHES)
        for name in NOTED:
            (self.home / name).unlink(missing_ok=True)
        # Keep promised commitments (user's own plans), drop unkept proposals derived from raw chats
        cf = self.home / "commitments.json"
        if cf.exists():
            try:
                d = json.loads(cf.read_text(encoding="utf-8"))
                if isinstance(d, dict) and isinstance(d.get("commitments"), list):
                    kept = [c for c in d["commitments"] if c.get("authority") == "promised"]
                    if len(kept) != len(d["commitments"]):
                        d["commitments"] = kept
                        tmp = cf.with_suffix(".tmp")
                        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
                        tmp.replace(cf)
            except (OSError, ValueError):
                pass
        for z in copies(self.home):
            with zipfile.ZipFile(z) as a, tempfile.TemporaryDirectory() as tmp:
                names = set(a.namelist())
                if not names & {*RAW, *NOTED, MAIN, "record.sqlite3", "commitments.json"}:
                    continue
                fd, new = tempfile.mkstemp(dir=z.parent, suffix=".part")
                os.close(fd)
                with zipfile.ZipFile(new, "w", zipfile.ZIP_DEFLATED) as b:
                    for x in a.namelist():
                        if x == MAIN:
                            f = Path(tmp) / MAIN
                            f.write_bytes(a.read(x))
                            emptied(f, SEARCHES)
                            b.write(f, x)
                        elif x == "commitments.json":
                            try:
                                d = json.loads(a.read(x).decode("utf-8"))
                                if isinstance(d, dict) and isinstance(d.get("commitments"), list):
                                    d["commitments"] = [c for c in d["commitments"] if c.get("authority") == "promised"]
                                    b.writestr(x, json.dumps(d, ensure_ascii=False, indent=1))
                            except (ValueError, UnicodeDecodeError):
                                pass
                        elif x not in RAW and x not in NOTED and x != "record.sqlite3":
                            b.writestr(x, a.read(x))
            os.replace(new, z)
            gone["copies"] += 1
        with _lock:
            c = sqlite3.connect(self.path, timeout=20)
            try:
                c.execute("VACUUM")
            finally:
                c.close()
        return gone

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
    rec.step(iid, "subject", "laptop", e["topic"], "closest of 84 fixed subjects: " + ", ".join(f"{n} {s * 100:.0f}" for s, n in near) + f" (below {NAME_FROM * 100:.0f} it is a guess, and so are two that lie close together)" if near else "", near[0][0] if near else None)
    if e["kind"]:
        rec.step(iid, "kind", "laptop", KIND.get(e["kind"].rstrip("!"), e["kind"]))
    rec.step(iid, "led here", "browser" if e["sure"] == "fact" else "laptop",
             f"from \"{name(parent)}\": {e['link']}" if parent else "nothing before it fits", f"compared with the one before, \"{name(before)}\": {STEP.get(e['step'], e['step'])}" if before else "nothing before it")
