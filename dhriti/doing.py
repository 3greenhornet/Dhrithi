"""Doing or knowing: what kind of time something is, not what it is about.

    try    practising: own code, an exercise, an error being solved
    read   studying: a lesson, a concept, documentation, revision
    know   being an audience: news, people, history, films, opinions, discussions
    hand   an AI was told to make it ("write a program that ..."): asked for, not practised
    ""     not clear, and shown as that

The local model compares a search, question or title with the examples below;
nothing is sent anywhere. Some programs and practice sites answer by themselves.
What the operator corrected by hand (`<home>/kinds.json`) comes before all of it.
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
from pathlib import Path
from typing import Dict, List

from .semantic import SidecarClient, dot, normalize

TRY, READ, KNOW, UNCLEAR = "try", "read", "know", ""
HAND = "hand"
KINDS = (TRY, READ, KNOW, HAND)   # operator can override any app/site as performer, study, audience, or delegated to AI
MARGIN = 0.02           # closer than this between doing and knowing: not clear
EXAMPLES: Dict[str, List[str]] = {
    TRY: ["my query returns duplicate rows, what am i doing wrong", "why is my code giving a null pointer exception", "TypeError list object is not callable", "check my solution to this problem",
          "solve this practice question step by step", "second highest salary sql query", "reverse a linked list in java", "two sum leetcode solution", "fix this error in my program",
          "my loop never stops", "sql practice problems with answers", "mock test aptitude questions", "write a program to find prime numbers", "is my answer correct",
          "how do i make this function return a list", "syntax error near unexpected token", "exercise 5 solution", "speed distance time problem with solution", "test cases failing hidden",
          "build a rest api project", "git push rejected error"],
    READ: ["sql joins explained", "java tutorial for beginners", "geeksforgeeks binary search tree", "what is dynamic programming", "difference between inner join and left join", "spring boot documentation",
           "time and work formulas and shortcuts", "lecture 4 operating systems process scheduling", "python course full tutorial", "how does a hash map work internally", "interview questions on oops concepts",
           "data structures notes pdf", "normalization in dbms with examples", "learn english tenses", "gate syllabus preparation", "linear algebra lecture", "react hooks explained",
           "probability formulas for aptitude", "how to prepare for coding interviews", "photosynthesis class 10 notes", "how to write a recursive function"],
    KNOW: ["who is this leader and what did he do", "why is housing so expensive in this city", "why does our country not have good leaders", "life of people in a big city documentary", "latest news about the war",
           "movie story explained", "actor net worth and family", "history of the empire", "is it true that", "what would happen if", "how did this country become rich", "politics and corruption scandal",
           "cricket match highlights", "best phone to buy", "restaurants near me", "biryani recipe", "do animals have tails", "song lyrics", "why do people behave like this", "celebrity interview",
           "how much does a pilot earn", "company layoffs 2026", "who invented the computer", "funny moments compilation", "weather tomorrow", "what is the meaning of life", "tech ceo talks about the future of ai"],
}
# Agentic AI coding tools where the agent writes/edits/audits while you direct & review.
# Honest bucket: HAND ("Delegated to AI"), NOT MAKE ("Doing & studying").
AGENT_APPS = {
    "Antigravity", "Antigravity Ide", "Antigravity IDE",
    "Claude Code", "Cursor", "Windsurf",
}
_AGENT_APP_RE = re.compile(r"^(antigravity|claude code|cursor|windsurf)\b", re.I)
HAND_SITES = re.compile(r"(^|\.)(chat\.z\.ai|z\.ai)$", re.I)

PROGRAMS = {
    "VS Code": TRY, "Visual Studio Code": TRY, "Code": TRY,
    "IntelliJ IDEA": TRY, "PyCharm": TRY, "Android Studio": TRY,
    "Antigravity": HAND, "Antigravity Ide": HAND, "Antigravity IDE": HAND,
    "Claude Code": HAND, "Cursor": HAND, "Windsurf": HAND,
    "Terminal": TRY, "Windows Terminal": TRY, "WindowsTerminal": TRY,
    "PowerShell": TRY, "cmd": TRY,
    "DBeaver": TRY, "pgAdmin": TRY, "MySQL Workbench": TRY, "Postman": TRY,
    "Notepad++": TRY,
}
_TRY_APP_RE = re.compile(
    r"^(vs\s?code|visual studio|intellij|pycharm|android studio|"
    r"windows\s?terminal|powershell|cmd|dbeaver|"
    r"pgadmin|mysql workbench|postman|notepad\+\+)\b",
    re.I,
)
_SELF_SITES = re.compile(r"^(dhriti|127\.0\.0\.1|localhost)(:\d+)?$", re.I)
PRACTICE = re.compile(
    r"(^|\.)(leetcode\.com|hackerrank\.com|codechef\.com|codeforces\.com|codewars\.com|"
    r"sqlzoo\.net|replit\.com|colab\.research\.google\.com|exercism\.org|atcoder\.jp|"
    r"codingbat\.com|onlinegdb\.com|gdbonline\.com|programiz\.(pro|com)|onecompiler\.com|"
    r"ideone\.com|jdoodle\.com|sqliteonline\.com|dbfiddle\.uk|db-fiddle\.com|kaggle\.com|"
    r"mycompiler\.io|rextester\.com|paiza\.io|sqlfiddle\.com|codepen\.io|jsfiddle\.net|"
    r"stackblitz\.com|codesandbox\.io)$"
)
# Detect online compilers / interactive editors by page title or URL path (never stores raw title).
_PRACTICE_TITLE_RE = re.compile(
    r"\b("
    r"online\s+(?:compiler|ide|editor|interpreter|sql\s+editor)|"
    r"(?:java|python|c\+\+|c#|c|js|javascript|typescript|sql|mysql|postgres|postgresql|go|rust|php|ruby|kotlin|swift|r|bash|shell)\s+(?:online\s+)?(?:compiler|ide|playground|sandbox|fiddle|executor|runner|repl)|"
    r"tryit\s+editor|try\s+sql|sql\s+practice|code\s+playground|interactive\s+sql|"
    r"live\s+code\s+editor|run\s+code\s+online"
    r")\b",
    re.I,
)
ROLE_LABELS = {
    "make": "Doing & studying",
    "hand": "Delegated to AI",
    "join": "Asking & talking",
    "watch": "Audience",
    "": "Not clear",
}
# Single canonical 5-value vocabulary; MAKE/WATCH/JOIN/HAND are derived roll-ups, not a second taxonomy.
ACTIVITY_KINDS = ("try", "read", "join", "hand", "know")
ROLE_GROUPS = {
    "make": ("try", "read"),
    "join": ("join",),
    "hand": ("hand",),
    "watch": ("know",),
}
FEEDS = re.compile(r"(^|\.)(instagram|facebook|x|twitter|reddit|netflix|primevideo|hotstar|cricbuzz|espncricinfo|pinterest)\.com$|(^|\.)pinterest\.[a-z.]{2,6}$", re.I)
# An order to make something, at the start of the message or after "can you". "Make sense of", "write down for me what it means" are questions.
ORDER = re.compile(r"^\W*(?:(?:ok(?:ay)?|yes|yeah|now|then|so|and|also|please|pls|hey|hi|first|next|just|can you|could you|will you|would you|i want you to|i need you to|help me(?: to)?|go ahead and|let'?s)\W+){0,5}"
                   r"(?:(?:write|build|create|generate|implement|develop|rewrite|refactor|add|fix|convert|translate|make|(?:code|design|draft|program)(?= (?:a|an|the|me|this|that|it|my|our|some|one)\b))\b(?!\s+(?:sense|sure|it (?:clear|simple|short)|me understand|down|up my mind))"
                   r"|give me (?:the |a |an |full |complete |whole |working |entire )*(?:code|script|program|app|template|essay|cover letter|resume|function|query)\b)", re.I)
_vecs: Dict[str, list] = {}
_lock = threading.Lock()


def _examples(client, home=None) -> Dict[str, list]:
    """The examples' vectors; computed once, then from disk (seconds on a busy laptop)."""
    with _lock:
        if len(_vecs) == 3:
            return _vecs
        f = Path(home) / "kind_examples.json" if home else None
        key = hashlib.sha256(json.dumps(EXAMPLES).encode()).hexdigest()
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            probe = normalize(client.embed(EXAMPLES[TRY][:1], kind="plain")[0])        # another model means other vectors
            if d["key"] == key and dot(probe, d["vecs"][TRY][0]) > 0.99:
                _vecs.update(d["vecs"])
                return _vecs
        except (AttributeError, OSError, ValueError, KeyError, TypeError):
            pass
        patient = SidecarClient(home, timeout=60) if home and isinstance(client, SidecarClient) else client
        got = {k: [normalize(v) for i in range(0, len(t), 12) for v in patient.embed(t[i:i + 12], kind="plain")] for k, t in EXAMPLES.items()}
        _vecs.update(got)
        if f:
            tmp = f.with_suffix(".tmp")
            tmp.write_text(json.dumps({"key": key, "vecs": {k: [[round(x, 6) for x in v] for v in vs] for k, vs in got.items()}}), encoding="utf-8")
            tmp.replace(f)
        return _vecs


