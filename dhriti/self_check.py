"""The daily self-check: does Dhriti really do what its switches say?

The browser half (background.js selfCheck) tests its own blocking rules and
sends the results; this half tries the models, the checks, the stored data and
the Windows task with fixed test inputs, never with anything the operator typed.
Something broken twice in a row is told (popup, pill); once may be a program
still starting. Nothing is told while everything works.
"""
from __future__ import annotations

import base64
import datetime as _dt
import json
import os
import random
import sqlite3
import struct
import threading
import time
import urllib.error
import urllib.request
import zlib
from pathlib import Path

NAMES = {
    "list": "Your block list", "address": "Listed words in addresses", "images": "Image search block", "private": "Private windows", "words": "Listed words in searches",
    "model": "Local model", "search": "Search check", "pictures": "Picture check", "trail": "Trail", "data": "Saved data",
    "backup": "Copy of your data", "screen": "Screen time", "online": "Groq connection", "guard": "Windows lock",
}
FROM_BROWSER = ("list", "address", "images", "private")
AGAIN, LATER = 180, 3600        # seconds to the next try: after the first failure, after that
STARTED = time.time()
_lock, _running = threading.Lock(), threading.Event()


def test_picture() -> str:
    """64 x 64 random dots as a PNG data address: new every time, so no remembered answer is used."""
    raw = b"".join(b"\0" + random.randbytes(64 * 3) for _ in range(64))
    part = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    png = b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(raw)) + part(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(png).decode()


class Skip(Exception):
    """Switched off, or it cannot be tested right now."""


class SelfCheck:
    def __init__(self, home: Path, db=None, now=time.time):
        self.home, self.db, self.now = Path(home), db, now
        self.path = self.home / "self_check.json"

    # ------------------------------------------------------------- state
    def _load(self) -> dict:
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save(self, d: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(d), encoding="utf-8")
        tmp.replace(self.path)

    def on(self) -> bool:
        from .tester import TesterStore
        return TesterStore(self.home).load()["features"].get("self_check", "on") == "on"

    def state(self) -> dict:
        from .version import RUNNING
        d, now, on = self._load(), self.now(), self.on()
        rows, at = d.get("results", []), d.get("at", 0)
        bad = [r for r in rows if r["state"] == "bad"]
        same_day = _dt.date.fromtimestamp(at) == _dt.date.fromtimestamp(now) if at else False
        wait = AGAIN if any(r["streak"] < 2 for r in bad) else LATER
        due = not same_day or d.get("version") != RUNNING or (bad and now - at >= wait)
        asked = d.get("asked", 0) > at
        return {"at": at, "results": rows, "tell": [r for r in bad if r["streak"] >= 2] if on else [], "running": _running.is_set(), "on": on,
                "due": not _running.is_set() and (asked or (on and bool(due) and now - STARTED > 90)), "repair": bool(bad)}

    def ask(self) -> None:
        """The operator pressed "Check now": the extension picks it up."""
        with _lock:
            self._save({**self._load(), "asked": self.now()})

    # --------------------------------------------------------------- run
    def start(self, browser: list) -> bool:
        """In the background: the picture model may need a minute to load, longer than a browser request may take."""
        if _running.is_set():
            return False
        _running.set()

        def go():
            try:
                self.run(browser)
            finally:
                _running.clear()
        threading.Thread(target=go, daemon=True).start()
        return True

    def run(self, browser: list) -> dict:
        from .version import RUNNING
        got = {r["id"]: r for r in browser or [] if isinstance(r, dict) and r.get("id") in FROM_BROWSER}
        rows = []
        for i in NAMES:
            if i in FROM_BROWSER:
                r = got.get(i) or {}
                st, say = r.get("state"), str(r.get("say") or "")[:160]
                rows.append((i, st if st in ("ok", "bad", "skip") else "skip", say or "the browser did not report"))
                continue
            if i in ("search", "pictures", "trail") and ("model", "bad") in [r[:2] for r in rows]:
                rows.append((i, "skip", "waits for the local model"))       # one cause, one message
                continue
            try:
                rows.append((i, "ok", getattr(self, "_" + i)()))
            except Skip as s:
                rows.append((i, "skip", str(s)))
            except Broken as b:
                rows.append((i, "bad", str(b)))
            except Exception as x:
                rows.append((i, "bad", f"the test itself failed ({type(x).__name__})"))
        with _lock:
            d = self._load()
            was = {r["id"]: r.get("streak", 0) for r in d.get("results", [])}
            res = [{"id": i, "name": NAMES[i], "state": st, "say": say, "streak": was.get(i, 0) + 1 if st == "bad" else 0} for i, st, say in rows]
            self._save({"at": self.now(), "version": RUNNING, "results": res, "asked": 0})
        from .works import did
        bad = [r["name"] for r in res if r["state"] == "bad"]
        did(self.home, "check", f"{sum(r['state'] == 'ok' for r in res)} things tested, all work" if not bad else "", failed="not right: " + ", ".join(bad) if bad else "")
        return self.state()

    # ------------------------------------------------------------- tests
    def _level(self, fid: str) -> str:
        from .tester import TesterStore
        return TesterStore(self.home).load()["features"].get(fid, "on")

    def _client(self, timeout=25):
        from .semantic import SidecarClient
        return SidecarClient(self.home, timeout=timeout)

    def _embed(self, texts):
        from .semantic import SidecarUnavailable, normalize
        try:
            return [normalize(v) for v in self._client().embed(texts, kind="plain")]
        except SidecarUnavailable:
            raise Broken("the local model does not answer, so searches, chats, videos and pictures are not checked")

    def _words(self) -> str:
        from . import blocklist
        from .intent import IntentService
        words = blocklist.load(self.home)["words"]
        if self._level("block_list") != "on":
            raise Skip("switched off")
        if not words:
            raise Skip("no words on your list")
        svc = IntentService(self.db, None, home=self.home)
        ways = lambda w: [w, "best " + w.upper() + " today", w + "s"] + (["my" + w, w + "city", "www." + w + "city.com"] if w.isalpha() else [])
        missed = sum(any(svc.listed(t)["verdict"] != "block" for t in ways(w)) for w in words)
        if missed:
            raise Broken(f"{missed} of {len(words)} listed words are not recognised in every spelling")
        return f"{len(words)} of {len(words)} words are recognised"

    def _model(self) -> str:
        from .semantic import dot
        a, b, c = self._embed(["how to cook rice", "cooking rice recipe", "history of the railway"])
        if dot(a, b) <= dot(a, c):
            raise Broken("the local model answers, but its answers make no sense")
        return "answers and tells subjects apart"

    def _search(self) -> str:
        from .intent import ADULT_SEEDS, IntentService
        from .semantic import SidecarUnavailable
        if self._level("adult_intent") == "off":
            raise Skip("switched off")
        svc = IntentService(self.db, self._client(), home=self.home)
        svc._llm_on = lambda: False         # local only: a daily test needs no online request
        try:
            caught = sum(svc.check_query(q)["verdict"] == "block" for q in ADULT_SEEDS[:3])
            fine = [svc.check_query(q)["verdict"] for q in ("weather tomorrow", "java interview questions")]
        except SidecarUnavailable:
            raise Broken("searches are not checked: the local model does not answer")
        if caught < 2:
            raise Broken("explicit test searches are let through")
        if "block" in fine:
            raise Broken("a harmless test search would be blocked")
        return "explicit test searches are caught, ordinary ones pass"

    def _pictures(self) -> str:
        if self._level("image_blur") == "off":
            raise Skip("switched off")
        try:
            token = (self.home / "bridge_token").read_text(encoding="utf-8").strip()
            req = urllib.request.Request(f"http://127.0.0.1:{os.environ.get('DHRITI_SIDECAR_PORT', '8765')}/image_check", method="POST",
                                         data=json.dumps({"urls": [test_picture()]}).encode(), headers={"Content-Type": "application/json", "X-Dhriti-Token": token})
            with urllib.request.urlopen(req, timeout=90) as r:
                got = json.loads(r.read()).get("results") or [{}]
        except (OSError, ValueError):
            raise Broken("the picture model does not answer, so pictures are not checked")
        if got[0].get("score") is None:
            raise Broken("the picture model cannot judge a test picture")
        return "a test picture was judged"

    def _trail(self) -> str:
        from .trail import Trail
        if self._level("checklist_overlay") == "off":
            raise Skip("the pill is switched off")
        tr = Trail(self.home, self._client())
        self._embed(["x"])
        from .semantic import normalize
        topic = tr._name([normalize(v) for v in tr.client.embed(["chicken biryani recipe"], kind="plain")])[0][0]
        if topic != "Recipes":
            raise Broken("the trail gives a test search the wrong name")
        tr._last(False, 1)
        return "names a test search correctly"

    def _data(self) -> str:
        n = 0
        for f in ("dhriti.sqlite3", "trail.sqlite3", "chats.sqlite3", "vidura.sqlite3"):
            p = self.home / f
            if not p.exists():
                continue
            c = sqlite3.connect(p.as_uri() + "?mode=ro", uri=True, timeout=10)
            try:
                if c.execute("PRAGMA quick_check(1)").fetchone()[0] != "ok":
                    raise Broken(f"the file {f} is damaged")
            except sqlite3.OperationalError:
                raise Skip("busy just now")
            except sqlite3.DatabaseError:
                raise Broken(f"the file {f} is damaged")
            finally:
                c.close()
            n += 1
        return f"{n} files are intact"

    def _backup(self) -> str:
        import zipfile
        from .daily_copy import KEEP, copies, ensure
        try:
            p = ensure(self.home)
            with zipfile.ZipFile(p) as z:
                if z.testzip() or not z.namelist():
                    raise Broken("today's copy of your data is damaged")
        except (OSError, sqlite3.Error, zipfile.BadZipFile) as x:
            raise Broken(f"your data could not be copied ({type(x).__name__})")
        return f"today's copy is made, {len(copies(self.home))} of the last {KEEP} days kept"

    def _screen(self) -> str:
        from .screen_time import Windows
        if self._level("screen_time") != "on":
            raise Skip("switched off")
        if os.name != "nt":
            raise Skip("only on Windows")
        w = Windows()
        if w.idle() < 0:
            raise Broken("the time without a key or mouse cannot be read")
        w.front()
        return "the window in front can be read"

    def _online(self) -> str:
        from .focus import DEFAULT_ENV_FILE, FocusStore, _env_keys, open_online
        if self._level("trail_links") != "on" and self._level("llm_judge") != "on":
            raise Skip("switched off")
        key = _env_keys(FocusStore(self.home).day()["llm"].get("env_file", DEFAULT_ENV_FILE)).get("GROQ_API_KEY")
        if not key:
            raise Skip("no Groq key, so only the local model is used")
        req = urllib.request.Request("https://api.groq.com/openai/v1/models", headers={"Authorization": f"Bearer {key}", "User-Agent": "dhriti/0.7"})
        try:
            with open_online(req, 9):
                return "your key works"
        except urllib.error.HTTPError as e:
            if e.code == 401:
                raise Broken("Groq refuses your key, so the trail is linked by the local model only")
            raise Skip(f"Groq has a problem just now ({e.code})")
        except OSError:
            raise Skip("Groq could not be reached just now")

    def _guard(self) -> str:
        from .tester import images_policy_status
        g = images_policy_status().get("guard") or {}
        if not g.get("installed"):
            raise Skip("not installed")
        if not g.get("running"):
            raise Broken("the Windows lock has stopped updating")
        return "running"


class Broken(Exception):
    """Said to the operator as it is."""
