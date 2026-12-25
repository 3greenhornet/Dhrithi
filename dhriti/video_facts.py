"""What YouTube itself says about a saved video: channel, its category, the maker's hidden tags, the description.

Read from the public page of the video, without signing in and without a key, only as far as the part that holds it. What YouTube
learns is that this address asked for that page. No account, no cookie, slowly (see video_sort.py). Answers None when the page
could not be read this time and {"gone": True} when the video is private or deleted.
"""
from __future__ import annotations

import gzip
import json
import re
import urllib.error
import urllib.request
import zlib
from typing import Optional

MOST = 2_600_000            # characters read of one page at most


class Refused(Exception):
    """YouTube does not want to be asked now: stop for a while, never go round it."""


def _text(page: str, name: str) -> str:
    m = re.search(r'"%s":("(?:[^"\\]|\\.)*")' % name, page)
    try:
        return json.loads(m.group(1)) if m else ""
    except ValueError:
        return ""


def read(page: str) -> Optional[dict]:
    m = re.search(r'"playabilityStatus":\{"status":"(\w+)"', page)
    title = re.search(r'"videoDetails":\{.*?"title":("(?:[^"\\]|\\.)*")', page)
    if not title:
        if m and m.group(1) == "LOGIN_REQUIRED" and "not a bot" in page:
            raise Refused("YouTube asks for a sign-in")
        if m and m.group(1) == "LOGIN_REQUIRED" and "rivate" not in page[m.start():m.start() + 400]:
            return {"closed": True}             # for signed-in adults: it exists, only its title is known here
        return {"gone": True} if m and m.group(1) in ("ERROR", "LOGIN_REQUIRED", "UNPLAYABLE") else None
    k = re.search(r'"videoDetails":\{.*?"keywords":(\[(?:"(?:[^"\\]|\\.)*",?)*\])', page.split('"channelId"')[0] if '"channelId"' in page else page)
    try:
        tags = [str(t)[:60] for t in json.loads(k.group(1))][:40] if k else []
    except ValueError:
        tags = []
    return {"title": json.loads(title.group(1))[:300], "channel": _text(page, "ownerChannelName")[:100], "category": _text(page, "category")[:40], "tags": tags, "about": _text(page, "shortDescription")[:3000]}


def fetch(video: str, timeout: float = 20.0) -> Optional[dict]:
    from .focus import open_online
    if not re.fullmatch(r"[\w-]{11}", video or ""):
        return None
    req = urllib.request.Request(f"https://www.youtube.com/watch?v={video}&hl=en", headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "en", "Accept-Encoding": "gzip"})
    try:
        with open_online(req, timeout) as r:
            if "consent." in r.geturl() or "/sorry/" in r.geturl():
                raise Refused("YouTube asks for something first")
            z = zlib.decompressobj(31) if (r.headers.get("Content-Encoding") or "") == "gzip" else None
            page = b""
            while len(page) < MOST:
                part = r.read(65536)
                if not part:
                    break
                page += z.decompress(part) if z else part
                if b'"ownerChannelName"' in page and b'"category":"' in page and b'"videoDetails"' in page:
                    break
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            raise Refused(f"YouTube answered {e.code}")
        return {"gone": True} if e.code in (404, 410) else None
    except (OSError, ValueError, zlib.error):
        return None
    return read(page.decode("utf-8", "replace"))
