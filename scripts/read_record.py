"""Print the full record (dhriti/record.py) for a review.

python scripts/read_record.py [--day 2026-12-24] [--home DIR] [--readings]
The first look is blind: only what the operator did, without what Dhriti made of it, so that the
reviewer forms an own reading first. --readings adds Dhriti's steps and the operator's marks.
Words of blocked items are never printed, only that something was blocked and why.
Whoever runs this in an AI session sends what it prints to that AI: only when the operator asked for it.
"""
import argparse, datetime, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dhriti.record import Record

a = argparse.ArgumentParser()
a.add_argument("--day", default=""); a.add_argument("--home", default=os.environ.get("DHRITI_HOME") or str(Path.home() / ".dhriti")); a.add_argument("--readings", action="store_true")
o = a.parse_args()
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
one = lambda s, n: " ".join(str(s).split())[:n]
for k, i in enumerate(Record(o.home).day(o.day), 1):
    head = f"{k}. {datetime.datetime.fromtimestamp(i['at']):%H:%M}{' PRIVATE' if i['private'] else ''} [{i['surface']}, {i['place']}] {round(i['secs'])}s"
    if i["hidden"]:
        print(head.split(" [")[0], "BLOCKED, words not printed")
    else:
        print(head, "|", one(i["text"] or i["title"], 1500))
        for name, n in (("title", 160), ("page", 300), ("answer", 500)):
            if i[name] and i[name] != i["text"]:
                print(f"     {name}: {one(i[name], n)}")
    if o.readings:
        for s in i["steps"]:
            print(f"     -> {s['what']} ({s['by']}): {one(s['said'], 300)}" + (f"  [{one(s['saw'], 260)}]" if s["saw"] else ""))
        if i["verdict"]:
            print(f"     OPERATOR SAYS {i['verdict']}: {i['said']}")
