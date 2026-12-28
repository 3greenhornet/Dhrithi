"""One copy a day of what Dhriti has stored, the last seven kept: <home>/backups/.

It guards against a damaged file, not against a lost laptop: the copies are on the
same disk. (backup.py is the manual copy of the main database, made before a migration.) Models and what can be computed again are left out, and so is the token. The full record (record.py) and the notebook of the observer (observer.py) are not copied either: deleted there means deleted.
"""
from __future__ import annotations

import datetime as _dt
import re
import sqlite3
import tempfile
import threading
import zipfile
from pathlib import Path
from typing import List, Optional

KEEP = 7
SKIP = {".env", "trail_topics.json", "bridge_token", "daemon.lock", "extension_last_seen", "record.sqlite3", "observer.sqlite3", "knowledge.sqlite3", "answers.sqlite3", "requests.sqlite3", "hypotheses.json", "patterns.json", "butler_dialogue.json", "butler_pulse.json"}
NAME = re.compile(r"^dhriti-\d{4}-\d\d-\d\d\.zip$")
_lock = threading.Lock()


def copies(home) -> List[Path]:
    d = Path(home) / "backups"
    return sorted(p for p in d.iterdir() if NAME.match(p.name)) if d.is_dir() else []


def ensure(home, today: Optional[_dt.date] = None) -> Path:
    """Today's copy, made now if there is none."""
    home, today = Path(home), today or _dt.date.today()
    out = home / "backups" / f"dhriti-{today.isoformat()}.zip"
    with _lock:
        if out.exists():
            return out
        out.parent.mkdir(parents=True, exist_ok=True)
        part = out.with_suffix(".part")
        with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED, compresslevel=4) as z:
            for p in sorted(home.iterdir()):
                if not p.is_file() or p.name in SKIP:
                    continue
                if p.suffix == ".sqlite3":
                    copy = Path(tmp) / p.name           # a live database is copied by SQLite itself, never as a file
                    a, b = sqlite3.connect(p.as_uri() + "?mode=ro", uri=True, timeout=20), sqlite3.connect(copy)
                    try:
                        a.backup(b)
                        if p.name == "chats.sqlite3" and "private" in {r[1] for r in b.execute("PRAGMA table_info(conv)")}:      # private chats are in no copy
                            for t in ("unit", "line", "reading"):
                                b.execute(f"DELETE FROM {t} WHERE conv IN (SELECT id FROM conv WHERE private=1)")
                            b.execute("DELETE FROM conv WHERE private=1")
                            b.commit()
                            b.execute("VACUUM")
                    finally:
                        a.close(); b.close()
                    z.write(copy, p.name)
                elif p.name == "commitments.json":
                    # Only promised matters belong in a backup; unkept suggestions may quote raw chats
                    import json as _json
                    try:
                        d = _json.loads(p.read_text(encoding="utf-8"))
                        if isinstance(d, dict) and isinstance(d.get("commitments"), list):
                            d["commitments"] = [c for c in d["commitments"] if c.get("authority") == "promised"]
                            z.writestr(p.name, _json.dumps(d, ensure_ascii=False, indent=1))
                    except (OSError, ValueError):
                        pass
                elif p.suffix in (".json", ".jsonl", ".txt"):
                    z.write(p, p.name)
        part.replace(out)
        for old in copies(home)[:-KEEP]:
            old.unlink()
        return out
