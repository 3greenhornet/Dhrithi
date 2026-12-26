"""Dhriti Vidura Surfacing Engine & Recall-Before-Reveal Protocol (D-098).

Implements the core Vidura memory protocol:
  * One item per day: Surfaced only during the earned evening / decompression window (L-6 / L-7).
  * Aging / Stability Ranking: Oldest unopened items surface first, countering recency bias.
  * Recall-Before-Reveal: Prompts the operator to recall why they saved the item before
    unlocking the URL, preventing mindless backlog accumulation.
"""

from __future__ import annotations

import json
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .constants import DB_VIDURA_PATH
from .timeutil import Clock, RealClock, parse_iso, to_iso


class ViduraSurfaceService:
    def __init__(self, corpus, clock: Optional[Clock] = None):
        self.corpus = corpus
        self.clock = clock or RealClock()
        self._ensure_surfacing_schema()

    def _ensure_surfacing_schema(self):
        """Ensure columns for surfacing tracking exist in vidura.sqlite3."""
        with self.corpus._get_conn() as conn:
            cur = conn.execute("PRAGMA table_info(content_item)")
            cols = {row["name"] for row in cur.fetchall()}
            if "last_surfaced_at" not in cols:
                conn.execute("ALTER TABLE content_item ADD COLUMN last_surfaced_at TEXT")
                conn.execute("CREATE INDEX IF NOT EXISTS idx_content_last_surfaced ON content_item(last_surfaced_at)")
            if "recall_history" not in cols:
                conn.execute("ALTER TABLE content_item ADD COLUMN recall_history TEXT DEFAULT '[]'")

            # Table for surfacing audit ledger within Vidura
            conn.execute("""
                CREATE TABLE IF NOT EXISTS vidura_surfacing_event (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    item_id TEXT NOT NULL,
                    surfaced_at TEXT NOT NULL,
                    recalled INTEGER DEFAULT 0,
                    penalized INTEGER DEFAULT 0,
                    recall_text TEXT,
                    FOREIGN KEY(item_id) REFERENCES content_item(id)
                )
            """)

    def has_surfaced_today(self) -> bool:
        """Check if an item has already been surfaced today."""
        today_prefix = self.clock.now_utc().strftime("%Y-%m-%d")
        with self.corpus._get_conn() as conn:
            row = conn.execute(
                "SELECT 1 FROM vidura_surfacing_event WHERE surfaced_at LIKE ? LIMIT 1",
                (f"{today_prefix}%",)
            ).fetchone()
            return row is not None

    def suggest_daily_item(
        self,
        domain: Optional[str] = None,
        effort: Optional[str] = None,
        max_duration_s: Optional[int] = None,
        exclude_id: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Rank and return the top decay candidate for recall, prioritizing bookmarks and study resources.
        
        Uses vidura_surfacing_event to track recently seen items and avoid looping.
        Excludes any item surfaced in the last 2 hours so shuffle always moves forward.
        """
        with self.corpus._get_conn() as conn:
            # Collect recently surfaced IDs (last 2 hours) to avoid shuffle loops
            two_hours_ago = self.clock.now_utc().strftime("%Y-%m-%dT%H:%M:%SZ")
            recent_rows = conn.execute(
                """SELECT DISTINCT item_id FROM vidura_surfacing_event
                   WHERE surfaced_at >= datetime('now', '-2 hours')"""
            ).fetchall()
            excluded_ids = {r["item_id"] for r in recent_rows}
            if exclude_id:
                excluded_ids.add(exclude_id)

            def _build_query(excluded: set) -> tuple:
                q = """
                    SELECT * FROM content_item
                    WHERE (facet_intent IN ('stage', 'reference', 'instrument') OR source = 'chrome_bookmarks' OR facet_intent IS NULL)
                      AND (status = 'unopened' OR status IS NULL)
                """
                p: List[Any] = []

                if excluded:
                    placeholders = ",".join("?" * len(excluded))
                    q += f" AND id NOT IN ({placeholders})"
                    p.extend(sorted(excluded))

                if domain:
                    q += " AND facet_domain = ?"
                    p.append(domain)
                if effort:
                    q += " AND facet_effort = ?"
                    p.append(effort)
                if max_duration_s is not None:
                    q += " AND duration_s <= ?"
                    p.append(max_duration_s)

                q += """
                    ORDER BY
                        CASE
                            WHEN source = 'chrome_bookmarks' AND facet_domain IN ('cs', 'math', 'systems', 'engineering', 'career', 'manga') THEN 0
                            WHEN source = 'chrome_bookmarks' THEN 1
                            WHEN facet_intent = 'stage' THEN 2
                            WHEN facet_intent = 'reference' THEN 3
                            ELSE 4
                        END,
                        saved_at ASC
                    LIMIT 1
                """
                return q, p

            # First try with full exclusion list
            q, p = _build_query(excluded_ids)
            row = conn.execute(q, p).fetchone()

            if not row and excluded_ids:
                # All bookmarks/stage items seen recently — reset exclusions (cycle complete)
                q, p = _build_query(set())
                row = conn.execute(q, p).fetchone()

            if not row:
                # Absolute fallback: any item at all
                row = conn.execute(
                    "SELECT * FROM content_item ORDER BY saved_at ASC LIMIT 1"
                ).fetchone()

            if not row:
                return None

            # Record this surfacing so next shuffle skips it
            item_dict = dict(row)
            now_iso = self.clock.now_utc().strftime("%Y-%m-%dT%H:%M:%SZ")
            conn.execute(
                "INSERT INTO vidura_surfacing_event(item_id, surfaced_at) VALUES (?, ?)",
                (item_dict["id"], now_iso)
            )

            return item_dict

    def prepare_recall_card(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """Generate the clean study recall card with immediate URL access."""
        saved_iso = item.get("saved_at") or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        try:
            saved_dt = parse_iso(saved_iso)
            days_ago = max(0, (self.clock.now_utc() - saved_dt).days)
        except Exception:
            days_ago = 1

        source = item.get("source") or "bookmarks"
        # The truth about where the item lives, not a guess from the import
        # origin: one video can be in Liked, Watch Later and a named
        # playlist at once, and the card says so.
        labels = item.get("collections") or []
        if not labels:
            try:
                labels = self.corpus.labels_for([item["id"]]).get(item["id"], [])
            except Exception:
                labels = []
        if labels:
            source_label = " · ".join(labels)
        elif source == "chrome_bookmarks":
            source_label = "Browser Bookmark"
        elif source == "youtube_liked":
            source_label = "Liked videos"
        else:
            source_label = "Watch Later"

        return {
            "item_id": item["id"],
            "title": item["title"],
            "url": item.get("url") or "",
            "source": source,
            "source_label": source_label,
            "collections": labels,
            "domain": item.get("facet_domain") or "general",
            "effort": item.get("facet_effort") or "30min",
            "form": item.get("facet_form") or "bookmark",
            "duration_s": item.get("duration_s") or 0,
            "days_ago": days_ago,
            "prompt": f"Saved {days_ago} days ago in your {source_label}. Review key concepts or open original resource below.",
            "revealed": True
        }

    def submit_recall_response(self, item_id: str, answer_text: str) -> Dict[str, Any]:
        """Process operator's recall response and unlock the revealed URL."""
        cleaned = (answer_text or "").strip()
        is_skip = cleaned.lower() in ("skip", "")
        is_forgot = cleaned.lower() in ("i don't remember", "i dont remember", "forgot", "no idea")

        recalled = not is_skip and not is_forgot
        penalized = is_forgot

        now_iso = to_iso(self.clock.now_utc())

        with self.corpus._get_conn() as conn:
            # Fetch item
            cur = conn.execute("SELECT * FROM content_item WHERE id = ?", (item_id,))
            row = cur.fetchone()
            if not row:
                raise ValueError(f"Item not found: {item_id}")
            item = dict(row)

            # Record event
            conn.execute(
                """INSERT INTO vidura_surfacing_event
                   (item_id, surfaced_at, recalled, penalized, recall_text)
                   VALUES (?, ?, ?, ?, ?)""",
                (item_id, now_iso, 1 if recalled else 0, 1 if penalized else 0, cleaned[:500])
            )

            # Update item status
            conn.execute(
                """UPDATE content_item SET
                   last_surfaced_at = ?,
                   event_count = event_count + 1
                   WHERE id = ?""",
                (now_iso, item_id)
            )

            return {
                "revealed": True,
                "recalled": recalled,
                "penalized": penalized,
                "item_id": item_id,
                "title": item["title"],
                "url": item["url"],
                "description": item.get("description") or "",
                "duration_s": item.get("duration_s") or 0,
                "source": item.get("source") or "",
                "facet_domain": item.get("facet_domain") or "general"
            }
