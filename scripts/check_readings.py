#!/usr/bin/env python3
"""The exam of the living hypothesis: does the reading of a line help to foretell its next step?

IDEAS.md 7.2: take the real next step and nine from other people; with the readings, is the real one picked
more often than without? If it is not, the readings are decoration and stay out of the pill
(docs/FROM_ICE_AND_HARI.md, section 2). The engine under test is the real one (links.py, readings.py).

Invented people only, so that it runs anywhere without a model, a key or anybody's record: meanings are
made by hand, one direction per subject, and the sentences are given, not asked. Nothing goes online. When
the readings win here, the same exam is to be run on held-back real days before anything is shown.

    python scripts/check_readings.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dhriti import observer as ob  # noqa: E402
from dhriti.links import Links  # noqa: E402
from dhriti.readings import Readings, fit  # noqa: E402
from dhriti.semantic import normalize  # noqa: E402

SUBJECTS = {
    "roman": "roman roads aqueduct legion empire mosaic colosseum hadrian villa",
    "build": "build construct make assemble crane diy jig model",
    "buy": "price cost buy order cheap delivery replica",
    "learn": "explain tutorial understand course basics students",
    "bees": "bee hive honey apiary swarm keeper suit frames",
    "trains": "train railway locomotive steam station sleeper baseboard",
    "kitchen": "kitchen floor tile counter sink cabinet handle",
    "health": "sleep diet stretch vitamins energy",
}
KS = (0.1, 0.2, 0.3, 0.5, 1.0)          # how much a reading may weigh beside the link weighing, tried in turn


def vec(text: str) -> list:
    """A made-up meaning: one direction for each subject, and nothing else to go by."""
    t = text.lower()
    return normalize([1.0 + 6.0 * sum(w in t for w in ws.split()) for ws in SUBJECTS.values()])


def line(birth, readings, lead, nxt, turns, topic):
    """One invented line: the two steps a sentence rests on, its rival readings, which one the evening
    spoke for, what followed, and which of those followed no reading at all (a turn)."""
    return {"topic": topic, "birth": birth, "readings": readings, "lead": lead, "next": nxt, "turns": turns}


PEOPLE = [
    ("the restorer", [
        line(["roman roads layers", "roman concrete mix"],
             ["how the romans built roads", "buying roman mosaic replicas"],
             ["mosaic replica order", "colosseum statue price"],
             ["mosaic tile price", "cheap mosaic delivery", "roman villa visit tickets"], {2}, "roman"),
        line(["bee hive winter care", "honey from the apiary"],
             ["buying beekeeping gear", "learning beekeeping basics"],
             ["hive tool cost", "cheap frames order"],
             ["bee suit price", "delivery cost for honey jars", "swarm season stories"], {2}, "bees"),
        line(["steam locomotive history", "train station architecture"], [], [], [], set(), "trains"),
        line(["kitchen floor tile damp", "counter height standards"], [], [], [], set(), "kitchen"),
    ]),
    ("the teacher", [
        line(["roman empire for students", "explain roman numerals"],
             ["explaining rome to a class", "building a roman model diorama"],
             ["students lesson on the empire", "students quiz on the legions"],
             ["how to explain the colosseum", "course on empire basics", "understand the legion timeline"], set(), "roman"),
        line(["sleep better without screens", "stretching for desk work"],
             ["learning to sleep well", "buying vitamins"],
             ["deep sleep course notes", "explain sleep cycles"],
             ["understand sleep stages basics", "tutorial on morning energy", "diet basics for students"], set(), "health"),
        line(["kitchen floor tile seal", "cabinet door hinges"], [], [], [], set(), "kitchen"),
        line(["railway sleeper garden bed", "steam shed plans"], [], [], [], set(), "trains"),
    ]),
    ("the maker", [
        line(["diy kitchen cabinet refit", "assemble flatpack counter"],
             ["building a kitchen by hand", "buying a new kitchen"],
             ["construct the sink frame", "make a cabinet jig"],
             ["build the counter model", "assemble door handles diy", "kitchen paint colours"], {2}, "kitchen"),
        line(["garden railway plans", "steam engine kit build"],
             ["building a garden railway", "learning railway history"],
             ["construct baseboard frame", "assemble the steam model"],
             ["make a crane for the shed", "train times to work"], {1}, "trains"),
        line(["hadrian wall walk route", "roman villa floor plan"], [], [], [], set(), "roman"),
        line(["sleep and desk energy", "stretch for the morning"], [], [], [], set(), "health"),
    ]),
    ("the shopper", [
        line(["bee hive price compare", "cheap apiary kit order"],
             ["buying beekeeping gear", "learning beekeeping basics"],
             ["bee suit cost", "order honey jars cheap"],
             ["frames delivery price", "cheap swarm lure order"], set(), "bees"),
        line(["explain sql joins simply", "understand index basics"],
             ["learning sql for an exam", "buying a sql course"],
             ["sql quiz for students", "tutorial on queries"],
             ["course on window functions", "database normalization history"], {1}, "learn"),
        line(["roman mosaics in museums", "aqueduct photos"], [], [], [], set(), "roman"),
        line(["train times to work", "steam gala tickets"], [], [], [], set(), "trains"),
    ]),
    ("the commuter", [
        line(["train times to the city", "railway season ticket price"],
             ["buying a railway season ticket", "learning the railway network"],
             ["monthly pass cost", "cheap off peak order"],
             ["season pass price", "railcard order cheap", "train seat reservation cost"], set(), "trains"),
        line(["stretch for the morning run", "energy for the commute"],
             ["learning to run with energy", "buying vitamins for runners"],
             ["stretch form tutorial", "understand energy basics"],
             ["explain sleep for recovery", "course on diet basics", "understand energy for the commute"], set(), "health"),
        line(["roman wall map", "legion marching routes"], [], [], [], set(), "roman"),
        line(["kitchen splashback ideas", "sink tap choices"], [], [], [], set(), "kitchen"),
    ]),
    ("the student", [
        line(["understand recursion basics", "explain dynamic programming"],
             ["learning algorithms for an exam", "buying an algorithms book"],
             ["students practice questions", "course on big o basics"],
             ["tutorial on graph search", "understand complexity basics", "explain dp patterns to students"], set(), "learn"),
        line(["bee hive for the garden", "honey from the apiary"],
             ["learning beekeeping basics", "buying beekeeping gear"],
             ["understand swarm behavior", "explain the keeper year course"],
             ["tutorial on hive inspection", "course on winter care basics", "order a bee suit cheap"], set(), "bees"),
        line(["steam engine photos", "station clock history"], [], [], [], set(), "trains"),
        line(["kitchen for the flat", "counter space ideas"], [], [], [], set(), "kitchen"),
    ]),
    ("the cook", [
        line(["kitchen knife set price", "cheap blender order"],
             ["buying kitchen tools", "learning kitchen basics"],
             ["delivery cost for pans", "order a peeler cheap"],
             ["kitchen scale price", "cheap whisk delivery", "kitchen light bulbs"], {2}, "kitchen"),
        line(["diet for energy", "sleep before a long shift"],
             ["learning to eat well", "buying vitamins"],
             ["understand macros basics", "explain meal prep course"],
             ["tutorial on batch cooking", "course on portion basics", "diet plan for students"], set(), "health"),
        line(["roman recipes apicius", "empire dinner menu"], [], [], [], set(), "roman"),
        line(["railway dining cars", "steam gala food"], [], [], [], set(), "trains"),
    ]),
    ("the collector", [
        line(["roman coin replica price", "cheap denarius order"],
             ["buying roman coins", "learning roman coinage"],
             ["replica legion coin cost", "order a coin display cheap"],
             ["silver denarius price", "replica aureus order", "colosseum medallion cost"], set(), "roman"),
        line(["garden railway for the loft", "steam engine kit build"],
             ["building a garden railway", "learning railway history"],
             ["railway history tutorial", "understand steam eras"],
             ["make a baseboard crane", "build the loco chassis", "steam gala day trips"], {2}, "trains"),
        line(["bee hive price uk", "apiary starter kit"], [], [], [], set(), "bees"),
        line(["kitchen shelf for jars", "counter display case"], [], [], [], set(), "kitchen"),
    ]),
]


def steps_of(person) -> list:
    """Every step of a person's evening, oldest first, the lines one after another."""
    out, t = [], 18000.0
    for i, ln in enumerate(person[1]):
        for n, text in enumerate([*ln["birth"], *ln["lead"], *ln["next"]]):
            out.append({"id": f"p{i}-{n}", "at": t, "kind": "search", "surface": "Google", "text": text,
                        "vec": vec(text), "n": n, "ln": (i, ln)})
            t += 600
        t += 7200
    return out


