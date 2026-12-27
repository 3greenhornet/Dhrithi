"""Unified, context-aware, cached ActivityClassifier.

Replaces brittle per-word regex whack-a-mole (`_STUDY_RE`, `_META_RE`,
`_AUDIENCE_RE`) with one structured LLM classification packet sent through
`llm.call_multi_json()` (Groq -> Gemini -> OpenRouter) and cached permanently
in `AnswerCache` by content + active-goals hash.

Privacy guarantees:
- Only reads rows with `COALESCE(private,0)=0 AND COALESCE(hidden,0)=0`.
- Never sends private windows, hidden rows, or empty/blocked entries online.
- Manual user overrides (`kind.endswith("!")` / `kinds.json`) always win and
  are fed back as compact few-shot examples so the classifier learns your taste.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional, Sequence
from urllib.parse import parse_qs, urlparse

from .llm import call_multi_json

CACHE_VERSION = "cls_v1"
VALID_BUCKETS = ("competency", "meta", "curiosity")
VALID_KINDS = ("try", "read", "hand", "know")


def _extract_yt_id(url: str) -> str:
    if not url or "youtube.com" not in url and "youtu.be" not in url:
        return ""
    try:
        u = urlparse(url)
        if "youtu.be" in u.netloc:
            return u.path.strip("/").split("/")[0]
        qs = parse_qs(u.query)
        if "v" in qs and qs["v"]:
            return qs["v"][0]
        m = re.search(r"/(?:shorts|embed)/([A-Za-z0-9_-]{6,15})", u.path)
        return m.group(1) if m else ""
    except Exception:
        return ""


class ActivityClassifier:
    """Context-aware LLM classifier for activity threads with permanent caching."""

    def __init__(self, home: Path):
        self.home = Path(home)
        self._env_file: Optional[str] = None
        self._few_shot: Optional[List[dict]] = None

    def _get_env_file(self) -> str:
        if self._env_file is None:
            try:
                from .focus import FocusStore
                self._env_file = FocusStore(self.home).day().get("llm", {}).get("env_file") or ""
            except Exception:
                self._env_file = ""
        return self._env_file

    def _get_few_shot(self) -> List[dict]:
        """Recent manual user corrections from trail.sqlite3 as few-shot examples."""
        if self._few_shot is not None:
            return self._few_shot
        out: List[dict] = []
        tr_db = self.home / "trail.sqlite3"
        if tr_db.exists():
            try:
                c = sqlite3.connect(tr_db, timeout=5)
                try:
                    c.row_factory = sqlite3.Row
                    for r in c.execute(
                        "SELECT label, topic, surface, place, kind FROM trail "
                        "WHERE kind LIKE '%!' ORDER BY at DESC LIMIT 8"
                    ):
                        k = str(r["kind"] or "").rstrip("!")
                        lbl = str(r["label"] or r["topic"] or "").strip()
                        if lbl and k in VALID_KINDS:
                            out.append({
                                "label": lbl[:60],
                                "where": str(r["place"] or r["surface"] or "")[:30],
                                "user_kind": k,
                            })
                finally:
                    c.close()
            except Exception:
                pass
        self._few_shot = out[:6]
        return self._few_shot

    def gather_context(self, entry_ids: Sequence[str]) -> Dict[str, object]:
        """Fetch safe prompt/search snippets, page titles, and YouTube metadata."""
        ids = [i for i in dict.fromkeys(entry_ids) if i][:12]
        snippets: List[str] = []
        urls: List[str] = []
        yt_meta: List[dict] = []
        if not ids:
            return {"snippets": snippets, "urls": urls, "yt_meta": yt_meta}

        marks = ",".join("?" * len(ids))
        seen_txt = set()
        found_ids = set()

        rec_db = self.home / "record.sqlite3"
        if rec_db.exists():
            try:
                c = sqlite3.connect(rec_db, timeout=5)
                try:
                    c.row_factory = sqlite3.Row
                    for r in c.execute(
                        f"SELECT entry, surface, place, text, title, url FROM item "
                        f"WHERE entry IN ({marks}) AND COALESCE(private,0)=0 AND COALESCE(hidden,0)=0 "
                        f"ORDER BY at ASC",
                        ids,
                    ):
                        found_ids.add(r["entry"])
                        txt = " ".join(str(r["text"] or "").split())[:220]
                        title = " ".join(str(r["title"] or "").split())[:140]
                        url = str(r["url"] or "").strip()
                        if url.startswith(("http://", "https://")):
                            urls.append(url)
                        line = txt or title
                        if line and line.lower() not in seen_txt:
                            seen_txt.add(line.lower())
                            prefix = f"[{r['place'] or r['surface']}] " if (r["place"] or r["surface"]) else ""
                            snippets.append(f"{prefix}{line}")
                finally:
                    c.close()
            except Exception:
                pass

        missing = [i for i in ids if i not in found_ids]
        chats_db = self.home / "chats.sqlite3"
        if missing and chats_db.exists():
            try:
                c = sqlite3.connect(chats_db, timeout=5)
                try:
                    c.row_factory = sqlite3.Row
                    m2 = ",".join("?" * len(missing))
                    for r in c.execute(
                        f"SELECT id, q FROM unit WHERE id IN ({m2}) AND COALESCE(hidden,0)=0",
                        missing,
                    ):
                        txt = " ".join(str(r["q"] or "").split())[:220]
                        if txt and txt.lower() not in seen_txt:
                            seen_txt.add(txt.lower())
                            snippets.append(f"[AI chat] {txt}")
                finally:
                    c.close()
            except Exception:
                pass

        # Enrich any YouTube video from Vidura's local library metadata if available
        yt_ids = [y for y in dict.fromkeys(_extract_yt_id(u) for u in urls) if y][:3]
        vid_db = self.home / "vidura.sqlite3"
        if yt_ids and vid_db.exists():
            try:
                c = sqlite3.connect(vid_db, timeout=5)
                try:
                    c.row_factory = sqlite3.Row
                    ym = ",".join("?" * len(yt_ids))
                    for r in c.execute(
                        f"SELECT title, author, description, tags FROM content_item "
                        f"WHERE external_id IN ({ym}) LIMIT 3",
                        yt_ids,
                    ):
                        desc = " ".join(str(r["description"] or "").split())[:240]
                        yt_meta.append({
                            "title": str(r["title"] or "")[:120],
                            "channel": str(r["author"] or "")[:80],
                            "description": desc,
                            "tags": str(r["tags"] or "")[:120],
                        })
                finally:
                    c.close()
            except Exception:
                pass

        return {
            "snippets": snippets[:8],
            "urls": list(dict.fromkeys(urls))[:4],
            "yt_meta": yt_meta,
        }

    def _build_prompt(
        self,
        *,
        title: str,
        path: Sequence[str],
        secs: int,
        goals: Sequence[str],
        context: Dict[str, object],
        few_shot: Sequence[dict],
    ) -> str:
        packet = {
            "active_goals_today": list(goals)[:6],
            "thread_title": title[:120],
            "path_labels": list(path)[:8],
            "duration_min": round((secs or 0) / 60, 1),
            "actual_snippets": context.get("snippets") or [],
            "youtube_metadata": context.get("yt_meta") or [],
            "user_past_corrections": list(few_shot)[:6],
        }
        return (
            "You classify one activity thread for a personal attention assistant called Dhriti.\n"
            "Judge INTENT from the actual snippets, context, YouTube metadata, and active goals — NOT isolated keywords.\n\n"
            "Return STRICT JSON with exactly these keys:\n"
            '  "bucket": "competency" | "meta" | "curiosity"\n'
            '  "kind": "try" | "read" | "hand" | "know"\n'
            '  "topic": short 2-5 word subject name (never "Other topic")\n'
            '  "goal_match": true | false\n'
            '  "confidence": number between 0 and 1\n'
            '  "reason": one crisp honest sentence explaining why (<= 16 words)\n\n'
            "Rules:\n"
            '- "competency" (kind "try" or "read"): actively studying, coding, practicing, solving problems, or building skills aligned with goals or technical foundations (SQL, DSA, Java, UI/system engineering, interview prep).\n'
            '- "meta" (kind "read" or "hand"): discussing, auditing, or designing Dhriti/Hari/RepoIntel itself, portfolio viability, goals, butler behaviour, or asking AI to plan/review the user\'s own project — active thinking, NOT hands-on studying.\n'
            '- "curiosity" (kind "know"): passive consumption, news, feeds (Pinterest, Reddit, etc.), entertainment, random curiosity, or side topics unrelated to goals.\n'
            "- If YouTube/search text is about AI news, commentary, drama, or general knowledge (not structured study/tutorial for a goal), classify as curiosity/know.\n"
            "- Respect user_past_corrections as strong examples of the user's own judgement.\n\n"
            f"DATA:\n{json.dumps(packet, ensure_ascii=False)}"
        )

    def classify_thread(
        self,
        *,
        entry_ids: Sequence[str],
        title: str,
        path: Sequence[str],
        secs: int,
        goals: Sequence[str],
        allow_online: bool = True,
    ) -> Optional[dict]:
        """Return validated classification dict or None if unavailable/cached miss."""
        context = self.gather_context(entry_ids)
        snippets = context.get("snippets") or []
        yt_meta = context.get("yt_meta") or []
        # If there is no safe context AND only a generic/empty label, don't waste an LLM call
        if not snippets and not yt_meta and not (title or "").strip() and not path:
            return None

        key_raw = json.dumps({
            "ids": sorted(set(entry_ids))[:12],
            "title": (title or "")[:120],
            "path": list(path)[:8],
            "snips": [s[:120] for s in snippets[:6]],
            "goals": sorted(g[:80] for g in goals[:6]),
        }, sort_keys=True, ensure_ascii=False)
        cache_key = hashlib.sha256(key_raw.encode("utf-8")).hexdigest()[:32]

        # Always check cache first even when allow_online=False
        env_file = self._get_env_file() if allow_online else ""
        if not allow_online:
            try:
                from .caching import AnswerCache
                cached = AnswerCache(self.home).get("classify_thread", CACHE_VERSION, "multi", cache_key)
                if isinstance(cached, dict):
                    return self._validate(cached, source="cache")
            except Exception:
                pass
            return None

        if not env_file:
            return None

        prompt = self._build_prompt(
            title=title,
            path=path,
            secs=secs,
            goals=goals,
            context=context,
            few_shot=self._get_few_shot(),
        )
        parsed, tag, _chars, _ms, from_cache = call_multi_json(
            env_file=env_file,
            prompt=prompt,
            part="classify_thread",
            home=self.home,
            max_tokens=260,
            timeout=12.0,
            cache_version=CACHE_VERSION,
            cache_key=cache_key,
        )
        if not parsed:
            return None
        return self._validate(parsed, source="cache" if from_cache else tag)

    @staticmethod
    def _validate(parsed: dict, source: str) -> Optional[dict]:
        bucket = str(parsed.get("bucket") or "").strip().lower()
        kind = str(parsed.get("kind") or "").strip().lower()
        if bucket not in VALID_BUCKETS or kind not in VALID_KINDS:
            return None
        try:
            conf = float(parsed.get("confidence", 0.7))
        except (TypeError, ValueError):
            conf = 0.7
        conf = max(0.0, min(1.0, conf))
        topic = " ".join(str(parsed.get("topic") or "").split())[:50]
        reason = " ".join(str(parsed.get("reason") or "").split())[:140]
        return {
            "bucket": bucket,
            "kind": kind,
            "topic": topic,
            "goal_match": bool(parsed.get("goal_match")),
            "confidence": round(conf, 2),
            "reason": reason,
            "source": source,
        }
