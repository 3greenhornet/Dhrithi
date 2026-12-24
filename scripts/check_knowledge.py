#!/usr/bin/env python3
"""Can it see a link that only knowledge of the world gives? A film, then the car that is in it.

Twice thirty made-up pairs without a word in common. Each second one is asked twice: with its cause among six earlier
steps, and with six that have nothing to do with it (then the right answer is "new").

    python scripts/check_knowledge.py [--more]                        meaning alone, the observer, and with its encyclopedia
    python scripts/check_knowledge.py --embed MODEL --cache DIR       another embedding model of fastembed
    python scripts/check_knowledge.py --rerank MODEL --cache DIR      a reranker of fastembed

"Best cut-off" is chosen on these same pairs, so it flatters that method. First result: docs/PLAN.md.
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dhriti.links import Links  # noqa: E402
from dhriti.semantic import SidecarClient, dot, normalize  # noqa: E402

PAIRS = (
    ("james bond movies in order", "aston martin db5 history"),
    ("titanic movie ending", "iceberg north atlantic map"),
    ("breaking bad season 5", "albuquerque weather in april"),
    ("sherlock holmes books", "baker street london"),
    ("oppenheimer trailer", "los alamos new mexico"),
    ("frank lloyd wright", "fallingwater house tour"),
    ("chernobyl series", "pripyat ghost town"),
    ("harry potter filming", "alnwick castle tickets"),
    ("mahatma gandhi biography", "salt march dandi"),
    ("vincent van gogh letters", "arles france"),
    ("taj mahal architecture", "shah jahan and mumtaz"),
    ("interstellar explained", "kip thorne black holes"),
    ("the beatles abbey road", "liverpool cavern club"),
    ("spirited away", "studio ghibli museum mitaka"),
    ("steve jobs stanford speech", "macintosh 1984 commercial"),
    ("formula one monaco", "ayrton senna documentary"),
    ("jurassic park", "velociraptor real size"),
    ("top gun maverick", "f 18 super hornet cockpit"),
    ("sourdough starter smells", "lactobacillus"),
    ("backyard beehive", "varroa mite treatment"),
    ("coffee gives me headaches", "adenosine receptors"),
    ("snoring at night", "cpap machine price"),
    ("spring boot rest api", "postman collection"),
    ("sql joins explained", "leetcode 175 combine two tables"),
    ("mumbai local trains", "dabbawala delivery system"),
    ("bahubali war scene", "ramoji film city tour"),
    ("rrr naatu naatu", "mariinskyi palace kyiv"),
    ("sachin tendulkar retirement", "wankhede stadium"),
    ("chandrayaan landing", "vikram sarabhai"),
    ("biryani recipe", "dum pukht cooking"),
)
# Written after the numbers in dhriti/knowledge.py were set on the thirty above. Looked at once: change nothing for their sake.
MORE = (
    ("the martian book", "how potatoes grow in sand"),
    ("eiffel tower height", "gustave eiffel other works"),
    ("braveheart", "william wallace monument stirling"),
    ("amelie film", "montmartre cafe"),
    ("gladiator 2000", "colosseum underground tour"),
    ("lagaan", "british raj land tax"),
    ("dangal", "phogat sisters wrestling"),
    ("ms dhoni untold story", "kharagpur railway station"),
    ("peaky blinders", "birmingham canal history"),
    ("game of thrones locations", "dubrovnik old town"),
    ("lord of the rings", "matamata hobbiton"),
    ("rosetta stone", "british museum opening hours"),
    ("newton laws of motion", "woolsthorpe manor apple tree"),
    ("marie curie", "pitchblende"),
    ("alan turing", "bletchley park"),
    ("apollo 11", "saturn v engine f1"),
    ("the social network", "winklevoss twins rowing"),
    ("queen bohemian rhapsody", "freddie mercury zanzibar"),
    ("bob marley", "trench town kingston"),
    ("tomato plants yellow leaves", "magnesium deficiency epsom salt"),
    ("puppy scratching ears", "ear mites"),
    ("knee pain running", "patellar tendon strap"),
    ("cannot sleep", "melatonin dosage"),
    ("home espresso", "burr grinder"),
    ("learn docker", "kubernetes minikube"),
    ("react tutorial", "vite config"),
    ("pandas dataframe", "jupyter notebook shortcuts"),
    ("rajinikanth movies", "shivaji rao gaekwad bus conductor"),
    ("idli batter", "wet grinder price"),
    ("kerala trip", "alleppey houseboat"),
)
A, B, N = [a for a, _ in PAIRS], [b for _, b in PAIRS], len(PAIRS)


def pick(pairs) -> None:
    global A, B, N
    A, B, N = [a for a, _ in pairs], [b for _, b in pairs], len(pairs)


def cases() -> list:
    """(earlier ones, which second one, its cause or None)"""
    r, out = random.Random(7), []
    for i in range(N):
        o = r.sample([j for j in range(N) if j != i], 6)
        with_it = o[:5] + [i]
        r.shuffle(with_it)
        out += [(with_it, i, i), (o, i, None)]
    return out


def show(name: str, said: list, cs: list) -> None:
    there = [(g, c[2]) for g, c in zip(said, cs) if c[2] is not None]
    print(f"{name:32} found {sum(g == t for g, t in there)}/{N}, a wrong cause {sum(g not in (None, t) for g, t in there)}, "
          f"invents one where there is none {sum(g is not None for g, c in zip(said, cs) if c[2] is None)}/{N}")


def by_score(name: str, m: list, cs: list) -> None:
    order = [sorted(c[0], key=lambda j: -m[c[1]][j]) for c in cs]
    top = [o for o, c in zip(order, cs) if c[2] is not None]
    print(f"{name:32} the cause is ranked first {sum(o[0] == i for i, o in enumerate(top))}/{N}, among the first three {sum(i in o[:3] for i, o in enumerate(top))}/{N}")
    cut = lambda t: [o[0] if m[c[1]][o[0]] >= t else None for o, c in zip(order, cs)]
    show("  with its best cut-off", max((cut(m[c[1]][j]) for c in cs for j in c[0]), key=lambda s: sum(g == c[2] for g, c in zip(s, cs))), cs)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--embed", default="")
    ap.add_argument("--rerank", default="")
    ap.add_argument("--cache", default=None)
    ap.add_argument("--home", default=str(Path.home() / ".dhriti"))
    ap.add_argument("--more", action="store_true", help="the second thirty")
    ap.add_argument("--know", default="", help="folder with knowledge.sqlite3, if not the home")
    a = ap.parse_args()
    if a.more:
        pick(MORE)
    cs = cases()
    if a.rerank:
        from fastembed.rerank.cross_encoder import TextCrossEncoder
        k = TextCrossEncoder(a.rerank, cache_dir=a.cache, threads=3)
        return by_score(a.rerank.split("/")[-1], [list(k.rerank(b, A)) for b in B], cs)
    if a.embed:
        from fastembed import TextEmbedding
        v = [normalize([float(x) for x in e]) for e in TextEmbedding(a.embed, cache_dir=a.cache, threads=3).embed(A + B)]
    else:
        v = [normalize(e) for e in SidecarClient(Path(a.home), timeout=90).embed(A + B)]
    by_score(a.embed.split("/")[-1] or "meaning alone", [[dot(v[N + i], v[j]) for j in range(N)] for i in range(N)], cs)
    if a.embed:
        return
    from dhriti.knowledge import load
    step = lambda sid, n, text, vec: {"id": sid, "at": 1_800_000_000.0 + n * 180, "kind": "search", "surface": "Google", "text": text, "vec": vec, "private": False}
    for name, know in (("the observer alone", None), ("with the encyclopedia", load(a.know or a.home))):
        said = []
        for early, i, _ in cs:
            k = Links(know=know)
            for n, j in enumerate(early):
                k.read(step(str(j), n, A[j], v[j]))
            got = k.read(step("new", len(early), B[i], v[N + i]))["parent"]
            said.append(int(got) if got else None)
        if know or name.endswith("alone"):
            show(name, said, cs)


if __name__ == "__main__":
    main()
