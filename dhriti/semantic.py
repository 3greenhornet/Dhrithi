"""Daemon-side access to the classifier sidecar's embeddings.

Stdlib only. The model runs in the sidecar process; the daemon sends
text over loopback and gets vectors back. Callers must treat
SidecarUnavailable as "no signal" and degrade, never as a verdict.
"""
from __future__ import annotations

import array
import json
import math
import os
import urllib.request
from pathlib import Path
from typing import List, Optional


class SidecarUnavailable(Exception):
    pass


class SidecarClient:
    def __init__(self, home: Path, port: Optional[int] = None, timeout: float = 60.0):
        self.home = Path(home)
        self.port = int(port or os.environ.get("DHRITI_SIDECAR_PORT", 8765))
        self.timeout = timeout

    def _token(self) -> str:
        try:
            return (self.home / "bridge_token").read_text(encoding="utf-8").strip()
        except OSError as e:
            raise SidecarUnavailable(f"no token: {e}")

    def embed(self, texts: List[str], kind: str = "plain") -> List[List[float]]:
        if not texts:
            return []
        from .works import did
        out: List[List[float]] = []
        for i in range(0, len(texts), 256):
            body = json.dumps({"texts": texts[i:i + 256], "kind": kind}).encode("utf-8")
            req = urllib.request.Request(
                f"http://127.0.0.1:{self.port}/embed", data=body, method="POST",
                headers={"Content-Type": "application/json", "X-Dhriti-Token": self._token()})
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    d = json.loads(r.read())
            except Exception as e:
                did(self.home, "model", failed="the model on this laptop did not answer")
                raise SidecarUnavailable(f"sidecar not reachable on {self.port}: {e}")
            if not d.get("production"):
                raise SidecarUnavailable("sidecar has no real embedding model (dev hashing fallback)")
            self.backend = d.get("backend")
            out.extend(d["vectors"])
        did(self.home, "model", "texts compared", len(texts), quiet=True)
        return out


# --------------------------------------------------------------- vectors
def normalize(v: List[float]) -> List[float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def to_blob(v: List[float]) -> bytes:
    return array.array("f", normalize(v)).tobytes()


def from_blob(b: bytes) -> array.array:
    a = array.array("f")
    a.frombytes(b)
    return a


def dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


class Matrix:
    """Normalized row vectors with fast top-k (numpy when available)."""

    def __init__(self, ids: List[str], rows: List):
        self.ids = ids
        self._np = None
        try:
            import numpy as np  # optional
            self._np = np
            self.m = np.array([list(r) for r in rows], dtype="float32") if rows else np.zeros((0, 1), "float32")
        except Exception:
            self.m = rows

    def __len__(self):
        return len(self.ids)

    def scores(self, q: List[float]) -> List[float]:
        q = normalize(q)
        if self._np is not None:
            if not len(self.ids):
                return []
            return (self.m @ self._np.array(q, dtype="float32")).tolist()
        return [dot(r, q) for r in self.m]

    def topk(self, q: List[float], k: int = 20, allow=None):
        s = self.scores(q)
        idx = [i for i in range(len(s)) if allow is None or self.ids[i] in allow]
        idx.sort(key=lambda i: -s[i])
        return [(self.ids[i], s[i]) for i in idx[:k]]
