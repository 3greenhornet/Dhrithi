"""Cross-surface Project Detective (`ProjectStories`).

Connects fragmented activity across desktop IDEs (`Antigravity IDE`, `VS Code`,
`Cursor`, `Windsurf`, `PyCharm`, `IntelliJ`), AI chats (`ChatGPT`, `Google AI`,
`Claude`), web searches, and design lookups into honest, readable **project
stories** — AND explicitly rules out unrelated items so it never over-connects.

Key principles:
- Privacy first: only reads `COALESCE(private,0)=0 AND COALESCE(hidden,0)=0`.
- Zero invasive keylogging: extracts workspace folder & filename purely from
  standard IDE window titles (`extract_project_from_title()`).
- Order of asking: what the resolver (pieces.py) already decided stands — placed
  events are carried under their undertaking and are never asked again; the model
  is asked only for what the resolver left waiting.
- Honest uncertainty: marks links with explicit evidence strength
  (`fact` | `strong` | `likely` — never a percentage, a number is a costume),
  carries the runner-up reading beside the favourite, and appends each day's
  story to the undertaking's case file instead of re-deciding it nightly.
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
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .llm import call_multi_json

CACHE_VERSION = "proj_v3"              # v3: the resolver's placed events are no longer asked again, and the answer may carry an alternate reading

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
        """Collect safe IDE/app durations and non-private prompts/URLs for one day.

        The IDE window titles the screen already saw are parsed here (the parser stood
        unwired while the collector read only site names), so a day's workspaces and
        active files come from evidence, not from one hard-coded path hint.
        """
        d0 = _dt.datetime.strptime(day, "%Y-%m-%d").timestamp()
        d1 = d0 + 86400

        # 1. Screen time app totals (including Antigravity, Claude app, VS Code, etc.),
        #    with IDE windows parsed into workspace + active file
        app_totals: Dict[str, float] = {}
        ide_mins: Dict[str, float] = {}
        ide_files: Dict[str, str] = {}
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
                        # an IDE window: the topic holds a few words of its title — parse
                        # the workspace and the active file out of it, nothing more
                        appname = str(r["app"] or "").strip()
                        if _IDE_NAMES.match(appname) and dur > 0:
                            got = extract_project_from_title(str(r["topic"] or ""), appname)
                            if got["project"]:
                                ide_mins[got["project"]] = ide_mins.get(got["project"], 0.0) + dur
                                if got["file"]:
                                    ide_files[got["project"]] = got["file"]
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
                            "real_id": str(r["id"] or ""),   # the record's own id: where the resolver's word is joined
                            "time": t_str,
                            "where": str(r["place"] or r["surface"] or "")[:36],
                            "text": snippet,
                            "url_hint": url_hint,
                        })
                finally:
                    c.close()
            except Exception:
                pass

        # 3. Workspaces from evidence first; the folder hint stays as one input, not the truth
        detected_projects: List[str] = []
        for name, _mins in sorted(ide_mins.items(), key=lambda kv: -kv[1]):
            if name and name not in detected_projects:
                detected_projects.append(name[:60])
        workspace_hint = self.home.parent / "dhriti-repo"
        if workspace_hint.exists() and "dhriti-repo" not in [p.lower() for p in detected_projects]:
            detected_projects.append("dhriti-repo")

        # 4. Order of asking: what the resolver already decided stands, and the model
        #    is asked only for what it left waiting. The items the resolver placed into
        #    an undertaking move under that undertaking's name (their grouping is
        #    decided); the rest are ranked by likely project relevance, and the time
        #    order is kept among the chosen: the earliest-40 cap lost the evening on a
        #    busy day and starved the model of exactly the evidence that names the work
        placed_of: Dict[str, Tuple[str, str]] = {}   # real item id -> (piece id, piece name)
        obs_db = self.home / "observer.sqlite3"
        if obs_db.exists():
            try:
                c = sqlite3.connect(obs_db, timeout=5)
                try:
                    c.row_factory = sqlite3.Row
                    for r in c.execute(
                        "SELECT s.id AS sid, p.id AS pid, p.name AS pname FROM placed x "
                        "JOIN step s ON s.id=x.step JOIN piece p ON p.id=x.piece "
                        "WHERE s.at>=? AND s.at<? AND s.private=0 AND x.piece<>''",
                        (d0, d1),
                    ):
                        placed_of[str(r["sid"])] = (str(r["pid"] or ""), str(r["pname"] or "")[:60])
                finally:
                    c.close()
            except Exception:
                placed_of = {}
        by_piece: Dict[str, List[dict]] = {}
        event_piece: Dict[str, str] = {}
        remainder: List[dict] = []
        for e in items:
            got = placed_of.get(e["real_id"])
            clean = {k: v for k, v in e.items() if k != "real_id"}
            if got and got[0]:
                by_piece.setdefault(got[0], []).append(clean)
                event_piece[e["id"]] = got[0]
            else:
                remainder.append(clean)

        aliases = {normalize_project_key(p): p for p in detected_projects}
        def _score(ev: dict) -> float:
            s = 0.0
            blob = f"{ev.get('text', '')} {ev.get('url_hint', '')}".lower()
            for k in aliases:
                if k and k in normalize_project_key(blob):
                    s += 3.0
            if ev.get("url_hint"):
                s += 0.5
            return s
        ranked = sorted(remainder, key=lambda e: -_score(e))[:40]
        events = sorted(ranked, key=lambda e: e["time"])

        ide_sessions = [
            {"app_project": name, "mins": round(mins / 60), "active_file": ide_files.get(name, "")}
            for name, mins in sorted(ide_mins.items(), key=lambda kv: -kv[1])[:6] if mins >= 60
        ]
        # 5. What the resolver (pieces.py) already decided the day's items belong to:
        #    the name, the standing, how many steps — and now the day's own placed
        #    events themselves, under the name they were placed into (the grouping is
        #    decided; the stories are not asked the same question a second time).
        #    Private items never move: they were never in this list at all. An
        #    undertaking also carries its case file — what its story was on earlier
        #    days — so the day's answer knows what stood before.
        undertakings: List[dict] = []
        if obs_db.exists():
            try:
                c = sqlite3.connect(obs_db, timeout=5)
                try:
                    c.row_factory = sqlite3.Row
                    for r in c.execute(
                        "SELECT p.id AS pid, p.name, p.what, COUNT(*) AS n FROM placed x "
                        "JOIN step s ON s.id=x.step JOIN piece p ON p.id=x.piece "
                        "WHERE s.at>=? AND s.at<? AND s.private=0 AND x.piece<>'' "
                        "GROUP BY p.id ORDER BY n DESC LIMIT 8",
                        (d0, d1),
                    ):
                        u = {
                            "name": str(r["name"] or "")[:60],
                            "what": str(r["what"] or "")[:120],
                            "items": int(r["n"] or 0),
                        }
                        mine = by_piece.pop(str(r["pid"] or ""), [])
                        if mine:                      # already in time order; ten anchors are enough for a story
                            u["events"] = mine[:10]
                        f = self._file_rows(c, str(r["pid"] or ""), day)
                        if f:
                            u["file"] = f
                        undertakings.append(u)
                finally:
                    c.close()
            except Exception:
                pass
        # placed events whose undertaking fell outside the top eight are not hidden:
        # they go back to the remainder, where the model may still see them as open items
        for mine in by_piece.values():
            remainder.extend(mine)
        if by_piece:
            ranked = sorted(remainder, key=lambda e: -_score(e))[:40]
            events = sorted(ranked, key=lambda e: e["time"])

        top_apps = [
            {"name": k, "mins": round(v / 60)}
            for k, v in sorted(app_totals.items(), key=lambda kv: -kv[1])[:10]
            if v >= 60
        ]

        # 6. Commits, when the operator named repositories (git_repos.txt): git
        #    records results no window title shows, and a Co-Authored-By line is
        #    actor evidence the commit itself states. Off unless named: no file,
        #    no rows, nothing changes
        commits: List[dict] = []
        try:
            from .git_evidence import day_commits
            commits = day_commits(self.home, day)
        except Exception:
            commits = []

        # 7. Agent sessions and test runs, when the operator installed the
        #    hooks (integrations/hooks/): the agent's own record is actor
        #    evidence the tool itself wrote, and a green run is the runner's
        #    own word. Off unless the event file exists: no file, no rows,
        #    nothing changes
        agent_sessions: List[dict] = []
        test_runs: List[dict] = []
        try:
            from .agent_evidence import day_sessions, day_test_runs
            agent_sessions = day_sessions(self.home, day)
            test_runs = day_test_runs(self.home, day)
        except Exception:
            agent_sessions, test_runs = [], []

        out = {
            "day": day,
            "detected_projects": detected_projects,
            "ide_sessions": ide_sessions,
            "undertakings": undertakings,
            "top_apps": top_apps,
            "commits": commits,
            "agent_sessions": agent_sessions,
            "test_runs": test_runs,
            "events": events,
        }
        if event_piece:
            out["_event_piece"] = event_piece   # internal: which day event belongs to which undertaking, for the case file
        return out

    def _file_rows(self, c: sqlite3.Connection, piece: str, before_day: str) -> List[dict]:
        """An undertaking's case file: what its story was on earlier days (never the
        asked day itself — the file says what stood BEFORE, or there is nothing to
        contradict). Newest first, five at most."""
        try:
            rows = c.execute(
                "SELECT day, said, evidence, change FROM case_file WHERE piece=? AND day<? "
                "ORDER BY day DESC LIMIT 5",
                (piece, before_day),
            ).fetchall()
            return [{"day": str(r[0]), "said": str(r[1] or "")[:200],
                     "evidence": int(r[2] or 0), **({"change": str(r[3] or "")[:200]} if r[3] else {})}
                    for r in rows]
        except Exception:
            return []

    def analyze_day(self, day: str = "", allow_online: bool = True) -> dict:
        """Build connected project stories + explicit ruled-out items for a day."""
        day = day or _dt.date.today().isoformat()
        ev = self.gather_day_evidence(day)
        events = ev["events"]
        # a day the resolver placed everything in is not empty: its undertakings
        # carry the day's events, and the story of decided work is still worth telling
        placed_any = any(u.get("events") for u in (ev.get("undertakings") or []))
        if not events and not ev["top_apps"] and not placed_any:
            return {"ok": True, "day": day, "stories": [], "ruled_out": [], "source": "empty"}

        # One consent gate for every cloud analysis of activity: the env file alone
        # is not permission. Off = the day's cache may still answer (it was made
        # under consent), and nothing new is asked of any provider.
        from .tester import online_ok
        allow_online = allow_online and online_ok(self.home)

        # what the model is asked: the day's evidence without the internal joins
        payload = {
            "day": ev["day"],
            "detected_projects": ev["detected_projects"],
            "ide_sessions": ev["ide_sessions"],
            "undertakings": [{k: v for k, v in u.items() if k != "pid"} for u in ev["undertakings"]],
            "top_apps": ev["top_apps"],
            "commits": ev["commits"],
            "agent_sessions": ev["agent_sessions"],
            "test_runs": ev["test_runs"],
            "events": ev["events"],
        }
        key_raw = json.dumps(payload, sort_keys=True, ensure_ascii=False)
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

        commits_note = ""
        if ev.get("commits"):
            commits_note = (
                "- `commits` are this day's own commits from the operator's named repositories; a `with` name\n"
                "  is a co-author the commit itself names — often an AI — which is actor evidence, not a guess.\n"
                "  They show what reached a finished state; never infer more than they say.\n"
            )
        agent_note = ""
        if ev.get("agent_sessions") or ev.get("test_runs"):
            agent_note = (
                "- `agent_sessions` are the agents' own record (Antigravity / Claude Code hooks): the session,\n"
                "  the workspace folder, the submitted task's first words, the tools used, how long. A session\n"
                "  is the agent at work — actor evidence the tool itself recorded; the person's own reviewing,\n"
                "  directing and correcting are a different contribution, told apart, never merged into it.\n"
                "- `test_runs` are the runner's own numbers: how many tests, and whether the run was green.\n"
                "  Green is the runner's word, never a story's.\n"
            )
        prompt = (
            "You are Dhriti's Detective. Given one day's safe activity (top apps with minutes, IDE\n"
            "workspaces parsed from window titles, timestamped prompts/searches/AI chats, and the\n"
            "undertakings Dhriti's own resolver has already decided), connect fragmented traces into\n"
            "honest, coherent **project stories** — and EXPLICITLY rule out unrelated items.\n\n"
            "Think like a careful detective:\n"
            "- Work for ANY project, not a known one: indirect mentions belong together when the\n"
            "  evidence fits (a design idea, its font and image research, a repo audit of the same\n"
            "  work, and IDE time in that workspace can be one story; a different project with a\n"
            "  similar name stays separate).\n"
            "- IDE workspaces in `ide_sessions` are evidence from the window titles themselves:\n"
            "  use them to anchor which project the coding time served.\n"
            f"{agent_note}"
            "- `undertakings` is what Dhriti's own resolver already decided the day's items belong\n"
            "  to, and each carries the `events` it placed there: their grouping is decided — use\n"
            "  them as anchors for your stories, never re-decide them, never put them in `ruled_out`.\n"
            "  A story that contradicts an undertaking needs stronger evidence than one that\n"
            "  agrees; never invent a second opinion where one exists. An undertaking's `file` is\n"
            "  what its story was on earlier days: a story that contradicts the file needs stronger\n"
            "  evidence still, and names what changed in `change`.\n"
            "- `events` is what the resolver left waiting — the open question is what these belong to.\n"
            f"{commits_note}"
            "- Do NOT over-connect unrelated news, entertainment, generic definitions, or unrelated sites —\n"
            "  put those in `ruled_out` with a crisp reason (only events from `events`, never an\n"
            "  undertaking's placed events).\n"
            "- Distinguish *doing hands-on work* vs *delegating to AI* vs *discussing/designing* — but\n"
            "  claim a distinction only where the evidence shows it.\n"
            "- Be honest about certainty: use `fact` (explicitly named project/repo), `strong` (clear context link),\n"
            "  or `likely` (plausible timing/theme link). A percentage or a number is not certainty, it is a\n"
            "  costume — an entry wearing one is refused.\n"
            "- Competing readings: return for each story the best reading AND the runner-up you\n"
            "  considered in `alternate` — the same events can tell two stories; the runner-up carries\n"
            "  its own event ids and why it lost. A favourite with no real event ids loses to a\n"
            "  runner-up that has them; when both stand, the day shows both readings.\n"
            "- Every event id and app name you use MUST come from the DAY EVIDENCE below; anything\n"
            "  invented is dropped before it is shown.\n\n"
            "Return STRICT JSON with exactly these keys:\n"
            '{\n'
            '  "stories": [\n'
            '    {\n'
            '      "project": "canonical project name (as the evidence names it)",\n'
            '      "summary": "2 crisp sentences telling what actually happened across IDE, chats, and searches",\n'
            '      "role_note": "honest note on how time was spent (e.g. mostly delegated to AI + design discussion, not hands-on coding)",\n'
            '      "chapters": [\n'
            '        {"title": "short chapter name", "event_ids": ["e1", "e2"], "why": "short reason"}\n'
            '      ],\n'
            '      "linked_apps": [{"app": "app name", "confidence": "strong|likely", "why": "short reason"}],\n'
            '      "alternate": {"project": "the runner-up reading", "summary": "1-2 sentences", "why": "why it lost", "event_ids": ["e3"]},\n'
            '      "change": "what changed vs the earlier days in the file, or continues"\n'
            '    }\n'
            '  ],\n'
            '  "ruled_out": [\n'
            '    {"event_id": "e5", "label": "short label", "why": "why this does NOT belong to the project story"}\n'
            '  ]\n'
            '}\n\n'
            f"DAY EVIDENCE:\n{json.dumps(payload, ensure_ascii=False)}"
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

        out = self._validate(parsed, ev)
        # the case file: each day's story appended under the undertaking it served —
        # appended, never re-decided, so the history stays visible instead of being
        # re-told differently every night
        event_piece = ev.get("_event_piece") or {}
        self._case_file_write(day, out.get("stories", []), event_piece)
        self._attach_files(day, out.get("stories", []), event_piece)
        return {"ok": True, "day": day, **out, "source": "cache" if from_cache else tag}

    @staticmethod
    def _story_piece(st: dict, event_piece: Dict[str, str]) -> str:
        """The undertaking a story served: the one most of its placed events belong to."""
        counts: Dict[str, int] = {}
        for ch in (st.get("chapters") or []):
            for i in (ch.get("event_ids") or []):
                piece = event_piece.get(str(i))
                if piece:
                    counts[piece] = counts.get(piece, 0) + 1
        return max(counts, key=lambda k: counts[k]) if counts else ""

    def _attach_files(self, day: str, stories: List[dict], event_piece: Dict[str, str]) -> None:
        """The whole file on the story's card: what this undertaking's story was,
        day by day, up to and including this day. Read-only; the write already happened."""
        try:
            c = sqlite3.connect(self.home / "observer.sqlite3", timeout=5)
            try:
                for st in stories:
                    piece = self._story_piece(st, event_piece)
                    if not piece:
                        continue
                    rows = c.execute(
                        "SELECT day, said, evidence, change FROM case_file WHERE piece=? AND day<=? "
                        "ORDER BY day DESC LIMIT 5",
                        (piece, day),
                    ).fetchall()
                    if rows:
                        st["file"] = [{"day": str(r[0]), "said": str(r[1] or "")[:200],
                                        "evidence": int(r[2] or 0), **({"change": str(r[3] or "")[:200]} if r[3] else {})}
                                       for r in reversed(rows)]
            finally:
                c.close()
        except Exception:
            pass

    def _validate(self, parsed: dict, ev: Dict[str, object]) -> dict:
        """A story may claim only what the day's evidence can back.

        The model may name any event id or app; only the ones that exist in this
        day's evidence survive — the placed events of an undertaking count as real
        (they are its anchors), but only what the resolver left waiting may be
        ruled out: the resolver's word is not overruled by the stories. A story
        left with no chapter is an unbacked story, and an unbacked story is not
        told — unless its runner-up rests on real ids, and then the runner-up is
        told: the stronger reading wins. A confidence that is not exactly one of
        the three words is refused, never re-dressed: a number without calibration
        is a costume.
        """
        events = ev.get("events") or []
        valid_ids = {str(e.get("id")) for e in events if isinstance(e, dict)}
        open_ids = set(valid_ids)                      # what the resolver left waiting: only these may be ruled out
        for u in (ev.get("undertakings") or []):
            if isinstance(u, dict):
                valid_ids.update(str(e.get("id")) for e in (u.get("events") or []) if isinstance(e, dict))
        known_apps = [str(a.get("name") or "").lower() for a in (ev.get("top_apps") or []) if isinstance(a, dict)]
        known_apps += [str(s.get("app_project") or "").lower() for s in (ev.get("ide_sessions") or []) if isinstance(s, dict)]

        def _txt(x, n: int) -> str:
            return " ".join(str(x or "").split())[:n]

        def _app_ok(name: str) -> bool:
            n = name.lower()
            return any(n and (n in a or a in n) for a in known_apps if a)

        def _alternate(st: dict) -> Optional[dict]:
            """The runner-up, kept only when it rests on at least one real id."""
            alt = st.get("alternate")
            if not isinstance(alt, dict):
                return None
            ids = [str(i) for i in (alt.get("event_ids") if isinstance(alt.get("event_ids"), list) else []) if str(i) in valid_ids]
            if not ids:
                return None
            return {"project": _txt(alt.get("project"), 60), "summary": _txt(alt.get("summary"), 300),
                    "why": _txt(alt.get("why"), 160), "event_ids": ids[:12]}

        stories, dropped, refused = [], 0, 0
        raw = parsed.get("stories") if isinstance(parsed.get("stories"), list) else []
        for st in raw:
            if not isinstance(st, dict):
                dropped += 1
                continue
            project = _txt(st.get("project"), 60)
            if not project:
                dropped += 1
                continue
            alt = _alternate(st)
            chapters = []
            for ch in (st.get("chapters") if isinstance(st.get("chapters"), list) else []):
                if not isinstance(ch, dict):
                    continue
                ids = [str(i) for i in (ch.get("event_ids") if isinstance(ch.get("event_ids"), list) else []) if str(i) in valid_ids]
                if ids:
                    chapters.append({"title": _txt(ch.get("title"), 80), "event_ids": ids, "why": _txt(ch.get("why"), 160)})
            if not chapters and alt:
                # the favourite rests on nothing real; the runner-up that has the ids is told
                stories.append({
                    "project": alt["project"] or project,
                    "summary": alt["summary"],
                    "role_note": "",
                    "chapters": [{"title": "the runner-up reading", "event_ids": alt["event_ids"], "why": alt["why"]}],
                    "linked_apps": [],
                    "took": "alternate",
                })
                continue
            if not chapters:
                dropped += 1
                continue
            linked = []
            for ap in (st.get("linked_apps") if isinstance(st.get("linked_apps"), list) else []):
                if not isinstance(ap, dict):
                    continue
                name = _txt(ap.get("app"), 60)
                conf = ap.get("confidence")
                if not name or not _app_ok(name):
                    continue
                if conf not in ("fact", "strong", "likely"):
                    refused += 1          # a percentage is a costume: the entry is refused, never re-dressed as likely
                    continue
                linked.append({"app": name, "confidence": conf, "why": _txt(ap.get("why"), 160)})
            got = {
                "project": project,
                "summary": _txt(st.get("summary"), 400),
                "role_note": _txt(st.get("role_note"), 300),
                "chapters": chapters,
                "linked_apps": linked,
            }
            change = _txt(st.get("change"), 200)
            if change and change.lower() != "continues":
                got["change"] = change        # a named change is kept as a named change, not a new truth
            if alt:
                fav_ids = {i for ch in chapters for i in ch["event_ids"]}
                alt["differ"] = [i for i in alt["event_ids"] if i not in fav_ids][:12]   # what would tell the two readings apart
                got["alternate"] = alt
            stories.append(got)
        ruled_out = []
        for ro in (parsed.get("ruled_out") if isinstance(parsed.get("ruled_out"), list) else []):
            if isinstance(ro, dict) and str(ro.get("event_id")) in open_ids:
                ruled_out.append({"event_id": str(ro.get("event_id")), "label": _txt(ro.get("label"), 80), "why": _txt(ro.get("why"), 160)})
        out = {"stories": stories, "ruled_out": ruled_out, "unbacked_dropped": dropped}
        if refused:
            out["refused_confidence"] = refused
        return out

    def _case_file_write(self, day: str, stories: List[dict], event_piece: Dict[str, str]) -> None:
        """Append the day's story to the undertaking it served. One row per piece
        per day: a fuller telling replaces a thinner one, never the other way, and
        nothing is re-decided — what the day said stands in the file with its date
        and its evidence count. Best effort: a busy database never breaks the story."""
        if not stories:
            return
        try:
            c = sqlite3.connect(self.home / "observer.sqlite3", timeout=5)
            try:
                c.execute(
                    "CREATE TABLE IF NOT EXISTS case_file ("
                    "piece TEXT, day TEXT, said TEXT, evidence INTEGER, at REAL, change TEXT, "
                    "PRIMARY KEY (piece, day))"
                )
                for st in stories:
                    piece = self._story_piece(st, event_piece)
                    if not piece:
                        continue
                    said = " ".join(str(st.get("summary") or "").split())[:400]
                    evidence = sum(len(ch.get("event_ids") or []) for ch in (st.get("chapters") or []))
                    change = " ".join(str(st.get("change") or "").split())[:200]
                    c.execute(
                        "INSERT INTO case_file VALUES (?,?,?,?,?,?) "
                        "ON CONFLICT(piece, day) DO UPDATE SET said=excluded.said, evidence=excluded.evidence, "
                        "at=excluded.at, change=excluded.change WHERE excluded.evidence>=case_file.evidence",
                        (piece, day, said, evidence, time.time(), change),
                    )
                c.commit()
            finally:
                c.close()
        except Exception:
            pass
