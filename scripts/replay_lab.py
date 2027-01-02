"""The replay lab: the gold standard for what belongs together, replayed after every change.

The ten-plus scenarios of the two outside reviews (fixtures/replay_lab/*.json) are
the benchmark the review asked for: user-confirmed verdicts about connections,
abstentions, attribution and privacy, checked with the engines that run offline
— the resolver's placement, the learning line's deterministic answers, the
detective's collector and validator, and the git evidence.

    python scripts/replay_lab.py              check every law offline, print the measures
    python scripts/replay_lab.py --json       the same, machine-readable
    python scripts/replay_lab.py --record     the operator, consent on: ask the live model
                                              for every scenario marked record, keep the
                                              fresh answers in fixtures/replay_lab/recordings/

Laws fail loudly: a broken law is a red line and a non-zero exit. Hopes never fail:
an honest gap is a number, reported under `hope`, not a shrug. A law that the local
mind cannot check yet belongs in `hope`, not in `gold` — the lab is a measuring
stick first and a gate second, and it says which is which.

For designing and testing only: nothing it reads is put into anybody's Dhriti,
and nothing is asked of any provider unless --record is given.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable, Dict, List, Tuple
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))       # the invented world's fixtures (Model, vec)

FIXTURES = ROOT / "fixtures" / "replay_lab"
RECORDINGS = FIXTURES / "recordings"

Check = Tuple[str, bool, str]                  # (what, ok, detail)


# ------------------------------------------------------------------ my_day
def _run_my_day(scn: dict, record: bool = False) -> List[Check]:
    """The learning line, offline: the deterministic answers only, the way an
    offline day is told (allow_llm=False — a cache may still answer)."""
    from dhriti.my_day import MyDay

    checks: List[Check] = []
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        base = _dt.datetime.strptime(scn["day"], "%Y-%m-%d").replace(hour=12).timestamp()
        d = MyDay(home, now=lambda: base + 7200)
        for e in scn.get("entries", []):
            row = {"id": e["id"], "at": base + e.get("at", 0) * 60, "surface": e.get("surface", "search"),
                   "place": "", "topic": e.get("topic", ""), "step": "close", "mark": e.get("mark", "off"),
                   "goal": e.get("goal", ""), "points": [], "h": "", "parent": e.get("parent", ""),
                   "also": "", "link": "", "sure": "", "move": "deeper",
                   "label": e.get("label") or e.get("topic", ""), "guess": "",
                   "secs": 0, "flag": "", "said": "", "worth": "", "kind": e.get("kind", "know"),
                   "ask": "", "title": "", "chat": e.get("chat", "")}
            d.trail._save(row, False)
        for s in scn.get("spans", []):
            a = base + s.get("at", 0) * 60
            d.screen.run("INSERT INTO span (id, start, end, app, site, topic, entry, kind) VALUES (?,?,?,?,?,?,?,?)",
                         (f"s{a}", a, a + s.get("secs", 0), "Brave", s.get("site", ""), "",
                          s["entry"], s.get("kind", "")))
        threads = {t["id"]: t for t in d.threads(scn["day"], allow_llm=False)}
        gold = scn.get("gold", {})
        for sid, want in (gold.get("learning") or {}).items():
            got = (threads.get(sid) or {}).get("bucket")
            checks.append((f"learning: {sid} is {want}", got == want, f"got {got!r}"))
        for sid in gold.get("own_line", []):
            ok = sid in threads
            checks.append((f"own line: {sid} keeps its own row", ok, "packed away" if not ok else ""))
    return checks


# ------------------------------------------------------------------ pieces
def _run_pieces(scn: dict, record: bool = False) -> List[Check]:
    """The resolver: placement with a recorded answer, the local layer's honest
    abstentions, and the person's own corrections standing through later rounds."""
    from test_observer import Model, vec
    from dhriti import observer as ob
    from dhriti.pieces import EPISODE_GAP, Pieces

    checks: List[Check] = []
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        day0 = _dt.datetime.strptime(scn["day"], "%Y-%m-%d").replace(hour=9)
        clock = {"t": day0.timestamp()}
        o = ob.Observer(home, now=lambda: clock["t"], client=Model())
        p = Pieces(o)

        def add(spec: dict) -> None:
            clock["t"] += 60
            o._read(o.mind(), {"id": spec["id"], "at": clock["t"], "last": clock["t"],
                               "private": spec.get("private", False), "kind": spec["kind"],
                               "surface": spec["surface"], "text": spec["text"], "vec": vec(spec["text"]),
                               "chat": spec.get("chat", ""), "saw": [], "url": spec.get("url", "")})

        for spec in scn.get("steps", []):
            add(spec)

        placed = lambda: {r["step"]: r["piece"] for r in o.run("SELECT * FROM placed")}

        # the local layer alone: what it cannot know, it must not guess
        p.follow()
        before = placed()
        for sid in scn.get("gold", {}).get("abstain_local", []):
            ok = before.get(sid) in (None, "")
            checks.append((f"abstains locally: {sid} is not welded without the model", ok,
                           f"placed into {before.get(sid)!r}"))

        # the recorded rounds: quiet first, so the ask may happen at all. The
        # answers are consumed in order: the first for the day's own steps, the
        # rest for what arrives after the person's corrections and the quiet days
        answers = list(scn.get("asks", []))

        def _ask_once(answer) -> int:
            clock["t"] += EPISODE_GAP + 100
            return p.ask(lambda _prompt, a=answer: a, lambda t: False)

        if answers:
            n = _ask_once(answers.pop(0))
            checks.append(("ask round 1 placed its steps", n > 0, f"placed {n}"))

        # the person's own hand
        for c in scn.get("corrections", []):
            p.move(c["step"], c.get("piece", ""), c.get("name", ""))

        later = scn.get("later")
        if later:
            clock["t"] += later.get("days", 1) * 86400
            for spec in later.get("steps", []):
                add(spec)
            r = len(scn.get("asks", [])) - len(answers) + 1
            while answers:
                n = _ask_once(answers.pop(0))
                checks.append((f"ask round {r} placed its steps", n > 0, f"placed {n}"))
                r += 1

        # private steps are sorted on this laptop alone
        if any(s.get("private") for s in scn.get("steps", [])):
            p.follow(private=True, alone=True)

        now = placed()
        for sid in scn.get("gold", {}).get("corrections_stand", []):
            piece = now.get(sid, "")
            who = next((r["by"] for r in o.run("SELECT * FROM placed WHERE step=?", (sid,))), "")
            checks.append((f"the person's word stands: {sid} stays where they put it",
                           who == "you" and piece != "", f"piece {piece!r} by {who!r}"))

        for group in scn.get("gold", {}).get("together", []):
            pieces = {now.get(sid) for sid in group}
            ok = None not in pieces and "" not in pieces and len(pieces) == 1
            checks.append((f"together: {' and '.join(group)} are one undertaking", ok, f"pieces {pieces}"))

        for a, b in scn.get("gold", {}).get("separate", []):
            pa, pb = now.get(a), now.get(b)
            ok = pa in (None, "") or pb in (None, "") or pa != pb
            checks.append((f"apart: {a} and {b} are not welded", ok, f"{pa!r} / {pb!r}"))

        for sid in scn.get("gold", {}).get("private_never_public", []):
            in_public = sid in now and now[sid] != ""
            priv = next((r["private"] for r in o.run("SELECT private FROM step WHERE id=?", (sid,))), 1)
            pub_piece_names = [q["name"] for q in p.all(False)] + [q["name"] for q in p.all(True)]
            piece = now.get(sid, "")
            its = next((r["name"] for r in o.run(
                "SELECT name FROM piece WHERE id=?", (piece,))) if piece else "")
            ok = (not in_public) or (priv and its not in [q["name"] for q in p.all(False)])
            checks.append((f"privacy: {sid} never appears in a public piece", ok,
                           f"piece {its!r} (private={bool(priv)})"))

        if scn.get("gold", {}).get("episodes"):
            steps: List[dict] = []
            for day in {day0.date() + _dt.timedelta(days=n) for n in range(4)}:
                steps += [s for line in o.lines(day.isoformat()) for s in line["steps"]]
            view = p.day(steps)
            by_name = {q["name"]: q for q in view["pieces"]}
            for name, want in scn["gold"]["episodes"].items():
                q = by_name.get(name)
                got = len(q["episodes"]) if q else 0
                checks.append((f"episodes: {name} has {want} (one continuing undertaking)", got == want,
                               f"got {got}" if q else "no such piece"))
    return checks


