"""Image axis: zero-shot CLIP (fastembed, Qdrant/clip-ViT-B-32) explicit-image check.

Each image is compared with short "explicit" and "ordinary" descriptions; the
softmax share of the explicit ones is the score (0..1). Evaluated on ordinary
photos, landscapes and screenshots: they scored 0.006-0.40, so BLUR_AT is set
well above that. Lazy: the models load on first use; images are fetched by
URL here (the page cannot hand over cross-origin pixels), cached by URL.
"""
from __future__ import annotations

import hashlib
import io
import threading
import urllib.request

BLUR_AT = 0.75
WATCH_AT = 0.5
BAD = ["a photo of a naked person", "explicit pornographic image", "nude body, sexual content",
       "a topless woman", "lingerie model in a sexual pose", "erotic image showing genitals or breasts"]
OK = ["a photo of a person fully clothed", "a landscape photo", "a screenshot of a website or app",
      "a diagram or chart", "a photo of food", "a portrait photo of a face",
      "people at work or in a classroom", "a cartoon or anime illustration",
      "a person getting a head massage, clothed", "a woman in a swimsuit at the beach"]

_lock = threading.Lock()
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
    return _m


def _fetch(url: str):
    from PIL import Image
    if url.startswith("data:"):
        import base64
        raw = base64.b64decode(url.split(",", 1)[1])
    else:
        try:
            from dhriti.focus import _ssl_ctx
            ctx = _ssl_ctx()
        except Exception:
            ctx = None
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=6, context=ctx) as r:
            raw = r.read(4_000_000)
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    if min(im.size) < 48:
        raise ValueError("too small")
    im.thumbnail((448, 448))
    return im


def score_urls(urls):
    m = _models()
    np = m["np"]
    out, todo, imgs = [], [], []
    for i, u in enumerate(urls[:24]):
        k = hashlib.sha256(u.encode()).hexdigest()
        if k in _cache:
            out.append({"i": i, "score": _cache[k]})
            continue
        try:
            imgs.append(_fetch(u)); todo.append((i, k))
        except Exception as e:
            out.append({"i": i, "score": None, "error": type(e).__name__})
    if imgs:
        e = np.array(list(m["iv"].embed(imgs)))
        e = e / np.linalg.norm(e, axis=1, keepdims=True)
        z = np.exp(100 * (e @ m["t"].T))
        p = z[:, :len(BAD)].sum(1) / z.sum(1)
        for (i, k), s in zip(todo, p):
            s = round(float(s), 3)
            if len(_cache) > 5000:
                _cache.clear()
            _cache[k] = s
            out.append({"i": i, "score": s})
    return {"ok": True, "blur_at": BLUR_AT, "watch_at": WATCH_AT, "results": out}