def rank(m: dict, line_id: str, cs: list, readings: list, k: float) -> str:
    """Which candidate continues the line: its share of the link weighing, plus what the readings say."""
    best, best_score = "", -1.0
    for c in cs:
        got = m["links"].shares(m["links"].prepare({**c, "private": False, "saw": ()}))
        score = sum(p for p, cand, _ in got if cand and cand.get("line") == line_id)
        if readings and k:
            w = sum(max(0.0, r["sure"]) for r in readings)
            score += k * (sum(fit(c, r, m["links"]) * max(0.0, r["sure"]) for r in readings) / w) if w else 0.0
        if score > best_score:
            best, best_score = c["id"], score
    return best


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    moments = base_hits = turns = 0
    hits = {k: 0 for k in KS}
    lead_right = []
    every = {(p[0], s["id"]): s for p in PEOPLE for s in steps_of(p)}          # for distractors, across people
    for person in PEOPLE:
        d = tempfile.TemporaryDirectory()
        o = ob.Observer(d.name)
        ob._mind.pop(str(o.path), None)
        m, born, ss = o.mind(), set(), steps_of(person)
        for at_n, s in enumerate(ss):
            i, ln = s["ln"]
            if ln["readings"] and s["n"] == len(ln["birth"]):                  # the sentence arrives, once per line
                Readings(o).taken(f"p{i}-0", [(t, "groq") for t in ln["readings"]],
                                  vec={t: vec(t) for t in ln["readings"]})
            if ln["next"] and s["n"] >= len(ln["birth"]) + len(ln["lead"]):
                turn = (s["n"] - len(ln["birth"]) - len(ln["lead"])) in ln["turns"]
                others = [x for pk, x in every.items() if pk[0] != person[0] and x["text"] != s["text"]]
                same = [x for x in others if x["ln"][1]["topic"] == ln["topic"]][:3]      # same subject, another aim
                cs = [s, *same, *[x for x in others if x not in same]][:10]
                cs = cs[at_n % 10:] + cs[:at_n % 10]                                        # where the real one stands varies
                line_id = o.run("SELECT line FROM step WHERE id=?", (f"p{i}-{s['n'] - 1}",))[0]["line"]
                readings = [r for r in Readings(o).of(line_id) if r["fell"] is None]
                if readings:
                    moments += 1
                    turns += turn
                    base_hits += rank(m, line_id, cs, readings, 0.0) == s["id"]
                    for k in KS:
                        hits[k] += rank(m, line_id, cs, readings, k) == s["id"]
                    lead = readings[0]
                    lead_right.append((not turn) and fit(s, lead, m["links"]) >= (fit(s, readings[1], m["links"]) if len(readings) > 1 else 0))
            o._read(m, {"private": False, "says": "", "url": "", "saw": [], "led": "", **s})
        d.cleanup()
    print(f"{moments} moments: the real next step among nine from other people ({turns} of them turns, where no reading pointed)")
    print(f"  without the readings: {base_hits} of {moments}")
    for k in KS:
        print(f"  with them, weight {k}: {hits[k]} of {moments}")
    print(f"  the leading reading fit the real step on {sum(lead_right)} of the moments that were not turns")
    print("Whether the readings earn their place: the best weight has to beat the number without them, and then")
    print("the same exam has to be run on held-back real days before anything is shown (FROM_ICE_AND_HARI.md, 5).")


if __name__ == "__main__":
    main()
