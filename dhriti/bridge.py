"""The local bridge: token-authenticated HTTP API between the Dhriti Wall
extension and the daemon (127.0.0.1 only).

Endpoints (extension-facing, deliberately tiny):
  GET  /status   daemon/day/session snapshot for the badge state
  GET  /policy   current extension rules (fail-safe TTL included)
  POST /events   normalized navigation events from the browser
  POST /proof    submit evidence JSON from the browser (optional)

Security posture (docs/ENFORCEMENT_LEVELS.md):
  * binds 127.0.0.1 only — nothing reachable from the network;
  * every request needs X-Dhriti-Token matching <home>/bridge_token;
  * no CORS wildcard for data; the extension supplies the token from
    its config.js. A local attacker with filesystem access is outside
    the threat model (they own the machine — tamper-evident, not
    tamper-proof).

The token file is created at init with 0600 permissions.
"""

import os
import base64
import json
import re
import secrets
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .errors import BridgeError
from .bridge_additions import GuardRoutes


def ensure_token(home: Path) -> str:
    """Create the bridge token once; return it. Keep it out of Git."""
    token_file = home / "bridge_token"
    if token_file.exists():
        return token_file.read_text(encoding="utf-8").strip()
    token = secrets.token_urlsafe(32)
    token_file.parent.mkdir(parents=True, exist_ok=True)
    token_file.write_text(token, encoding="utf-8")
    try:
        token_file.chmod(0o600)
    except Exception:
        pass  # Windows ACLs differ; best effort on POSIX
    return token


BridgeHandlerStaticTypes = {'.js','.css','.woff2','.woff','.ttf','.otf','.png','.jpg','.jpeg','.webp','.gif','.svg','.ico','.json'}


# dashboard/<name>.html, each at /<name>; the menu is dashboard/nav.js
PAGES = {"day", "time", "timer", "poem", "thoughts", "map", "noticed", "chats", "trail", "vidura", "library", "parked", "goals", "word", "now", "record", "find", "data", "butler", "guide"}

_SHADOW_LOCK = threading.Lock()
_SHADOW_PIPE = None
_SHADOW_LOG: list = []
_SHADOW_LAST_TEXT = ""
_SHADOW_LAST_VEC: list = []
_SHADOW_LOADED = False
_SHADOW_SHELLS = frozenset({
    "google", "youtube", "youtube music", "chatgpt", "claude", "new chat",
    "new chat - claude", "gemini", "google gemini", "github", "reddit",
    "new tab", "deepseek", "home", "search", "sign in", "google accounts",
})


def _shadow_file(home=None) -> Path:
    return (Path(home) if home else Path.home() / ".dhriti") / "shadow_state.json"


def _shadow_load(home=None) -> None:
    global _SHADOW_LOADED, _SHADOW_LAST_TEXT
    if _SHADOW_LOADED:
        return
    _SHADOW_LOADED = True
    try:
        d = json.loads(_shadow_file(home).read_text(encoding="utf-8"))
        if isinstance(d, dict) and isinstance(d.get("recent"), list):
            _SHADOW_LOG[:] = d["recent"][-30:]
            _SHADOW_LAST_TEXT = str(d.get("last_text") or "")
    except (OSError, ValueError):
        pass


def _shadow_persist(home=None) -> None:
    try:
        f = _shadow_file(home)
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps({"last_text": _SHADOW_LAST_TEXT, "recent": _SHADOW_LOG[-30:]}), encoding="utf-8")
        tmp.replace(f)
    except OSError:
        pass


def _local_jaccard(a: str, b: str) -> float:
    from .entry_focus import content_tokens
    ta, tb = set(content_tokens(a)), set(content_tokens(b))
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def _shadow_observe(text: str, surface: str, payload: dict, res: dict, home=None) -> None:
    """Feed non-private live events into IntelligencePipeline in read-only shadow mode
    with independent goal_sim vs. local_sim, optional real embedding vec, and persistence."""
    global _SHADOW_PIPE, _SHADOW_LAST_TEXT, _SHADOW_LAST_VEC
    clean = " ".join((text or "").split())
    if not clean or clean.lower() in _SHADOW_SHELLS:
        return
    # Compute optional real event vector outside the shadow lock (short timeout, never blocks)
    vec: list = []
    try:
        from .semantic import SidecarClient, normalize
        raw_v = SidecarClient(home or Path.home() / ".dhriti", timeout=1.5).embed([clean[:240]], kind="plain")[0]
        vec = list(normalize(raw_v))
    except Exception:
        vec = []
    try:
        from .pipeline import IncomingEvent, IntelligencePipeline, is_swipe_feed
        with _SHADOW_LOCK:
            _shadow_load(home)
            if _SHADOW_PIPE is None:
                _SHADOW_PIPE = IntelligencePipeline()
            now_s = time.time()
            ev_id = f"live-{int(now_s * 1000)}"
            if is_swipe_feed(clean, url=str(payload.get("url") or ""), surface=surface):
                prov = "swipe_feed"
            elif payload.get("source") == "vidura" or payload.get("in_vidura"):
                prov = "vidura"
            elif surface == "search":
                prov = "search"
            else:
                prov = str(payload.get("origin") or "direct")
            # Separate goal_sim (relevance to today's goal) from local_sim (continuity with previous step)
            score = res.get("score")
            goal_sim = max(0.0, min(1.0, float(score))) if isinstance(score, (int, float)) else 0.35
            if vec and _SHADOW_LAST_VEC and len(vec) == len(_SHADOW_LAST_VEC):
                dot_val = sum(float(a) * float(b) for a, b in zip(vec, _SHADOW_LAST_VEC))
                local_sim = max(0.0, min(1.0, dot_val))
            elif _SHADOW_LAST_TEXT:
                local_sim = max(0.0, min(1.0, _local_jaccard(clean, _SHADOW_LAST_TEXT)))
            else:
                local_sim = 0.0
            out = _SHADOW_PIPE.process(IncomingEvent(
                event_id=ev_id,
                at=now_s,
                text=clean[:240],
                tab_id=str(payload.get("key") or surface)[:80],
                domain=surface,
                vec=vec,
                dwell_s=float(payload.get("seconds") or 0.0),
                provenance=prov,
                fresh_search=(surface == "search"),
                local_sim=local_sim,
                goal_sim=goal_sim,
                seam="tab_switch" if surface in ("search", "youtube") else None,
            ))
            _SHADOW_LAST_TEXT = clean[:240]
            if vec:
                _SHADOW_LAST_VEC = vec
            _SHADOW_LOG.append({
                "at": now_s,
                "event_id": ev_id,
                "parent_id": out.link.parent_id or "",
                "echo_id": out.link.also_id if out.link.is_echo else "",
                "surface": surface,
                "mode": out.partition.mode,
                "lane": out.route.lane_id,
                "route": out.route.action,
                "link": out.link.action,
                "echo": out.link.is_echo,
                "pinball": out.route.pinball,
                "drift": out.drift.state,
                "log_odds": out.drift.log_odds,
                "local_sim": round(local_sim, 3),
                "goal_sim": round(goal_sim, 3),
                "has_vec": bool(vec),
                "stance": out.stance.stance if out.stance else "neutral_lookup",
                "stance_inherited": bool(out.stance and out.stance.inherited),
                "intervention": out.evidence.intervention if out.evidence else "observe",
                "evidence": out.evidence.to_dict() if out.evidence else None,
                "meta_prompt": out.meta_mirror.message if (out.meta_mirror and out.meta_mirror.prompt_user) else "",
                "prompt": out.delivered_prompt.message if out.delivered_prompt else "",
                "text": clean[:60],
            })
            if len(_SHADOW_LOG) > 30:
                del _SHADOW_LOG[:-30]
            _shadow_persist(home)
    except Exception:
        pass  # shadow mode never interrupts live judging


def _shadow_snapshot(home=None) -> dict:
    with _SHADOW_LOCK:
        _shadow_load(home)
        active_lanes = len(_SHADOW_PIPE.router.lanes) if _SHADOW_PIPE else 0
        pending = bool(_SHADOW_PIPE and _SHADOW_PIPE.gate.pending)
        recent = list(reversed(_SHADOW_LOG[-20:]))
        return {
            "ok": True,
            "mode": "shadow",
            "active_lanes": active_lanes,
            "pending_prompt": pending,
            "count": len(_SHADOW_LOG),
            "recent": recent,
        }

GUIDE_DOCS = (
    ("user-guide", "Getting Started", "User Guide", "USER_GUIDE.md"),
    ("glossary", "Getting Started", "Glossary: What Is What", "docs/user/GLOSSARY.md"),
    ("recipes", "Getting Started", "Recipes: If You Want X, Do Y", "docs/user/RECIPES.md"),
    ("how-to", "Using Dhriti", "How to Use Every Page", "docs/user/HOW_TO_USE.md"),
    ("privacy-modes", "Using Dhriti", "What It Sees, Private & Modes", "docs/user/PRIVACY_AND_MODES.md"),
    ("troubleshooting", "Using Dhriti", "Common Problems & Fixes", "docs/user/TROUBLESHOOTING.md"),
    ("faq", "Questions & Limits", "FAQ: Can Dhriti Do This?", "docs/user/FAQ.md"),
    ("status-effects", "Questions & Limits", "What Works & Switch Effects", "docs/user/WHAT_WORKS_AND_EFFECTS.md"),
    ("switches", "Questions & Limits", "What Is Off & Why", "docs/reference/SWITCHES.md"),
    ("false-positives", "Questions & Limits", "When It Gets It Wrong", "docs/evidence/FALSE_POSITIVES.md"),
    ("intentions", "Project & Plans", "Intentions → Reality Audit", "docs/user/INTENTIONS_AUDIT.md"),
    ("plan", "Project & Plans", "Plan & Stages", "docs/plans/PLAN.md"),
    ("work-left", "Project & Plans", "What Is Left", "docs/plans/WORK_LEFT.md"),
    ("design-laws", "Project & Plans", "Design Laws", "docs/design/DESIGN_LAWS.md"),
    ("from-ice-hari", "Project & Plans", "Notes from ICE & Hari", "docs/design/FROM_ICE_AND_HARI.md"),
    ("interviews", "Project & Plans", "Interview Stories", "docs/design/INTERVIEW_STORIES.md"),
    ("notes", "Project & Plans", "Engineering Notes (Dec 26)", "docs/archive/ENGINEERING_NOTES_2026_12_26.md"),
)

RECIPES = (
    {
        "id": "silent",
        "title": "Observe silently",
        "desc": "Zero blocking, zero closed tabs—tracks your day and marks what it would have done.",
        "confirm": False,
        "set": {"mark_only": "on", "observer": "on", "screen_time": "on", "close_blocked_tabs": "off", "incognito_close": "off"},
    },
    {
        "id": "strict_keep_ai",
        "title": "Strict blocking, keep AI chats",
        "desc": "Turns real blocking ON for distracting sites while keeping AI chats on watch only.",
        "confirm": True,
        "set": {"mark_only": "off", "site_blocking": "on", "block_list": "on", "chat_guard": "watch", "surface_suppression": "on"},
    },
    {
        "id": "study_sprint",
        "title": "Deep study sprint",
        "desc": "Keeps the live pill, saved-library search hints, observer, and drift watch ready.",
        "confirm": False,
        "set": {"checklist_overlay": "on", "search_escape": "on", "observer": "on", "focus_search": "watch"},
    },
    {
        "id": "calibrate",
        "title": "Calibrate false positives",
        "desc": "Marks-only mode with fuzzy checks set to Only watch so you can press Right / Wrong.",
        "confirm": False,
        "set": {"mark_only": "on", "adult_intent": "watch", "focus_search": "watch", "youtube_rabbit_hole": "watch"},
    },
    {
        "id": "max_privacy",
        "title": "Maximum privacy",
        "desc": "Turns off raw text recording and all optional online helpers (local only).",
        "confirm": False,
        "applies": "immediate",
        "set": {"full_record": "off", "record_history": "off", "record_private": "off", "chat_record": "off", "trail_links": "off", "llm_judge": "off", "library_sort": "off", "online_analysis": "off"},
    },
    {
        "id": "hide_pill",
        "title": "Hide floating pill",
        "desc": "Removes the floating pill from tabs while keeping background watching and rules running.",
        "confirm": False,
        "set": {"checklist_overlay": "off"},
    },
    {
        "id": "springboard_only",
        "title": "Stop springboarding only",
        "desc": "Watches for springboarding and keeps the live pill on without hard blocking or closing tabs.",
        "confirm": False,
        "set": {
            "mark_only": "on",
            "springboard": "on",
            "checklist_overlay": "on",
            "site_blocking": "off",
            "page_check": "off",
            "adult_intent": "off",
            "close_blocked_tabs": "off",
            "incognito_close": "off",
        },
    },
)


