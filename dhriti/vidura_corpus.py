"""Dhriti Vidura Corpus & Topic Tree Storage (D-096).

Maintains a dedicated separate SQLite database (`vidura.sqlite3`) for mutable
content, bookmarks, YouTube metadata, FTS5 lexical index, and hierarchical
topic nodes (rows with parent_id, NOT dynamic schema columns).
Keeps immutable dhriti.sqlite3 isolated and protected.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

# ----------------------------------------------------------------------
# What a search can honestly claim (the false-positive gate)
#
# A search made only of punctuation ("!!") or stop-words is not a search
# for anything: it must return NOTHING, never "the newest saved items".
# A word that appears only inside a video's description ("hello students"
# in a Class 11 Maths lecture) is not a subject match either: for the
# banner's claim "you already saved this" a query word must appear in a
# STRONG field — the title, the channel line, the shelf/subject labels the
# sorter learned, or the operator's own domain label. Descriptions stay
# searchable; they just cannot carry a confident claim alone.
# ----------------------------------------------------------------------

_WORD_RE = re.compile(r"[a-z0-9]+")

_SEARCH_STOP = frozenset(
    "the a an and or but if then of to in on for with at by from as is are was "
    "were be been being it its this that these those not no do does did done "
    "i you we they he she me my your our their there here what which who "
    "when where why how all any both each few more most other some such only "
    "own same so than too very can will just should now get got want wants "
    "new best top vs".split()
)


def meaningful_tokens(text: str) -> List[str]:
    """The words of a query that can stand for a subject: 3+ characters,
    not a stop-word. An empty list means the query asks for nothing."""
    return [t for t in _WORD_RE.findall((text or "").lower())
            if len(t) >= 3 and t not in _SEARCH_STOP]


def _word_hits(token: str, hay: str) -> bool:
    """A query word counts in a strong field when it appears as a whole
    word, or as the start of a longer word (sculpt -> sculpture)."""
    if not hay:
        return False
    for w in _WORD_RE.findall(hay.lower()):
        if w == token or (len(token) >= 4 and w.startswith(token)):
            return True
    return False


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

                -- One item, many collections (D: the library merge that
                -- keeps what each collection meant). A video can be Liked
                -- (appreciation), Watch Later (an intention to return) and
                -- in the operator's own Music playlist at the same time.
                CREATE TABLE IF NOT EXISTS collection (
                    id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,          -- 'watch_later', 'liked', 'playlist'
                    label TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS item_collection (
                    item_id TEXT NOT NULL,
                    collection_id TEXT NOT NULL,
                    added_at TEXT,
                    PRIMARY KEY (item_id, collection_id),
                    FOREIGN KEY(item_id) REFERENCES content_item(id),
                    FOREIGN KEY(collection_id) REFERENCES collection(id)
                );
            """)
            self._migrate_collections(conn)

    def _migrate_collections(self, conn: sqlite3.Connection) -> None:
        """First run after the collections upgrade: the old single `source`
        column becomes the first membership. The source column itself is
        never rewritten after this — it keeps the origin of the first
        import; memberships carry the rest."""
        has_items = conn.execute("SELECT 1 FROM content_item LIMIT 1").fetchone()
        if not has_items:
            return
        has_joins = conn.execute("SELECT 1 FROM item_collection LIMIT 1").fetchone()
        if has_joins:
            return
        for coll_id, kind, label in (("youtube_watch_later", "watch_later", "Watch Later"),
                                     ("youtube_liked", "liked", "Liked videos")):
            conn.execute("INSERT OR IGNORE INTO collection (id, kind, label) VALUES (?,?,?)",
                         (coll_id, kind, label))
            conn.execute(
                "INSERT OR IGNORE INTO item_collection (item_id, collection_id, added_at) "
                "SELECT id, ?, saved_at FROM content_item WHERE source = ?",
                (coll_id, coll_id))

    # ------------------------------------------------------------ collections

    _KNOWN_COLLECTIONS = {"Watch Later": ("youtube_watch_later", "watch_later"),
                          "Liked videos": ("youtube_liked", "liked")}

    def ensure_collection(self, conn: sqlite3.Connection, label: str,
                          kind: str = "playlist", coll_id: Optional[str] = None) -> str:
        """Find or create a collection by label. Known labels keep their
        canonical ids so Watch Later and Liked stay one collection each
        however they are written."""
        label = " ".join(str(label or "").split())[:80]
        if not label:
            raise ValueError("collection label is empty")
        known_id, known_kind = self._KNOWN_COLLECTIONS.get(label, (None, None))
        if known_id:
            conn.execute("INSERT OR IGNORE INTO collection (id, kind, label) VALUES (?,?,?)",
                         (known_id, known_kind, label))
            return known_id
        cid = coll_id or ("pl:" + hashlib.sha1(label.lower().encode()).hexdigest()[:12])
        conn.execute("INSERT OR IGNORE INTO collection (id, kind, label) VALUES (?,?,?)",
                     (cid, kind, label))
        # a playlist can be renamed on YouTube; the label follows, the id stays
        conn.execute("UPDATE collection SET label=? WHERE id=? AND label<>?", (label, cid, label))
        return cid

    def add_membership(self, item_id: str, label: str,
                       kind: str = "playlist", coll_id: Optional[str] = None) -> str:
        """Record that an item belongs to one more collection. Adding a
        membership never changes the item's origin or its other lists."""
        with self._get_conn() as conn:
            cid = self.ensure_collection(conn, label, kind, coll_id)
            conn.execute(
                "INSERT OR IGNORE INTO item_collection (item_id, collection_id, added_at) VALUES (?,?,?)",
                (item_id, cid, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())))
            return cid

    def labels_for(self, item_ids: Iterable[str]) -> Dict[str, List[str]]:
        """Collection labels for each item id, in a stable order
        (Watch Later and Liked first, then named playlists)."""
        ids = list(dict.fromkeys(item_ids))
        if not ids:
            return {}
        q = ",".join("?" * len(ids))
        with self._get_conn() as conn:
            rows = conn.execute(
                f"SELECT ic.item_id, c.label, c.kind FROM item_collection ic "
                f"JOIN collection c ON c.id = ic.collection_id "
                f"WHERE ic.item_id IN ({q}) ORDER BY c.kind, c.label", ids).fetchall()
        out: Dict[str, List[str]] = {}
        for r in rows:
            out.setdefault(r["item_id"], []).append(r["label"])
        return out

    def collections_overview(self) -> List[Dict[str, Any]]:
        """Every collection with its live item count, for the dashboard."""
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT c.id, c.kind, c.label, count(ic.item_id) AS n "
                "FROM collection c LEFT JOIN item_collection ic ON ic.collection_id = c.id "
                "GROUP BY c.id ORDER BY n DESC, c.label").fetchall()
        return [{"id": r["id"], "kind": r["kind"], "label": r["label"], "items": r["n"]} for r in rows]

    def reconcile_collection(self, collection_id: str, live_external_ids: Sequence[str]) -> int:
        """Remove stale item_collection memberships for videos no longer in a freshly
        fetched playlist. Safety guard: refuses to wipe a collection when live_external_ids
        is empty (protects against failed/partial fetches). Returns count removed."""
        live = {str(x).strip() for x in live_external_ids if str(x).strip()}
        if not collection_id or not live:
            return 0
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT ic.item_id, i.external_id FROM item_collection ic "
                "JOIN content_item i ON i.id = ic.item_id WHERE ic.collection_id = ?",
                (collection_id,),
            ).fetchall()
            stale = [r["item_id"] for r in rows if (r["external_id"] or "") not in live]
            if not stale:
                return 0
            for i in range(0, len(stale), 500):
                chunk = stale[i:i + 500]
                ph = ",".join("?" * len(chunk))
                conn.execute(
                    f"DELETE FROM item_collection WHERE collection_id = ? AND item_id IN ({ph})",
                    [collection_id, *chunk],
                )
            return len(stale)

    def add_item(
        self,
        url: str,
        title: str,
        kind: str = "article",
        source: str = "manual",
        description: str = "",
        duration_s: int = 0,
        external_id: Optional[str] = None,
        topic_labels: Optional[List[str]] = None,
        collection: Optional[str] = None,
        collection_id: Optional[str] = None
    ) -> str:
        """Add or update an item in the corpus with deduplication.

        `source` keeps the origin of the FIRST import and is never
        rewritten; `collection` records membership, and a duplicate hit
        still joins the new collection — being in Watch Later and Liked
        are two facts about one video, not one fact overwriting the
        other."""
        saved_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        with self._get_conn() as conn:
            # Check for existing duplicate by external_id or url (Package I deduplication)
            item_id: Optional[str] = None
            if external_id:
                cur = conn.execute(
                    "SELECT id FROM content_item WHERE source=? AND external_id=?",
                    (source, external_id)
                )
                existing = cur.fetchone()
                if existing:
                    item_id = str(existing["id"])

            if not item_id:
                cur = conn.execute("SELECT id FROM content_item WHERE url=?", (url,))
                existing = cur.fetchone()
                if existing:
                    item_id = str(existing["id"])

            if item_id is None:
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

            # importing from the Watch Later or Liked dump IS membership in
            # that collection, even when the caller says nothing about it
            if collection is None and source in ("youtube_watch_later", "youtube_liked"):
                collection = {"youtube_watch_later": "Watch Later",
                              "youtube_liked": "Liked videos"}[source]
                if collection_id is None:
                    collection_id = source
            if collection:
                cid = self.ensure_collection(conn, collection,
                                             "watch_later" if collection == "Watch Later" else
                                             "liked" if collection == "Liked videos" else "playlist",
                                             collection_id)
                conn.execute(
                    "INSERT OR IGNORE INTO item_collection (item_id, collection_id, added_at) VALUES (?,?,?)",
                    (item_id, cid, saved_at)
                )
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

    def _strong_hays(self, conn: sqlite3.Connection, rows: List[Dict[str, Any]]) -> Dict[str, str]:
        """The strong-field text of each candidate row: title, the
        channel line, the operator's domain label, and the subjects and
        shelves the sorter learned (video_shelf) or the rule classifier
        kept as topics."""
        hays: Dict[str, str] = {}
        for r in rows:
            first_line = (r.get("description") or "").split("\n")[0]
            # the channel is what precedes the first period of the channel
            # line — the rest of that line is description text, which is a
            # WEAK field and must not carry a banner claim
            m = re.match(r"channel: ([^.]+)", first_line)
            hay = " ".join((r.get("title") or "", (m.group(1) if m else ""),
                            r.get("facet_domain") or ""))
            hays[r["id"]] = hay
        ext_ids = [r.get("external_id") for r in rows if r.get("external_id")]
        if ext_ids:
            has_shelf = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='video_shelf'").fetchone()
            if has_shelf:
                q = ",".join("?" * len(ext_ids))
                for r in conn.execute(
                        f"SELECT yt, shelf, second, subjects FROM video_shelf WHERE yt IN ({q})", ext_ids):
                    for item in rows:
                        if item.get("external_id") == r["yt"]:
                            hays[item["id"]] = " ".join((hays.get(item["id"], ""),
                                                           r["shelf"] or "", r["second"] or "",
                                                           r["subjects"] or ""))
        q = ",".join("?" * len(rows))
        for r in conn.execute(
                f"SELECT it.item_id, n.label FROM item_topic it JOIN topic_node n ON n.id = it.node_id "
                f"WHERE it.item_id IN ({q})", [r["id"] for r in rows]):
            hays[r["item_id"]] = " ".join((hays.get(r["item_id"], ""), r["label"]))
        return hays

    def search(self, query_text: str, limit: int = 20,
               strong: bool = False) -> List[Dict[str, Any]]:
        """Instant BM25 full-text search over titles, descriptions, and URLs.

        Two honesty gates (the false-positive fix):
        - punctuation-only and stop-word-only queries return NOTHING — never
          the newest saved items;
        - `strong=True` (what the automatic banner asks) keeps only items
          where a meaningful query word appears in a strong field; a word
          found only in a description body is a maybe, not a claim.
        A manual search keeps every match, strong or weak."""
        tokens = meaningful_tokens(query_text)
        if not tokens:
            return []
        with self._get_conn() as conn:
            cur = conn.execute(
                """SELECT c.* FROM content_item c
                   JOIN content_fts f ON c.rowid = f.rowid
                   WHERE content_fts MATCH ?
                   ORDER BY bm25(content_fts) LIMIT ?""",
                (" ".join(t + "*" for t in tokens), limit * (2 if strong else 1))
            )
            rows = [dict(r) for r in cur.fetchall()]
            if rows:
                hays = self._strong_hays(conn, rows)
                if strong:
                    kept = []
                    for r in rows:
                        if any(_word_hits(t, hays.get(r["id"], "")) for t in tokens):
                            r["match"] = "strong"
                            kept.append(r)
                    rows = kept[:limit]
                else:
                    for r in rows:
                        r["match"] = ("strong" if any(
                            _word_hits(t, hays.get(r["id"], "")) for t in tokens) else "weak")
        return rows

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

    def ingest_youtube_playlist_json(self, json_data_or_path: Any,
                                     source: str = "youtube_watch_later",
                                     collection: Optional[str] = None,
                                     collection_id: Optional[str] = None) -> int:
        """Ingest a yt-dlp playlist JSON dump (Watch Later, Liked, or a
        named playlist). `collection` is the collection the dump stands
        for — "Watch Later", "Liked videos", or the playlist's own title;
        when omitted it is derived from `source`."""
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

        if collection is None:
            collection = {"youtube_watch_later": "Watch Later",
                          "youtube_liked": "Liked videos"}.get(source)
        if collection_id is None and source in ("youtube_watch_later", "youtube_liked"):
            collection_id = source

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
                topic_labels=topics if topics else None,
                collection=collection,
                collection_id=collection_id
            )
            count += 1

        return count

    def backfill_from_playlist_json(self, json_data_or_path: Any, source: Optional[str] = None) -> Dict[str, int]:
        """Repair items imported before channels were kept: fill an empty
        description with the channel name. When `source` names another
        collection (Liked videos, a named playlist), the matched items
        JOIN that collection — their origin column is never rewritten,
        because a video in two lists is two facts, not the newer one
        replacing the older. Only touches rows matched by YouTube video id."""
        data = json_data_or_path
        if isinstance(data, (str, Path)):
            with open(str(data), "r", encoding="utf-8") as f:
                data = json.load(f)
        entries = (data or {}).get("entries", []) if isinstance(data, dict) else (data or [])
        filled = joined = 0
        label = {"youtube_watch_later": "Watch Later",
                 "youtube_liked": "Liked videos"}.get(source or "")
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
                if label and source != "youtube_watch_later":
                    cur = conn.execute(
                        "SELECT id FROM content_item WHERE external_id=?", (e["id"],))
                    row = cur.fetchone()
                    if row:
                        cid = self.ensure_collection(conn, label, "playlist", source)
                        cur = conn.execute(
                            "INSERT OR IGNORE INTO item_collection (item_id, collection_id, added_at) "
                            "VALUES (?,?,datetime('now'))",
                            (row["id"], cid))
                        joined += cur.rowcount
        return {"channels_filled": filled, "collections_joined": joined}

    # ---- library browsing (dashboard Vidura page) -------------------------
    STATUSES = ("unopened", "in_progress", "completed", "archived")
    FACET_COLS = {"domain": "facet_domain", "intent": "facet_intent",
                  "form": "facet_form", "effort": "facet_effort"}

    def browse(self, q: str = "", filters: Optional[Dict[str, str]] = None,
               sort: str = "recent", limit: int = 40, offset: int = 0) -> Dict[str, Any]:
        """Filtered, paged listing. `filters` keys: domain, intent, form,
        effort, status, source, collection. Items carry `domain_by`
        ('operator' when you labelled it yourself, else the rule that
        guessed it) and `collections` (every list the item belongs to)."""
        filters = filters or {}
        with self._get_conn() as conn:
            have = {r["name"] for r in conn.execute("PRAGMA table_info(content_item)")}
        filters = {k: v for k, v in filters.items()
                   if k == "collection" or self.FACET_COLS.get(k, k) in have}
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
        if filters.get("collection"):
            where.append(
                "c.id IN (SELECT ic.item_id FROM item_collection ic "
                "JOIN collection n ON n.id = ic.collection_id WHERE n.label = ?)")
            params.append(filters["collection"])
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
            labels = self.labels_for([r["id"] for r in rows])
        return {"items": [{**dict(r), "collections": labels.get(r["id"], [])} for r in rows],
                "total": total, "limit": limit, "offset": offset}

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
            out["collection"] = {c["label"]: c["items"] for c in self.collections_overview()}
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
