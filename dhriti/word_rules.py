"""The listed words, wherever they are written: typed text, site names, whole addresses.

One definition for all of it. The extension turns url_rules() into browser rules
that act before a page loads, also while Dhriti is paused or its program is down.

- A word of 6+ letters counts at the start or end of a longer one ("wordcity",
  "eword"). Of 63,062 dictionary and name-list words, two were hit, both explicit.
- A word of 5 letters counts the same way when no ordinary word begins or ends with it
  (word_edges.bin: how 66,000 words and names begin and end). Until 2026-12-24 such a word passed behind an unknown one.
- Shorter words count alone, as a plural, or joined to the pieces adult sites are
  named with (BEFORE / AFTER), because they sit inside ordinary words.
- A word with digits counts like a long one from 5 characters on (until 2026-12-24 only alone:
  a listed word joined to "video" opened a site). Shorter ones only before a piece of 3+ letters.
- Two listed words written as one count, and so does a listed phrase written as one word.
- The middle of a longer word counts only between two such pieces: harmless titles
  contain listed words there, and the operator wants no fragment matching.
"""
from __future__ import annotations

import re
import unicodedata
import zlib
from functools import lru_cache
from pathlib import Path
from typing import List

BEFORE = "e my the best free top hot hd x new real all web live go your sex xxx anime teen i".split()
AFTER = ("s es tube hub city haven world zone land club cam cams live chat stream streams manga anime video videos vids vid pic pics image images "
         "photo photos gif gifs comic comics hd tv xxx sex porn star stars site sites online free girl girls fan fans io app web net movie movies "
         "clip clips game games party box list lab plus pro x").split()
ENDINGS = ("xxx", "porn", "adult", "sex")      # web endings sold for explicit sites only
LONG = 6
_PIECES3 = [x for x in AFTER if len(x) >= 3]


def _words(words: List[str]) -> List[str]:
    from .intent import BLOCK_WORDS
    out = []
    for w in BLOCK_WORDS + list(words):
        w = " ".join(re.findall(r"[a-z0-9]+", _plain(w)))
        if len(w) >= 3 and w not in out:
            out.append(w)
    return out


def _plain(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", str(s or "").lower()) if not unicodedata.combining(c))


@lru_cache(maxsize=1)
def _edges() -> frozenset:
    try:
        return frozenset(zlib.decompress(Path(__file__).with_name("word_edges.bin").read_bytes()).decode().split())
    except (OSError, zlib.error):
        return frozenset()


def _long(w: str) -> bool:
    if len(w) == 5 and w.isalpha():
        return bool(_edges()) and w not in _edges()
    return len(w) >= (LONG if w.isalpha() else 5)


def _token(t: str, w: str, listed=()) -> bool:
    if t in (w, w + "s", w + "es"):
        return True
    if w not in t:
        return False
    if _long(w) and (t.startswith(w) or t.endswith(w)):
        return True
    at = t.find(w)
    a, b = t[:at], t[at + len(w):]
    if not w.isalpha():
        return not a and b in _PIECES3
    return (not a or a in BEFORE or a in listed) and (not b or b in AFTER or b in listed)


def in_text(text: str, words: List[str]) -> bool:
    toks = re.findall(r"[a-z0-9]+", _plain(text))
    line, ws = " " + " ".join(toks) + " ", _words(words)
    short = {w for w in ws if w.isalpha()}
    return any((" " + w + " " in line or " " + w + "s " in line or any(t.startswith(j) and t[len(j):] in ("", *AFTER) for j in [w.replace(" ", "")] for t in toks)) if " " in w else any(_token(t, w, short) for t in toks) for w in ws)


def in_site(host: str, words: List[str]) -> bool:
    host = (host or "").lower().rstrip(".")
    parts = [p for p in re.split(r"[.\-]", host) if p]
    if len(parts) > 1 and parts[-1] in ENDINGS:
        return True
    return in_text(" ".join(parts[:-1]), words)


_B, _E = r"(?:%[0-9a-f]{2}|[^a-z0-9%])", r"(?:[^a-z0-9]|$)"
PIECES = 8      # the browser refuses a rule with 20 alternatives (2 KB each); 12 pass, 8 leaves room for long words


def _split(items):
    return ["|".join(items[i:i + PIECES]) for i in range(0, len(items), PIECES)]


def url_rules(words: List[str]) -> List[str]:
    """Small patterns for the browser's own rules (RE2, matched anywhere in the address, any case).
    What they leave out (a short word with a piece on both sides) is in page_rules()."""
    out = [r"^https?://[^/?#]*\.(?:" + "|".join(ENDINGS) + r")(?::[0-9]+)?(?:[/?#]|$)"]
    ws = _words(words)
    short = [w for w in ws if w.isalpha() and not _long(w)]
    for w in ws:
        if " " in w:
            out.append(_B + (_B + "*").join(w.split()) + "s?" + _E)
            out += [f"{_B}{w.replace(' ', '')}(?:{x}){_E}" for x in _split(AFTER)]
        elif _long(w):
            out += [_B + w, w + _E]
        elif not w.isalpha():       # "a1" style words are common in addresses alone; typed searches still check them
            out += [f"{_B}{w}(?:{x}){_E}" for x in _split(_PIECES3)]
        else:
            out += [f"{_B}{w}(?:{x}){_E}" for x in _split([s for s in short if s != w])]
            out += [_B + w + _E] + [f"{_B}{w}(?:{x}){_E}" for x in _split(AFTER)] + [f"{_B}(?:{x}){w}s?{_E}" for x in _split(BEFORE)]
    return out


def page_rules(words: List[str]) -> List[str]:
    """One full pattern per word, for the check the extension makes itself."""
    return [f"{_B}(?:{'|'.join(BEFORE)})?{w}(?:{'|'.join(AFTER)})?{_E}" for w in _words(words) if w.isalpha()]


def samples(words: List[str]) -> List[str]:
    """Addresses the self-check expects to be stopped. They go to the extension only."""
    out = ["https://example.xxx/"]
    for w in _words(words):
        if " " in w:
            out += [f"https://www.google.com/search?q={w.replace(' ', '+')}", f"https://www.youtube.com/results?search_query={w.replace(' ', '')}"]
        elif not w.isalpha():
            out += [f"https://{w}video.com/", f"https://www.{w}tube.net/a/"] + ([f"https://www.google.com/search?q={w}"] if _long(w) else [])
        else:
            out += [f"https://www.{w}city.com/videos/", f"https://www.google.com/search?q=recent+{w}", f"https://search.brave.com/search?q=e{w}&source=desktop", f"https://www.reddit.com/r/{w}/", f"https://best{w}.com/", f"https://{w}videos.net/a?b=1"]
    return out


HARMLESS = ["https://www.google.com/search?q=essex+university+cocktail+recipe", "https://www.google.com/search?q=java+interview+questions", "https://en.wikipedia.org/wiki/Analysis",
            "https://www.youtube.com/results?search_query=spring+boot+security", "https://github.com/search?q=assessment", "https://www.google.com/search?q=heat+movie+cast"]
