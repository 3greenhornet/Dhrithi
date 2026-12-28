"""Central search and deletion for Dhrithi's locally retained activity.

The hub is deliberately a view over the existing stores, not a second activity
database. Deleting an item follows its links into Record, Trail, Observer and
saved AI chats; stale derived readings and daily copies are invalidated too.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import sqlite3
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

MAX_RESULTS = 250
MAX_DELETE_RESULTS = 100000


def _day_bounds(day: str) -> Tuple[float, float]:
    d = _dt.date.fromisoformat(day)
    a = _dt.datetime.combine(d, _dt.time()).timestamp()
    b = _dt.datetime.combine(d + _dt.timedelta(days=1), _dt.time()).timestamp()
    return a, b


class DataHub:
    """Search every retained activity surface and delete through one cascade."""

    def __init__(self, home):
        self.home = Path(home)
        self._record_ids: Set[str] = set()
        self._redaction_ids: Set[str] = set()
        self._history_ids: Set[str] = set()
        self._trail_ids: Set[str] = set()
        self._chat_ids: Set[str] = set()
        self._chat_convs: Set[str] = set()
        self._parking_ids: Set[str] = set()
        self._screen_ids: Set[str] = set()
        self._content_ids: Set[str] = set()
        self._phrases: Set[str] = set()

    def _rows(self, filename: str, sql: str, args=()) -> List[dict]:
        path = self.home / filename
        if not path.is_file():
            return []
        try:
            con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
            con.row_factory = sqlite3.Row
            try:
                return [dict(r) for r in con.execute(sql, args).fetchall()]
            finally:
                con.close()
        except sqlite3.Error:
            return []

    @staticmethod
    def _where(day: str, private: bool, query: str, column_names: Iterable[str]):
        clauses, args = [], []
        if day:
            a, b = _day_bounds(day)
            clauses.append("at>=? AND at<?")
            args.extend((a, b))
        # include_private widens the search to both ordinary and private rows.
        if not private:
            clauses.append("private=0")
        if query:
            cols = [c for c in column_names if re.fullmatch(r"[a-z_]+", c)]
            clauses.append("(" + " OR ".join(f"COALESCE({c},'') LIKE ? ESCAPE '\\'" for c in cols) + ")")
            args.extend(["%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"] * len(cols))
        return " AND ".join(clauses), args

    def _ensure_parking_provenance(self) -> None:
        """Add a private flag without guessing the provenance of legacy parked rows."""
        path = self.home / "dhriti.sqlite3"
        if not path.is_file():
            return
        con = sqlite3.connect(path, timeout=5)
        try:
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "parking_lot" not in tables:
                return
            cols = {r[1] for r in con.execute("PRAGMA table_info(parking_lot)")}
            if "private" not in cols:
                con.execute("ALTER TABLE parking_lot ADD COLUMN private INTEGER")
                con.commit()
        finally:
            con.close()

    def search(self, query: str = "", day: str = "", include_private: bool = False, limit: int = MAX_RESULTS) -> dict:
        self._ensure_parking_provenance()
        query = " ".join(str(query or "").split())[:240]
        day = str(day or "")[:10]
        if day:
            _day_bounds(day)  # reject an invalid date rather than silently broadening the search
        limit = max(1, min(MAX_DELETE_RESULTS, int(limit or MAX_RESULTS)))
        found: Dict[Tuple[str, str], dict] = {}
        try:
            from .redact import Redactions, placeholder as redaction_placeholder
            redactions = Redactions(self.home).all()
        except Exception:
            redactions = {}
            redaction_placeholder = lambda surface="", place="": "Deleted entry"
        # Redactions are a display policy shared with the timeline and project
        # views. Keep a bounded lookup of source records for chat-unit matching.
        redacted_items = {}
        redacted_item_meta = {}
        ids = list(redactions)
        for offset in range(0, len(ids), 800):
            chunk = ids[offset:offset + 800]
            marks = ",".join("?" for _ in chunk)
            for item in self._rows(
                "record.sqlite3",
                f"SELECT id,at,private,surface,place,text,entry FROM item WHERE id IN ({marks}) OR entry IN ({marks})",
                tuple(chunk) + tuple(chunk),
            ):
                raw_id = str(item["id"])
                redacted_items[raw_id] = item
                redacted_item_meta[raw_id] = redactions.get(str(item.get("entry") or "")) or redactions.get(raw_id)

        def redacted_label(meta):
            return str(meta.get("label") or redaction_placeholder(meta.get("surface", ""), meta.get("place", "")))

        def add(kind, ident, at, private, label, detail, source, **extra):
            ident = str(ident or "")
            if not ident:
                return
            key = (kind, ident)
            row = found.get(key)
            if row is None:
                row = {"kind": kind, "id": ident, "at": float(at or 0), "private": bool(private),
                       "label": str(label or "Activity")[:240], "detail": str(detail or "")[:240],
                       "sources": [source]}
                row.update(extra)
                found[key] = row
            elif source not in row["sources"]:
                row["sources"].append(source)

        where, args = self._where(day, include_private, query, ("text", "title", "place", "url"))
        item_rows = self._rows("record.sqlite3",
            f"SELECT id,at,private,surface,place,text,title,url,hidden,entry FROM item WHERE {where} ORDER BY at DESC LIMIT ?",
            (*args, limit))
        item_by_id = {}
        item_by_entry = {}
        for r in item_rows:
            item_by_id[r["id"]] = r
            if r.get("entry"):
                item_by_entry[r["entry"]] = r
            meta = redacted_item_meta.get(str(r["id"]))
            hidden = bool(r.get("hidden")) or bool(meta)
            label = redacted_label(meta) if meta else (
                "Hidden activity (content not displayed)" if hidden
                else (r.get("text") or r.get("title") or r.get("place") or r.get("surface"))
            )
            detail = "Redacted by you" if meta else (
                (r.get("surface") or "recorded activity") if hidden
                else ((r.get("surface") or "recorded activity") + ((" · " + r.get("place", "")) if r.get("place") else ""))
            )
            add("record", r["id"], r["at"], r["private"], label, detail,
                "Record", linked_entry=r.get("entry") or "", hidden=hidden, redacted=bool(meta))

        where, args = self._where(day, include_private, query, ("text", "title", "host", "url", "how", "browser"))
        try:
            from .blocklist import load as _load_blocklist
            from .word_rules import in_site as _in_site, in_text as _in_text
            listed = _load_blocklist(self.home)
            protected_words = [*listed.get("words", []), *listed.get("risky", []), *listed.get("ideas", [])]
            hidden_typed = lambda text, host: _in_text(text, protected_words) or _in_site(host, protected_words)
        except Exception:
            hidden_typed = lambda text, host: False
        for r in self._rows("record.sqlite3",
            f"SELECT id,at,private,browser,host,how,text,url,title FROM typed WHERE {where} ORDER BY at DESC LIMIT ?",
            (*args, limit)):
            meta = redactions.get(str(r["id"]))
            hidden = hidden_typed(" ".join(str(r.get(k) or "") for k in ("text", "title", "url")), str(r.get("host") or "")) or bool(meta)
            label = redacted_label(meta) if meta else (
                "Hidden typed activity (content not displayed)" if hidden else (r.get("text") or "Typed activity")
            )
            detail = "Redacted by you" if meta else (
                "Typed and sent" if hidden else ("Typed and sent" + ((" · " + r.get("host", "")) if r.get("host") else ""))
            )
            add("typed", r["id"], r["at"], r["private"], label, detail,
                "Typed record", hidden=hidden, redacted=bool(meta))

        where, args = self._where(day, include_private, query, ("label", "title", "came", "url", "how", "browser", "detail"))
        for r in self._rows("record.sqlite3",
            f"SELECT id,at,private,browser,how,label,came,url,title,detail FROM moves WHERE {where} ORDER BY at DESC LIMIT ?",
            (*args, limit)):
            try:
                detail_text = json.dumps(r.get("detail") or {}, ensure_ascii=False)
                hidden_move = hidden_typed(" ".join(str(r.get(k) or "") for k in ("label", "title", "came", "url", "how", "browser")) + " " + detail_text,
                                           str(r.get("url") or "").split("//")[-1].split("/")[0])
            except Exception:
                hidden_move = False
            meta = redactions.get(str(r["id"]))
            hidden_move = hidden_move or bool(meta)
            label = redacted_label(meta) if meta else (
                "Hidden navigation activity (content not displayed)" if hidden_move
                else (r.get("label") or r.get("title") or r.get("how") or "Navigation")
            )
            detail = "Redacted by you" if meta else (
                "Navigation record" if hidden_move
                else (r.get("browser", "") + ((" · " + r.get("url", "")) if r.get("url") else ""))
            )
            add("move", r["id"], r["at"], r["private"], label, detail,
                "Navigation record", hidden=hidden_move, redacted=bool(meta))

        # Browser-history imports are stored separately from captured page visits.
        # That table has no private column, so only apply its own date/text filters.
        history_clauses, history_args = [], []
        if day:
            start, end = _day_bounds(day)
            history_clauses.append("at>=? AND at<?")
            history_args.extend((start, end))
        if query:
            history_cols = ("who", "term", "title", "url", "how", "came")
            history_clauses.append("(" + " OR ".join(f"COALESCE({c},'') LIKE ? ESCAPE '\\'" for c in history_cols) + ")")
            escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            history_args.extend(["%" + escaped + "%"] * len(history_cols))
        history_where = " AND ".join(history_clauses) or "1=1"
        for r in self._rows("record.sqlite3",
            f"SELECT id,at,who,term,title,url,how,came FROM history WHERE {history_where} ORDER BY at DESC LIMIT ?",
            (*history_args, limit)):
            meta = redactions.get(str(r["id"]))
            add("history", r["id"], r["at"], False,
                redacted_label(meta) if meta else (r.get("term") or r.get("title") or "Browser-history record"),
                "Redacted by you" if meta else ("Browser history copy" + ((" · " + r.get("who", "")) if r.get("who") else "")),
                "Browser history", history_url="" if meta else (r.get("url") or ""),
                hidden=bool(meta), redacted=bool(meta))

        # Persisted Trail rows are ordinary-window only. Private Trail rows live
        # in Trail's short-lived in-memory list and never enter this SQLite table.
        trail_clauses, trail_args = [], []
        if day:
            start, end = _day_bounds(day)
            trail_clauses.append("at>=? AND at<?")
            trail_args.extend((start, end))
        if query:
            trail_cols = ("topic", "label", "title", "goal", "said", "place", "surface")
            trail_clauses.append("(" + " OR ".join(f"COALESCE({c},'') LIKE ? ESCAPE '\\'" for c in trail_cols) + ")")
            escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            trail_args.extend(["%" + escaped + "%"] * len(trail_cols))
        trail_where = " AND ".join(trail_clauses) or "1=1"
        trail_rows = self._rows("trail.sqlite3",
            f"SELECT id,at,topic,label,title,goal,said,place,surface,chat FROM trail WHERE {trail_where} ORDER BY at DESC LIMIT ?",
            (*trail_args, limit))
        for r in trail_rows:
            meta = redactions.get(str(r["id"]))
            linked = item_by_entry.get(r["id"])
            if linked:
                row = found.get(("record", linked["id"]))
                if row:
                    if "Trail" not in row["sources"]:
                        row["sources"].append("Trail")
                    if meta:
                        row["label"] = redacted_label(meta)
                        row["detail"] = "Redacted by you"
                        row["hidden"] = True
                        row["redacted"] = True
                continue
            add("trail", r["id"], r["at"], False,
                redacted_label(meta) if meta else (r.get("label") or r.get("title") or r.get("topic") or "Trail entry"),
                "Redacted by you" if meta else ((r.get("surface") or "") + ((" · " + r.get("place", "")) if r.get("place") else "")),
                "Trail", chat_conversation=r.get("chat") or "", hidden=bool(meta), redacted=bool(meta))
        if include_private:
            # Private Trail is short-lived memory only; expose it only on an
            # explicit private-data search and allow individual deletion.
            try:
                from .trail import Trail
                for r in Trail(self.home)._last(True, limit):
                    at = float(r.get("at") or 0)
                    if day and not (_day_bounds(day)[0] <= at < _day_bounds(day)[1]):
                        continue
                    label = r.get("label") or r.get("title") or r.get("topic") or "Private Trail entry"
                    detail = (r.get("surface") or "") + ((" · " + r.get("place", "")) if r.get("place") else "")
                    if query and query.casefold() not in (str(label) + " " + str(detail)).casefold():
                        continue
                    meta = redactions.get(str(r.get("id")))
                    add("trail", r.get("id"), at, True,
                        redacted_label(meta) if meta else label,
                        "Redacted by you" if meta else detail, "Private Trail",
                        window_status="private", hidden=bool(meta), redacted=bool(meta))
            except Exception:
                pass

        where, args = self._where(day, include_private, query, ("text", "surface", "kind", "url"))
        for r in self._rows("observer.sqlite3",
            f"SELECT id,at,private,kind,surface,text,url FROM step WHERE {where} ORDER BY at DESC LIMIT ?",
            (*args, limit)):
            meta = redacted_item_meta.get(str(r["id"])) or redactions.get(str(r["id"]))
            if ("record", r["id"]) in found:
                row = found[("record", r["id"])]
                if "Observer" not in row["sources"]:
                    row["sources"].append("Observer")
                if meta:
                    row["label"] = redacted_label(meta)
                    row["detail"] = "Redacted by you"
                    row["hidden"] = True
                    row["redacted"] = True
                continue
            add("observer", r["id"], r["at"], r["private"],
                redacted_label(meta) if meta else (r.get("text") or "Observed activity"),
                "Redacted by you" if meta else (r.get("surface") or r.get("kind") or "Observer notebook"),
                "Observer", hidden=bool(meta), redacted=bool(meta))

        # The latest Observer interpretation is a retained item in its own right.
        # It is not the source activity: deleting it must not delete its steps.
        thought_clauses = ["COALESCE(s.private,0)=0",
                           "t.rowid=(SELECT t2.rowid FROM thought t2 WHERE t2.line=t.line ORDER BY t2.at DESC,t2.rowid DESC LIMIT 1)"]
        thought_args = []
        if day:
            start, end = _day_bounds(day)
            thought_clauses.append("t.at>=? AND t.at<?")
            thought_args.extend((start, end))
        if query:
            thought_clauses.append("(COALESCE(t.seems,'') LIKE ? OR COALESCE(t.others,'') LIKE ? OR COALESCE(s.text,'') LIKE ?)")
            thought_args.extend(["%" + query + "%"] * 3)
        thought_where = " AND ".join(thought_clauses)
        for r in self._rows("observer.sqlite3",
            "SELECT t.line AS id,t.at,t.seems,t.sure,t.others,t.by,s.text AS source_text "
            "FROM thought t JOIN step s ON s.id=t.line WHERE " + thought_where +
            " ORDER BY t.at DESC LIMIT ?", (*thought_args, limit)):
            if str(r["id"]) in redactions or str(r["id"]) in redacted_item_meta:
                continue
            label = str(r.get("seems") or "").strip() or "Observer interpretation"
            detail = "Observer interpretation · " + str(r.get("by") or "unknown")
            if r.get("sure"):
                detail += " · " + str(r["sure"])
            add("observer_thought", r["id"], r["at"], False, label, detail,
                "Thoughts", source_line=r["id"])

        # Long-term interest summaries survive the expiry of their source steps.
        # They contain recurring words and counts, not the original searches,
        # page titles or URLs. They can be removed independently by interest ID.
        if not day:
            for r in self._rows("observer.sqlite3", "SELECT id,what FROM kept ORDER BY id LIMIT ?", (limit,)):
                raw = str(r.get("what") or "")
                if query and query.casefold() not in raw.casefold():
                    continue
                try:
                    kept = json.loads(raw)
                    words = kept.get("words") or {}
                    names = sorted((str(w) for w in words), key=lambda w: (-int(words.get(w, 0)), w))[:6]
                    first, last = float(kept.get("first") or 0), float(kept.get("last") or 0)
                    seen_days = len(kept.get("days") or {})
                    step_count = int(kept.get("n") or 0)
                except (ValueError, TypeError, AttributeError):
                    names, first, last, seen_days, step_count = [], 0.0, 0.0, 0, 0
                label = " · ".join(names) if names else "Recurring-interest memory"
                detail = f"Long-term Observer memory · {seen_days} days · {step_count} steps"
                add("observer_memory", r["id"], last, False, label, detail,
                    "Observer memory", first_seen=first, window_status="ordinary")

        # Screen-time stores generic private-window markers only; it never keeps
        # private page titles, site names or URLs.
        screen_clauses, screen_args = [], []
        if day:
            a, b = _day_bounds(day)
            screen_clauses.append("start>=? AND start<?")
            screen_args.extend((a, b))
        if not include_private:
            screen_clauses.append("COALESCE(topic,'')<>'Private window'")
        if query:
            screen_cols = ("app", "site", "topic", "kind")
            screen_clauses.append("(" + " OR ".join(f"COALESCE({c},'') LIKE ?" for c in screen_cols) + ")")
            screen_args.extend(["%" + query + "%"] * len(screen_cols))
        screen_sql = " AND ".join(screen_clauses) or "1=1"
        for r in self._rows("screen.sqlite3",
            f"SELECT id,start,end,app,site,topic,kind FROM span WHERE {screen_sql} ORDER BY start DESC LIMIT ?",
            (*screen_args, limit)):
            private_span = str(r.get("topic") or "") == "Private window"
            label = "Private-window screen-time segment" if private_span else (r.get("topic") or r.get("site") or r.get("app") or "Screen-time segment")
            detail = "Private window · site and title were not retained" if private_span else str(r.get("app") or "")
            add("screen_time", r["id"], r["start"], private_span, label, detail, "Screen time",
                window_status="private" if private_span else "ordinary")

        # Hidden guard cache content is retained separately. It has no window
        # provenance, so the words are searchable for deletion but never displayed.
        content_rows = self._rows("guard_content.sqlite3",
            "SELECT id,created_at,expires_at,thread_id,site,kind,body,meta FROM content ORDER BY created_at DESC LIMIT ?",
            (limit,))
        for r in content_rows:
            created = str(r.get("created_at") or "")
            try:
                parsed = _dt.datetime.fromisoformat(created.replace("Z", "+00:00"))
                at = parsed.timestamp()
                local_day = parsed.astimezone().date().isoformat()
            except ValueError:
                at, local_day = 0.0, created[:10]
            if day and local_day != day:
                continue
            blob = " ".join(str(r.get(k) or "") for k in ("body", "meta", "site", "thread_id", "kind"))
            if query and query.casefold() not in blob.casefold():
                continue
            add("content_cache", r["id"], at, False, "Hidden guard-cache content (not displayed)",
                "Guard cache · window type not recorded", "Guard content cache",
                hidden=True, window_status="unknown")

        # Legacy parking-lot records have no window provenance. New records are
        # tagged ordinary, while NULL rows remain searchable and explicitly unknown.
        parking_rows = self._rows("dhriti.sqlite3",
            "SELECT id,created_at,question,source,kind,private FROM parking_lot ORDER BY created_at DESC LIMIT ?",
            (limit,))
        for r in parking_rows:
            created = str(r.get("created_at") or "")
            try:
                parsed = _dt.datetime.fromisoformat(created.replace("Z", "+00:00"))
                at = parsed.timestamp()
                local_day = parsed.astimezone().date().isoformat()
            except ValueError:
                at, local_day = 0.0, created[:10]
            if day and local_day != day:
                continue
            if r.get("private") == 1 and not include_private:
                continue
            question = str(r.get("question") or "")
            candidate = question + " " + str(r.get("source") or "") + " " + str(r.get("kind") or "")
            if query and query.casefold() not in candidate.casefold():
                continue
            try:
                hidden_parking = hidden_typed(question, "")
            except Exception:
                hidden_parking = False
            scope = "unknown" if r.get("private") is None else ("private" if r.get("private") else "ordinary")
            add("parking", r["id"], at, bool(r.get("private")),
                "Hidden parked thought (content not displayed)" if hidden_parking else (question or "Parked thought"),
                "Parked thought · content not displayed" if hidden_parking else ("Parked " + str(r.get("kind") or "question")),
                "Parked thoughts", hidden=hidden_parking, window_status=scope)

        where, args = self._where(day, include_private, query, ("q", "a", "place"))
        for r in self._rows("chats.sqlite3",
            "SELECT u.id,u.at,u.q,u.a,u.hidden,u.conv,c.private,c.place FROM unit u JOIN conv c ON c.id=u.conv WHERE "
            + where.replace("private", "c.private") + " ORDER BY u.at DESC LIMIT ?",
            (*args, limit)):
            meta = None
            question = str(r.get("q") or "")
            for raw in redacted_items.values():
                if (str(raw.get("text") or "") == question
                        and bool(raw.get("private")) == bool(r["private"])
                        and abs(float(raw.get("at") or 0) - float(r["at"] or 0)) < 900):
                    meta = redacted_item_meta.get(str(raw["id"]))
                    if meta:
                        break
            hidden = bool(r.get("hidden")) or bool(meta)
            add("chat_message", r["id"], r["at"], r["private"],
                redacted_label(meta) if meta else ("Hidden AI exchange (content not displayed)" if hidden else question or "AI exchange"),
                "Redacted by you" if meta else (r.get("place") or "Saved AI chat"), "AI chats",
                chat_conversation=r["conv"], hidden=hidden, redacted=bool(meta))

        dialogue_file = self.home / "butler_dialogue.json"
        if dialogue_file.is_file():
            try:
                dialogue = json.loads(dialogue_file.read_text(encoding="utf-8"))
                for m in dialogue.get("messages", []):
                    if include_private or not m.get("private"):
                        text = str(m.get("text") or "")
                        if (not query or query.casefold() in text.casefold()) and (not day or _dt.date.fromtimestamp(float(m.get("at") or 0)).isoformat() == day):
                            add("butler_message", m.get("id"), m.get("at"), bool(m.get("private")), text[:220], "Butler conversation", "Butler")
            except (OSError, ValueError, TypeError):
                pass

        rows = sorted(found.values(), key=lambda r: r["at"], reverse=True)[:limit]
        return {"ok": True, "query": query, "day": day, "include_private": bool(include_private),
                "results": rows, "count": len(rows), "limit": limit,
                "notice": "This removes Dhrithi's local copy and its derived readings. It cannot delete the original search, chat or page from the external website or browser history."}

    def _trail_row(self, eid: str) -> Optional[dict]:
        rows = self._rows("trail.sqlite3", "SELECT * FROM trail WHERE id=?", (eid,))
        return rows[0] if rows else None

    def _drop_linked_chat(self, trail_row: Optional[dict], text: str = "") -> int:
        if not (self.home / "chats.sqlite3").exists():
            return 0
        from .chats import Chats
        ch = Chats(self.home)
        conv = str((trail_row or {}).get("chat") or "")
        if not conv:
            return 0
        h = ch._h(text) if text else ""
        units = ch.run("SELECT id,conv,q FROM unit WHERE conv=?" + (" AND h=?" if h else ""), (conv, h) if h else (conv,))
        for u in units:
            self._chat_ids.add(str(u["id"]))
            if u.get("q"):
                self._phrases.add(str(u["q"]))
            ch.drop(u["id"])
        return len(units)

    def _restore_redaction(self, ident: str) -> None:
        try:
            from .redact import Redactions
            self._redaction_ids.add(str(ident))
            Redactions(self.home).restore(str(ident))
        except Exception:
            pass

    def _delete_record(self, iid: str) -> dict:
        from .record import Record
        r = Record(self.home)
        rows = r.run("SELECT id,at,private,surface,text,entry FROM item WHERE id=?", (iid,))
        if not rows:
            # An Observer step may outlive the raw record it was derived from.
            from .observer import Observer
            Observer(self.home).forget(sid=iid)
            self._restore_redaction(iid)
            return {"deleted": 0, "sources": ["Observer"]}
        item = rows[0]
        trail_row = self._trail_row(str(item.get("entry") or "")) if item.get("entry") else None
        self._drop_linked_chat(trail_row, str(item.get("text") or ""))
        if item.get("entry"):
            self._trail_ids.add(str(item["entry"]))
            from .trail import Trail
            trail = Trail(self.home)
            trail.drop(str(item["entry"]))
            try:
                trail._run("DELETE FROM ask WHERE root=?", (str(item["entry"]),))
            except Exception:
                pass
        self._record_ids.add(iid)
        if item.get("text"):
            self._phrases.add(str(item["text"]))
        deleted = r.forget(iid, drop_chats=False)
        self._restore_redaction(iid)
        if item.get("entry"):
            self._restore_redaction(str(item["entry"]))
        return {"deleted": int(deleted), "sources": ["Record", "Observer"] + (["Trail"] if item.get("entry") else [])}

    def delete(self, kind: str, ident: str, private: bool = False, finalize: bool = True) -> dict:
        kind, ident = str(kind or ""), str(ident or "")[:160]
        if kind == "record":
            result = self._delete_record(ident)
        elif kind == "observer":
            result = self._delete_record(ident)
            if not result["deleted"]:
                from .observer import Observer
                Observer(self.home).forget(sid=ident)
        elif kind == "observer_thought":
            from .observer import Observer
            count = Observer(self.home).forget_thought(ident)
            if not count:
                raise ValueError("That Observer interpretation is no longer here.")
            result = {"deleted": count, "sources": ["Observer interpretations", "Readings"]}
        elif kind == "observer_memory":
            from .observer import Observer
            count = Observer(self.home).forget_interest(ident)
            if not count:
                raise ValueError("That retained interest summary is no longer here.")
            result = {"deleted": count, "sources": ["Observer long-term memory"]}
        elif kind in ("typed", "move"):
            from .record import Record
            r = Record(self.home)
            rows = r.run("SELECT id,text FROM typed WHERE id=?" if kind == "typed" else "SELECT id,label AS text FROM moves WHERE id=?", (ident,))
            self._record_ids.add(ident)
            self._restore_redaction(ident)
            if rows and rows[0].get("text"):
                self._phrases.add(str(rows[0]["text"]))
            # The ID selects one typed/move row. Passing private=True here would
            # invoke Record.forget's whole-private-window purge, not delete one row.
            result = {"deleted": r.forget(ident, drop_chats=False), "sources": ["Record"]}
        elif kind == "history":
            from .record import Record
            rec = Record(self.home)
            rows = rec.run("SELECT id,term,title,url FROM history WHERE id=?", (ident,))
            if not rows:
                raise ValueError("That browser-history record is no longer here.")
            self._history_ids.add(ident)
            self._restore_redaction(ident)
            self._phrases.update(str(rows[0].get(k) or "") for k in ("term", "title", "url") if rows[0].get(k))
            rec.run("DELETE FROM history WHERE id=?", (ident,))
            result = {"deleted": 1, "sources": ["Browser history copy", "Record"]}
        elif kind == "parking":
            self._restore_redaction(ident)
            db = self.home / "dhriti.sqlite3"
            rows = self._rows("dhriti.sqlite3", "SELECT id,question FROM parking_lot WHERE id=?", (ident,))
            if not db.is_file() or not rows:
                raise ValueError("That parked thought is no longer here.")
            self._parking_ids.add(ident)
            if rows[0].get("question"):
                self._phrases.add(str(rows[0]["question"]))
            con = sqlite3.connect(db, timeout=10)
            try:
                con.execute("PRAGMA secure_delete=ON")
                con.execute("DELETE FROM parking_lot WHERE id=?", (ident,))
                con.commit()
                con.execute("VACUUM")
            finally:
                con.close()
            result = {"deleted": 1, "sources": ["Parked thoughts"]}
        elif kind == "content_cache":
            self._restore_redaction(ident)
            db = self.home / "guard_content.sqlite3"
            rows = self._rows("guard_content.sqlite3", "SELECT id,body,meta FROM content WHERE id=?", (ident,))
            if not db.is_file() or not rows:
                raise ValueError("That cached content is no longer here.")
            self._content_ids.add(ident)
            self._phrases.update(str(rows[0].get(k) or "") for k in ("body", "meta") if rows[0].get(k))
            result = {"deleted": 1, "sources": ["Guard content cache"]}
        elif kind == "screen_time":
            db = self.home / "screen.sqlite3"
            if not db.is_file():
                raise ValueError("That screen-time entry is no longer here.")
            con = sqlite3.connect(db, timeout=10)
            try:
                con.execute("PRAGMA secure_delete=ON")
                cur = con.execute("DELETE FROM span WHERE id=?", (ident,))
                if not cur.rowcount:
                    raise ValueError("That screen-time entry is no longer here.")
                con.commit()
                con.execute("VACUUM")
            finally:
                con.close()
            self._screen_ids.add(ident)
            self._restore_redaction(ident)
            result = {"deleted": 1, "sources": ["Screen time"]}
        elif kind == "trail":
            row = self._trail_row(ident)
            from .trail import Trail
            trail = Trail(self.home)
            private_row = None if row else trail._get(ident, True)
            if not row and not private_row:
                raise ValueError("That Trail entry is no longer here.")
            from .record import Record
            r = Record(self.home)
            iid = r.of(ident)
            if iid:
                result = self._delete_record(iid)
            else:
                result = {"deleted": 1, "sources": ["Trail"]}
            trail.drop(ident)
            self._restore_redaction(ident)
            try:
                trail._run("DELETE FROM ask WHERE root=?", (ident,))
            except Exception:
                pass
            self._trail_ids.add(ident)
            if row and row.get("chat"):
                conv = str(row["chat"])
                if (self.home / "chats.sqlite3").exists() and row.get("h"):
                    from .chats import Chats
                    ch = Chats(self.home)
                    units = ch.run("SELECT id,q,at FROM unit WHERE conv=? AND h=?", (conv, row["h"]))
                    for u in units:
                        self._chat_ids.add(str(u["id"]))
                        if u.get("q"):
                            self._phrases.add(str(u["q"]))
                        from .record import Record
                        for m in Record(self.home).run(
                            "SELECT id FROM item WHERE private=? AND surface='chat' AND text=? AND ABS(at-?)<900",
                            (int(bool(row.get("private"))), u["q"], u["at"])) if u.get("q") else []:
                            self._delete_record(m["id"])
                        ch.drop(u["id"])
            result["sources"] = list(dict.fromkeys(result["sources"] + ["AI chats", "Trail"]))
        elif kind == "chat_message":
            from .chats import Chats
            from .record import Record
            ch = Chats(self.home)
            units = ch.run("SELECT u.id,u.conv,u.at,u.q,u.hidden,c.private FROM unit u JOIN conv c ON c.id=u.conv WHERE u.id=?", (ident,))
            if not units:
                raise ValueError("That saved AI exchange is no longer here.")
            u = units[0]
            self._chat_ids.add(ident)
            if u.get("q"):
                self._phrases.add(str(u["q"]))
                # The raw record keeps the corresponding user question separately. Match the nearest same question.
                matches = Record(self.home).run(
                    "SELECT id,entry FROM item WHERE private=? AND surface='chat' AND text=? AND ABS(at-?)<900 ORDER BY ABS(at-?) LIMIT 1",
                    (int(bool(u.get("private"))), u["q"], u["at"], u["at"]))
                if matches:
                    self._delete_record(matches[0]["id"])
                    if matches[0].get("entry"):
                        self._trail_ids.add(matches[0]["entry"])
            from .observer import Observer
            Observer(self.home).forget_chat(
                str(u["conv"]), text=str(u.get("q") or ""),
                at=float(u["at"]), private=bool(u.get("private")),
            )
            ch.drop(ident)
            result = {"deleted": 1, "sources": ["AI chats", "Record", "Observer"]}
        elif kind == "chat_conversation":
            from .chats import Chats
            ch = Chats(self.home)
            units = ch.run("SELECT u.id,u.at,u.q,c.private FROM unit u JOIN conv c ON c.id=u.conv WHERE u.conv=?", (ident,))
            if not units and not ch.run("SELECT id FROM conv WHERE id=?", (ident,)):
                raise ValueError("That saved AI conversation is no longer here.")
            for u in units:
                self._chat_ids.add(u["id"])
                if u.get("q"):
                    self._phrases.add(str(u["q"]))
            self._chat_convs.add(ident)
            n = ch.forget(ident)
            # The trail is a parallel view of this conversation; erase every
            # linked entry so it cannot continue to tell the same story.
            from .trail import Trail
            tr = Trail(self.home)
            trail_ids = [x["id"] for x in tr._run("SELECT id FROM trail WHERE chat=?", (ident,))]
            for tid in trail_ids:
                self._trail_ids.add(str(tid))
                tr.drop(str(tid))
                tr._run("DELETE FROM ask WHERE root=?", (tid,))
            # The Observer also keeps one step per chat exchange. Remove those
            # even when the raw recorder row was already absent.
            from .observer import Observer
            Observer(self.home).forget_chat(ident)
            # Remove corresponding raw question records and Trail links, if present.
            from .record import Record
            for u in units:
                matches = Record(self.home).run(
                    "SELECT id,entry FROM item WHERE surface='chat' AND private=? AND text=? AND ABS(at-?)<900",
                    (int(bool(u.get("private"))), u["q"], u["at"])) if u.get("q") else []
                for m in matches:
                    self._delete_record(m["id"])
            result = {"deleted": n, "sources": ["AI chats", "Record", "Trail", "Observer"]}
        elif kind == "butler_message":
            result = self._delete_butler_message(ident)
        elif kind == "butler_history":
            p = self.home / "butler_dialogue.json"
            try:
                old = json.loads(p.read_text(encoding="utf-8")).get("messages", [])
            except (OSError, ValueError, TypeError):
                old = []
            self._chat_ids.update(str(m.get("id") or m.get("turn") or "") for m in old)
            self._phrases.update(str(m.get("text") or "") for m in old if m.get("text"))
            p.unlink(missing_ok=True)
            pulse = self.home / "butler_pulse.json"
            try:
                state = json.loads(pulse.read_text(encoding="utf-8"))
                state["last_remark"] = ""
                pulse.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
            except (OSError, ValueError, TypeError):
                pass
            result = {"deleted": len(old), "sources": ["Butler"]}
        elif kind == "day":
            return self.delete_day(ident, private=private)
        elif kind == "private":
            self._private_only = True
            # Collect redaction keys before private records are erased. The
            # markers are only display metadata, but must not linger in backups.
            private_redaction_ids = set()
            record_db = self.home / "record.sqlite3"
            if record_db.is_file():
                con = sqlite3.connect(record_db, timeout=10)
                try:
                    tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                    for table in ("item", "typed", "moves"):
                        if table in tables and "private" in {r[1] for r in con.execute(f'PRAGMA table_info("{table}")')}:
                            if table == "item":
                                private_redaction_ids.update(str(r[0]) for r in con.execute("SELECT id FROM item WHERE private=1"))
                                private_redaction_ids.update(str(r[0]) for r in con.execute("SELECT entry FROM item WHERE private=1 AND entry<>''"))
                            else:
                                private_redaction_ids.update(str(r[0]) for r in con.execute(f'SELECT id FROM "{table}" WHERE private=1'))
                finally:
                    con.close()
            observer_db = self.home / "observer.sqlite3"
            if observer_db.is_file():
                con = sqlite3.connect(observer_db, timeout=10)
                try:
                    private_redaction_ids.update(str(r[0]) for r in con.execute("SELECT id FROM step WHERE private=1"))
                finally:
                    con.close()
            try:
                from .trail import Trail
                private_redaction_ids.update(str(r.get("id")) for r in Trail(self.home)._last(True, 40) if r.get("id"))
            except Exception:
                pass
            for redacted_id in private_redaction_ids:
                self._restore_redaction(redacted_id)
            # These rows deliberately contain no page title or URL for private windows.
            screen_db = self.home / "screen.sqlite3"
            private_screen_deleted = 0
            if screen_db.is_file():
                con = sqlite3.connect(screen_db, timeout=10)
                try:
                    private_ids = [r[0] for r in con.execute("SELECT id FROM span WHERE topic='Private window'")]
                    self._screen_ids.update(str(x) for x in private_ids)
                    con.execute("PRAGMA secure_delete=ON")
                    cur = con.execute("DELETE FROM span WHERE topic='Private window'")
                    private_screen_deleted = cur.rowcount
                    con.commit()
                    con.execute("VACUUM")
                finally:
                    con.close()
            private_parking_deleted = 0
            unclassified_parking = 0
            main_db = self.home / "dhriti.sqlite3"
            if main_db.is_file():
                con = sqlite3.connect(main_db, timeout=10)
                try:
                    cols = {r[1] for r in con.execute("PRAGMA table_info(parking_lot)")}
                    if "private" in cols:
                        unclassified_parking = con.execute("SELECT COUNT(*) FROM parking_lot WHERE private IS NULL").fetchone()[0]
                        private_rows = con.execute("SELECT id,question FROM parking_lot WHERE private=1").fetchall()
                        self._parking_ids.update(str(row[0]) for row in private_rows)
                        self._phrases.update(str(row[1]) for row in private_rows if row[1])
                        con.execute("PRAGMA secure_delete=ON")
                        cur = con.execute("DELETE FROM parking_lot WHERE private=1")
                        private_parking_deleted = cur.rowcount
                        con.commit()
                        con.execute("VACUUM")
                finally:
                    con.close()
            from .record import Record
            from .chats import Chats
            from .observer import Observer
            n = Record(self.home).forget(private=True, drop_chats=False)
            Chats(self.home).forget_private()
            Observer(self.home).forget(private=True)
            from .trail import Trail
            private_trail_deleted = Trail(self.home).forget_private()
            dialogue = self.home / "butler_dialogue.json"
            try:
                data = json.loads(dialogue.read_text(encoding="utf-8"))
                old = data.get("messages", [])
                keep = [m for m in old if not m.get("private")]
                removed = [m for m in old if m.get("private")]
                data["messages"] = keep
                dialogue.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
                self._chat_ids.update(str(m.get("id") or m.get("turn") or "") for m in removed)
                self._phrases.update(str(m.get("text") or "") for m in removed if m.get("text"))
                if removed:
                    pulse = self.home / "butler_pulse.json"
                    try:
                        st = json.loads(pulse.read_text(encoding="utf-8"))
                        if any(str(m.get("text") or "") == str(st.get("last_remark") or "") for m in removed):
                            st["last_remark"] = ""
                            pulse.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
                    except (OSError, ValueError, TypeError):
                        pass
            except (OSError, ValueError, TypeError):
                pass
            unclassified_content_cache = 0
            cache_db = self.home / "guard_content.sqlite3"
            if cache_db.is_file():
                con = sqlite3.connect(cache_db, timeout=10)
                try:
                    unclassified_content_cache = con.execute("SELECT COUNT(*) FROM content").fetchone()[0]
                finally:
                    con.close()
            result = {"deleted": n + private_parking_deleted + private_screen_deleted + private_trail_deleted,
                      "record_deleted": n, "parking_deleted": private_parking_deleted,
                      "screen_time_deleted": private_screen_deleted, "trail_memory_deleted": private_trail_deleted,
                      "unclassified_parking": unclassified_parking,
                      "unclassified_content_cache": unclassified_content_cache,
                      "sources": ["Record", "AI chats", "Trail", "Observer", "Butler", "Parked thoughts", "Private-window screen-time spans"]}
        elif kind == "all":
            # Preserve stable IDs before Record.finish() empties the live recorder.
            # Older daily ZIPs can still contain record.sqlite3 even though new
            # backups deliberately omit it; _purge_backups uses these IDs there.
            record_db = self.home / "record.sqlite3"
            if record_db.is_file():
                con = sqlite3.connect(record_db, timeout=10)
                try:
                    tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                    for table in ("item", "typed", "moves"):
                        if table in tables:
                            self._record_ids.update(str(r[0]) for r in con.execute(f'SELECT id FROM "{table}"'))
                    if "history" in tables:
                        self._history_ids.update(str(r[0]) for r in con.execute("SELECT id FROM history"))
                finally:
                    con.close()
            # These retained stores are outside Record.finish()'s raw-record set.
            parking_deleted = screen_deleted = 0
            main_db = self.home / "dhriti.sqlite3"
            if main_db.is_file():
                con = sqlite3.connect(main_db, timeout=10)
                try:
                    cols = {r[1] for r in con.execute("PRAGMA table_info(parking_lot)")}
                    if "id" in cols:
                        self._parking_ids.update(str(r[0]) for r in con.execute("SELECT id FROM parking_lot"))
                        con.execute("PRAGMA secure_delete=ON")
                        cur = con.execute("DELETE FROM parking_lot")
                        parking_deleted = cur.rowcount
                        con.commit()
                        con.execute("VACUUM")
                finally:
                    con.close()
            screen_db = self.home / "screen.sqlite3"
            if screen_db.is_file():
                con = sqlite3.connect(screen_db, timeout=10)
                try:
                    self._screen_ids.update(str(r[0]) for r in con.execute("SELECT id FROM span"))
                    con.execute("PRAGMA secure_delete=ON")
                    cur = con.execute("DELETE FROM span")
                    screen_deleted = cur.rowcount
                    con.commit()
                    con.execute("VACUUM")
                finally:
                    con.close()
            from .record import Record
            from .tester import TesterStore
            from .trail import Trail
            trail_deleted = Trail(self.home).forget_all()
            for feature in ("full_record", "record_private", "record_history", "chat_record",
                            "observer", "screen_time", "springboard", "checklist_overlay",
                            "focus_search", "chat_guard", "youtube_rabbit_hole", "trail_links"):
                try:
                    TesterStore(self.home).set_level(feature, "off", "central data deletion")
                except ValueError:
                    # A protected switch may require its own challenge; the data
                    # deletion still completes, and the receipt names the stores cleared.
                    pass
            finish = Record(self.home).finish()
            finish_count = sum(v for k, v in finish.items() if isinstance(v, int) and k != "copies")
            result = {"deleted": finish_count + parking_deleted + screen_deleted + trail_deleted,
                      "finish": finish, "parking_deleted": parking_deleted,
                      "screen_time_deleted": screen_deleted, "trail_memory_deleted": trail_deleted,
                      "sources": ["Record", "AI chats", "Trail", "Observer", "Butler",
                                  "Guard content cache", "Parked thoughts", "Screen time", "daily copies"]}
        else:
            raise ValueError("Unknown activity type. Refresh the search and try again.")
        if finalize:
            self._invalidate_derived()
            self._purge_backups()
        return {"ok": True, **result, "removed_from": list(dict.fromkeys(result.get("sources", [])))}

    def _delete_butler_message(self, ident: str) -> dict:
        path = self.home / "butler_dialogue.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise ValueError("That Butler message is no longer here.")
        old = data.get("messages", [])
        removed = [m for m in old if str(m.get("id")) == ident or str(m.get("turn")) == ident]
        keep = [m for m in old if str(m.get("id")) != ident and str(m.get("turn")) != ident]
        if len(keep) == len(old):
            raise ValueError("That Butler message is no longer here.")
        path.write_text(json.dumps({"messages": keep[-80:]}, ensure_ascii=False, indent=2), encoding="utf-8")
        self._chat_ids.add(ident)
        self._phrases.update(str(m.get("text") or "") for m in removed if m.get("text"))
        pulse = self.home / "butler_pulse.json"
        try:
            state = json.loads(pulse.read_text(encoding="utf-8"))
            if any(str(m.get("text") or "") == str(state.get("last_remark") or "") for m in removed):
                state["last_remark"] = ""
                pulse.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        except (OSError, ValueError, TypeError):
            pass
        return {"deleted": len(old) - len(keep), "sources": ["Butler"]}

    def delete_day(self, day: str, private: bool = False) -> dict:
        if not day:
            raise ValueError("Choose a day to delete.")
        rows = self.search(day=day, include_private=private, limit=MAX_DELETE_RESULTS)["results"]
        if len(rows) >= MAX_DELETE_RESULTS:
            raise ValueError("This day has more than 100,000 retained entries; narrow the deletion by source first.")
        # Delete source records first so linked Trail/Observer rows follow the same cascade.
        order = {"record": 0, "typed": 1, "move": 2, "history": 3, "chat_message": 4, "parking": 5, "screen_time": 6, "content_cache": 7, "trail": 8, "observer": 9, "butler_message": 10}
        removed, sources = 0, []
        for row in sorted(rows, key=lambda x: order.get(x["kind"], 9)):
            try:
                r = self.delete(row["kind"], row["id"], private=row["private"], finalize=False)
                removed += int(r.get("deleted", 0))
                sources.extend(r.get("sources", []))
            except ValueError:
                pass
        self._invalidate_derived()
        self._purge_backups()
        return {"ok": True, "deleted": removed, "day": day, "sources": list(dict.fromkeys(sources))}

    def _invalidate_derived(self) -> None:
        from .caching import AnswerCache
        try:
            AnswerCache(self.home).wipe()
        except Exception:
            pass
        # These module-level caches retain vectors, model verdicts and shadow
        # events after their source rows are removed. Clear them together so an
        # open browser tab cannot resurrect a stale reading.
        try:
            from . import focus as _focus
            _focus._vec_cache.clear()
            _focus._llm_cache.clear()
        except Exception:
            pass
        try:
            from . import bridge as _bridge
            with _bridge._SHADOW_LOCK:
                _bridge._SHADOW_PIPE = None
                _bridge._SHADOW_LOG.clear()
                _bridge._SHADOW_LAST_TEXT = ""
                _bridge._SHADOW_LAST_VEC.clear()
                _bridge._SHADOW_LOADED = True
                _bridge._shadow_persist(self.home)
        except Exception:
            pass
        needles = {x.casefold() for x in self._phrases if len(x.strip()) >= 8}
        needles |= {x.casefold() for x in self._record_ids | self._history_ids | self._trail_ids | self._chat_ids | self._chat_convs | self._parking_ids | self._screen_ids | self._content_ids}
        cache_db = self.home / "guard_content.sqlite3"
        if cache_db.is_file():
            con = sqlite3.connect(cache_db, timeout=10)
            try:
                tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if "content" in tables:
                    cols = {r[1] for r in con.execute("PRAGMA table_info(content)")}
                    con.execute("PRAGMA secure_delete=ON")
                    if self._content_ids:
                        marks = ",".join("?" for _ in self._content_ids)
                        con.execute(f"DELETE FROM content WHERE id IN ({marks})", tuple(int(x) for x in self._content_ids))
                    if "body" in cols and self._phrases:
                        clause = " OR ".join('"body" LIKE ?' for _ in self._phrases)
                        con.execute("DELETE FROM content WHERE " + clause, tuple("%" + p + "%" for p in self._phrases))
                    if "meta" in cols and self._phrases:
                        clause = " OR ".join('"meta" LIKE ?' for _ in self._phrases)
                        con.execute("DELETE FROM content WHERE " + clause, tuple("%" + p + "%" for p in self._phrases))
                if "kv" in tables and self._phrases:
                    clause = " OR ".join('"value" LIKE ?' for _ in self._phrases)
                    con.execute("DELETE FROM kv WHERE " + clause, tuple("%" + p + "%" for p in self._phrases))
                con.commit()
                # ContentStore may keep a live connection open; checkpoint the WAL
                # without requiring an exclusive VACUUM of that shared database.
                try:
                    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                except sqlite3.Error:
                    pass
            finally:
                con.close()
        # The live evaluation log is an activity-derived store, not only an archive entry.
        main_db = self.home / "dhriti.sqlite3"
        if main_db.is_file() and needles:
            con = sqlite3.connect(main_db, timeout=10)
            try:
                tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if "query_eval_log" in tables:
                    cols = [r[1] for r in con.execute("PRAGMA table_info(query_eval_log)") if re.fullmatch(r"[A-Za-z_]+", r[1])]
                    text_cols = [c for c in cols if any(w in c.lower() for w in ("query", "text", "prompt"))]
                    if text_cols:
                        clause = " OR ".join(f'CAST("{c}" AS TEXT) LIKE ?' for c in text_cols)
                        con.execute("PRAGMA secure_delete=ON")
                        con.execute("DELETE FROM query_eval_log WHERE " + clause, tuple("%" + p + "%" for p in needles))
                        con.commit()
                        con.execute("VACUUM")
            finally:
                con.close()
        for name in ("hypotheses.json", "patterns.json", "observer_labels.json", "tester_watch.jsonl"):
            path = self.home / name
            if not path.is_file():
                continue
            try:
                if path.suffix == ".jsonl":
                    lines = path.read_text(encoding="utf-8").splitlines()
                    path.write_text("\n".join(line for line in lines if not any(n in line.casefold() for n in needles)) + ("\n" if lines else ""), encoding="utf-8")
                else:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    def clean(value):
                        if isinstance(value, dict):
                            return {k: clean(v) for k, v in value.items() if not any(n in json.dumps(v, ensure_ascii=False).casefold() for n in needles)}
                        if isinstance(value, list):
                            return [clean(v) for v in value if not any(n in json.dumps(v, ensure_ascii=False).casefold() for n in needles)]
                        return value
                    path.write_text(json.dumps(clean(data), ensure_ascii=False, indent=2), encoding="utf-8")
            except (OSError, ValueError, TypeError):
                path.unlink(missing_ok=True)

    def _purge_backups(self) -> None:
        if not any((self._record_ids, self._redaction_ids, self._history_ids, self._trail_ids, self._chat_ids, self._chat_convs, self._parking_ids, self._screen_ids, self._content_ids, self._phrases)) and not getattr(self, "_private_only", False):
            return
        backups = self.home / "backups"
        if not backups.is_dir():
            return
        phrases = [x for x in self._phrases if len(x.strip()) >= 8]
        for archive in backups.glob("dhriti-????-??-??.zip"):
            temp = archive.with_suffix(".rewrite")
            try:
                with zipfile.ZipFile(archive, "r") as src, zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED, compresslevel=4) as dst:
                    for info in src.infolist():
                        raw = src.read(info.filename)
                        if info.filename in ("record.sqlite3", "chats.sqlite3", "trail.sqlite3", "dhriti.sqlite3", "screen.sqlite3", "guard_content.sqlite3"):
                            raw = self._rewrite_backup_db(info.filename, raw, phrases)
                        elif info.filename == "redactions.json":
                            try:
                                data = json.loads(raw.decode("utf-8"))
                                for redacted_id in self._redaction_ids:
                                    data.pop(redacted_id, None)
                                raw = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
                            except (ValueError, UnicodeDecodeError, TypeError):
                                raw = b"{}"
                        elif info.filename == "shadow_state.json":
                            raw = json.dumps({"last_text": "", "recent": []}, ensure_ascii=False).encode("utf-8")
                        elif info.filename == "butler_dialogue.json":
                            try:
                                data = json.loads(raw.decode("utf-8"))
                                ids = self._chat_ids | self._trail_ids | self._record_ids
                                data["messages"] = [m for m in data.get("messages", [])
                                                    if (not getattr(self, "_private_only", False) or not m.get("private"))
                                                    and str(m.get("id")) not in ids and str(m.get("turn")) not in ids
                                                    and not any(p and p.casefold() in str(m.get("text") or "").casefold() for p in phrases)]
                                raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
                            except (ValueError, UnicodeDecodeError, TypeError):
                                raw = b'{"messages":[]}'
                        elif info.filename == "butler_pulse.json" and (phrases or getattr(self, "_private_only", False)):
                            try:
                                data = json.loads(raw.decode("utf-8"))
                                if getattr(self, "_private_only", False) or any(p and p.casefold() in str(data.get("last_remark") or "").casefold() for p in phrases):
                                    data["last_remark"] = ""
                                raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
                            except (ValueError, UnicodeDecodeError, TypeError):
                                raw = b"{}"
                        dst.writestr(info, raw)
                os.replace(temp, archive)
            except (OSError, zipfile.BadZipFile, sqlite3.Error):
                temp.unlink(missing_ok=True)

    def _rewrite_backup_db(self, name: str, raw: bytes, phrases: List[str]) -> bytes:
        with tempfile.NamedTemporaryFile(suffix=".sqlite3", delete=False) as f:
            f.write(raw)
            path = Path(f.name)
        try:
            con = sqlite3.connect(path, timeout=10)
            try:
                con.execute("PRAGMA secure_delete=ON")
                tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if name == "record.sqlite3":
                    # Old daily copies may contain the recorder DB. Scrub selected
                    # IDs there too; never depend on a phrase match for raw records.
                    if getattr(self, "_private_only", False):
                        for table in ("item", "typed", "moves"):
                            if table in tables and "private" in {r[1] for r in con.execute(f'PRAGMA table_info("{table}")')}:
                                con.execute(f'DELETE FROM "{table}" WHERE private=1')
                    for table in ("item", "typed", "moves"):
                        if table in tables and self._record_ids:
                            marks = ",".join("?" for _ in self._record_ids)
                            con.execute(f'DELETE FROM "{table}" WHERE id IN ({marks})', tuple(self._record_ids))
                    if "history" in tables and self._history_ids:
                        marks = ",".join("?" for _ in self._history_ids)
                        con.execute(f"DELETE FROM history WHERE id IN ({marks})", tuple(self._history_ids))
                    if "step" in tables and self._record_ids:
                        marks = ",".join("?" for _ in self._record_ids)
                        con.execute(f"DELETE FROM step WHERE item IN ({marks})", tuple(self._record_ids))
                    if "idea" in tables and self._record_ids:
                        marks = ",".join("?" for _ in self._record_ids)
                        con.execute(f"DELETE FROM idea WHERE row IN ({marks})", tuple(self._record_ids))
                elif name == "chats.sqlite3" and "unit" in tables:
                    if getattr(self, "_private_only", False) and "conv" in tables:
                        for t in ("unit", "line", "reading"):
                            if t in tables:
                                con.execute(f'DELETE FROM "{t}" WHERE conv IN (SELECT id FROM conv WHERE private=1)')
                        con.execute("DELETE FROM conv WHERE private=1")
                    if "gone" in tables:
                        for u in con.execute("SELECT conv,h FROM unit").fetchall():
                            if u[0] in self._chat_convs or u[1] in {hashlib.sha256(re.sub(r"\W+", "", p.lower())[:300].encode()).hexdigest()[:16] for p in phrases}:
                                con.execute("INSERT OR IGNORE INTO gone VALUES (?)", (u[0] + u[1],))
                    if "conv" in tables:
                        for conv in self._chat_convs:
                            for t, key in (("unit", "conv"), ("line", "conv"), ("reading", "conv"), ("conv", "id")):
                                if t in tables:
                                    con.execute(f'DELETE FROM "{t}" WHERE "{key}"=?', (conv,))
                    ids = tuple(self._chat_ids)
                    if ids:
                        marks = ",".join("?" for _ in ids)
                        affected = [r[0] for r in con.execute(f"SELECT DISTINCT conv FROM unit WHERE id IN ({marks})", ids)]
                        con.execute(f"DELETE FROM unit WHERE id IN ({marks})", ids)
                        for conv in affected:
                            for t in ("line", "reading"):
                                if t in tables:
                                    con.execute(f'DELETE FROM "{t}" WHERE conv=?', (conv,))
                elif name == "trail.sqlite3" and "trail" in tables:
                    # Private Trail rows are memory-only and never appear in backups.
                    ids = set(self._trail_ids)
                    for eid in ids:
                        con.execute("UPDATE trail SET parent='' WHERE parent=?", (eid,))
                        con.execute("UPDATE trail SET also='' WHERE also=?", (eid,))
                        con.execute("DELETE FROM trail WHERE id=?", (eid,))
                    if "ask" in tables and ids:
                        marks = ",".join("?" for _ in ids)
                        con.execute(f"DELETE FROM ask WHERE root IN ({marks})", tuple(ids))
                elif name == "screen.sqlite3" and "span" in tables:
                    if getattr(self, "_private_only", False):
                        con.execute("DELETE FROM span WHERE topic='Private window'")
                    if self._screen_ids:
                        marks = ",".join("?" for _ in self._screen_ids)
                        con.execute(f"DELETE FROM span WHERE id IN ({marks})", tuple(self._screen_ids))
                elif name == "guard_content.sqlite3" and "content" in tables:
                    if self._content_ids:
                        marks = ",".join("?" for _ in self._content_ids)
                        con.execute(f"DELETE FROM content WHERE id IN ({marks})", tuple(int(x) for x in self._content_ids))
                    if phrases:
                        clause = " OR ".join('"body" LIKE ? OR "meta" LIKE ?' for _ in phrases)
                        params = tuple(v for p in phrases for v in ("%" + p + "%", "%" + p + "%"))
                        con.execute("DELETE FROM content WHERE " + clause, params)
                    if "kv" in tables and phrases:
                        clause = " OR ".join('"value" LIKE ?' for _ in phrases)
                        con.execute("DELETE FROM kv WHERE " + clause, tuple("%" + p + "%" for p in phrases))
                elif name == "dhriti.sqlite3":
                    if "query_eval_log" in tables and phrases:
                        cols = [r[1] for r in con.execute("PRAGMA table_info(query_eval_log)") if re.fullmatch(r"[A-Za-z_]+", r[1])]
                        text_cols = [c for c in cols if any(w in c.lower() for w in ("query", "text", "prompt"))]
                        if text_cols:
                            clause = " OR ".join(f'CAST("{c}" AS TEXT) LIKE ?' for c in text_cols)
                            con.execute("DELETE FROM query_eval_log WHERE " + clause, tuple("%" + p + "%" for p in phrases))
                    if "parking_lot" in tables:
                        cols = {r[1] for r in con.execute("PRAGMA table_info(parking_lot)")}
                        if "id" in cols and self._parking_ids:
                            marks = ",".join("?" for _ in self._parking_ids)
                            con.execute(f"DELETE FROM parking_lot WHERE id IN ({marks})", tuple(self._parking_ids))
                        if "question" in cols and phrases:
                            clause = " OR ".join('"question" LIKE ?' for _ in phrases)
                            con.execute("DELETE FROM parking_lot WHERE " + clause, tuple("%" + p + "%" for p in phrases))
                        if getattr(self, "_private_only", False) and "private" in cols:
                            con.execute("DELETE FROM parking_lot WHERE private=1")
                con.commit()
                con.execute("VACUUM")
                con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                con.commit()
            finally:
                con.close()
            return path.read_bytes()
        finally:
            path.unlink(missing_ok=True)
