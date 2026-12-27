"""Cross-surface Project Detective (`ProjectStories`).

Connects fragmented activity across desktop IDEs (`Antigravity IDE`, `VS Code`,
`Cursor`, `Windsurf`, `PyCharm`, `IntelliJ`), AI chats (`ChatGPT`, `Google AI`,
`Claude`), web searches, and design lookups into honest, readable **project
stories** — AND explicitly rules out unrelated items so it never over-connects.

Key principles:
- Privacy first: only reads `COALESCE(private,0)=0 AND COALESCE(hidden,0)=0`.
- Zero invasive keylogging: extracts workspace folder & filename purely from
  standard IDE window titles (`extract_project_from_title()`).
- Honest uncertainty: marks links with explicit evidence strength
  (`fact` | `strong` | `likely`) and lists `ruled_out` candidates with reasons.
- Works for *any* project automatically — not hardcoded to Dhriti alone.
- Uses the unified multi-provider router (`llm.call_multi_json()`) with
  permanent `AnswerCache` caching.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import re
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .llm import call_multi_json

CACHE_VERSION = "proj_v1"

# Standard IDE title formats:
#   "dhriti-repo - Antigravity IDE - DHRITI_FULL_AUDIT.md"
#   "file.py - my-project - Visual Studio Code"
#   "my-project - Cursor - app.ts"
#   "my-project – main.py (PyCharm)"
_IDE_NAMES = re.compile(
    r"^(antigravity(\s+ide)?|visual studio code|vs\s?code|cursor|windsurf|pycharm|intellij\s+idea|webstorm|goland)$",
    re.I,
)
_FILE_LIKE = re.compile(r"\.[A-Za-z0-9]{1,8}$")


def extract_project_from_title(title: str, app: str = "") -> Dict[str, str]:
    """Parse workspace/project name and active file from an IDE window title.

    Never stores or exposes sensitive full paths — returns only the folder
    basename (`project`) and optional filename (`file`).
    """
    raw = " ".join(str(title or "").split()).strip()
    if not raw:
        return {"project": "", "file": ""}

    # Split on standard " - " / " — " / " – " separators
    parts = [p.strip() for p in re.split(r"\s+[-—–]\s+", raw) if p.strip()]
    if not parts:
        return {"project": "", "file": ""}

    # Remove the IDE name segment itself if present
    cleaned = [p for p in parts if not _IDE_NAMES.match(p)]
    if not cleaned:
        return {"project": "", "file": ""}

    project, fname = "", ""
    # Heuristic: segment ending in a file extension is usually the active file;
    # the other non-IDE segment is the workspace/project folder.
    for seg in cleaned:
        # Ignore dirty dot indicators like "● app.py"
        s = re.sub(r"^[●•*]\s*", "", seg).strip()
        if not fname and _FILE_LIKE.search(s) and " " not in s:
            fname = s[:80]
        elif not project and len(s) <= 60:
            # Strip trailing "[SSH: ...]" or "(Workspace)"
            s = re.sub(r"\s*[\[(].*$", "", s).strip()
            if s:
                project = s

    return {"project": project, "file": fname}


def normalize_project_key(name: str) -> str:
    """Normalize repo/project aliases (e.g., `dhriti-repo`, `Dhrithi`, `dhriti`)."""
    s = re.sub(r"[-_\s]+", "", str(name or "").lower())
    s = re.sub(r"repo$", "", s)
    return s


class ProjectStories:
    """Detective that groups cross-surface evidence into project stories."""

    def __init__(self, home: Path):
        self.home = Path(home)

    def _env_file(self) -> str:
        try:
            from .focus import FocusStore
            return FocusStore(self.home).day().get("llm", {}).get("env_file") or ""
        except Exception:
            return ""

    def gather_day_evidence(self, day: str) -> Dict[str, object]:
        """Collect safe IDE/app durations and non-private prompts/URLs for one day."""
        d0 = _dt.datetime.strptime(day, "%Y-%m-%d").timestamp()
        d1 = d0 + 86400

        # 1. Screen time app totals (including Antigravity, Claude app, VS Code, etc.)
        app_totals: Dict[str, float] = {}
        screen_db = self.home / "screen.sqlite3"
        if screen_db.exists():
            try:
                c = sqlite3.connect(screen_db, timeout=5)
                try:
                    c.row_factory = sqlite3.Row
                    for r in c.execute(
                        "SELECT app, site, topic, start, end FROM span WHERE start>=? AND start<? ORDER BY start",
                        (d0, d1),
                    ):
                        dur = max(0.0, float(r["end"]) - float(r["start"]))
                        key = str(r["site"] or r["app"] or "").strip()
                        if key and dur > 0:
                            app_totals[key] = app_totals.get(key, 0.0) + dur
                finally:
                    c.close()
            except Exception:
                pass

        # 2. Safe non-private prompts, searches, URLs from record.sqlite3
        items: List[dict] = []
        rec_db = self.home / "record.sqlite3"
        if rec_db.exists():
            try:
                c = sqlite3.connect(rec_db, timeout=5)
                try:
                    c.row_factory = sqlite3.Row
                    seen = set()
                    for r in c.execute(
                        "SELECT id, at, surface, place, text, title, url FROM item "
                        "WHERE at>=? AND at<? AND COALESCE(private,0)=0 AND COALESCE(hidden,0)=0 "
                        "ORDER BY at ASC",
                        (d0, d1),
                    ):
                        txt = " ".join(str(r["text"] or "").split())[:220]
                        title = " ".join(str(r["title"] or "").split())[:120]
                        url = str(r["url"] or "").strip()
                        snippet = txt or title
                        if not snippet:
                            continue
                        dedupe = (str(r["place"] or ""), snippet[:80].lower())
                        if dedupe in seen:
                            continue
                        seen.add(dedupe)
                        t_str = _dt.datetime.fromtimestamp(float(r["at"])).strftime("%H:%M")
                        # Keep only domain/repo hint from URL (avoid query noise)
                        url_hint = ""
                        if "github.com/" in url:
                            m = re.search(r"github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)", url)
                            url_hint = f"github.com/{m.group(1)}" if m else "github.com"
                        items.append({
                            "id": f"e{len(items) + 1}",
                            "time": t_str,
                            "where": str(r["place"] or r["surface"] or "")[:36],
                            "text": snippet,
                            "url_hint": url_hint,
                        })
                finally:
                    c.close()
            except Exception:
                pass

        # Also include known active desktop projects from focus/workspace hints
        workspace_hint = self.home.parent / "dhriti-repo"
        detected_projects: List[str] = []
        if workspace_hint.exists():
            detected_projects.append("dhriti-repo")

        top_apps = [
            {"name": k, "mins": round(v / 60)}
            for k, v in sorted(app_totals.items(), key=lambda kv: -kv[1])[:10]
            if v >= 60
        ]
        return {
            "day": day,
            "detected_projects": detected_projects,
            "top_apps": top_apps,
            "events": items[:40],
        }

    def analyze_day(self, day: str = "", allow_online: bool = True) -> dict:
        """Build connected project stories + explicit ruled-out items for a day."""
        day = day or _dt.date.today().isoformat()
        ev = self.gather_day_evidence(day)
        events = ev["events"]
        if not events and not ev["top_apps"]:
            return {"ok": True, "day": day, "stories": [], "ruled_out": [], "source": "empty"}

        key_raw = json.dumps(ev, sort_keys=True, ensure_ascii=False)
        cache_key = hashlib.sha256(key_raw.encode("utf-8")).hexdigest()[:32]

        if not allow_online:
            try:
                from .caching import AnswerCache
                cached = AnswerCache(self.home).get("project_stories", CACHE_VERSION, "multi", cache_key)
                if isinstance(cached, dict):
                    return {"ok": True, "day": day, **cached, "source": "cache"}
            except Exception:
                pass
            return {"ok": True, "day": day, "stories": [], "ruled_out": [], "source": "miss"}

        env_file = self._env_file()
        if not env_file:
            return {"ok": False, "day": day, "error": "no env_file configured"}

        prompt = (
            "You are Dhriti's Detective. Given one day's safe activity (top apps with minutes + "
            "timestamped prompts/searches/AI chats), connect fragmented traces into honest, coherent "
            "**project stories** — and EXPLICITLY rule out unrelated items.\n\n"
            "Think like a smart detective:\n"
            "- Indirect mentions belong together when the evidence fits (e.g. a Telugu 'dha' logo curl, "
            "fonts like Montserrat/Lora, GitHub repo audits, butler dialogue questions, and Antigravity IDE time "
            "can all belong to the user's `Dhriti` project story!).\n"
            "- Do NOT over-connect unrelated news, entertainment, generic definitions, or unrelated sites — "
            "put those in `ruled_out` with a crisp reason.\n"
            "- Distinguish *doing hands-on work* vs *delegating to AI (Antigravity IDE, Claude)* vs *discussing/designing*.\n"
            "- Be honest about certainty: use `fact` (explicitly named project/repo), `strong` (clear context link), "
            "or `likely` (plausible timing/theme link).\n\n"
            "Return STRICT JSON with exactly these keys:\n"
            '{\n'
            '  "stories": [\n'
            '    {\n'
            '      "project": "canonical project name (e.g. Dhriti)",\n'
            '      "summary": "2 crisp sentences telling what actually happened across IDE, chats, and searches",\n'
            '      "role_note": "honest note on how time was spent (e.g. mostly delegated to AI + design discussion, not hands-on coding)",\n'
            '      "chapters": [\n'
            '        {"title": "short chapter name", "event_ids": ["e1", "e2"], "why": "short reason"}\n'
            '      ],\n'
            '      "linked_apps": [{"app": "app name", "confidence": "strong|likely", "why": "short reason"}]\n'
            '    }\n'
            '  ],\n'
            '  "ruled_out": [\n'
            '    {"event_id": "e5", "label": "short label", "why": "why this does NOT belong to the project story"}\n'
            '  ]\n'
            '}\n\n'
            f"DAY EVIDENCE:\n{json.dumps(ev, ensure_ascii=False)}"
        )

        parsed, tag, _chars, _ms, from_cache = call_multi_json(
            env_file=env_file,
            prompt=prompt,
            part="project_stories",
            home=self.home,
            max_tokens=1400,
            timeout=25.0,
            cache_version=CACHE_VERSION,
            cache_key=cache_key,
        )
        if not parsed:
            return {"ok": False, "day": day, "stories": [], "ruled_out": [], "source": "unavailable"}

        out = {
            "stories": parsed.get("stories") if isinstance(parsed.get("stories"), list) else [],
            "ruled_out": parsed.get("ruled_out") if isinstance(parsed.get("ruled_out"), list) else [],
        }
        return {"ok": True, "day": day, **out, "source": "cache" if from_cache else tag}
