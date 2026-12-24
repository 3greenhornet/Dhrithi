#!/usr/bin/env python3
"""Does the sentence for a line of thought say what holds it together, and stay silent when nothing does?

Fifteen invented lines of very different people. The last four are traps: steps that only follow each other. Answers are
kept in a file, so that looking again costs nothing: the free Groq key allows 100 requests a day. A first run costs three.

    python scripts/check_thoughts.py [--ask]

Two wordings were changed after the first run (2026-12-25), so its numbers in docs/PLAN.md are for nearly the same lines.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dhriti.thought import prompt  # noqa: E402

# (what a reader would say, the steps; "" = a page or video was opened)
LINES = (
    ("the cars in Bond films", ["james bond movies in order", "", "aston martin db5 history", "lotus esprit submarine car", "bmw z8 price"]),
    ("films with a rainy neon night mood", ["blade runner 2049", "movies like drive 2011", "neon rain city film list", "", "chungking express"]),
    ("choosing between two laptops for editing video", ["macbook air m3 vs thinkpad x1", "how much ram for video editing", "", "thinkpad x1 battery life real", "macbook air throttling"]),
    ("getting a sick tomato plant well", ["tomato leaves curling", "whitefly on underside of leaves", "neem oil how often", ""]),
    ("moving to Lisbon", ["average rent lisbon 2026", "d7 visa income requirement", "is alfama noisy", "international schools lisbon"]),
    ("why bread does not rise", ["sourdough dense inside", "starter float test", "kitchen 17 degrees proofing time"]),
    ("learning to join tables in SQL, preparing for an interview", ["sql inner join vs left join", "", "sql interview questions joins", "find duplicate rows sql", "window functions explained"]),
    ("the people behind codebreaking and early computing", ["bletchley park", "joan clarke", "eniac programmers", "margaret hamilton apollo code"]),
    ("fixing a dripping tap", ["tap drips when closed", "ceramic cartridge 35mm", "how to turn off water under sink", ""]),
    ("started with a river, moved to food of the region", ["how long is the mekong", "luang prabang night market", "", "laap recipe", "sticky rice basket where to buy"]),
    ("a birthday for a child who likes dinosaurs", ["dinosaur cake easy", "party games age 6", "t rex costume grown up", "indoor venue sunday"]),
    ("", ["weather tomorrow", "champions league final date", "convert 30 usd to eur"]),
    ("", ["how to screenshot on windows", "capital of peru", "chicken soup recipe"]),
    ("", ["speed test", "post office opening hours", "synonym for important", "years of the ming dynasty"]),
    ("", ["tyre pressure hatchback", "who wrote middlemarch"]),
)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ask", action="store_true", help="spend up to three requests")
    ap.add_argument("--home", default=str(Path.home() / ".dhriti"))
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    store = Path(tempfile.gettempdir()) / "dhriti_check_thoughts.json"
    kept, silent, spoke = json.loads(store.read_text()) if store.exists() else {}, 0, 0
    for k in range(0, len(LINES), 5):
        part = LINES[k:k + 5]
        p = prompt([{"steps": s} for _, s in part])
        key = hashlib.sha1(p.encode()).hexdigest()
        if key not in kept:
            if not a.ask:
                print("not asked yet: --ask")
                continue
            from dhriti.focus import FocusStore
            from dhriti.trail_links import ask_whole
            kept[key] = ask_whole(FocusStore(Path(a.home)).day()["llm"]["env_file"], p, 30)
            store.write_text(json.dumps(kept))
        got = {i.get("line"): i for i in kept[key].get("items", [])}
        for n, (want, steps) in enumerate(part, 1):
            i = got.get(n, {})
            says = i.get("seems") or ""
            silent += not want and not says
            spoke += bool(want and says)
            print(f"{'reader':8}{want or '(nothing holds it together)'}\n{'model':8}{says or '(silent)'}  [{i.get('sure')}, steps {i.get('rests_on')} of {len(steps)}]" + "".join(f"\n{'or':8}{o}" for o in i.get("others") or []) + "\n")
    print(f"spoke on {spoke}/{sum(bool(w) for w, _ in LINES)} real lines, silent on {silent}/{sum(not w for w, _ in LINES)} traps. Whether it is right, a reader has to say.")


if __name__ == "__main__":
    main()
