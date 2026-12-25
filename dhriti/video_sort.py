"""What a saved video is about: a shelf, a second one where it stands between two, and a few subjects of its own.

The first sorting (intent.classify_library) compared the title alone with sixteen descriptions, had to pick one and could not say
"I do not know". Read by hand on 144 videos it was right for about 45 of 100. Here the maker's own words are read as well
(video_facts.py), an online model judges (the operator agreed on 2026-12-25 for the saved videos), and unsorted is an answer.

Shelves are few and the same for everybody. Subjects are free and grow out of the library: what several videos share
becomes a group of its own inside a shelf. A shelf chosen by hand is never overwritten.
"""
from __future__ import annotations

import json
import re
import sqlite3
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from typing import Dict, List, Optional

# name shown: what belongs there. Judge a change of these words with scripts/check_videos.py, never on one video.
SHELVES: Dict[str, str] = {
    "Coding": "programming, software building, web pages, databases, coding interview problems",
    "AI": "AI tools and models, machine learning",
    "Study": "lessons in school and college subjects, maths, physics, exam preparation, placement aptitude",
    "Languages": "learning or speaking a language",
    "Career": "jobs, interviews, placements, advice about work",
    "Science": "how nature and the world work, experiments, explained out of curiosity",
    "Tech": "gadgets, phones, repairs, robots, tips for apps and computers",
    "Art and craft": "painting, drawing, sculpture, carving, handmade things, photography, dance, design",
    "Games": "video games, their guides, stories, trailers and jokes; chess and board games",
    "Anime": "anime, manga, cartoons and animated shorts",
    "Film": "films, series, trailers, scenes, actors, how films are made",
    "Music": "songs, soundtracks, instruments, concerts",
    "Comedy": "jokes, pranks, sketches, memes, funny clips",
    "Devotion": "gods, scripture, temples, prayer, religious discourses and stories",
    "Mind and life": "philosophy, discipline, motivation, habits, relationships, advice for living",
    "World": "news, politics, society, history, documentaries, crime",
    "Nature": "animals, plants, wild places",
    "Food": "cooking, recipes, eating",
    "Sport and wheels": "sport, stunts, martial arts, cars, motorbikes",
    "Body and care": "exercise, posture, health, hair, make-up, clothes",
    "Places and days": "travel, homes, daily life, vlogs",
    "Background": "sound or company to study, work, rest or sleep with",
}
NONE = "Unsorted"
BATCH = 25
MODEL = "openai/gpt-oss-120b"


def plain(text: str, most: int) -> str:
    """A description without addresses and shop lines, on one line."""
    t = re.sub(r"https?://\S+|www\.\S+|\S+@\S+", " ", text or "")
    keep = [x for x in t.splitlines() if x.strip() and not re.search(r"(?i)\b(subscribe|sponsor|discount|promo|coupon|follow me|patreon|affiliate|instagram|twitter|discord|my gear|business inquir)", x)]
    return " ".join(" ".join(keep).split())[:most]


def line(v: dict) -> str:
    """One video as the model reads it: the maker's words, nothing about the person who saved it."""
    parts = [str(v.get("title") or "")[:140], "by " + str(v.get("channel") or "?")[:40]]
    if v.get("category"):
        parts.append("YouTube: " + v["category"])
    if v.get("tags"):
        parts.append("tags: " + ", ".join(v["tags"])[:140])
    about = plain(v.get("about") or "", 220)
    return " | ".join(parts + ([about] if about else []))


def prompt(videos: List[dict], examples: List[tuple] = ()) -> str:
    shelves = "\n".join(f"- {n}: {d}" for n, d in SHELVES.items())
    rows = "\n".join(f"{i}. {line(v)}" for i, v in enumerate(videos, 1))
    own = "".join(f"\n- {t[:90]} | by {ch[:30]} -> {sh}" for t, ch, sh in examples)
    own = f"The owner corrected these by hand; put others of the same kind there too:{own}\n\n" if own else ""
    return (
        f"Shelves of a video library:\n{shelves}\n\n{own}Videos:\n{rows}\n\n"
        "Put each video on the shelf where its owner would look for it. Judge by what the video is, in any language, not by single words: "
        "a song from a film is Music, a joke about a game is Games, a talk by a religious teacher is Devotion. YouTube's own category is a weak hint and often wrong. "
        f'If two shelves fit, give the second as well. If you cannot tell what the video is, the shelf is "{NONE}"; do not guess from the channel\'s mood.\n'
        "Also give 1 to 3 subjects: short names in English by which related videos would be found together, from the narrow to the wide "
        "(a game, a series, an artist, a teacher, a technique, a field). No adjectives, no words such as video, shorts, tutorial, funny.\n"
        'Reply with JSON only: {"videos": [{"n": 1, "shelf": "...", "second": null, "subjects": ["..."]}]}')


