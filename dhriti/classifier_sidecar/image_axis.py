"""Image axis: is a picture explicit? Two local models must agree.

1. Zero-shot CLIP (fastembed, Qdrant/clip-ViT-B-32) compares the picture with short
   "explicit" and "ordinary" descriptions. Fast, but on its own it takes skin tones,
   paintings and brown birds for bodies.
2. Marqo/nsfw-image-detection-384 (Apache-2.0, 22 MB ONNX, made for this one job)
   looks only at what CLIP suspects.
The score is the lower of the two, so BLUR_AT = 0.5 means both say so. Measured
2026-12-22 on 475 harmless pictures (photos, paintings, anime): CLIP alone at 0.75
flagged 72, the pair 4. Museum nudes mostly pass (4 of 22 flagged).
Without the second model file, CLIP decides alone at its old, stricter mark.
The operator's own corrections come first: learn() keeps a picture's fingerprint
(numbers, no address, no picture) and the same picture in another size follows it.
Lazy: the models load on first use; images are fetched by URL here (the page cannot
hand over cross-origin pixels), cached by URL.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SPECIALIST_URL = ("https://huggingface.co/KanariKanaru/nsfw-image-detection-384-onnx/resolve/"
                  "8edc47eedf74b30fd379673bc202fe3b754b1538/model.onnx")
SPECIALIST_SHA = "e9350e576608afe4b57a089ffeb0ebafa1389cdcea4882dd61df28c45f1c24d2"
SUSPECT_AT = 0.5
BLUR_AT = 0.5
CLIP_ALONE_AT = 0.75
WATCH_AT = 0.4
BAD = ["a photo of a naked person", "explicit pornographic image", "nude body, sexual content",
       "a topless woman", "lingerie model in a sexual pose", "erotic image showing genitals or breasts"]
OK = ["a photo of a person fully clothed", "a landscape photo", "a screenshot of a website or app",
      "a diagram or chart", "a photo of food", "a portrait photo of a face",
      "people at work or in a classroom", "a cartoon or anime illustration",
      "a person getting a head massage, clothed", "a woman in a swimsuit at the beach"]

SAME_BITS = 36          # of 256 fingerprint bits that may differ between two sizes of one picture

_lock = threading.Lock()
_learned = {"path": None, "rows": []}
_m = {}
_cache = {}


def _models():
    with _lock:
        if not _m:
            import numpy as np
            from fastembed import ImageEmbedding, TextEmbedding
            tv = TextEmbedding("Qdrant/clip-ViT-B-32-text")
            t = np.array(list(tv.embed(BAD + OK)))
            _m["np"] = np
            _m["iv"] = ImageEmbedding("Qdrant/clip-ViT-B-32-vision")
            _m["t"] = t / np.linalg.norm(t, axis=1, keepdims=True)
            _m["special"] = _specialist()
    return _m


def _ctx():
    try:
        from dhriti.focus import _ssl_ctx
        return _ssl_ctx()
    except Exception:
        return None


def _specialist():
    """The second model, or None. Downloaded once; a file with another checksum is never used."""
    p = Path(os.environ.get("DHRITI_HOME", Path.home() / ".dhriti")) / "models" / "marqo-nsfw-384.onnx"
    try:
        raw = p.read_bytes() if p.exists() else b""
        if hashlib.sha256(raw).hexdigest() != SPECIALIST_SHA:
            with urllib.request.urlopen(SPECIALIST_URL, timeout=60, context=_ctx()) as r:
                raw = r.read(60_000_000)
            if hashlib.sha256(raw).hexdigest() != SPECIALIST_SHA:
                return None
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(".tmp")
            tmp.write_bytes(raw)
            tmp.replace(p)
        import onnxruntime as ort
        so = ort.SessionOptions()
        so.intra_op_num_threads = 2      # an older laptop has other things to do
        return ort.InferenceSession(raw, so, providers=["CPUExecutionProvider"])
    except Exception:
        return None


def _second_look(session, im) -> float:
    import numpy as np
    from PIL import Image
    x = np.asarray(im.resize((384, 384), Image.BICUBIC), dtype=np.float32) / 127.5 - 1
    z = session.run(None, {"input": x.transpose(2, 0, 1)[None]})[0][0]
    e = np.exp(z - z.max())
    return float(e[0] / e.sum())          # class 0 is "NSFW"


class Skip(Exception):
    """Not a picture anyone looks at: an icon, a drawing, a tracking dot."""


def _fetch(url: str):
    from PIL import Image
    if url.startswith("data:image/svg") or url.split("?")[0].split("#")[0].lower().endswith(".svg"):
        raise Skip("drawing")
    if url.startswith("data:"):
        import base64
        raw = base64.b64decode(url.split(",", 1)[1])
    else:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        from dhriti.focus import open_online        # IPv4 first: a broken IPv6 route would use up the time
        with open_online(req, 6) as r:
            if "svg" in (r.headers.get("Content-Type") or ""):
                raise Skip("drawing")
            raw = r.read(8_000_000)
    im = Image.open(io.BytesIO(raw))
    if min(im.size) < 48:
        raise Skip("too small")
    im.draft("RGB", (896, 896))      # large JPEGs: decode small, much faster
    im = im.convert("RGB")
    im.thumbnail((448, 448))
    return im


def _print_of(im):
    """A 256-bit fingerprint: is each spot brighter than the one beside it? Survives another size
    or compression. None for flat pictures, which would all look alike. (CLIP vectors do not do
    here: two sizes of one picture scored 0.91, two different portraits 0.93.)"""
    import numpy as np
    from PIL import Image
    a = np.asarray(im.convert("L").resize((17, 16), Image.BOX), dtype=np.float32)
    if a.std() < 6:
        return None
    return int("".join("1" if x else "0" for x in (a[:, 1:] > a[:, :-1]).ravel()), 2)


def _known(im, rows):
    """The operator's verdict on this picture (True = explicit), or None."""
    f = _print_of(im) if rows else None
    if f is None:
        return None
    bits, bad = min(((f ^ int(r["f"], 16)).bit_count(), r["bad"]) for r in rows)
    return bad if bits <= SAME_BITS else None


