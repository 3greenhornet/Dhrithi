"""Capture crisp GitHub showcase screenshots from an isolated 21-day simulated Dhriti run.

- Uses a completely fictional, sanitized 3-week dataset in scratch/demo_home/
  (ZERO personal data, never touches ~/.dhriti or the live daemon on 7311).
- Starts a temporary BridgeServer on 127.0.0.1:7322.
- Uses headless Google Chrome to capture high-res PNGs into docs/screenshots/.
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dhriti import bridge as B
from dhriti.butler import Butler
from dhriti.commitments import Commitments
from dhriti.focus import FocusStore
from dhriti.hypotheses import Hypotheses
from dhriti.pipeline import IncomingEvent, IntelligencePipeline
from dhriti.tester import TesterStore

DEMO_HOME = ROOT / "scratch" / "demo_home"
SHOT_DIR = ROOT / "docs" / "screenshots"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PORT = 7322


def _seed_demo(home: Path) -> None:
    if home.exists():
        shutil.rmtree(home, ignore_errors=True)
    home.mkdir(parents=True, exist_ok=True)

    # 1. Tester settings + Undo snapshot for /guide#recipes
    ts = TesterStore(home)
    ts.set_level("mark_only", "on", "demo")
    ts.set_level("observer", "on", "demo")
    ts.set_level("screen_time", "on", "demo")
    ts.set_level("checklist_overlay", "on", "demo")
    ts.set_level("search_escape", "on", "demo")
    (home / "recipe_undo.json").write_text(
        json.dumps({"id": "silent", "label": "Observe silently", "at": time.time() - 600, "previous": {"mark_only": "off"}}),
        encoding="utf-8",
    )

    # 2. Today's goals
    fs = FocusStore(home)
    fs.add_goal("Core Java & SQL placement prep", source="demo")
    fs.add_goal("System Design caching notes", source="demo")
    fs.add_goal("Finish Dhriti documentation & demos", source="demo")

    # 3. Commitments (/goals)
    today = dt.date.today()
    cm = Commitments(home)
    cm.add(
        "Backend Placement Mock OA",
        (today + dt.timedelta(days=4)).isoformat(),
        [
            ("SQL Joins & Window Functions", ["sql", "joins", "window"], "high"),
            ("Core Java OOP & Collections", ["java", "hashmap", "oop"], "high"),
            ("Timed DSA Graph Practice", ["dsa", "graph", "bfs"], "normal"),
        ],
        authority="promised",
    )
    cm.add(
        "Final Year Project Demo Review",
        (today + dt.timedelta(days=9)).isoformat(),
        [
            ("Architecture & Benchmarks Deck", ["architecture", "benchmark", "slides"], "high"),
            ("Live Extension Repair Walkthrough", ["repair", "exam", "demo"], "normal"),
        ],
        authority="promised",
    )

    # 4. Rival explanations (/now)
    hyp = Hypotheses(home)
    goal = "Core Java & SQL placement prep"
    hyp.observe(goal, "off-focus: java hashmap internal working walkthrough (youtube) [searched]", {"from_search": True, "topic_sim": 0.62})
    hyp.observe(goal, "off-focus: bonsai pruning documentary (youtube) [watched from saved vidura playlist]", {"in_vidura": True, "origin": "vidura", "topic_sim": 0.08})
    hyp.observe(goal, "off-focus: returned to sql window functions practice [came back resumed]", {"returned_to_goal": True, "topic_sim": 0.71})

    # 5. Butler English drafts (/now)
    b = Butler(home)
    b.choose("sir")
    b.choose_manner("quiet")

    # 6. Populate live Shadow Pipeline decisions (/now -> Shadow pipeline)
    now = time.time()
    pipe = IntelligencePipeline()
    B._SHADOW_PIPE = pipe
    B._SHADOW_LOG.clear()
    events = [
        ("d1", now - 3200, "i am studying sql joins and window functions for placement interviews", "gemini", "search", (1, 0, 0, 0), 240, 0.85, 0.90, False),
        ("d2", now - 2950, "next ?", "gemini", "direct", (1, 0, 0, 0), 180, 0.80, 0.85, False),
        ("d3", now - 2700, "1. allow both  2. c  3. CHAR(2), DECIMAL", "gemini", "direct", (1, 0, 0, 0), 150, 0.80, 0.85, False),
        ("d4", now - 2400, "java hashmap collision handling tutorial", "youtube", "search", (0.9, 0.1, 0, 0), 360, 0.72, 0.78, True),
        ("d5", now - 1900, "restoring a japanese larch bonsai tree", "youtube", "vidura", (0, 1, 0, 0), 420, 0.10, 0.05, False),
        ("d6", now - 1200, "acid properties in sql transactions", "search", "search", (1, 0, 0, 0), 95, 0.88, 0.90, True),
        ("d7", now - 600, "evaluate my github repo and check if unique", "gemini", "direct", (0, 0, 1, 0), 40, 0.15, 0.20, False),
        ("d8", now - 300, "are you taking shortcuts or lazy approaches?", "gemini", "direct", (0, 0, 1, 0), 35, 0.20, 0.20, False),
        ("d9", now - 60, "audit again and tell me what else is missing", "gemini", "direct", (0, 0, 1, 0), 30, 0.18, 0.15, False),
    ]
    for eid, at, text, surf, prov, vec, dwell, lsim, gsim, fresh in events:
        out = pipe.process(IncomingEvent(
            event_id=eid, at=at, text=text, tab_id=surf, domain=surf,
            vec=vec, dwell_s=dwell, provenance=prov, fresh_search=fresh,
            local_sim=lsim, goal_sim=gsim,
            seam="tab_switch" if surf == "youtube" else None,
        ))
        B._SHADOW_LOG.append({
            "at": at,
            "event_id": eid,
            "parent_id": out.link.parent_id or "",
            "echo_id": out.link.also_id if out.link.is_echo else "",
            "surface": surf,
            "mode": out.partition.mode,
            "lane": out.route.lane_id,
            "route": out.route.action,
            "link": out.link.action,
            "echo": out.link.is_echo,
            "pinball": out.route.pinball,
            "drift": out.drift.state,
            "log_odds": out.drift.log_odds,
            "stance": out.stance.stance if out.stance else "neutral_lookup",
            "stance_inherited": bool(out.stance and out.stance.inherited),
            "meta_prompt": out.meta_mirror.message if (out.meta_mirror and out.meta_mirror.prompt_user) else "",
            "prompt": out.delivered_prompt.message if out.delivered_prompt else "",
            "text": text[:60],
        })


def _install_demo_map_mock() -> None:
    """Provide a crisp 3-week simulated topic graph strictly in this showcase script."""
    orig = B.BridgeHandler._observer_route

    def _demo_obs(self, path, p):
        if path == "/api/observer/view":
            today = dt.date.today()
            days_28 = [((today - dt.timedelta(days=27 - i)).isoformat(), (i % 3 != 0 and i > 4)) for i in range(28)]

            def _item(iid, label, steps, days, quiet, hours, stage="deepening", on=None):
                return {
                    "id": iid, "name": [label], "stage": stage, "steps": steps, "days": days,
                    "quiet": quiet, "hours": hours, "lines": max(1, days // 2), "hidden": False,
                    "on": on if on is not None else [k for k in range(28) if k >= quiet and k % 2 == 0][:days],
                    "said": f"{hours} h across {days} days",
                }

            ints = [
                _item("sql", "SQL & Joins", 84, 14, 0, 11.4, "deepening"),
                _item("java", "Core Java & OOP", 96, 16, 0, 14.2, "deepening"),
                _item("dsa", "DSA & Graphs", 62, 11, 1, 8.6, "deepening"),
                _item("sys", "System Design", 44, 8, 2, 6.1, "awake again"),
                _item("dhriti", "Dhriti Architecture", 78, 13, 0, 12.8, "deepening"),
                _item("ui", "Dashboard UI", 35, 6, 3, 4.5, "followed"),
                _item("bonsai", "Bonsai (rest)", 18, 4, 2, 2.3, "shelf"),
                _item("film", "Classic Cinema", 29, 7, 5, 3.9, "shelf"),
                _item("music", "Ambient Music", 41, 12, 0, 6.8, "shelf"),
            ]
            web = [
                {"a": "sql", "b": "java", "n": 9, "maybe": 2},
                {"a": "java", "b": "dsa", "n": 11, "maybe": 1},
                {"a": "dsa", "b": "sys", "n": 6, "maybe": 2},
                {"a": "java", "b": "dhriti", "n": 8, "maybe": 3},
                {"a": "dhriti", "b": "ui", "n": 12, "maybe": 1},
                {"a": "sys", "b": "dhriti", "n": 4, "maybe": 2},
                {"a": "dhriti", "b": "music", "n": 5, "maybe": 0},
                {"a": "bonsai", "b": "film", "n": 0, "maybe": 3},
                {"a": "sql", "b": "sys", "n": 4, "maybe": 1},
            ]
            week = {
                "grew": [
                    {"name": "Core Java & OOP", "new": 28, "hours": 4.6, "said": "steady practice"},
                    {"name": "SQL & Joins", "new": 22, "hours": 3.8, "said": "placement prep"},
                ],
                "came_back": [{"name": "DSA & Graphs", "gap": 3}],
                "put_off": [{"name": "System Design", "quiet": 2, "said": "caching notes"}],
                "sure": 0.78, "sure_of": 9,
            }
            patterns = [
                {"title": "Study → Music → Study", "count": 9, "note": "Background music stays in its own quiet lane."},
                {"title": "Java → Search → AI Mode → Java", "count": 14, "note": "Fact-checking loop returns cleanly to Java."},
            ]
            return self._send(200, {
                "ok": True, "on": True, "born": time.time() - 21 * 86400,
                "interests": ints, "web": web, "ways": [], "week": week,
                "drift": [], "patterns": patterns,
                "day": today.isoformat(), "days": [(today - dt.timedelta(days=1)).isoformat(), today.isoformat()],
                "lines": [
                    {
                        "id": "l1", "about": ["SQL & Joins"], "thought": [{"seems": "SQL placement prep", "by": "ai", "steps": ["s1", "s2", "s3"]}],
                        "readings": [{"text": "SQL placement prep", "for": 3, "against": 0, "not_sure": False, "runner": "Backend project"}],
                        "steps": [
                            {"id": "s1", "at": time.time() - 14400, "kind": "search", "surface": "google", "text": "SQL joins & window functions", "parent": "", "bridge": "", "sure": "", "move": "", "words": [], "hidden": False, "url": "https://example.com/sql"},
                            {"id": "s2", "at": time.time() - 13800, "kind": "ask", "surface": "gemini", "text": "Why does LEFT JOIN keep NULL?", "parent": "s1", "bridge": "question", "sure": "fact", "move": "deeper", "words": ["join", "null"], "hidden": False, "url": "https://example.com/sql-q"},
                            {"id": "s3", "at": time.time() - 13100, "kind": "video", "surface": "youtube", "text": "Second-highest salary in SQL", "parent": "s2", "bridge": "offered", "sure": "clear", "move": "deeper", "words": ["salary"], "hidden": False, "url": "https://example.com/sql-v"},
                            {"id": "s4", "at": time.time() - 10200, "kind": "search", "surface": "google", "text": "ACID properties in SQL transactions", "parent": "s3", "bridge": "subject", "sure": "clear", "move": "deeper", "words": ["sql"], "hidden": False, "url": "https://example.com/acid"},
                        ],
                    },
                    {
                        "id": "l2", "about": ["Bonsai"], "thought": [{"seems": "Deliberate rest", "by": "ai", "steps": ["b1"]}],
                        "readings": [{"text": "Deliberate rest (Vidura)", "for": 2, "against": 0, "not_sure": False, "runner": ""}],
                        "steps": [
                            {"id": "b1", "at": time.time() - 9600, "kind": "video", "surface": "vidura", "text": "Japanese Larch Bonsai restoration", "parent": "s4", "bridge": "next", "sure": "maybe", "move": "jump", "words": [], "hidden": False, "url": "https://example.com/bonsai"},
                            {"id": "b2", "at": time.time() - 8400, "kind": "video", "surface": "vidura", "text": "Chinese Juniper Bonsai pruning", "parent": "b1", "bridge": "subject", "sure": "clear", "move": "deeper", "words": ["bonsai"], "hidden": False, "url": "https://example.com/bonsai2"},
                        ],
                    },
                    {
                        "id": "l3", "about": ["Core Java"], "thought": [{"seems": "Core Java & OOP", "by": "ai", "steps": ["j1"]}],
                        "readings": [{"text": "Core Java interview prep", "for": 3, "against": 0, "not_sure": False, "runner": ""}],
                        "steps": [
                            {"id": "j1", "at": time.time() - 6200, "kind": "search", "surface": "google", "text": "Java HashMap internal working", "parent": "", "bridge": "", "sure": "you", "move": "", "words": [], "hidden": False, "url": "https://example.com/hashmap"},
                            {"id": "j2", "at": time.time() - 5600, "kind": "ask", "surface": "gemini", "text": "Static vs instance variable in Java", "parent": "j1", "bridge": "subject", "sure": "clear", "move": "deeper", "words": ["java"], "hidden": False, "url": "https://example.com/static"},
                            {"id": "j3", "at": time.time() - 4800, "kind": "page", "surface": "github", "text": "Dhriti architecture & Shadow pipeline", "parent": "j2", "bridge": "offered", "sure": "fact", "move": "jump", "words": [], "hidden": False, "url": "https://github.com/3greenhornet/Dhrithi"},
                        ],
                    },
                ],
                "pieces": {
                    "of": {"s1": "p1", "s2": "p1", "s3": "p1", "s4": "p1", "b1": "p2", "b2": "p2", "j1": "p3", "j2": "p3", "j3": "p3"},
                    "label": {
                        "s1": "SQL joins", "s2": "LEFT JOIN NULL", "s3": "2nd highest salary", "s4": "ACID transactions",
                        "b1": "Larch Bonsai", "b2": "Juniper Bonsai",
                        "j1": "Java HashMap", "j2": "static vs instance", "j3": "Dhriti shadow",
                    },
                    "waiting": 0, "loose": [], "others": [],
                    "pieces": [
                        {"id": "p1", "name": "SQL placement prep", "by": "you", "hidden": False, "what": "Joins, window functions, and ACID transactions.", "kinds": {"search": 2, "ask": 1, "video": 1}, "steps": ["s1", "s2", "s3", "s4"], "start": time.time() - 14400, "end": time.time() - 10200, "days": 14},
                        {"id": "p2", "name": "Deliberate rest (Vidura)", "by": "laptop", "hidden": False, "what": "Two saved bonsai restoration videos.", "kinds": {"video": 2}, "steps": ["b1", "b2"], "start": time.time() - 9600, "end": time.time() - 8400, "days": 4},
                        {"id": "p3", "name": "Core Java & Dhriti", "by": "you", "hidden": False, "what": "HashMap internals, static vs instance, and repo work.", "kinds": {"search": 1, "ask": 1, "page": 1}, "steps": ["j1", "j2", "j3"], "start": time.time() - 6200, "end": time.time() - 4800, "days": 16},
                    ],
                },
                "helped": {"sentence": {"kept": 5, "not_it": 1, "yours": 2, "open": 1}, "ask": {"answered": 3}, "mark": {"right": 9, "wrong": 1}},
                "asking": {"all": 4, "parts": {"links": {"n": 2, "cached": 1}, "chats": {"n": 2, "cached": 1}}, "left": [96, 100]},
            })
        return orig(self, path, p)

    B.BridgeHandler._observer_route = _demo_obs
    orig_now = B.BridgeHandler._now_route

    def _demo_now(self, path, p=None):
        if path == "/api/now":
            now = time.time()
            return self._send(200, {
                "ok": True,
                "now": now,
                "recording": True,
                "testing": True,
                "today": {"kept": 24, "linked": 19, "lines": 4, "changed": 2, "chats": 3},
                "groq": [],
                "jobs": [
                    {"id": "observer", "name": "Observer", "state": "ready", "said": "4 active lanes", "at": now - 8},
                    {"id": "sidecar", "name": "Local model", "state": "ready", "said": "warm on 8765", "at": now - 5},
                ],
                "feed": [
                    {"kind": "you", "at": now - 90, "text": "acid properties in sql transactions", "surface": "search", "made": [["Lane", "lane-1 (SQL & Joins)"], ["Stance", "participant_study"]]},
                    {"kind": "you", "at": now - 240, "text": "1. allow both  2. c  3. CHAR(2), DECIMAL", "surface": "gemini", "made": [["Stance", "participant_study (inherited)"], ["SPRT", "settled"]]},
                    {"kind": "job", "at": now - 420, "text": "Rival explanations updated: 6 competing stories kept alive (contrarian at 30%).", "surface": "hypotheses", "made": []},
                ],
            })
        return orig_now(self, path) if p is None else orig_now(self, path, p)

    B.BridgeHandler._now_route = _demo_now


def _shoot(url: str, out_path: Path, size: str = "1440,960") -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        CHROME,
        "--headless=new",
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        "--hide-scrollbars",
        f"--window-size={size}",
        "--virtual-time-budget=6000",
        f"--screenshot={out_path}",
        url,
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
    kb = out_path.stat().st_size / 1024 if out_path.exists() else 0
    print(f"Captured {out_path.name} ({kb:.0f} KB)")


def main() -> None:
    _seed_demo(DEMO_HOME)
    _install_demo_map_mock()
    state = B.BridgeState()
    state.publish_status({"daemon": "running"})
    srv = B.BridgeServer("127.0.0.1", PORT, "demo-token", state, home=DEMO_HOME)
    th = threading.Thread(target=srv.start, daemon=True)
    th.start()
    time.sleep(1.5)
    try:
        shots = [
            (f"http://127.0.0.1:{PORT}/thoughts", SHOT_DIR / "thoughts-tree.png", "1440,1040"),
            (f"http://127.0.0.1:{PORT}/now", SHOT_DIR / "now-shadow-hypotheses.png", "1440,1450"),
            (f"http://127.0.0.1:{PORT}/guide#recipes", SHOT_DIR / "guide-recipes.png", "1440,980"),
            (f"http://127.0.0.1:{PORT}/map", SHOT_DIR / "map-weeks.png", "1440,960"),
            (f"http://127.0.0.1:{PORT}/guide#intentions", SHOT_DIR / "guide-intentions.png", "1440,960"),
        ]
        for url, out, sz in shots:
            _shoot(url, out, sz)
    finally:
        try:
            srv.stop()
        except Exception:
            pass


if __name__ == "__main__":
    main()
