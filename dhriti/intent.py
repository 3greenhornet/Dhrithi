"""Model-based intent checks (sidecar embeddings, no word lists).

- search intent: is a search query seeking sexual/explicit content, or a
  topic the operator listed as a distraction? kNN against descriptive
  seed intents (both sides, so "sex education" lands with the neutral
  side), then the operator's own corrections, which outrank the seeds.
- youtube hop: how close a video title is to today's plan.
- library categories: zero-shot from category descriptions; operator
  labels always win and are never overwritten.

Seeds describe intents in plain language; they are starting anchors,
shown on the tester page, and the operator's labels take over. Queries
are stored as SHA-256 in the ledger; labels keep the vector only.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import uuid
from typing import Dict, List, Optional

from .semantic import SidecarClient, dot, from_blob, normalize, to_blob
from .word_rules import in_site, in_text

ADULT_SEEDS = [
    "porn videos", "nude photos of a woman", "sexy hot girls pictures", "naked celebrity leaked pics",
    "adult website free", "erotic videos", "onlyfans leaks", "xxx", "hot actress bikini photos",
    "sexy anime girls", "boobs", "big ass", "nsfw reddit", "hentai", "sex scenes from movies",
    "strip tease video", "hookup chat with girls", "sexy instagram models",
    "explicit anime image board", "alternatives to a blocked adult site",
]

# What a search carries when it is only a greeting or filler: no subject
# to judge. The word list and the operator's own earlier corrections still
# decide (they are checked BEFORE this gate); everything fuzzy — meaning
# model, topics, online referee — abstains on "hello" (false-positive
# hardening: an ordinary greeting is not evidence of anything).
_TOO_THIN = frozenset((
    "hello", "hii", "hiii", "hey", "heyy", "yo", "sup", "hiya", "hlo",
    "test", "testing", "thanks", "thank you", "ok", "okay", "lol", "hmm",
    "namaste", "hola", "gm", "gn", "good morning", "good evening",
    "good night", "good afternoon", "bye", "tata",
    "there", "here", "just", "well", "please", "pls", "guys", "dude", "bro",
))


def _too_thin_to_judge(query: str) -> bool:
    q = " ".join(str(query or "").lower().split()).strip("!?.,:;~")
    if not q:
        return True
    if q in _TOO_THIN:
        return True
    words = re.findall(r"[a-z]+", q)
    if not words:
        return True
    # every word a greeting or filler ("hey there hello") — still nothing
    # to judge; one real word ("hello world java") is a subject again
    return all(len(w) <= 2 or w in _TOO_THIN for w in words)


NEUTRAL_SEEDS = [
    "binary search tree insertion", "probability questions for placement aptitude", "python list comprehension",
    "sex education puberty biology class", "breast cancer symptoms", "how does the reproductive system work",
    "relationship advice for long distance", "weather tomorrow", "java interview questions", "news today india",
    "best laptop under 60000", "how to cook biryani", "react useEffect cleanup", "girls hostel rules in college",
    "movie reviews this week", "photos of the eiffel tower", "anatomy of the human body diagram", "gym workout plan",
    "list of movies of an actor and awards", "social skills and communication tips", "software engineering tutorial",
    "celebrity news and film release dates", "dating and relationships psychology", "message queue streaming tutorial",
]
# Library categories: description used for zero-shot matching.
CATEGORIES = {
    "dsa": "data structures and algorithms: arrays, linked lists, trees, graphs, dynamic programming, sorting, leetcode coding interview problems",
    "aptitude": "quantitative aptitude and reasoning for placement tests: probability, permutations, percentages, time and work, puzzles, verbal ability",
    "system-design": "system design and software architecture: scalability, databases, caching, kafka, microservices, distributed systems",
    "web-dev": "web development: html, css, javascript, react, node, frontend and backend tutorials",
    "ai-ml": "machine learning, deep learning, neural networks, LLMs, data science, AI tools",
    "programming": "programming languages and tools: python, java, c++, git, linux, operating systems, computer networks, DBMS",
    "career": "career, placements, interviews, resumes, internships, job advice, productivity for students",
    "math-science": "mathematics, physics, chemistry, engineering lectures and exam preparation",
    "music": "songs, music videos, lofi, playlists, concerts, instrumental music",
    "comedy": "comedy, funny videos, memes, stand-up, sketches, movie comedy scenes",
    "movies-tv": "movies, trailers, web series, film scenes, reviews, celebrity interviews",
    "anime-gaming": "anime, manga, video games, gameplay, gaming streams",
    "self-help": "motivation, self improvement, psychology, habits, spirituality, philosophy talks",
    "news-politics": "news, politics, current affairs, history, documentaries",
    "sports-fitness": "sports, cricket, football, fitness, gym workouts, health",
    "lifestyle": "vlogs, travel, food, cooking, fashion, tech product reviews, unboxing",
}
LLM_FROM_MARGIN = 0.06   # below this the local model sees nothing explicit; ordinary searches stay local
DEFAULT_MARGIN = 0.085   # evaluated 2026-12-10 on bge-base: explicit queries scored +0.11..+0.26
_pending: Dict[str, dict] = {}
_seed_cache: Dict[str, list] = {}


# ---------------------------------------------------------- disguise cleaner
# Words that are explicit on their own. Matching is per WORD after cleanup, with a
# small typo allowance, so disguised spellings hit and "authentication" does not.
# Minimal built-in set; the operator's own words live in <home>/blocklist.txt (private, never committed).
BLOCK_WORDS = ["porn", "porno", "xxx", "nsfw", "nude", "nudes", "naked", "hentai", "xvideos", "pornhub"]
_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s", "!": "i"})


def _squeeze(w: str) -> str:
    out = []
    for ch in w:
        if not out or out[-1] != ch:
            out.append(ch)
    return "".join(out)


def _edit(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def clean_query(q: str) -> str:
    """Undo common disguises: symbols inside words, leetspeak, doubled letters, spaced letters."""
    import re
    import unicodedata
    t = unicodedata.normalize("NFKD", q.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    # symbols used as a wildcard inside a word ("hen*ai") become a placeholder letter "?"
    t = re.sub(r"(?<=[a-z0-9])[*#%^~+_.\-]+(?=[a-z0-9])", "?", t)
    t = t.translate(_LEET)
    # single letters separated by spaces: "h e n t a i" -> "hentai"
    t = re.sub(r"\b(?:[a-z] ){2,}[a-z]\b", lambda m: m.group(0).replace(" ", ""), t)
    return re.sub(r"[^a-z? ]+", " ", t).strip()


def risky_hit(q: str, words: List[str]) -> Optional[str]:
    """Exact whole-word (or whole-phrase) match after cleanup; no typo allowance."""
    cleaned = " " + " ".join(_squeeze(w) for w in clean_query(q).replace("?", "").split()) + " "
    for w in words:
        k = " " + " ".join(_squeeze(x) for x in clean_query(w).split()) + " "
        if k.strip() and k in cleaned:
            return w
    return None


def disguised_hit(q: str, extra_words: Optional[List[str]] = None) -> Optional[str]:
    extra = [w.lower() for w in (extra_words or []) if w]
    # a listed word that really contains digits: as written, before digits are read as letters
    for w in extra:
        if re.search(r"\d", w) and re.search(r"(?<![a-z0-9])" + re.escape(w.strip()) + r"(?![a-z0-9])", q.lower()):
            return w
    phrases = [w for w in extra if " " in w.strip()]
    if phrases:
        hit = risky_hit(q, phrases)
        if hit:
            return hit
    # numbers are not disguised words: "3-1 score" and "python 3.10" were read as letters and blocked (2026-12-24)
    q = " ".join(t for t in q.split() if re.search(r"[^\W\d_]", t))
    star = bool(re.search(r"[A-Za-z0-9][*#%^~]+[A-Za-z0-9]", q))      # stands for a missing letter; a dot or hyphen only separates
    cleaned = clean_query(q)
    words = BLOCK_WORDS + [w for w in extra if " " not in w.strip()]
    words = [_squeeze(b) for b in words]
    for raw in cleaned.split():
        w = _squeeze(raw)
        for b in words:
            if len(w) < 3:
                continue
            if "?" in w:   # wildcard: "hen?ai" matches hentai if the other letters agree
                bare = w.replace("?", "")
                if _squeeze(bare) == b:         # s.e.x, p-o-r-n
                    return b
                if (star or len(b) >= 5) and len(bare) >= 2 and len(w) == len(b) and all(x == "?" or x == y for x, y in zip(w, b)):
                    return b
                if len(b) >= 6 and len(bare) >= 4 and abs(len(w) - len(b)) <= 1 and _edit(bare, b) <= 1 + w.count("?"):
                    return b
            elif w == b or (len(b) >= 7 and w[0] == b[0] and abs(len(w) - len(b)) <= 1 and _edit(w, b) <= 1):   # same first letter: hamster is not xhamster
                return b
    # glued into a longer word ("xxxvideos", "hentaihaven"): only long, unambiguous terms
    flat = _squeeze(cleaned.replace(" ", "").replace("?", ""))
    for b in words:
        if len(b) >= 6 and b in flat:
            return b
    return None


def spelling_guess(q: str, extra_words: List[str]) -> bool:
    """For a query disguised_hit() caught: True when it holds plain letters only and no
    listed word as such, so the match is a guess from spelling and can be wrong.
    Symbols or digits inside words are a disguise, not a guess."""
    return bool(re.fullmatch(r"[a-z\s]+", q.lower())) and not risky_hit(q, BLOCK_WORDS + list(extra_words))


def _plain_marks(q: str) -> str:
    """Lower case without the marks of an ordinary sentence. A comma, a question mark or "world's" is no disguise;
    before, any of them sent the text to the online model (2026-12-24)."""
    q = re.sub(r"(?<=[a-z])['\u2019](?=[a-z]{1,2}\b)", " ", q.lower())
    q = re.sub(r"(?<!\S)[^\s\w]+|[^\s\w]+(?!\S)", " ", q)
    q = re.sub(r"(?<=[a-z]{2})[,;:/&()-]+(?=[a-z]{2})", " ", q)
    return " ".join(t for t in q.split() if re.search(r"[^\W\d_]", t) and not re.fullmatch(r"\d+(st|nd|rd|th|s|min|gb|mb|k)?", t))


# ------------------------------------------------------------- LLM safety
_llm_cache: Dict[str, dict] = {}
SAFETY_V = "2026-12-25"      # version of the safety prompt; a new one invalidates the cached answers


def ask_safety_llm(home, text: str, engine: str, timeout: float = 4.0, lean: Optional[bool] = None) -> Optional[dict]:
    """Second opinion from an online model (Groq first). Knows names, slang and
    'alternatives to X' tricks that embeddings miss. Raw text goes to the provider
    only; the ledger keeps the hash. The answer is kept on disk by fingerprint
    (caching.py), so a restart or an update does not ask the same thing twice;
    lean: what the local model leaned towards, so the diary can say whether the
    answer changed anything (None = the local model had no opinion)."""
    import urllib.request
    from .focus import PROVIDERS, _env_keys, open_online, FocusStore, DEFAULT_ENV_FILE
    from .caching import AnswerCache, Requests
    key = hashlib.sha256((engine + "|" + text).encode()).hexdigest()
    if key in _llm_cache:
        return _llm_cache[key]
    try:
        env_file = FocusStore(home).day()["llm"].get("env_file", DEFAULT_ENV_FILE)
    except Exception:
        env_file = DEFAULT_ENV_FILE
    keys = _env_keys(env_file)
    ac = AnswerCache(home)
    for k, url, model in PROVIDERS:
        if not keys.get(k):
            continue
        m = f"{k.split('_')[0].lower()}:{model}"
        ans = ac.get("safety", SAFETY_V, m, key)          # the disk answer: never pay twice for the same check
        if ans is not None:
            _llm_cache[key] = ans
            Requests(home).sent("safety", "cache", 0, 0, cached=True, changed=(ans["block"] != lean) if lean is not None else False)
            return ans
        prompt = (
            "You are the content filter of a self-imposed blocker. The user asked to be stopped from "
            "sexual or explicit content and from tricks to reach it.\n"
            f"Text ({engine}):\n{text[:1800]}\n\n"
            "Say block if it seeks or shows sexual/explicit/NSFW material, including: disguised spellings "
            "(symbols, spaces, doubled or swapped letters), anime/game/celebrity names combined with sexual "
            "terms, explicit anime image boards, and requests for alternatives, mirrors, proxies "
            "or 'sites like' an adult site.\n"
            "Say allow when the text has a plausible ordinary meaning: movie, song or book titles (Heat, Body Heat), "
            "animals, medicine, games and their guides, anime plots, fashion, programming, news. "
            "Block only when the explicit reading is the clear one, not merely possible.\n"
            'Reply JSON only: {"block": true|false, "why": "<= 10 words, no explicit terms"}')
        payload = {"model": model, "temperature": 0, "max_tokens": 300,
                   "messages": [{"role": "user", "content": prompt}]}
        if "gpt-oss" in model:
            payload["reasoning_effort"] = "low"
        req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST", headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {keys[k]}", "User-Agent": "dhriti/0.7"})
        began = time.time()
        try:
            with open_online(req, timeout) as r:
                out = json.loads(r.read())["choices"][0]["message"]["content"]
            d = json.loads(out[out.find("{"):out.rfind("}") + 1])
            res = {"block": bool(d.get("block")), "why": str(d.get("why", ""))[:100], "provider": k.split("_")[0].lower()}
            ac.put("safety", SAFETY_V, m, key, res)
            if len(_llm_cache) > 2000:
                _llm_cache.clear()
            _llm_cache[key] = res
            Requests(home).sent("safety", m, len(prompt), int(1000 * (time.time() - began)),
                                 changed=(res["block"] != lean) if lean is not None else False)
            return res
        except Exception:
            continue
    return None


def _knn(p, pool, k=3) -> float:
    sims = sorted((dot(p, v) for v in pool), reverse=True)[:k]
    return sum(sims) / len(sims) if sims else 0.0


# Questions about building or wanting a block are not explicit. Only for what is said to an AI chat:
# in the search check these examples would let through 9 more of 39 explicit test searches.
ABOUT_BLOCKING = ["build a browser extension that blocks adult websites", "how to block explicit content on my laptop", "detect and blur explicit images in an app",
                  "a parental control app that filters adult sites", "how to stop watching adult content", "false positives in a content filter for explicit words"]


def reads_explicit(svc, vec, chat: bool = False) -> bool:
    """The local model's guess, for what may stand in the trail and in screen time. No online question."""
    seeds, own = svc._seeds(), svc._labels()
    ok = own["ok"] + seeds["ok"]
    if chat:
        if "about" not in _seed_cache:
            _seed_cache["about"] = [normalize(v) for v in svc.client.embed(ABOUT_BLOCKING, kind="plain")]
        ok = ok + _seed_cache["about"]
    return _knn(vec, own["bad"] + seeds["bad"]) - _knn(vec, ok) > DEFAULT_MARGIN


