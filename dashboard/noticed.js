/* noticed.js: the observer's notebook (dhriti/observer.py): the day as threads, what comes back, what carries on. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const mk = (tag, props, ...kids) => { const { aria = {}, ...p } = props || {}, e = Object.assign(document.createElement(tag), p); for (const k in aria) e.setAttribute("aria-" + k, aria[k]); e.append(...kids.filter(Boolean)); return e; };
  const sv = (tag, at, title) => { const e = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const k in at) e.setAttribute(k, at[k]); if (title) { const t = document.createElementNS("http://www.w3.org/2000/svg", "title"); t.textContent = title; e.append(t); } return e; };
  const api = async (path, body) => {
    const r = await fetch("/api/observer/" + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || "Dhriti did not answer (" + r.status + ")");
    return j;
  };
  const fail = (e) => { $("msg").textContent = e.name === "TypeError" ? "Dhriti's background program is not running." : e.message; };
  const time = (t) => new Date(t * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false });
  const many = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;
  const OWN = (s) => s.kind === "search" || s.kind === "ask";
  const HOW = { again: "the same words again", question: "a question about it", seen: "the words stood there", found: "found there", offered: "opened from there", name: "the same words", subject: "the same subject", next: "right after it", chat: "said in the same chat", known: "known to belong together", later: "found its place later" };
  const WAY = { name: "A name or a word", question: "A question about it", seen: "Words that stood on a page", found: "A search result", offered: "Something a page showed", subject: "The same subject", next: "Simply the next thing", chat: "The same AI chat", known: "Known to belong together", later: "Explained by a later step", again: "The same words elsewhere" };
  const STAGE = { deepening: "you go further in", shelf: "you go back to it", followed: "followed", asleep: "quiet for longer than usual", "awake again": "back after a long pause", everyday: "a tool of every day" };
  const quote = (t, n = 60) => `"${t.length > n ? t.slice(0, n - 1).trim() + "…" : t}"`;
  const label = (s) => (s.hidden ? "(not shown: a word of your list)" : s.text);
  let d = null, day = /^\d{4}-\d\d-\d\d$/.test(location.hash.slice(1)) ? location.hash.slice(1) : "", priv = false, last = "", edit = "";
  async function load(quiet) {
    try {
      const n = await api("view", { day, private: priv }), s = JSON.stringify(n);
      $("msg").textContent = "";
      if (quiet && (s === last || edit)) return;
      d = n; last = s; draw();
    } catch (e) { fail(e); }
  }
  const via = (s) => (!s.parent ? "" : s.bridge === "known" && s.words.length > 1 ? `known: "${s.words[0]}" stands in the article ${s.words[1]}` : `${HOW[s.bridge] || "came"}${s.words.length && /name|question/.test(s.bridge) && !s.hidden ? ": " + s.words.join(", ") : ""}`);
  function goTo(id) { const e = document.getElementById("s-" + id); if (!e) return; document.querySelectorAll(".hit").forEach((x) => x.classList.remove("hit")); e.classList.add("hit"); e.scrollIntoView({ block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" }); }
  function map(all) {
    const gap = 26, row = 30, top = 20, left = 24, place = new Map(), ends = [], lane = new Map();
    const nth = new Map(all.map((s, i) => [s.id, i])), lines = d.lines.map((l) => l.steps.map((s) => nth.get(s.id)).filter((i) => i !== undefined)).filter((l) => l.length).sort((a, b) => a[0] - b[0]);
    for (const l of lines) { let k = ends.findIndex((e) => e < l[0] - 1); if (k < 0) k = ends.length; ends[k] = l[l.length - 1]; for (const i of l) lane.set(i, k); }
    all.forEach((s, i) => place.set(s.id, [left + i * gap, top + lane.get(i) * row]));
    const w = left * 2 + (all.length - 1) * gap, h = top + ends.length * row + 18, g = sv("svg", { width: Math.max(w, 60), height: h, role: "group", "aria-label": `${lines.length} lines, ${all.length} selectable steps` });
    let said = -99;
    all.forEach((s, i) => {
      const [x, y] = place.get(s.id), p = place.get(s.parent);
      if (p) { const far = x - p[0] > gap * 1.5, up = far ? Math.min(13, 5 + (x - p[0]) / 40) : 0; g.append(sv("path", { d: `M${p[0]} ${p[1]} Q${(x + p[0]) / 2} ${y - up * 2} ${x} ${y}`, class: (s.sure === "maybe" ? "maybe " : "") + (s.move === "return" ? "back" : "") })); }
      if (i - said > 5 && (i === 0 || time(s.at) !== time(all[i - 1].at))) { const t = sv("text", { x: x - 6, y: h - 6 }); t.textContent = time(s.at); g.append(t); said = i; }
    });
    for (const s of all) {
      const [x, y] = place.get(s.id), activate = () => goTo(s.id);
      const c = sv("circle", {
        cx: x, cy: y, r: 6,
        class: (OWN(s) ? "own " : "") + (s.parent ? "" : "new"),
        role: "button", tabindex: "0", focusable: "true",
        "aria-label": `${time(s.at)}: ${label(s)}`,
      }, `${time(s.at)} ${label(s)}`);
      c.addEventListener("click", activate);
      c.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); activate(); }
      });
      g.append(c);
    }
    $("map").replaceChildren(g);
  }
  function step(s, before, first) {
    const e = mk("div", { className: "st" + (OWN(s) ? " own" : "") + (s.parent ? "" : " new"), id: "s-" + s.id },
      mk("span", { className: "at", textContent: time(s.at) }), mk("i"),
      mk("div", {}, mk("p", { textContent: label(s) }), s.parent ? mk("small", { className: s.sure === "maybe" ? "maybe" : "", textContent: `${via(s)}${s.from ? ", from " + quote(s.from) : ""}${s.sure === "you" ? " (your word)" : ""}${s.sure === "maybe" && s.other.length ? "; or from " + quote(s.other[0], 40) : ""}` }) : s.sure === "you" ? mk("small", { textContent: "new (your word)" }) : null, ...s.was.map((w) => mk("small", { textContent: `Read at first as ${w.from ? "coming from " + quote(w.from, 40) : "new"}${w.by === "you" ? "" : w.by ? ", until " + quote(w.by, 40) : ""}.` }))),
      before.length ? mk("button", { type: "button", className: "link", textContent: "Change", onclick: () => { edit = edit === s.id ? "" : s.id; draw(); } }) : null);
    if (edit === s.id) {
      const sel = mk("select", { aria: { label: "Where it came from" } }, mk("option", { value: "", textContent: "It is new" }), ...before.slice(-40).reverse().map((b) => mk("option", { value: b.id, textContent: `${time(b.at)} ${label(b).slice(0, 70)}`, selected: b.id === s.parent })));
      e.append(mk("form", { onsubmit: async (ev) => { ev.preventDefault(); try { await api("correct", { id: s.id, parent: sel.value }); edit = ""; await load(); } catch (x) { fail(x); } } }, sel, mk("button", { type: "submit", className: "chip", textContent: "Save" }), mk("button", { type: "button", className: "link", textContent: "Cancel", onclick: () => { edit = ""; draw(); } })));
    }
    return e;
  }
  // what the line seems to be about: a guess with its steps, or the person's own words
  function thought(l) {
    const now = l.thought[0], old = l.thought.slice(1).filter((v) => v.seems && v.seems !== (now || {}).seems), box = mk("div", { className: "think" });
    const small = (t) => mk("small", { textContent: t }), btn = (t, f) => mk("button", { type: "button", className: "link", textContent: t, onclick: f });
    const say = async (words) => { try { await api("say", { line: l.id, words }); edit = ""; await load(); } catch (x) { fail(x); } };
    if (edit === "say " + l.id) {
      const inp = mk("input", { maxLength: 240, value: now && now.by === "you" ? now.seems : "", placeholder: "What was it about, in your words?", aria: { label: "What this line was about" } });
      box.append(mk("form", { onsubmit: (ev) => { ev.preventDefault(); if (inp.value.trim()) say(inp.value.trim()); } }, inp, mk("button", { type: "submit", className: "chip", textContent: "Save" }), btn("Cancel", () => { edit = ""; draw(); })));
      return box;
    }
    const own = btn(now && now.by === "you" ? "Change" : "Say it yourself", () => { edit = "say " + l.id; draw(); });
    if (now && now.seems && now.by === "you") box.append(mk("p", {}, now.seems), small("Your words."), own);
    else if (now && now.seems) {
      const on = l.steps.filter((s) => now.steps.includes(s.id) && !s.hidden).map((s) => quote(s.text, 34));
      box.append(mk("p", {}, "Seems to be " + now.seems + "."), on.length ? small("Because of " + on.join(", ") + ".") : "", ...now.others.map((t) => small("Or: " + t + ".")), btn("Not it", () => say("")), own);
    } else if (now && now.by === "no") box.append(small("You said the guess was wrong."), own);
    else return null;
    if (old.length) box.append(mk("details", {}, mk("summary", { textContent: "What it thought before" }), ...old.map((v) => small(`${time(v.at)} ${v.seems}`))));
    return box;
  }
  function stage(k) {
    const have = `${many(k.steps, "step")} on ${many(k.days, "day")}`;
    if (!k.steps) return `New here, watching since ${new Date(d.born * 1000).toLocaleString([], { weekday: "long", hour: "2-digit", minute: "2-digit" })}. What you did before that is not read. The first steps appear about two minutes after you search, ask, watch or open something.`;
    if (k.stage === "new") return `New here: ${have}. It can say what led to what. What you come back to shows from the third day on.`;
    if (k.stage === "noticing") return `${have}. It notices lines of thought, but nothing has come back on three different days yet.`;
    if (k.stage === "recognising") return `${have}. ${many(k.again, "thing")} came back on three days or more. Your rhythm needs three weeks, day ${k.span} now.`;
    return `${have}, over ${k.span} days. ${many(k.again, "thing")} came back on three days or more.`;
  }
  function draw() {
    const k = d.days.indexOf(d.day), go = (x) => { day = x; edit = ""; load(); };
    $("day").textContent = new Date(d.day + "T12:00").toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
    $("prev").disabled = k <= 0; $("next").disabled = k < 0 || k >= d.days.length - 1; $("prev").onclick = () => go(d.days[k - 1]); $("next").onclick = () => go(d.days[k + 1]);
    const offNote = () => {
      if (d.observer_on === false && d.record_on === false) return ["Step by step stays quiet because ", mk("a", { className: "link", href: "/tester#feat-observer", textContent: "Notice what comes back (Observer)" }), " and ", mk("a", { className: "link", href: "/tester#feat-full_record", textContent: "The full record" }), " are switched off."];
      if (d.observer_on === true && d.record_on === false) return ["Step by step stays quiet because ", mk("a", { className: "link", href: "/tester#feat-full_record", textContent: "The full record" }), " is switched off — the observer needs it to watch what you do."];
      return ["Step by step stays quiet because ", mk("a", { className: "link", href: "/tester#feat-observer", textContent: "Notice what comes back (Observer)" }), " is switched off."];
    };
    $("sum").replaceChildren(...(
      d.on
        ? [stage(d.knows) + (d.online && d.failed ? ` No new sentence about a line: ${d.failed}. It is asked again later.` : "")]
        : offNote()
    ));
    $("chips").replaceChildren(...[[false, "Ordinary windows"], [true, "Private windows"]].map(([v, t]) => mk("button", { type: "button", className: "chip", aria: { pressed: String(priv === v) }, textContent: t, onclick: () => { priv = v; edit = ""; load(); } })));
    const all = d.lines.flatMap((l) => l.steps).sort((a, b) => a.at - b.at), quietly = all.filter((s) => s.kind === "music"), seen = all.filter((s) => s.kind !== "music");
    $("shape").hidden = seen.length < 3; if (seen.length >= 3) map(seen);
    const real = d.lines.filter((l) => l.steps[0].kind !== "music"), long = real.filter((l) => l.steps.length > 1), alone = real.filter((l) => l.steps.length === 1).reverse();
    $("lh").textContent = long.length ? `${many(long.length, "line")} of thought` : "Lines of thought";
    $("lines").replaceChildren(...long.map((l) => {
      const f = l.steps[0], z = l.steps[l.steps.length - 1];
      return mk("div", { className: "line" }, mk("div", { className: "lh" }, mk("h3", { textContent: label(f) }), mk("span", { className: "w", textContent: `${many(l.steps.length, "step")}, ${time(l.start)}${time(l.end) !== time(l.start) ? " to " + time(l.end) : ""}` }), !z.hidden && /^https?:/.test(z.url) ? mk("a", { href: z.url, target: "_blank", rel: "noreferrer", textContent: "Open where you left off" }) : null),
        thought(l), l.about.length && !(l.thought[0] || {}).seems ? mk("p", { className: "hint", textContent: "Runs through it: " + l.about.join(", ") }) : null,
        ...l.steps.map((s) => step(s, all.filter((b) => b.at < s.at))));
    }), ...(alone.length ? [mk("details", { className: "line", open: !long.length }, mk("summary", { textContent: many(alone.length, "single step") }), ...alone.map((l) => step(l.steps[0], all.filter((b) => b.at < l.steps[0].at))))] : []),
      quietly.length ? mk("p", { className: "hint", textContent: `${many(quietly.length, "song")} beside all this.` }) : "", real.length ? "" : (priv ? mk("p", { className: "empty" }, "Nothing noticed in private windows on this day. To record private windows (kept strictly apart from ordinary browsing, never sent online), turn on ", mk("a", { className: "link", href: "/tester#feat-record_private", textContent: "Record private windows" }), " in Settings.") : mk("p", { className: "empty", textContent: "Nothing noticed on this day." })));
    const ints = d.interests.filter((i) => i.stage !== "everyday"), tools = d.interests.length - ints.length, now = Math.floor(new Date().setHours(12) / 864e5);
    $("intsec").hidden = !ints.length;
    $("ints").replaceChildren(...ints.slice(0, 40).map((i) => mk("div", { className: "int" }, mk("div", {}, mk("b", { textContent: i.hidden ? "(not shown)" : i.name.join(", ") }), mk("p", { textContent: `${STAGE[i.stage]}. ${many(i.steps, "step")} on ${many(i.days, "day")}` + (i.quiet > 1 ? `, last ${i.quiet} days ago` : "") })),
      mk("div", { className: "dots", role: "img", aria: { label: `Seen on ${many(i.days, "day")} of the last 28` } }, ...Array.from({ length: 28 }, (_, n) => mk("i", { className: i.on.includes(27 - n) ? "on" : "" }))))), tools ? mk("p", { className: "hint", textContent: `${many(tools, "page")} you use as tools are left out.` }) : "");
    const w = Object.entries(d.ways.ways).filter(([x]) => x !== "again"), sum = w.reduce((a, [, n]) => a + n, 0);
    $("waysec").hidden = sum < 30;
    $("wayhint").textContent = `Counted over ${many(sum, "step")} whose origin was clear. ${many(d.ways.new, "other step")} started something new.`;
    $("ways").replaceChildren(...w.map(([x, n]) => { const i = mk("i"); i.style.width = `${(100 * n) / w[0][1]}%`; return mk("div", { className: "bar" }, mk("span", { textContent: WAY[x] || x }), mk("span", { className: "rl" }, i), mk("span", { className: "w", textContent: n })); }));
  }
  load(); setInterval(() => { if (!document.hidden) load(true); }, 30000);
})();