def parse(text: str, n: int) -> Dict[int, dict]:
    """number (from 0) -> {shelf, second, subjects}. Shelves that do not exist and numbers that were not asked are left out."""
    try:
        rows = json.loads(text[text.index("{"):text.rindex("}") + 1])["videos"]
    except (ValueError, KeyError, TypeError):
        return {}
    names = {x.lower(): x for x in [*SHELVES, NONE]}
    out: Dict[int, dict] = {}
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict) or not isinstance(r.get("n"), int) or not 1 <= r["n"] <= n or r["n"] - 1 in out:
            continue
        shelf = names.get(str(r.get("shelf") or "").strip().lower())
        if not shelf:
            continue
        second = names.get(str(r.get("second") or "").strip().lower())
        raw = r.get("subjects") if isinstance(r.get("subjects"), list) else []
        subjects = list(dict.fromkeys(" ".join(str(s).split())[:40] for s in raw if isinstance(s, str) and s.strip()))[:3]
        out[r["n"] - 1] = {"shelf": shelf, "second": second if second not in (shelf, NONE) else None, "subjects": subjects}
    return out


class Full(Exception):
    """The free allowance is used up; `wait` seconds until it may be asked again."""

    def __init__(self, wait: float):
        super().__init__("the free allowance is used up")
        self.wait = wait


def ask(key: str, videos: List[dict], model: str = MODEL, timeout: float = 60.0, examples: List[tuple] = ()) -> Dict[int, dict]:
    """Groq only: no other service was agreed for this."""
    from .focus import open_online
    payload = {"model": model, "temperature": 0, "max_tokens": 4000, "messages": [{"role": "user", "content": prompt(videos, examples)}]}
    if "gpt-oss" in model:
        payload["reasoning_effort"] = "low"
    elif "qwen" in model:
        payload["reasoning_effort"] = "none"
    req = urllib.request.Request("https://api.groq.com/openai/v1/chat/completions", data=json.dumps(payload).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}", "User-Agent": "dhriti/0.7"})
    try:
        with open_online(req, timeout) as r:
            return parse(json.loads(r.read())["choices"][0]["message"]["content"] or "", len(videos))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            try:
                wait = float(e.headers.get("retry-after") or 600)
            except ValueError:
                wait = 600.0
            raise Full(wait)
        raise


# --------------------------------------------------------------- the library
FACT_EVERY = 15              # seconds between two pages of YouTube. 200 in one minute were too many (tried on 2026-12-25)
REST = 3600                  # seconds of rest when YouTube says stop; doubled each time, a day at most
# Who judges, in this order, and how many requests a day (25 videos each). Every model has a free allowance of its own; the large one is
# shared with the trail and the sentences, so it only helps out. On unseen videos: large 162 of 172, the first 48 of 48 before its allowance ended.
MODELS = (("qwen/qwen3.8-27b", 40), (MODEL, 12))
SURE = 0.05                  # how far ahead of the second shelf the laptop's first must be: 68 of 74 right on titles, 69 of 75 with the maker's words; without it 149 of 225
RULES = 1                    # raise it when SHELVES or the prompt change what is right: everything not chosen by hand is sorted again
_YT = "i.source LIKE 'youtube%' AND length(i.external_id) = 11"