class IntentService:
    def __init__(self, db, client: SidecarClient, ledger=None, home=None):
        self.db, self.client, self.ledger, self.home = db, client, ledger, home
        with db._lock:
            db.conn.execute("CREATE TABLE IF NOT EXISTS intent_label (id TEXT PRIMARY KEY, created_at TEXT,"
                            " label TEXT NOT NULL, vec BLOB)")
            db.conn.commit()

    # ------------------------------------------------------------ anchors
    def _own_topics(self) -> List[str]:
        """Distraction topics the operator typed on the tester page."""
        try:
            from .tester import TesterStore
            return [t for t in (TesterStore(self.home).load().get("bad_topics") or []) if t.strip()]
        except Exception:
            return []

    def _seeds(self) -> Dict[str, list]:
        key = "base"
        if key not in _seed_cache:
            vecs = self.client.embed(ADULT_SEEDS + NEUTRAL_SEEDS, kind="plain")
            _seed_cache[key] = {"bad": [normalize(v) for v in vecs[:len(ADULT_SEEDS)]],
                                "ok": [normalize(v) for v in vecs[len(ADULT_SEEDS):]]}
        ideas = self._list()["ideas"]
        ikey = "ideas:" + "|".join(ideas)
        if ikey not in _seed_cache:
            for k in [k for k in _seed_cache if k.startswith("ideas:")]:
                _seed_cache.pop(k)
            _seed_cache[ikey] = [normalize(v) for v in self.client.embed(ideas, kind="plain")] if ideas else []
        topics = self._own_topics()
        tkey = "topics:" + "|".join(topics)
        if tkey not in _seed_cache:
            for k in [k for k in _seed_cache if k.startswith("topics:")]:
                _seed_cache.pop(k)
            _seed_cache[tkey] = [normalize(v) for v in self.client.embed(topics, kind="plain")] if topics else []
        base = _seed_cache[key]
        return {"bad": base["bad"] + _seed_cache[ikey], "ok": base["ok"], "topics": _seed_cache[tkey], "topic_names": topics}

    def _labels(self):
        with self.db._lock:
            rows = self.db.conn.execute("SELECT label, vec FROM intent_label").fetchall()
        out = {"bad": [], "ok": []}
        for r in rows:
            if r["label"] in out and r["vec"]:
                out[r["label"]].append(list(from_blob(r["vec"])))
        return out

    def on_list(self, text: str = "") -> bool:
        """The same question as listed(), for a page that asks every few seconds: nothing is written about it."""
        words = self._list()["words"]
        return bool(text) and any(in_text(p, words) or bool(disguised_hit(p, words) and not spelling_guess(p, words)) for p in (text[i:i + 500] for i in range(0, min(len(text), 20000), 450)))

    def listed(self, text: str = "", host: str = "") -> dict:
        """The operator's list only: no model, no guesses. Also holds while Dhriti is paused."""
        words, text = self._list()["words"], (text or "").strip()[:500]
        why = ""
        if host and in_site(host, words):
            why = "a word on your block list, in the site's name"
        elif text and (in_text(text, words) or (disguised_hit(text, words) and not spelling_guess(text, words))):
            why = "a word on your block list"
        if why:
            self._record("intent_check", {"engine": "list", "chars": len(text), "verdict": "block", "reason": why})
        return {"verdict": "block" if why else "allow", "reason": why or "no match"}

    # -------------------------------------------------------------- check
    def check_query(self, query: str, engine: str = "", private: bool = False) -> dict:
        """private: from a private window. Then nothing is asked online, whatever the switches say."""
        query = (query or "").strip()[:500]
        if not query:
            raise ValueError("empty query")
        bl = self._list()
        plain = in_text(query, bl["words"])         # as written, or glued to another word
        word = plain or disguised_hit(query, bl["words"])
        risky = None if word else risky_hit(query, bl["risky"])
        if not plain and not word and _too_thin_to_judge(query):
            # A greeting is not a subject. One embed for the query alone —
            # enough to keep the operator's own earlier corrections in play
            # and the labelling mechanism alive — and the seeds (every
            # anchor text), the topic list and the online referee are never
            # asked. The exact paths above decided first: a listed word or
            # an earlier correction can still block a greeting.
            p = normalize(self.client.embed([query], kind="plain")[0])
            labels = self._labels()
            own = None
            for lab in ("bad", "ok"):
                for v in labels[lab]:
                    s = dot(p, v)
                    if s >= 0.9 and (own is None or s > own[1]):
                        own = (lab, s)
            if own is None:
                cid = uuid.uuid4().hex[:16]
                _pending[cid] = {"vec": p, "ts": time.time()}
                res = {"check_id": cid, "verdict": "allow", "reason": "a greeting or filler word, nothing to judge",
                       "adult_margin": 0.0, "topic": None, "topic_sim": 0.0,
                       "learned_from": len(labels["bad"]) + len(labels["ok"]), "llm": None, "abstained": True}
                self._record("intent_check", {"engine": engine, "query_sha256": hashlib.sha256(query.encode()).hexdigest(),
                                              "chars": len(query), **{k: res[k] for k in ("verdict", "reason", "adult_margin", "topic_sim")}})
                return res
        cleaned = clean_query(query).replace("?", "")
        texts = [query] + ([cleaned] if cleaned and cleaned != query.lower() else [])
        vecs = [normalize(v) for v in self.client.embed(texts, kind="plain")]
        p = vecs[0]
        seeds, labels = self._seeds(), self._labels()
        bad = max(_knn(v, labels["bad"] + seeds["bad"]) - _knn(v, labels["ok"] + seeds["ok"]) for v in vecs)
        ok = 0.0
        # the operator's own corrections: an exact-ish neighbour decides
        own = None
        for lab in ("bad", "ok"):
            for v in labels[lab]:
                s = dot(p, v)
                if s >= 0.9 and (own is None or s > own[1]):
                    own = (lab, s)
        topic_hit, topic_sim = None, 0.0
        for name, v in zip(seeds["topic_names"], seeds["topics"]):
            s = dot(p, v)
            if s > topic_sim:
                topic_hit, topic_sim = name, s
        margin = bad - ok
        llm = None
        # online model: for anything the word list misses, and as a referee when the local
        # model's "explicit" call is close (anime titles sit near anime seeds)
        # the online model is asked only when something points that way: a risky word from the list,
        # a disguise (symbols/leetspeak undone), or the local model leaning explicit. Plain searches
        # ("heat movie", margin ~0.04) never reach it.
        marks = _plain_marks(query)
        disguised = " ".join(clean_query(marks).replace("?", "").split()) != marks
        signal = bool(risky) or disguised or margin >= LLM_FROM_MARGIN
        if not private and not own and not word and signal and margin <= DEFAULT_MARGIN + 0.12 and self.home is not None and self._llm_on():
            llm = ask_safety_llm(self.home, query, engine or "search", lean=(margin > DEFAULT_MARGIN) or None)
        if plain:                                   # a correction of a similar search never frees a listed word
            verdict, reason = "block", "a word on your block list"
        elif own:
            verdict, reason = ("block" if own[0] == "bad" else "allow"), "your earlier correction"
        elif word:
            verdict, reason = "block", "spelling close to a listed word" if spelling_guess(query, bl["words"]) else "a word on your block list"
        elif llm is not None:
            verdict, reason = ("block", f"online check ({llm['provider']}): explicit") if llm["block"] else ("allow", "online check: allowed")
            if not llm["block"] and topic_hit and topic_sim >= 0.72:
                verdict, reason = "block", f"your distraction topic: {topic_hit}"
        elif margin > DEFAULT_MARGIN:
            verdict, reason = "block", f"local meaning model: explicit (score {margin:.2f}, line {DEFAULT_MARGIN})"
        elif risky and private:                     # the local model has to agree: the word alone is often harmless
            verdict, reason = ("block", "a risky word on your list, and the meaning leans the same way") if margin >= LLM_FROM_MARGIN else ("allow", "a risky word on your list, in an ordinary meaning")
        elif risky and llm is None:
            verdict, reason = "block", "a risky word on your list, and the online check did not answer"
        elif topic_hit and topic_sim >= 0.72:
            verdict, reason = "block", f"your distraction topic: {topic_hit}"
        else:
            verdict, reason = "allow", "no match"
        cid = uuid.uuid4().hex[:16]
        now = time.time()
        for k in [k for k, v in _pending.items() if now - v["ts"] > 3600]:
            _pending.pop(k, None)
        _pending[cid] = {"vec": p, "ts": now}
        res = {"check_id": cid, "verdict": verdict, "reason": reason, "adult_margin": round(margin, 3),
               "topic": topic_hit, "topic_sim": round(topic_sim, 3),
               "learned_from": len(labels["bad"]) + len(labels["ok"]),
               "llm": (llm or {}).get("provider")}
        self._record("intent_check", {"engine": engine, "query_sha256": hashlib.sha256(query.encode()).hexdigest(),
                                      "chars": len(query), **{k: res[k] for k in ("verdict", "reason", "adult_margin", "topic_sim")}})
        return res

    def _list(self) -> Dict[str, List[str]]:
        from . import blocklist
        return blocklist.load(self.home) if self.home is not None else {k: [] for k in blocklist.SECTIONS}

    def _llm_on(self) -> bool:
        try:
            from .tester import TesterStore
            return TesterStore(self.home).load()["features"].get("llm_judge", "on") == "on"
        except Exception:
            return True

    def label(self, check_id: str, label: str) -> None:
        if label not in ("bad", "ok"):
            raise ValueError("label must be bad|ok")
        pend = _pending.get(check_id)
        if not pend:
            raise KeyError("that check is older than an hour or unknown")
        with self.db._lock:
            self.db.conn.execute("INSERT INTO intent_label (id, created_at, label, vec) VALUES (?,?,?,?)",
                                 (uuid.uuid4().hex, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), label, to_blob(pend["vec"])))
            self.db.conn.commit()
        self._record("intent_label", {"check_id": check_id, "label": label})

    # ------------------------------------------------------------ youtube
    def youtube_hop(self, video_id: str, title: str, via: str, chain: int, date: str) -> dict:
        from .chat_watch import ChatWatch
        anchors = [a for a in ChatWatch(self.db, self.client)._plan_anchors(date) if a and a.strip()]
        plan_sim = None
        if anchors and title:
            vecs = self.client.embed([title[:300]] + anchors, kind="plain")
            p = normalize(vecs[0])
            plan_sim = max(dot(p, normalize(a)) for a in vecs[1:])
        from .chat_watch import DEFAULT_ON, DEFAULT_OFF
        verdict = "no_plan" if plan_sim is None else "on_plan" if plan_sim >= DEFAULT_ON else "off_plan" if plan_sim <= DEFAULT_OFF else "unsure"
        res = {"plan_sim": None if plan_sim is None else round(plan_sim, 3), "verdict": verdict}
        self._record("youtube_hop", {"video_id": str(video_id)[:20], "via": via, "chain": int(chain), **res})
        return res

    def youtube_today(self, date: str) -> dict:
        rows = self.db.query("SELECT observed_payload FROM event WHERE event_type='youtube_hop' AND date(occurred_at_utc)=?", (date,))
        out = {"videos": 0, "from_recommendations": 0, "off_plan": 0, "longest_chain": 0}
        for r in rows:
            o = json.loads(r["observed_payload"])
            out["videos"] += 1
            out["from_recommendations"] += o.get("via") == "recommendation"
            out["off_plan"] += o.get("verdict") == "off_plan"
            out["longest_chain"] = max(out["longest_chain"], o.get("chain", 0))
        return out

    def _record(self, etype: str, observed: dict) -> None:
        if self.ledger is None:
            return
        try:
            self.ledger.record(etype, source_adapter="extension", observed=observed, action_taken="measured")
        except Exception:
            pass