# ------------------------------------------------------------------ stories + git
def _build_stories_home(scn: dict, home: Path) -> None:
    d0 = _dt.datetime.strptime(scn["day"], "%Y-%m-%d").replace(hour=9).timestamp()
    c = sqlite3.connect(home / "record.sqlite3")
    c.execute("CREATE TABLE item (id TEXT, at REAL, surface TEXT, place TEXT, text TEXT, title TEXT, url TEXT, private INTEGER, hidden INTEGER)")
    for n, it in enumerate(scn.get("items", [])):
        c.execute("INSERT INTO item VALUES (?,?,?,?,?,?,?,?,?)",
                  (it["id"], d0 + it.get("at", 0) * 60, it.get("surface", "chat"), it.get("place", ""),
                   it["text"], "", "", int(it.get("private", 0)), int(it.get("hidden", 0))))
    c.commit(); c.close()
    res = scn.get("resolver")
    if res:
        # the resolver's own word, as the real observer.sqlite3 would hold it: the
        # pieces that exist and where the day's items were placed
        c = sqlite3.connect(home / "observer.sqlite3")
        c.execute("CREATE TABLE step (id TEXT, at REAL, last REAL, private INTEGER, kind TEXT, surface TEXT, text TEXT)")
        c.execute("CREATE TABLE piece (id TEXT, name TEXT, what TEXT, private INTEGER, at REAL, by TEXT)")
        c.execute("CREATE TABLE placed (step TEXT, piece TEXT, label TEXT, by TEXT, at REAL)")
        for p in res.get("pieces", []):
            c.execute("INSERT INTO piece VALUES (?,?,?,?,?,?)", (p["id"], p["name"], p.get("what", ""), 0, d0, p.get("by", "groq")))
        items = {it["id"]: it for it in scn.get("items", [])}
        for pl in res.get("placed", []):
            it = items.get(pl["step"])
            if it:
                at = d0 + it.get("at", 0) * 60
                c.execute("INSERT INTO step VALUES (?,?,?,?,?,?,?)",
                          (it["id"], at, at + 30, 0, it.get("surface", "search"), it.get("place", ""), it["text"]))
            c.execute("INSERT INTO placed VALUES (?,?,?,?,?)", (pl["step"], pl["piece"], "", pl.get("by", "same"), d0))
        c.commit(); c.close()
    if scn.get("spans"):
        c = sqlite3.connect(home / "screen.sqlite3")
        c.execute("CREATE TABLE span (app TEXT, site TEXT, topic TEXT, start REAL, end REAL, entry TEXT)")
        for s in scn["spans"]:
            a = d0 + s.get("at", 0) * 60
            c.execute("INSERT INTO span VALUES (?,?,?,?,?,?)",
                      (s["app"], s.get("site", ""), s["topic"], a, a + s.get("dur", 0), s.get("entry", "")))
        c.commit(); c.close()
    git = scn.get("git")
    if git:
        repo = home / git["repo"]
        repo.mkdir()
        env = {**os.environ, "GIT_AUTHOR_NAME": "The Operator", "GIT_AUTHOR_EMAIL": "op@example.test",
               "GIT_COMMITTER_NAME": "The Operator", "GIT_COMMITTER_EMAIL": "op@example.test"}
        subprocess.run(["git", "init", "-q"], cwd=repo, env=env, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "The Operator"], cwd=repo, env=env, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "op@example.test"], cwd=repo, env=env, check=True, capture_output=True)
        when = _dt.datetime.strptime(f"{scn['day']} {git['commits'][0]['time']}", "%Y-%m-%d %H:%M") \
            if git.get("commits") else None
        for cm in git.get("commits", []):
            t = _dt.datetime.strptime(f"{scn['day']} {cm['time']}", "%Y-%m-%d %H:%M")
            for n in range(cm.get("files", 1)):
                (repo / f"f{n}.txt").write_text(f"v{n}\n{cm['subject']}", encoding="utf-8")
                subprocess.run(["git", "add", "-A"], cwd=repo, env=env, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", cm["subject"], "-m", cm.get("body", "")],
                           cwd=repo, env={**env, "GIT_AUTHOR_DATE": t.strftime("%Y-%m-%dT%H:%M:%S"),
                                          "GIT_COMMITTER_DATE": t.strftime("%Y-%m-%dT%H:%M:%S")},
                           check=True, capture_output=True)
        (home / "git_repos.txt").write_text(str(repo), encoding="utf-8")
        del when
    agents = scn.get("agent_events")
    if agents:
        # the agents' own record, as the hook receiver would have written it:
        # the same file, the same fields, nothing more
        rows = []
        for e in agents:
            at = (_dt.datetime.strptime(scn["day"], "%Y-%m-%d").replace(hour=9)
                  + _dt.timedelta(minutes=e.get("at", 0)))
            rows.append(json.dumps({**e, "at": at.replace(microsecond=0).isoformat()},
                                   ensure_ascii=False))
        (home / "agent_events.jsonl").write_text("\n".join(rows) + "\n", encoding="utf-8")
    (home / "tester.json").write_text('{"master": "on", "features": {"online_analysis": "on"}}',
                                       encoding="utf-8")


