"""What the world knows about two things: a film, then the car that is in it.

Not a model that is asked for its opinion but a copy of the Simple English Wikipedia on this disk, <home>/knowledge.sqlite3
(scripts/build_knowledge.py makes it, about 160 MB). Two texts belong together when a name out of one stands in the
article about the other, and both can be shown. Nothing is sent anywhere, so it also serves private windows.
Without the file everything works as before.

Measured on made-up pairs without a word in common (scripts/check_knowledge.py), inside the observer: 13 of the first
thirty, on which the numbers below were set, 11 of thirty others; alone it finds 1 and 2. Two invented among sixty.
On real days (scripts/replay_observer.py) it is seldom needed and changes nothing: 107 of 119 with and without.
Three rules came from what went wrong there: a word both texts have is no knowledge; one sitting only; no talk.
A language model of 2.5 GB needed 15 to 29 s for a question and 4.4 GB of memory, one of 0.6 GB
ranked the cause worse than comparing meanings does.
"""
from __future__ import annotations

import math
import sqlite3
import threading
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import List, Optional, Tuple

from .links import words

FILE = "knowledge.sqlite3"
CUT, SURE = 5.0, 7.0            # from here on it is a guess worth showing; from here on nothing was invented in either set
COMMON, PLAIN, LOOSE = 4.0, 0.7, 0.75       # a name everybody has; a word that is no name (the encyclopedia writes it small); an article only found by its text
LONGEST, TALK = 14, 7           # words of a text that are looked at; with more telling words than this it is talk, and in talk something always fits
NOBODY: Tuple[float, str, str] = (0.0, "", "")


def key(s: str) -> str:
    """A title as somebody would type it: no accents, no capitals."""
    t = "".join(c for c in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(c))
    return " ".join("".join(c if c.isalnum() else " " for c in t).split())


class Knowledge:
    def __init__(self, path):
        self.db = sqlite3.connect(f"file:{Path(path).as_posix()}?mode=ro", uri=True, check_same_thread=False)
        self.n = self.db.execute("SELECT MAX(id) FROM art").fetchone()[0] or 1
        self.lock = threading.RLock()
        self.weight, self.names, self.about, self.tie = (lru_cache(n)(f) for n, f in ((50_000, self._weight), (4_000, self._names), (4_000, self._about), (20_000, self._tie)))

    def ask(self, sql: str, *args) -> list:
        with self.lock:
            return self.db.execute(sql, args).fetchall()

    def _weight(self, phrase: str) -> float:
        """How much a name says: one that stands in many articles says little."""
        got = self.ask("SELECT COUNT(*) FROM (SELECT rowid FROM f WHERE f MATCH ? LIMIT 20000)", f'"{phrase}"')[0][0]
        return math.log((self.n + 1) / (got + 1)) if got else 0.0

    def _names(self, text: str) -> List[tuple]:
        """[(phrase, its articles, weight)]: the longest names in it that have an article, then the words left over."""
        t, out, used = key(text).split()[:LONGEST], [], set()
        for n in (5, 4, 3, 2, 1):
            for i in range(len(t) - n + 1):
                p = " ".join(t[i:i + n])
                if used & set(range(i, i + n)) or not words(p):
                    continue
                ids = [r[0] for r in self.ask("SELECT id FROM name WHERE key=? LIMIT 5", p)]
                if ids:
                    used |= set(range(i, i + n))
                    w = self.weight(p)
                    out.append((p, ids, w * PLAIN if n == 1 and self.ask("SELECT 1 FROM plain WHERE word=?", p) else w))
        return out + [(w, [], self.weight(w) * PLAIN) for i, w in enumerate(t) if i not in used and words(w)]

    def _about(self, text: str) -> dict:
        """The articles about it: {id: how far they count}."""
        out = {a: 1.0 for _, ids, w in self.names(text) if w >= COMMON for a in ids}
        ws = [w for w in key(text).split()[:LONGEST] if words(w)]
        if ws:
            rare = max(ws, key=self.weight)
            for a, title in self.ask("SELECT f.rowid, (SELECT title FROM art WHERE id=f.rowid) FROM f WHERE f MATCH ? ORDER BY bm25(f, 6, 1) LIMIT 4", " ".join(f'"{w}"' for w in ws)):
                out.setdefault(a, 1.0 if rare in key(title) else LOOSE)
        return out

    def _in(self, a: str, b: str) -> tuple:
        """The most telling name out of a that stands in an article about b."""
        best, of, there = NOBODY, self.about(b), set(key(b).split())
        for p, _, w in self.names(a) if of else ():
            if w <= best[0] or any(x in there for x in words(p)):       # a word both have is no knowledge of the world: links.py weighs that
                continue
            for (r,) in self.ask(f"SELECT rowid FROM f WHERE f MATCH ? AND rowid IN ({','.join(map(str, of))})", f'"{p}"'):
                if w * of[r] > best[0]:
                    best = (w * of[r], p, self.ask("SELECT title FROM art WHERE id=?", r)[0][0])
        return best

    def _tie(self, a: str, b: str) -> tuple:
        """(how strong, the name, the article it stands in)"""
        return NOBODY if max(len(words(a)), len(words(b))) > TALK else max(self._in(a, b), self._in(b, a))


_open: dict = {}


def load(home) -> Optional[Knowledge]:
    p = Path(home) / FILE
    k = str(p)
    if k not in _open and p.exists():
        try:
            _open[k] = Knowledge(p)
        except sqlite3.Error:
            return None
    return _open.get(k)