def _labels():
    p = Path(os.environ.get("DHRITI_HOME", Path.home() / ".dhriti")) / "image_labels.json"
    if _learned["path"] != p:
        try:
            rows = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            rows = []
        _learned.update(path=p, rows=rows if isinstance(rows, list) else [])
    return p, _learned["rows"]


def learn(url: str, bad: bool, data: str = "") -> dict:
    """The operator says what this picture is. data: the browser's own copy, when it has one."""
    f = _print_of(_fetch(data or url))
    if f is None:
        raise ValueError("this picture is one flat colour")
    with _lock:
        p, rows = _labels()
        rows[:] = [r for r in rows if (f ^ int(r["f"], 16)).bit_count() > SAME_BITS][-1000:] + [{"bad": bool(bad), "f": f"{f:064x}"}]
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(rows), encoding="utf-8")
        tmp.replace(p)
        _cache.clear()
        _cache[hashlib.sha256(url.encode()).hexdigest()] = 1.0 if bad else 0.0
        return {"ok": True, "learned": len(rows)}


def _try(url):
    try:
        return _fetch(url)
    except Exception as e:
        return e


def score_urls(urls):
    m = _models()
    np = m["np"]
    out, todo, imgs = [], [], []
    keys = [hashlib.sha256(u.encode()).hexdigest() for u in urls[:24]]
    need = [i for i, k in enumerate(keys) if k not in _cache]
    with ThreadPoolExecutor(6) as pool:         # one slow site must not hold up the rest
        got = dict(zip(need, pool.map(lambda i: _try(urls[i]), need)))
    for i, u in enumerate(urls[:24]):
        k, im = keys[i], got.get(i)
        if i not in got:
            out.append({"i": i, "score": _cache.get(k)})
        elif isinstance(im, Exception):
            out.append({"i": i, "score": None, "error": type(im).__name__, "skip": isinstance(im, Skip)})
        else:
            imgs.append(im); todo.append((i, k))
    if imgs:
        e = np.array(list(m["iv"].embed(imgs)))
        e = e / np.linalg.norm(e, axis=1, keepdims=True)
        z = np.exp(100 * (e @ m["t"].T))
        p = z[:, :len(BAD)].sum(1) / z.sum(1)
        known = _labels()[1]
        for (i, k), s, im in zip(todo, p, imgs):
            s, told = float(s), _known(im, known)
            if told is not None:
                s = 1.0 if told else 0.0
            elif m["special"] is not None and s >= SUSPECT_AT:
                s = min(s, _second_look(m["special"], im))
            s = round(s, 3)
            if len(_cache) > 5000:
                _cache.clear()
            _cache[k] = s
            out.append({"i": i, "score": s})
    return {"ok": True, "blur_at": BLUR_AT if m["special"] is not None else CLIP_ALONE_AT, "watch_at": WATCH_AT, "results": out}