def _model_answer_for(scn: dict) -> dict:
    rec = RECORDINGS / f"{scn['name']}.json"
    if rec.exists():
        return json.loads(rec.read_text(encoding="utf-8"))
    return scn.get("model_answer") or {}


def _run_stories(scn: dict, record: bool = False, part: str = "stories") -> List[Check]:
    from dhriti.projects import ProjectStories

    checks: List[Check] = []
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        _build_stories_home(scn, home)
        st = ProjectStories(home)

        ev = st.gather_day_evidence(scn["day"])
        if part == "git":
            for cm in scn.get("git", {}).get("commits", []):
                row = next((r for r in ev["commits"] if r["subject"] == cm["subject"]), None)
                ok = row is not None and row.get("with") == cm.get("with", [])
                checks.append((f"git: the commit '{cm['subject'][:40]}' carries its co-author as fact",
                               ok, f"row {row}"))
            return checks

        for text in scn.get("gold", {}).get("never_named", []):
            blob = json.dumps(ev, ensure_ascii=False)
            checks.append((f"privacy: {text[:40]!r} never reaches the evidence", text not in blob, "named"))

        # the agents' own record: a session is the agent at work because the tool
        # itself said so; the runner's green is the runner's word
        for w in scn.get("gold", {}).get("agent_sessions", []):
            row = next((r for r in ev.get("agent_sessions", [])
                        if r.get("workspace") == w["workspace"]), None)
            ok = (row is not None and row.get("product") == w["product"]
                  and str(row.get("task", "")).startswith(w["task"]))
            checks.append((f"agents: the {w['product']} session in {w['workspace']} is carried as the agent's own record",
                           ok, f"row {row}"))
        for w in scn.get("gold", {}).get("test_runs", []):
            row = next((r for r in ev.get("test_runs", [])
                        if r.get("workspace") == w["workspace"]), None)
            ok = (row is not None and row.get("green") == w["green"]
                  and row.get("tests") == w["tests"])
            word = "green" if w["green"] else "not green"
            checks.append((f"agents: the test run in {w['workspace']} carries the runner's own word ({word}, {w['tests']} tests)",
                           ok, f"row {row}"))

        for name in scn.get("gold", {}).get("detected", []):
            checks.append((f"workspaces: {name} is detected from the titles", name in ev["detected_projects"],
                          f"got {ev['detected_projects']}"))

        answer = _model_answer_for(scn)
        sent = {}
        def _grab(**kw):
            sent["prompt"] = kw.get("prompt", "")
            return (answer, "replay:lab", 100, 5, False)
        if record:
            out = st.analyze_day(scn["day"], allow_online=True)
            if not out.get("ok") or out.get("source") in ("cache", "miss", "empty"):
                return [(f"record: {scn['name']} answered", False,
                         f"source {out.get('source')!r} — the switch must be on and a key present")]
            RECORDINGS.mkdir(parents=True, exist_ok=True)
            fresh = {"stories": out.get("stories", []), "ruled_out": out.get("ruled_out", [])}
            (RECORDINGS / f"{scn['name']}.json").write_text(
                json.dumps(fresh, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            answer = fresh
        else:
            with mock.patch("dhriti.projects.call_multi_json", mock.Mock(side_effect=_grab)):
                out = st.analyze_day(scn["day"], allow_online=True)
        valid = {e["id"] for e in ev["events"]}

        got = {s["project"]: s for s in out.get("stories", [])}
        for name in scn.get("gold", {}).get("keep_stories", []):
            checks.append((f"kept: the story of {name} is told", name in got, f"got {list(got)}"))
        for name in scn.get("gold", {}).get("drop_stories", []):
            checks.append((f"dropped: the unbacked story of {name} is not told", name not in got, "told anyway"))

        if scn.get("gold", {}).get("ruled_out_only_real"):
            bad = [r["event_id"] for r in out.get("ruled_out", []) if r["event_id"] not in valid]
            checks.append((f"ruled out: only real event ids ({len(bad)} invented)", not bad, f"invented {bad}"))

        if "unbacked_dropped" in (scn.get("gold") or {}):
            want = scn["gold"]["unbacked_dropped"]
            checks.append((f"counted: {want} unbacked stor{'y is' if want == 1 else 'ies are'} said",
                           out.get("unbacked_dropped") == want, f"got {out.get('unbacked_dropped')}"))

        # the reasoning controller's rules, checked offline where they live
        g = scn.get("gold") or {}
        if "events_asked" in g:
            want = set(g["events_asked"]["only"])
            got = {e["id"] for e in ev["events"]}
            checks.append((f"order of asking: only {sorted(want)} are left to the model",
                           got == want, f"got {sorted(got)}"))
            under = next((u for u in ev["undertakings"] if u["name"] == g["events_asked"]["under"]), {})
            placed = {e["id"] for e in under.get("events", [])}
            checks.append((f"order of asking: the placed events ride under {g['events_asked']['under']}",
                           bool(placed) and not (placed & want), f"placed {sorted(placed)}"))
        for line in g.get("prompt_says", []):
            checks.append((f"the question carries the law: {line[:40]!r}",
                           line in sent.get("prompt", ""), "not in the prompt"))
        if "ruled_out_only_open" in g:
            got = [r["event_id"] for r in out.get("ruled_out", [])]
            checks.append((f"the resolver's word is not overruled: only {g['ruled_out_only_open']} may be ruled out",
                           sorted(got) == sorted(g["ruled_out_only_open"]), f"got {got}"))
        if "costumes_refused" in g:
            got = out.get("refused_confidence", 0)
            checks.append((f"a costume is refused: {g['costumes_refused']} invented grades turned away",
                           got == g["costumes_refused"], f"got {got}"))
        if "only_grades" in g:
            grades = {a["confidence"] for s in out.get("stories", []) for a in s.get("linked_apps", [])}
            checks.append((f"only the three words may grade: {sorted(g['only_grades'])}",
                           grades == set(g["only_grades"]), f"got {sorted(grades)}"))
        if "alternate_told_for" in g:
            q = next((s for s in out.get("stories", []) if s.get("project") == g["alternate_told_for"]), None)
            checks.append((f"the stronger story wins: {g['alternate_told_for']} is told from the runner-up",
                           bool(q) and q.get("took") == "alternate", f"got {q and q.get('took')}"))
        if "alternate_shown_for" in g:
            q = next((s for s in out.get("stories", []) if s.get("project") == g["alternate_shown_for"]), None)
            ok = bool(q) and isinstance(q.get("alternate"), dict) and bool(q["alternate"].get("event_ids"))
            checks.append((f"honest uncertainty: {g['alternate_shown_for']} carries its runner-up",
                           ok, f"got {q and q.get('alternate')}"))
        if "differ_says" in g:
            q = next((s for s in out.get("stories", []) if s.get("project") == g["alternate_shown_for"]), {})
            got = (q.get("alternate") or {}).get("differ", [])
            checks.append((f"what would tell them apart is named: {g['differ_says']}",
                           g["differ_says"] in got, f"got {got}"))
    return checks


# ------------------------------------------------------------------ the case file
def _run_case_file(scn: dict, record: bool = False) -> List[Check]:
    """A story is one day, an undertaking goes on: each day's answer is appended
    to its piece's case file, the file rides into the next day's question, and the
    piece's card shows the whole file. One home, three days, the answers mocked
    (or the operator's recordings)."""
    from dhriti.projects import ProjectStories

    checks: List[Check] = []
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        piece = scn["piece"]
        c = sqlite3.connect(home / "record.sqlite3")
        c.execute("CREATE TABLE item (id TEXT, at REAL, surface TEXT, place TEXT, text TEXT, title TEXT, url TEXT, private INTEGER, hidden INTEGER)")
        o = sqlite3.connect(home / "observer.sqlite3")
        o.execute("CREATE TABLE step (id TEXT, at REAL, last REAL, private INTEGER, kind TEXT, surface TEXT, text TEXT)")
        o.execute("CREATE TABLE piece (id TEXT, name TEXT, what TEXT, private INTEGER, at REAL, by TEXT)")
        o.execute("CREATE TABLE placed (step TEXT, piece TEXT, label TEXT, by TEXT, at REAL)")
        o.execute("INSERT INTO piece VALUES (?,?,?,?,?,?)", (piece["id"], piece["name"], piece.get("what", ""), 0, 0, "groq"))
        day_ts = {}
        for d in scn.get("days", []):
            d0 = _dt.datetime.strptime(d["day"], "%Y-%m-%d").replace(hour=9).timestamp()
            day_ts[d["day"]] = d0
            for it in d.get("items", []):
                at = d0 + it.get("at", 0) * 60
                c.execute("INSERT INTO item VALUES (?,?,?,?,?,?,?,?,?)",
                          (it["id"], at, it.get("surface", "search"), it.get("place", ""), it["text"], "", "", 0, 0))
                o.execute("INSERT INTO step VALUES (?,?,?,?,?,?,?)",
                          (it["id"], at, at + 30, 0, it.get("surface", "search"), it.get("place", ""), it["text"]))
                o.execute("INSERT INTO placed VALUES (?,?,?,?,?)", (it["id"], piece["id"], "", "same", at))
        c.commit(); c.close()
        o.commit(); o.close()
        (home / "tester.json").write_text('{"master": "on", "features": {"online_analysis": "on"}}',
                                           encoding="utf-8")

        st = ProjectStories(home)
        for d in scn.get("days", []):
            rec = RECORDINGS / f"{scn['name']}__{d['day']}.json"
            answer = json.loads(rec.read_text(encoding="utf-8")) if rec.exists() else d.get("model_answer") or {}
            sent = {}
            def _grab(**kw):
                sent["prompt"] = kw.get("prompt", "")
                return (answer, "replay:lab", 100, 5, False)
            if record:
                out = st.analyze_day(d["day"], allow_online=True)
                if out.get("ok") and out.get("source") not in ("cache", "miss", "empty"):
                    RECORDINGS.mkdir(parents=True, exist_ok=True)
                    fresh = {"stories": out.get("stories", []), "ruled_out": out.get("ruled_out", [])}
                    rec.write_text(json.dumps(fresh, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                    answer = fresh
                else:
                    checks.append((f"record: {scn['name']} {d['day']} answered", False,
                                   f"source {out.get('source')!r}"))
                    continue
            else:
                with mock.patch("dhriti.projects.call_multi_json", mock.Mock(side_effect=_grab)):
                    out = st.analyze_day(d["day"], allow_online=True)
            g = d.get("gold") or {}
            row = None
            try:
                c = sqlite3.connect(home / "observer.sqlite3", timeout=5)
                row = c.execute("SELECT said, evidence, change FROM case_file WHERE piece=? AND day=?",
                                (piece["id"], d["day"])).fetchone()
                c.close()
            except Exception:
                row = None
            if "said" in g:
                checks.append((f"the file: {d['day']} carries what the day said",
                               bool(row) and str(row[0]).startswith(g["said"][:40]), f"row {row}"))
            if "evidence" in g:
                checks.append((f"the file: {d['day']} carries its evidence count",
                               bool(row) and int(row[1] or 0) == g["evidence"], f"row {row}"))
            if "prompt_carries" in g:
                checks.append((f"the file rides into the next question: {g['prompt_carries'][:40]!r}",
                               g["prompt_carries"] in sent.get("prompt", ""), "not in the prompt"))
            if "change_named" in g:
                checks.append((f"a contradiction is named as a contradiction",
                               bool(row) and g["change_named"] in str(row[2] or ""), f"change {row and row[2]!r}"))

        try:
            c = sqlite3.connect(home / "observer.sqlite3", timeout=5)
            rows = c.execute("SELECT day FROM case_file WHERE piece=? ORDER BY day", (piece["id"],)).fetchall()
            c.close()
        except Exception:
            rows = []
        g = scn.get("gold") or {}
        if "file_rows" in g:
            checks.append((f"the file holds {g['file_rows']} days, appended not re-decided",
                           len(rows) == g["file_rows"], f"got {len(rows)}: {[r[0] for r in rows]}"))
        if "file_days" in g:
            checks.append(("the file carries its dates",
                           [r[0] for r in rows] == g["file_days"], f"got {[r[0] for r in rows]}"))

        # the piece's card: the whole file, shown where the piece lives
        if "card_shows" in g:
            from dhriti import observer as ob
            from dhriti.pieces import Pieces
            last = scn["days"][-1]
            o = ob.Observer(home, now=lambda: day_ts[last["day"]] + 3600)
            steps = [{"id": it["id"], "at": day_ts[last["day"]] + it.get("at", 0) * 60,
                     "last": day_ts[last["day"]] + it.get("at", 0) * 60 + 30,
                     "kind": it.get("surface", "search"), "surface": it.get("place", ""),
                     "text": it["text"]} for it in last.get("items", [])]
            view = Pieces(o).day(steps)
            q = next((p for p in view["pieces"] if p["name"] == piece["name"]), None)
            got = len((q or {}).get("file", []))
            checks.append((f"the card shows the file: {g['card_shows']} days on {piece['name']}",
                           got == g["card_shows"], f"got {got}"))
    return checks


RUNNERS: Dict[str, Callable[[dict, bool], List[Check]]] = {
    "my_day": _run_my_day,
    "pieces": _run_pieces,
    "stories": _run_stories,
    "case_file": _run_case_file,
    "git": lambda scn, record: _run_stories(scn, record, part="git"),
}


# ------------------------------------------------------------------ hope (measured, never failed)
def _measure_hope(scn: dict) -> List[Check]:
    """What is aimed for but not yet true. Reported as numbers, never as failure."""
    hope = scn.get("hope") or {}
    out: List[Check] = []
    if "separate" in hope:
        # today the local mind has no chat-segmentation: the honest answer is measured, not pretended
        out.append((f"hope: {' and '.join(hope['separate'][0])} split without the model", False,
                    hope.get("note", "not yet true")))
    return out


# ------------------------------------------------------------------ the lab
def run_all(record: bool = False, only: str = "", as_json: bool = False) -> int:
    files = sorted(FIXTURES.glob("*.json"))
    if only:
        files = [f for f in files if only in f.stem]
    laws_fail: List[Tuple[str, str, str]] = []
    hopes_total = hopes_met = 0
    lines: List[str] = []
    machine: List[dict] = []
    for f in files:
        scn = json.loads(f.read_text(encoding="utf-8"))
        checks: List[Check] = []
        for engine in scn.get("engines", []):
            runner = RUNNERS.get(engine)
            if runner:
                try:
                    checks += runner(scn, record)
                except Exception as e:                     # a broken harness is a red law, not a crash
                    checks.append((f"{engine} ran", False, f"{type(e).__name__}: {e}"))
        hoped = _measure_hope(scn)
        hopes_total += len(hoped)
        hopes_met += sum(1 for _, ok, _ in hoped if ok)
        bad = [(w, d) for w, ok, d in checks if not ok]
        laws_fail += [(scn["name"], w, d) for w, d in bad]
        lines.append(f"{scn['name']:28} laws {len(checks) - len(bad)}/{len(checks)}"
                     + (f"   hope {sum(1 for _, ok, _ in hoped if ok)}/{len(hoped)}" if hoped else ""))
        if bad:
            for w, d in bad:
                lines.append(f"    X {w}  —  {d}")
        machine.append({"name": scn["name"], "checks": [{"what": w, "ok": ok, "detail": d} for w, ok, d in checks],
                        "hopes": [{"what": w, "ok": ok, "detail": d} for w, ok, d in hoped]})
    if as_json:
        print(json.dumps({"laws_failed": len(laws_fail), "hopes": [hopes_met, hopes_total], "scenarios": machine},
                         ensure_ascii=False, indent=1))
    else:
        print("\n".join(lines))
        print(f"\nlaws: {sum(1 for m in machine for c in m['checks'] if c['ok'])} held,"
              f" {len(laws_fail)} failed   hope: {hopes_met}/{hopes_total} true today")
    return 1 if laws_fail else 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--record", action="store_true", help="ask the live model for every scenario marked record"
                                                          " (the operator, consent on); needs the switch and a key")
    ap.add_argument("--only", default="", help="run the scenarios whose name contains this")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(run_all(record=a.record, only=a.only, as_json=a.json))


if __name__ == "__main__":
    main()
