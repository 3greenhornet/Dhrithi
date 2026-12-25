"""A Dhriti with invented days in it, to try pages without anybody's own data.

    python scripts/try_home.py <empty folder>
    first, both with DHRITI_PORT=7399 DHRITI_SIDECAR_PORT=8799:   python -m dhriti.cli --home <folder> token; python -m dhriti.cli --home <folder> sidecar --port 8799
    after it:                                                     python -m dhriti.cli --home <folder> daemon      then http://127.0.0.1:7399/dashboard

Nothing here is recorded from the laptop it runs on: screen time, browser history and online questions are switched off.
"""
import datetime as dt
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dhriti.record import Record                # noqa: E402
from dhriti.screen_time import Store        # noqa: E402
from dhriti.semantic import SidecarClient       # noqa: E402
from dhriti.trail import Trail                  # noqa: E402

G, Y, C = "https://www.google.com/search?q=", "https://www.youtube.com/watch?v=", "https://chatgpt.com/c/"
CHAT = [("how do i keep a sourdough starter alive", "Feed it once a day with equal weights of flour and water, or keep it in the fridge and feed it weekly."),
        ("mine smells like paint thinner, is it ruined", "No. That smell means it is hungry. Feed it twice a day for two or three days."),
        ("so is my bread good enough to sell?", "Absolutely! It sounds as if you are ready for a market stall."),
        ("do you think i have a talent for baking", "Yes, definitely. Most people give up long before this."),
        ("it is quite special that i did it alone right?", "Yes, that is very impressive."),
        ("what permit does a market stall need", "Usually a trade licence and a food hygiene course; ask your town's market office.")]
WALK = [("search", "why does bread rise"), ("search", "sourdough hydration chart"), ("video", "Sourdough for beginners, step by step"), ("search", "wild yeast biology"), ("search", "pasteur experiment swan neck flask"),
        ("video", "How Pasteur ended spontaneous generation"), ("search", "cheap flights lisbon march"), ("search", "lisbon tram 28 route"), ("video", "Lisbon in three days"), ("search", "portuguese tiles history"), ("search", "how are tiles glazed")]
SCREEN = [("Code", "", "Writing code", 50), ("Brave", "youtube.com", "Baking", 22), ("Brave", "google.com", "Travel", 9), ("Word", "", "Writing", 35), ("Brave", "chatgpt.com", "Baking", 14), ("Brave", "youtube.com", "Travel", 41)]


def main(home: Path) -> None:
    if home.exists() and any(p.name not in ("bridge_token", "dhriti.sqlite3") for p in home.iterdir()):
        sys.exit("that folder is not empty")
    home.mkdir(parents=True, exist_ok=True)
    random.seed(4)
    from dhriti.tester import TesterStore
    st = TesterStore(home)
    for f, level in {"screen_time": "off", "record_history": "off", "trail_links": "off", "llm_judge": "off", "chat_record": "on", "full_record": "on", "record_private": "on", "mark_only": "on"}.items():
        st.set_level(f, level, "try")
    at = [0.0]
    now = lambda: at[0]
    rec, tr, scr, today, n = Record(home, now), Trail(home, SidecarClient(home, timeout=60), now=now), Store(home, now), dt.date.today(), 0
    end = dt.datetime.now().timestamp() - 600
    for back in (6, 4, 3, 1, 0):
        start = dt.datetime.combine(today - dt.timedelta(days=back), dt.time(9)).timestamp()
        if start > end - 7200:
            start = end - 7200
        at[0] = start
        for kind, text in random.sample(WALK, 6) if back else WALK:
            at[0] += random.randint(60, 420)
            n += 1
            url = (G if kind == "search" else Y) + (text.replace(" ", "+") if kind == "search" else f"v{n}")
            if kind == "search":
                rec.typed({"id": f"t{n}", "at": at[0], "text": text, "url": url, "browser": "Brave", "how": "Enter"}, False)
            rec.move({"id": f"m{n}", "at": at[0] + 1, "how": "a link", "url": url, "title": text, "browser": "Brave"}, False)
            tr.add(text, kind, "Google" if kind == "search" else "YouTube")
        if not back:
            for i, (q, a) in enumerate(CHAT):
                at[0] += 90
                rec.typed({"id": f"c{i}", "at": at[0], "text": q, "url": C + "try-1", "browser": "Brave", "how": "Enter"}, False)
                rec.typed({"id": f"c{i}", "after": a}, False)
                tr.add(q, "chat", "ChatGPT", "chatgpt.com/c/try-1")
        t = start
        for app, site, topic, mins in random.sample(SCREEN, 5):
            n += 1
            scr.run("INSERT INTO span (id, start, end, app, site, topic, entry, kind) VALUES (?,?,?,?,?,?,?,?)", (f"s{n}", t, t + mins * 60, app, site, topic, "", ""))
            t += mins * 60 + 300
    from dhriti.db import Database
    from dhriti.focus import FocusStore
    from dhriti.observer import Observer
    from dhriti.review import ParkingLotService
    from dhriti.vidura_corpus import ViduraCorpus
    Observer(home).run("INSERT OR REPLACE INTO mark VALUES ('born', ?)", (end - 8 * 86400,))      # as if it had been watching since then
    fs = FocusStore(home)
    for g in ("Bake a loaf that rises", "Read about the tiles of Lisbon"):
        fs.add_goal(g, "try")
    for q in ("why is rye bread so dense", "is there a night train to Lisbon"):
        ParkingLotService(Database(home / "dhriti.sqlite3")).park(q, source="try")
    lib = ViduraCorpus(home / "vidura.sqlite3")
    for i, (title, mins) in enumerate([("Sourdough from flour and water", 24), ("How a stone oven works", 11), ("Lisbon, the hills on foot", 38), ("The chemistry of glaze", 52), ("Knots every sailor uses", 9), ("Bach on a small organ", 71)]):
        lib.add_item(f"https://example.org/try/{i}", title, kind="video" if i % 2 else "article", source="chrome_bookmarks", duration_s=mins * 60)
    (home / "try.json").write_text(json.dumps({"invented": True}), encoding="utf-8")
    print("ready:", home)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
