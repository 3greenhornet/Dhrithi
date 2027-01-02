"""Screen time: which program or site was in front, on what subject, and what led there.

Every 5 seconds the daemon looks at the window in front (Windows only). For a browser
the extension says which tab it is. Stored in <home>/screen.sqlite3: program, site,
a topic name from trail_topics, the trail entry it was opened from, start and end.
Never stored: window titles, addresses, anything from a private window. A title is
used in memory to find the topic; one that carries a listed word or reads as explicit
gives neither topic nor site.

Counted only while someone is there: no key or mouse for 3 minutes ends it, unless the
tab in front plays sound (a film). Sleep and the lock screen are gaps.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import sqlite3
import statistics
import threading
import time
import uuid
from pathlib import Path
from typing import Callable, Dict, List, Optional

from .trail import OTHER, Trail, _bounds, name as entry_name

STEP, IDLE, PAGE = 5, 180, 420      # PAGE: a long text is read without touching the mouse
AWAY = 10 * 60          # a break this long: "where you were" is shown on return
STRETCH = 10 * 60       # this long on one subject counts as being in it
LEFT = 2 * 60           # and this long elsewhere as having left it
DAYS, ENOUGH = 14, 3    # patterns: over two weeks, said only from three days on
BROWSERS = {"brave": "Brave", "chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox"}
APPS = {"code": "VS Code", "windowsterminal": "Terminal", "powershell": "PowerShell", "explorer": "File Explorer", "winword": "Word", "excel": "Excel", "powerpnt": "PowerPoint",
        "olk": "Outlook", "ms-teams": "Teams", "idea64": "IntelliJ IDEA", "pycharm64": "PyCharm", "studio64": "Android Studio", "applicationframehost": "Windows app",
        "notepad++": "Notepad++", "vlc": "VLC", "acrord32": "Acrobat", "acrobat": "Acrobat", "systemsettings": "Windows Settings", "claude": "Claude app", "chatgpt": "ChatGPT app", "whatsapp": "WhatsApp", "whatsapp.root": "WhatsApp"}
PLAYERS, FILM = {"vlc", "mpc-hc64", "potplayermini64"}, 90 * 60      # something plays: no key is pressed, but someone may be watching
NOBODY = {"lockapp", "logonui", "screensaver", ""}
_lock = threading.RLock()
_forgot = {"at": 0.0}    # when something was deleted: the entry being recorded must not bring it back
_ready: set = set()
_tab: dict = {}          # the last tab the extension told about; memory only


def tab_seen(d: dict, now: float) -> None:
    private = bool(d.get("private"))
    _tab.clear()
    _tab.update(at=now, private=private, browser=str(d.get("browser") or "")[:20], sound=bool(d.get("sound")),
                **({"site": "", "title": "", "entry": ""} if private else
                   {"site": str(d.get("site") or "")[:120].lower(), "title": " ".join(str(d.get("title") or "").split())[:300], "entry": str(d.get("entry") or "")[:40]}))


class Windows:
    """The window in front and how long nobody touched anything."""
    def __init__(self):
        import ctypes
        from ctypes import wintypes as w
        self.c, self.w = ctypes, w
        self.u, self.k = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
        self.u.GetForegroundWindow.restype = w.HWND
        self.u.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
        self.u.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
        self.k.OpenProcess.restype = w.HANDLE
        self.k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
        self.k.CloseHandle.argtypes = [w.HANDLE]
        self.k.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
        self.k.GetTickCount.restype = w.DWORD

        class Info(ctypes.Structure):
            _fields_ = [("cbSize", w.UINT), ("dwTime", w.DWORD)]
        self.Info = Info

    def front(self) -> Optional[tuple]:
        h = self.u.GetForegroundWindow()
        if not h:
            return None
        title = self.c.create_unicode_buffer(400)
        self.u.GetWindowTextW(h, title, 400)
        pid = self.w.DWORD()
        self.u.GetWindowThreadProcessId(h, self.c.byref(pid))
        p = self.k.OpenProcess(0x1000, False, pid.value)      # only: which program is this
        if not p:
            return "", title.value
        try:
            path, n = self.c.create_unicode_buffer(1024), self.w.DWORD(1024)
            ok = self.k.QueryFullProcessImageNameW(p, 0, path, self.c.byref(n))
            return (Path(path.value).stem.lower() if ok else ""), title.value
        finally:
            self.k.CloseHandle(p)

    def idle(self) -> float:
        i = self.Info(); i.cbSize = self.c.sizeof(i)
        if not self.u.GetLastInputInfo(self.c.byref(i)):
            return 0.0
        return ((self.k.GetTickCount() - i.dwTime) & 0xFFFFFFFF) / 1000


def _plain(title: str) -> str:
    """The title without counters and spinners, so "(3) Inbox" and "(4) Inbox" are one."""
    return " ".join(re.sub(r"[^\w\s.,:&'+#-]|\d+", " ", str(title or "")).split())[:200]


_IDE_RE = re.compile(r"^(antigravity|vs\s?code|visual studio|cursor|windsurf|pycharm|intellij|android studio|claude code)\b", re.I)


def _ide_project(app: str, title: str) -> str:
    """Extract only the workspace/repo basename from known IDE window titles (no file contents or full paths)."""
    if not app or not title or not _IDE_RE.match(app.strip()):
        return ""
    parts = [p.strip() for p in re.split(r"\s+[—–-]\s+", str(title)) if p.strip()]
    if len(parts) < 2:
        return ""
    # Typical IDE title formats:
    #   "file.py - dhriti-repo - Visual Studio Code"
    #   "dhriti-repo - Antigravity IDE"
    # Drop the trailing app name; prefer the folder segment before it (not a filename with an extension).
    core = parts[:-1]
    for seg in reversed(core):
        clean = seg.strip("[]() ")
        if clean and len(clean) <= 60 and not re.search(r"[\\/]", clean) and not re.search(r"\.[a-z0-9]{1,6}$", clean, re.I):
            return clean
    return ""


class Store:
    def __init__(self, home, now=time.time):
        self.home, self.now, self.path = Path(home), now, Path(home) / "screen.sqlite3"

    def run(self, sql: str, args=()) -> List[dict]:
        with _lock:
            c = sqlite3.connect(self.path, timeout=10)
            try:
                c.row_factory = sqlite3.Row
                c.execute("CREATE TABLE IF NOT EXISTS span (id TEXT PRIMARY KEY, start REAL, end REAL, app TEXT, site TEXT, topic TEXT, entry TEXT, kind TEXT DEFAULT '', project TEXT DEFAULT '')")
                if str(self.path) not in _ready:
                    cols = {r[1] for r in c.execute("PRAGMA table_info(span)")}
                    if "kind" not in cols:
                        c.execute("ALTER TABLE span ADD COLUMN kind TEXT DEFAULT ''")
                    if "project" not in cols:
                        c.execute("ALTER TABLE span ADD COLUMN project TEXT DEFAULT ''")
                    _ready.add(str(self.path))
                c.execute("CREATE INDEX IF NOT EXISTS span_start ON span(start)")
                rows = [dict(r) for r in c.execute(sql, args).fetchall()]
                c.commit()
                return rows
            finally:
                c.close()

    def settings(self, **new) -> dict:
        f, d = self.home / "screen.json", {"skip": [], "resumed": ""}
        try:
            d.update(json.loads(f.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            pass
        if new:
            d.update(new)
            tmp = f.with_suffix(".tmp")
            tmp.write_text(json.dumps(d), encoding="utf-8")
            tmp.replace(f)
        return d

    def skip(self, what: str, on: bool) -> dict:
        """Never record this program or site; what is already stored of it goes too."""
        what = " ".join(str(what or "").split())[:120]
        if not what:
            raise ValueError("no program or site given")
        have = [x for x in self.settings()["skip"] if x.lower() != what.lower()]
        if on:
            _forgot["at"] = self.now()
            self.run("DELETE FROM span WHERE lower(site)=lower(?) OR (site='' AND lower(app)=lower(?))", (what, what))
        return self.settings(skip=have + [what] if on else have)

    def clear(self, day: str) -> None:
        a, b = _bounds(day)
        _forgot["at"] = self.now()
        self.run("DELETE FROM span WHERE start>=? AND start<?", (a, b))


class Sampler:
    """tick() every 5 seconds. subject(title, site) -> (topic, may be shown, kind) runs in a thread of its own."""
    def __init__(self, home, probe, subject: Callable, on: Callable[[], bool], now=time.time):
        self.store, self.probe, self.subject, self.on, self.now = Store(home, now), probe, subject, on, now
        self.cur: Optional[dict] = None
        self.last = 0.0
        self.names: Dict[str, Optional[tuple]] = {}      # title key -> (topic, shown); None = being named
        self.todo: List[tuple] = []

    def look(self) -> Optional[dict]:
        got = self.probe.front()
        if not got or got[0] in NOBODY:
            return None
        exe, title = got
        app, site, entry, sound = BROWSERS.get(exe) or APPS.get(exe) or re.sub(r"[._-]+", " ", exe).strip().title()[:40], "", "", exe in PLAYERS
        if exe in BROWSERS:
            t = dict(_tab)
            pt, pw = _plain(t["title"])[:25] if t else "", _plain(title)
            title_ok = bool(pt) and (pw.startswith(pt) or pt in pw)
            recent_ok = bool(t and t.get("site") and self.now() - t.get("at", 0) < 15)
            fresh = t and not t["private"] and t["browser"] in ("", exe) and (title_ok or recent_ok)
            # the window's own title must agree: a private window, or a page not told about yet, is only "Brave"
            private = bool(re.search(r"\((private|incognito)\b|inprivate|\bincognito\)?$|private (browsing|window|tab)", title, re.I)) or bool(t and t.get("private") and t.get("browser") in ("", exe))
            if private:
                # Privacy preserved: zero site/title/URL stored, just an honest gap marker so /time does not fold it into bare Brave.
                return {"app": app, "site": "", "entry": "", "title": "", "topic": "Private window", "sound": bool(t and t.get("sound"))}
            if fresh:
                site, entry, title, sound = t["site"], t["entry"], t["title"] or title, t["sound"]
            else:
                title, sound = "", bool(t and t["sound"])
        if any(x.lower() == (site or app).lower() for x in self.store.settings()["skip"]):
            return None
        return {"app": app, "site": site, "entry": entry, "title": title, "topic": "", "sound": sound}

    def tick(self) -> None:
        now, seen = self.now(), self.look() if self.on() else None
        if self.cur and self.cur["start"] <= _forgot["at"]:
            self.cur, self.waiting = None, []
        idle = self.probe.idle() if seen else 0
        away = idle >= (FILM if seen and seen["sound"] else PAGE if seen and (seen["site"] or seen["app"] == "Acrobat") else IDLE)
        gap = self.last and now - self.last > 6 * STEP       # the laptop slept
        if gap or not seen or away:
            if self.cur:
                if not gap and seen:
                    self.cur["end"] = max(self.cur["start"], min(self.cur["end"], now - idle))
                self._write()
                self.cur = None
            if not seen or away:
                self.last = now
                return
        self.last = now
        key = hashlib.sha256(f"{seen['site']}|{_plain(seen['title'])}".encode()).hexdigest() if seen["title"] or seen["site"] else ""
        fixed_topic = seen.get("topic") or ""
        project = _ide_project(seen["app"], seen.get("title", ""))
        same = self.cur and all(self.cur[k] == v for k, v in (("app", seen["app"]), ("site", seen["site"]), ("entry", seen["entry"]), ("key", key), ("topic", fixed_topic)))
        if self.cur:
            self.cur["end"] = now                             # the last look belongs to what was there before
        if not same:
            self._write()
            self.cur = {"id": uuid.uuid4().hex[:12], "start": now, "end": now, "app": seen["app"], "site": seen["site"], "entry": seen["entry"], "key": key, "topic": fixed_topic, "project": project}
        elif project and not self.cur.get("project"):
            self.cur["project"] = project
        if self.cur["end"] - self.cur["start"] >= 2 * STEP and key and key not in self.names:       # flicked past: no need for a name
            self.names[key] = None
            self.todo.append((key, seen["title"], seen["site"]))
        if same and now - self.cur.get("saved", 0) >= 30:
            self._write()

    def _write(self) -> None:
        c = self.cur
        if not c or c["end"] - c["start"] < STEP:
            return
        c["saved"] = self.now()
        topic, shown, kind = (tuple((self.names.get(c["key"]) if c["key"] else None) or ("", None)) + ("",))[:3]
        if c.get("topic"):
            topic, shown, kind = c["topic"], True, ""
        # not judged yet: the site waits too, so an explicit one is never on disk
        site = c["site"] if shown or not c["key"] else ""
        from .doing import HAND, by_place
        if by_place(c["app"], site) == HAND:
            kind = HAND
        self.store.run(
            "INSERT OR REPLACE INTO span (id, start, end, app, site, topic, entry, kind, project) VALUES (?,?,?,?,?,?,?,?,?)",
            (c["id"], c["start"], c["end"], c["app"], site, topic if shown else "", c["entry"] if shown else "", kind if shown else "", c.get("project", "")),
        )
        if c["key"] and self.names.get(c["key"]) is None:
            self.waiting = getattr(self, "waiting", [])[-60:] + [dict(c)]

    def name_waiting(self) -> None:
        """Names what was queued, then completes the rows written meanwhile."""
        while self.todo:
            key, title, site = self.todo[0]
            try:
                got = self.subject(title, site)
            except Exception:           # the local model is busy or down: again later
                return
            self.names[key] = got
            self.todo.pop(0)
            if len(self.names) > 3000:
                for k in list(self.names)[:1000]:
                    if self.names[k] is not None:
                        self.names.pop(k)
            for c in getattr(self, "waiting", []):
                if c["key"] == key and got[1]:
                    self.store.run("UPDATE span SET site=?, topic=?, entry=?, kind=? WHERE id=?", (c["site"], got[0], c["entry"], (tuple(got) + ("",))[2], c["id"]))
            self.waiting = [c for c in getattr(self, "waiting", []) if c["key"] != key]


# ------------------------------------------------------------------ reading
def subject_of(s: dict) -> str:
    return s["topic"] or s["site"] or s["app"]


def _where(s: dict) -> str:
    return s["site"] or s["app"]


def joined(rows: List[dict], skip: float = 0) -> List[dict]:
    """Rows on one subject in one go; something else for less than `skip` seconds does not break it."""
    out: List[dict] = []
    for r in rows:
        r = {**r, "subject": subject_of(r), "secs": r["end"] - r["start"], "places": {_where(r): r["end"] - r["start"]}}
        p = out[-1] if out else None
        if p and p["subject"] == r["subject"] and r["start"] - p["end"] < 60:
            p["end"], p["secs"], p["entry"] = r["end"], p["secs"] + r["secs"], p["entry"] or r["entry"]
            for k, v in r["places"].items():
                p["places"][k] = p["places"].get(k, 0) + v
        else:
            out.append(r)
    if skip:
        kept = [b for b in out if b["secs"] >= skip]
        merged: List[dict] = []
        for b in kept:
            p = merged[-1] if merged else None
            if p and p["subject"] == b["subject"] and b["start"] - p["end"] < 2 * skip:
                p["end"], p["secs"] = b["end"], p["secs"] + b["secs"]
                p["entry"] = p["entry"] or b["entry"]
                for k, v in b["places"].items():
                    p["places"][k] = p["places"].get(k, 0) + v
            else:
                merged.append(b)
        return merged
    return out


class ScreenTime(Store):
    def rows(self, a: float, b: float) -> List[dict]:
        return self.run("SELECT * FROM span WHERE start>=? AND start<? ORDER BY start", (a, b))

    def _sum(self, rows, key, n=8) -> List[dict]:
        t: Dict[str, float] = {}
        for r in rows:
            k = key(r)
            if k:
                t[k] = t.get(k, 0) + r["end"] - r["start"]
        top = sorted(t.items(), key=lambda x: -x[1])
        return [{"name": k, "secs": round(v)} for k, v in top[:n] if v >= 60]

    def day(self, day: str = "") -> dict:
        day = day or _dt.date.fromtimestamp(self.now()).isoformat()
        rows = self.rows(*_bounds(day))
        blocks = joined(rows, 60)
        tr, led = Trail(self.home, now=self.now), {}
        for b in blocks:
            e = tr._get(b["entry"], False) if b["entry"] else None
            root = tr.path_to(e)[0] if e else None
            led[b["id"]] = entry_name(root) if root and entry_name(root) != b["subject"] else ""
        total = sum(r["end"] - r["start"] for r in rows)
        named = sum(r["end"] - r["start"] for r in rows if r["topic"])
        longest = max(blocks, key=lambda b: b["secs"], default=None)
        return {"day": day, "days": [r["d"] for r in self.run("SELECT DISTINCT date(start,'unixepoch','localtime') AS d FROM span ORDER BY d DESC LIMIT 400")],
                "secs": round(total), "named": round(named), "topics": self._sum(rows, lambda r: r["topic"]), "places": self._sum(rows, _where, 10),
                "changes": max(0, len(blocks) - 1), "longest": {"name": longest["subject"], "secs": round(longest["secs"]), "at": longest["start"]} if longest and longest["secs"] >= 300 else None,
                "blocks": [{"at": b["start"], "end": b["end"], "secs": round(b["secs"]), "name": b["subject"], "topic": bool(b["topic"]), "from": led[b["id"]],
                            "places": [p for p, _ in sorted(b["places"].items(), key=lambda x: -x[1])[:3] if p != b["subject"]]} for b in blocks],
                "skip": self.settings()["skip"], "patterns": self.patterns()}

    def patterns(self) -> dict:
        """What the last two weeks show, each with the numbers it rests on; nothing below three days."""
        today = _dt.date.fromtimestamp(self.now())
        days, day_dates = [], []
        for i in range(DAYS):
            d_iso = (today - _dt.timedelta(days=i)).isoformat()
            rows = self.rows(*_bounds(d_iso))
            if sum(r["end"] - r["start"] for r in rows) >= 1800:
                days.append(rows)
                day_dates.append(d_iso)
        if len(days) < ENOUGH:
            return {"days": len(days), "need": ENOUGH}
        shell_noise = {"snippingtool", "shellexperiencehost", "pickerhost", "credentialuibroker", "searchhost", "applicationframehost", "windows app"}
        containers = {v.lower() for v in BROWSERS.values()}
        left: Dict[str, dict] = {}
        left_from: Dict[str, int] = {}
        longest_names: Dict[str, int] = {}
        hours = {h: [0, 0.0] for h in range(24)}
        hour_subjects: Dict[int, Dict[str, int]] = {h: {} for h in range(24)}
        longest, n_left, n_back = [], 0, []
        for rows in days:
            blocks = [b for b in joined(rows, 60) if b["subject"].lower() not in shell_noise]
            named_blocks = [b for b in blocks if b["subject"].lower() not in containers] or blocks
            best_b = max(named_blocks, key=lambda b: b["secs"], default=None)
            longest.append(best_b["secs"] if best_b else 0)
            if best_b and best_b["subject"]:
                longest_names[best_b["subject"]] = longest_names.get(best_b["subject"], 0) + 1
            for i, b in enumerate(blocks):
                h = _dt.datetime.fromtimestamp(b["start"]).hour
                hours[h][0] += i > 0
                hours[h][1] += b["secs"]
                if b["subject"] and b["subject"].lower() not in containers:
                    hour_subjects[h][b["subject"]] = hour_subjects[h].get(b["subject"], 0) + 1
                if b["secs"] < STRETCH or i + 1 >= len(blocks):
                    continue
                nxt = blocks[i + 1]
                if nxt["secs"] < LEFT or nxt["start"] - b["end"] > AWAY:
                    continue
                w = max(nxt["places"], key=nxt["places"].get)
                if w.lower() in shell_noise or w == b["subject"] or w.lower() in containers:
                    continue
                n_left += 1
                if b["subject"] and b["subject"].lower() not in containers:
                    left_from[b["subject"]] = left_from.get(b["subject"], 0) + 1
                back = next((x for x in blocks[i + 2:] if x["subject"] == b["subject"]), None)
                wait = back["start"] - b["end"] if back else None
                if wait is not None and wait <= 7200:
                    n_back.append(wait)
                x = left.setdefault(w, {"name": w, "times": 0, "back": 0})
                x["times"] += 1
                x["back"] += wait is not None and wait <= 1800
        busy = [(c / (s / 3600), h, c) for h, (c, s) in hours.items() if s >= 3600 and c >= 5]
        top_long = max(longest_names, key=longest_names.get) if longest_names else ""
        top_from = max(left_from, key=left_from.get) if left_from else ""

        def _hour_info(m):
            rate, hr, _ = m
            top_in_hr = [k for k, _ in sorted(hour_subjects[hr].items(), key=lambda kv: -kv[1])[:3]]
            return {
                "hour": hr,
                "rate": round(rate),
                "usual": round(sum(c for c, _ in hours.values()) / max(0.1, sum(s for _, s in hours.values()) / 3600)),
                "top": top_in_hr,
            }

        return {"days": len(days), "need": ENOUGH, "first_day": min(day_dates), "last_day": max(day_dates),
                "longest": round(statistics.median(longest)), "longest_name": top_long, "left": n_left, "left_from": top_from,
                "to": sorted((x for x in left.values() if x["times"] >= 2), key=lambda x: -x["times"])[:4],
                "returned": len(n_back), "wait": round(statistics.median(n_back)) if len(n_back) >= 3 else None,
                "hour": _hour_info(max(busy)) if len(busy) >= 3 else None}

    # ------------------------------------------------- where you were
    def resume(self) -> Optional[dict]:
        """After a break of ten minutes or more: the last thing you spent three minutes on. Once per break."""
        now = self.now()
        rows = self.rows(now - 20 * 3600, now)
        i = next((i for i in range(len(rows) - 1, 0, -1) if rows[i]["start"] - rows[i - 1]["end"] >= AWAY), None)
        if i is None or now - rows[i]["start"] > 600 or rows[i]["id"] == self.settings()["resumed"]:
            return None
        before = [b for b in joined(rows[:i], 60) if b["secs"] >= 180 and rows[i - 1]["end"] - b["end"] < 1800]
        if not before:
            return None
        b = before[-1]
        return {"id": rows[i]["id"], "name": b["subject"], "where": max(b["places"], key=b["places"].get), "secs": round(b["secs"]), "entry": b["entry"],
                "gap": round(rows[i]["start"] - rows[i - 1]["end"])}


def start(home, db, stop: threading.Event, quiet: Callable[[], bool] = lambda: False) -> None:
    """Two threads of the daemon: one looks, one names (the local model may take seconds)."""
    if os.name != "nt":
        return
    from . import blocklist
    from .daily_copy import copies, ensure
    from .doing import _examples, by_place, kind_of
    from .intent import IntentService, reads_explicit
    from .semantic import SidecarClient, normalize
    from .tester import TesterStore
    from .word_rules import in_site, in_text
    from .works import did, job, plain
    client = SidecarClient(home, timeout=20)
    level = {"at": 0.0, "on": False}

    def on() -> bool:
        if time.time() - level["at"] > 10:
            level.update(at=time.time(), on=TesterStore(home).load()["features"].get("screen_time") == "on" and not quiet())
        return level["on"]

    def subject(title: str, site: str) -> tuple:
        words = blocklist.load(home)["words"]
        if in_text(title, words) or (site and in_site(site, words)):
            return "", False
        text = _plain(title)
        if not text:
            return "", True
        vec = normalize(client.embed([text], kind="plain")[0])
        if reads_explicit(IntentService(db, client, home=home), vec):
            return "", False
        topic = Trail(home, client)._name([vec])[0][0]
        topic = "" if topic in (OTHER, "Small talk") else topic
        k = by_place(site=site, title=title) or kind_of(client, vec, text, topic, home)
        if not k and site and "youtube." in site.lower():
            if re.search(r"\b(news|roundup|explained|reaction|trailer|teaser|vlog|podcast|review|controversy|highlights|recap|essay|documentary|debate)\b", title, re.I):
                k = "know"
        return topic, True, k

    s = Sampler(home, Windows(), subject, on)

    def looking():
        bad = 0
        while not stop.wait(STEP):
            try:
                s.tick()
                bad = 0
                did(home, "screen")
            except Exception as e:      # one bad look must not end the day's record
                bad += 1
                if bad > 2:
                    did(home, "screen", failed=plain(e))
        try:
            s._write()
        except Exception:
            pass

    def naming():
        n = 0
        while not stop.wait(4):
            if n == 5:                  # ready before the first search needs them
                try:
                    Trail(home, client)._name([normalize(client.embed(["ready"], kind="plain")[0])])
                    _examples(client, home)
                except Exception:
                    pass
            try:
                s.name_waiting()
            except Exception as e:      # this thread also makes the daily copy: it must not end here
                did(home, "screen", failed=plain(e))
            n += 1
            if n % 900 == 75:           # after five minutes, then hourly: today's copy of the data, if there is none
                with job(home, "copy") as j:
                    before = len(copies(home)), copies(home)[-1:]
                    ensure(home)
                    j.said = "today's copy made" if (len(copies(home)), copies(home)[-1:]) != before else ""
    for f in (looking, naming):
        threading.Thread(target=f, daemon=True, name="dhriti-screen-" + f.__name__).start()
