"""The listed words, wherever they are written: typed text, site names, whole addresses.

One definition for all of it. The extension turns url_rules() into browser rules
that act before a page loads, also while Dhriti is paused or its program is down.

- A word of 6+ letters counts at the start or end of a longer one ("wordcity",
  "eword"). Of 63,062 dictionary and name-list words, two were hit, both explicit.
- Shorter words count alone, as a plural, or joined to the pieces adult sites are
  named with (BEFORE / AFTER), because they sit inside ordinary words.
- The middle of a longer word counts only between two such pieces: harmless titles
  contain listed words there, and the operator wants no fragment matching.
"""
from __future__ import annotations

import re
import unicodedata
from typing import List

BEFORE = "e my the best free top hot hd x new real all web live go your sex xxx anime teen i".split()
AFTER = ("s es tube hub city haven world zone land club cam cams live chat stream streams manga anime video videos vids vid pic pics image images "
         "photo photos gif gifs comic comics hd tv xxx sex porn star stars site sites online free girl girls fan fans io app web net movie movies "
         "clip clips game games party box list lab plus pro x").split()
ENDINGS = ("xxx", "porn", "adult", "sex")      # web endings sold for explicit sites only
LONG = 6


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


def _token(t: str, w: str) -> bool:
    if t in (w, w + "s", w + "es"):
        return True
    if not w.isalpha() or w not in t:
        return False
    if len(w) >= LONG and (t.startswith(w) or t.endswith(w)):
        return True
    at = t.find(w)
    a, b = t[:at], t[at + len(w):]
    return (not a or a in BEFORE) and (not b or b in AFTER)


def in_text(text: str, words: List[str]) -> bool:
    toks = re.findall(r"[a-z0-9]+", _plain(text))
    line = " " + " ".join(toks) + " "
    return any((" " + w + " " in line) if " " in w else any(_token(t, w) for t in toks) for w in _words(words))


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
    for w in _words(words):
        if " " in w:
            out.append(_B + (_B + "+").join(w.split()) + _E)
        elif not w.isalpha():
            if len(w) >= 5:         # "a1" style words are common in addresses; typed searches still check them
                out.append(_B + w + _E)
        elif len(w) >= LONG:
            out += [_B + w, w + _E]
        else:
            out += [_B + w + _E] + [f"{_B}{w}(?:{x}){_E}" for x in _split(AFTER)] + [f"{_B}(?:{x}){w}s?{_E}" for x in _split(BEFORE)]
    return out


def page_rules(words: List[str]) -> List[str]:
    """One full pattern per word, for the check the extension makes itself."""
    return [f"{_B}(?:{'|'.join(BEFORE)})?{w}(?:{'|'.join(AFTER)})?{_E}" for w in _words(words) if w.isalpha()]


def samples(words: List[str]) -> List[str]:
    """Addresses the self-check expects to be stopped. They go to the extension only."""
    out = ["https://example.xxx/"]
    for w in _words(words):
        if w.isalpha():
            out += [f"https://www.{w}city.com/videos/", f"https://www.google.com/search?q=recent+{w}", f"https://search.brave.com/search?q=e{w}&source=desktop", f"https://www.reddit.com/r/{w}/", f"https://best{w}.com/", f"https://{w}videos.net/a?b=1"]
    return out


HARMLESS = ["https://www.google.com/search?q=essex+university+cocktail+recipe", "https://www.google.com/search?q=java+interview+questions", "https://en.wikipedia.org/wiki/Analysis",
            "https://www.youtube.com/results?search_query=spring+boot+security", "https://github.com/search?q=assessment", "https://www.google.com/search?q=heat+movie+cast"]
