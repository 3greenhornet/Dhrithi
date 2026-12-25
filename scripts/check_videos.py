"""How many saved videos stand on the right shelf, against answers written by hand before any reading was seen.

    python scripts/check_videos.py            what is stored now (no request)
    python scripts/check_videos.py --ask 50   judge 50 of them again with today's prompt (2 requests of the free allowance)

The answers are in <home>/video_labels.json: {video id: [shelves that would be right]}. They are private: never in the repository.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dhriti import video_sort as vs  # noqa: E402
from dhriti.constants import DEFAULT_HOME  # noqa: E402

a = argparse.ArgumentParser()
a.add_argument("--home", default=str(DEFAULT_HOME))
a.add_argument("--ask", type=int, default=0)
a = a.parse_args()
home = Path(a.home)
labels = json.loads((home / "video_labels.json").read_text(encoding="utf-8"))
c = sqlite3.connect(f"file:{(home / 'vidura.sqlite3').as_posix()}?mode=ro", uri=True)
c.row_factory = sqlite3.Row
if a.ask:
    from dhriti.focus import _env_keys
    rows = [dict(r) for r in c.execute("SELECT * FROM video_fact WHERE gone=0 AND title<>''") if r["yt"] in labels][:a.ask]
    rows = [{**r, "tags": json.loads(r["tags"])} for r in rows]
    got = {}
    for i in range(0, len(rows), vs.BATCH):
        part = rows[i:i + vs.BATCH]
        got.update({part[j]["yt"]: r["shelf"] for j, r in vs.ask(_env_keys(str(home / ".env"))["GROQ_API_KEY"], part, vs.MODELS[0][0]).items()})
else:
    got = {r["yt"]: r["shelf"] for r in c.execute("SELECT yt, shelf FROM video_shelf WHERE by='groq'") if r["yt"] in labels}
said = {k: v for k, v in got.items() if v != vs.NONE}
right = sum(v in labels[k] for k, v in said.items())
print(f"{len(got)} judged, {len(said)} on a shelf, {right} right ({100 * right / max(1, len(said)):.0f}%)")
