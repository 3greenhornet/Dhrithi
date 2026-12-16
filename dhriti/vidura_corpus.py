"""Dhriti Vidura Corpus & Topic Tree Storage (D-096).

Maintains a dedicated separate SQLite database (`vidura.sqlite3`) for mutable
content, bookmarks, YouTube metadata, FTS5 lexical index, and hierarchical
topic nodes (rows with parent_id, NOT dynamic schema columns).
Keeps immutable dhriti.sqlite3 isolated and protected.
"""

from __future__ import annotations

import json
import sqlite3
import time
import uuid
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple


class ViduraCorpus:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        # Safer journal mode for Windows NTFS (D-041)
        conn.execute("PRAGMA journal_mode=DELETE;")
        return conn

    def _init_db(self):
        with self._get_conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS content_item (
                    id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,          -- 'video', 'article', 'tool', 'reference'
                    source TEXT NOT NULL,        -- 'youtube', 'chrome_bookmarks', 'manual'
                    external_id TEXT,
                    url TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT,
                    duration_s INTEGER DEFAULT 0,
                    saved_at TEXT NOT NULL,
                    event_count INTEGER DEFAULT 0,
                    status TEXT DEFAULT 'unopened' -- 'unopened', 'in_progress', 'completed', 'archived'
                );

                CREATE TABLE IF NOT EXISTS topic_node (
                    id TEXT PRIMARY KEY,
                    parent_id TEXT,
                    label TEXT NOT NULL,
                    depth INTEGER DEFAULT 0,
                    item_count INTEGER DEFAULT 0,
                    FOREIGN KEY(parent_id) REFERENCES topic_node(id)
                );

                CREATE TABLE IF NOT EXISTS item_topic (
                    item_id TEXT NOT NULL,
                    node_id TEXT NOT NULL,
                    confidence REAL DEFAULT 1.0,
                    assigned_by TEXT DEFAULT 'rule',
                    PRIMARY KEY(item_id, node_id),
                    FOREIGN KEY(item_id) REFERENCES content_item(id),
                    FOREIGN KEY(node_id) REFERENCES topic_node(id)
                );

                CREATE VIRTUAL TABLE IF NOT EXISTS content_fts USING fts5(
                    title, description, url, content=content_item, content_rowid=rowid
                );

                -- Triggers to sync FTS5 table
                CREATE TRIGGER IF NOT EXISTS content_ai AFTER INSERT ON content_item BEGIN
                    INSERT INTO content_fts(rowid, title, description, url)
                    VALUES (new.rowid, new.title, new.description, new.url);
                END;

                CREATE TRIGGER IF NOT EXISTS content_ad AFTER DELETE ON content_item BEGIN
                    INSERT INTO content_fts(content_fts, rowid, title, description, url)
                    VALUES('delete', old.rowid, old.title, old.description, old.url);
                END;

                CREATE TRIGGER IF NOT EXISTS content_au AFTER UPDATE ON content_item BEGIN
                    INSERT INTO content_fts(content_fts, rowid, title, description, url)
                    VALUES('delete', old.rowid, old.title, old.description, old.url);
                    INSERT INTO content_fts(rowid, title, description, url)
                    VALUES (new.rowid, new.title, new.description, new.url);
                END;
            """)

    def add_item(
        self,
        url: str,
        title: str,
        kind: str = "article",
        source: str = "manual",
        description: str = "",
        duration_s: int = 0,
        external_id: Optional[str] = None,
        topic_labels: Optional[List[str]] = None
    ) -> str:
        """Add or update an item in the corpus with deduplication."""
        saved_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        with self._get_conn() as conn:
            # Check for existing duplicate by external_id or url (Package I deduplication)
            if external_id:
                cur = conn.execute(
                    "SELECT id FROM content_item WHERE source=? AND external_id=?",
                    (source, external_id)
                )
                existing = cur.fetchone()
                if existing:
                    return str(existing["id"])

            cur = conn.execute("SELECT id FROM content_item WHERE url=?", (url,))
            existing = cur.fetchone()
            if existing:
                return str(existing["id"])

            item_id = str(uuid.uuid4())
            conn.execute(
                """INSERT INTO content_item
                   (id, kind, source, external_id, url, title, description, duration_s, saved_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (item_id, kind, source, external_id, url, title, description, duration_s, saved_at)
            )
            if topic_labels:
                for lbl in topic_labels:
                    node_id = self._ensure_topic(conn, lbl)
                    conn.execute(
                        "INSERT OR IGNORE INTO item_topic (item_id, node_id) VALUES (?, ?)",
                        (item_id, node_id)
                    )
                    conn.execute("UPDATE topic_node SET item_count = item_count + 1 WHERE id = ?", (node_id,))
        return item_id

    def ensure_topic(self, label: str, parent_label: Optional[str] = None) -> str:
        """Public helper to create or retrieve a hierarchical topic node."""
        with self._get_conn() as conn:
            return self._ensure_topic(conn, label, parent_label)

    def _ensure_topic(self, conn: sqlite3.Connection, label: str, parent_label: Optional[str] = None) -> str:
        cur = conn.execute("SELECT id FROM topic_node WHERE lower(label) = lower(?)", (label.strip(),))
        row = cur.fetchone()
        if row:
            return row["id"]
        parent_id = None
        depth = 0
        if parent_label:
            parent_id = self._ensure_topic(conn, parent_label)
            p_row = conn.execute("SELECT depth FROM topic_node WHERE id = ?", (parent_id,)).fetchone()
            depth = (p_row["depth"] + 1) if p_row else 1
        node_id = str(uuid.uuid4())
        conn.execute(
            "INSERT INTO topic_node (id, parent_id, label, depth, item_count) VALUES (?, ?, ?, ?, 0)",
            (node_id, parent_id, label.strip(), depth)
        )
        return node_id

    def search(self, query_text: str, limit: int = 20) -> List[Dict[str, Any]]:
        """Instant BM25 full-text search over titles, descriptions, and URLs."""
        with self._get_conn() as conn:
            # Escape FTS special chars
            clean_q = "".join(c for c in query_text if c.isalnum() or c.isspace()).strip()
            if not clean_q:
                cur = conn.execute("SELECT * FROM content_item ORDER BY saved_at DESC LIMIT ?", (limit,))
            else:
                cur = conn.execute(
                    """SELECT c.* FROM content_item c
                       JOIN content_fts f ON c.rowid = f.rowid
                       WHERE content_fts MATCH ?
                       ORDER BY bm25(content_fts) LIMIT ?""",
                    (f"{clean_q}*", limit)
                )
            return [dict(r) for r in cur.fetchall()]

    def get_topic_tree(self, limit: int = 30) -> List[Dict[str, Any]]:
        """Roll-up query over topic hierarchy, returning top buckets with children."""
        with self._get_conn() as conn:
            roots = conn.execute(
                "SELECT * FROM topic_node WHERE parent_id IS NULL ORDER BY item_count DESC LIMIT ?",
                (limit,)
            ).fetchall()
            out = []
            for r in roots:
                children = conn.execute(
                    "SELECT * FROM topic_node WHERE parent_id = ? ORDER BY item_count DESC",
                    (r["id"],)
                ).fetchall()
                out.append({
                    "id": r["id"],
                    "label": r["label"],
                    "item_count": r["item_count"],
                    "children": [{"id": c["id"], "label": c["label"], "item_count": c["item_count"]} for c in children]
                })
            return out

    def ingest_bookmarks_json(self, json_data_or_path: Any) -> int:
        """Ingest Chrome/Edge Bookmarks JSON file directly (zero OAuth, zero API)."""
        data = None
        if isinstance(json_data_or_path, (str, Path)) and Path(str(json_data_or_path)).exists():
            with open(str(json_data_or_path), "r", encoding="utf-8") as f:
                data = json.load(f)
        elif isinstance(json_data_or_path, str):
            data = json.loads(json_data_or_path)
        elif isinstance(json_data_or_path, dict):
            data = json_data_or_path

        if not data or "roots" not in data:
            return 0

        count = 0
        items_to_insert = []

        def traverse(node, folder_path):
            nonlocal count
            if not isinstance(node, dict):
                return
            ntype = node.get("type")
            name = node.get("name", "Untitled")
            if ntype == "url":
                url = node.get("url", "")
                if url.startswith("http"):
                    # Detect tool vs reference vs article
                    kind = "tool" if any(w in name.lower() for w in ("calculator", "timer", "speech", "tool", "regex", "convert")) else "article"
                    items_to_insert.append((url, name, kind, "chrome_bookmarks", folder_path))
                    count += 1
            elif ntype == "folder" or "children" in node:
                next_path = f"{folder_path}/{name}" if folder_path else name
                for ch in node.get("children", []):
                    traverse(ch, next_path)

        for root_name in ("bookmark_bar", "other", "synced"):
            if root_name in data["roots"]:
                traverse(data["roots"][root_name], "")

        for url, name, kind, source, folder in items_to_insert:
            tags = [p for p in folder.split("/") if p and p.lower() not in ("bookmarks", "bookmark_bar")]
            self.add_item(url=url, title=name, kind=kind, source=source, topic_labels=tags)

        return count

    def ingest_youtube_playlist_json(self, json_data_or_path: Any, source: str = "youtube_watch_later") -> int:
        """Ingest yt-dlp playlist JSON dump (Watch Later, Liked, or channel playlist)."""
        data = None
        if isinstance(json_data_or_path, (str, Path)) and Path(str(json_data_or_path)).exists():
            with open(str(json_data_or_path), "r", encoding="utf-8") as f:
                data = json.load(f)
        elif isinstance(json_data_or_path, str):
            data = json.loads(json_data_or_path)
        elif isinstance(json_data_or_path, dict):
            data = json_data_or_path

        if not data:
            return 0

        entries = data.get("entries", [])
        if not entries and "title" in data and "id" in data:
            entries = [data]

        count = 0
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            v_id = entry.get("id")
            title = entry.get("title") or "Untitled Video"
            if not v_id or title == "[Private video]" or title == "[Deleted video]":
                continue

            url = entry.get("url") or f"https://www.youtube.com/watch?v={v_id}"
            duration = int(entry.get("duration") or 0)
            uploader = entry.get("uploader") or entry.get("channel") or ""
            desc = entry.get("description") or ""

            topics = []
            if uploader:
                topics.append(uploader)
            tags = entry.get("tags") or []
            if isinstance(tags, list):
                topics.extend([t for t in tags[:3] if isinstance(t, str)])

            # The channel is how people remember videos ("that Striver one"),
            # so it goes into the searchable description.
            searchable = (f"channel: {uploader}. " if uploader else "") + (desc or "")
            self.add_item(
                url=url,
                title=title,
                kind="video",
                source=source,
                description=searchable[:500],
                duration_s=duration,
                external_id=v_id,
                topic_labels=topics if topics else None
            )
            count += 1

        return count

    def backfill_from_playlist_json(self, json_data_or_path: Any, source: Optional[str] = None) -> Dict[str, int]:
        """Repair items imported before channels were kept: fill an empty
        description with the channel name, and, when `source` is given,
        relabel items whose current source is the generic Watch Later
        default. Only touches rows matched by YouTube video id."""
        data = json_data_or_path
        if isinstance(data, (str, Path)):
            with open(str(data), "r", encoding="utf-8") as f:
                data = json.load(f)
        entries = (data or {}).get("entries", []) if isinstance(data, dict) else (data or [])
        filled = relabelled = 0
        with self._get_conn() as conn:
            for e in entries:
                if not isinstance(e, dict) or not e.get("id"):
                    continue
                ch = e.get("uploader") or e.get("channel") or ""
                if ch:
                    cur = conn.execute(
                        "UPDATE content_item SET description=? WHERE external_id=? AND coalesce(description,'')=''",
                        (f"channel: {ch}.", e["id"]))
                    filled += cur.rowcount
                if source:
                    cur = conn.execute(
                        "UPDATE content_item SET source=? WHERE external_id=? AND source='youtube_watch_later' AND ?!='youtube_watch_later'",
                        (source, e["id"], source))
                    relabelled += cur.rowcount
        return {"channels_filled": filled, "relabelled": relabelled}

    # ---- library browsing (dashboard Vidura page) -------------------------
    STATUSES = ("unopened", "in_progress", "completed", "archived")
    FACET_COLS = {"domain": "facet_domain", "intent": "facet_intent",
                  "form": "facet_form", "effort": "facet_effort"}

    def browse(self, q: str = "", filters: Optional[Dict[str, str]] = None,
               sort: str = "recent", limit: int = 40, offset: int = 0) -> Dict[str, Any]:
        """Filtered, paged listing. `filters` keys: domain, intent, form,
        effort, status, source. Items carry `domain_by` ('operator' when
        you labelled it yourself, else the rule that guessed it)."""
        filters = filters or {}
        with self._get_conn() as conn:
            have = {r["name"] for r in conn.execute("PRAGMA table_info(content_item)")}
        filters = {k: v for k, v in filters.items() if self.FACET_COLS.get(k, k) in have}
        where, params = [], []
        tokens = ["".join(ch for ch in t if ch.isalnum()) for t in (q or "").split()]
        tokens = [t for t in tokens if t]
        join = ""
        if tokens:
            join = "JOIN content_fts f ON c.rowid = f.rowid"
            where.append("content_fts MATCH ?")
            params.append(" ".join(t + "*" for t in tokens))
        for key, col in self.FACET_COLS.items():
            if filters.get(key):
                where.append(f"c.{col} = ?")
                params.append(filters[key])
        for key in ("status", "source"):
            if filters.get(key):
                where.append(f"c.{key} = ?")
                params.append(filters[key])
        where_sql = ("WHERE " + " AND ".join(where)) if where else ""
        order = {
            "recent": "c.saved_at DESC",
            "oldest": "c.saved_at ASC",
            "short": "CASE WHEN c.duration_s > 0 THEN c.duration_s ELSE 1e9 END ASC",
            "long": "c.duration_s DESC",
            "relevance": "bm25(content_fts)" if tokens else "c.saved_at DESC",
        }.get(sort, "c.saved_at DESC")
        limit = max(1, min(int(limit), 200))
        offset = max(0, int(offset))
        with self._get_conn() as conn:
            has_facet_table = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='item_facet'").fetchone()
            by_sql = ("(SELECT assigned_by FROM item_facet x WHERE x.item_id=c.id AND x.facet_type='domain')"
                      if has_facet_table else "NULL")
            total = conn.execute(f"SELECT count(*) FROM content_item c {join} {where_sql}", params).fetchone()[0]
            rows = conn.execute(
                f"SELECT c.*, {by_sql} AS domain_by FROM content_item c {join} {where_sql} "
                f"ORDER BY {order} LIMIT ? OFFSET ?", params + [limit, offset]).fetchall()
        return {"items": [dict(r) for r in rows], "total": total, "limit": limit, "offset": offset}

    def set_status(self, item_id: str, status: str) -> None:
        if status not in self.STATUSES:
            raise ValueError(f"status must be one of {', '.join(self.STATUSES)}")
        with self._get_conn() as conn:
            cur = conn.execute("UPDATE content_item SET status=? WHERE id=?", (status, item_id))
            if cur.rowcount == 0:
                raise KeyError(item_id)

    def set_facet(self, item_id: str, facet: str, value: str) -> None:
        """Operator label. Stored with assigned_by='operator' so the
        rule classifier never overwrites it, and so labels can later
        serve as training data."""
        col = self.FACET_COLS.get(facet)
        value = "".join(ch for ch in (value or "").strip().lower() if ch.isalnum() or ch in "-_ ")[:40].strip()
        if not col or not value:
            raise ValueError("facet must be domain|intent|form|effort and value non-empty")
        with self._get_conn() as conn:
            have = {r["name"] for r in conn.execute("PRAGMA table_info(content_item)")}
            for c in self.FACET_COLS.values():
                if c not in have:
                    conn.execute(f"ALTER TABLE content_item ADD COLUMN {c} TEXT")
            cur = conn.execute(f"UPDATE content_item SET {col}=? WHERE id=?", (value, item_id))
            if cur.rowcount == 0:
                raise KeyError(item_id)
            conn.execute(
                "CREATE TABLE IF NOT EXISTS item_facet (item_id TEXT NOT NULL, facet_type TEXT NOT NULL,"
                " facet_value TEXT NOT NULL, assigned_by TEXT DEFAULT 'rule', confidence REAL DEFAULT 1.0,"
                " PRIMARY KEY(item_id, facet_type))")
            conn.execute(
                "INSERT OR REPLACE INTO item_facet (item_id, facet_type, facet_value, assigned_by, confidence)"
                " VALUES (?, ?, ?, 'operator', 1.0)", (item_id, facet, value))

    def counts(self) -> Dict[str, Dict[str, int]]:
        out: Dict[str, Dict[str, int]] = {}
        with self._get_conn() as conn:
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(content_item)")}
            for key in ("status", "source", *self.FACET_COLS.keys()):
                col = self.FACET_COLS.get(key, key)
                if col not in cols:
                    continue
                out[key] = {(r[0] or "unlabelled"): r[1] for r in conn.execute(
                    f"SELECT {col}, count(*) FROM content_item GROUP BY {col} ORDER BY count(*) DESC")}
            try:
                out["labelled_by_you"] = {"domain": conn.execute(
                    "SELECT count(*) FROM item_facet WHERE facet_type='domain' AND assigned_by='operator'").fetchone()[0]}
            except Exception:
                out["labelled_by_you"] = {"domain": 0}
        return out

    def stats(self) -> Dict[str, Any]:
        with self._get_conn() as conn:
            total_items = conn.execute("SELECT count(*) FROM content_item").fetchone()[0]
            total_topics = conn.execute("SELECT count(*) FROM topic_node").fetchone()[0]
            kinds = {r[0]: r[1] for r in conn.execute("SELECT kind, count(*) FROM content_item GROUP BY kind").fetchall()}
            return {
                "total_items": total_items,
                "total_topics": total_topics,
                "by_kind": kinds
            }