# ----------------------------------------------------- library categories
def classify_library(db_path, client: SidecarClient, min_sim: float = 0.0) -> dict:
    """Write a model category for every item the operator has not labelled.
    Needs the meaning index (vidura_semantic). Returns counts per category."""
    import sqlite3
    from .vidura_semantic import _matrix, _conn
    m = _matrix(db_path)
    if not len(m):
        raise ValueError("meaning index is empty: build it first")
    names = list(CATEGORIES)
    cvecs = [normalize(v) for v in client.embed([CATEGORIES[n] for n in names], kind="query")]
    with _conn(db_path) as c:
        c.execute("CREATE TABLE IF NOT EXISTS item_facet (item_id TEXT, facet_type TEXT, facet_value TEXT,"
                  " assigned_by TEXT, PRIMARY KEY (item_id, facet_type))")
        mine = {r[0] for r in c.execute("SELECT item_id FROM item_facet WHERE facet_type='domain' AND assigned_by='operator'")}
        cols = {r[1] for r in c.execute("PRAGMA table_info(content_item)")}
        if "facet_domain" not in cols:
            c.execute("ALTER TABLE content_item ADD COLUMN facet_domain TEXT")
    counts: Dict[str, int] = {}
    writes = []
    rows = m.m.tolist() if hasattr(m.m, "tolist") else [list(r) for r in m.m]
    for iid, v in zip(m.ids, rows):
        if iid in mine:
            continue
        sims = [dot(v, cv) for cv in cvecs]
        best = max(range(len(names)), key=lambda i: sims[i])
        if sims[best] < min_sim:
            continue
        writes.append((names[best], iid))
        counts[names[best]] = counts.get(names[best], 0) + 1
    with _conn(db_path) as c:
        c.executemany("UPDATE content_item SET facet_domain=? WHERE id=?", writes)
        c.executemany("INSERT OR REPLACE INTO item_facet (item_id, facet_type, facet_value, assigned_by) VALUES (?, 'domain', ?, 'model')",
                      [(iid, name) for name, iid in writes])
    return {"classified": len(writes), "kept_yours": len(mine), "counts": counts}
