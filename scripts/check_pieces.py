"""How well steps are sorted into pieces, on the invented people of tests/piece_samples.py.

    python scripts/check_pieces.py --part tune            two people, four requests to Groq (kept in <home>/check_pieces.json, asked once)
    python scripts/check_pieces.py --part hold            the exam: once per change
    python scripts/check_pieces.py --part hold --laptop   without the online model (what private windows get)
"""
import argparse
import hashlib
import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
sys.stdout.reconfigure(encoding="utf-8")
import piece_samples as P  # noqa: E402
from dhriti.observer import Observer  # noqa: E402
from dhriti.pieces import Pieces  # noqa: E402
from dhriti.semantic import SidecarClient, normalize  # noqa: E402
from dhriti.trail_links import Busy, ask_whole  # noqa: E402


def score(pairs):
    """pairs: [(label, piece)] of one person. B-cubed: for each entry, how pure its piece is and how much of its own it holds."""
    own = [(w if w != "-" else f"-{i}", g or f"loose{i}") for i, (w, g) in enumerate(pairs)]
    pure = sum(sum(b == (w, g) for b in own) / sum(b[1] == g for b in own) for w, g in own) / len(own)
    whole = sum(sum(b == (w, g) for b in own) / sum(b[0] == w for b in own) for w, g in own) / len(own)
    return pure, whole


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", choices=("tune", "hold"), default="tune")
    ap.add_argument("--laptop", action="store_true")
    ap.add_argument("--home", default=str(Path.home() / ".dhriti"))
    ap.add_argument("--model", default="openai/gpt-oss-120b", help="every model has a free allowance of its own")
    a = ap.parse_args()
    from dhriti.focus import FocusStore
    kept = Path(a.home) / "check_pieces.json"
    have, env = json.loads(kept.read_text(encoding="utf-8")) if kept.exists() else {}, FocusStore(a.home).day()["llm"]["env_file"]
    client, new = SidecarClient(a.home, timeout=60), 0

    def model(p):
        nonlocal new
        k = hashlib.sha256((a.model + p).encode()).hexdigest()
        if k not in have:
            for last in (False, False, True):
                try:
                    have[k], new = ask_whole(env, p, 40, a.model), new + 1
                    break
                except Busy as b:           # so many words a minute; a day's end is not waited for
                    if last or b.wait > 65:
                        raise SystemExit(f"{a.model}: Groq's limit, free again in {b.wait / 60:.0f} minutes")
                    time.sleep(b.wait + 1)
            kept.write_text(json.dumps(have, ensure_ascii=False), encoding="utf-8")
        return have[k]
    marks = []
    for who, rounds in (P.TUNE if a.part == "tune" else P.HOLD).items():
        with tempfile.TemporaryDirectory() as tmp:
            t, n, want = [1_798_000_000.0], 0, {}
            o = Observer(tmp, now=lambda: t[0])
            for rows in rounds:
                vec = [normalize(v) for v in client.embed([r[4] for r in rows])]
                for (kind, gap, chat, label, text), v in zip(rows, vec):
                    t[0] += gap * 60 + 20
                    n += 1
                    want[f"s{n}"] = (label, text)
                    s = {"id": f"s{n}", "at": t[0], "last": t[0], "private": False, "kind": "search" if kind == "s" else "ask", "surface": "Google" if kind == "s" else "chatgpt.com", "text": text, "vec": v, "chat": chat, "saw": []}
                    o._read(o.mind(), s)
                t[0] += 700
                p = Pieces(o)
                p.follow(alone=a.laptop)
                if not a.laptop:
                    p.ask(model, lambda x: False)
            at = {r["step"]: r for r in o.run("SELECT * FROM placed")}
            names = {r["id"]: r for r in o.run("SELECT * FROM piece")}
            pure, whole = score([(w, (at.get(s) or {}).get("piece", "")) for s, (w, _) in want.items()])
            marks.append((pure, whole))
            print(f"\n== {who}: pure {pure:.0%}, whole {whole:.0%}, {len(set(w for w, _ in want.values() if w != '-'))} pieces by hand, {len(names)} found")
            for k, x in [*names.items(), ("", {"name": "(loose)", "what": ""})]:
                got = [(w, (at[s]["label"] or t)[:44]) for s, (w, t) in want.items() if s in at and at[s]["piece"] == k]
                if got:
                    print(f"  {x['name']} | {x['what']}\n      " + "; ".join(f"{l} [{w}]" for w, l in got))
            if len(at) < len(want):
                print("  not placed:", len(want) - len(at))
    print(f"\n{a.part}: pure {sum(m[0] for m in marks) / len(marks):.0%}, whole {sum(m[1] for m in marks) / len(marks):.0%}. Requests now: {new}")


main()