class Library:
    """vidura.sqlite3 seen from here: `video_fact` what YouTube says, `video_shelf` where it belongs and who said so."""

    def __init__(self, path, bad=lambda text: False):
        self.path, self.bad = path, bad           # bad(text): a word of the block list is in it
        with self._c() as c:
            c.executescript(
                "CREATE TABLE IF NOT EXISTS video_fact (yt TEXT PRIMARY KEY, at REAL, gone INT, title TEXT, channel TEXT, category TEXT, tags TEXT, about TEXT);"
                "CREATE TABLE IF NOT EXISTS video_shelf (yt TEXT PRIMARY KEY, shelf TEXT, second TEXT, subjects TEXT, by TEXT, rules INT, at REAL);"
                "CREATE TABLE IF NOT EXISTS item_facet (item_id TEXT, facet_type TEXT, facet_value TEXT, assigned_by TEXT, confidence REAL DEFAULT 1.0, PRIMARY KEY (item_id, facet_type));")
            if "facet_domain" not in {r[1] for r in c.execute("PRAGMA table_info(content_item)")}:
                c.execute("ALTER TABLE content_item ADD COLUMN facet_domain TEXT")

    @contextmanager
    def _c(self):
        c = sqlite3.connect(str(self.path), timeout=20)
        c.row_factory = sqlite3.Row
        try:
            with c:
                yield c
        finally:
            c.close()

    # ---- what YouTube says
    def unread(self) -> Optional[str]:
        """The next video whose page was not read: Watch Later first, then the newest."""
        with self._c() as c:
            r = c.execute(f"SELECT i.external_id FROM content_item i LEFT JOIN video_fact f ON f.yt = i.external_id WHERE {_YT} AND f.yt IS NULL "
                          "ORDER BY (i.source = 'youtube_watch_later') DESC, i.saved_at DESC, i.rowid LIMIT 1").fetchone()
        return r[0] if r else None

    def learn(self, yt: str, f: Optional[dict]) -> None:
        """Keep what was read. The words also go where the search and the meanings are made from."""
        f = f or {}
        with self._c() as c:
            c.execute("INSERT OR REPLACE INTO video_fact VALUES (?,?,?,?,?,?,?,?)", (yt, time.time(), int(bool(f.get("gone"))), f.get("title", ""), f.get("channel", ""), f.get("category", ""), json.dumps(f.get("tags") or [], ensure_ascii=False), f.get("about", "")))
            if not f.get("title"):
                return
            words = f"channel: {f.get('channel') or '?'}.\n" + ". ".join(x for x in (", ".join(f.get("tags") or [])[:160], plain(f.get("about") or "", 500)) if x)
            ids = [r[0] for r in c.execute(f"SELECT i.id FROM content_item i WHERE {_YT} AND i.external_id=?", (yt,))]
            for i in ids:
                c.execute("UPDATE content_item SET description=?, title=CASE WHEN coalesce(title,'') IN ('','Untitled Video') THEN ? ELSE title END WHERE id=?", (words, f["title"], i))
                if c.execute("SELECT 1 FROM sqlite_master WHERE name='item_vec'").fetchone():
                    c.execute("DELETE FROM item_vec WHERE item_id=?", (i,))          # made again from the fuller words

    # ---- where it belongs
    def _mine(self, c) -> Dict[str, str]:
        return {r[0]: r[1] for r in c.execute(f"SELECT i.external_id, x.facet_value FROM item_facet x JOIN content_item i ON i.id=x.item_id WHERE x.facet_type='domain' AND x.assigned_by='operator' AND {_YT}")}

    def waiting(self, most: int = BATCH) -> List[dict]:
        """Read, not yet judged by the online model, and without a listed word anywhere in it: only these may be sent."""
        out: List[dict] = []
        with self._c() as c:
            mine = self._mine(c)
            for r in c.execute("SELECT f.* FROM video_fact f LEFT JOIN video_shelf s ON s.yt=f.yt AND s.by IN ('groq','kept') AND s.rules=? WHERE s.yt IS NULL AND f.gone=0 AND f.title<>'' "
                               f"AND f.yt IN (SELECT external_id FROM content_item i WHERE {_YT}) ORDER BY f.at", (RULES,)).fetchall():
                v = {**dict(r), "tags": json.loads(r["tags"] or "[]")}
                if v["yt"] in mine:
                    continue
                if self.bad(" ".join([v["title"], v["channel"], ", ".join(v["tags"]), v["about"]])):
                    self._put(c, v["yt"], {"shelf": NONE, "second": None, "subjects": []}, "kept")       # stays here, whatever it is
                    continue
                out.append(v)
                if len(out) >= most:
                    break
        return out

    def examples(self, most: int = 12) -> List[tuple]:
        """What the owner put somewhere else by hand: (title, channel, shelf). Shown to the model, so that one correction serves its kind."""
        with self._c() as c:
            rows = c.execute("SELECT i.title, coalesce(f.channel,''), x.facet_value FROM item_facet x JOIN content_item i ON i.id=x.item_id LEFT JOIN video_fact f ON f.yt=i.external_id "
                             "WHERE x.facet_type='domain' AND x.assigned_by='operator' ORDER BY x.rowid DESC LIMIT 60").fetchall()
        return [tuple(r) for r in rows if not self.bad(" ".join(map(str, r)))][:most]

    def _put(self, c, yt: str, r: dict, by: str) -> None:
        subjects = [s for s in r["subjects"] if not self.bad(s)]
        c.execute("INSERT OR REPLACE INTO video_shelf VALUES (?,?,?,?,?,?,?)", (yt, r["shelf"], r.get("second"), json.dumps(subjects, ensure_ascii=False), by, RULES, time.time()))
        for (i,) in c.execute(f"SELECT i.id FROM content_item i WHERE {_YT} AND i.external_id=?", (yt,)).fetchall():
            if c.execute("SELECT 1 FROM item_facet WHERE item_id=? AND facet_type='domain' AND assigned_by='operator'", (i,)).fetchone():
                continue
            c.execute("UPDATE content_item SET facet_domain=? WHERE id=?", (r["shelf"].lower(), i))
            c.execute("INSERT OR REPLACE INTO item_facet (item_id, facet_type, facet_value, assigned_by) VALUES (?,'domain',?,?)", (i, r["shelf"].lower(), "groq" if by == "groq" else "laptop"))

    def put(self, got: Dict[str, dict], by: str) -> None:
        with self._c() as c:
            for yt, r in got.items():
                self._put(c, yt, r, by)

    def guess(self, embed, dot, normalize) -> int:
        """The laptop's own guess for all that nobody judged yet only where it is clear. A wrong shelf is worse than none."""
        from .semantic import from_blob
        with self._c() as c:
            if not c.execute("SELECT 1 FROM sqlite_master WHERE name='item_vec'").fetchone():
                return 0
            rows = c.execute(f"SELECT i.external_id AS yt, v.vec FROM content_item i JOIN item_vec v ON v.item_id=i.id LEFT JOIN video_shelf s ON s.yt=i.external_id "
                             f"LEFT JOIN video_fact f ON f.yt=i.external_id WHERE {_YT} AND (s.yt IS NULL OR (s.by='laptop' AND (s.rules<>? OR f.at > s.at)))", (RULES,)).fetchall()
        if not rows:
            return 0
        names = list(SHELVES)
        shelves = [normalize(v) for v in embed([f"{n}: {SHELVES[n]}" for n in names], kind="query")]
        got = {}
        for r in rows:
            v = normalize(from_blob(r["vec"]))
            near = sorted(((dot(v, s), n) for s, n in zip(shelves, names)), reverse=True)
            got[r["yt"]] = {"shelf": near[0][1] if near[0][0] - near[1][0] >= SURE else NONE, "second": None, "subjects": []}
        self.put(got, "laptop")
        return len(got)

    def state(self) -> dict:
        with self._c() as c:
            n = lambda q, *a: c.execute(q, a).fetchone()[0]
            inside = f"yt IN (SELECT external_id FROM content_item i WHERE {_YT})"
            return {"videos": n(f"SELECT count(DISTINCT external_id) FROM content_item i WHERE {_YT}"), "read": n(f"SELECT count(*) FROM video_fact WHERE {inside}"),
                    "gone": n(f"SELECT count(*) FROM video_fact WHERE gone=1 AND {inside}"), "judged": n(f"SELECT count(*) FROM video_shelf WHERE by='groq' AND {inside}"),
                    "yours": n("SELECT count(*) FROM item_facet WHERE facet_type='domain' AND assigned_by='operator'")}


