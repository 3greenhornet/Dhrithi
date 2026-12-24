#!/usr/bin/env python3
"""Make <home>/knowledge.sqlite3 out of the Simple English Wikipedia (dhriti/knowledge.py). About four minutes, once.

    pip install pyarrow
    curl -L -o simple.parquet https://huggingface.co/datasets/wikimedia/wikipedia/resolve/main/20231101.simple/train-00000-of-00001.parquet
    python scripts/build_knowledge.py simple.parquet [--home DIR]

The texts are by the authors of Wikipedia, CC BY-SA 4.0. The file holds an index of words and the titles, not the texts.
"""
from __future__ import annotations

import argparse
import os
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dhriti.knowledge import FILE, key  # noqa: E402

KEEP = 12000            # of a long article its beginning


def make(rows, path) -> int:
    """rows: (title, text). Written beside it first, so that a half-made file is never used."""
    path = Path(path)
    tmp = path.with_suffix(".making")
    tmp.unlink(missing_ok=True)
    c = sqlite3.connect(tmp)
    for s in ("PRAGMA journal_mode=OFF", "PRAGMA synchronous=OFF", "CREATE TABLE art (id INTEGER PRIMARY KEY, title TEXT)", "CREATE TABLE name (key TEXT, id INTEGER)",
              "CREATE VIRTUAL TABLE f USING fts5(title, body, content='', tokenize='porter unicode61 remove_diacritics 2')"):
        c.execute(s)
    n, low, high = 0, Counter(), Counter()
    for title, text in rows:
        n += 1
        for w in set(re.findall(r"(?<=[a-z,] )[A-Za-z]{3,}", text[:KEEP])):          # inside a sentence: there only names have a capital
            (low if w.islower() else high)[w.lower()] += 1
        c.execute("INSERT INTO art VALUES (?,?)", (n, title))
        c.execute("INSERT INTO f (rowid, title, body) VALUES (?,?,?)", (n, title, text[:KEEP]))
        c.executemany("INSERT INTO name VALUES (?,?)", [(k, n) for k in {key(title), key(title.split(" (")[0])} if k])      # "Interstellar (movie)" is called Interstellar
    c.execute("CREATE INDEX name_key ON name (key)")
    c.execute("CREATE TABLE plain (word TEXT PRIMARY KEY) WITHOUT ROWID")
    c.executemany("INSERT INTO plain SELECT ? WHERE EXISTS (SELECT 1 FROM name WHERE key=?)", [(w, w) for w, k in low.items() if k > high[w]])
    c.commit()
    c.close()
    os.replace(tmp, path)
    return n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("parquet")
    ap.add_argument("--home", default=os.environ.get("DHRITI_HOME") or str(Path.home() / ".dhriti"))
    a = ap.parse_args()
    import pyarrow.parquet as pq
    rows = ((t, x) for b in pq.ParquetFile(a.parquet).iter_batches(2000, columns=["title", "text"]) for t, x in zip(b["title"].to_pylist(), b["text"].to_pylist()))
    print(make(rows, Path(a.home) / FILE), "articles")


if __name__ == "__main__":
    main()