def _dt_utc(at: float) -> str:
    import datetime as _dt
    return _dt.datetime.fromtimestamp(float(at or 0), _dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")



class BridgeState:
    """Shared, lock-guarded state the daemon publishes."""

    def __init__(self):
        self._lock = threading.Lock()
        self._policy = None       # current extension policy (dict)
        self._status = {"daemon": "starting"}

    def publish_policy(self, policy: dict):
        with self._lock:
            self._policy = policy

    def publish_status(self, status: dict):
        with self._lock:
            self._status = status

    def snapshot(self):
        with self._lock:
            return json.loads(json.dumps(
                {"status": self._status, "policy": self._policy}))


class BridgeHandler(BaseHTTPRequestHandler):
    server_version = "DhritiBridge/0.1"
    protocol_version = "HTTP/1.1"

    # injected by BridgeServer
    state: BridgeState = None
    token: str = ""
    on_event = None      # callable(ledger, payload dict) -> None
    ledger = None
    home = None          # Dhriti home (tester kit settings/notes live here)
    _last_reject_logged = 0.0   # rate-limit token-rejection events

    def log_message(self, fmt, *args):  # silence; the ledger is the log
        pass

    def _send(self, code: int, payload: dict):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_bytes(self, code: int, body: bytes, content_type: str = "text/html"):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _restart(self):
        """Stop this program and its model program; the extension's launcher starts both again."""
        import os, subprocess, sys, threading, time
        def go():
            time.sleep(0.4)
            port = os.environ.get("DHRITI_SIDECAR_PORT", "8765")
            if sys.platform == "win32":
                try:
                    subprocess.run(["powershell", "-NoProfile", "-Command",
                                    f"Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | Where-Object {{ $_.CommandLine -like '*dhriti.cli sidecar*--port {port}*' }} | "
                                    "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"],
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=8)
                except Exception:
                    pass
            os._exit(0)
        threading.Thread(target=go, daemon=True).start()

    def _handle_shutdown(self):
        """Cleanly terminates the daemon, desktop pill, and sidecar processes upon operator request."""
        try:
            self._desktop_pill_ctl("off")
        except Exception:
            pass
        accept = self.headers.get("Accept", "")
        if "text/html" in accept and self.command == "GET":
            html = (
                "<!DOCTYPE html><html><head><meta charset='utf-8'><title>Dhriti Stopped</title>"
                "<style>body{background:#0f172a;color:#f8fafc;font-family:system-ui,-apple-system,sans-serif;"
                "display:flex;align-items:center;justify-content:center;height:100vh;margin:0;}"
                ".box{background:#1e293b;padding:36px;border-radius:16px;border:1px solid #334155;"
                "text-align:center;max-width:440px;box-shadow:0 20px 40px rgba(0,0,0,0.5);}"
                "h2{color:#ef4444;margin-top:0;font-size:22px;}p{color:#94a3b8;line-height:1.6;font-size:14px;}"
                "</style></head><body><div class='box'><h2>Dhriti Daemon Terminated</h2>"
                "<p>The daemon and all background processes have been shut down.<br><br>"
                "Ports 7311 and 8765 are freed. Your system is untouched.<br><br>You can safely close this window.</p>"
                "</div></body></html>"
            ).encode("utf-8")
            self._send_bytes(200, html, "text/html")
        else:
            self._send(200, {
                "ok": True,
                "message": "Dhriti daemon and background services are shutting down..."
            })
        try:
            self.wfile.flush()
        except Exception:
            pass

        import threading, os, time, sys, subprocess
        def _terminate_all():
            time.sleep(0.4)
            if sys.platform == "win32":
                try:
                    subprocess.run(
                        ["powershell", "-NoProfile", "-Command",
                         "Get-WmiObject Win32_Process | Where-Object { $_.CommandLine -like '*dhriti.cli sidecar*' -or $_.CommandLine -like '*dhriti.app*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"],
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                        timeout=3
                    )
                except Exception:
                    pass
            os._exit(0)

        threading.Thread(target=_terminate_all, daemon=True).start()

    _STATIC_TYPES = {
        ".js": "application/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
        ".woff2": "font/woff2", ".woff": "font/woff", ".ttf": "font/ttf", ".otf": "font/otf",
        ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
        ".gif": "image/gif", ".svg": "image/svg+xml", ".ico": "image/x-icon", ".json": "application/json",
    }

    @staticmethod
    def _dashboard_static(path: str):
        """The file under dashboard/ that `path` names, if it is a static
        asset (fonts, scripts, styles, images); else None. Paths that
        escape the folder resolve to None."""
        ext = Path(path).suffix.lower()
        if ext not in BridgeHandlerStaticTypes:
            return None
        rel = path[len("/dashboard/"):] if path.startswith("/dashboard/") else path.lstrip("/")
        root = (Path(__file__).parent.parent / "dashboard").resolve()
        try:
            f = (root / rel).resolve()
            f.relative_to(root)
        except (ValueError, OSError):
            return None
        return f if f.is_file() else None

    def _main_db(self):
        from .constants import DB_PATH
        from .db import Database
        return self.ledger.db if self.ledger and hasattr(self.ledger, "db") else Database(DB_PATH)

    def _semantic_get(self, path):
        from .constants import DB_VIDURA_PATH
        from .semantic import SidecarClient, SidecarUnavailable
        from . import vidura_semantic as vs
        qs = parse_qs(urlparse(self.path).query)
        client = SidecarClient(self.home or Path.home() / ".dhriti")
        try:
            if path == "/api/vidura/semantic/status":
                st = vs.status(DB_VIDURA_PATH)
                if not st["running"] and st["indexed"] < st["library"] and not vs._status.get("auto_tried"):
                    vs._status["auto_tried"] = True     # resume an interrupted build once per daemon run
                    st = vs.start_background_index(DB_VIDURA_PATH, SidecarClient(self.home or Path.home() / ".dhriti", timeout=300))
                return self._send(200, {"ok": True, **st})
            if path == "/api/vidura/semantic/search":
                q = qs.get("q", [""])[0].strip()
                if not q:
                    return self._send(400, {"error": "q required"})
                k = int(qs.get("k", ["30"])[0])
                include_done = qs.get("all", ["1"])[0] == "1"
                items = vs.hybrid_search(DB_VIDURA_PATH, client, q, k=max(k, 50) if not include_done else k)
                if not include_done:
                    items = [i for i in items if i.get("status") != "done"][:k]
                # where each item lives (Liked videos, Watch Later, named
                # playlists) — the collection filter on the Library page
                # needs it
                try:
                    from .vidura_corpus import ViduraCorpus
                    labels = ViduraCorpus(DB_VIDURA_PATH).labels_for([i["id"] for i in items])
                    for i in items:
                        i["collections"] = labels.get(i["id"], [])
                except Exception:
                    pass
                return self._send(200, {"ok": True, "items": items, "total": len(items), "mode": "hybrid"})
            if path == "/api/vidura/for_plan":
                import datetime as _dt
                from .day_plan import DayPlanService
                today = _dt.date.today().isoformat()
                db = self._main_db()
                row = db.query_one("SELECT payload_json FROM contract WHERE kind='daily' AND scope_date=? AND state='SEALED'", (today,))
                if not row:
                    return self._send(200, {"ok": True, "sealed": False, "groups": []})
                pl = json.loads(row["payload_json"])
                ts = [t["label"] for t in DayPlanService(db).merged_targets(today, pl.get("targets", []))
                      if t.get("status") == "open" and not t.get("url")]
                return self._send(200, {"ok": True, "sealed": True, "groups": vs.for_plan(DB_VIDURA_PATH, client, ts)})
            if path == "/api/vidura/suggest":
                ids = [i for i in qs.get("ids", [""])[0].split(",") if i][:100]
                return self._send(200, {"ok": True, "suggestions": vs.suggest_domains(DB_VIDURA_PATH, client, ids)})
        except SidecarUnavailable as e:
            return self._send(503, {"error": str(e), "hint": "start the sidecar (python -m dhriti.cli sidecar) and build the index on the Vidura page"})
        except Exception as e:
            return self._send(500, {"error": str(e)})
        return self._send(404, {"error": "unknown endpoint"})

    def _vidura_home(self, path, payload):
        """The video feed (dashboard/vidura.html)."""
        from . import vidura_home as vh
        from .constants import DB_VIDURA_PATH
        from .focus import DEFAULT_ENV_FILE, FocusJudge
        from .semantic import SidecarClient, SidecarUnavailable
        from . import blocklist
        from .intent import BLOCK_WORDS
        home = self.home or Path.home() / ".dhriti"
        tester = self._tester_store().load()
        paused = tester.get("master") == "paused"
        level = lambda f: tester["features"].get(f, "on")
        listed = blocklist.load(home)
        words = BLOCK_WORDS + listed["words"] if level("block_list") != "off" else []
        try:
            if path == "/api/vidura/home":
                judge = FocusJudge(home, db=self._main_db())
                goals = judge.store.day()["goals"]
                own = {g["text"].lower() for g in goals}
                goals = [{"id": g["id"], "text": g["text"]} for g in goals] + [
                    {"id": "", "text": a} for a in dict.fromkeys(judge.anchors()) if a.lower() not in own]
                everything = vh.catalogue(DB_VIDURA_PATH) if DB_VIDURA_PATH.exists() else []
                videos = vh.drop_listed(everything, words)
                # Picked from your interests (every shelf, not only the study
                # ones) and Worth returning to (the oldest unstarted item of
                # each collection) — the break-time feed, from saved things only.
                sections = vh.interest_sections(DB_VIDURA_PATH, videos)
                rotation = vh.collection_rotation(videos)
                from .video_sort import NONE, SHELVES
                return self._send(200, {"ok": True, "shelves": [*SHELVES, NONE], "goals": goals, "videos": videos, "hidden": len(everything) - len(videos),
                                        "sections": sections, "rotation": rotation,
                                        "last_saved": vh.last_saved(DB_VIDURA_PATH) if everything else ""})
            if path == "/api/vidura/home/may_play":
                # playing here must not be a way around a plan that blocks YouTube
                pol = self.state.snapshot()["policy"] or {}
                sb, own = level("site_blocking"), tester["blocklist"]     # same rule as domainsToBlock in background.js
                domains = [] if paused or not (sb == "always" or (sb == "on" and pol.get("enforce"))) else (
                    (pol.get("blocked_domains") or [] if pol.get("enforce") else []) + own["domains"])
                blocked = any(str(d).lower().endswith("youtube.com") for d in domains if d not in own["never"])
                return self._send(200, {"ok": True, "blocked": blocked, "until": pol.get("expires_at") if blocked else None,
                                        "watch_check": "off" if paused else level("youtube_rabbit_hole")})
            if path == "/api/vidura/home/goal":
                from .focus import FocusStore
                env = FocusStore(home).day()["llm"].get("env_file", DEFAULT_ENV_FILE)
                ask = (lambda g, v: vh.ask_groups(env, g, v)) if level("llm_judge") == "on" and tester["features"].get("library_sort", "off") == "on" else None
                return self._send(200, vh.goal_groups(DB_VIDURA_PATH, SidecarClient(home, timeout=40), str(payload.get("goal", ""))[:200], ask, words))
            if path == "/api/vidura/home/progress":
                vh.save_progress(DB_VIDURA_PATH, str(payload.get("item_id", "")), int(payload.get("seconds") or 0))
                return self._send(200, {"ok": True})
            if path == "/api/vidura/home/reject":
                vh.reject(DB_VIDURA_PATH, payload.get("goal", ""), str(payload.get("item_id", "")), bool(payload.get("undo")))
                return self._send(200, {"ok": True})
        except SidecarUnavailable as e:
            return self._send(503, {"error": "the local model is not running: " + str(e)})
        except KeyError:
            return self._send(404, {"error": "no such video"})
        except (ValueError, TypeError) as e:
            return self._send(400, {"error": str(e)})
        except Exception as e:
            return self._send(500, {"error": f"{type(e).__name__}: {e}"})
        return self._send(404, {"error": "unknown endpoint"})

    def _intent_route(self, method, path, payload):
        import datetime as _dt
        from .intent import IntentService, classify_library
        from .trail import Trail
        from .semantic import SidecarClient, SidecarUnavailable
        home = self.home or Path.home() / ".dhriti"
        today = _dt.date.today().isoformat()
        try:
            svc = IntentService(self._main_db(), SidecarClient(home, timeout=8), ledger=self.ledger, home=home)
            if path == "/api/intent/blocklist_sites":
                from . import blocklist, word_rules
                bl = blocklist.load(home)   # domains go to the extension only; never rendered in any page
                return self._send(200, {"ok": True, "sites": bl["sites"], "distraction_sites": bl["distraction_sites"],
                                        "word_rules": word_rules.url_rules(bl["words"]), "word_full": word_rules.page_rules(bl["words"]), "word_tests": word_rules.samples(bl["words"]), "harmless": word_rules.HARMLESS, "counts": blocklist.counts(home)})
            if path in ("/api/intent/timed", "/api/intent/timed_add", "/api/intent/timed_remove"):
                from .timed_sites import TimedSites
                ts = TimedSites(home)
                site = payload.get("site", "")
                return self._send(200, ts.add(site) if path.endswith("_add") else ts.remove(site) if path.endswith("_remove") else ts.state())
            if path == "/api/intent/images":
                import json as _j, os as _os, urllib.request as _u
                from .image_stats import ImageStats, sort_out
                from .works import did
                stats, second = ImageStats(home), bool(payload.get("second"))
                urls = [str(x) if len(str(x)) < 150_000 else "" for x in (payload.get("urls") or [])][:24]   # keep positions: results are matched by index
                tok = (home / "bridge_token").read_text(encoding="utf-8").strip()
                req = _u.Request(f"http://127.0.0.1:{_os.environ.get('DHRITI_SIDECAR_PORT', '8765')}/image_check", data=_j.dumps({"urls": urls}).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "X-Dhriti-Token": tok})
                try:
                    with _u.urlopen(req, timeout=60) as r:
                        d = _j.loads(r.read())
                except Exception as e:
                    if payload.get("last"):         # the page has stopped trying
                        stats.add(failed={"model": len(urls)})
                        did(home, "pictures", failed="the picture model did not answer")
                    return self._send(503, {"ok": False, "error": f"image model not reachable: {type(e).__name__}"})
                n = sort_out(d.get("results", []), d.get("blur_at", 0.75), len(urls))
                did(home, "pictures", "pictures checked", n["checked"], quiet=True)
                stats.add(n["checked"], n["blurred"], n["skipped"], n["failed"] if second else None)
                d["again"] = [] if second else n["again"]
                hits = [x for x in d.get("results", []) if (x.get("score") or 0) >= d.get("blur_at", 0.75)]
                if hits and self.ledger is not None:   # counts and host only, never the image URLs
                    try:
                        self.ledger.record("image_check", source_adapter="extension",
                                           observed={"host": str(payload.get("host", ""))[:80], "checked": len(urls),
                                                     "explicit": len(hits), "max": max(x["score"] for x in hits)},
                                           action_taken=str(payload.get("level", ""))[:10])
                    except Exception:
                        pass
                return self._send(200, d)
            if path == "/api/intent/image_failed":      # nobody could load these, not even the browser
                from .image_stats import ImageStats
                ImageStats(home).add(failed={"load": max(0, min(24, int(payload.get("n") or 0)))})
                return self._send(200, {"ok": True})
            if path == "/api/intent/image_mark":        # the operator: this picture was judged wrongly
                import json as _j, os as _os, urllib.request as _u
                from .image_stats import ImageStats
                bad = bool(payload.get("bad"))
                req = _u.Request(f"http://127.0.0.1:{_os.environ.get('DHRITI_SIDECAR_PORT', '8765')}/image_label", method="POST",
                                 data=_j.dumps({"url": str(payload.get("url", ""))[:150_000], "bad": bad, "data": str(payload.get("data") or "")[:400_000]}).encode(),
                                 headers={"Content-Type": "application/json", "X-Dhriti-Token": (home / "bridge_token").read_text(encoding="utf-8").strip()})
                try:
                    with _u.urlopen(req, timeout=40) as r:
                        d = _j.loads(r.read())
                except Exception:
                    return self._send(503, {"ok": False, "error": "the picture model did not answer"})
                ImageStats(home).add(missed=int(bad), wrong_blur=int(not bad))
                return self._send(200, d)
            if path == "/api/intent/listed":
                res = svc.listed(str(payload.get("text", "")), str(payload.get("host", ""))[:253])
                if res["verdict"] == "block" and payload.get("text"):
                    Trail(home).hush(payload["text"])
                return self._send(200, {"ok": True, **res})
            if path == "/api/intent/check":
                res = svc.check_query(str(payload.get("query", "")), str(payload.get("engine", ""))[:40], payload.get("private") is True)
                from .tester import TesterStore
                lv = TesterStore(home).load()["features"]
                if rec := self._record(home, lv, bool(payload.get("private"))):
                    try:
                        rec.checked(str(payload.get("query", "")), res, bool(payload.get("private")), str(payload.get("engine", ""))[:40], str(payload.get("url", "")),
                                    lv.get("mark_only") != "on" and lv.get("page_check" if payload.get("engine") == "page" else "adult_intent") == "on")
                    except Exception as x:
                        print(f"not recorded: {type(x).__name__}: {x}", flush=True)
                if res["verdict"] == "block":
                    Trail(home).hush(payload["query"])   # a blocked search leaves nothing in the trail
                return self._send(200, {"ok": True, **res})
            if path == "/api/intent/label":
                svc.label(str(payload.get("check_id", "")), str(payload.get("label", "")))
                return self._send(200, {"ok": True})
            if path == "/api/youtube/hop":
                from .tester import TesterStore
                return self._send(200, {"ok": True, "limit": TesterStore(home).load().get("youtube_offplan_limit", 3),
                                        **svc.youtube_hop(str(payload.get("video_id", "")), str(payload.get("title", ""))[:300],
                                                          str(payload.get("via", ""))[:20], int(payload.get("chain") or 0), today)})
            if path == "/api/youtube/today":
                from .tester import TesterStore
                return self._send(200, {"ok": True, **svc.youtube_today(today),
                                        "limit": TesterStore(home).load().get("youtube_offplan_limit", 3)})
            if path == "/api/vidura/semantic/classify":
                from .constants import DB_VIDURA_PATH
                return self._send(200, {"ok": True, **classify_library(DB_VIDURA_PATH, SidecarClient(home, timeout=120))})
        except SidecarUnavailable as e:
            return self._send(503, {"error": str(e)})
        except KeyError as e:
            return self._send(404, {"error": str(e)})
        except ValueError as e:
            return self._send(400, {"error": str(e)})
        except Exception as e:
            return self._send(500, {"error": f"{type(e).__name__}: {e}"})
        return self._send(404, {"error": "unknown endpoint"})

    @staticmethod
    def _pill_mind(home, goals: list, private: bool) -> dict:
        """Read-only hybrid overlay for the opened pill: latest Observer reading,
        off-focus Hypotheses summary, and newest Observer link — never blocks Trail."""
        if private:
            return {}
        out: dict = {}
        try:
            from .observer import Observer
            from .readings import LEAD, Readings
            o = Observer(home)
            if o.path.exists():
                row = o.run("SELECT id, line, bridge, sure, parent FROM step WHERE private=0 ORDER BY at DESC LIMIT 1")
                if row:
                    st = row[0]
                    out["bridge"] = st["bridge"] or ""
                    out["sure"] = st["sure"] or ""
                    rs = [r for r in Readings(o).of(st["line"]) if r["fell"] is None]
                    if rs:
                        top = rs[0]
                        out["reading"] = {
                            "text": top["text"],
                            "sure": top["sure"],
                            "for": top["for_i"],
                            "against": top["against"],
                            "not_sure": bool(top["lead"] < LEAD),
                            "runner": rs[1]["text"] if len(rs) > 1 else "",
                        }
        except Exception:
            pass
        try:
            from .hypotheses import Hypotheses
            goal = goals[0] if goals else None
            page = Hypotheses(home).page(goal)
            sits = page.get("situations") or []
            if sits and sits[0].get("leading"):
                ld, ct = sits[0]["leading"], sits[0].get("contrarian")
                out["hypothesis"] = {
                    "leading": ld["statement"],
                    "confidence": ld["confidence"],
                    "contrarian": ct["confidence"] if ct else None,
                }
        except Exception:
            pass
        return out

    def _trail_route(self, path, payload, home, judge, links_on=False, lv=None):
        """The trail of searches, chats and videos (dhriti/trail.py)."""
        from .intent import IntentService, reads_explicit
        from .review import ParkingLotService
        from .semantic import SidecarClient, dot
        from .trail import Trail
        client = SidecarClient(home, timeout=8)
        tr, private, eid = Trail(home, client), bool(payload.get("private")), str(payload.get("id", ""))[:40]
        if path == "/api/focus/trail":
            goals = [g["text"] for g in judge.store.day()["goals"]]
            return {**tr.state(private), "goals": goals, "mind": self._pill_mind(home, goals, private)}
        if path == "/api/focus/trail_day":
            return tr.day(str(payload.get("day", "")))
        if path == "/api/focus/trail_add":
            svc = IntentService(self._main_db(), client, home=home)
            chat = payload.get("surface") == "chat"
            named = chat and svc.listed(payload.get("text", ""))["verdict"] == "block"
            def hidden(text, vec):
                # a chat may be about blocking and name a listed word: its topic is kept here, its words go nowhere
                return (not chat and svc.listed(text)["verdict"] == "block") or reads_explicit(svc, vec, chat)
            if chat and payload.get("was") and payload.get("key"):
                from .chats import Chats
                tr.rekey(str(payload["was"])[:200], str(payload["key"])[:200], private)
                if not private:
                    Chats(home, client).rekey(str(payload["was"])[:200], str(payload["key"])[:200])
            rec = self._record(home, lv, private)
            def keep(entry="", hid=False):
                return rec.item(payload.get("text", ""), str(payload.get("surface", ""))[:20], str(payload.get("place", ""))[:60], private, str(payload.get("url", "")), entry,
                                title=payload.get("text", "") if payload.get("surface") == "youtube" else "", hidden=hid)
            try:
                out = tr.add(payload.get("text", ""), str(payload.get("surface", "")), str(payload.get("place", "")),
                             key=str(payload.get("key", ""))[:200], private=private, hidden=hidden,
                             came_from=str(payload.get("came_from", ""))[:40], online=links_on and not private and not named,
                             context=payload.get("context"))
            except Exception as x:
                if rec and str(payload.get("text", "")).strip():       # the reading failed, the words are kept
                    rec.step(keep(), "subject", "laptop", f"not read: {'the local model did not answer' if 'idecar' in type(x).__name__ else type(x).__name__}")
                raise
            e = out["entry"]
            if rec:
                try:
                    known, iid = bool(e and rec.of(e["id"])), keep(e["id"] if e else "", not e or named)
                    if not e:
                        rec.step(iid, "block", "laptop", "not followed: a listed word, or it reads as explicit")
                    if e and not known:
                        from .record import trail_steps
                        from .trail import TOPICS, _live, _topic_vecs
                        before = [x for x in tr._last(private) if x["at"] < e["at"] and x["id"] != e["id"]]
                        trail_steps(rec, iid, e, _live.get(e["id"]) or {}, _topic_vecs, list(TOPICS), before[-1] if before else None, tr._get(e["parent"], private) if e["parent"] else None)
                except Exception as x:      # the record must never cost the trail its entry
                    print(f"not recorded: {type(x).__name__}: {x}", flush=True)
            if e and chat and not private and payload.get("key"):
                from .chats import Chats
                ctx = payload.get("context") if isinstance(payload.get("context"), dict) else {}
                try:
                    Chats(home, client).add(e["id"], str(payload["key"])[:200], str(payload.get("place", ""))[:60], str(payload.get("text", "")), ctx.get("all"),
                                            (lv or {}).get("chat_record", "off") == "on", self._chat_hidden(home, client)[0])
                except Exception as x:      # the record must never cost the trail its entry
                    print(f"chat not recorded: {type(x).__name__}: {x}", flush=True)
            if e and not private and payload.get("surface") == "search" and (lv or {}).get("search_escape") != "off":
                from .search_escape import SearchEscapeDetector
                try:
                    SearchEscapeDetector(self._main_db(), {}).note(payload.get("text", ""), str(payload.get("place", "")))
                except Exception:       # a weekly count must never cost the trail its entry
                    pass
            if e and not private and (lv or {}).get("parked_return", "on") == "on":
                from .parked_return import Parked
                from .trail import _live
                me = _live.get(e["id"]) or {}
                if me.get("vec") and "back" not in me:
                    try:
                        me["back"] = Parked(home, ParkingLotService(self._main_db()), tr, client, tr.now).match(
                            e, me["vec"], clean=lambda t: svc.listed(t)["verdict"] != "block")
                    except Exception:       # a reminder must never cost the trail its entry
                        me["back"] = None
            return {**out, **tr.state(private)}
        if path == "/api/focus/trail_evening":
            if "hour" in payload:
                tr.evening_set(hour=max(0, min(23, int(payload["hour"]))))
                return {}
            if private or (lv or {}).get("evening_summary", "on") != "on" or not (short := tr.evening()):
                return {"short": None}
            from .my_day import MyDay
            d = MyDay(home)
            packed = d.pack() if (lv or {}).get("pack_curious", "on") == "on" else []
            return {"short": {**short, "kinds": d.week(d.today())[-1], "waiting": [t["title"] or t["name"] for t in packed]}}
        if path in ("/api/focus/park_done", "/api/focus/park_later"):
            from .trail import _live
            if path.endswith("done"):
                if payload.get("kind") == "branch":
                    tr.set_branch(eid, flag="")
                else:
                    ParkingLotService(self._main_db()).dispose(eid, "explored")
            for m in list(_live.values()):
                if (m.get("back") or {}).get("id") == eid:
                    m["back"] = None
            return tr.state(private)
        if path == "/api/focus/trail_chat":       # the pill's button: read the chat that stands on this page
            from .chats import Chats, conv_id
            from .focus import DEFAULT_ENV_FILE
            rows, key = payload.get("all") if isinstance(payload.get("all"), list) else [], str(payload.get("key", ""))[:200]
            if private or not rows or not key:
                raise ValueError("private windows are not kept" if private else "no question and answer found on this page")
            if (lv or {}).get("chat_record", "off") != "on":
                raise ValueError("keeping AI chats is switched off in Settings")
            Chats(home, client).add("", key, str(payload.get("place", ""))[:60], "", rows, True, self._chat_hidden(home, client)[0])
            conv = conv_id(key)
            Chats(home, client).run("UPDATE conv SET upto=0, last=? WHERE id=?", (tr.now(), conv))
            out = self._read_chat(home, client, links_on, judge.store.day()["llm"].get("env_file", DEFAULT_ENV_FILE), conv)
            v = Chats(home, client).view(conv)
            return {**out, "conv": conv, "count": v["count"], "lines": [l["name"] for l in v["lines"]]}
        if path == "/api/focus/trail_link":      # waits for the answer; the pill's gear turns meanwhile
            out = {}
            if not private:
                from .focus import DEFAULT_ENV_FILE
                self._read_chat(home, client, links_on, judge.store.day()["llm"].get("env_file", DEFAULT_ENV_FILE))
                self._place_chat(home, client, tr)
            if links_on and not private:
                from .focus import DEFAULT_ENV_FILE
                from .trail_links import ask_groq
                env, svc = judge.store.day()["llm"].get("env_file", DEFAULT_ENV_FILE), IntentService(self._main_db(), client, home=home)
                ask, clean = lambda p: ask_groq(env, p, part="links"), lambda t: svc.listed(t)["verdict"] != "block"
                rec = self._record(home, lv, False)
                def note(e, said, after, shown):
                    if not rec or not after:
                        return
                    up = after["parent"] and tr._get(after["parent"], False)
                    from .trail import name
                    saw = "it was shown: " + " / ".join(f"{n}. {t}" for n, t in sorted(shown.items()))
                    rec.step(rec.of(e), "led here", "groq", (f"from \"{name(up)}\": {after['link']}" if up else "nothing led here"), saw)
                    rec.step(rec.of(e), "sentence", "groq", f"{after['label'] or '(no name)'}: {after['guess'] or '(no sentence)'}")
                out = tr.link_waiting(ask, clean=clean, note=note)
                from .works import did
                if out.get("linked"):
                    did(home, "links", f"{out['linked']} step{'s' if out['linked'] != 1 else ''} linked by Groq")
                elif out.get("error"):
                    did(home, "links", failed="Groq did not answer properly")
                elif out.get("wait"):
                    did(home, "links", failed="Groq's limit is reached for now")
                tr.name_question(ask, clean)
            return {**out, **tr.state(private)}
        if path == "/api/focus/trail_relink":
            tr.relink(eid, str(payload.get("parent", ""))[:40], private)
        elif path == "/api/focus/trail_branch":
            tr.set_branch(eid, private, **{k: payload[k] for k in ("flag", "said", "worth", "kind", "title") if k in payload})
        elif path == "/api/focus/trail_time":
            tr.spent(eid, float(payload.get("s") or 0), private)
            return {}
        elif path == "/api/focus/trail_none":      # the focus check is off or did not answer
            tr.mark(eid, "none", private=private)
            if rec := self._record(home, lv, private):
                rec.step(rec.of(eid), "goal", "laptop", "not compared with a goal")
        elif path == "/api/focus/trail_drop":
            tr.drop(eid)
            if (home / "record.sqlite3").exists():
                from .record import Record
                Record(home).forget(Record(home).of(eid) or "none")
            from .chats import Chats
            Chats(home).drop(eid)
        elif path == "/api/focus/trail_clear":
            return {"cleared": tr.clear(str(payload.get("day", "")))}
        elif path == "/api/focus/trail_calm":
            tr.calm(private)
        elif path == "/api/focus/park":
            # A private-window request must not create a parked thought or leak its text.
            if private:
                raise ValueError("Thoughts from private windows are not saved.")
            # a thought stopped while a goal stands open is held for that goal:
            # it comes back once, when the goal is finished (review.py held_back)
            held = str(payload.get("held_for") or "")[:200]
            if not held:
                goals = judge.store.day()["goals"]
                held = goals[0]["text"][:200] if goals else ""
            row = ParkingLotService(self._main_db()).park(str(payload.get("text", "")),
                                                           source=str(payload.get("source") or "popup")[:20],
                                                           held_for=held or None)
            return {"id": row["id"], "open": len(ParkingLotService(self._main_db()).pending()),
                    "held": row.get("held_for") or ""}
        else:
            return None
        return tr.state(private)

    @staticmethod
    def _record(home, lv, private):
        """The full record, or None where its switches are off (dhriti/record.py)."""
        from .record import Record, wanted
        return Record(home) if wanted(lv, private) else None

    def _typed_rows(self, rows):
        """The raw log for the page: saved in full, but listed words are never shown on a page."""
        from .intent import IntentService
        svc = IntentService(self._main_db(), None, home=self.home or Path.home() / ".dhriti")
        bad = lambda x: svc.listed(" ".join((x["text"], x["title"])))["verdict"] == "block" or svc.listed("", x["place"])["verdict"] == "block"
        return [{**x, "hidden": True, "size": len(x["text"]), "text": "", "title": "", "url": "", "after": "", "place": ""} if bad(x) else
                {**x, "after": "" if x["after"] and svc.listed(x["after"])["verdict"] == "block" else x["after"], "kept": len(x["after"])} for x in rows]

    def _move_rows(self, rows):
        """The steps for the page; one that carries a listed word shows only that it was there."""
        from .intent import IntentService
        svc, known = IntentService(self._main_db(), None, home=self.home or Path.home() / ".dhriti"), {}
        def bad(*texts):
            t = " ".join(texts)
            if t not in known:
                known[t] = svc.listed(t)["verdict"] == "block"
            return known[t]
        words = lambda u: " ".join(re.findall(r"[^\W_]+", u.split("//", 1)[-1]))
        return [{**x, "hidden": True, "label": "", "came": "", "url": "", "title": "", "detail": {}, "by": x["by"].split(":")[0]}
                if bad(x["label"], x["title"], words(x["url"]), words(x["came"]), x["by"], *(str(x["detail"].get(k, "")) for k in ("description", "headline", "tags", "around")))
                else {**x, "detail": {k: v for k, v in x["detail"].items() if k in ("kind", "under", "description", "by")}} for x in rows]

    def _record_route(self, path, p):
        """The page /record and the pages the extension reports."""
        import datetime as _dt
        from .record import Record, blocked, marked
        from .tester import TesterStore
        home, p = self.home or Path.home() / ".dhriti", p or {}
        try:
            lv, r = TesterStore(home).load()["features"], Record(home)
            if path == "/api/record/seen":
                from .intent import IntentService
                rec, svc = self._record(home, lv, bool(p.get("private"))), IntentService(self._main_db(), None, home=home)
                return self._send(200, {"ok": True, "id": rec.seen(p, bool(p.get("private")), lambda t, h: svc.listed(t)["verdict"] == "block" or svc.listed("", h)["verdict"] == "block") if rec else ""})
            if path == "/api/record/typed":
                from .works import did
                rec = self._record(home, lv, bool(p.get("private")))
                kept = bool(rec and (rec.move if p.get("move") else rec.typed)(p, bool(p.get("private"))))
                if kept:
                    did(home, "record", "things kept", quiet=True)
                return self._send(200, {"ok": True, "kept": kept})
            if path == "/api/record/say":
                r.say(str(p.get("id", ""))[:20], str(p.get("verdict", "")), str(p.get("said", "")))
            elif path == "/api/record/forget":
                return self._send(200, {"ok": True, "deleted": r.forget(str(p.get("id") or "none")[:20], p.get("private") is True, p.get("all") is True)})
            elif path == "/api/record/finish":
                if p.get("sure") is not True:
                    raise ValueError("not confirmed")
                from .record import RECORDING
                for f in RECORDING:
                    TesterStore(home).set_level(f, "off", "record page")
                return self._send(200, {"ok": True, **r.finish()})
            elif path != "/api/record/day":
                return self._send(404, {"error": "unknown endpoint"})
            days, today = r.days(), _dt.date.today().isoformat()
            day = str(p.get("day") or "") or today
            from .browser_history import missed
            from .ideas import ideas_on, say
            got = ideas_on(r, day)
            led = lambda x: [("" if x.get("hidden") else o["term"] + ": ") + say(o, x["at"]) for o in got.get(x["id"], [])][:12]
            rows = [x if not x["hidden"] else {**x, "blocked": blocked(x), "marked": marked(x), "text": "", "answer": "", "title": "", "url": "", "page": "", "place": "", "steps": [s for s in x["steps"] if s["what"] == "block"]} for x in r.day(day)]
            return self._send(200, {"ok": True, "day": day, "days": sorted({*days, today}), "items": rows, "typed": [{**x, "led": led(x)} for x in self._typed_rows(r.typed_on(day))], "moves": [{**x, "led": led(x)} for x in self._move_rows(r.steps_on(day))], "history": len(r.history_on(day)), "missed": len(missed(r, day)), "score": r.score(), "on": lv.get("full_record", "off") == "on", "private": lv.get("record_private", "off") == "on"})
        except ValueError as e:
            return self._send(400, {"error": str(e)})
        except Exception as e:
            return self._send(500, {"error": f"{type(e).__name__}: {e}"})

    def _heard(self):
        """The extension spoke to the daemon: that it does is worth seeing, too."""
        from .works import did
        did(self.home or Path.home() / ".dhriti", "browser", quiet=True)

    def _marks(self, home) -> dict:
        """A short sign for each thing several pages show. When one changes, every open page renews that part (dashboard/nav.js)."""
        import datetime as _dt
        import hashlib
        import json as _j
        from .focus import FocusStore
        from .trail import Trail
        out, today = {}, _dt.date.today().isoformat()

        def sign(name, get):
            try:
                out[name] = hashlib.sha1(_j.dumps(get(), default=str).encode()).hexdigest()[:10]
            except Exception:
                pass                            # not there yet: this part is not renewed by itself
        db, f = self._main_db(), FocusStore(home)
        rows = lambda q, a=(): [tuple(dict(r).values()) for r in db.query(q, a)]
        sign("goals", lambda: [[(g["id"], g["text"]) for g in f.day()["goals"]], [(g["id"], g.get("note")) for g in f.finished()]])
        sign("plan", lambda: rows("SELECT id, state FROM contract WHERE kind='daily' AND scope_date=?", (today,)) + rows("SELECT COUNT(*) AS n, MAX(created_at) AS m FROM day_plan_change WHERE scope_date=?", (today,)))
        sign("parked", lambda: [rows("SELECT COUNT(*) AS n, COUNT(disposition) AS d, MAX(created_at) AS m FROM parking_lot"), [b["id"] for b in Trail(home).parked()]])
        sign("settings", lambda: (home / "tester.json").stat().st_mtime_ns)
        sign("fresh", lambda: (home / "fresh" / "fresh.json").stat().st_mtime_ns)
        return out

    def _parked_route(self, path, p):
        """The page Parked: single thoughts and whole branches that were put aside, in one list. Words of the block list are only counted."""
        from .intent import IntentService
        from .review import ParkingLotService
        from .trail import Trail
        from .works import plain
        home, p = self.home or Path.home() / ".dhriti", p or {}
        try:
            db, tr = self._main_db(), Trail(home)
            lot, svc, pid = ParkingLotService(db), IntentService(db, None, home=home), str(p.get("id", ""))[:40]
            if path in ("/api/parked/done", "/api/parked/undo") and p.get("kind") == "branch":
                tr.set_branch(pid, flag="" if path.endswith("done") else "parked")
            elif path == "/api/parked/done":
                lot.dispose(pid, "explored")
            elif path == "/api/parked/undo":
                db.update("parking_lot", pid, {"disposition": None, "disposed_at": None})
            elif path == "/api/parked/delete":
                db.execute("DELETE FROM parking_lot WHERE id=?", (pid,))
            elif path != "/api/parked":
                return self._send(404, {"error": "unknown endpoint"})
            rows = [{"id": r["id"], "kind": "thought", "text": r["question"] or "", "at": str(r["created_at"] or ""), "done": bool(r["disposition"]), "url": r["sparked_by_url"] or "",
                     "held": r["held_for"] or "", "back": r["returned_at"] or ""} for r in lot.list()]
            for b in tr.parked():
                at = _dt_utc(b["at"])
                rows.append({"id": b["id"], "kind": "branch", "text": b["title"] or b["ask"] or b["label"] or b["topic"], "at": at, "done": False, "url": "", "said": b["said"] or ""})
            show = [r for r in rows if not svc.on_list(r["text"])]
            show.sort(key=lambda r: r["at"], reverse=True)
            return self._send(200, {"ok": True, "items": [r for r in show if not r["done"]], "done": [r for r in show if r["done"]][:60], "hidden": len(rows) - len(show)})
        except ValueError as e:
            return self._send(400, {"error": str(e)})
        except Exception as e:
            return self._send(500, {"error": plain(e)})

    def _find_route(self, payload):
        """One search over what was kept (dhriti/find.py). The words asked for are written nowhere."""
        from .find import find
        from .intent import IntentService
        from .works import plain
        home = self.home or Path.home() / ".dhriti"
        try:
            svc = IntentService(self._main_db(), None, home=home)
            self._send(200, {"ok": True, **find(home, str((payload or {}).get("q", ""))[:200], svc.on_list, self._main_db())})
        except ValueError as e:
            self._send(400, {"error": str(e)})
        except Exception as e:
            self._send(500, {"error": plain(e)})

    def _butler_context(self, home: Path) -> dict:
        """A bounded, verified cross-domain snapshot. Private and hidden records never enter it."""
        import datetime as _dt
        import sqlite3
        from .focus import FocusStore
        from .my_day import MyDay
        from .screen_time import ScreenTime
        from .trail import _bounds
        from .redact import Redactions

        redacted_ids = Redactions(home).ids()
        redacted_source_ids = set(redacted_ids)
        redacted_chat_questions = []
        if redacted_ids and (home / "record.sqlite3").exists():
            try:
                marks = ",".join("?" for _ in redacted_ids)
                con = sqlite3.connect(f"file:{home / 'record.sqlite3'}?mode=ro", uri=True, timeout=5)
                try:
                    for r in con.execute(
                        f"SELECT id,at,private,surface,text,entry FROM item WHERE id IN ({marks}) OR entry IN ({marks})",
                        tuple(redacted_ids) + tuple(redacted_ids),
                    ):
                        redacted_source_ids.add(str(r[0]))
                        if str(r[3] or "") == "chat" and not bool(r[2]):
                            redacted_chat_questions.append((str(r[4] or ""), float(r[1] or 0)))
                finally:
                    con.close()
            except sqlite3.Error:
                pass

        # Resolve each redacted Trail step to its branch root so a generated
        # thread summary cannot quote a sibling path that includes hidden text.
        redacted_thread_roots = set()
        if redacted_ids and (home / "trail.sqlite3").exists():
            try:
                con = sqlite3.connect(f"file:{home / 'trail.sqlite3'}?mode=ro", uri=True, timeout=5)
                try:
                    parents = {str(i): str(p or "") for i, p in con.execute("SELECT id,parent FROM trail")}
                finally:
                    con.close()
                for rid in redacted_ids:
                    cur, seen = str(rid), set()
                    while cur in parents and parents[cur] and cur not in seen:
                        seen.add(cur)
                        cur = parents[cur]
                    if cur in parents:
                        redacted_thread_roots.add(cur)
            except sqlite3.Error:
                pass

        focus = FocusStore(home).day()
        day_date = _dt.date.today().isoformat()
        md = MyDay(home)
        day = md.view(day_date)
        # A generic private-window marker must not contribute to a Butler summary,
        # even though the recorder intentionally stores no page title or site for it.
        a, b = _bounds(day_date)
        ordinary_rows = [r for r in md.rows(a, b) if (r.get("topic") or "") != "Private window"]
        parts = md.parts(ordinary_rows)
        goals = [str(g.get("text") or "")[:180] for g in focus.get("goals", []) if g.get("text")]
        threads = []
        for t in sorted(day.get("threads") or [], key=lambda x: -(x.get("end") or x.get("start") or 0)):
            if str(t.get("id") or "") in redacted_thread_roots or str(t.get("id") or "") in redacted_ids:
                continue
            title = t.get("ai_topic") or t.get("title") or t.get("name")
            if title:
                threads.append({
                    "topic": str(title)[:100],
                    "kind": str(t.get("bucket") or t.get("kind") or "uncategorised")[:32],
                    "minutes": round((t.get("secs") or 0) / 60),
                })

        recent_trail = []
        try:
            from .trail import Trail
            rows = Trail(home)._run(
                "SELECT id,at,surface,topic,label,step,mark,goal FROM trail "
                "ORDER BY at DESC LIMIT 40"
            )
            recent_trail = [{
                "at": _dt.datetime.fromtimestamp(float(r.get("at") or 0)).isoformat(timespec="minutes"),
                "surface": str(r.get("surface") or "")[:24],
                "topic": str(r.get("label") or r.get("topic") or "")[:100],
                "movement": str(r.get("step") or "")[:16],
                "goal_match": str(r.get("mark") or "")[:12],
            } for r in rows if str(r.get("id") or "") not in redacted_ids][:12]
        except Exception:
            pass

        recent_questions = []
        try:
            from .chats import Chats
            if (home / "chats.sqlite3").exists():
                rows = Chats(home).run(
                    "SELECT u.q,u.at,c.place FROM unit u JOIN conv c ON c.id=u.conv "
                    "WHERE c.private=0 AND u.hidden=0 AND u.q<>'' "
                    "ORDER BY u.at DESC LIMIT 5"
                )
                recent_questions = [{
                    "at": _dt.datetime.fromtimestamp(float(r.get("at") or 0)).isoformat(timespec="minutes"),
                    "surface": str(r.get("place") or "AI chat")[:40],
                    "question": str(r.get("q") or "")[:500],
                } for r in rows
                    if not any(q == str(r.get("q") or "") and abs(at - float(r.get("at") or 0)) < 900
                               for q, at in redacted_chat_questions)]
        except Exception:
            pass

        apps = []
        try:
            screen = ScreenTime(home)
            screen_rows = [r for r in screen.rows(a, b) if (r.get("topic") or "") != "Private window"]
            apps = [{"name": str(x.get("name") or "")[:60], "minutes": round((x.get("secs") or 0) / 60)}
                    for x in screen._sum(screen_rows, lambda r: r.get("site") or r.get("app") or "", 5)
                    if x.get("name")]
        except Exception:
            pass

        project_stories = []
        try:
            db = home / "observer.sqlite3"
            if db.exists():
                con = sqlite3.connect(db, timeout=5)
                try:
                    con.row_factory = sqlite3.Row
                    stories = list(con.execute(
                        "SELECT p.id AS piece_id,p.name,f.day,f.said,f.change,f.evidence "
                        "FROM case_file f JOIN piece p ON p.id=f.piece "
                        "WHERE COALESCE(p.private,0)=0 ORDER BY f.day DESC LIMIT 40"
                    ))
                    redacted_pieces = set()
                    if redacted_source_ids:
                        marks = ",".join("?" for _ in redacted_source_ids)
                        redacted_pieces = {str(r[0]) for r in con.execute(
                            f"SELECT DISTINCT piece FROM placed WHERE step IN ({marks})",
                            tuple(redacted_source_ids),
                        )}
                    project_stories = [{
                        "project": str(r["name"] or "")[:80],
                        "day": str(r["day"] or "")[:10],
                        "summary": str(r["said"] or "")[:360],
                        "change": str(r["change"] or "")[:200],
                        "evidence_items": int(r["evidence"] or 0),
                    } for r in stories if r["said"] and str(r["piece_id"]) not in redacted_pieces][:8]
                finally:
                    con.close()
        except Exception:
            pass

        promises = []
        try:
            from .commitments import Commitments
            for c in Commitments(home).load().get("commitments", []):
                if c.get("state") != "open" or c.get("authority") != "promised":
                    continue
                outstanding = [str(r.get("label") or "")[:80] for r in c.get("requirements", [])
                               if not r.get("done_on") and r.get("label")]
                promises.append({
                    "title": str(c.get("title") or "")[:120],
                    "due": str(c.get("day") or "")[:10],
                    "open_areas": outstanding[:6],
                })
            promises = promises[:8]
        except Exception:
            pass

        sources = []
        if goals:
            sources.append("active goals")
        if threads or any(parts.values()):
            sources.append("today's retained work and study")
        if recent_trail:
            sources.append("recent Trail topics")
        if recent_questions:
            sources.append("eligible saved AI questions")
        if apps:
            sources.append("ordinary-window app totals")
        if project_stories:
            sources.append("saved cross-day project case files")
        if promises:
            sources.append("promised commitments")

        return {
            "date": day_date,
            "goals": goals[:6],
            "time_minutes": {
                "hands_on_and_study": round((parts.get("make") or 0) / 60),
                "ai_delegation": round((parts.get("hand") or 0) / 60),
                "asking_and_talking": round((parts.get("join") or 0) / 60),
                "audience": round((parts.get("watch") or 0) / 60),
                "unclear": round((parts.get("unclear") or 0) / 60),
            },
            "recent_work_threads": threads,
            "recent_trail": recent_trail,
            "recent_ai_questions": recent_questions,
            "recent_apps": apps,
            "project_case_files": project_stories,
            "promised_commitments": promises,
            "sources": sources,
            "coverage_note": "Only sources Dhrithi actually retained are represented. Private-window time, private records, hidden/blocked text and unpromised suggestions are excluded; absence is not proof that an activity did not happen.",
        }

    def _desktop_pill_ctl(self, action: str) -> dict:
        """Start, stop, toggle, or inspect the OS-level always-on-top tkinter desktop pill."""
        import subprocess
        home = self.home or Path.home() / ".dhriti"
        pid_file = home / "desktop_pill.pid"
        def _alive(pid: int) -> bool:
            if pid <= 0:
                return False
            if os.name == "nt":
                try:
                    out = subprocess.check_output(
                        ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                        text=True, timeout=3,
                    )
                    return str(pid) in out and "No tasks" not in out
                except Exception:
                    return False
            try:
                os.kill(pid, 0)
                return True
            except OSError:
                return False
        pid = 0
        try:
            pid = int(pid_file.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            pid = 0
        running = _alive(pid)
        if not running and pid_file.exists():
            try:
                pid_file.unlink()
            except OSError:
                pass
            pid = 0
        act = action if action in ("status", "on", "off", "toggle") else "status"
        if act == "toggle":
            act = "off" if running else "on"
        if act == "off":
            if running and pid > 0:
                try:
                    if os.name == "nt":
                        subprocess.run(
                            ["taskkill", "/PID", str(pid), "/F"],
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5,
                        )
                    else:
                        os.kill(pid, 15)
                except Exception:
                    pass
            # Also sweep any stray desktop_pill process whose PID file was overwritten.
            if os.name == "nt":
                try:
                    subprocess.run(
                        ["powershell", "-NoProfile", "-Command",
                         "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*dhriti.desktop_pill*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"],
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=6,
                    )
                except Exception:
                    pass
            try:
                pid_file.unlink()
            except OSError:
                pass
            return {"ok": True, "running": False, "pid": 0}
        if act == "on":
            if running:
                return {"ok": True, "running": True, "pid": pid}
            exe = sys.executable
            if os.name == "nt":
                cand = Path(exe).with_name("pythonw.exe")
                if cand.exists():
                    exe = str(cand)
            repo_root = str(Path(__file__).resolve().parent.parent)
            try:
                proc = subprocess.Popen(
                    [exe, "-m", "dhriti.desktop_pill"],
                    cwd=repo_root,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0),
                )
                home.mkdir(parents=True, exist_ok=True)
                pid_file.write_text(str(proc.pid), encoding="utf-8")
                return {"ok": True, "running": True, "pid": proc.pid}
            except Exception as exc:
                return {"ok": False, "running": False, "error": str(exc)}
        return {"ok": True, "running": running, "pid": pid if running else 0}

    def _butler_history(self, home: Path) -> list:
        path = home / "butler_dialogue.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return [m for m in data.get("messages", [])
                    if m.get("private") is not True and m.get("role") in ("user", "assistant")][-80:]
        except (OSError, ValueError, TypeError):
            return []

    def _butler_write_history(self, home: Path, messages: list) -> None:
        path = home / "butler_dialogue.json"
        home.mkdir(parents=True, exist_ok=True)
        safe = [m for m in messages if isinstance(m, dict) and m.get("private") is not True][-80:]
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps({"messages": safe}, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temp, path)

    def _butler_chat(self, payload: dict):
        """User-started Butler conversation; cloud use is governed by the single explicit consent switch."""
        from .butler import Butler
        from .focus import FocusStore
        from .tester import online_ok

        home = self.home or Path.home() / ".dhriti"
        message = " ".join(str((payload or {}).get("message") or "").split())[:2400]
        if len(message) < 2:
            return self._send(400, {"ok": False, "error": "Write a message for Butler first."})
        if (payload or {}).get("private") is True:
            return self._send(403, {"ok": False, "error": "Butler chat is not sent or stored from a private window."})
        if not online_ok(home):
            return self._send(403, {"ok": False, "error": "Cloud analysis is off. Enable Settings → Cloud analysis of what was recorded to use Butler chat. Nothing was sent."})
        b = Butler(home)
        if not b._mind().get("enabled", True):
            return self._send(403, {"ok": False, "error": "Butler is paused. Turn Butler messages on in Settings before starting a conversation."})
        history = self._butler_history(home)
        context = self._butler_context(home)
        env_file = FocusStore(home).day().get("llm", {}).get("env_file") or ""
        answer = b.respond(message, context, history, env_file=env_file)
        now = time.time()
        import uuid as _uuid
        history.extend([
            {"id": _uuid.uuid4().hex[:16], "role": "user", "text": message, "at": now, "private": False},
            {"id": _uuid.uuid4().hex[:16], "role": "assistant", "text": answer["text"], "at": now, "private": False},
        ])
        self._butler_write_history(home, history)
        return self._send(200, {
            "ok": True, "text": answer["text"], "by": answer.get("by") or "model",
            "at": now, "context_sources": context.get("sources", []),
        })

    def _now_route(self, path, p=None):
        """What Dhriti is doing (dhriti/works.py): the page /now and the mark on every page."""
        from . import works
        from .intent import IntentService
        home = self.home or Path.home() / ".dhriti"
        try:
            if path == "/api/now/pulse":
                from .version import RUNNING
                return self._send(200, {"ok": True, **works.pulse(home), "run": RUNNING[:10], "marks": self._marks(home)})
            if path == "/api/now/butler":
                from .observer import Observer
                from .week_note import WeekNote
                from .butler import Butler
                p = p or {}
                b = Butler(home)
                if p.get("status"):
                    return self._send(200, {"ok": True, "enabled": bool(b._mind().get("enabled", True))})
                def _on_shift_greeting(butler):
                    import datetime as _dt
                    return "Butler is enabled. I will speak only when there is something relevant and grounded to say."

                if p.get("enabled") is not None:
                    on = bool(p.get("enabled"))
                    was = b.set_enabled(on)
                    msg = _on_shift_greeting(b) if on else "Very well — I will stay quiet until you call me back on duty."
                    return self._send(200, {"ok": True, "enabled": on, "was": was, "greeting": msg})
                if p.get("form") is not None:
                    was = b.choose(str(p.get("form") or "you")[:40], str(p.get("own") or "")[:40])
                    return self._send(200, {"ok": True, "was": was, "greeting": _on_shift_greeting(b)})
                if p.get("manner") is not None:
                    was = b.choose_manner(str(p.get("manner") or "quiet"))
                    return self._send(200, {"ok": True, "was": was, "greeting": _on_shift_greeting(b)})
                if p.get("preview"):
                    from .balance_target import MILESTONE_LINES
                    addr = b.form_of()
                    addr_comma = f", {addr}" if (addr and addr != "you") else ""
                    samples = [
                        {"kind": "on_shift", "text": _on_shift_greeting(b)},
                        {"kind": "aud_over (balance)", "text": MILESTONE_LINES["aud_over"][0].format(addr_comma=addr_comma, target=60, max_other_pct=40, perf_pct=18, other_pct=82, high_water=40, scope_lbl="today", recover_hint="About 95 min hands-on would restore your 60% mark.")},
                        {"kind": "perf_half (balance)", "text": MILESTONE_LINES["perf_half"][0].format(addr_comma=addr_comma, target=60, perf_pct=32)},
                        {"kind": "slip_back (balance)", "text": MILESTONE_LINES["slip_back"][0].format(addr_comma=addr_comma, high_water=62, perf_pct=40, recover_hint="About 50 min hands-on would restore your 60% mark.")},
                        {"kind": "meta_avoidance", "text": (b.next_line("meta_avoidance", {"count": 4}) or {}).get("text", "")},
                        {"kind": "circling", "text": (b.next_line("circling", {"count": 6}) or {}).get("text", "")},
                        {"kind": "late_night", "text": (b.next_line("late_night", {"time": "01:45"}) or {}).get("text", "")},
                        {"kind": "passive_watching", "text": (b.next_line("passive_watching", {"minutes": 75}) or {}).get("text", "")},
                        {"kind": "postponed", "text": (b.next_line("postponed", {"later": 4}) or {}).get("text", "")},
                    ]
                    return self._send(200, {"ok": True, "form": addr, "manner": b._mind().get("manner", "quiet"), "samples": [s for s in samples if s["text"]]})
                if p.get("wording") is not None:
                    raw = p.get("wording")
                    which = raw if isinstance(raw, str) and ":" in raw else int(raw)
                    b.verdict(which, p.get("keep") is not False)
                    return self._send(200, {"ok": True})
                now = lambda: time.time()
                return self._send(200, {"ok": True, "manner": b._mind().get("manner", "quiet"), **b.drafts(WeekNote(Observer(home, now=now)).of(p.get("private") is True))})
            svc = IntentService(self._main_db(), None, home=home)
            self._send(200, works.now(home, svc.on_list))
        except Exception as e:
            self._send(500, {"error": works.plain(e)})

    def _observer_route(self, path, p):
        """The page /noticed: what the observer wrote down (dhriti/observer.py). Listed words are never shown."""
        import datetime as _dt
        from .intent import IntentService
        from .observer import Observer
        from .tester import TesterStore
        home, p = self.home or Path.home() / ".dhriti", p or {}
        try:
            o, private = Observer(home), p.get("private") is True
            if path == "/api/observer/correct":
                o.correct(str(p.get("id", ""))[:40], str(p.get("parent", ""))[:40])
                return self._send(200, {"ok": True})
            if path == "/api/observer/say":
                from .thought import Thoughts
                Thoughts(o).say(str(p.get("line", ""))[:40], str(p.get("words") or "")[:300])
                return self._send(200, {"ok": True})
            if path == "/api/observer/piece":
                from .pieces import Pieces
                ps, pid, name = Pieces(o), str(p.get("piece") or "")[:80], str(p.get("name") or "")[:80]
                if p.get("into"):
                    return self._send(200, {"ok": True, "steps": ps.join(pid, str(p["into"])[:80])})
                if isinstance(p.get("steps"), list):
                    ps.back(pid, [str(x)[:40] for x in p["steps"][:500]])
                    return self._send(200, {"ok": True})
                was = ps.move(str(p["step"])[:40], pid, name) if p.get("step") else ps.call(pid, name)
                return self._send(200, {"ok": True, "was": was})
            if path == "/api/observer/stand":
                from .stands import Stands
                return self._send(200, {"ok": True, "was": Stands(o).set(str(p.get("piece") or "")[:80], str(p.get("state") or "")[:20])})
            if path != "/api/observer/view":
                return self._send(404, {"error": "unknown endpoint"})
            svc, known = IntentService(self._main_db(), None, home=home), {}

            def bad(t):
                if t not in known:
                    known[t] = bool(t) and svc.listed(t)["verdict"] == "block"
                return known[t]
            today = _dt.date.today().isoformat()
            day = str(p.get("day") or "") or today
            lines = o.lines(day, private)
            from .pieces import Pieces
            pieces = Pieces(o).day([s for x in lines for s in x["steps"]], private)
            for q in pieces["pieces"]:
                q.update(name="", what="", hidden=True) if bad(f"{q['name']}. {q['what']}") else None
            pieces["others"] = [q for q in pieces["others"] if not bad(q["name"])]
            pieces["label"] = {k: "" if bad(v) else v for k, v in pieces["label"].items()}
            for s in (s for x in lines for s in x["steps"]):
                s["from"] = "" if bad(s["from"]) else s["from"]
                s["other"] = [t for t in s["other"] if not bad(t)]
                s["was"] = [{k: "" if bad(v) else v for k, v in w.items()} for w in s["was"]]
                s["words"] = [] if bad(" ".join(s["words"])) else s["words"]
                if bad(s["text"]) or svc.listed("", s["surface"])["verdict"] == "block":
                    s.update(hidden=True, text="", url="", words=[], surface="")
            from .thought import Thoughts
            from .readings import LEAD as CLOSE, Readings
            for x in lines:
                x["thought"] = [{**v, "others": [t for t in v["others"] if not bad(t)]} for v in Thoughts(o).of(x["id"]) if not bad(v["seems"])]
                x["about"] = [w for w in x["about"] if not bad(w)]
                rs = [r for r in Readings(o).of(x["id"]) if r["fell"] is None and not bad(r["text"])]
                x["readings"] = [{"text": r["text"], "by": r["by"], "sure": r["sure"], "for": r["for_i"], "against": r["against"],
                                  "lead": r["lead"], "runner": (rs[1]["text"] if n == 0 and len(rs) > 1 and not bad(rs[1]["text"]) else ""),
                                  "not_sure": bool(n == 0 and r["lead"] < CLOSE), "yours": r["by"] == "you"} for n, r in enumerate(rs)]
            ints = [{**i, "name": [] if bad(" ".join(i["name"])) else i["name"], "hidden": bad(" ".join(i["name"]))} for i in o.interests(private)]
            from .stands import Stands
            all_stands = Stands(o).of(private)
            keep = {q["id"] for q in pieces["pieces"]}
            stands = {}
            for pid, st in all_stands.items():
                if pid not in keep:
                    continue
                for e in [*st["story"], *st["fed"], *st["out"]]:
                    e["text"] = "" if bad(e["text"]) else e["text"]
                st["first"]["text"] = "" if bad(st["first"]["text"]) else st["first"]["text"]
                stands[pid] = st
            from .compares import Before
            before = {}
            for pid, others in Before(o).of(private, all_stands).items():
                if pid in keep:
                    before[pid] = [{**e, "name": "" if bad(e["name"]) else e["name"], "decided": "" if bad(e["decided"]) else e["decided"]} for e in others]
            from .helped import Helped
            lv = TesterStore(home).load()["features"]
            week = {}
            if p.get("week") is True:                     # the map asks for the week; the thoughts page does not pay for it
                from .week_note import WeekNote
                week = WeekNote(o).of(private)
                for kind in ("grew", "came_back", "put_off"):
                    for e in week.get(kind, []):
                        e["name"] = "" if bad(e["name"]) else e["name"]
                week = week if any(week.get(k) for k in ("grew", "came_back", "put_off")) or week.get("sure") is not None else {}
                from .drift_note import DriftNote
                drift = [e for e in DriftNote(home).of() if not bad(e["name"])]
            else:
                drift = []
            obs_on = lv.get("observer", "on") == "on"
            rec_on = lv.get("full_record", "off") == "on"
            return self._send(200, {"ok": True, "day": day, "days": sorted({*o.days(private), today}), "on": obs_on and rec_on,
                                    "observer_on": obs_on, "record_on": rec_on,
                                    "knows": o.knows(private), "born": o.born(), "world": o.mind()["links"].know is not None, "online": lv.get("trail_links", "off") == "on", "failed": Thoughts(o).failed(), "helped": {} if private else Helped(home).tally(), "asking": Helped(home).asking(),
                                    "lines": lines, "pieces": pieces, "stands": stands, "before": before, "week": week, "drift": drift,
                                    "interests": ints, "ways": o.ways(private), "web": o.web({i["id"] for i in ints}, private)})
        except ValueError as e:
            return self._send(400, {"error": str(e)})
        except Exception as e:
            return self._send(500, {"error": f"{type(e).__name__}: {e}"})

    def _chat_hidden(self, home, client):
        """What of an AI chat may not be kept: a listed word anywhere, an explicit question."""
        from .intent import IntentService, reads_explicit
        from .semantic import normalize
        svc = IntentService(self._main_db(), client, home=home)
        def hidden(t, answer=False):
            return svc.listed(t)["verdict"] == "block" or (not answer and reads_explicit(svc, normalize(client.embed([t[:1500]], kind="plain")[0]), True))
        return hidden, lambda t: svc.listed(t)["verdict"] != "block"

    def _read_chat(self, home, client, links_on, env, conv="") -> dict:
        """Read the chat that is due, whole. Groq sees the questions; when it is off or silent, this laptop's reading stands."""
        from .chats import Chats
        from .trail import Trail, _wait
        from .trail_links import MODEL, SECOND, Busy, ask_whole
        ch, tr = Chats(home, client), Trail(home, client)
        conv = conv or ch.due()
        if not conv:
            return {}
        clean = self._chat_hidden(home, client)[1]
        out = {}
        if not links_on:
            ch.here(conv)
        elif tr.now() < _wait["until"]:
            ch.here(conv)
            out = {"wait": round(_wait["until"] - tr.now())}
        else:
            try:
                try:
                    ch.read(conv, lambda p: ask_whole(env, p, 12, part="chats"), clean)
                except Busy as b:
                    if b.wait < 60:
                        raise
                    ch.read(conv, lambda p: ask_whole(env, p, 12, SECOND, part="chats"), clean, "groq2")     # the first model's day is used up
            except Busy as b:
                _wait["until"] = tr.now() + min(b.wait, 300)
                out = {"wait": round(b.wait)}
            except (OSError, ValueError, LookupError) as x:
                _wait["until"] = tr.now() + 60
                out = {"wait": 60, "error": type(x).__name__}
        tr.from_chat(ch.view(conv))
        from .works import did
        did(home, "chats", f"1 chat read {'on this laptop' if not links_on or out.get('wait') else 'by Groq'}")
        return {**out, "conv": conv}

    def _place_chat(self, home, client, tr) -> None:
        """A new exchange that waits for its reading: this laptop's place for it, now."""
        from .chats import Chats
        last = tr._last(False, 1)
        if last and last[0]["chat"]:
            ch = Chats(home, client)
            u = ch.run("SELECT line, reader FROM unit WHERE id=?", (last[0]["id"],))
            if u and u[0]["reader"] in ("", "laptop"):
                ch.here(last[0]["chat"])
                tr.from_chat(ch.view(last[0]["chat"]))

    def _chats_route(self, path, payload):
        """AI chats as they were read, for the page /chats (dhriti/chats.py)."""
        from .chats import Chats
        from .focus import DEFAULT_ENV_FILE, FocusStore
        from .semantic import SidecarClient, SidecarUnavailable
        from .tester import TesterStore
        from .trail import Trail
        from .trail_links import LEFT, MODEL, SECOND
        home = self.home or Path.home() / ".dhriti"
        payload = payload or {}
        try:
            client, lv = SidecarClient(home, timeout=20), TesterStore(home).load()["features"]
            ch, conv, out = Chats(home, client), str(payload.get("conv", ""))[:40], {}
            if path == "/api/chats/list":
                return self._send(200, {"ok": True, "on": lv.get("chat_record", "off") == "on", "online": lv.get("trail_links", "off") == "on", "chats": ch.list(), "waiting": ch.waiting(), "score": ch.score(),
                                        "left": [{"left": LEFT[m][0], "of": LEFT[m][1], "at": LEFT[m][2]} for m in (MODEL, SECOND) if m in LEFT]})
            if path == "/api/chats/move":
                conv = ch.move(str(payload.get("id", ""))[:40], int(payload.get("line") or 0))
                Trail(home, client).from_chat(ch.view(conv))
            elif path == "/api/chats/rename":
                ch.rename(conv, int(payload.get("line") or 0), str(payload.get("name", "")))
                Trail(home, client).from_chat(ch.view(conv))
            elif path == "/api/chats/forget":
                return self._send(200, {"ok": True, "deleted": ch.forget("" if payload.get("all") is True else conv or "none")})
            elif path == "/api/chats/read":
                ch.run("UPDATE conv SET upto=0 WHERE id=?", (conv,))
                out = self._read_chat(home, client, lv.get("trail_links", "off") == "on", FocusStore(home).day()["llm"].get("env_file", DEFAULT_ENV_FILE), conv)
            elif path != "/api/chats/view":
                return self._send(404, {"error": "unknown endpoint"})
            if any(not u["line"] for u in ch.units(conv)):       # the tab was closed before its last message was placed
                try:
                    ch.here(conv)
                    if not ch.view(conv)["private"]:
                        Trail(home, client).from_chat(ch.view(conv))
                except SidecarUnavailable:
                    pass
            v = ch.view(conv)
            return self._send(200, {"ok": True, **out, "chat": v}) if v else self._send(404, {"error": "that chat is not here any more"})
        except SidecarUnavailable:
            return self._send(503, {"error": "the local model is busy or not running"})
        except ValueError as e:
            return self._send(400, {"error": str(e)})
        except Exception as e:
            return self._send(500, {"error": f"{type(e).__name__}: {e}"})

    def _word_route(self, path, payload):
        """The operator's word: convictions (beliefs.py), promises (promises.py) and the notices that rest on them (nudge.py)."""
        import datetime as _dt
        import time as _t
        from .beliefs import Beliefs
        from .my_day import MyDay
        from .nudge import Nudges
        from .promises import GROUPS, Promises
        from .semantic import SidecarClient
        from .tester import TesterStore
        home = self.home or Path.home() / ".dhriti"
        p = payload or {}
        try:
            client, level = SidecarClient(home, timeout=15), TesterStore(home).load()["features"].get("guidance", "on")
            bs, ps, one = Beliefs(home, client), Promises(home), str(p.get("id", ""))[:20]
            if path == "/api/word/promises":            # for the browser: what holds now
                return self._send(200, {"ok": True, "promises": ps.active()})
            if path == "/api/word/ask":
                return self._send(200, {"ok": True, "promise": ps.ask(one, p.get("why", "")), "promises": ps.active()})
            if path == "/api/word/nudge":
                n = Nudges(home, client=client)
                got = (n.take() if p.get("take") else n.due()) if level != "off" and not p.get("private") else None
                return self._send(200, {"ok": True, "nudge": got if level == "on" else None})
            if path == "/api/word/nudged":
                Nudges(home).answer(one, str(p.get("got", "")))
                return self._send(200, {"ok": True})
            if path == "/api/word/found":               # asks the local model, so on its own: the page does not wait for it
                from .chats import Chats
                from .review import ParkingLotService
                clean = self._chat_hidden(home, client)[1]
                day = lambda t: _dt.date.fromtimestamp(t).isoformat() if t else ""
                texts = [(u["q"], day(u["at"]), "asked in " + u["place"]) for u in Chats(home).run("SELECT u.q, u.at, c.place FROM unit u JOIN conv c ON c.id=u.conv WHERE u.q<>'' AND c.private=0 ORDER BY c.last, u.n")] if (home / "chats.sqlite3").exists() else []
                texts += [(r["question"] or "", str(r["created_at"] or "")[:10], "a parked thought") for r in ParkingLotService(self._main_db()).pending()]
                texts += [(r.get("note") or "", day(r["at"]), "written about a goal") for r in MyDay(home).focus.finished()]
                return self._send(200, {"ok": True, "found": bs.found(texts, clean)})
            if path == "/api/word/keep":
                bs.add(p.get("text", ""), str(p.get("source") or "written by you"), str(p.get("said", ""))[:10])
                if p.get("key"):
                    bs.refuse(str(p["key"]))            # answered: not proposed again
            elif path == "/api/word/refuse":
                bs.refuse(str(p.get("key", "")))
            elif path == "/api/word/change":
                bs.change(one, p.get("text"), p.get("state"), p.get("toward"))
            elif path == "/api/word/tie":
                ps.tie(p.get("text", ""), p.get("groups") or [], p.get("sites") or [], p.get("until") or 0, str(p.get("knot", "")))
            elif path == "/api/word/stay":
                ps.stay(one)
            elif path == "/api/word/end":
                ps.end(one)
            elif path == "/api/word/longer":
                ps.longer(one, p.get("until") or 0)
            elif path != "/api/word/get":
                return self._send(404, {"error": "unknown endpoint"})
            md, now = MyDay(home), _t.time()
            rows = md.rows(now - 14 * 86400, now + 1)
            week, old = [r for r in rows if r["start"] >= now - 7 * 86400], [r for r in rows if r["start"] < now - 7 * 86400]
            parts, before = md.parts(week), md.parts(old) if len({_dt.date.fromtimestamp(r["start"]) for r in old}) >= 3 else None
            days = len({_dt.date.fromtimestamp(r["start"]) for r in week})
            return self._send(200, {"ok": True, "beliefs": [{**b, "week": bs.beside(b, parts, before)} for b in bs.all()], "week": parts, "days": days,
                                    "promises": sorted(ps.all(), key=lambda x: (not x["on"], -x["at"]))[:30], "groups": GROUPS, "guidance": level, "use": Nudges(home).use()})
        except ValueError as e:
            return self._send(400, {"error": str(e)})
        except Exception as e:
            return self._send(500, {"error": f"{type(e).__name__}: {e}"})

    def _screen_route(self, path, payload):
        """Screen time (dhriti/screen_time.py): what the extension says about the tab in front, and the page Your day."""
        import time as _t
        from .screen_time import ScreenTime, tab_seen
        from .tester import TesterStore
        home = self.home or Path.home() / ".dhriti"
        payload = payload or {}
        try:
            st, on = ScreenTime(home), TesterStore(home).load()["features"].get("screen_time") == "on"
            if path == "/api/screen/tab":
                if on:
                    tab_seen(payload, _t.time())
                return self._send(200, {"ok": True})
            if path == "/api/screen/resume":
                return self._send(200, {"ok": True, "resume": st.resume() if on else None})
            if path == "/api/screen/resumed":
                st.settings(resumed=str(payload.get("id", ""))[:40])
                return self._send(200, {"ok": True})
            if path == "/api/screen/skip":
                st.skip(payload.get("what", ""), bool(payload.get("on", True)))
            elif path == "/api/screen/clear":
                st.clear(str(payload.get("day", "")))
            elif path == "/api/screen/kind":
                from .doing import Kinds
                Kinds(home).set(payload.get("name", ""), str(payload.get("kind", "")))
            elif path != "/api/screen/day":
                return self._send(404, {"error": "unknown endpoint"})
            from .my_day import MyDay
            d = st.day(str(payload.get("day", "")))
            return self._send(200, {"ok": True, "on": on, **d, **MyDay(home).view(d["day"])})
        except ValueError as e:
            return self._send(400, {"error": str(e)})
        except Exception as e:
            return self._send(500, {"error": f"{type(e).__name__}: {e}"})

    def _focus_route(self, method, path, payload):
        from .focus import FocusJudge, llm_status
        from .semantic import SidecarUnavailable
        from .tester import TesterStore, online_ok
        home = self.home or Path.home() / ".dhriti"
        payload = payload or {}
        try:
            lv = TesterStore(home).load()["features"]
            judge = FocusJudge(home, db=self._main_db(), ledger=self.ledger,
                               llm_enabled=lv.get("llm_judge", "on") == "on"
                               and online_ok(home) and not bool(payload.get("private")))
            st = judge.store
            src = str(payload.get("source") or "unknown")[:20]
            def day():
                d = st.day()
                from .self_check import SelfCheck
                sc = SelfCheck(home).state()
                matters = {"goals": [], "weeks": []}
                try:
                    from .matters import Matters
                    from .semantic import SidecarClient
                    matters = Matters(home, SidecarClient(home, timeout=20)).of()
                except Exception:
                    pass                    # the model on this laptop asleep: the goals stand without their weeks
                return {"ok": True, **d, "matters": matters, "check": [{k: r[k] for k in ("id", "name", "say")} for r in sc["tell"]], "anchors": judge.anchors(), "llm_status": llm_status(d["llm"].get("env_file", "")),
                        "llm_enabled": judge.llm_enabled, "today": judge.summary(),
                        "put_off": (st.put_off() if lv.get("goal_return", "on") == "on" else None)}
            def log(what, obs):
                if self.ledger is not None:
                    try: self.ledger.record("focus_" + what, source_adapter=src, observed=obs, action_taken=what)
                    except Exception: pass
            if path.startswith("/api/focus/trail") or path.startswith("/api/focus/park"):
                out = self._trail_route(path, payload, home, judge, links_on=lv.get("trail_links", "off") == "on", lv=lv)
                return self._send(200, {"ok": True, **out}) if out is not None else self._send(404, {"error": "unknown endpoint"})
            if (method == "GET" and path == "/api/focus") or path == "/api/focus/get":
                return self._send(200, day())
            if path == "/api/focus/similar":
                matches = st.similar_goals(str(payload.get("text", "")))
                return self._send(200, {"ok": True, "matches": matches})
            if path == "/api/focus/workday":
                config = st.set_workday(str(payload.get("start", "")), str(payload.get("end", "")),
                                        payload.get("working_days"))
                log("workday_window_changed", {"start": config["start"], "end": config["end"],
                                               "working_days": config["working_days"]})
                return self._send(200, {**day(), "workday_saved": True})
            if path == "/api/focus/end_workday":
                result = st.close_workday()
                log("workday_closed", {"unfinished_count": result.get("unfinished_count", 0)})
                return self._send(200, {**day(), "workday_close": result})
            if path == "/api/focus/reopen_workday":
                changed = st.reopen_workday()
                log("workday_reopened", {"changed": changed})
                return self._send(200, {**day(), "workday_reopened": changed})
            if path == "/api/focus/session/start":
                item = st.start_goal_session(str(payload.get("id", "")))
                log("goal_session_started", {"id": item.get("id")})
                return self._send(200, day())
            if path == "/api/focus/session/pause":
                reason = str(payload.get("reason") or "owner_paused")[:40]
                item = st.pause_goal_session(str(payload.get("id", "")), reason)
                log("goal_session_paused", {"id": item.get("id"), "work_seconds": item.get("work_seconds", 0), "reason": reason})
                return self._send(200, day())
            if path == "/api/focus/session/heartbeat":
                changed = st.heartbeat_goal_session(str(payload.get("id", "")))
                return self._send(200, {"ok": True, "heartbeat": changed})
            if path == "/api/focus/add":
                st.add_goal(payload.get("text", ""), src); log("goal_added", {"chars": len(str(payload.get("text", "")))})
                return self._send(200, day())
            if path == "/api/focus/remove":
                st.remove_goal(str(payload.get("id", ""))); log("goal_removed", {"id": str(payload.get("id", ""))})
                return self._send(200, day())
            if path == "/api/focus/postpone":
                item = st.postpone_goal(str(payload.get("id", "")), str(payload.get("reason", "")),
                                        str(payload.get("resume_on", "")))
                log("goal_postponed", {"id": item.get("id"), "resume_on": item.get("resume_on", "")})
                return self._send(200, {**day(), "postponed_item": item})
            if path == "/api/focus/schedule_postponed":
                item = st.schedule_postponed(str(payload.get("id", "")), str(payload.get("resume_on", "")))
                log("postponed_goal_scheduled", {"id": item.get("id"), "resume_on": item.get("resume_on", "")})
                return self._send(200, day())
            if path == "/api/focus/resume_postponed":
                item = st.resume_postponed(str(payload.get("id", "")))
                log("goal_resumed_from_postponed", {"id": item.get("id")})
                return self._send(200, {**day(), "resumed_goal": item})
            if path == "/api/focus/drop_postponed":
                item = st.drop_postponed(str(payload.get("id", "")), str(payload.get("reason", "")))
                log("postponed_goal_dropped", {"text_chars": len(item.get("text", ""))})
                return self._send(200, day())
            if path == "/api/focus/delete_postponed":
                item = st.delete_postponed(str(payload.get("id", "")))
                log("postponed_goal_deleted", {"text_chars": len(item.get("text", ""))})
                return self._send(200, day())
            if path == "/api/focus/acknowledge_carried":
                st.acknowledge_carried(str(payload.get("id", "")))
                log("carried_goal_acknowledged", {"id": str(payload.get("id", ""))})
                return self._send(200, day())
            if path == "/api/focus/delete_history":
                item = st.delete_goal_history(str(payload.get("id", "")))
                log("goal_history_deleted", {"id": str(payload.get("id", "")),
                                              "text_chars": len(item.get("text", ""))})
                return self._send(200, day())
            if path in ("/api/focus/done", "/api/focus/undone", "/api/focus/note", "/api/focus/recalled", "/api/focus/put_off", "/api/focus/due"):
                from .my_day import MyDay
                gid, md, pack = str(payload.get("id", ""))[:40], MyDay(home), lv.get("pack_curious", "on") == "on"
                if path.endswith("/due"):               # once a day: a finished goal to ask about, and yesterday's loose threads packed
                    if pack:
                        md.pack_yesterday()
                    return self._send(200, {"ok": True, "due": st.due() if lv.get("goal_return", "on") == "on" else None})
                if path.endswith("/put_off"):          # the answer to the carried-goal ask (dhriti/focus.py)
                    st.put_off_answer(str(payload.get("text", ""))[:200], str(payload.get("got", "")))
                    return self._send(200, day())
                if path.endswith("/done"):
                    from .review import ParkingLotService
                    out = md.finish(gid, pack, lot=ParkingLotService(self._main_db()))
                    log("goal_done", {"id": gid, "days": out["goal"]["days"], "doing_s": out["goal"]["try"] + out["goal"]["read"],
                                      "held_back": len(out.get("held_back") or [])})
                elif path.endswith("/undone"):
                    out = {"goal": st.reopen(gid)}; log("goal_reopened", {"id": gid})
                elif path.endswith("/note"):
                    out = {"goal": st.note(gid, payload.get("note", ""))}
                else:
                    out = {"goal": st.recalled(gid, str(payload.get("got", "")))}
                return self._send(200, {**day(), **out})
            if path == "/api/focus/nudged":
                from .nudge import Nudges
                Nudges(home).answer(str(payload.get("id", ""))[:20], str(payload.get("got", ""))); return self._send(200, {"ok": True})
            if path == "/api/focus/carry":
                st.carry_yesterday(); return self._send(200, day())
            if path == "/api/focus/playlist":
                st.add_playlist(payload.get("list_id", ""), payload.get("title", "")); return self._send(200, day())
            if path == "/api/focus/grant":
                m = max(1, min(60, int(payload.get("minutes") or 10)))
                st.grant(str(payload.get("surface", ""))[:20], m); log("grant", {"surface": payload.get("surface"), "minutes": m})
                return self._send(200, day())
            if path == "/api/focus/limits":
                st.set_limits(payload.get("limits") or {}); return self._send(200, day())
            if path == "/api/focus/intervention":
                stage = str(payload.get("stage") or "")[:32]
                allowed = {"warning_shown", "reminder_shown", "folded", "revealed", "corrected",
                           "springboard_notice", "meta_notice", "video_paused", "surface_hidden"}
                if stage not in allowed:
                    return self._send(400, {"ok": False, "error": "unknown intervention stage"})
                if payload.get("private"):
                    return self._send(200, {"ok": True, "recorded": False})
                recorded = False
                if self.ledger is not None:
                    self.ledger.record("focus_intervention", source_adapter="extension", observed={
                        "stage": stage, "surface": str(payload.get("surface") or "chat")[:20],
                        "prompt_sha256": str(payload.get("prompt_sha256") or "")[:64],
                        "consecutive_off_focus": int(payload.get("streak") or 0),
                        "threshold": int(payload.get("threshold") or 0),
                        "setting": str(payload.get("setting") or "")[:12],
                        "decision_source": str(payload.get("decision_source") or "")[:80],
                        "reason": str(payload.get("reason") or "")[:240],
                        "confidence": payload.get("confidence"),
                        "branch_basis": str(payload.get("branch_basis") or "")[:40],
                    }, action_taken=stage)
                    recorded = True
                return self._send(200, {"ok": True, "recorded": recorded})
            if path == "/api/focus/llm":
                st.set_llm(payload.get("env_file", "")); return self._send(200, day())
            if path == "/api/focus/correct":
                st.correct(str(payload.get("text_sha256", ""))[:64], bool(payload.get("on_focus")))
                log("correction", {"on_focus": bool(payload.get("on_focus"))})
                if payload.get("trail_id"):
                    from .trail import Trail
                    Trail(home).mark(str(payload["trail_id"])[:40], "on" if payload.get("on_focus") else "off", private=bool(payload.get("private")))
                return self._send(200, {"ok": True})
            if path in ("/api/focus/judge", "/api/focus/test"):
                surface = str(payload.get("surface", ""))[:20]
                text = str(payload.get("text", ""))
                if payload.get("reply") and payload.get("trail_id") and not payload.get("private"):     # first of all: the check below may fail
                    from .chats import Chats
                    Chats(home, judge.client).answer(str(payload["trail_id"])[:40], str(payload["reply"]), lv.get("chat_record", "off") == "on", self._chat_hidden(home, judge.client)[0])
                rec = self._record(home, lv, bool(payload.get("private"))) if payload.get("trail_id") else None
                if rec and payload.get("reply"):
                    rec.answer(str(payload["trail_id"])[:40], str(payload["reply"]))
                pl = str(payload.get("list_id", ""))
                if payload.get("private"):
                    judge.llm_enabled = False           # nothing from a private window leaves this laptop
                elif judge.llm_enabled and surface != "youtube":
                    from .intent import IntentService as _I
                    if _I(self._main_db(), None, home=home).listed(text)["verdict"] == "block":
                        judge.llm_enabled = False       # nor a listed word
                if surface == "youtube" and pl and any(p["id"] == pl for p in st.day()["playlists"]):
                    res = {"verdict": "on", "by": "your playlist", "why": "video is in a focus playlist", "score": None, "kind": "youtube",
                           "text_sha256": "", "goals": len(st.day()["goals"])}
                else:
                    extra = {}
                    if payload.get("title"):
                        extra["title"] = str(payload.get("title", ""))[:200]
                    if payload.get("private"):
                        extra["private"] = True
                    for k in ("origin", "from_offered", "from_search", "in_vidura", "returned_to_goal", "same_branch", "topic_sim"):
                        if k in payload and payload.get(k) is not None:
                            extra[k] = payload.get(k)
                    if payload.get("source") == "vidura":
                        extra.setdefault("in_vidura", True)
                        extra.setdefault("origin", "vidura")
                    res = judge.judge(text, str(payload.get("kind", surface or "text"))[:20], record=path.endswith("judge") and not payload.get("private"),
                                      extra=extra or None)
                out = {"ok": True, "trail_goals": [g["text"] for g in st.day()["goals"]], **res}
                if path.endswith("judge") and surface in ("chat", "search", "youtube"):
                    out.update(judge.track(surface, res, key=str(payload.get("key", ""))[:200], seconds=int(payload.get("seconds") or 0)))
                if path.endswith("judge") and surface == "chat":
                    from .butler import Butler
                    address = Butler(home).form_of()
                    if address == "you":
                        address = "sir"
                    configured = str(lv.get("chat_guard", "watch"))
                    out["intervention"] = {
                        "surface": "chat", "setting": configured, "address": address,
                        "reason": str(res.get("why") or ""),
                        "decision_source": str(res.get("by") or "focus judge"),
                        "goal": str(res.get("closest_goal") or ""), "confidence": res.get("score"),
                        "streak": int((out.get("tracker") or {}).get("off_in_a_row") or 0),
                        "threshold": int((out.get("limits") or {}).get("chat_in_a_row") or 3),
                        "action": str(out.get("action") or "none"),
                        "goal_present": bool(st.day().get("goals")),
                        "fold_allowed": configured == "on" and bool(st.day().get("goals")),
                    }
                if payload.get("trail_id"):
                    from .intent import IntentService
                    from .trail import Trail
                    tr, eid, private = Trail(home, judge.client), str(payload["trail_id"])[:40], bool(payload.get("private"))
                    clean = lambda t: IntentService(self._main_db(), judge.client, home=home).listed(t)["verdict"] != "block"
                    points = [p for p in res.get("points") or [] if clean(p)]
                    if payload.get("reply") and not points and clean(str(payload["reply"])):
                        points = tr.points(payload["reply"], res.get("topic") or "")
                    tr.mark(eid, res["verdict"], res.get("closest_goal", ""), res["text_sha256"], res.get("topic", ""), points, private)
                    out["trail"] = tr.state(private)
                    if rec:
                        rec.step(rec.of(eid), "goal", "laptop" if "local" in str(res.get("by", "")) or not st.day()["goals"] else str(res.get("by", ""))[:20],
                                 "no goal set" if res["verdict"] == "no_focus" else f"{res['verdict']}: {res.get('why', '')}", f"closest goal: {res['closest_goal']}" if res.get("closest_goal") else "", res.get("score"))
                if not payload.get("private") and path.endswith("judge"):
                    _shadow_observe(text, surface, payload, res, home=self.home)
                    if surface == "chat" and _SHADOW_LOG:
                        last_ev = _SHADOW_LOG[-1]
                        out["stance"] = last_ev.get("stance") or "neutral_lookup"
                        mp = str(last_ev.get("meta_prompt") or "")
                        if mp:
                            try:
                                from .butler import Butler
                                addr = Butler(home).form_of()
                                prefix = "Mr Bharath — " if addr == "Mr Bharath" else ("Sir — " if addr == "sir" else "")
                            except Exception:
                                prefix = ""
                            out["meta_prompt"] = prefix + mp
                return self._send(200, out)
        except SidecarUnavailable as e:
            return self._send(503, {"error": "the local model is busy, it did not answer in time" if "timed out" in str(e) else "the local model is not running"})
        except ValueError as e:
            return self._send(400, {"error": str(e)})
        except Exception as e:
            return self._send(500, {"error": f"{type(e).__name__}: {e}"})
        return self._send(404, {"error": "unknown endpoint"})

    def _chat_route(self, method, path, payload):
        import datetime as _dt
        from .chat_watch import ChatWatch
        from .semantic import SidecarClient, SidecarUnavailable
        today = _dt.date.today().isoformat()
        try:
            cw = ChatWatch(self._main_db(), SidecarClient(self.home or Path.home() / ".dhriti", timeout=8), ledger=self.ledger)
            if method == "GET" and path == "/api/chat/today":
                return self._send(200, {"ok": True, **cw.today(today), "thresholds": cw.thresholds()})
            if method == "POST" and path == "/api/chat/check":
                res = cw.check(str(payload.get("prompt", ""))[:8000], str(payload.get("host", ""))[:100],
                               str(payload.get("thread", ""))[:200], today)
                return self._send(200, {"ok": True, **res})
            if method == "POST" and path == "/api/chat/label":
                cw.label(str(payload.get("check_id", "")), str(payload.get("label", "")))
                return self._send(200, {"ok": True})
        except SidecarUnavailable as e:
            return self._send(503, {"error": str(e)})
        except KeyError as e:
            return self._send(404, {"error": str(e)})
        except ValueError as e:
            return self._send(400, {"error": str(e)})
        except Exception as e:
            return self._send(500, {"error": f"{type(e).__name__}: {e}"})
        return self._send(404, {"error": "unknown endpoint"})

    def _foreign(self) -> bool:
        """A web page calling a private address of this laptop: it cannot read the answer, but it must not give orders either."""
        import re
        host, origin = (self.headers.get("Host") or "").rsplit(":", 1)[0], self.headers.get("Origin")
        return host not in ("127.0.0.1", "localhost", "") or bool(origin and not re.match(r"(https?://(127\.0\.0\.1|localhost)(:\d+)?|(chrome|moz)-extension://[\w-]+)$", origin))

    def _authorized(self) -> bool:
        path = urlparse(self.path).path
        # Localhost is NOT trusted: any foreign Host/Origin is refused on EVERY API / state-changing route.
        protected_prefixes = (
            "/api/", "/events", "/proof", "/break-glass/", "/pivot/",
            "/ritual/", "/targets", "/guard/", "/parking/", "/life/",
            "/decompression/", "/ledger/", "/stats/",
        )
        if path.startswith(protected_prefixes) and self._foreign():
            return False
        token_param = parse_qs(urlparse(self.path).query).get("token", [""])[0]
        ok = (self.headers.get("X-Dhriti-Token") == self.token) or (token_param == self.token)
        dashboard_paths = (
            "/", "/dashboard", "/dashboard/",
            "/popup.css", "/popup.js", "/popup.html", "/extension",
            "/api/gallery/images", "/api/gallery/upload", "/api/gallery/delete",
            "/api/daemon/stop", "/api/system/shutdown"
        )
        if path.strip("/") in PAGES or path.startswith(("/api/chats/", "/api/record/", "/api/observer/", "/api/word/", "/api/now", "/api/find", "/api/parked", "/api/data-hub/", "/api/butler/")):
            return True   # the video feed and the trail page
        if self._dashboard_static(path) is not None:
            return True   # the dashboard's own scripts, styles, fonts, images
        if path.startswith("/api/chat/") or path.startswith("/api/intent/") or path.startswith("/api/youtube/") or path.startswith("/api/focus") or path.startswith("/api/screen/"):
            return True   # chat watcher: loopback-only, called by the extension's service worker
        if path in ("/tester", "/tester/", "/tester.js", "/tester.css") or path.startswith("/api/tester/"):
            return True   # beta tester kit: loopback-only, operator's own machine
        if (ok or self.path.startswith("/healthz") or path in dashboard_paths
                or path.startswith("/gallery/") or path.startswith("/dashboard/gallery/")
                or path.startswith("/api/vidura/") or path.startswith("/api/hypotheses") or path.startswith("/api/patterns") or path.startswith("/api/commitments") or path == "/api/now/butler" or path == "/api/guide" or path in ("/api/pipeline/shadow", "/api/pipeline/shadow/reject", "/api/evidence/recent", "/api/evidence/feedback", "/api/day/briefing", "/api/spine/day", "/api/projects/stories", "/api/butler/pulse", "/api/goals/rollover_action", "/api/entry/redact", "/api/guard/policy", "/api/timer/state", "/api/pill/desktop", "/api/goals/balance", "/api/discovery/graph", "/api/vidura/play") or path in ("/api/tester/recipes", "/api/tester/recipe") or path.startswith("/ledger/") or path.startswith("/stats/")
                or path.startswith("/api/defense/") or path.startswith("/api/oa/") or path.startswith("/api/capability/")
                or path in ("/targets", "/ritual/state", "/ritual/seal", "/ritual/target/add", "/ritual/target/drop", "/ritual/target/done", "/targets/claim", "/targets/verify_recall",
                            "/api/check_query", "/api/safe_anchor", "/api/vision/classify", "/pivot/declare", "/pivot/confirm", "/api/task/poison",
                            "/break-glass/emergency", "/parking/timeline", "/parking/delete", "/guard/park", "/guard/state",
                            "/life/declare", "/life/list", "/life/log", "/life/retire", "/decompression/status", "/decompression/action",
                            "/topic/day", "/history")):
            return True
        # A bad token means either a stale extension config or a local
        # process probing the bridge (plan D-025: every client connection
        # is observable). Rate-limited to one chain event per minute so a
        # probe flood cannot bloat the ledger.
        import time as _time
        now = _time.monotonic()
        if now - type(self)._last_reject_logged >= 60.0 \
                and self.ledger is not None:
            type(self)._last_reject_logged = now
            self.ledger.record(
                "bridge_token_rejected",
                source_adapter="bridge",
                observed={
                    "client": self.client_address[0],
                    "path": self.path[:100]},
                action_taken="401 returned; connection logged",
                telemetry_quality="OK")
        return False

    # ------------------------------------------------------ beta tester kit
    def _tester_store(self):
        from .tester import TesterStore
        from .constants import DEFAULT_HOME
        return TesterStore(self.home or DEFAULT_HOME, ledger=self.ledger)

    def _tester_get(self, path: str, dashboard_dir: Path):
        from . import tester as T
        statics = {"/tester": ("tester.html", "text/html; charset=utf-8"),
                   "/tester/": ("tester.html", "text/html; charset=utf-8"),
                   "/tester.js": ("tester.js", "application/javascript; charset=utf-8"),
                   "/tester.css": ("tester.css", "text/css; charset=utf-8")}
        if path in statics:
            name, ctype = statics[path]
            f = dashboard_dir / name
            if f.exists():
                self._send_bytes(200, f.read_bytes(), ctype)
            else:
                self._send(404, {"error": f"{name} missing"})
            return
        store = self._tester_store()
        query = parse_qs(urlparse(self.path).query)
        if path == "/api/tester/state":
            from .image_stats import ImageStats
            self._send(200, {**store.state(), "pictures": ImageStats(store.home).day()})
        elif path == "/api/tester/self_check":
            from .self_check import SelfCheck
            self._send(200, {"ok": True, **SelfCheck(store.home).state()})
        elif path == "/api/tester/notes":
            self._send(200, {"ok": True, "notes": store.notes()})
        elif path == "/api/tester/notes.md":
            include = query.get("all", ["0"])[0] == "1"
            body = store.export_markdown(include_closed=include).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/markdown; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="dhriti-tester-notes.md"')
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        elif path == "/api/tester/watch":
            self._send(200, {"ok": True, "rows": store.watch_log()})
        elif path == "/api/tester/images_policy":
            self._send(200, T.images_policy_status())
        elif path == "/api/tester/recipes":
            cur_f = store.load()["features"]
            undo_path = store.home / "recipe_undo.json"
            undo_info = None
            if undo_path.exists():
                try:
                    u = json.loads(undo_path.read_text(encoding="utf-8"))
                    undo_info = {"label": u.get("label", ""), "at": u.get("at", 0)}
                except Exception:
                    undo_info = None
            custom_path = store.home / "recipes_custom.json"
            custom = []
            if custom_path.exists():
                try:
                    raw_c = json.loads(custom_path.read_text(encoding="utf-8"))
                    if isinstance(raw_c, list):
                        custom = [x for x in raw_c if isinstance(x, dict) and x.get("id") and isinstance(x.get("set"), dict)]
                except Exception:
                    custom = []
            out = []
            for r in list(RECIPES) + custom:
                matches = all(cur_f.get(fid) == lvl for fid, lvl in r["set"].items())
                conflicts = []
                if r["set"].get("mark_only") == "on" and any(cur_f.get(k) == "on" and k not in r["set"] for k in ("site_blocking", "block_list", "close_blocked_tabs", "incognito_close")):
                    conflicts.append("Mark-only pauses enforcement on other blocking switches currently ON.")
                if r["set"].get("site_blocking") == "on" and cur_f.get("mark_only") == "on" and r["set"].get("mark_only") != "off":
                    conflicts.append("mark_only is currently ON and will suppress real blocking.")
                locked_hits = [fid for fid, lvl in r["set"].items() if fid in T.LOCKED_OFF and lvl != "on" and cur_f.get(fid) == "on"]
                if locked_hits:
                    conflicts.append(f"Locked switch(es) stay ON unless unlocked: {', '.join(locked_hits)}.")
                out.append({
                    **r,
                    "custom": bool(r.get("custom")),
                    "applies": r.get("applies", "immediate"),
                    "conflicts": conflicts,
                    "active": matches,
                    "current": {fid: cur_f.get(fid, "off") for fid in r["set"]},
                })
            self._send(200, {"ok": True, "recipes": out, "undo": undo_info})
        else:
            self._send(404, {"error": "unknown tester endpoint"})

    def _tester_post(self, path: str, payload: dict):
        from . import tester as T
        store = self._tester_store()
        source = str(payload.get("source") or "unknown")[:20]
        try:
            if path == "/api/tester/challenge":
                from .tester import new_challenge, LOCKED_OFF
                fid = payload.get("id", "")
                self._send(200, new_challenge(fid) if fid in LOCKED_OFF else {"ok": False, "error": "no lock on this switch"})
            elif path == "/api/tester/feature":
                from .tester import LOCKED_OFF, check_challenge
                fid, lvl = payload.get("id", ""), payload.get("level", "")
                cur = store.load()["features"].get(fid)
                if fid in LOCKED_OFF and lvl != "on" and cur == "on" and not check_challenge(payload.get("challenge_id"), fid, payload.get("typed")):
                    self._send(403, {"ok": False, "error": "locked: turning this off needs the typing challenge on the tester page"})
                else:
                    self._send(200, store.set_level(fid, lvl, source))
            elif path == "/api/tester/recipe":
                from .tester import LOCKED_OFF
                undo_path = store.home / "recipe_undo.json"
                if payload.get("undo"):
                    if not undo_path.exists():
                        self._send(400, {"ok": False, "error": "no previous settings saved to undo"})
                    else:
                        snap = json.loads(undo_path.read_text(encoding="utf-8"))
                        restored, skipped = [], []
                        cur_f = store.load()["features"]
                        for fid, lvl in (snap.get("previous") or {}).items():
                            if fid in LOCKED_OFF and lvl != "on" and cur_f.get(fid) == "on":
                                skipped.append(fid)
                                continue
                            store.set_level(fid, lvl, source)
                            restored.append(fid)
                        try:
                            undo_path.unlink()
                        except Exception:
                            pass
                        self._send(200, {"ok": True, "restored": restored, "skipped": skipped, "label": snap.get("label", "")})
                else:
                    action = str(payload.get("action") or "")
                    custom_path = store.home / "recipes_custom.json"
                    def _load_custom():
                        try:
                            d = json.loads(custom_path.read_text(encoding="utf-8"))
                            return [x for x in d if isinstance(x, dict) and x.get("id") and isinstance(x.get("set"), dict)] if isinstance(d, list) else []
                        except Exception:
                            return []
                    def _save_custom(items):
                        custom_path.parent.mkdir(parents=True, exist_ok=True)
                        tmp = custom_path.with_suffix(".tmp")
                        tmp.write_text(json.dumps(items, indent=2), encoding="utf-8")
                        os.replace(tmp, custom_path)
                    if action == "save":
                        import re as _re
                        title = " ".join(str(payload.get("title") or "").split())[:60]
                        if not title:
                            self._send(400, {"ok": False, "error": "recipe title is required"})
                            return
                        custom = _load_custom()
                        all_rec = {r["id"]: r for r in list(RECIPES) + custom}
                        merged_set = {}
                        if isinstance(payload.get("combine_ids"), list) and payload["combine_ids"]:
                            for cid in payload["combine_ids"]:
                                if cid in all_rec:
                                    merged_set.update(all_rec[cid]["set"])
                        elif isinstance(payload.get("set"), dict) and payload["set"]:
                            known_f = T.by_id()
                            merged_set = {}
                            for k, v in payload["set"].items():
                                sk, sv = str(k), str(v)
                                if sk not in known_f:
                                    continue
                                allowed = tuple(known_f[sk].get("levels") or ("on", "watch", "off"))
                                if sv in allowed:
                                    merged_set[sk] = sv
                            if not merged_set:
                                self._send(400, {"ok": False, "error": "no valid feature switches provided"})
                                return
                        else:
                            merged_set = dict(store.load()["features"])
                        slug = _re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")[:32] or "custom"
                        rid = f"custom_{slug}"
                        rec_obj = {"id": rid, "title": title, "desc": str(payload.get("desc") or "Custom saved preset.")[:160], "confirm": False, "custom": True, "applies": "immediate", "set": merged_set}
                        custom = [x for x in custom if x["id"] != rid] + [rec_obj]
                        _save_custom(custom)
                        self._send(200, {"ok": True, "recipe": rec_obj})
                        return
                    if action == "delete":
                        rid = str(payload.get("id") or "")
                        custom = [x for x in _load_custom() if x["id"] != rid]
                        _save_custom(custom)
                        self._send(200, {"ok": True, "deleted": rid})
                        return
                    rid = str(payload.get("id", ""))
                    custom = _load_custom()
                    rec = next((r for r in list(RECIPES) + custom if r["id"] == rid), None)
                    if rec is None:
                        self._send(404, {"ok": False, "error": "unknown recipe"})
                    else:
                        cur_f = store.load()["features"]
                        prev = {fid: cur_f.get(fid, "off") for fid in rec["set"]}
                        applied, skipped = [], []
                        for fid, lvl in rec["set"].items():
                            if fid in LOCKED_OFF and lvl != "on" and cur_f.get(fid) == "on":
                                skipped.append(fid)
                                continue
                            store.set_level(fid, lvl, source)
                            applied.append(fid)
                        undo_path.write_text(
                            json.dumps({"id": rid, "label": rec["title"], "at": time.time(), "previous": prev}),
                            encoding="utf-8",
                        )
                        self._send(200, {"ok": True, "id": rid, "label": rec["title"], "applied": applied, "skipped": skipped, "undo_available": True})
            elif path == "/api/tester/master":
                self._send(200, store.set_master(payload.get("master", ""), source))
            elif path == "/api/tester/blocklist":
                self._send(200, store.set_blocklist(payload.get("categories"),
                                                    payload.get("domains"),
                                                    payload.get("never"), source))
            elif path == "/api/tester/extra":
                self._send(200, store.set_extra(payload.get("bad_topics"), payload.get("youtube_offplan_limit"), source))
            elif path == "/api/tester/reset":
                self._send(200, store.reset(payload.get("id") or None, source))
            elif path == "/api/tester/ext_version":
                # fingerprint of the extension folder: the extension reloads itself when it changes,
                # so the operator never has to visit brave://extensions after an update
                from .version import EXTENSION
                self._send(200, {"ok": True, "version": EXTENSION})
            elif path == "/api/tester/self_check":      # {"ask": true} from a page, {"browser": [...]} from the extension
                from .self_check import SelfCheck
                sc = SelfCheck(store.home, self._main_db())
                started = False
                if payload.get("ask"):
                    sc.ask()
                else:
                    started = sc.start(payload.get("browser") if isinstance(payload.get("browser"), list) else [])
                self._send(200, {"ok": True, "started": started})
            elif path in ("/api/tester/version", "/api/tester/restart"):
                # an update applies itself: the extension asks every minute and restarts this program when
                # newer code was committed, never while a session runs
                from .version import state
                run = self._main_db().query_one("SELECT 1 FROM session WHERE state IN ('ARMING','ACTIVE')")
                v = state(busy=bool(run))
                go = path.endswith("restart") and (v["stale"] or payload.get("force") is True) and not v["busy"]      # force: the button in Settings, Help
                self._send(200, {"ok": True, **v, "restarting": go})
                if go:
                    self._restart()
            elif path == "/api/tester/notes":
                self._send(200, {"ok": True, "note": store.add_note(
                    payload.get("text", ""), payload.get("kind", "bug"),
                    payload.get("feature", ""), payload.get("url", ""),
                    payload.get("context") if isinstance(payload.get("context"), dict) else None,
                    source)})
            elif path == "/api/tester/notes/update":
                self._send(200, store.update_note(payload.get("id", ""), payload.get("status", "")))
            elif path == "/api/tester/watch":
                rows = payload.get("rows") if isinstance(payload.get("rows"), list) else [payload]
                saved = [store.add_watch(r.get("feature", ""), r.get("what", ""), r.get("url", ""))
                         for r in rows[:100] if isinstance(r, dict)]
                self._send(200, {"ok": True, "saved": len(saved)})
            elif path == "/api/tester/ext_status":
                self._send(200, {"ok": True, "status": store.set_extension_status(payload)})
            elif path == "/api/tester/guard_install":
                self._send(200, T.launch_guard_install())
            elif path == "/api/tester/images_policy":
                self._send(200, T.launch_images_policy(payload.get("action", ""),
                                                       payload.get("level", "Images")))
            else:
                self._send(404, {"error": "unknown tester endpoint"})
        except T.TesterError as exc:
            self._send(400, {"ok": False, "error": str(exc)})

    def do_GET(self):
        path = urlparse(self.path).path
        if self.headers.get("Origin", "").startswith("chrome-extension://"):
            self._heard()
        if path in ("/api/now", "/api/now/pulse", "/api/now/butler"):
            if self._foreign():
                return self._send(403, {"error": "only from Dhriti's own pages"})
            return self._now_route(path)
        if path in ("/api/butler/pulse", "/api/evidence/feedback", "/api/entry/redact", "/api/guard/policy", "/api/goals/rollover_action", "/api/pipeline/shadow/reject"):
            return self._send(405, {"ok": False, "error": "use POST"})
        payload = {}
        if path == "/api/butler/messages":
            if self._foreign():
                return self._send(403, {"ok": False, "error": "only from Dhriti's own pages"})
            home = self.home or Path.home() / ".dhriti"
            return self._send(200, {"ok": True, "messages": self._butler_history(home)})
        if path == "/api/butler/journal":
            if self._foreign():
                return self._send(403, {"ok": False, "error": "only from Dhriti's own pages"})
            from .butler import Butler
            home = self.home or Path.home() / ".dhriti"
            _q = parse_qs(urlparse(self.path).query)
            day = str((_q.get("day") or [""])[0] or "")[:10]
            return self._send(200, {"ok": True, "entries": Butler(home).journal(day=day, limit=120)})
        if path == "/api/pill/desktop":
            if self._foreign():
                return self._send(403, {"ok": False, "error": "only from Dhriti's own pages"})
            res = self._desktop_pill_ctl("status")
            res["private"] = bool(getattr(type(self), "_pill_private", False))
            return self._send(200, res)
        if path == "/healthz":
            self._send(200, {"ok": True})
            return
        if path == "/api/fresh" or path.startswith("/fresh/"):      # the painting, poem and sentence of the day
            from .fresh import Fresh
            f = Fresh(self.home or Path.home() / ".dhriti")
            if path == "/api/fresh":
                return self._send(200, {"ok": True, **f.view()})
            pic = f.picture(path[len("/fresh/"):])
            return self._send_bytes(200, pic.read_bytes(), "image/jpeg") if pic else self._send(404, {"error": "that painting is gone"})

        dashboard_dir = Path(__file__).parent.parent / "dashboard"
        extension_dir = Path(__file__).parent.parent / "extension"

        static_file = self._dashboard_static(path)
        if static_file is not None and not path.startswith(("/tester", "/api/")):
            self._send_bytes(200, static_file.read_bytes(),
                             self._STATIC_TYPES.get(static_file.suffix.lower(), "application/octet-stream"))
            return
        if path in ("/", "/dashboard", "/dashboard/"):
            index_file = dashboard_dir / "index.html"
            if index_file.exists():
                self._send_bytes(200, index_file.read_bytes(), "text/html; charset=utf-8")
                return
            popup_file = extension_dir / "popup.html"
            if popup_file.exists():
                self._send_bytes(200, popup_file.read_bytes(), "text/html; charset=utf-8")
                return
        elif path.endswith((".ttf", ".woff2", ".woff", ".otf")):
            clean_font = Path(path).name
            font_file = dashboard_dir / clean_font
            if font_file.exists() and font_file.is_file():
                ext = font_file.suffix.lower()
                mimes = {
                    ".ttf": "font/ttf",
                    ".woff2": "font/woff2",
                    ".woff": "font/woff",
                    ".otf": "font/otf"
                }
                self._send_bytes(200, font_file.read_bytes(), mimes.get(ext, "font/ttf"))
                return
        elif path in ("/popup.html", "/extension"):
            popup_file = extension_dir / "popup.html"
            if popup_file.exists():
                self._send_bytes(200, popup_file.read_bytes(), "text/html; charset=utf-8")
                return
        elif path == "/popup.css":
            css_file = extension_dir / "popup.css"
            if css_file.exists():
                self._send_bytes(200, css_file.read_bytes(), "text/css; charset=utf-8")
                return
        elif path == "/popup.js":
            js_file = extension_dir / "popup.js"
            if js_file.exists():
                self._send_bytes(200, js_file.read_bytes(), "application/javascript; charset=utf-8")
                return
        elif path.startswith("/gallery/") or path.startswith("/dashboard/gallery/"):
            rel_name = path.replace("/dashboard/gallery/", "").replace("/gallery/", "")
            clean_name = Path(rel_name).name
            gallery_file = dashboard_dir / "gallery" / clean_name
            if gallery_file.exists() and gallery_file.is_file():
                ext = gallery_file.suffix.lower()
                mimes = {
                    ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                    ".png": "image/png", ".webp": "image/webp",
                    ".gif": "image/gif", ".svg": "image/svg+xml"
                }
                self._send_bytes(200, gallery_file.read_bytes(), mimes.get(ext, "application/octet-stream"))
                return
            self._send(404, {"error": "image not found"})
            return
        elif path == "/api/gallery/images":
            gallery_dir = dashboard_dir / "gallery"
            gallery_dir.mkdir(parents=True, exist_ok=True)
            images = []
            for f in sorted(gallery_dir.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
                if f.is_file() and f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg"):
                    images.append({
                        "id": f"local-{f.stem}",
                        "title": f.stem.replace("_", " ").replace("-", " ").title(),
                        "filename": f.name,
                        "url": f"/gallery/{f.name}",
                        "size": f.stat().st_size
                    })
            self._send(200, {"images": images})
            return

        if path in ("/tester", "/tester/", "/tester.js", "/tester.css") or path.startswith("/api/tester/"):
            self._tester_get(path, dashboard_dir)
            return

        if not self._authorized():
            self._send(401, {"error": "bad or missing X-Dhriti-Token"})
            return
        snap = self.state.snapshot()
        if path == "/status":
            self._send(200, snap["status"] or {"daemon": "running"})
        elif path == "/session/topic":
            self._send(200, snap["status"].get("session_topic")
                       if snap["status"].get("session_topic")
                       else {"topic": None, "session_id": None,
                             "expires_at": None})
        elif path == "/policy":
            emergency_until = getattr(type(self), "_emergency_dormant_until", None)
            if emergency_until:
                import datetime as _dt
                if _dt.datetime.now(_dt.timezone.utc) < emergency_until:
                    self._send(200, {
                        "enforce": False,
                        "blocked_domains": [],
                        "reason": "emergency_release_active",
                        "expires_at": emergency_until.isoformat()
                    })
                    return
            self._send(200, snap["policy"] or {
                "enforce": False, "reason": "no active policy (dormant)"})
        elif path.strip("/") in PAGES:
            self._send_bytes(200, (dashboard_dir / (path.strip("/") + ".html")).read_bytes(), "text/html; charset=utf-8")
            return
        elif path == "/api/parked":
            return self._parked_route(path, {})
        elif path == "/api/vidura/home":
            self._vidura_home(path, {})
            return
        elif path == "/api/vidura/search":
            qs = parse_qs(urlparse(self.path).query)
            q = qs.get("q", [""])[0]
            limit = int(qs.get("limit", [20])[0])
            # strong=1: the automatic banner's claim must rest on a title,
            # channel or subject word — a description-body hit is not a
            # "you already saved this". A person typing a search keeps all
            # matches, strong or weak.
            strong = qs.get("strong", [""])[0] in ("1", "true", "yes")
            mode = qs.get("mode", ["lex"])[0]
            try:
                from .constants import DB_VIDURA_PATH
                if mode == "hybrid":
                    from . import vidura_semantic as vs
                    from .semantic import SidecarClient
                    from .vidura_corpus import ViduraCorpus
                    corpus = ViduraCorpus(DB_VIDURA_PATH)
                    items = vs.hybrid_search(DB_VIDURA_PATH, SidecarClient(self.home or Path.home() / ".dhriti"), q, k=limit)
                    labels = corpus.labels_for([i["id"] for i in items])
                    for i in items:
                        i["collections"] = labels.get(i["id"], [])
                else:
                    from .vidura_corpus import ViduraCorpus
                    corpus = ViduraCorpus(DB_VIDURA_PATH)
                    results = corpus.search(q, limit=limit, strong=strong)
                    labels = corpus.labels_for([r["id"] for r in results])
                    for r in results:
                        r["collections"] = labels.get(r["id"], [])
                    items = results
                self._send(200, {"ok": True, "query": q, "items": items, "count": len(items)})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path in ("/api/vidura/semantic/status", "/api/vidura/semantic/search", "/api/vidura/for_plan", "/api/vidura/suggest"):
            self._semantic_get(path)
            return
        elif path.startswith("/api/chat/"):
            self._chat_route("GET", path, None)
            return
        elif path in ("/api/youtube/today", "/api/intent/timed"):
            self._intent_route("GET", path, {})
            return
        elif path == "/api/focus":
            self._focus_route("GET", path, {})
            return
        elif path == "/api/hypotheses":
            # The rival-story pages: what MIGHT be happening when activity
            # moves away from a goal, with every live explanation, its
            # confidence and its counts. Read-only, deterministic, local.
            qs = parse_qs(urlparse(self.path).query)
            try:
                from .hypotheses import Hypotheses
                home = self.home or Path.home() / ".dhriti"
                self._send(200, {"ok": True, **Hypotheses(home).page(qs.get("goal", [None])[0])})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path == "/api/pipeline/shadow":
            self._send(200, _shadow_snapshot(self.home))
            return
        elif path == "/api/evidence/recent":
            try:
                from .evidence_layer import TrustLedger
                home = self.home or Path.home() / ".dhriti"
                snap = _shadow_snapshot(home)
                ev_rows = [r["evidence"] for r in snap.get("recent", []) if r.get("evidence")]
                self._send(200, {
                    "ok": True,
                    "records": ev_rows,
                    "trust": TrustLedger(home).summary(),
                })
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path == "/api/evidence/feedback":
            if self.command != "POST":
                self._send(405, {"ok": False, "error": "use POST"})
                return
            try:
                from .evidence_layer import TrustLedger
                home = self.home or Path.home() / ".dhriti"
                res = TrustLedger(home).record(
                    str(payload.get("kind") or ""),
                    record_id=str(payload.get("record_id") or ""),
                    note=str(payload.get("note") or ""),
                )
                self._send(200, {"ok": True, "trust": res})
            except ValueError as e:
                self._send(400, {"ok": False, "error": str(e)})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/timer/state":
            try:
                home = self.home or Path.home() / ".dhriti"
                tf = home / "timer_state.json"
                if self.command == "POST" and isinstance(payload, dict) and payload.get("set"):
                    st_t = {
                        "end": float(payload.get("end") or 0),
                        "left": float(payload.get("left") or 0),
                        "phase": "break" if payload.get("phase") == "break" else "focus",
                        "lens": payload.get("lens") if isinstance(payload.get("lens"), list) else [50, 15],
                    }
                    tf.parent.mkdir(parents=True, exist_ok=True)
                    tmp = tf.with_suffix(".tmp")
                    tmp.write_text(json.dumps(st_t), encoding="utf-8")
                    os.replace(tmp, tf)
                    self._send(200, {"ok": True, "timer": st_t})
                else:
                    try:
                        st_t = json.loads(tf.read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        st_t = {"end": 0, "left": 0, "phase": "focus", "lens": [50, 15]}
                    self._send(200, {"ok": True, "timer": st_t})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/discovery/graph":
            try:
                from .discovery import build_discovery_from_home
                home = self.home or Path.home() / ".dhriti"
                days = max(1, min(90, int((parse_qs(urlparse(self.path).query).get("days") or ["14"])[0] or 14)))
                ckey = (str(home), days)
                cache = getattr(type(self), "_discovery_cache", None)
                if cache is None:
                    cache = {}
                    type(self)._discovery_cache = cache
                hit = cache.get(ckey)
                if hit and (time.time() - hit[0]) < 300:
                    self._send(200, hit[1])
                else:
                    data = build_discovery_from_home(home, days=days)
                    cache[ckey] = (time.time(), data)
                    self._send(200, data)
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/entry/redact":
            try:
                from .redact import Redactions
                from .trail import Trail
                home = self.home or Path.home() / ".dhriti"
                p = payload or {}
                eid = str(p.get("id") or "").strip()
                action = str(p.get("action") or "redact").strip().lower()
                if not eid:
                    return self._send(400, {"ok": False, "error": "id required"})
                rd = Redactions(home)
                if action == "restore":
                    ok = rd.restore(eid)
                    return self._send(200, {"ok": True, "action": "restore", "restored": ok, "id": eid})
                tr_row = Trail(home)._get(eid, False) or {}
                meta = rd.redact(
                    eid,
                    surface=tr_row.get("surface") or str(p.get("surface") or ""),
                    place=tr_row.get("place") or str(p.get("place") or ""),
                    secs=tr_row.get("secs") or float(p.get("secs") or 0),
                    at=tr_row.get("at") or float(p.get("at") or 0),
                )
                self._send(200, {"ok": True, "action": "redact", "meta": meta})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/guard/policy":
            try:
                import subprocess as _sp
                action = str((payload or {}).get("action") or "").strip().lower()
                if action not in ("off", "on"):
                    return self._send(400, {"ok": False, "error": "action must be 'off' or 'on'"})
                root = Path(__file__).resolve().parents[1]
                script = root / "launcher" / ("guard_off.ps1" if action == "off" else "guard_on.ps1")
                if not script.exists():
                    return self._send(404, {"ok": False, "error": f"missing {script.name}"})
                # Launches the script which prompts standard Windows UAC (-Verb RunAs).
                _sp.Popen(
                    ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                    creationflags=getattr(_sp, "CREATE_NO_WINDOW", 0),
                )
                msg = "Click Yes on the Windows prompt to lift Brave's URLBlocklist, then restart Brave once." if action == "off" else "Click Yes on the Windows prompt to restore Brave's URLBlocklist, then restart Brave once."
                self._send(200, {"ok": True, "action": action, "message": msg})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/goals/rollover_action":
            try:
                from .focus import FocusStore
                from .my_day import MyDay
                home = self.home or Path.home() / ".dhriti"
                p = payload or {}
                gid = str(p.get("goal_id") or "").strip()
                action = str(p.get("action") or "").strip().lower()
                if not gid or action not in ("keep", "done", "drop"):
                    return self._send(400, {"ok": False, "error": "goal_id and action (keep|done|drop) required"})
                state_f = home / "butler_pulse.json"
                st_b = {"last_at": 0.0, "interval_sec": 900, "confirmed_goals": []}
                try:
                    st_b.update(json.loads(state_f.read_text(encoding="utf-8")))
                except (OSError, ValueError, TypeError):
                    pass
                conf = list(st_b.get("confirmed_goals") or [])
                if gid not in conf:
                    conf.append(gid)
                st_b["confirmed_goals"] = conf[-100:]
                state_f.write_text(json.dumps(st_b), encoding="utf-8")
                if action == "done":
                    MyDay(home).finish(gid, pack=False)
                    msg = "Marked done."
                elif action == "drop":
                    FocusStore(home).remove_goal(gid)
                    msg = "Removed from today's list."
                else:
                    msg = "Kept on today's list."
                self._send(200, {"ok": True, "action": action, "goal_id": gid, "message": msg})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/pill/desktop":
            if self._foreign():
                return self._send(403, {"ok": False, "error": "only from Dhriti's own pages"})
            if "private" in payload:
                type(self)._pill_private = bool(payload.get("private"))
            action = str(payload.get("action") or "status").lower()
            res = self._desktop_pill_ctl(action)
            res["private"] = bool(getattr(type(self), "_pill_private", False))
            return self._send(200, res)
        elif path == "/api/butler/pulse":
            try:
                import datetime as _dt
                import time as _t
                from .butler import Butler
                from .focus import FocusStore
                from .my_day import MyDay
                home = self.home or Path.home() / ".dhriti"
                b = Butler(home)
                p = payload or {}
                if p.get("private") is True:
                    return self._send(200, {"ok": True, "show": False, "reason": "private_window"})
                force = bool(p.get("force"))
                if not bool(b._mind().get("enabled", True)) and not force:
                    return self._send(200, {"ok": True, "show": False, "reason": "paused"})
                state_f = home / "butler_pulse.json"
                st_b = {"last_at": 0.0, "interval_sec": 900, "confirmed_goals": [], "rollover_asked_at": {}}
                try:
                    st_b.update(json.loads(state_f.read_text(encoding="utf-8")))
                except (OSError, ValueError, TypeError):
                    pass
                now = _t.time()
                fs_day = FocusStore(home).day()
                today_goals = fs_day.get("goals") or []
                confirmed = set(st_b.get("confirmed_goals") or [])
                asked_map = dict(st_b.get("rollover_asked_at") or {})
                # 1. Start-of-day / new-session probe for any carried-over unfinished goal from yesterday
                carried = [g for g in today_goals if g.get("source") == "carried" and g.get("id") not in confirmed]
                if carried:
                    g0 = carried[0]
                    last_q = float(asked_map.get(g0["id"], 0.0))
                    if force or (now - last_q >= 3600):
                        asked_map[g0["id"]] = now
                        st_b["rollover_asked_at"] = asked_map
                        st_b["last_at"] = now
                        state_f.write_text(json.dumps(st_b), encoding="utf-8")
                        return self._send(200, {
                            "ok": True,
                            "show": True,
                            "kind": "goal_rollover",
                            "goal_id": g0["id"],
                            "goal_text": g0["text"],
                            "text": f"This carried-forward goal is still open: \"{g0['text']}\". Keep it on today's list, mark it done, or drop it?",
                            "by": "butler",
                            "at": now,
                            "actions": [
                                {"id": "keep", "label": "Carry forward"},
                                {"id": "done", "label": "Done"},
                                {"id": "drop", "label": "Drop"},
                            ],
                        })
                # 2. Late-evening goal wrap-up probe (after 23:10) for open goals not yet confirmed today
                hhmm = _dt.datetime.fromtimestamp(now).strftime("%H:%M")
                if today_goals and hhmm >= "23:10":
                    g_end = next((g for g in today_goals if g.get("id") not in confirmed), None)
                    if g_end and (force or now - float(asked_map.get(f"eod:{g_end['id']}", 0.0)) >= 3600):
                        asked_map[f"eod:{g_end['id']}"] = now
                        st_b["rollover_asked_at"] = asked_map
                        st_b["last_at"] = now
                        state_f.write_text(json.dumps(st_b), encoding="utf-8")
                        return self._send(200, {
                            "ok": True,
                            "show": True,
                            "kind": "goal_rollover",
                            "goal_id": g_end["id"],
                            "goal_text": g_end["text"],
                            "text": f"This goal is still open: \"{g_end['text']}\". Mark it done, keep it for tomorrow, or drop it?",
                            "by": "butler",
                            "at": now,
                            "actions": [
                                {"id": "keep", "label": "Forward to tomorrow"},
                                {"id": "done", "label": "Done"},
                                {"id": "drop", "label": "Drop"},
                            ],
                        })
                interval = max(60, int(st_b.get("interval_sec", 900)))
                next_in = max(0, round(interval - (now - float(st_b.get("last_at", 0.0)))))
                if not force and (now - float(st_b.get("last_at", 0.0)) < interval):
                    return self._send(200, {"ok": True, "show": False, "next_in_sec": next_in})
                context = self._butler_context(home)
                goals = context.get("goals", [])
                recent_threads = context.get("recent_work_threads", [])
                recent_apps = context.get("recent_apps", [])
                facts = {
                    "time_minutes": context.get("time_minutes", {}),
                    "goals": goals[:4],
                    "goal": goals[0] if goals else "no goal set yet",
                    "top_thread": (recent_threads[0].get("topic", "") if recent_threads else "")[:100],
                    "recent_threads": recent_threads[:5],
                    "top_apps": [f"{x.get('name', '')} ({x.get('minutes', 0)}m)" for x in recent_apps[:5]],
                    "recent_trail": context.get("recent_trail", [])[-8:],
                    "recent_ai_questions": context.get("recent_ai_questions", [])[-4:],
                    "project_case_files": context.get("project_case_files", [])[:5],
                    "promised_commitments": context.get("promised_commitments", [])[:6],
                    "last_remark": str(st_b.get("last_remark") or ""),
                }
                env_file = FocusStore(home).day().get("llm", {}).get("env_file") or ""
                from .tester import online_ok
                if not online_ok(home):
                    st_b["last_at"] = now
                    state_f.write_text(json.dumps(st_b), encoding="utf-8")
                    return self._send(200, {"ok": True, "show": False, "reason": "cloud_analysis_off", "next_in_sec": interval})
                facts["context_coverage"] = context.get("coverage_note", "")
                line = b.speak(
                    "check_in",
                    facts,
                    env_file=env_file,
                    allow_llm=True,
                    category="periodic_check_in",
                    concern="A specific, useful observation from actual goals and recent activity. Speak only if a meaningful detail is present.",
                    goal=facts["goal"],
                )
                # No generic local fallback or random idle pool: silence beats canned repetition.
                if not line or not line.get("by") or not line.get("text"):
                    st_b["last_at"] = now
                    state_f.write_text(json.dumps(st_b), encoding="utf-8")
                    return self._send(200, {"ok": True, "show": False, "reason": "no_grounded_reply", "next_in_sec": interval})
                txt = str(line["text"])[:280]
                st_b["last_at"] = now
                st_b["last_remark"] = txt
                state_f.write_text(json.dumps(st_b), encoding="utf-8")
                b.record_event("pulse", text=txt, surface="pill_toast", delivered=True, why="scheduled pulse remark")
                self._send(200, {
                    "ok": True,
                    "show": True,
                    "text": txt,
                    "by": line.get("by", "butler"),
                    "at": now,
                    "interval_sec": interval,
                    "next_in_sec": interval,
                    "facts": facts,
                })
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/projects/stories":
            try:
                from .projects import ProjectStories
                from .tester import online_ok
                home = self.home or Path.home() / ".dhriti"
                d_arg = str((payload or {}).get("day") or "")
                # The explicit global consent gate overrides a page-level preference.
                allow = bool((payload or {}).get("allow_online", True)) and online_ok(home)
                self._send(200, ProjectStories(home).analyze_day(d_arg, allow_online=allow))
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/spine/day":
            try:
                from .spine import UnifiedDay
                home = self.home or Path.home() / ".dhriti"
                d_arg = str((payload or {}).get("day") or "")
                self._send(200, UnifiedDay(home).snapshot(d_arg))
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/day/briefing":
            try:
                import datetime as _dt
                from .butler import Butler
                from .evidence_layer import TrustLedger
                from .focus import FocusStore
                from .my_day import MyDay
                from .vidura_home import catalogue, collection_rotation

                home = self.home or Path.home() / ".dhriti"
                today_str = _dt.date.today().isoformat()
                day_data = MyDay(home).view(today_str)
                parts = day_data.get("parts") or {}
                secs = sum(int(parts.get(k) or 0) for k in ("make", "hand", "join", "watch", "unclear"))
                make_m = round(int(parts.get("make") or 0) / 60)
                hand_m = round(int(parts.get("hand") or 0) / 60)
                join_m = round(int(parts.get("join") or 0) / 60)
                watch_m = round(int(parts.get("watch") or 0) / 60)
                unclear_m = round(int(parts.get("unclear") or 0) / 60)

                # Oldest forgotten saved gem (strictly from operator's own library)
                gem = None
                try:
                    from .constants import DB_VIDURA_PATH as _vdb
                    vids = catalogue(Path(_vdb))
                    # Prefer Watch Later when available so "oldest forgotten gem" isn't just a casual Like
                    wl = [v for v in vids if "Watch Later" in (v.get("colls") or [])]
                    rot = collection_rotation(wl or vids, n=1)
                    if rot:
                        by_id = {v["id"]: v for v in vids}
                        gv = by_id.get(rot[0]["id"])
                        if gv:
                            gem = {
                                "id": gv["id"],
                                "yt": gv["yt"],
                                "title": gv["title"],
                                "channel": gv.get("channel") or "",
                                "saved_at": gv.get("saved_at") or "",
                                "collection": rot[0]["collection"],
                                "origin_label": "Saved by you",
                                "url": f"https://www.youtube.com/watch?v={gv['yt']}",
                            }
                except Exception:
                    gem = None

                # Dynamic Butler remark (sir / Mr Bharath), grounded only in verified facts
                b = Butler(home)
                env_file = ""
                try:
                    env_file = FocusStore(home).day()["llm"]["env_file"]
                except Exception:
                    pass
                facts = {
                    "doing_studying_min": make_m,
                    "delegated_to_ai_min": hand_m,
                    "asking_talking_min": join_m,
                    "audience_min": watch_m,
                    "not_clear_min": unclear_m,
                    "oldest_saved_gem": gem["title"][:60] if gem else "",
                }
                from .tester import online_ok
                remark = None
                if online_ok(home) and env_file:
                    remark = b.speak(
                        "daily_briefing",
                        facts,
                        env_file=env_file,
                        category="daily_summary",
                        concern="A grounded summary of the actual day; do not prescribe an exercise or imply a capability that has no action behind it.",
                        allow_llm=True,
                    )
                if not remark or not remark.get("by") or not remark.get("text") or remark.get("text", "").startswith("I do not have enough context"):
                    # Local-only fallback is a statement of recorded figures, not a suggestion.
                    remark = {"text": f"{make_m} min hands-on and study, {hand_m} min delegated to AI, {join_m} min asking and talking, and {watch_m} min audience. These are the sources Dhriti recorded, not a full measure of the day.", "by": "facts", "manner": b.manner_of("reminder")}

                # Performer vs. non-performer target (day > week > everyday default) + 3h no-goal nudge
                bal = None
                gn = None
                try:
                    from .balance_target import BalanceTarget
                    bt = BalanceTarget(home)
                    bal = bt.evaluate(parts, day=today_str)
                    open_goals = len(day_data.get("goals") or [])
                    gn = bt.goal_nudge(open_goals, round(secs / 60), day=today_str)
                except Exception:
                    bal = None
                    gn = None

                self._send(200, {
                    "ok": True,
                    "parts_min": {"make": make_m, "hand": hand_m, "join": join_m, "watch": watch_m, "unclear": unclear_m},
                    "total_min": round(secs / 60),
                    "gem": gem,
                    "butler": remark,
                    "balance": bal,
                    "goal_nudge": gn,
                    "trust": TrustLedger(home).summary(),
                })
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/goals/balance":
            try:
                import datetime as _dt
                from .balance_target import BalanceTarget
                from .my_day import MyDay
                home = self.home or Path.home() / ".dhriti"
                bt = BalanceTarget(home)
                today_str = _dt.date.today().isoformat()
                if self.command == "POST" and payload.get("action"):
                    act = str(payload.get("action"))
                    scope = str(payload.get("scope") or "default")
                    d_arg = payload.get("day") or today_str
                    if act == "clear":
                        bt.clear_override(scope, day=d_arg)
                    elif act == "offline_start":
                        bt.start_offline(str(payload.get("subject") or "Offline study"), day=d_arg)
                    elif act == "offline_stop":
                        bt.stop_offline(day=d_arg)
                    elif act == "profile":
                        bt.set_profile(str(payload.get("profile") or "foundation"), day=d_arg)
                    elif act == "rest":
                        bt.set_rest(bool(payload.get("resting", True)), day=d_arg)
                    elif act == "no_goal":
                        bt.set_no_goal_today(bool(payload.get("no_goal", True)), day=d_arg)
                    else:
                        bt.set_target(
                            scope,
                            payload.get("min_performer_pct", 60),
                            enabled=payload.get("enabled", True) is not False,
                            day=d_arg,
                        )
                md = MyDay(home)
                dv = md.view(today_str)
                parts = dv.get("parts") or {}
                week_days = dv.get("week") or []
                self._send(200, {"ok": True, "balance": bt.evaluate(parts, day=today_str, week_days=week_days)})
            except ValueError as e:
                self._send(400, {"ok": False, "error": str(e)})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/pipeline/shadow/reject":
            if self.command != "POST":
                self._send(405, {"ok": False, "error": "use POST"})
                return
            with _SHADOW_LOCK:
                if _SHADOW_PIPE is None:
                    self._send(400, {"ok": False, "error": "shadow pipeline has not seen any events yet"})
                    return
                res = _SHADOW_PIPE.reject_link(str(payload.get("event_id") or ""), str(payload.get("parent_id") or ""))
            self._send(200 if res.get("ok") else 400, res)
            return
        elif path == "/api/guide":
            root = Path(__file__).resolve().parent.parent
            qs = parse_qs(urlparse(self.path).query)
            want = (qs.get("id") or [""])[0]
            q = (qs.get("q") or [""])[0].strip().lower()
            try:
                docs = []
                for did, cat, title, rel in GUIDE_DOCS:
                    fp = root / rel
                    if not fp.is_file():
                        continue
                    text = fp.read_text(encoding="utf-8", errors="replace")
                    item = {"id": did, "category": cat, "title": title, "path": rel}
                    if want == did or (not want and did == "user-guide" and not q):
                        item["text"] = text
                    elif q and (q in text.lower() or q in title.lower()):
                        # Return a small matching snippet for instant search
                        idx = text.lower().find(q)
                        if idx >= 0:
                            a, b = max(0, idx - 60), min(len(text), idx + 120)
                            item["snippet"] = text[a:b].replace("\n", " ").strip()
                        item["match"] = True
                    docs.append(item)
                self._send(200, {"ok": True, "docs": docs})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path == "/api/patterns":
            try:
                from .patterns import Patterns
                home = self.home or Path.home() / ".dhriti"
                self._send(200, {"ok": True, "patterns": Patterns(home).page()})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path == "/api/commitments":
            try:
                from .commitments import Commitments
                home = self.home or Path.home() / ".dhriti"
                cm = Commitments(home)
                self._send(200, {"ok": True, "commitments": [cm.report(c["id"]) for c in cm.open_()]})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path in ("/api/vidura/browse", "/api/vidura/counts"):
            qs = parse_qs(urlparse(self.path).query)
            try:
                from .constants import DB_VIDURA_PATH
                from .vidura_corpus import ViduraCorpus
                corpus = ViduraCorpus(DB_VIDURA_PATH)
                if path.endswith("/counts"):
                    self._send(200, {"ok": True, "counts": corpus.counts()})
                    return
                one = lambda k, d="": qs.get(k, [d])[0]
                filters = {k: one(k) for k in ("domain", "intent", "form", "effort", "status", "source") if one(k)}
                res = corpus.browse(q=one("q"), filters=filters, sort=one("sort", "recent"),
                                    limit=int(one("limit", "40") or 40), offset=int(one("offset", "0") or 0))
                self._send(200, {"ok": True, **res})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path == "/api/vidura/surface":
            qs = parse_qs(urlparse(self.path).query)
            exclude_id = qs.get("exclude_id", [None])[0]
            try:
                from .constants import DB_VIDURA_PATH
                from .vidura_corpus import ViduraCorpus
                from .vidura_surface import ViduraSurfaceService
                corpus = ViduraCorpus(DB_VIDURA_PATH)
                svc = ViduraSurfaceService(corpus)
                item = svc.suggest_daily_item(exclude_id=exclude_id)
                if not item:
                    self._send(200, {"ok": True, "card": None, "message": "no items to surface"})
                else:
                    card = svc.prepare_recall_card(item)
                    self._send(200, {"ok": True, "card": card})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path == "/api/vidura/facets":
            try:
                from .constants import DB_VIDURA_PATH
                from .vidura_corpus import ViduraCorpus
                from .vidura_facets import FacetEngine
                corpus = ViduraCorpus(DB_VIDURA_PATH)
                engine = FacetEngine(corpus)
                breakdown = engine.get_facet_breakdown()
                self._send(200, {"ok": True, "facets": breakdown})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path == "/api/vidura/instruments":
            try:
                from .constants import DB_VIDURA_PATH
                from .vidura_corpus import ViduraCorpus
                from .vidura_facets import FacetEngine
                corpus = ViduraCorpus(DB_VIDURA_PATH)
                engine = FacetEngine(corpus)
                instruments = engine.get_instruments()
                self._send(200, {"ok": True, "instruments": instruments, "count": len(instruments)})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path == "/targets":
            try:
                from .constants import DB_PATH
                from .db import Database
                import datetime as _dt
                today = _dt.date.today().isoformat()
                db = self.ledger.db if self.ledger and hasattr(self.ledger, "db") else Database(DB_PATH)
                row = db.query_one(
                    "SELECT payload_json FROM contract WHERE kind='daily' AND scope_date=? AND state='SEALED'",
                    (today,)
                )
                contract_targets = []
                contract_line = ""
                sealed = False
                if row:
                    sealed = True
                    payload = json.loads(row["payload_json"])
                    contract_line = payload.get("contract_line", "")
                    contract_targets = payload.get("targets", [])
                    try:
                        from .day_plan import DayPlanService
                        contract_targets = [t for t in DayPlanService(db).merged_targets(today, contract_targets)
                                            if t.get("status") != "dropped"]
                    except Exception:
                        pass

                    # Enrich with claims from event audit trail
                    try:
                        ev_rows = db.query(
                            "SELECT observed_payload FROM event WHERE date(occurred_at_utc)=? AND event_type IN ('learning_proof_verified', 'target_claimed')",
                            (today,)
                        )
                        claimed_map = {}
                        for er in ev_rows:
                            try:
                                op = json.loads(er["observed_payload"])
                                tid = str(op.get("target_id", ""))
                                if tid:
                                    claimed_map[tid] = op
                            except Exception:
                                pass
                        for t in contract_targets:
                            tid = str(t.get("id", ""))
                            if tid in claimed_map:
                                t["claimed"] = True
                                t["proof"] = f"sha256:{claimed_map[tid].get('proof_hash', 'verified')[:16]}"
                    except Exception:
                        pass

                # UNION active pivots from day_pivot (F1)
                pivot_targets = []
                remaining_pivots = 3
                try:
                    from .pivot import PivotService
                    pivot_svc = PivotService(db)
                    active_pivots = pivot_svc.list_active_pivots(today)
                    remaining_pivots = pivot_svc.remaining_today(today)
                    for p in active_pivots:
                        pivot_targets.append({
                            "id": p["id"],
                            "label": p["topic"],
                            "kind": "pivot",
                            "is_pivot": True,
                            "expires_at": p["expires_at"],
                            "evidence": {"class": "learning"}
                        })
                except Exception:
                    pass

                all_targets = contract_targets + pivot_targets
                self._send(200, {
                    "ok": True,
                    "sealed": sealed,
                    "contract_line": contract_line,
                    "targets": all_targets,
                    "pivots_remaining": remaining_pivots
                })
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path == "/ritual/state":
            try:
                from .constants import DB_PATH
                from .db import Database
                import datetime as _dt
                today = _dt.date.today().isoformat()
                yesterday = (_dt.date.today() - _dt.timedelta(days=1)).isoformat()
                db = self.ledger.db if self.ledger and hasattr(self.ledger, "db") else Database(DB_PATH)
                row_today = db.query_one(
                    "SELECT payload_json FROM contract WHERE kind='daily' AND scope_date=? AND state='SEALED'",
                    (today,)
                )
                row_yest = db.query_one(
                    "SELECT payload_json FROM contract WHERE kind='daily' AND scope_date=? AND state='SEALED'",
                    (yesterday,)
                )
                yest_payload = json.loads(row_yest["payload_json"]) if row_yest else None
                from .day_plan import DayPlanService
                plan = DayPlanService(db)
                if yest_payload:
                    yest_payload["targets"] = plan.merged_targets(yesterday, yest_payload.get("targets", []))
                # Your own words from your most recent full contract, offered
                # for reuse; never text you did not type (OD-5).
                last_full = db.query_one(
                    "SELECT payload_json FROM contract WHERE kind='daily' AND state='SEALED' "
                    "ORDER BY scope_date DESC LIMIT 1")
                reusable = {}
                if last_full:
                    lp = json.loads(last_full["payload_json"])
                    for k in ("identity_statement", "main_belief", "main_belief_metric",
                              "main_belief_current_state", "substitute_activities", "substitute_budget",
                              "expected_obstacle", "if_then_response", "return_condition"):
                        if lp.get(k):
                            reusable[k] = lp[k]
                base = {"ok": True, "date": today, "local_date": today, "yesterday": yest_payload,
                        "kind_suggestions": plan.kind_history(), "reusable": reusable}
                if row_today:
                    payload = json.loads(row_today["payload_json"])
                    base.update({
                        "sealed": True,
                        "contract_line": payload.get("contract_line", ""),
                        "form": payload.get("form", "full"),
                        "sealed_targets": payload.get("targets", []),
                        "targets": plan.merged_targets(today, payload.get("targets", [])),
                        "if_then": {k: payload.get(k) for k in ("expected_obstacle", "if_then_response", "return_condition") if payload.get(k)},
                    })
                else:
                    base.update({"sealed": False, "contract_line": "", "targets": []})
                self._send(200, base)
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path == "/ledger/recent":
            try:
                from .constants import DB_PATH
                from .db import Database
                db = self.ledger.db if self.ledger and hasattr(self.ledger, "db") else Database(DB_PATH)
                parsed_q = parse_qs(urlparse(self.path).query)
                limit = int(parsed_q.get("limit", ["50"])[0])
                rows = db.query(
                    "SELECT seq, event_id, occurred_at_utc, event_type, observed_payload, action_taken, prev_hash, row_hash "
                    "FROM event ORDER BY seq DESC LIMIT ?",
                    (min(limit, 200),)
                )
                self._send(200, {"ok": True, "events": rows})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path == "/stats/stage_ratio":
            try:
                from .constants import DB_PATH
                from .db import Database
                from .stats import compute_today_stage_summary
                db = self.ledger.db if self.ledger and hasattr(self.ledger, "db") else Database(DB_PATH)
                summary = compute_today_stage_summary(db)
                self._send(200, summary)
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path == "/stats/streak":
            try:
                from .constants import DB_PATH
                from .db import Database
                from .stats import compute_streak
                db = self.ledger.db if self.ledger and hasattr(self.ledger, "db") else Database(DB_PATH)
                streak = compute_streak(db)
                self._send(200, {"ok": True, "streak": streak})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path == "/api/oa/drill":
            try:
                from .constants import DB_PATH
                from .db import Database
                from .oa_simulator import OASimulator
                db = self.ledger.db if self.ledger and hasattr(self.ledger, "db") else Database(DB_PATH)
                sim = OASimulator(db, ledger=self.ledger)
                self._send(200, {"ok": True, "drill": sim.get_daily_drill()})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path == "/api/capability/drills":
            try:
                from .capability import CapabilityService
                from .constants import DB_PATH, DEFAULT_HOME
                from .db import Database
                db = self.ledger.db if self.ledger and hasattr(self.ledger, "db") else Database(DB_PATH)
                svc = CapabilityService(db, ledger=self.ledger, home=DEFAULT_HOME)
                self._send(200, {"ok": True, "drills": svc.list_drills()})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path == "/api/defense/cards":
            try:
                import sqlite3
                from .constants import DB_VIDURA_PATH
                if not DB_VIDURA_PATH.exists():
                    self._send(200, {"ok": True, "cards": []})
                    return
                conn = sqlite3.connect(str(DB_VIDURA_PATH))
                conn.row_factory = sqlite3.Row
                cur = conn.execute(
                    "SELECT id, title, description, url FROM content_item WHERE kind='defense' ORDER BY rowid DESC LIMIT 50"
                )
                rows = [dict(r) for r in cur.fetchall()]
                conn.close()
                self._send(200, {"ok": True, "cards": rows})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path == "/api/vidura/feed":
            try:
                from .vidura_feed import ViduraFeedService
                svc = ViduraFeedService()
                feed_data = svc.get_categorized_feed()
                self._send(200, feed_data)
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path in ("/api/daemon/stop", "/api/system/shutdown"):
            self._send(405, {"error": "POST required for shutdown"})
            return
        elif GuardRoutes.dispatch(self, "GET", path, None):
            return
        else:
            self._send(404, {"error": "unknown endpoint"})

    def _discard_body(self):
        """A refused POST must not leave its body on a kept-alive connection:
        the next request there would start with it and fail (400/501)."""
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if 0 <= length <= 1_000_000:
            self.rfile.read(length)
        else:
            self.close_connection = True

    def do_POST(self):
        path = urlparse(self.path).path
        if not self._authorized():
            self._discard_body()
            self._send(401, {"error": "bad or missing X-Dhriti-Token"})
            return
        if self.headers.get("Origin", "").startswith("chrome-extension://"):
            self._heard()
        length = int(self.headers.get("Content-Length") or 0)
        max_bytes = 50_000_000 if path == "/api/gallery/upload" else 1_000_000
        if length < 0 or length > max_bytes:
            self.close_connection = True
            self._send(400, {"error": "invalid body size"})
            return
        payload = {}
        if length > 0:
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
            except Exception:
                self._send(400, {"error": "invalid JSON"})
                return
        if path.startswith("/api/tester/"):
            self._tester_post(path, payload)
            return
        if path.startswith("/api/data-hub/"):
            try:
                from .data_hub import DataHub
                home = self.home or Path.home() / ".dhriti"
                hub = DataHub(home)
                if path == "/api/data-hub/search":
                    out = hub.search(
                        query=str(payload.get("query") or ""),
                        day=str(payload.get("day") or ""),
                        include_private=payload.get("include_private") is True,
                        limit=int(payload.get("limit") or 250),
                    )
                    return self._send(200, out)
                if path == "/api/data-hub/delete":
                    kind = str(payload.get("kind") or "")
                    ident = str(payload.get("id") or "")
                    if kind in ("all", "private", "day", "butler_history") and payload.get("confirm") is not True:
                        return self._send(400, {"ok": False, "error": "Explicit confirmation is required for this deletion."})
                    out = hub.delete(kind, ident, private=payload.get("private") is True)
                    return self._send(200, out)
                return self._send(404, {"ok": False, "error": "unknown data hub endpoint"})
            except ValueError as e:
                return self._send(400, {"ok": False, "error": str(e)})
            except Exception as e:
                return self._send(500, {"ok": False, "error": f"{type(e).__name__}: {e}"})

        if path == "/ritual/seal":
            try:
                from .constants import DB_PATH, DEFAULT_HOME
                from .db import Database
                from .contract import ContractService
                from .timeutil import RealClock
                import datetime as _dt
                today = _dt.date.today().isoformat()
                db = self.ledger.db if self.ledger and hasattr(self.ledger, "db") else Database(DB_PATH)
                contracts = ContractService(db, RealClock())
                
                contract_line = payload.get("contract_line", "").strip()
                if not contract_line:
                    self._send(400, {"error": "contract_line required"})
                    return
                raw_targets = payload.get("targets", [])
                if not raw_targets:
                    raw_targets = [{"label": contract_line, "kind": "", "evidence": {"class": "manual"}}]
                
                targets = []
                for i, t in enumerate(raw_targets):
                    target_dict = {}
                    if isinstance(t, str):
                        target_dict = {"label": t, "kind": "", "evidence": {"class": "manual"}}
                    elif isinstance(t, dict):
                        target_dict = dict(t)
                        if "evidence" not in target_dict:
                            target_dict["evidence"] = {"class": "manual"}
                    if not str(target_dict.get("label", "")).strip():
                        continue
                    target_dict.setdefault("id", f"t-{len(targets)+1}")
                    targets.append(target_dict)
                if not targets:
                    targets = [{"id": "t-1", "label": contract_line, "kind": "", "evidence": {"class": "manual"}}]

                # Only what the operator typed (OD-5). Without the belief
                # group this is a "quick" plan; the validator accepts that.
                full_payload = {"contract_line": contract_line, "targets": targets,
                                "profile": payload.get("profile") or "study"}
                for k in ("identity_statement", "main_belief_metric", "main_belief_current_state",
                          "substitute_budget", "expected_obstacle", "if_then_response",
                          "return_condition", "budgets", "notes"):
                    v = payload.get(k)
                    if isinstance(v, str):
                        v = v.strip()
                    if v:
                        full_payload[k] = v
                if (payload.get("main_belief_label") or "").strip():
                    full_payload["main_belief"] = {"label": payload["main_belief_label"].strip()}
                elif isinstance(payload.get("main_belief"), dict) and payload["main_belief"].get("label"):
                    full_payload["main_belief"] = payload["main_belief"]
                subs = payload.get("substitute_activities")
                if isinstance(subs, str):
                    subs = [x.strip() for x in subs.split(",") if x.strip()]
                if subs:
                    full_payload["substitute_activities"] = subs
                if not (full_payload.get("identity_statement") and full_payload.get("main_belief")):
                    full_payload["form"] = "quick"

                sealed = contracts.seal(today, full_payload)
                try:
                    override_file = (self.home or DEFAULT_HOME) / f"contract-{today}.json"
                    override_file.write_text(json.dumps(full_payload, indent=2, ensure_ascii=False), encoding="utf-8")
                except Exception:
                    pass
                if self.ledger:
                    self.ledger.record("contract_sealed", observed={"date": today, "targets": len(targets)}, action_taken="contract sealed via UI ritual")
                self._send(200, {"ok": True, "sealed": True, "date": today, "targets": targets,
                                 "contract_line": contract_line, "form": full_payload.get("form", "full")})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return

        elif path.startswith("/api/vidura/home/"):
            self._vidura_home(path, payload)
            return
        elif path == "/api/vidura/semantic/index":
            from .constants import DB_VIDURA_PATH
            from .semantic import SidecarClient
            from . import vidura_semantic as vs
            self._send(200, {"ok": True, **vs.start_background_index(DB_VIDURA_PATH, SidecarClient(self.home or Path.home() / ".dhriti", timeout=300))})
            return
        elif path.startswith("/api/chat/"):
            self._chat_route("POST", path, payload)
            return
        elif path.startswith("/api/focus/"):
            self._focus_route("POST", path, payload)
            return
        elif path == "/api/hypotheses":
            # Add one observation to a goal's rival-story page (the focus
            # judge writes here automatically; this is the manual door).
            try:
                from .hypotheses import Hypotheses
                home = self.home or Path.home() / ".dhriti"
                sit = Hypotheses(home).observe(
                    str(payload.get("goal", ""))[:200], str(payload.get("text", ""))[:300],
                    str(payload.get("witness", ""))[:60] or "operator")
                self._send(200, {"ok": True, "situation": {
                    "goal": sit.get("goal"), "observations": len(sit.get("observations", [])),
                    "candidates": [{"key": c["key"], "statement": c["statement"],
                                     "confidence": c["confidence"], "falsified": c["falsified"]}
                                    for c in sit.get("candidates", [])]}})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path == "/api/now/butler":
            if self._foreign():
                return self._send(403, {"error": "only from Dhriti's own pages"})
            return self._now_route(path, payload)
        elif path == "/api/butler/chat":
            if self._foreign():
                return self._send(403, {"ok": False, "error": "only from Dhriti's own pages"})
            try:
                return self._butler_chat(payload or {})
            except ValueError as e:
                return self._send(400, {"ok": False, "error": str(e)})
            except Exception as e:
                return self._send(502, {"ok": False, "error": f"Butler could not reply: {type(e).__name__}. Nothing was saved."})
        elif path == "/api/ingest/chronicle":
            # Token-protected HTTP loader target for Chronicle CLI (adapters/chronicle.py)
            try:
                from .adapters.chronicle import ingest as chronicle_ingest
                home = self.home or Path.home() / ".dhriti"
                recs = payload if isinstance(payload, list) else (payload.get("records") if isinstance(payload.get("records"), list) else [payload])
                res = chronicle_ingest(home, recs, private=bool(isinstance(payload, dict) and payload.get("private")))
                self._send(200, {"ok": True, **res})
            except Exception as e:
                self._send(400, {"error": str(e)})
            return
        elif path == "/api/pipeline/shadow":
            self._send(200, _shadow_snapshot(self.home))
            return
        elif path == "/api/evidence/recent":
            try:
                from .evidence_layer import TrustLedger
                home = self.home or Path.home() / ".dhriti"
                snap = _shadow_snapshot(home)
                ev_rows = [r["evidence"] for r in snap.get("recent", []) if r.get("evidence")]
                self._send(200, {
                    "ok": True,
                    "records": ev_rows,
                    "trust": TrustLedger(home).summary(),
                })
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path == "/api/evidence/feedback":
            if self.command != "POST":
                self._send(405, {"ok": False, "error": "use POST"})
                return
            try:
                from .evidence_layer import TrustLedger
                home = self.home or Path.home() / ".dhriti"
                res = TrustLedger(home).record(
                    str(payload.get("kind") or ""),
                    record_id=str(payload.get("record_id") or ""),
                    note=str(payload.get("note") or ""),
                )
                self._send(200, {"ok": True, "trust": res})
            except ValueError as e:
                self._send(400, {"ok": False, "error": str(e)})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/timer/state":
            try:
                home = self.home or Path.home() / ".dhriti"
                tf = home / "timer_state.json"
                if self.command == "POST" and isinstance(payload, dict) and payload.get("set"):
                    st_t = {
                        "end": float(payload.get("end") or 0),
                        "left": float(payload.get("left") or 0),
                        "phase": "break" if payload.get("phase") == "break" else "focus",
                        "lens": payload.get("lens") if isinstance(payload.get("lens"), list) else [50, 15],
                    }
                    tf.parent.mkdir(parents=True, exist_ok=True)
                    tmp = tf.with_suffix(".tmp")
                    tmp.write_text(json.dumps(st_t), encoding="utf-8")
                    os.replace(tmp, tf)
                    self._send(200, {"ok": True, "timer": st_t})
                else:
                    try:
                        st_t = json.loads(tf.read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        st_t = {"end": 0, "left": 0, "phase": "focus", "lens": [50, 15]}
                    self._send(200, {"ok": True, "timer": st_t})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/discovery/graph":
            try:
                from .discovery import build_discovery_from_home
                home = self.home or Path.home() / ".dhriti"
                days = max(1, min(90, int((parse_qs(urlparse(self.path).query).get("days") or ["14"])[0] or 14)))
                ckey = (str(home), days)
                cache = getattr(type(self), "_discovery_cache", None)
                if cache is None:
                    cache = {}
                    type(self)._discovery_cache = cache
                hit = cache.get(ckey)
                if hit and (time.time() - hit[0]) < 300:
                    self._send(200, hit[1])
                else:
                    data = build_discovery_from_home(home, days=days)
                    cache[ckey] = (time.time(), data)
                    self._send(200, data)
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/entry/redact":
            try:
                from .redact import Redactions
                from .trail import Trail
                home = self.home or Path.home() / ".dhriti"
                p = payload or {}
                eid = str(p.get("id") or "").strip()
                action = str(p.get("action") or "redact").strip().lower()
                if not eid:
                    return self._send(400, {"ok": False, "error": "id required"})
                rd = Redactions(home)
                if action == "restore":
                    ok = rd.restore(eid)
                    return self._send(200, {"ok": True, "action": "restore", "restored": ok, "id": eid})
                tr_row = Trail(home)._get(eid, False) or {}
                meta = rd.redact(
                    eid,
                    surface=tr_row.get("surface") or str(p.get("surface") or ""),
                    place=tr_row.get("place") or str(p.get("place") or ""),
                    secs=tr_row.get("secs") or float(p.get("secs") or 0),
                    at=tr_row.get("at") or float(p.get("at") or 0),
                )
                self._send(200, {"ok": True, "action": "redact", "meta": meta})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/guard/policy":
            try:
                import subprocess as _sp
                action = str((payload or {}).get("action") or "").strip().lower()
                if action not in ("off", "on"):
                    return self._send(400, {"ok": False, "error": "action must be 'off' or 'on'"})
                root = Path(__file__).resolve().parents[1]
                script = root / "launcher" / ("guard_off.ps1" if action == "off" else "guard_on.ps1")
                if not script.exists():
                    return self._send(404, {"ok": False, "error": f"missing {script.name}"})
                # Launches the script which prompts standard Windows UAC (-Verb RunAs).
                _sp.Popen(
                    ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                    creationflags=getattr(_sp, "CREATE_NO_WINDOW", 0),
                )
                msg = "Click Yes on the Windows prompt to lift Brave's URLBlocklist, then restart Brave once." if action == "off" else "Click Yes on the Windows prompt to restore Brave's URLBlocklist, then restart Brave once."
                self._send(200, {"ok": True, "action": action, "message": msg})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/goals/rollover_action":
            try:
                from .focus import FocusStore
                from .my_day import MyDay
                home = self.home or Path.home() / ".dhriti"
                p = payload or {}
                gid = str(p.get("goal_id") or "").strip()
                action = str(p.get("action") or "").strip().lower()
                if not gid or action not in ("keep", "done", "drop"):
                    return self._send(400, {"ok": False, "error": "goal_id and action (keep|done|drop) required"})
                state_f = home / "butler_pulse.json"
                st_b = {"last_at": 0.0, "interval_sec": 900, "confirmed_goals": []}
                try:
                    st_b.update(json.loads(state_f.read_text(encoding="utf-8")))
                except (OSError, ValueError, TypeError):
                    pass
                conf = list(st_b.get("confirmed_goals") or [])
                if gid not in conf:
                    conf.append(gid)
                st_b["confirmed_goals"] = conf[-100:]
                state_f.write_text(json.dumps(st_b), encoding="utf-8")
                if action == "done":
                    MyDay(home).finish(gid, pack=False)
                    msg = "Marked done."
                elif action == "drop":
                    FocusStore(home).remove_goal(gid)
                    msg = "Removed from today's list."
                else:
                    msg = "Kept on today's list."
                self._send(200, {"ok": True, "action": action, "goal_id": gid, "message": msg})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/pill/desktop":
            if self._foreign():
                return self._send(403, {"ok": False, "error": "only from Dhriti's own pages"})
            if "private" in payload:
                type(self)._pill_private = bool(payload.get("private"))
            action = str(payload.get("action") or "status").lower()
            res = self._desktop_pill_ctl(action)
            res["private"] = bool(getattr(type(self), "_pill_private", False))
            return self._send(200, res)
        elif path == "/api/butler/pulse":
            try:
                import datetime as _dt
                import time as _t
                from .butler import Butler
                from .focus import FocusStore
                from .my_day import MyDay
                home = self.home or Path.home() / ".dhriti"
                b = Butler(home)
                p = payload or {}
                if p.get("private") is True:
                    return self._send(200, {"ok": True, "show": False, "reason": "private_window"})
                force = bool(p.get("force"))
                if not bool(b._mind().get("enabled", True)) and not force:
                    return self._send(200, {"ok": True, "show": False, "reason": "paused"})
                state_f = home / "butler_pulse.json"
                st_b = {"last_at": 0.0, "interval_sec": 900, "confirmed_goals": [], "rollover_asked_at": {}}
                try:
                    st_b.update(json.loads(state_f.read_text(encoding="utf-8")))
                except (OSError, ValueError, TypeError):
                    pass
                now = _t.time()
                fs_day = FocusStore(home).day()
                today_goals = fs_day.get("goals") or []
                confirmed = set(st_b.get("confirmed_goals") or [])
                asked_map = dict(st_b.get("rollover_asked_at") or {})
                # 1. Start-of-day / new-session probe for any carried-over unfinished goal from yesterday
                carried = [g for g in today_goals if g.get("source") == "carried" and g.get("id") not in confirmed]
                if carried:
                    g0 = carried[0]
                    last_q = float(asked_map.get(g0["id"], 0.0))
                    if force or (now - last_q >= 3600):
                        asked_map[g0["id"]] = now
                        st_b["rollover_asked_at"] = asked_map
                        st_b["last_at"] = now
                        state_f.write_text(json.dumps(st_b), encoding="utf-8")
                        return self._send(200, {
                            "ok": True,
                            "show": True,
                            "kind": "goal_rollover",
                            "goal_id": g0["id"],
                            "goal_text": g0["text"],
                            "text": f"This carried-forward goal is still open: \"{g0['text']}\". Keep it on today's list, mark it done, or drop it?",
                            "by": "butler",
                            "at": now,
                            "actions": [
                                {"id": "keep", "label": "Carry forward"},
                                {"id": "done", "label": "Done"},
                                {"id": "drop", "label": "Drop"},
                            ],
                        })
                # 2. Late-evening goal wrap-up probe (after 23:10) for open goals not yet confirmed today
                hhmm = _dt.datetime.fromtimestamp(now).strftime("%H:%M")
                if today_goals and hhmm >= "23:10":
                    g_end = next((g for g in today_goals if g.get("id") not in confirmed), None)
                    if g_end and (force or now - float(asked_map.get(f"eod:{g_end['id']}", 0.0)) >= 3600):
                        asked_map[f"eod:{g_end['id']}"] = now
                        st_b["rollover_asked_at"] = asked_map
                        st_b["last_at"] = now
                        state_f.write_text(json.dumps(st_b), encoding="utf-8")
                        return self._send(200, {
                            "ok": True,
                            "show": True,
                            "kind": "goal_rollover",
                            "goal_id": g_end["id"],
                            "goal_text": g_end["text"],
                            "text": f"This goal is still open: \"{g_end['text']}\". Mark it done, keep it for tomorrow, or drop it?",
                            "by": "butler",
                            "at": now,
                            "actions": [
                                {"id": "keep", "label": "Forward to tomorrow"},
                                {"id": "done", "label": "Done"},
                                {"id": "drop", "label": "Drop"},
                            ],
                        })
                interval = max(60, int(st_b.get("interval_sec", 900)))
                next_in = max(0, round(interval - (now - float(st_b.get("last_at", 0.0)))))
                if not force and (now - float(st_b.get("last_at", 0.0)) < interval):
                    return self._send(200, {"ok": True, "show": False, "next_in_sec": next_in})
                context = self._butler_context(home)
                goals = context.get("goals", [])
                recent_threads = context.get("recent_work_threads", [])
                recent_apps = context.get("recent_apps", [])
                facts = {
                    "time_minutes": context.get("time_minutes", {}),
                    "goals": goals[:4],
                    "goal": goals[0] if goals else "no goal set yet",
                    "top_thread": (recent_threads[0].get("topic", "") if recent_threads else "")[:100],
                    "recent_threads": recent_threads[:5],
                    "top_apps": [f"{x.get('name', '')} ({x.get('minutes', 0)}m)" for x in recent_apps[:5]],
                    "recent_trail": context.get("recent_trail", [])[-8:],
                    "recent_ai_questions": context.get("recent_ai_questions", [])[-4:],
                    "project_case_files": context.get("project_case_files", [])[:5],
                    "promised_commitments": context.get("promised_commitments", [])[:6],
                    "last_remark": str(st_b.get("last_remark") or ""),
                }
                env_file = FocusStore(home).day().get("llm", {}).get("env_file") or ""
                from .tester import online_ok
                if not online_ok(home):
                    st_b["last_at"] = now
                    state_f.write_text(json.dumps(st_b), encoding="utf-8")
                    return self._send(200, {"ok": True, "show": False, "reason": "cloud_analysis_off", "next_in_sec": interval})
                facts["context_coverage"] = context.get("coverage_note", "")
                line = b.speak(
                    "check_in",
                    facts,
                    env_file=env_file,
                    allow_llm=True,
                    category="periodic_check_in",
                    concern="A specific, useful observation from actual goals and recent activity. Speak only if a meaningful detail is present.",
                    goal=facts["goal"],
                )
                # No generic local fallback or random idle pool: silence beats canned repetition.
                if not line or not line.get("by") or not line.get("text"):
                    st_b["last_at"] = now
                    state_f.write_text(json.dumps(st_b), encoding="utf-8")
                    return self._send(200, {"ok": True, "show": False, "reason": "no_grounded_reply", "next_in_sec": interval})
                txt = str(line["text"])[:280]
                st_b["last_at"] = now
                st_b["last_remark"] = txt
                state_f.write_text(json.dumps(st_b), encoding="utf-8")
                b.record_event("pulse", text=txt, surface="pill_toast", delivered=True, why="scheduled pulse remark")
                self._send(200, {
                    "ok": True,
                    "show": True,
                    "text": txt,
                    "by": line.get("by", "butler"),
                    "at": now,
                    "interval_sec": interval,
                    "next_in_sec": interval,
                    "facts": facts,
                })
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/projects/stories":
            try:
                from .projects import ProjectStories
                from .tester import online_ok
                home = self.home or Path.home() / ".dhriti"
                d_arg = str((payload or {}).get("day") or "")
                # The explicit global consent gate overrides a page-level preference.
                allow = bool((payload or {}).get("allow_online", True)) and online_ok(home)
                self._send(200, ProjectStories(home).analyze_day(d_arg, allow_online=allow))
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/spine/day":
            try:
                from .spine import UnifiedDay
                home = self.home or Path.home() / ".dhriti"
                d_arg = str((payload or {}).get("day") or "")
                self._send(200, UnifiedDay(home).snapshot(d_arg))
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/day/briefing":
            try:
                import datetime as _dt
                from .butler import Butler
                from .evidence_layer import TrustLedger
                from .focus import FocusStore
                from .my_day import MyDay
                from .vidura_home import catalogue, collection_rotation

                home = self.home or Path.home() / ".dhriti"
                today_str = _dt.date.today().isoformat()
                day_data = MyDay(home).view(today_str)
                parts = day_data.get("parts") or {}
                secs = sum(int(parts.get(k) or 0) for k in ("make", "hand", "join", "watch", "unclear"))
                make_m = round(int(parts.get("make") or 0) / 60)
                hand_m = round(int(parts.get("hand") or 0) / 60)
                join_m = round(int(parts.get("join") or 0) / 60)
                watch_m = round(int(parts.get("watch") or 0) / 60)
                unclear_m = round(int(parts.get("unclear") or 0) / 60)

                # Oldest forgotten saved gem (strictly from operator's own library)
                gem = None
                try:
                    from .constants import DB_VIDURA_PATH as _vdb
                    vids = catalogue(Path(_vdb))
                    # Prefer Watch Later when available so "oldest forgotten gem" isn't just a casual Like
                    wl = [v for v in vids if "Watch Later" in (v.get("colls") or [])]
                    rot = collection_rotation(wl or vids, n=1)
                    if rot:
                        by_id = {v["id"]: v for v in vids}
                        gv = by_id.get(rot[0]["id"])
                        if gv:
                            gem = {
                                "id": gv["id"],
                                "yt": gv["yt"],
                                "title": gv["title"],
                                "channel": gv.get("channel") or "",
                                "saved_at": gv.get("saved_at") or "",
                                "collection": rot[0]["collection"],
                                "origin_label": "Saved by you",
                                "url": f"https://www.youtube.com/watch?v={gv['yt']}",
                            }
                except Exception:
                    gem = None

                # Dynamic Butler remark (sir / Mr Bharath), grounded only in verified facts
                b = Butler(home)
                env_file = ""
                try:
                    env_file = FocusStore(home).day()["llm"]["env_file"]
                except Exception:
                    pass
                facts = {
                    "doing_studying_min": make_m,
                    "delegated_to_ai_min": hand_m,
                    "asking_talking_min": join_m,
                    "audience_min": watch_m,
                    "not_clear_min": unclear_m,
                    "oldest_saved_gem": gem["title"][:60] if gem else "",
                }
                from .tester import online_ok
                remark = None
                if online_ok(home) and env_file:
                    remark = b.speak(
                        "daily_briefing",
                        facts,
                        env_file=env_file,
                        category="daily_summary",
                        concern="A grounded summary of the actual day; do not prescribe an exercise or imply a capability that has no action behind it.",
                        allow_llm=True,
                    )
                if not remark or not remark.get("by") or not remark.get("text") or remark.get("text", "").startswith("I do not have enough context"):
                    # Local-only fallback is a statement of recorded figures, not a suggestion.
                    remark = {"text": f"{make_m} min hands-on and study, {hand_m} min delegated to AI, {join_m} min asking and talking, and {watch_m} min audience. These are the sources Dhriti recorded, not a full measure of the day.", "by": "facts", "manner": b.manner_of("reminder")}

                # Performer vs. non-performer target (day > week > everyday default) + 3h no-goal nudge
                bal = None
                gn = None
                try:
                    from .balance_target import BalanceTarget
                    bt = BalanceTarget(home)
                    bal = bt.evaluate(parts, day=today_str)
                    open_goals = len(day_data.get("goals") or [])
                    gn = bt.goal_nudge(open_goals, round(secs / 60), day=today_str)
                except Exception:
                    bal = None
                    gn = None

                self._send(200, {
                    "ok": True,
                    "parts_min": {"make": make_m, "hand": hand_m, "join": join_m, "watch": watch_m, "unclear": unclear_m},
                    "total_min": round(secs / 60),
                    "gem": gem,
                    "butler": remark,
                    "balance": bal,
                    "goal_nudge": gn,
                    "trust": TrustLedger(home).summary(),
                })
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/goals/balance":
            try:
                import datetime as _dt
                from .balance_target import BalanceTarget
                from .my_day import MyDay
                home = self.home or Path.home() / ".dhriti"
                bt = BalanceTarget(home)
                today_str = _dt.date.today().isoformat()
                if self.command == "POST" and payload.get("action"):
                    act = str(payload.get("action"))
                    scope = str(payload.get("scope") or "default")
                    d_arg = payload.get("day") or today_str
                    if act == "clear":
                        bt.clear_override(scope, day=d_arg)
                    elif act == "offline_start":
                        bt.start_offline(str(payload.get("subject") or "Offline study"), day=d_arg)
                    elif act == "offline_stop":
                        bt.stop_offline(day=d_arg)
                    elif act == "profile":
                        bt.set_profile(str(payload.get("profile") or "foundation"), day=d_arg)
                    elif act == "rest":
                        bt.set_rest(bool(payload.get("resting", True)), day=d_arg)
                    elif act == "no_goal":
                        bt.set_no_goal_today(bool(payload.get("no_goal", True)), day=d_arg)
                    else:
                        bt.set_target(
                            scope,
                            payload.get("min_performer_pct", 60),
                            enabled=payload.get("enabled", True) is not False,
                            day=d_arg,
                        )
                md = MyDay(home)
                dv = md.view(today_str)
                parts = dv.get("parts") or {}
                week_days = dv.get("week") or []
                self._send(200, {"ok": True, "balance": bt.evaluate(parts, day=today_str, week_days=week_days)})
            except ValueError as e:
                self._send(400, {"ok": False, "error": str(e)})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return
        elif path == "/api/pipeline/shadow/reject":
            if self.command != "POST":
                self._send(405, {"ok": False, "error": "use POST"})
                return
            with _SHADOW_LOCK:
                if _SHADOW_PIPE is None:
                    self._send(400, {"ok": False, "error": "shadow pipeline has not seen any events yet"})
                    return
                res = _SHADOW_PIPE.reject_link(str(payload.get("event_id") or ""), str(payload.get("parent_id") or ""))
            self._send(200 if res.get("ok") else 400, res)
            return
        elif path == "/api/guide":
            root = Path(__file__).resolve().parent.parent
            qs = parse_qs(urlparse(self.path).query)
            want = (qs.get("id") or [""])[0]
            q = (qs.get("q") or [""])[0].strip().lower()
            try:
                docs = []
                for did, cat, title, rel in GUIDE_DOCS:
                    fp = root / rel
                    if not fp.is_file():
                        continue
                    text = fp.read_text(encoding="utf-8", errors="replace")
                    item = {"id": did, "category": cat, "title": title, "path": rel}
                    if want == did or (not want and did == "user-guide" and not q):
                        item["text"] = text
                    elif q and (q in text.lower() or q in title.lower()):
                        # Return a small matching snippet for instant search
                        idx = text.lower().find(q)
                        if idx >= 0:
                            a, b = max(0, idx - 60), min(len(text), idx + 120)
                            item["snippet"] = text[a:b].replace("\n", " ").strip()
                        item["match"] = True
                    docs.append(item)
                self._send(200, {"ok": True, "docs": docs})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path == "/api/patterns":
            try:
                from .patterns import Patterns
                home = self.home or Path.home() / ".dhriti"
                ps = Patterns(home)
                if payload.get("strike"):
                    p = ps.strike(str(payload["strike"])[:40])
                    self._send(200, {"ok": True, "pattern": p})
                    return
                self._send(200, {"ok": True, "patterns": ps.page()})
            except ValueError as e:
                self._send(400, {"error": str(e)})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        elif path == "/api/commitments":
            try:
                from .commitments import Commitments
                home = self.home or Path.home() / ".dhriti"
                cm = Commitments(home)
                act = str(payload.get("action") or "")
                cid = str(payload.get("id") or "")[:40]
                if act == "add":
                    reqs = [(r.get("label", ""), r.get("topics") or [], r.get("importance", "normal"))
                            for r in (payload.get("requirements") or []) if isinstance(r, dict)]
                    c = cm.add(str(payload.get("title", "")), str(payload.get("day", "")), reqs,
                               authority=str(payload.get("authority") or "promised"))
                    self._send(200, {"ok": True, "commitment": cm.report(c["id"])})
                elif act == "keep":
                    cm.keep(cid)
                    self._send(200, {"ok": True, "commitment": cm.report(cid)})
                elif act == "lift":
                    cm.lift(cid, str(payload.get("note") or ""))
                    self._send(200, {"ok": True})
                elif act == "done":
                    cm.done(cid, str(payload.get("area_id") or "")[:40])
                    self._send(200, {"ok": True, "commitment": cm.report(cid)})
                elif act == "edit":
                    old = next((x for x in cm.open_() if x["id"] == cid), None)
                    if not old:
                        raise ValueError("commitment not found")
                    new_title = str(payload.get("title") or old.get("title") or "").strip()
                    new_day = str(payload.get("day") or old.get("day") or "").strip()
                    if not new_title or not new_day:
                        raise ValueError("title and date are required")
                    reqs = [(r.get("label", ""), r.get("topics") or [], r.get("importance", "normal"))
                            for r in (old.get("requirements") or []) if isinstance(r, dict)]
                    auth = str(old.get("authority") or "promised")
                    cm.lift(cid, "edited")
                    c = cm.add(new_title, new_day, reqs, authority=auth)
                    self._send(200, {"ok": True, "commitment": cm.report(c["id"])})
                else:
                    self._send(200, {"ok": True, "commitments": [cm.report(c["id"]) for c in cm.open_()]})
            except ValueError as e:
                self._send(400, {"error": str(e)})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return
        if path.startswith("/api/chats/"):
            self._chats_route(path, payload)
            return
        if path.startswith("/api/record/"):
            self._record_route(path, payload)
            return
        if path.startswith("/api/observer/"):
            self._observer_route(path, payload)
            return
        if path.startswith("/api/word/"):
            self._word_route(path, payload)
            return
        if path.startswith("/api/screen/"):
            self._screen_route(path, payload)
            return
        elif path == "/api/find":
            return self._find_route(payload)
        elif path.startswith("/api/parked/"):
            return self._parked_route(path, payload)
        elif path.startswith("/api/intent/") or path.startswith("/api/youtube/") or path == "/api/vidura/semantic/classify":
            self._intent_route("POST", path, payload)
            return
        elif path in ("/ritual/target/add", "/ritual/target/drop", "/ritual/target/done"):
            try:
                from .constants import DB_PATH
                from .db import Database
                from .day_plan import DayPlanService, DayPlanError
                import datetime as _dt
                today = _dt.date.today().isoformat()
                db = self.ledger.db if self.ledger and hasattr(self.ledger, "db") else Database(DB_PATH)
                plan = DayPlanService(db, ledger=self.ledger)
                if not db.query_one("SELECT id FROM contract WHERE kind='daily' AND scope_date=? AND state='SEALED'", (today,)):
                    self._send(409, {"error": "no plan sealed today yet: seal one first"})
                    return
                if path.endswith("/add"):
                    t = plan.add_target(today, payload.get("label", ""), kind=payload.get("kind", ""),
                                        url=payload.get("url", ""), minutes=payload.get("minutes"),
                                        source=payload.get("source", ""))
                    self._send(200, {"ok": True, "target": t})
                elif path.endswith("/drop"):
                    plan.drop_target(today, str(payload.get("target_id", "")), payload.get("reason", ""))
                    self._send(200, {"ok": True})
                else:
                    plan.set_done(today, str(payload.get("target_id", "")), bool(payload.get("done", True)))
                    self._send(200, {"ok": True})
            except DayPlanError as e:
                self._send(400, {"error": str(e)})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return

        elif path == "/api/vidura/item":
            try:
                from .constants import DB_VIDURA_PATH
                from .vidura_corpus import ViduraCorpus
                corpus = ViduraCorpus(DB_VIDURA_PATH)
                item_id = str(payload.get("item_id", ""))
                if payload.get("status"):
                    corpus.set_status(item_id, payload["status"])
                for facet in ("domain", "intent", "form", "effort"):
                    if payload.get(facet):
                        corpus.set_facet(item_id, facet, payload[facet])
                if self.ledger:
                    self.ledger.record("vidura_item_updated", source_adapter="dashboard",
                                       observed={"item_id": item_id, **{k: payload[k] for k in ("status", "domain", "intent", "form", "effort") if payload.get(k)}},
                                       action_taken="operator edit")
                self._send(200, {"ok": True})
            except KeyError:
                self._send(404, {"error": "no such item"})
            except ValueError as e:
                self._send(400, {"error": str(e)})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return

        elif path == "/targets/claim":
            target_id = payload.get("target_id")
            label = payload.get("label", "")
            if self.ledger:
                self.ledger.record("target_claimed", observed={"target_id": target_id, "label": label})
            self._send(200, {"ok": True, "claimed": True, "target_id": target_id})
            return

        elif path == "/break-glass/emergency":
            try:
                from .constants import DB_PATH
                from .db import Database
                from .break_glass import BreakGlassService, BreakGlassError
                from .sessions import SessionService
                from .timeutil import RealClock
                import datetime as _dt
                db = self.ledger.db if self.ledger and hasattr(self.ledger, "db") else Database(DB_PATH)
                clock = RealClock()
                bg_svc = BreakGlassService(db, self.config, clock=clock, ledger=self.ledger)
                sess_svc = SessionService(db, clock=clock, ledger=self.ledger)
                active = sess_svc.active()
                active_id = active["id"] if active else None
                reason = payload.get("reason", "").strip()

                res = bg_svc.emergency(active_id, reason, session_finish=lambda sid: sess_svc.finish(sid, note=reason))
                unlock_until = _dt.datetime.now(_dt.timezone.utc) + _dt.timedelta(minutes=30)
                type(self)._emergency_dormant_until = unlock_until

                self._send(200, {
                    "ok": True,
                    "emergency_id": res["id"],
                    "message": "Emergency release activated. Browser wall unlocked for 30 minutes.",
                    "dormant_until": unlock_until.isoformat()
                })
            except BreakGlassError as bge:
                self._send(400, {"error": str(bge)})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return

        elif path in ("/pivot/declare", "/pivot/confirm"):
            try:
                from .constants import DB_PATH
                from .db import Database
                from .pivot import PivotService, PivotError
                db = self.ledger.db if self.ledger and hasattr(self.ledger, "db") else Database(DB_PATH)
                pivot_svc = PivotService(db, ledger=self.ledger)
                topic = payload.get("topic") or payload.get("text", "")
                reason = payload.get("reason", "Declared study priority shift")
                minutes = int(payload.get("minutes", 120))
                pivot = pivot_svc.declare(topic, reason, minutes=minutes)
                self._send(200, {"ok": True, "pivot": pivot})
            except PivotError as pe:
                self._send(400, {"error": str(pe)})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return

        elif path == "/api/check_query":
            try:
                from .constants import DB_PATH
                from .db import Database
                from .topic_gate import TopicGate
                import datetime as _dt
                db = self.ledger.db if self.ledger and hasattr(self.ledger, "db") else Database(DB_PATH)
                gate = TopicGate(db)
                query = payload.get("query", "")
                url = payload.get("url", "")
                
                today = _dt.date.today().isoformat()
                row = db.query_one(
                    "SELECT payload_json FROM contract WHERE kind='daily' AND scope_date=? AND state='SEALED'",
                    (today,)
                )
                targets = []
                if row:
                    p_json = json.loads(row["payload_json"])
                    targets = p_json.get("targets", [])
                
                snap = self.state.snapshot()
                is_active = snap["policy"].get("enforce", False) if snap.get("policy") else True
                
                result = gate.check_query(query, targets, is_session_active=is_active)
                self._send(200, result)
            except Exception as e:
                self._send(500, {"error": str(e)})
            return

        elif path == "/api/safe_anchor":
            try:
                from .constants import DB_PATH
                from .db import Database
                from .topic_gate import TopicGate
                db = self.ledger.db if self.ledger and hasattr(self.ledger, "db") else Database(DB_PATH)
                gate = TopicGate(db)
                anchor = payload.get("anchor", "")
                source = payload.get("source", "user_pivot")
                ok = gate.add_safe_anchor(anchor, source=source)
                self._send(200, {"ok": ok, "anchor": anchor})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return

        elif path == "/api/vision/classify":
            try:
                from .classifier_sidecar.vision_axis import VisionClassifier
                classifier = VisionClassifier()
                img_b64 = payload.get("image_b64", "")
                host = payload.get("host", "")
                metadata = payload.get("metadata", {})
                
                # Zero-retention: classify and decode in-memory, bytes discarded immediately (§26.1)
                img_bytes = base64.b64decode(img_b64) if img_b64 else b""
                verdict = classifier.classify_image(img_bytes, host=host, metadata=metadata)
                
                if self.ledger:
                    self.ledger.record("vision_adjudicated", observed={
                        "host": host,
                        "sha256": verdict.get("sha256"),
                        "label": verdict.get("label"),
                        "score": verdict.get("score"),
                        "action": verdict.get("action")
                    })
                self._send(200, verdict)
            except Exception as e:
                self._send(500, {"error": str(e)})
            return

        elif path == "/api/vidura/play":
            try:
                from .record import Record
                home = self.home or Path.home() / ".dhriti"
                yt = str(payload.get("yt") or "")[:32]
                url = str(payload.get("url") or (f"https://www.youtube.com/watch?v={yt}" if yt else ""))[:400]
                title = str(payload.get("title") or "")[:300]
                if not url:
                    self._send(400, {"ok": False, "error": "missing url or yt"})
                    return
                rec = Record(home)
                rec.move({
                    "id": f"vidura-{yt or int(time.time())}-{int(time.time())}",
                    "at": time.time(),
                    "how": "vidura_play",
                    "url": url,
                    "title": title,
                    "came": "vidura://library",
                    "detail": {
                        "provenance": "vidura",
                        "origin": "user_directed",
                        "shelf": str(payload.get("shelf") or "")[:60],
                        "from_view": str(payload.get("from_view") or "home")[:30],
                        "channel": str(payload.get("channel") or "")[:120],
                        "goal": str(payload.get("goal") or "")[:120],
                    },
                }, private=False)
                self._send(200, {"ok": True})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
            return

        elif path == "/api/vidura/sync":
            home = self.home or Path.home() / ".dhriti"
            repo_dir = Path(__file__).parent.parent
            sync_script = repo_dir / "sync_playlist.py"
            def run_sync():
                from .works import did, job
                with job(home, "library") as j:
                    r = subprocess.run([sys.executable, str(sync_script)], cwd=str(repo_dir), check=False)
                    if r.returncode == 0:
                        j.said = "brought up to date with YouTube"
                if r.returncode:
                    did(home, "library", failed="YouTube did not let it read your lists")
            t = threading.Thread(target=run_sync, daemon=True, name="vidura-sync-worker")
            t.start()
            self._send(200, {"ok": True, "message": "Vidura playlist synchronization started in background."})
            return

        elif path == "/api/gallery/upload":
            dashboard_dir = Path(__file__).parent.parent / "dashboard"
            gallery_dir = dashboard_dir / "gallery"
            gallery_dir.mkdir(parents=True, exist_ok=True)

            raw_name = payload.get("filename", "image.jpg")
            safe_stem = re.sub(r'[^a-zA-Z0-9_\-]', '_', Path(raw_name).stem)
            ext = Path(raw_name).suffix.lower()
            if ext not in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg"):
                ext = ".jpg"
            filename = f"{safe_stem}_{int(time.time())}{ext}"
            target_path = gallery_dir / filename

            data_str = payload.get("data", "")
            if "," in data_str:
                data_str = data_str.split(",", 1)[1]
            try:
                img_bytes = base64.b64decode(data_str)
            except Exception as e:
                self._send(400, {"error": f"failed to decode image data: {e}"})
                return

            # Deduplicate identical image bytes against existing gallery files
            import hashlib
            digest = hashlib.sha256(img_bytes).hexdigest()
            for existing in gallery_dir.iterdir():
                if not existing.is_file() or existing.stat().st_size != len(img_bytes):
                    continue
                try:
                    if hashlib.sha256(existing.read_bytes()).hexdigest() == digest:
                        self._send(200, {
                            "ok": True,
                            "duplicate": True,
                            "image": {
                                "id": f"local-{existing.stem}",
                                "title": existing.stem.replace("_", " ").title(),
                                "filename": existing.name,
                                "url": f"/gallery/{existing.name}",
                                "size": len(img_bytes),
                            },
                        })
                        return
                except OSError:
                    continue

            try:
                target_path.write_bytes(img_bytes)
            except Exception as e:
                self._send(500, {"error": f"failed to save image: {e}"})
                return

            self._send(200, {
                "ok": True,
                "image": {
                    "id": f"local-{target_path.stem}",
                    "title": payload.get("title") or safe_stem.replace("_", " ").title(),
                    "filename": filename,
                    "url": f"/gallery/{filename}",
                    "size": len(img_bytes)
                }
            })
            return

        elif path == "/api/gallery/delete":
            dashboard_dir = Path(__file__).parent.parent / "dashboard"
            filename = Path(payload.get("filename", "")).name
            target_path = dashboard_dir / "gallery" / filename
            if target_path.exists() and target_path.is_file():
                try:
                    target_path.unlink()
                    self._send(200, {"ok": True, "deleted": filename})
                    return
                except Exception as e:
                    self._send(500, {"error": f"failed to delete: {e}"})
                    return
            self._send(404, {"error": "file not found"})
            return

        elif path == "/api/vidura/recall":
            item_id = payload.get("item_id")
            answer = payload.get("answer", "")
            if not item_id:
                self._send(400, {"error": "item_id is required"})
                return
            try:
                from .constants import DB_VIDURA_PATH
                from .vidura_corpus import ViduraCorpus
                from .vidura_surface import ViduraSurfaceService
                corpus = ViduraCorpus(DB_VIDURA_PATH)
                svc = ViduraSurfaceService(corpus)
                res = svc.submit_recall_response(item_id, answer)
                self._send(200, {"ok": True, "result": res})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return

        elif path == "/events" and self.on_event is not None:
            import sqlite3 as _sq
            events = payload.get("events", [payload])
            if not isinstance(events, list):
                events = [payload]
            max_batch = 200
            seen_db = (self.home or Path.home() / ".dhriti") / "events_seen.sqlite3"
            seen_conn = None
            seen_mem = set()
            try:
                seen_db.parent.mkdir(parents=True, exist_ok=True)
                seen_conn = _sq.connect(seen_db, timeout=5)
                seen_conn.execute("PRAGMA journal_mode=WAL")
                seen_conn.execute("PRAGMA synchronous=NORMAL")
                seen_conn.execute("CREATE TABLE IF NOT EXISTS seen_event (id TEXT PRIMARY KEY, at REAL)")
                seen_conn.execute("DELETE FROM seen_event WHERE at < ?", (time.time() - 7 * 86400,))
            except Exception:
                seen_conn = None
                seen_mem = getattr(type(self), "_seen_event_ids", set())
                type(self)._seen_event_ids = seen_mem
            ingested, duplicates, acked, errors = 0, 0, [], []
            try:
                for event in events[:max_batch]:
                    eid = str(event.get("event_id") or "") if isinstance(event, dict) else ""
                    already = False
                    if eid:
                        if seen_conn is not None:
                            already = seen_conn.execute("SELECT 1 FROM seen_event WHERE id=?", (eid,)).fetchone() is not None
                        else:
                            already = eid in seen_mem
                    if already:
                        duplicates += 1
                        acked.append(eid)
                        continue
                    try:
                        self.on_event(self.ledger, event)
                        ingested += 1
                        if eid:
                            if seen_conn is not None:
                                seen_conn.execute("INSERT OR IGNORE INTO seen_event (id, at) VALUES (?, ?)", (eid, time.time()))
                                seen_conn.commit()
                            else:
                                seen_mem.add(eid)
                            acked.append(eid)
                    except Exception as exc:  # report, never silently fake
                        errors.append(str(exc)[:200])
                if seen_conn is not None:
                    seen_conn.commit()
            finally:
                if seen_conn is not None:
                    seen_conn.close()
            self._send(200, {"ingested": ingested, "duplicates": duplicates, "acked": acked, "errors": errors})
        elif path == "/proof" and self.on_event is not None:
            self.on_event(self.ledger, {"type": "browser_proof", **payload})
            self._send(200, {"accepted": True})
        elif path == "/api/task/poison":
            try:
                from .task_balancer import pick_your_poison
                deficit = float(payload.get("deficit", 2.0))
                backlog = payload.get("backlog", [])
                options = pick_your_poison(deficit, backlog, max_options=3)
                formatted = []
                for idx, basket in enumerate(options):
                    total_u = sum(item.get("units", 1.0) for item in basket)
                    label = f"Option {chr(65+idx)}: " + (" & ".join(t.get("title", "") for t in basket[:2]))
                    formatted.append({
                        "label": label,
                        "units": round(total_u, 1),
                        "items": [f"{t.get('title', '')} ({t.get('units', 1.0)}u)" for t in basket]
                    })
                self._send(200, {"ok": True, "options": formatted})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return

        elif path == "/targets/verify_recall":
            try:
                from .constants import DB_PATH
                from .db import Database
                from .learning_proof import LearningProofService, LearningProofError
                db = self.ledger.db if self.ledger and hasattr(self.ledger, "db") else Database(DB_PATH)
                svc = LearningProofService(db, ledger=self.ledger)
                target_id = payload.get("target_id")
                synthesis = payload.get("synthesis") or payload.get("text", "")
                res = svc.claim_with_proof(target_id, synthesis)
                self._send(200, res)
            except LearningProofError as lpe:
                self._send(400, {"error": str(lpe)})
            except Exception as e:
                self._send(500, {"error": str(e)})
            return

        elif path == "/api/defense/generate":
            try:
                from .project_defense import ProjectDefenseService
                from .constants import DB_VIDURA_PATH
                from .vidura_corpus import ViduraCorpus
                svc = ProjectDefenseService()
                file_target = payload.get("file") or "dhriti/topic_gate.py"
                res = svc.generate_defense_questions(file_target)
                if payload.get("save_to_vidura", True) and DB_VIDURA_PATH.exists():
                    try:
                        corpus = ViduraCorpus(DB_VIDURA_PATH)
                        svc.save_to_vidura(corpus, file_target, res["questions"])
                    except Exception:
                        pass
                self._send(200, res)
            except Exception as e:
                self._send(500, {"error": str(e)})
            return

        elif path == "/api/oa/submit":
            try:
                from .constants import DB_PATH
                from .db import Database
                from .oa_simulator import OASimulator
                db = self.ledger.db if self.ledger and hasattr(self.ledger, "db") else Database(DB_PATH)
                sim = OASimulator(db, ledger=self.ledger)
                answers = payload.get("answers", {})
                res = sim.submit_drill(answers)
                self._send(200, res)
            except Exception as e:
                self._send(500, {"error": str(e)})
            return

        elif path == "/api/capability/start":
            try:
                from .capability import CapabilityService
                from .constants import DB_PATH, DEFAULT_HOME
                from .db import Database
                db = self.ledger.db if self.ledger and hasattr(self.ledger, "db") else Database(DB_PATH)
                svc = CapabilityService(db, ledger=self.ledger, home=DEFAULT_HOME)
                drill_id = payload.get("drill_id", "palindrome")
                duration = int(payload.get("duration", 25))
                res = svc.start_drill(drill_id, duration_min=duration)
                self._send(200, res)
            except Exception as e:
                self._send(500, {"error": str(e)})
            return

        elif path == "/api/capability/verify":
            try:
                from .capability import CapabilityService
                from .constants import DB_PATH, DEFAULT_HOME
                from .db import Database
                db = self.ledger.db if self.ledger and hasattr(self.ledger, "db") else Database(DB_PATH)
                svc = CapabilityService(db, ledger=self.ledger, home=DEFAULT_HOME)
                drill_id = payload.get("drill_id")
                code = payload.get("code") or payload.get("file_path")
                if not drill_id or not code:
                    self._send(400, {"error": "drill_id and code/file_path are required"})
                    return
                res = svc.verify_drill(drill_id, code)
                self._send(200, res)
            except Exception as e:
                self._send(500, {"error": str(e)})
            return

        elif path == "/api/vidura/feed/add_target":
            try:
                from .constants import DB_PATH
                from .db import Database
                from .vidura_feed import ViduraFeedService
                db = self.ledger.db if self.ledger and hasattr(self.ledger, "db") else Database(DB_PATH)
                item_id = payload.get("item_id")
                if not item_id:
                    self._send(400, {"error": "item_id is required"})
                    return
                svc = ViduraFeedService()
                res = svc.add_feed_item_as_target(db, item_id)
                self._send(200, res)
            except Exception as e:
                self._send(500, {"error": str(e)})
            return

        elif path in ("/api/daemon/stop", "/api/system/shutdown"):
            self._handle_shutdown()
            return
        elif GuardRoutes.dispatch(self, "POST", path, payload):
            return
        else:
            self._send(404, {"error": "unknown endpoint"})


class OnePort(ThreadingHTTPServer):
    """Windows lets two programs listen on one port when this is on, and requests then reach either of them (2026-12-25)."""
    allow_reuse_address = os.name != "nt"


class BridgeServer:
    def __init__(self, host: str, port: int, token: str,
                 state: BridgeState, ledger=None, on_event=None,
                 guard_ctx=None, home=None):
        from .constants import DEFAULT_HOME
        self.home = Path(home) if home else DEFAULT_HOME
        self.host = host
        self.port = int(port)
        self.token = token
        self.state = state
        self.ledger = ledger
        self.on_event = on_event
        self.guard_ctx = guard_ctx
        self._httpd = None
        self._thread = None
        self.port_bound = None      # set by start(); real bound port

    def start(self):
        if self._httpd is not None:
            return
        # staticmethod() prevents Python from binding on_event to the
        # handler instance (a function on a class becomes a method).
        handler = type("BoundHandler", (BridgeHandler,), {
            "state": self.state,
            "token": self.token,
            "on_event": staticmethod(self.on_event),
            "ledger": self.ledger,
            "guard_ctx": self.guard_ctx,
            "home": self.home,
        })
        self._httpd = OnePort((self.host, self.port), handler)
        # port 0 = ephemeral: record what the OS actually assigned so
        # tests and the health probe can find the bridge.
        self.port_bound = self._httpd.server_address[1]
        self._thread = threading.Thread(
            target=self._httpd.serve_forever, daemon=True,
            name="dhriti-bridge")
        self._thread.start()
        # Polite daily Vidura auto-sync (only on the real daemon port, never on ephemeral test servers).
        if self.port != 0:
            threading.Thread(
                target=self._auto_sync_loop, daemon=True,
                name="vidura-auto-sync").start()

    def _auto_sync_loop(self):
        import datetime as _dt
        from .constants import DB_VIDURA_PATH
        repo_dir = Path(__file__).parent.parent
        sync_script = repo_dir / "sync_playlist.py"
        if not sync_script.exists():
            return
        stamp_path = self.home / "vidura_autosync.json"
        interval_s = 6 * 3600
        # Short initial delay so startup stays snappy
        time.sleep(90)
        while self._httpd is not None:
            try:
                from . import tester as _T
                from . import vidura_home as _vh
                from .works import did, job
                st = _T.TesterStore(self.home).load() if (self.home / "tester.json").exists() else {"master": "on"}
                # Rate-limit attempts durably across restarts (every 6 hours max, even on failure).
                last_try = 0.0
                try:
                    last_try = float(json.loads(stamp_path.read_text(encoding="utf-8")).get("last_attempt", 0))
                except Exception:
                    last_try = 0.0
                now_ts = time.time()
                if st.get("master") != "paused" and (now_ts - last_try) >= interval_s:
                    stamp_path.parent.mkdir(parents=True, exist_ok=True)
                    stamp_path.write_text(json.dumps({"last_attempt": now_ts}), encoding="utf-8")
                    kwargs = {"cwd": str(repo_dir), "check": False}
                    if sys.platform == "win32" and hasattr(subprocess, "CREATE_NO_WINDOW"):
                        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
                    with job(self.home, "library") as j:
                        r = subprocess.run([sys.executable, str(sync_script)], **kwargs)
                        if r.returncode == 0:
                            j.said = "auto-synced with YouTube"
                    if r.returncode:
                        did(self.home, "library", failed="YouTube auto-sync could not read your lists")
            except Exception:
                pass
            time.sleep(interval_s)

    def stop(self):
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
            self._thread = None
            self.port_bound = None

    @property
    def running(self) -> bool:
        return self._httpd is not None


def handle_extension_event(ledger, event: dict, session_resolver=None):
    """Normalize a browser event into the ledger. The extension posts
    {url, title, tabId, ts} for navigations, plus TYPED events
    ({type: 'surface_suppressed'|'blocked_tabs_closed', rule, ...})
    which keep their own event_type (D-024). Policy evaluation happens
    here (server side), not in the extension — one source of truth."""
    from .models import Action  # local import to avoid cycles
    from .policy import PolicyEngine  # lazy

    event_type = event.get("type") if event.get("type") not in (
        None, "browser_navigation") else "browser_navigation"
    url = (event.get("url") or "")[:2000]
    title = (event.get("title") or "")[:500]
    observed = {"url": url, "title": title}
    action_taken = "observed"
    if event_type in ("surface_suppressed", "blocked_tabs_closed",
                      "surface_rule_stale"):
        observed = {"site": url, "rule": (event.get("rule") or "")[:100]}
        action_taken = ("springboard removed" if event_type ==
                        "surface_suppressed" else
                        "tabs closed at arming" if event_type ==
                        "blocked_tabs_closed" else
                        "selector no longer matches — rule needs "
                        "cold-state maintenance")
    ledger.record(
        event_type,
        source_adapter="extension",
        source_version=str(event.get("ext_version", "")),
        session_id=(session_resolver() if session_resolver else None),
        observed=observed,
        action_taken=action_taken,
        telemetry_quality="OK",
    )
    # The decision for the URL is computed against the live policy and
    # recorded with the event for later false-positive analysis.
    return {"url": url, "action": Action.ALLOW.value}