class Sorter:
    """One quiet step at a time. `step()` returns the seconds until the next one is worth it."""

    def __init__(self, home, path, bad, client=None, key="", fetch=None, asker=None, clock=time.time):
        self.home, self.lib, self.client, self.key, self.clock = home, Library(path, bad), client, key, clock
        self.fetch, self.asker = fetch, asker or ask
        self.quiet, self.rest, self.day, self.guessed = 0.0, REST, "", 0.0
        self.full: Dict[str, float] = {}
        self.sent: Dict[str, int] = {}
        self._again: Dict[str, int] = {}

    def read_one(self) -> bool:
        from . import video_facts as vf
        if self.clock() < self.quiet:
            return False
        yt = self.lib.unread()
        if not yt:
            return False
        try:
            f = (self.fetch or vf.fetch)(yt)
        except vf.Refused:
            self.quiet, self.rest = self.clock() + self.rest, min(86400, self.rest * 2)
            raise
        if f is None and self._again.get(yt, 0) < 2:         # the net may be down: this one is asked again later
            self._again[yt] = self._again.get(yt, 0) + 1
            self.quiet = self.clock() + 120
            return False
        self.rest = REST if f else self.rest
        self.lib.learn(yt, f)
        return True

    def judge(self) -> int:
        now, today = self.clock(), time.strftime("%Y-%m-%d", time.localtime(self.clock()))
        if today != self.day:
            self.day, self.sent = today, {}
        free = [m for m, most in MODELS if now >= self.full.get(m, 0) and self.sent.get(m, 0) < most]
        if not self.key or not free:
            return 0
        some = self.lib.waiting()
        if not some or (len(some) < BATCH and self.lib.unread() and now >= self.quiet):
            return 0                         # wait until a request is worth it
        model = free[0]
        self.sent[model] = self.sent.get(model, 0) + 1
        try:
            got = self.asker(self.key, some, model, examples=self.lib.examples())
        except Full as e:
            self.full[model] = now + max(30.0, e.wait)
            try:                                     # the diary (caching.py): also this part shares the one count
                from .caching import Requests
                Requests(self.home).sent("videos", model, len(prompt(some, self.lib.examples())), 0, ok=False)
            except Exception:
                pass
            return 0
        self.full[model] = now + 60                 # the allowance is also counted by the minute
        try:
            from .caching import Requests
            Requests(self.home).sent("videos", model, len(prompt(some, self.lib.examples())), 0, changed=bool(got))
        except Exception:
            pass
        res = {some[i]["yt"]: r for i, r in got.items()}
        for v in some:                       # left out of the answer: asked once more in another company, then unsorted
            if v["yt"] not in res:
                self._again["j" + v["yt"]] = self._again.get("j" + v["yt"], 0) + 1
                if self._again["j" + v["yt"]] >= 2:
                    res[v["yt"]] = {"shelf": NONE, "second": None, "subjects": []}
        self.lib.put(res, "groq")
        return len(res)

    def laptop(self) -> int:
        """Meanings of new words, then a guess for what has none. Every ten minutes at most."""
        if not self.client or self.clock() - self.guessed < 600:
            return 0
        from . import vidura_semantic as vs
        from .semantic import dot, normalize
        self.guessed = self.clock()
        n = self.lib.guess(self.client.embed, dot, normalize)         # what has its meaning already does not wait for the rest
        st = vs.build_index(self.lib.path, self.client, batch=12)     # about half a second for each on a busy laptop: 64 at once took over a minute
        if st.get("error"):
            raise OSError("the local model did not answer")
        return n + self.lib.guess(self.client.embed, dot, normalize)


