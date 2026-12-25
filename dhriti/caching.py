"""Never pay twice for the same thing, and one diary of what was asked (docs/WORK_LEFT.md, 3).

Two small stores in Dhriti's home, both holding no words of the person:

- `AnswerCache` (<home>/answers.sqlite3): answers of the goal check and the safety check, kept on
  disk by fingerprint. The fingerprint is made of the part, the prompt version, the model and what
  the answer depends on (today's goals, the checked text): change one of them and the old answer
  never fits, so it is asked again. Pruned after 30 days, and emptied by "Finish the teaching"
  (record.py), because a reason the model gave can quote the words it was asked about.

- `Requests` (<home>/requests.sqlite3): the diary of what left the laptop, and the one count that
  all parts share. One row per request: when, which part, which model, how large, how long, whether
  it answered, whether it came from the cache and whether the answer changed anything. Also Groq's
  own remaining-count (from its headers), so a restart does not forget the day's budget. Pruned
  after 90 days. It outlives "Finish the teaching" because it holds no words; it is never in the
  daily copy.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Optional

_lock = threading.Lock()
ANSWERS, REQUESTS = "answers.sqlite3", "requests.sqlite3"
ANSWER_DAYS, DIARY_DAYS = 30, 90
_pruned: dict = {}


def _day(t: float) -> str:
    return _dt.datetime.fromtimestamp(t).date().isoformat()


def _connect(path: Path):
    c = sqlite3.connect(path, timeout=10)
    try:
        c.execute("PRAGMA secure_delete=ON")
        c.execute("PRAGMA journal_mode=WAL")
    except sqlite3.Error:
        pass
    return c


# ------------------------------------------------------------------ answers
class AnswerCache:
    """Answers of the checks, on disk, by fingerprint. get() -> dict | None."""

    def __init__(self, home):
        self.home = Path(home)
        self.path = self.home / ANSWERS

    def _key(self, part: str, version: str, model: str, context: str) -> str:
        return hashlib.sha256("|".join((part, version, model, context)).encode()).hexdigest()

    def get(self, part: str, version: str, model: str, context: str) -> Optional[dict]:
        """context: what the answer depends on (the goals, the checked text) - never stored as words."""
        if not self.path.exists():
            return None
        k = self._key(part, version, model, context)
        with _lock:
            c = _connect(self.path)
            try:
                row = c.execute("SELECT answer FROM answer WHERE fp=?", (k,)).fetchone()
                return json.loads(row[0]) if row else None
            except (sqlite3.Error, ValueError):
                return None
            finally:
                c.close()

    def put(self, part: str, version: str, model: str, context: str, answer: dict) -> None:
        if not isinstance(answer, dict) or not answer:
            return
        k = self._key(part, version, model, context)
        with _lock:
            c = _connect(self.path)
            try:
                c.execute("CREATE TABLE IF NOT EXISTS answer (fp TEXT PRIMARY KEY, at REAL, part TEXT, model TEXT, answer TEXT)")
                c.execute("INSERT OR REPLACE INTO answer VALUES (?,?,?,?,?)", (k, time.time(), part, model,
                          json.dumps(answer, ensure_ascii=False)))
                c.commit()
            except sqlite3.Error:
                pass                     # a cache that cannot write is no reason to stop for
            finally:
                c.close()

    def prune(self, now: Optional[float] = None) -> int:
        """Entries older than ANSWER_DAYS, once a day at most."""
        now = time.time() if now is None else now
        if _pruned.get(str(self.path)) == _day(now):
            return 0
        _pruned[str(self.path)] = _day(now)
        if not self.path.exists():
            return 0
        with _lock:
            c = _connect(self.path)
            try:
                n = c.execute("DELETE FROM answer WHERE at<?", (now - ANSWER_DAYS * 86400,)).rowcount
                c.commit()
                return max(n, 0)
            except sqlite3.Error:
                return 0
            finally:
                c.close()

    def wipe(self) -> int:
        """Every answer out, overwritten: "Finish the teaching" calls this (record.py)."""
        if not self.path.exists():
            return 0
        with _lock:
            c = _connect(self.path)
            try:
                n = c.execute("DELETE FROM answer").rowcount
                c.commit()
                c.execute("VACUUM")
                c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                return max(n, 0)
            except sqlite3.Error:
                return 0
            finally:
                c.close()


# ------------------------------------------------------------------ requests
class Requests:
    """One diary of every request that left the laptop, and the day's budget that survives a restart."""

    def __init__(self, home):
        self.home = Path(home)
        self.path = self.home / REQUESTS

    def _run(self, sql: str, args=()):
        with _lock:
            c = _connect(self.path)
            try:
                c.execute("CREATE TABLE IF NOT EXISTS request (at REAL, date TEXT, part TEXT, model TEXT, chars INTEGER,"
                          " ms INTEGER, ok INTEGER, cached INTEGER, changed INTEGER)")
                c.execute("CREATE INDEX IF NOT EXISTS request_day ON request (date, model)")
                out = c.execute(sql, args).fetchall()
                c.commit()
                return out
            finally:
                c.close()

    def sent(self, part: str, model: str, chars: int, ms: int = 0, ok: bool = True, cached: bool = False, changed: bool = False) -> None:
        """One request went out (or came from the cache). Never raises: the diary must not stand in the way."""
        try:
            now = time.time()
            self._run("INSERT INTO request VALUES (?,?,?,?,?,?,?,?,?)", (now, _day(now), part[:20], model[:40], int(chars), int(ms), int(bool(ok)), int(bool(cached)), int(bool(changed))))
            self.prune(now)
        except sqlite3.Error:
            pass

    def count(self, model: Optional[str] = None, date: Optional[str] = None) -> int:
        """How many requests left today, all parts together (or one model's). A cache hit is no request."""
        if not self.path.exists():
            return 0
        try:
            day, sql = date or _day(time.time()), "SELECT COUNT(*) FROM request WHERE date=? AND ok=1 AND cached=0"
            if model:
                sql += " AND model=?"
            return (self._run(sql, (day, model) if model else (day,)) or [(0,)])[0][0]
        except sqlite3.Error:
            return 0

    def tally(self, date: Optional[str] = None) -> dict:
        """{"parts": {part: {"n", "chars", "ms", "ok", "cached", "changed"}}, "models": {model: n}, "all": n} of one day."""
        out = {"parts": {}, "models": {}, "all": 0}
        if not self.path.exists():
            return out
        try:
            day = date or _day(time.time())
            for part, n, chars, ms, ok, cached, changed in self._run(
                    "SELECT part, COUNT(*), SUM(chars), SUM(ms), SUM(ok), SUM(cached), SUM(changed) FROM request WHERE date=? GROUP BY part", (day,)):
                out["parts"][part] = {"n": n, "chars": chars or 0, "ms": ms or 0, "ok": ok or 0, "cached": cached or 0, "changed": changed or 0}
            for model, n in self._run("SELECT model, COUNT(*) FROM request WHERE date=? AND ok=1 AND cached=0 GROUP BY model", (day,)):
                out["models"][model] = n
            out["all"] = sum(out["models"].values())
        except sqlite3.Error:
            pass
        return out

    # -------------------------------------------------- Groq's own count, kept over restarts
    def seen_left(self, model: str, left: int, limit: int, at: Optional[float] = None) -> None:
        try:
            now = time.time() if at is None else at
            self._run("CREATE TABLE IF NOT EXISTS leftover (model TEXT PRIMARY KEY, seen REAL, remains INTEGER, allowed INTEGER)")
            self._run("INSERT OR REPLACE INTO leftover VALUES (?,?,?,?)", (model[:40], now, int(left), int(limit)))
        except sqlite3.Error:
            pass

    def left_of(self, model: str) -> Optional[tuple]:
        """(requests left, allowed a day, when seen) of the model, also before the first request of this run."""
        if not self.path.exists():
            return None
        try:
            row = self._run("SELECT remains, allowed, seen FROM leftover WHERE model=?", (model[:40],))
            return tuple(row[0]) if row else None
        except sqlite3.Error:
            return None

    def prune(self, now: Optional[float] = None) -> None:
        now = time.time() if now is None else now
        if _pruned.get(str(self.path) + ":d") == _day(now):
            return
        _pruned[str(self.path) + ":d"] = _day(now)
        if not self.path.exists():
            return
        try:
            self._run("DELETE FROM request WHERE at<?", (now - DIARY_DAYS * 86400,))
        except sqlite3.Error:
            pass