def by_place(app: str = "", site: str = "", title: str = "") -> str:
    """What some programs and sites are for, whatever the title says.
    For sites, an optional webpage title also detects online compilers/playgrounds
    (e.g. GeeksforGeeks compiler, W3Schools Tryit Editor) without storing raw titles."""
    if site:
        if HAND_SITES.search(site):
            return HAND
        if _SELF_SITES.match(site.strip()):
            return JOIN
        if PRACTICE.search(site) or MAKE_SITES.search(site):
            return TRY
        if title and _PRACTICE_TITLE_RE.search(title):
            return TRY
        return KNOW if FEEDS.search(site) else UNCLEAR
    if app in PROGRAMS:
        return PROGRAMS[app]
    a = str(app or "").strip()
    if a and _AGENT_APP_RE.match(a):
        return HAND
    if a and _TRY_APP_RE.match(a):
        return TRY
    if title and _PRACTICE_TITLE_RE.search(title):
        return TRY
    return UNCLEAR


def kind_of(client, vec, text: str = "", topic: str = "", home=None) -> str:
    """vec: the text's vector. A title of one or two words without a known subject ("Inbox") says nothing."""
    if vec is None or (text and len(text.split()) <= 2 and not topic):
        return UNCLEAR
    s = {}
    for k, vs in _examples(client, home).items():
        top = sorted((dot(vec, v) for v in vs), reverse=True)[:3]
        s[k] = 0.6 * top[0] + 0.25 * top[1] + 0.15 * top[2]
    doing = max(s[TRY], s[READ])
    if abs(doing - s[KNOW]) < MARGIN:
        return UNCLEAR
    return KNOW if s[KNOW] > doing else TRY if s[TRY] > s[READ] else READ