def start(home, db, path) -> None:
    """With the switch `library_sort` on: read the pages slowly, let Groq judge. Off: the laptop's guess only, nothing is fetched or sent."""
    import threading

    def go():
        from .focus import DEFAULT_ENV_FILE, FocusStore, _env_keys
        from .intent import IntentService
        from .semantic import SidecarClient
        from .tester import TesterStore
        from .works import did, job
        time.sleep(40)
        s, told, by_side = None, 0.0, None

        def aside():                    # the laptop's part takes minutes: reading and asking go on meanwhile
            try:
                s.laptop()
            except Exception as e:
                did(home, "sorting", failed="the local model did not answer")
                print(f"library not compared: {type(e).__name__}", flush=True)
        while True:
            try:
                if not path.exists():
                    time.sleep(300)
                    continue
                s = s or Sorter(home, path, IntentService(db, None, home=home).on_list, SidecarClient(home, timeout=120))
                on = TesterStore(home).load()["features"].get("library_sort", "off") == "on"
                n = 0
                if on:
                    s.key = _env_keys(FocusStore(home).day()["llm"].get("env_file", DEFAULT_ENV_FILE)).get("GROQ_API_KEY", "")
                    try:
                        s.read_one()
                    except Exception as e:
                        did(home, "sorting", failed="YouTube asked for a rest; Dhriti tries again later" if type(e).__name__ == "Refused" else "a page of YouTube could not be read")
                    n = s.judge()
                if not (by_side and by_side.is_alive()):
                    by_side = threading.Thread(target=aside, daemon=True, name="dhriti-library-laptop")
                    by_side.start()
                if n or time.time() - told > 300:
                    told, st = time.time(), s.lib.state()
                    if on:
                        did(home, "sorting", f"{st['read']} of {st['videos']} videos read, {st['judged']} sorted")
            except Exception as e:
                did(home, "sorting", failed="Groq did not answer" if isinstance(e, OSError) else "sorting stopped for a moment")
                print(f"library not sorted: {type(e).__name__}", flush=True)
                time.sleep(60)
            time.sleep(FACT_EVERY)
    threading.Thread(target=go, daemon=True, name="dhriti-library").start()
