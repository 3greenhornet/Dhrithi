"""How well are AI chats read? Runs dhriti/chats.py over tests/chat_samples.py, exchange by exchange as in real use.

python scripts/check_chats.py [dev|hold|long] [--laptop] [--second]
Answers are remembered in <temp>/dhriti_check_chats.json: a free key has 100 requests a day, shared with daily use.
   needs the sidecar; without --laptop also a Groq key.
"""
import hashlib, itertools, json, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from chat_samples import DEV, HOLD
from dhriti.chats import Chats
from dhriti.focus import DEFAULT_ENV_FILE
from dhriti.semantic import SidecarClient
from dhriti.trail_links import MODEL, SECOND, Busy, ask_whole

live = Path.home() / ".dhriti"
part = next((a for a in sys.argv[1:] if not a.startswith("-")), "dev")
LONG = {"long": [(c[0] + l, q, a) for c in ("trip", "java", "health") for l, q, a in DEV[c]] + [("ta", "coming back to vietnam, is the ha long cruise worth the money", "Yes for one night; choose a mid-range boat and avoid the cheapest."),
        ("ja", "and in java when do i use an interface instead of a class", "Use an interface for a contract several classes share.")]}
S = {"dev": DEV, "hold": HOLD, "long": LONG}[part]
env = json.loads((live / "focus.json").read_text(encoding="utf-8")).get("llm", {}).get("env_file", DEFAULT_ENV_FILE)
T, whole, waited = [0, 0, 0], 0, 0


model = SECOND if "--second" in sys.argv else MODEL
CACHE = Path(tempfile.gettempdir()) / "dhriti_check_chats.json"
known = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}


def ask(p):
    global waited
    k = hashlib.sha256((model + p).encode()).hexdigest()
    while k not in known:
        try:
            known[k] = ask_whole(env, p, 25, model)
            CACHE.write_text(json.dumps(known), encoding="utf-8")
        except Busy as b:
            if b.wait > 60:
                sys.exit(f"Groq's day is used up for {model}: again in {b.wait / 60:.0f} min")
            waited += b.wait
            time.sleep(b.wait + 0.3)
    return known[k]


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    for name, U in S.items():
        c = Chats(d, SidecarClient(live, timeout=40))
        for i, (_, q, a) in enumerate(U):
            conv = c.add(f"{name}{i}", name, "test", q)
            c.here(conv)
            if "--laptop" not in sys.argv and (i == len(U) - 1 or (part == "long" and i in (9, 17, 23))):
                c.read(conv, ask)
            c.answer(f"{name}{i}", a)
            if "--laptop" in sys.argv:
                c.here(conv)
        v = c.view(conv)
        g, w = [u["line"] for u in v["units"]], [u[0] for u in U]
        tp = fp = fn = 0
        for i, j in itertools.combinations(range(len(g)), 2):
            a, b = g[i] == g[j], w[i] == w[j]
            tp, fp, fn = tp + (a and b), fp + (a and not b), fn + (b and not a)
        T = [x + y for x, y in zip(T, (tp, fp, fn))]
        whole += not (fp or fn)
        print(("ok  " if not (fp or fn) else "    ") + f"{name:10}", g, "" if not (fp or fn) else w, [l["name"] for l in v["lines"]])
        if "-v" in sys.argv:
            for l in v["lines"]: print("       ", l["name"], "|", l["aim"], "|", l["changed"])
            print("       ", [(u["n"], u["about"], u["why"], u["score"]) for u in v["units"]])
print(f"{part}: put together rightly {T[0] / (T[0] + T[1]):.2f}, kept together {T[0] / (T[0] + T[2]):.2f}, whole chats {whole} of {len(S)}; waited {waited:.0f} s for Groq")