# What part the operator has in it, which is not the same as its worth: an excellent film is still watched.
MAKE, JOIN, WATCH = "make", "join", "watch"
MAKES = {"Word", "Excel", "PowerPoint", "Photoshop", "Premiere Pro", "Blender", "Figma", "DaVinci Resolve"}
JOINS = {"WhatsApp", "Telegram", "Teams", "Slack", "Discord", "Zoom", "Claude app", "ChatGPT app", "Outlook", "OneNote"}
WATCHES = {"VLC", "Media Player", "Netflix", "Spotify", "Acrobat"}
MAKE_SITES = re.compile(r"(^|\.)(docs\.google\.com|figma\.com|canva\.com|overleaf\.com|codepen\.io|codesandbox\.io|github\.dev)$")
JOIN_SITES = re.compile(r"(^|\.)(chatgpt\.com|chat\.openai\.com|claude\.ai|gemini\.google\.com|chat\.deepseek\.com|chat\.qwen\.ai|qwen\.ai|perplexity\.ai|web\.whatsapp\.com|web\.telegram\.org|mail\.google\.com|meet\.google\.com|teams\.microsoft\.com|discord\.com"
                        r"|google\.[a-z.]{2,6}|bing\.com|duckduckgo\.com|search\.brave\.com)$")


def role(app: str, site: str, kind: str, sure: bool = False, stance: str = "") -> str:
    """make = Doing & studying (hands-on editors/compilers, SQL/Java/project study inside AI chat).
    hand = Delegated to AI (Antigravity, Claude Code, Cursor, Windsurf, Z.ai, or AI told to build it).
    join = Asking & talking (chats, searches, emails, Dhriti itself, project-audit/meta prompts).
    watch = Audience (videos, feeds, passive browsing).
    "" = Not clear.
    """
    # Explicit manual correction by the operator wins first
    if sure and kind == TRY:
        return MAKE
    # Studying or concrete debugging inside online AI chat counts as Doing & studying
    if stance in ("participant_study", "building_concrete"):
        return MAKE
    place = by_place(app, site)
    if place == HAND:
        return HAND
    if place == TRY or (site and MAKE_SITES.search(site)) or (not site and app in MAKES):
        return MAKE
    # Dhriti's own dashboard is checking/configuring your tool, never passive "Audience"
    if site and _SELF_SITES.match(site.strip()):
        return JOIN
    if (site and JOIN_SITES.search(site)) or (not site and app in JOINS):
        if stance == "meta_validation":
            return JOIN
        return HAND if kind == HAND else JOIN
    return WATCH if site or app in WATCHES else UNCLEAR


def handed(text: str) -> bool:
    """A message to an AI that tells it to make something. What comes back is the AI's work, steered by the operator."""
    return bool(ORDER.match(" ".join(str(text or "").split())[:400]))


class Kinds:
    """The operator's corrections: a site, program or subject that always counts as one kind."""
    def __init__(self, home):
        self.path = Path(home) / "kinds.json"

    def all(self) -> Dict[str, str]:
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            return {str(k): v for k, v in d.items() if v in KINDS}
        except (OSError, ValueError, AttributeError):
            return {}

    def set(self, name: str, kind: str) -> None:
        name = " ".join(str(name or "").split())[:120].lower()
        if not name or kind not in KINDS + ("",):
            raise ValueError("say what it is: try, read or know")
        d = self.all()
        d.pop(name, None)
        if kind:
            d[name] = kind
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, indent=1), encoding="utf-8")
        tmp.replace(self.path)
