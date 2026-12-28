/* day.js: one day as doing and knowing (dhriti/my_day.py on top of screen_time.py, trail.py and focus.py).
 * Only what was recorded; what is not clear is shown as not clear; a pattern carries the numbers it rests on. */
(() => {
  "use strict";
  const nm = (x) => (x === "Other topic" ? "Subject not recognised" : x);
  const $ = (id) => document.getElementById(id), TODAY = location.pathname.startsWith("/day"), at0 = TODAY ? "/day" : "/time";       // two pages, one day: Today, and Where the time went
  const mk = (tag, props, ...kids) => { const { aria = {}, data = {}, ...p } = props || {}, e = Object.assign(document.createElement(tag), p); for (const k in aria) e.setAttribute("aria-" + k, aria[k]); Object.assign(e.dataset, data); e.append(...kids.filter(Boolean)); return e; };
  const api = async (path, body) => {
    const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ source: "day_page", ...body }) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error === "unknown endpoint" ? "Dhriti was updated and is restarting itself, about two minutes." : j.error || "Dhriti did not answer (" + r.status + ")");
    return j;
  };
  const fail = (e) => { $("msg").textContent = e.name === "TypeError" ? "Dhriti's background program is not running." : e.message; };
  const iso = (d) => new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  const long = (s) => { const m = Math.max(1, Math.round(s / 60)); return m < 60 ? m + " min" : `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ""}`; };
  const clock = (at) => new Date(at * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false });
  const date = (x, o) => new Date(x + "T12:00").toLocaleDateString(undefined, o || { weekday: "long", day: "numeric", month: "long" });
  const times = (n) => (n === 1 ? "once" : n === 2 ? "twice" : n + " times");
  const KIND = { try: "Performer", read: "Studying", hand: "Delegated to AI", join: "Asking & talking", know: "Audience", unclear: "Not clear" };
  const PART = { make: "Doing & studying", hand: "Delegated to AI", join: "Asking & talking", watch: "Audience", unclear: "Not clear" }, SHADE = { make: "try", hand: "hand", join: "read", watch: "know", unclear: "unclear" };
  const today = iso(new Date());
  let day = /^\d{4}-\d\d-\d\d$/.test(location.hash.slice(1)) ? location.hash.slice(1) : today, d = null, last = "", lit = "", all = false, wide = false;

  async function load(quiet) {
    try {
      const n = await api("/api/screen/day", { day }), s = JSON.stringify(n);
      $("msg").textContent = "";
      if (quiet && (s === last || (document.activeElement && /INPUT|SELECT/.test(document.activeElement.tagName)))) return;      // never redraw under someone's typing
      d = n; last = s; draw();
    } catch (e) { fail(e); }
  }
  const act = async (path, body, ask) => { if (ask && !confirm(ask)) return; try { const r = await api(path, { day, ...body }); await load(); return r; } catch (e) { fail(e); } };
  const chip = (text, fn, main) => mk("button", { type: "button", className: "chip" + (main ? " main" : ""), textContent: text, onclick: fn });
  const quiet = (text, fn) => mk("button", { type: "button", className: "link", textContent: text, onclick: fn });
  const split = (t) => [t.try ? long(t.try) + " trying" : "", t.read ? long(t.read) + " reading" : ""].filter(Boolean).join(", ");
  function mini(t) {
    const sum = (t.try || 0) + (t.read || 0); if (sum < 60) return null;
    return mk("div", { className: "mini", aria: { hidden: "true" } }, ...["try", "read"].filter((k) => t[k]).map((k) => { const i = mk("i", { className: "k-" + k }); i.style.width = (100 * t[k]) / sum + "%"; return i; }));
  }
  function edit(value, label, save) {       // a line that saves on Enter
    const i = mk("input", { value: value || "", maxLength: 300, placeholder: label, autocomplete: "off", aria: { label } });
    i.onkeydown = (e) => { if (e.key === "Enter") { const v = i.value; i.value = ""; save(v); } else if (e.key === "Escape") load(); };
    return i;
  }

  // ------------------------------------------------------------ the strip
  function ribbon() {
    const S = d.strip; $("ribbon").hidden = !S.length; if (!S.length) return;
    const h = (t, up) => { const x = new Date(t * 1000); if (up && (x.getMinutes() || x.getSeconds())) x.setHours(x.getHours() + 1); x.setMinutes(0, 0, 0); return x / 1000; };
    const a = h(S[0].at), z = Math.max(h(S[S.length - 1].end, true), a + 3600), pc = (t) => ((t - a) / (z - a)) * 100 + "%", every = Math.ceil((z - a) / 3600 / 8), marks = [];
    for (let t = a + every * 3600; t < z; t += every * 3600) { const s = mk("span", { textContent: clock(t) }); s.style.left = pc(t); marks.push(s); }
    const strip = mk("div", { className: "strip" + (lit ? " pick" : "") }, ...S.map((b) => { const i = mk("i", { className: `k-${SHADE[b.part]}${b.part === lit ? " lit" : ""}`, title: `${clock(b.at)} to ${clock(b.end)}: ${PART[b.part].toLowerCase()}` }); i.style.left = pc(b.at); i.style.width = ((b.end - b.at) / (z - a)) * 100 + "%"; return i; }));
    $("ribbon").replaceChildren(strip, mk("div", { className: "hours" }, ...marks), mk("div", { className: "legend" }, ...Object.keys(PART).filter((k) => d.parts[k] >= 30).map((k) =>
      mk("button", { type: "button", aria: { pressed: String(lit === k) }, onclick: () => { lit = lit === k ? "" : k; ribbon(); } }, mk("span", { className: "sq k-" + SHADE[k] }), `${PART[k]} ${long(d.parts[k])}`))));
  }

  // --------------------------------------------------------------- doing
  function goalCard(g) {
    const facts = [g.days > 1 ? `Day ${g.days}, since ${date(g.since, { weekday: "short", day: "numeric", month: "short" })}` : "Since today", split(g) || "nothing recorded for it yet"].join(" · ");
    return mk("div", { className: "goal" }, mk("div", { className: "acts2" }, chip("Done", () => finish(g)), quiet("Not doing this", () => leave(g))), mk("h4", { textContent: g.text }), mk("p", { className: "w", textContent: facts }), mini(g),
      g.covered.length ? mk("p", { textContent: "So far: " + g.covered.join(", ") }) : null);
  }
  async function leave(g) { if (await act("/api/focus/remove", { id: g.id })) window.Dhriti.note(`"${g.text}" is off today's list.`, async () => { await api("/api/focus/add", { text: g.text }); await load(); }); }
  // a sealed plan stands on the same list: one list of what today is for
  async function plan() {
    const r = day === today ? await fetch("/ritual/state", { cache: "no-store" }).then((x) => x.json()).catch(() => ({})) : {};
    $("goalhint").textContent = r.sealed ? "What you set out to do, first the plan you sealed for today." : "What you set out to do. Searches, chats and videos are measured against these.";
    $("plan").replaceChildren(...(r.sealed ? [mk("p", { className: "planline" }, r.contract_line + " ", mk("a", { href: "/goals", className: "link", textContent: "Open the plan" })), ...r.targets.filter((t) => t.status !== "dropped").map((t) => {
      const done = t.status === "done" || t.claimed, tick = mk("input", { type: "checkbox", checked: done, disabled: !!t.claimed, onchange: async () => { try { await api("/ritual/target/done", { target_id: t.id, done: tick.checked }); await plan(); } catch (e) { tick.checked = !tick.checked; fail(e); } } });
      return mk("label", { className: "tgt" + (done ? " did" : "") }, tick, mk("span", { textContent: t.label }), t.minutes ? mk("span", { className: "w", textContent: `${t.minutes} min` }) : null);
    })] : []));
  }
  async function waiting() {
    const r = await fetch("/api/parked", { cache: "no-store" }).then((x) => x.json()).catch(() => ({ items: [] })), open = r.items || [];
    $("waiting").hidden = !open.length || day !== today;
    $("waits").replaceChildren(...open.slice(0, 3).map((x) => mk("div", { className: "goal" }, mk("div", { className: "acts2" }, chip("Make it a goal", async () => { if (await act("/api/focus/add", { text: x.text }) && await act("/api/parked/done", { id: x.id })) { window.Dhriti.note("Now one of today's goals."); waiting(); } })), mk("h4", { textContent: x.text }), mk("p", { className: "w", textContent: "Since " + date(x.at.slice(0, 10), { weekday: "short", day: "numeric", month: "short" }) }))));
  }
  async function finish(g) {
    let r; try { r = await api("/api/focus/done", { id: g.id }); } catch (e) { return fail(e); }
    await load();
    const w = r.waiting || [], undo = quiet("Undo", async () => { try { await api("/api/focus/undone", { id: g.id }); for (const x of w) await api("/api/focus/trail_branch", { id: x.id, flag: "" }); await load(); $("msg").textContent = "Undone: the goal is open again" + (w.length ? " and nothing is parked." : "."); } catch (e) { fail(e); } });
    $("msg").replaceChildren(`Finished: ${g.text}. ` + (w.length ? `Parked for later, because they belonged to no goal: ${w.map((x) => x.title || nm(x.name)).join(", ")}. They wait in Library, Parked. ` : ""), undo);
    const i = $("goals").querySelector(".done input"); if (i) i.focus();
  }
  function doneCard(r) {
    const took = r.days > 1 ? `Finished at ${clock(r.at)} after ${r.days} days` : `Finished at ${clock(r.at)}`;
    const save = (v) => act("/api/focus/note", { id: r.id, note: v });
    const note = r.note ? mk("p", {}, `“${r.note}” `, quiet("change", (e) => e.target.parentNode.replaceWith(edit(r.note, "What stuck?", save)))) : edit("", "What stuck? One line if you like, then Enter", save);
    return mk("div", { className: "goal done" }, mk("p", { className: "state", textContent: took }), mk("h4", { textContent: r.text }), mk("p", { className: "w", textContent: split(r) || "No time was recorded for it." }), mini(r),
      r.covered.length ? mk("p", { textContent: "Covered: " + r.covered.join(", ") }) : null, note,
      mk("div", { className: "acts2" }, r.next ? mk("span", { className: "w", textContent: `Asked again on ${date(r.next, { day: "numeric", month: "long" })}` }) : null, day === today ? quiet("Not done after all", () => act("/api/focus/undone", { id: r.id })) : null));
  }

  // --------------------------------------------------------- one line of it
  const tally = (t) => Object.entries(t).map(([k, n]) => `${n} ${n === 1 ? { searches: "search" }[k] || k.slice(0, -1) : k}`).join(", ");
  const FLAG = { parked: "Parked", purpose: "Exploring on purpose", gone: "Let go" };
  function thread(t) {
    const know = t.kind === "know" || !t.kind, set = (b) => () => act("/api/focus/trail_branch", { id: t.id, ...b });
    const title = t.title || (t.path.length > 1 ? `${nm(t.path[0])} to ${nm(t.path[t.path.length - 1])}` : nm(t.name));
    const h = mk("h4", { className: t.guessed ? "guess" : "", title: t.guessed ? "A guess of Dhriti's: the question underneath" : "" }, title + " ");
    const facts = [tally(t.tally), t.secs >= 60 ? long(t.secs) : "", `${clock(t.start)}${clock(t.end) !== clock(t.start) ? " to " + clock(t.end) : ""}`].filter(Boolean).join(" · ");
    const bucket = t.bucket || (t.kind === "try" || t.kind === "hand" ? "competency" : t.kind === "read" ? "learner" : "curiosity");
    const unclearNote = !t.kind && bucket === "curiosity" ? "Unclassified topic — defaulted to Audience" : !t.kind ? "Not clear yet: studied, practised, or Audience" : "";
    const reasonLine = t.ai_reason ? mk("p", { className: "w", style: "font-size:13px;color:var(--mut);margin-top:2px", textContent: `${t.ai_topic ? t.ai_topic + " · " : ""}${t.ai_reason}` }) : null;
    const box = mk("div", { className: "goal" }, mk("p", { className: "state", textContent: [FLAG[t.flag], unclearNote].filter(Boolean).join(" · ") }), h, reasonLine, mk("p", { className: "w", textContent: facts }),
      t.path.length > 1 ? mk("ol", { className: "way" }, ...(t.path.length > 9 ? [...t.path.slice(0, 4), `${t.path.length - 8} more`, ...t.path.slice(-4)] : t.path).map((x) => mk("li", { textContent: x }))) : null);
    const acts = mk("div", { className: "acts2" });
    if (day === today) acts.append(mk("button", { type: "button", className: "chip", textContent: "Go back there", data: { dhritiGo: t.open } }));
    if (know) acts.append(t.flag === "parked" ? chip("Unpark", set({ flag: "" })) : chip("Keep for later", set({ flag: "parked" })), t.flag === "gone" ? null : chip("Let it go", set({ flag: "gone" })));
    acts.append(quiet("Practised (Performer)", set({ kind: "try" })), quiet("Studied (Learning)", set({ kind: "read" })), quiet("Curiosity (Audience)", set({ kind: "know" })), quiet("rename", () => { const i = edit(t.title, "What was it about?", (v) => set({ title: v })()); h.replaceWith(i); i.focus(); }));
    box.prepend(acts); return box;
  }
  function columns() {
    const now = day === today;
    $("goals").replaceChildren(...d.goals.map(goalCard), ...[...d.finished].reverse().map(doneCard));
    if (!d.goals.length && !d.finished.length) $("goals").append(mk("p", { className: "none", textContent: now ? "No goal yet. Add a goal or belief so Dhriti can tell real competency (like SQL or DSA) apart from curiosity and project discussion." : "No goal was finished on this day." }));
    $("add").hidden = !now;
    const big = (t) => t.count >= 2 || t.secs >= 120, small = d.threads.filter((t) => !big(t)), T = d.threads.filter(big);
    const own = d.goals.concat(d.finished).map((g) => g.text);
    const bucketOf = (t) => t.bucket || (t.kind === "try" || t.kind === "hand" ? "competency" : t.kind === "read" ? "learner" : "curiosity");
    const doing = T.filter((t) => bucketOf(t) === "competency" && !t.goals.some((g) => own.includes(g)));
    const meta = T.filter((t) => bucketOf(t) === "meta");
    const learning = T.filter((t) => bucketOf(t) === "learner");
    const know = T.filter((t) => bucketOf(t) === "curiosity");
    know.sort((a, b) => (a.flag === "gone") - (b.flag === "gone") || b.end - a.end);
    const head = (title, sub) => [mk("h3", { textContent: title }), sub ? mk("p", { className: "w", textContent: sub }) : null].filter(Boolean);
    $("learned").replaceChildren(
      ...(doing.length ? [...head("Built something", "Practice and making, with the evidence under it."), ...doing.map(thread)] : []),
      ...(learning.length ? [...head("Learning", "Study, questions and notes — real capability-building, not yet practised on its own. Never counted as built skill, never dismissed as watching."), ...learning.map(thread)] : []),
      ...(meta.length ? [...head("Project meta & design", "Audits, feature discussions, and direction — visible, never counted as studying."), ...meta.map(thread)] : []),
      ...((doing.length || learning.length || meta.length) && know.length ? head("Curiosity & Audience", "Interesting browsing and news — still Audience, not competency.") : [])
    );
    const shown = wide ? know : know.slice(0, 4);
    $("curious").replaceChildren(...(know.length ? shown.map(thread) : [mk("p", { className: "none", textContent: "No line of two or more searches, chats or videos." })]),
      ...(know.length > shown.length ? [quiet(`Show ${know.length - shown.length} more`, () => { wide = true; columns(); })] : []),
      ...(small.length ? [
        mk("h3", { textContent: "Looked up once" }),
        ...small.slice(0, 20).map((t) => mk("div", { style: "display:flex;gap:8px;align-items:baseline;flex-wrap:wrap;margin:2px 0" },
          mk("b", { style: "font-weight:500", textContent: t.title || nm(t.name), title: t.title || "" }),
          mk("span", { className: "w", textContent: t.secs >= 60 ? long(t.secs) : "" }),
          quiet("Practised", () => act("/api/focus/trail_branch", { id: t.id, kind: "try" })),
          quiet("Studied", () => act("/api/focus/trail_branch", { id: t.id, kind: "read" })),
          quiet("Curiosity", () => act("/api/focus/trail_branch", { id: t.id, kind: "know" })))),
        ...(small.length > 20 ? [mk("p", { className: "none", textContent: `...and ${small.length - 20} more one-off lookups.` })] : []),
      ] : []));
  }

  // ---------------------------------------------------------------- week
  function week() {
    const sum = (x) => x.parts.make + (x.parts.hand || 0) + x.parts.join + x.parts.watch + x.parts.unclear, top = Math.max(3600, ...d.week.map(sum)), fin = d.week.filter((x) => x.finished.length);
    $("wk").hidden = !d.week.some(sum);
    $("week").replaceChildren(...d.week.map((x) => {
      const col = mk("span", { className: "col" }, ...["unclear", "watch", "join", "hand", "make"].filter((k) => x.parts[k] >= 30).map((k) => { const i = mk("i", { className: "k-" + SHADE[k] }); i.style.height = (100 * x.parts[k]) / top + "%"; return i; }));
      const tot = sum(x), makeTxt = x.parts.make >= 60 ? `${long(x.parts.make)} doing` : "0 min doing";
      const say = `${date(x.day)}: ${tot < 60 ? "nothing recorded" : long(tot) + " total — " + ["make", "hand", "join", "watch"].map((k) => `${PART[k].toLowerCase()} ${x.parts[k] >= 60 ? long(x.parts[k]) : "0 min"}`).join(", ")}`;
      return mk("button", { type: "button", className: "wd", title: say, aria: { label: say, current: String(x.day === day) }, onclick: () => go(x.day) }, col, mk("b", { textContent: tot < 60 ? "–" : long(tot) }), date(x.day, { weekday: "short" }), tot >= 60 ? mk("span", { className: "w", style: "display:block;font-size:11.5px;color:var(--mut)", textContent: makeTxt }) : null);
    }));
    $("fin").textContent = "Each bar shows total recorded time; the colours split it into doing & studying, delegated to AI, asking & talking, audience and not clear." + (fin.length ? " Finished: " + fin.map((x) => `${x.finished.join(", ")} (${date(x.day, { weekday: "short" })})`).join(", ") + "." : "");
  }
  function patterns() {
    const p = d.patterns, out = [], fact = (t, s) => out.push(mk("p", { className: "fact" }, t, s ? mk("small", { textContent: s }) : null));
    const rangeEl = $("pat-range");
    if (rangeEl) {
      rangeEl.textContent = p.first_day && p.last_day
        ? `Across the last ${p.days} recorded days (${date(p.first_day, { weekday: "short", day: "numeric", month: "short" })} – ${date(p.last_day, { weekday: "short", day: "numeric", month: "short" })}), not just today.`
        : "";
    }
    if (p.days < p.need) return $("patterns").replaceChildren(mk("p", { className: "w", textContent: `Shown once ${p.need} days with half an hour or more are recorded. So far: ${p.days}.` }));
    fact(`The longest stretch is usually ${long(p.longest)}${p.longest_name ? ` — most often on ${p.longest_name}` : ""}.`, `The middle value of ${p.days} recorded days.`);
    if (p.to.length) fact(`After ten minutes or more on one stretch${p.left_from ? ` (most often leaving ${p.left_from})` : ""}, you switched most to ${p.to.map((x) => `${x.name} (${times(x.times)})`).join(", ")}.`, p.to.map((x) => `${x.name}: back within half an hour ${x.back} of ${x.times}`).join(". ") + ".");
    if (p.wait) fact(`When you came back to what you were doing, it was after ${long(p.wait)}.`, `The middle value of ${p.returned} returns across ${p.left} switches.`);
    if (p.hour) {
      const top = Array.isArray(p.hour.top) && p.hour.top.length ? ` — mostly ${p.hour.top.join(", ")}` : "";
      fact(`Between ${p.hour.hour}:00 and ${p.hour.hour + 1}:00 you switched most: ${p.hour.rate} times an hour${top}.`, `Over all hours: ${p.hour.usual}.`);
    }
    $("patterns").replaceChildren(...out);
  }

  // ------------------------------------------------------------- details
  function list(id, rows, what, none) {
    $(id).replaceChildren(...(rows.length ? rows.map((r) => {
      const k = d.kind_of[what][r.name] || { kind: "unclear" }, own = k.fixed ? k.kind : "";
      const sel = mk("select", { aria: { label: `${r.name} counts as` }, onchange: (e) => act("/api/screen/kind", { name: r.name, kind: e.target.value }) },
        ...[["", k.fixed ? "auto-detect" : (KIND[k.kind] || "not clear").toLowerCase() + " (auto)"], ["try", "always Performer"], ["hand", "always Delegated to AI"], ["read", "always Studying"], ["know", "always Audience / browsing"]].map(([v, t]) => mk("option", { value: v, textContent: t, selected: v === own })));
      const row = mk("div", { className: "item" }, mk("span", { textContent: r.name }), mk("span", { className: "w", textContent: long(r.secs) }), sel,
        what === "place" ? quiet("Do not record", () => act("/api/screen/skip", { what: r.name, on: true }, `Do not record ${r.name} any more, and delete what is stored about it?`)) : null);
      const isContainer = /^(brave|chrome|edge|firefox|file explorer|windows settings|snippingtool|shellexperiencehost)$/i.test(r.name);
      if (what === "place" && !k.fixed && k.kind === "unclear" && r.secs >= 300) {
        if (isContainer) {
          row.append(mk("div", { className: "ask-kind", style: "color:var(--mut)" },
            mk("span", { textContent: /^(file explorer|windows settings)/i.test(r.name) ? "System window — skipped from Performer/Audience nagging." : `Mixed browser time (${long(r.secs)}) where no tab site was reported (private window, new tab, or before extension ping). Do not classify the whole browser as one category.` })));
        } else {
          row.append(mk("div", { className: "ask-kind" },
            mk("span", { textContent: `Not clear for ${long(r.secs)} — what is this?` }),
            mk("button", { type: "button", className: "chip", textContent: "Performer", onclick: () => act("/api/screen/kind", { name: r.name, kind: "try" }) }),
            mk("button", { type: "button", className: "chip", textContent: "Delegated to AI", onclick: () => act("/api/screen/kind", { name: r.name, kind: "hand" }) }),
            mk("button", { type: "button", className: "chip", textContent: "Audience / browsing", onclick: () => act("/api/screen/kind", { name: r.name, kind: "know" }) })));
        }
      }
      return row;
    }) : [mk("p", { className: "none", textContent: none })]));
  }
  function details() {
    const B = [...d.blocks].reverse(), show = all ? B : B.slice(0, 12), rest = d.secs - d.named;
    $("more").hidden = d.secs < 60; $("skipped").hidden = !d.skip.length;
    list("places", d.places, "place", "None for a minute or more.");
    list("topics", d.topics, "topic", "No subject recognised yet.");
    if (rest >= 60 && d.topics.length) $("topics").append(mk("p", { className: "w", textContent: `${long(rest)} without a clear subject.` }));
    const at = (b) => (d.strip.find((s) => s.at <= b.at + 1 && s.end > b.at) || { kind: "unclear" }).kind;
    $("blocks").replaceChildren(...show.map((b) => mk("div", { className: "b" }, mk("span", { className: "sq k-" + at(b), title: KIND[at(b)] }), mk("span", { className: "at", textContent: clock(b.at) }),
      mk("div", {}, mk("b", { textContent: b.name }), mk("p", { textContent: [b.places.join(", "), b.from ? "opened from " + b.from : ""].filter(Boolean).join(" · ") })), mk("span", { className: "w", textContent: long(b.secs) }))));
    $("all").hidden = B.length <= 12; $("all").textContent = all ? "Show the last 12" : `Show all ${B.length}`;
  }

  function draw() {
    const past = d.days.filter((x) => x < day), later = d.days.filter((x) => x > day).concat(day < today ? [today] : []), k = d.parts;
    $("day").textContent = day === today && !TODAY ? "Today" : date(day);
    $("prev").disabled = !past.length; $("next").disabled = !later.length;
    $("prev").onclick = () => go(past[0]); $("next").onclick = () => go(later.sort()[0]);
    const some = d.secs >= 60, long1 = d.longest && `The longest time on one subject was ${long(d.longest.secs)}: ${d.longest.name}, from ${clock(d.longest.at)}.`;
    $("sum").replaceChildren(!some ? (d.on ? (day === today ? "Nothing recorded yet today. It starts by itself while you use the laptop." : "Nothing recorded on this day.") : "Screen time is switched off, so there are no times here. Searches and chats are still listed. ")
      : `${k.make >= 60 ? long(k.make) : "No time"} doing & studying, ${k.hand >= 60 ? long(k.hand) + " delegated to AI, " : ""}${k.join >= 60 ? long(k.join) : "no time"} asking & talking, ${k.watch >= 60 ? long(k.watch) : "no time"} as audience.`, ...(!some && !d.on ? [quiet("Switch it on", () => act("/api/tester/feature", { id: "screen_time", level: "on" }))] : []), ...(some ? [mk("small", { textContent: `${long(d.secs)} at the laptop${k.unclear >= 60 ? `, ${long(k.unclear)} of it not clear` : ""}. ${long1 || ""}` })] : []));
    ribbon();
    if (TODAY) { $("title").textContent = day === today ? "Today" : date(day, { weekday: "long" }); $("totree").href = "/thoughts" + (day === today ? "" : "#" + day); columns(); plan(); waiting(); if (day === today) briefing(); else if ($("briefing")) $("briefing").hidden = true; return; }
    dayStory(); week(); patterns(); details();
    $("skipped").replaceChildren(...(d.skip.length ? ["Not recorded at your wish: ", ...d.skip.flatMap((x, n) => [n ? ", " : "", x + " ", quiet("record again", () => act("/api/screen/skip", { what: x, on: false }))])] : []));
    $("power").textContent = d.on ? "Switch screen time off" : "Switch screen time on";
    $("power").onclick = () => act("/api/tester/feature", { id: "screen_time", level: d.on ? "off" : "on" });
    $("clear").hidden = !d.days.includes(day); $("clear").onclick = () => act("/api/screen/clear", {}, "Delete the screen time of this day? The daily copy of your data keeps it for up to 7 days.");
  }
  async function dayStory() {
    const box = $("daystory"); if (!box) return;
    try {
      const sp = await api("/api/spine/day", { day });
      if (!sp || !sp.ok) { box.hidden = true; return; }
      const p = (sp.time && sp.time.parts) || {};
      const total = (p.make || 0) + (p.hand || 0) + (p.join || 0) + (p.watch || 0) + (p.unclear || 0);
      const threads = Array.isArray(sp.threads) ? sp.threads : [];
      const obs = sp.observer || {}, pieces = Array.isArray(obs.pieces) ? obs.pieces : [];
      if (total < 60 && !threads.length && !obs.step_count) { box.hidden = true; return; }

      const head = mk("div", { className: "ds-head" },
        mk("h2", { textContent: day === today ? "Today in detail" : `${date(day, { weekday: "long" })} in detail` }),
        mk("div", { className: "ds-links" },
          mk("a", { className: "link", href: "/trail" + (day === today ? "" : "#" + day), textContent: "Full trail" }),
          mk("a", { className: "link", href: "/thoughts" + (day === today ? "" : "#" + day), textContent: "What you were on" })));

      const roleGrid = total >= 60 ? mk("div", { className: "ds-roles" },
        ...Object.keys(PART).map((k) => {
          const secs = p[k] || 0, pct = Math.round((100 * secs) / total);
          return mk("div", { className: `ds-role k-top-${SHADE[k]}` },
            mk("span", { className: "ds-role-lbl", textContent: PART[k] }),
            mk("b", { textContent: secs >= 60 ? long(secs) : "0 min" }),
            mk("span", { className: "w", textContent: `${pct}% of recorded time` }));
        })) : null;

      const gaps = Array.isArray(sp.divergence) ? sp.divergence : [];
      const gapBox = gaps.length ? mk("p", { className: "ds-gap" }, mk("b", { textContent: "Gaps noticed: " }), gaps.join(" · ")) : null;

      const bucketLbl = { competency: "Built something", learner: "Learning", meta: "Project meta & design", curiosity: "Curiosity & Audience" };
      const topThreads = [...threads].sort((a, b) => (b.secs || 0) - (a.secs || 0) || (b.count || 0) - (a.count || 0)).slice(0, 6);
      const threadCol = mk("div", { className: "ds-col" },
        mk("h3", { textContent: "Top threads" }),
        ...(topThreads.length ? topThreads.map((t) => mk("div", { className: "ds-row" },
          mk("div", {},
            mk("b", { textContent: t.title || nm(t.name) }),
            mk("span", { className: "ds-tag", textContent: bucketLbl[t.bucket] || "Curiosity & Audience" })),
          mk("span", { className: "w", textContent: [t.secs >= 60 ? long(t.secs) : "", t.count ? `${t.count} ${t.count === 1 ? "step" : "steps"}` : ""].filter(Boolean).join(" · ") })))
          : [mk("p", { className: "none", textContent: "No threads recorded for this day." })]));

      const obsCol = mk("div", { className: "ds-col" },
        mk("h3", { textContent: "Cross-site clusters" }),
        mk("p", { className: "w", textContent: obs.step_count ? `${obs.line_count || 0} lines · ${obs.step_count} steps · ${obs.fact_links || 0} fact-linked` : "No observer steps for this day." }),
        pieces.length ? mk("div", { className: "ds-pieces" }, ...pieces.slice(0, 8).map((pc) => mk("span", { className: "ds-piece", textContent: `${pc.name} (${pc.steps})` }))) : null);

      box.hidden = false;
      box.replaceChildren(...[head, roleGrid, gapBox, mk("div", { className: "ds-split" }, threadCol, obsCol)].filter(Boolean));
      try {
        const ps = await api("/api/projects/stories", { day });
        if (ps && ps.ok && Array.isArray(ps.stories) && ps.stories.length) {
          const sBox = mk("div", { style: "border-top:1px solid var(--line);padding-top:14px;display:grid;gap:10px" },
            mk("h3", { style: "margin:0;font-size:16px", textContent: "Project stories detected" }));
          for (const st of ps.stories.slice(0, 3)) {
            const chs = Array.isArray(st.chapters) && st.chapters.length
              ? mk("div", { className: "ds-pieces" }, ...st.chapters.map((c) => mk("span", { className: "ds-piece", title: c.why || "", textContent: c.title })))
              : null;
            const apps = Array.isArray(st.linked_apps) && st.linked_apps.length
              ? mk("p", { className: "w", style: "margin:2px 0 0;font-size:13px", textContent: "Connected tools: " + st.linked_apps.map((a) => `${a.app} (${a.confidence})`).join(" · ") })
              : null;
            const file = Array.isArray(st.file) && st.file.length
              ? mk("details", { style: "margin:2px 0 0;font-size:12.5px" },
                  mk("summary", { textContent: `The case file: ${st.file.length} day${st.file.length === 1 ? "" : "s"} of this story` }),
                  ...st.file.map((f) => mk("p", { style: "margin:2px 0 0", textContent: `${f.day} — ${f.said || ""}${f.evidence ? ` (${f.evidence} backed)` : ""}${f.change ? ` — ${f.change}` : ""}` })))
              : null;
            const alt = st.alternate && Array.isArray(st.alternate.event_ids) && st.alternate.event_ids.length
              ? mk("p", { className: "w", style: "margin:2px 0 0;font-size:12.5px", textContent: "Another reading: " + (st.alternate.summary || st.alternate.project || "") + (st.alternate.why ? ` — ${st.alternate.why}` : "") })
              : null;
            const took = st.took === "alternate"
              ? mk("p", { className: "w", style: "margin:2px 0 0;font-size:12.5px", textContent: "The first reading rested on nothing real; this is the runner-up, which carried the evidence." })
              : null;
            sBox.append(mk("div", { style: "background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:12px 14px;display:grid;gap:4px" },
              mk("b", { style: "font-size:16px;font-weight:500", textContent: st.project || "Project" }),
              mk("p", { style: "margin:0;font-size:14.5px;color:var(--soft);line-height:1.45", textContent: st.summary || "" }),
              st.role_note ? mk("p", { className: "w", style: "margin:0;font-size:13px", textContent: st.role_note }) : null,
              st.change ? mk("p", { className: "w", style: "margin:0;font-size:12.5px", textContent: "What changed: " + st.change }) : null,
              chs, apps, alt, took, file));
          }
          if (Array.isArray(ps.ruled_out) && ps.ruled_out.length) {
            sBox.append(mk("p", { className: "w", style: "margin:0;font-size:12.5px", textContent: "Ruled out: " + ps.ruled_out.slice(0, 6).map((r) => `${r.label} (${r.why})`).join(" · ") }));
          }
          box.append(sBox);
        } else if (ps && ps.ok && ps.source === "miss") {
          box.append(mk("p", { className: "w", style: "margin:0;font-size:12.5px",
            textContent: "Project stories are decided on this laptop; nothing was asked online. The switch Cloud analysis of what was recorded (Settings) turns them on." }));
        }
      } catch (_) { /* optional detective card */ }
    } catch (_) {
      box.hidden = true;
    }
  }
  async function briefing() {
    const box = $("briefing"); if (!box) return;
    try {
      const r = await fetch("/api/day/briefing", { cache: "no-store" }), b = await r.json();
      if (!b || !b.ok) return;
      const kids = [];
      if (b.goal_nudge && b.goal_nudge.show) {
        kids.push(mk("p", { className: "butler-line", textContent: b.goal_nudge.message }));
        if (b.goal_nudge.offer_springboard) {
          kids.push(mk("div", { style: "display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center" },
            mk("button", { type: "button", className: "chip main", textContent: "Turn on anti-springboarding", onclick: async () => {
              await api("/api/tester/recipe", { id: "springboard_only" });
              window.Dhriti.note("Anti-springboarding enabled (no hard blocking).");
            } }),
            mk("button", { type: "button", className: "link", textContent: "Undo 'No goal today'", onclick: async () => {
              await api("/api/goals/balance", { action: "no_goal", no_goal: false });
              briefing();
            } })));
        }
      } else if (b.butler && b.butler.text) {
        kids.push(mk("p", { className: "butler-line", textContent: (b.balance && b.balance.enabled && b.balance.status !== "warming_up" && b.balance.intervene_message) ? b.balance.intervene_message : b.butler.text }));
      }
      if (!d.goals || !d.goals.length) {
        const inp = mk("input", { type: "text", maxLength: 200, placeholder: "Add a goal for today, then Enter", aria: { label: "Add a goal for today" }, style: "flex:1;min-width:200px;min-height:36px;padding:6px 12px" });
        const form = mk("form", {
          style: "display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center",
          onsubmit: async (ev) => {
            ev.preventDefault();
            const v = inp.value.trim(); if (!v) return;
            await act("/api/focus/add", { text: v, source: "briefing" });
          },
        }, inp, mk("button", { type: "submit", className: "chip", textContent: "Set goal" }),
          !(b.goal_nudge && b.goal_nudge.no_goal_today) ? mk("button", { type: "button", className: "chip", textContent: "No goal today", onclick: async () => {
            await api("/api/goals/balance", { action: "no_goal", no_goal: true });
            briefing();
          } }) : null,
          mk("a", { className: "link", href: "/goals", textContent: "Open Plan & goals" }));
        kids.push(form);
      }
      const pm = b.parts_min || {}, knownTot = (pm.make || 0) + (pm.hand || 0) + (pm.join || 0) + (pm.watch || 0);
      if (knownTot >= 1) {
        const pct = (v) => Math.round((100 * (v || 0)) / knownTot);
        const seg = (cls, v, label) => { if (!v) return null; const i = mk("i", { className: cls, title: `${label}: ${v} min (${pct(v)}%)` }); i.style.width = ((100 * v) / knownTot) + "%"; return i; };
        const bar = mk("div", { className: "scale-bar", aria: { label: "Performer vs Audience balance" } },
          seg("k-try", pm.make, "Performer"),
          seg("k-hand", pm.hand, "Delegated to AI"),
          seg("k-read", pm.join, "Asking & talking"),
          seg("k-know", pm.watch, "Audience"));
        if (b.balance && b.balance.enabled && b.balance.min_performer_pct > 0) {
          const mark = mk("span", { className: "target-mark", title: `Target: ${b.balance.min_performer_pct}% Performer` });
          mark.style.left = Math.min(99, Math.max(1, b.balance.min_performer_pct)) + "%";
          bar.append(mark);
        }
        const otherPct = 100 - pct(pm.make);
        const row = mk("div", { className: "scale-row" },
          mk("span", {}, mk("b", { textContent: `Performer ${pct(pm.make)}%` }), ` (${pm.make || 0} min)`),
          mk("span", {}, mk("b", { textContent: `AI & Audience ${otherPct}%` }), ` (${(pm.hand || 0) + (pm.join || 0) + (pm.watch || 0)} min)`));
        kids.push(mk("div", { className: "scale" }, bar, row));
      }
      const meta = [];
      if (b.balance && b.balance.enabled && b.balance.total_min >= 1) {
        const lbl = { day: "today", week: "this week", default: "daily" }[b.balance.source] || "daily";
        const rec = b.balance.below_target && b.balance.recovery_min > 0 ? ` · ~${b.balance.recovery_min}m to recover` : "";
        meta.push(mk("span", { textContent: `Performer: ${b.balance.performer_pct}% / ${b.balance.min_performer_pct}% (${lbl})${rec}` }));
      }
      if (b.gem) {
        const dt = b.gem.saved_at ? ` (${b.gem.saved_at.slice(0, 10)})` : "";
        meta.push(mk("span", {}, `${b.gem.origin_label} · ${b.gem.collection}${dt}: `,
          mk("a", { className: "gem-link", href: b.gem.url, target: "_blank", rel: "noopener", textContent: b.gem.title })));
      }
      if (b.trust && b.trust.total > 0 && b.trust.precision !== null) {
        meta.push(mk("span", { textContent: `Trust precision: ${Math.round(b.trust.precision * 100)}% (${b.trust.total} checks)` }));
      }
      if (meta.length) kids.push(mk("div", { className: "brief-meta" }, ...meta));
      try {
        const sp = await fetch("/api/spine/day", { cache: "no-store" }).then((x) => x.json());
        if (sp && Array.isArray(sp.divergence) && sp.divergence.length) {
          kids.push(mk("p", { className: "w", style: "margin:0;font-size:13.5px;color:var(--mut)", textContent: "Gaps noticed: " + sp.divergence.join(" · ") }));
        }
      } catch (_) { /* optional spine check */ }
      box.hidden = !kids.length;
      box.replaceChildren(...kids);
    } catch (_) { /* quiet fallback */ }
  }
  function go(x) { day = x; lit = ""; all = wide = false; history.replaceState(null, "", x === today ? at0 : "#" + x); load(); }
  if (!TODAY) $("all").onclick = () => { all = !all; details(); };
  if (TODAY) $("add").onsubmit = (e) => { e.preventDefault(); const text = $("new").value.trim(); if (text) { $("new").value = ""; act("/api/focus/add", { text }); } };
  window.addEventListener("dhriti-goals", () => load());
  window.Dhriti.onChange(["goals", "plan", "parked"], () => load(true).then(() => { if (TODAY) { plan(); waiting(); } }));
  load();
  setInterval(() => { if (!document.hidden) load(true); }, 20000);
})();
