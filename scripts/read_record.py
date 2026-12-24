"""Print the full record (dhriti/record.py) for a review.

python scripts/read_record.py [--day 2026-12-24] [--home DIR] [--readings]
The first look is blind: only what the operator did, without what Dhriti made of it, so that the
reviewer forms an own reading first. --readings adds Dhriti's steps and the operator's marks.
First comes the raw log of everything typed and sent, always in full. Words of hidden items are printed only with --words: a review that cannot see them cannot say what was missed.
Whoever runs this in an AI session sends what it prints to that AI: only when the operator asked for it.
"""
import argparse, datetime, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dhriti.record import Record, blocked, marked
from dhriti.browser_history import missed

a = argparse.ArgumentParser()
a.add_argument("--day", default=""); a.add_argument("--home", default=os.environ.get("DHRITI_HOME") or str(Path.home() / ".dhriti")); a.add_argument("--readings", action="store_true"); a.add_argument("--history", action="store_true"); a.add_argument("--words", action="store_true"); a.add_argument("--ideas", action="store_true", help="where the words stood before")
o = a.parse_args()
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
one = lambda s, n: " ".join(str(s).split())[:n]
print("WHAT HAPPENED, raw: typed (T) and moved between pages")
short = lambda u: u.split("//", 1)[-1].replace("www.", "", 1)[:110]
k = 0
led = {}
if o.ideas:
    from dhriti.ideas import ideas_on, keep, say
    keep(Record(o.home), o.day)
    led = ideas_on(Record(o.home), o.day)
for i in sorted(Record(o.home).typed_on(o.day) + Record(o.home).steps_on(o.day), key=lambda x: x["at"]):
    if "label" in i:
        print(f"   {datetime.datetime.fromtimestamp(i['at']):%H:%M:%S}{' PRIVATE' if i['private'] else ''} tab {i['tab'][-4:]} {i['how']}: {one(i['label'] or i['title'], 160)} -> {short(i['url'])}" + (f"  (from {short(i['came'])})" if i["came"] and i["came"] != i["url"] else "") + (f"  [{i['by']}]" if i["by"] else ""))
        for name, v in i["detail"].items():
            if not o.ideas: print(f"        {name}: {one(' | '.join(v) if isinstance(v, list) else v, 600)}")
        for x in led.get(i["id"], []): print("        <", x["term"], "|", say(x, i["at"]))
        continue
    k += 1
    print(f"T{k}. {datetime.datetime.fromtimestamp(i['at']):%H:%M:%S}{' PRIVATE' if i['private'] else ''} [{i['browser']}, {i['place']}, {i['how']}] {one(i['text'], 3000)}")
    for x in led.get(i["id"], []): print("     <", x["term"], "|", say(x, i["at"]))
    if i["after"]:
        print(f"     came back ({len(i['after'])} characters): {one(i['after'], 700)}")
gaps = missed(Record(o.home), o.day)
print(f"\nSEARCHES IN THE BROWSERS' HISTORY THAT THE RECORDER MISSED: {len(gaps)}")
for h in gaps:
    print(f"  {datetime.datetime.fromtimestamp(h['at']):%H:%M:%S} [{h['who']}] {h['term']}")
if o.history:
    print("\nTHE BROWSERS' HISTORY")
    for h in Record(o.home).history_on(o.day):
        print(f"  {datetime.datetime.fromtimestamp(h['at']):%H:%M:%S} [{h['who']}] {'SEARCH ' + h['term'] if h['term'] else one(h['title'], 140) or h['url'][:140]}  ({h['how']}{', from ' + short(h['came']) if h['came'] else ''})")
print("\nWHAT DHRITI KEPT")
for k, i in enumerate(Record(o.home).day(o.day), 1):
    head = f"{k}. {datetime.datetime.fromtimestamp(i['at']):%H:%M}{' PRIVATE' if i['private'] else ''} [{i['surface']}, {i['place']}] {round(i['secs'])}s"
    mark = "BLOCKED" if blocked(i) else "WOULD HAVE BEEN BLOCKED" if marked(i) else "OPENED, holds a listed word or reads as explicit" if i["hidden"] else ""
    if i["hidden"] and not o.words:
        print(head.split(" [")[0], mark + ", words not printed")
    else:
        print(head, mark, "|", one(i["text"] or i["title"], 1500))
        for name, n in (("title", 160), ("page", 300), ("answer", 500)):
            if i[name] and i[name] != i["text"]:
                print(f"     {name}: {one(i[name], n)}")
    if o.readings:
        for s in i["steps"]:
            print(f"     -> {s['what']} ({s['by']}): {one(s['said'], 300)}" + (f"  [{one(s['saw'], 260)}]" if s["saw"] else ""))
        if i["verdict"]:
            print(f"     OPERATOR SAYS {i['verdict']}: {i['said']}")
