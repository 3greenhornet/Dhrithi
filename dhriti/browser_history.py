"""The browsers' own history as a second source for the full record (asked for on 2026-12-24).

The live recorder (extension/record_typed.js) can miss something without anybody noticing; the
browser's history cannot be fooled the same way. So the history of every profile of Brave, Chrome
and Edge on this laptop is copied, as it is, into record.sqlite3 (table "history"), every ten
minutes, the first time 30 days back. missed() names the searches it holds and the recorder does not.

Read only: the browser's file is never changed. A private window leaves no history, so there only
the recorder sees anything. Sign-in, bank and payment sites are left out, and of an address only
what was searched is kept (record.address). Nothing of it is sent anywhere or read by Dhriti.
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import tempfile
import threading
import time
from pathlib import Path
from typing import List
from urllib.parse import urlsplit

from .record import MONEY, Record, address, cut

FOLDERS = {"Brave": "BraveSoftware/Brave-Browser/User Data", "Chrome": "Google/Chrome/User Data", "Edge": "Microsoft/Edge/User Data"}
EPOCH = 11644473600         # the browsers count from 1601
EVERY, BACK = 600, 30          # days the first copy goes back
SQL = ("SELECT v.id, v.visit_time/1000000.0-?, u.url, u.title, COALESCE((SELECT k.term FROM keyword_search_terms k WHERE k.url_id=u.id LIMIT 1),''), "
       "v.transition, COALESCE((SELECT f.url FROM visits p JOIN urls f ON f.id=p.url WHERE p.id=COALESCE(NULLIF(v.from_visit,0), {opener})),'') "
       "FROM visits v JOIN urls u ON u.id=v.url WHERE v.visit_time>? ORDER BY v.visit_time")
# a page opened in a new tab names its source as opener_visit; older browsers do not have that column
HOW = {0: "link", 1: "address bar", 2: "bookmark", 5: "search in the address bar", 6: "start page", 7: "form", 8: "reload"}


def opened(transition: int) -> str:
    """How a page was opened, from the browser's own number for it."""
    t = int(transition or 0) & 0xFFFFFFFF
    return "back or forward" if t & 0x01000000 else "redirect" if t & 0xC0000000 and t & 0xFF == 0 and not t & 0x10000000 else HOW.get(t & 0xFF, "other")


def files(base=None) -> List[tuple]:
    base = Path(base or os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local")
    return [(n, f.parent.name, f) for n, d in FOLDERS.items() for f in sorted((base / d).glob("*/History"))]


def collect(rec: Record, base=None) -> dict:
    """Copies what is new. Says how much, and which files could not be read."""
    new, failed = 0, []
    for browser, profile, f in files(base):
        who = f"{browser}, {profile}"
        last = rec.run("SELECT MAX(at) AS t FROM history WHERE who=?", (who,))[0]["t"] or 0
        since = max(last - 60, rec.now() - BACK * 86400, rec.wiped())
        with tempfile.TemporaryDirectory(prefix="dhriti-") as d:       # the browser keeps its own file locked
            try:
                copy = Path(d) / "h"
                shutil.copyfile(f, copy)
                c = sqlite3.connect(copy)
                try:
                    has = "opener_visit" in [x[1] for x in c.execute("PRAGMA table_info(visits)")]
                    rows = c.execute(SQL.format(opener="v.opener_visit" if has else "0"), (EPOCH, (since + EPOCH) * 1e6)).fetchall()
                finally:
                    c.close()
            except (OSError, sqlite3.Error):
                failed.append(who)          # caught in the middle of a write: the next round has it
                continue
        add = []
        for vid, at, url, title, term, how, came in rows:
            host = urlsplit(url).hostname or "" if url.startswith("http") else ""
            if host and host not in ("127.0.0.1", "localhost") and not MONEY.search(host):
                add.append((f"{who}/{vid}/{int(at)}", at, who, cut(term, 6000), cut(title, 300), address(url), opened(how), "" if MONEY.search(urlsplit(came).hostname or "") else address(came)))
        new += rec.many("INSERT OR IGNORE INTO history VALUES (?,?,?,?,?,?,?,?)", add)
    return {"new": new, "failed": failed}


def _same(s: str) -> str:
    return " ".join(str(s).lower().split())


def missed(rec: Record, day: str = "") -> List[dict]:
    """Searches in the browsers' history that the recorder does not have, since it began to record."""
    first = rec.run("SELECT MIN(at) AS t FROM typed WHERE private=0")[0]["t"]
    if first is None:
        return []
    have = {_same(r["text"]) for r in rec.run("SELECT text FROM typed WHERE private=0 UNION SELECT text FROM item WHERE private=0")}
    out, seen = [], set()
    for r in rec.history_on(day):
        t = _same(r["term"])
        if t and r["at"] >= first and t not in have and t not in seen:
            seen.add(t)
            out.append(r)
    return out


def start(home) -> None:
    def go():
        from .record import wanted
        from .tester import TesterStore
        from .works import job
        time.sleep(40)
        while True:
            try:
                lv = TesterStore(home).load()["features"]
                if wanted(lv, False) and lv.get("record_history", "off") == "on":
                    with job(home, "history") as j:
                        n = collect(Record(home))["new"]
                        j.said, j.n = f"{n} visits copied" if n else "", n
            except Exception as e:
                print(f"browser history not read: {type(e).__name__}", flush=True)
            time.sleep(EVERY)
    threading.Thread(target=go, daemon=True, name="dhriti-history").start()
