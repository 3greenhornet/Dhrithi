The replay lab's gold-standard set: user-confirmed verdicts about what belongs
together, replayed after every classifier or prompt change (`scripts/replay_lab.py`).

Each file is one scenario, in plain JSON:

- `engines` — which minds it exercises: `my_day` (the learning line, offline),
  `pieces` (the resolver, with a recorded answer), `stories` (the detective's
  collector and validator, with a recorded answer), `git` (commit evidence),
  `case_file` (the persistent story: one home across several days, checking
  that each day's answer is appended, the file rides into the next question,
  and contradictions are named).
- `resolver` (stories scenarios) — the resolver's own word, as observer.sqlite3
  holds it: the pieces that exist and where the day's items were placed. What
  it places is not asked again; only what it left waiting may be ruled out.
- `gold` — the laws. If any of these breaks, the lab fails loudly. These are
  verdicts the person confirmed: what belongs together, what must stay apart,
  what must never be named, what stands after their own correction.
- `hope` — what is aimed for but not yet true. Measured and reported, never
  silently passed: an honest gap is a number here, not a shrug.
- `model_answer` / `asks` — the recorded model answers the replay feeds to the
  engines that need one. `--record` (run by the operator, consent switch on)
  asks the live model again and stores the fresh answer in `recordings/`, so a
  prompt change can be diffed and the laws re-checked against the real answer.

Times are minutes after the day's noon, unless a scenario says otherwise.
Add a scenario by writing a file; the lab and the test pick it up by themselves.
