/* The day as a tree (dhriti/observer.py). Every line of thought is a branch; press a point to see how you got there. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id), { el, post, note, say } = window.Dhriti, NS = "http://www.w3.org/2000/svg";
  const sv = (tag, at, ...kids) => { const e = document.createElementNS(NS, tag); for (const k in at || {}) if (at[k] !== "") e.setAttribute(k, at[k]); e.append(...kids.filter(Boolean)); return e; };
  const time = (t) => new Date(t * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false }), many = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`, cut = (t, n) => (t.length > n ? t.slice(0, n - 1).trim() + "…" : t);
  const HOW = { again: "the same words again", question: "a question about it", seen: "the words stood there", found: "found there", offered: "opened from there", name: "the same words", subject: "the same subject", next: "right after it", chat: "said in the same chat", known: "known to belong together", later: "found its place later" };
  const text = (s) => (s.hidden ? "Not shown: a word of your list" : s.text || s.surface), own = (s) => s.kind === "search" || s.kind === "ask", chip = (t, f, c = "chip") => el("button", { type: "button", className: c, textContent: t, onclick: f });
  let d = null, day = /^\d{4}-\d\d-\d\d$/.test(location.hash.slice(1)) ? location.hash.slice(1) : "", priv = false, last = "", at = "", busy = false, growing = 0, by = new Map(), lineOf = new Map(), all = []; const open = new Set();
  const fail = (e) => { $("msg").textContent = say(e); };
  async function load(quiet) {
    try { const n = await post("/api/observer/view", { day, private: priv }), s = JSON.stringify([n.lines, n.pieces, n.days, n.on, n.stands, n.before]); $("msg").textContent = ""; if (quiet && (s === last || busy || growing)) return; d = n; last = s; draw(!quiet); } catch (e) { fail(e); }
  }
  const back = (s) => { const w = [], seen = new Set(); for (let x = s; x && !seen.has(x.id); x = by.get(x.parent)) { w.push(x); seen.add(x.id); } return w; };

  // ---------------------------------------------------------- what belongs together
  const name = (id) => { const p = d.pieces.pieces.find((x) => x.id === id); return !p ? "" : p.hidden ? "Not shown" : p.name; };
  const short = (s) => name(d.pieces.of[s.id]) || (s.hidden ? "Not shown" : d.pieces.label[s.id] || s.surface);
  const cap = (t) => t.slice(0, 1).toUpperCase() + t.slice(1);
  const KIND = { ask: "question", search: "search", video: "video", chat: "chat page", page: "page" };
  const STAND = { idea: "an idea", reading: "reading about it", comparing: "comparing", decided: "decided", being_made: "being made", tried: "tried", done: "done", left: "left" };
  const change = async (body, said, undo) => { const r = await post("/api/observer/piece", body); await load(); note(said, undo && (async () => { await post("/api/observer/piece", undo(r)); await load(); })); };
  function into(s) {               // where a step belongs, in the person's words
    const sel = el("select", { aria: { label: `Where "${cut(short(s), 40)}" belongs` } }, el("option", { value: "", textContent: "Belongs to nothing" }), ...d.pieces.others.map((o) => el("option", { value: o.id, textContent: o.name })), el("option", { value: "+", textContent: "Something new…" })), was = d.pieces.of[s.id] || "";
    sel.value = was; sel.onfocus = () => { busy = true; }; sel.onblur = () => { busy = false; };
    sel.onchange = () => { const go = (b) => { busy = false; change({ step: s.id, ...b }, "Moved. Your word stays.", () => ({ step: s.id, piece: was })).catch(fail); }; sel.value === "+" ? sel.replaceWith(line("What is it?", "", (v) => go({ name: v }))) : go({ piece: sel.value }); };
    return sel;
  }
  function line(ask, had, done) {
    busy = true; const i = el("input", { value: had, maxLength: 60, placeholder: ask, aria: { label: ask } });
    i.onkeydown = (e) => { if (e.key === "Enter" && i.value.trim()) { e.preventDefault(); done(i.value.trim()); } if (e.key === "Escape") { e.stopPropagation(); busy = false; draw(); } }; setTimeout(() => i.focus()); return i;
  }
  function pieces() {
    const P = d.pieces, big = P.pieces.filter((p) => p.steps.length > 1), once = P.pieces.filter((p) => p.steps.length === 1), step = (id) => by.get(id);
    const sec = $("pieces"); if (!all.length) return sec.replaceChildren();
    const look = (id) => chip(short2(step(id)), () => { pick(id); $("stage").scrollIntoView({ behavior: "smooth", block: "start" }); }, "link"), short2 = (s) => (s.hidden ? "Not shown" : P.label[s.id] || s.surface);
    const card = (p) => {
      const h = el("h2", { textContent: p.hidden ? "Not shown: a word of your list" : p.name, className: p.by === "laptop" ? "guess" : "" }), facts = Object.keys(KIND).filter((k) => p.kinds[k]).map((k) => `${p.kinds[k]} ${p.kinds[k] === 1 ? KIND[k] : KIND[k] + (k === "search" ? "es" : "s")}`).join(", ");
      const own1 = p.steps.map(step).filter(Boolean), typed = own1.filter(own), told = [...new Set((typed.length ? typed : own1).map(short2))].slice(0, 6);
      const file = Array.isArray(p.file) && p.file.length
        ? el("details", { className: "w" }, el("summary", { textContent: `The case file: what its story was, ${p.file.length} day${p.file.length === 1 ? "" : "s"}` }),
            el("ol", { className: "steps" }, ...p.file.map((f) => el("li", {}, el("small", { textContent: `${f.day}${f.evidence ? ` · ${f.evidence} backed` : ""}` }), el("span", { textContent: " " + cut(f.said || "", 90) }), f.change ? el("small", { textContent: ` — ${cut(f.change, 60)}` }) : ""))))
        : "";
      const st = (d.stands || {})[p.id], shown = st && st.by !== "you" && st.step && by.get(st.step) ? look(st.step) : "",
        show = st ? el("p", { className: "w" }, `${st.by === "you" ? "You said it is" : "Where it stands:"} ${STAND[st.state]}`, st.by !== "you" && shown ? el("small", { textContent: " — shown by " }) : "", st.by !== "you" ? shown : "", st.quiet ? el("small", { textContent: "; no step for three weeks" }) : "") : "",
        was = (d.before || {})[p.id] || [], again = was.length ? el("p", { className: "w" }, "Started before: ", ...was.flatMap((e, i) => [i ? el("small", { textContent: "; " }) : "", el("b", { textContent: e.name || "an earlier one" }), el("small", { textContent: ` (${STAND[e.state] || "not read"}${e.decided ? `, decided then: “${cut(e.decided, 50)}”` : ""}${e.out ? ", something came out" : ""})` })])) : "",
        circles = st && (st.circles.again || st.circles.after_deciding || st.circles.lessons_without_trying) ? el("p", { className: "w", textContent: [st.circles.again ? `the same question ${st.circles.again} time${st.circles.again === 1 ? "" : "s"} again` : "", st.circles.after_deciding ? `comparing again after deciding ${st.circles.after_deciding} time${st.circles.after_deciding === 1 ? "" : "s"}` : "", st.circles.lessons_without_trying ? `${st.circles.lessons_without_trying} lesson${st.circles.lessons_without_trying === 1 ? "" : "s"} after deciding, no hands-on practice` : ""].filter(Boolean).join("; ") }) : "",
        story = st && (st.story.length > 1 || st.fed.length || st.out.length) ? el("div", { className: "w" }, st.fed.length ? el("p", { textContent: "Fed by: " + st.fed.map((f) => f.text ? `“${cut(f.text, 60)}”` : "an earlier step").join(", ") }) : "", st.out.length ? el("p", { textContent: "What came out: " + [...new Set(st.out.map((e) => STAND[e.state]))].join(", ") }) : "", st.story.length > 1 ? el("p", { textContent: "How it went: " + st.story.slice(1).map((e) => `${STAND[e.state]} at ${time(e.at)}`).join(", ") }) : "") : "";
      const more = el("details", { open: open.has(p.id), ontoggle: (e) => { e.target.open ? open.add(p.id) : open.delete(p.id); } }, el("summary", { textContent: `All ${p.steps.length} steps` }), el("ol", { className: "steps" }, ...own1.map((s) => el("li", {}, el("small", { textContent: `${time(s.at)} ${s.surface}` }), look(s.id), into(s)))), story);
      const same = P.others.filter((o) => o.id !== p.id), acts = el("div", { className: "acts" }, p.hidden ? "" : chip("Where it stands…", (e) => { busy = true; const sel = el("select", { aria: { label: "Where it stands" } }, el("option", { value: "", textContent: "What the steps say" }), ...Object.keys(STAND).map((k) => el("option", { value: k, textContent: STAND[k], selected: st && st.by === "you" && st.state === k }))); sel.onchange = () => { busy = false; post("/api/observer/stand", { piece: p.id, state: sel.value }).then((r) => load().then(() => note("Set. Your word stays.", () => post("/api/observer/stand", { piece: p.id, state: r.was }).then(load)))).catch(fail); }; e.target.replaceWith(sel); sel.focus(); }, "link"), p.hidden ? "" : chip("Rename", () => h.replaceWith(line("Your name for it", p.name, (v) => { busy = false; change({ piece: p.id, name: v }, "Renamed.", (x) => ({ piece: p.id, name: x.was })).catch(fail); })), "link"),
        same.length ? chip("Same as…", (e) => { busy = true; const sel = el("select", { aria: { label: "It is the same as" } }, el("option", { value: "", textContent: "It is the same as…" }), ...same.map((o) => el("option", { value: o.id, textContent: o.name }))); sel.onchange = () => { busy = false; if (sel.value) change({ piece: p.id, into: sel.value }, "Joined.", (x) => ({ piece: p.id, steps: x.steps })).catch(fail); }; e.target.replaceWith(sel); sel.focus(); }, "link") : "");
      return el("article", { className: "piece" }, h, p.what ? el("p", { className: "what", textContent: p.what }) : "", show, again, file, circles, el("p", { className: "w", textContent: `${facts}. ${time(p.start)} to ${time(p.end)}` + (p.days > 1 ? `, on ${p.days} days so far` : "") }), told.length > 1 ? el("p", { textContent: cap(told.join(", ")) + (typed.length > told.length ? " and more" : "") }) : "", more, acts);
    };
    const rest = [...once.map((p) => p.steps[0]), ...P.loose].map(step).filter(Boolean);
    sec.replaceChildren(el("div", { className: "grid" }, ...big.map(card)), rest.length ? el("details", { className: "rest", open: open.has("rest"), ontoggle: (e) => { e.target.open ? open.add("rest") : open.delete("rest"); } }, el("summary", { textContent: `Looked at once, belongs to nothing larger: ${rest.length}` }), el("ol", { className: "steps" }, ...rest.map((s) => el("li", {}, el("small", { textContent: `${time(s.at)} ${s.surface}` }), look(s.id), into(s))))) : "",
      P.waiting ? el("p", { className: "w", textContent: `${many(P.waiting, "step")} not sorted yet. New ones are sorted together every ten minutes or so, to save requests.` }) : "");
  }

  function tree() {
    const gap = 40, row = 74, top = 66, left = 46, place = new Map(), lanes = [], g = sv("svg", { role: "group", "aria-label": `${many(d.lines.length, "line")} with ${many(all.length, "step")}` }), nth = new Map(all.map((s, i) => [s.id, i]));
    const lines = d.lines.map((l) => ({ ...l, steps: l.steps.filter((s) => nth.has(s.id)) })).filter((l) => l.steps.length).sort((a, b) => nth.get(a.steps[0].id) - nth.get(b.steps[0].id));
    let wide = 0;
    for (const l of lines) {
      const a = left + nth.get(l.steps[0].id) * gap, said = cut(short(l.steps[0]), 30), z = Math.max(left + nth.get(l.steps[l.steps.length - 1].id) * gap, a + said.length * 9.0 + 28), from = by.get(l.steps[0].parent), near = from && place.has(from.id) ? place.get(from.id)[2] : 0;
      let k = -1; for (let j = near ? near : 0; j < lanes.length; j++) if (lanes[j] < a - 28) { k = j; break; } if (k < 0) { k = lanes.findIndex((e) => e < a - 28); if (k < 0) k = lanes.length; }
      lanes[k] = z; l.said = said; l.y = top + k * row; wide = Math.max(wide, z); for (const s of l.steps) place.set(s.id, [left + nth.get(s.id) * gap, l.y, k]);
    }
    const W = Math.max(wide + 60, 320), baseH = top + lanes.length * row + 24, H = Math.max(baseH, $("tree").clientHeight + 2, 360); g.setAttribute("width", W); g.setAttribute("height", H); g.setAttribute("viewBox", `0 0 ${W} ${H}`); g.dataset.baseH = String(baseH); g.dataset.w = String(W);
    let hr = "", lastLx = -999; all.forEach((s, i) => { const h = new Date(s.at * 1000).getHours(); if (h === hr) return; hr = h; const x = left + i * gap, lx = x - (i ? gap / 2 - 7 : 6); if (i) g.append(sv("line", { x1: x - gap / 2, x2: x - gap / 2, y1: 0, y2: H, class: "late", "data-n": i })); if (lx - lastLx >= 46) { const t = sv("text", { x: lx, y: 20, class: "hr late", "data-n": i }); t.textContent = time(s.at); g.append(t); lastLx = lx; } });
    for (const s of all) { const p = place.get(s.parent), [x, y] = place.get(s.id); if (!p) continue; const dx = x - p[0], c = p[1] === y ? (dx > gap * 1.5 ? `M${p[0]} ${y}Q${(p[0] + x) / 2} ${y + 22} ${x} ${y}` : `M${p[0]} ${y}L${x} ${y}`) : `M${p[0]} ${p[1]}C${p[0] + Math.min(34, dx * 0.6)} ${p[1]} ${x - Math.min(60, dx * 0.7)} ${y} ${x} ${y}`; g.append(sv("path", { d: c, class: ["late", s.sure === "maybe" ? "maybe" : "", s.move === "jump" ? "jump" : ""].join(" ").trim(), "data-to": s.id, "data-n": nth.get(s.id) })); }
    // Collect all candidate labels per row, sort by x, and clip/skip against the NEXT label on the same row (zero overlap!)
    const rowLabels = new Map();
    const pushLbl = (y, x, str, n, primary) => { if (!rowLabels.has(y)) rowLabels.set(y, []); rowLabels.get(y).push({ x, str, n, primary }); };
    for (const l of lines) {
      pushLbl(l.y, place.get(l.steps[0].id)[0] - 7, l.said, nth.get(l.steps[0].id), true);
      let on = d.pieces.of[l.steps[0].id];
      for (const s of l.steps.slice(1)) { const p = d.pieces.of[s.id]; if (!p || p === on) continue; on = p; pushLbl(l.y, place.get(s.id)[0] - 7, cut(name(p), 28), nth.get(s.id), false); }
    }
    for (const [y, list] of rowLabels) {
      list.sort((a, b) => a.x - b.x);
      let prevEnd = -999;
      for (let idx = 0; idx < list.length; idx++) {
        const cur = list[idx], nxt = list[idx + 1];
        if (cur.x < prevEnd + 18) continue;
        const maxPx = nxt ? (nxt.x - cur.x - 20) : 9999;
        const maxCh = Math.floor(maxPx / 9.0);
        if (maxCh < (cur.primary ? 6 : 8)) continue;
        const shown = cur.str.length > maxCh ? cut(cur.str, maxCh) : cur.str;
        const t = sv("text", { x: cur.x, y: y - 16, class: "late", "data-n": cur.n }); t.textContent = shown; g.append(t);
        prevEnd = cur.x + shown.length * 9.0;
      }
    }
    for (const s of all) { const [x, y] = place.get(s.id), tip = sv("title"); tip.textContent = `${time(s.at)} ${text(s)}`; const e = sv("g", { class: `pt late${own(s) ? " own" : ""}${s.parent ? "" : " new"}`, tabindex: "0", role: "button", "aria-label": `${time(s.at)} ${text(s)}`, "data-id": s.id, "data-n": nth.get(s.id) }, tip, sv("rect", { x: x - gap / 2, y: y - 18, width: gap, height: 36 }), sv("circle", { cx: x, cy: y, r: 7 })); e.onclick = () => pick(s.id); e.onkeydown = (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); pick(s.id); } else if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") { ev.preventDefault(); const n = all[nth.get(s.id) + (ev.key === "ArrowRight" ? 1 : -1)]; if (n) { pick(n.id); g.querySelector(`[data-id="${CSS.escape(n.id)}"]`).focus(); } } }; g.append(e); }
    $("tree").replaceChildren(g);
    syncLines();
  }
  function syncLines() {
    const svg = $("tree").firstElementChild; if (!svg || !svg.dataset.baseH) return;
    const h = Math.max(+svg.dataset.baseH, $("tree").clientHeight + 4, ($("side") && $("side").offsetHeight) || 0);
    if (+svg.getAttribute("height") === h) return;
    svg.setAttribute("height", h); svg.setAttribute("viewBox", `0 0 ${svg.dataset.w} ${h}`);
    for (const ln of svg.querySelectorAll("line")) ln.setAttribute("y2", h);
  }

  function pick(id) {
    at = id; busy = false; const s = by.get(id); if (!s) return side();
    const way = new Set(back(s).map((x) => x.id)); for (const e of $("tree").querySelectorAll(".pt")) { e.classList.toggle("at", e.dataset.id === id); e.classList.toggle("lit", way.has(e.dataset.id)); } for (const e of $("tree").querySelectorAll("path")) e.classList.toggle("lit", way.has(e.dataset.to));
    side();
  }
  function side() {
    const s = by.get(at), box = $("side"); if (!s) { box.replaceChildren(el("p", { className: "hint", textContent: "Press a point to see how you got there." })); return; }
    const l = lineOf.get(s.id), g = l && l.thought[0], way = back(s).reverse(), kids = all.filter((x) => x.parent === s.id), acts = el("div", { className: "acts" });
    if (!s.hidden && /^https?:/.test(s.url)) acts.append(el("a", { className: "chip main", href: s.url, target: "_blank", rel: "noopener noreferrer", textContent: "Go back there" }));
    if (!s.hidden && !priv) acts.append(chip("Keep for later", async (e) => { const b = e.target; try { await post("/api/focus/park", { text: s.text.slice(0, 200), source: "tree" }); b.textContent = "Parked"; b.disabled = true; note("Parked. It waits in Library, Parked."); } catch (x) { fail(x); } }));
    box.replaceChildren(el("p", { className: "w", textContent: `${time(s.at)}, ${s.hidden ? "not shown" : [own(s) ? (s.kind === "ask" ? "you asked" : "you searched") : s.kind === "video" ? "a video" : s.kind === "music" ? "music" : "a page", s.surface].filter(Boolean).join(", ")}` }), el("h2", { textContent: text(s) }), acts,
      el("h3", { textContent: way.length > 1 ? "How you got here" : "It starts here" }), way.length > 1 || s.from ? el("ol", { className: "way" }, ...(way[0].parent && way[0].from ? [el("li", {}, way[0].from, el("small", { textContent: "earlier" }))] : []), ...way.map((x, i) => el("li", { className: way[i + 1] && way[i + 1].sure === "maybe" ? "maybe" : "" }, x.id === s.id ? el("span", { textContent: text(x) }) : el("button", { type: "button", textContent: text(x), onclick: () => pick(x.id) }), el("small", { textContent: [time(x.at), x.parent ? (x.sure === "maybe" ? "perhaps " : "") + (HOW[x.bridge] || "came from it") + (x.words.length && /name|question/.test(x.bridge) ? ": " + x.words.join(", ") : "") + (x.sure === "you" ? ", your word" : "") : "new"].join(", ") })))) : el("p", { className: "hint", textContent: "Nothing before it explains it." }),
      kids.length ? el("h3", { textContent: "And then" }) : "", ...kids.map((x) => el("p", {}, chip(text(x), () => pick(x.id), "link"))),
      read(l, g), wrong(s));
    box.scrollTop = 0;
    syncLines();
  }
  // the line's readings: the strongest, how sure, and the runner-up (dhriti/readings.py)
  function read(l, g) {
    const rs = (l && l.readings) || [], r = rs[0];
    if (!r) return g && g.seems ? el("div", {}, el("h3", { textContent: "This line" }), g.by === "you" ? el("p", { textContent: g.seems }) : el("p", {}, el("em", { textContent: `Seems to be ${g.seems}.` }))) : "";
    return el("div", {}, el("h3", { textContent: "This line" }),
      el("p", {}, el("em", { textContent: `${r.yours ? "Your words: " : "Seems to be "}${r.text}.` }),
        el("small", { textContent: r.not_sure ? " not sure" : ` ${r.for}${r.for === 1 ? " step" : " steps"} for it${r.against ? `, ${r.against} against` : ""}` })),
      r.runner ? el("p", { className: "w", textContent: r.not_sure ? `Not sure: it could also be ${r.runner}.` : `Or: ${r.runner}.` }) : "");
  }
  function wrong(s) {
    const before = all.filter((b) => b.at < s.at).slice(-40).reverse(); if (!before.length) return "";
    const b = chip("That is not how I got here", () => { busy = true; const sel = el("select", { aria: { label: "Where it came from" } }, el("option", { value: "", textContent: "It was a new thought" }), ...before.map((x) => el("option", { value: x.id, textContent: `${time(x.at)} ${cut(text(x), 60)}`, selected: x.id === s.parent }))), was = s.parent;
      const set = async (parent) => { await post("/api/observer/correct", { id: s.id, parent }); busy = false; await load(); pick(s.id); };
      b.replaceWith(el("form", { onsubmit: async (e) => { e.preventDefault(); try { await set(sel.value); note("Changed. Your word stays.", () => set(was)); } catch (x) { fail(x); } } }, el("label", { className: "w", textContent: "It came from" }), sel, el("div", { className: "acts" }, el("button", { className: "chip main", textContent: "Save" }), chip("Cancel", () => { busy = false; side(); }, "link")))); sel.focus(); }, "link"); return b;
  }

  function grow() {                                   // the day once more, step by step
    clearInterval(growing); const box = $("tree"), svg = box.firstElementChild; if (!svg) return; let n = -1; box.classList.add("grow"); const late = [...svg.querySelectorAll("[data-n]")]; late.forEach((e) => e.classList.add("late")); box.scrollLeft = 0;
    const stop = () => { clearInterval(growing); growing = 0; box.classList.remove("grow"); $("grow").textContent = "Watch the day grow"; }, ms = Math.max(90, Math.min(600, 22000 / all.length)); $("grow").textContent = "Show all of it";
    growing = setInterval(() => { n++; if (n >= all.length) return stop(); for (const e of late) if (+e.dataset.n === n) e.classList.remove("late"); pick(all[n].id); const c = svg.querySelector(".pt.at circle"); if (c) { box.scrollLeft = Math.max(0, +c.getAttribute("cx") - box.clientWidth * 0.7); box.scrollTop = Math.max(0, +c.getAttribute("cy") - box.clientHeight * 0.7); } }, ms); $("grow").onclick = () => { stop(); $("grow").onclick = grow; };
  }
  // the ledger of what was guessed and what became of it (dhriti/helped.py); counts only
  const LEDGER = {
    kept: (n) => `${n} held up`, not_it: (n) => `${n} ${n === 1 ? "was" : "were"} not it`, yours: (n) => `${n} in your own words`,
    open: (n) => `${n} still open`, nothing: (n) => `${n} came to nothing`, answered: (n) => `${n} answered`, passed: (n) => `${n} passed over`,
    right: (n) => `${n} right`, wrong: (n) => `${n} wrong`,
  };
  function helped(h) {
    const bits = (o) => Object.entries(o || {}).filter(([, n]) => n > 0).map(([k, n]) => LEDGER[k] && LEDGER[k](n)).filter(Boolean).join(", ");
    if (!h || !h.sentence) return "";
    const parts = [["sentences", bits(h.sentence)], ["questions", bits(h.ask)], ["marks", bits(h.mark)]].filter(([, t]) => t);
    return parts.length ? `Of Dhriti's guesses this week — ${parts.map(([name, t]) => `${name}: ${t}`).join("; ")}.` : "";
  }
  // today's requests: what left the laptop, by part, and how many were answered without asking (dhriti/caching.py)
  const PART = { links: "links", chats: "chat readings", sentence: "sentences", works: "grouping", goal: "goal checks", safety: "safety checks", videos: "video sorting" };
  function asking(a) {
    if (!a || !a.all) return "";
    const bits = Object.entries(a.parts || {}).filter(([, v]) => v.n > 0).map(([k, v]) => `${PART[k] || k} ${v.n}`).join(", ");
    const cached = Object.values(a.parts || {}).reduce((n, v) => n + (v.cached || 0), 0);
    const left = a.left && a.left[0] != null ? ` ${a.left[0]} of ${a.left[1]} left on the large model for the rest of today.` : "";
    return `Asked online today — ${many(a.all, "request")}${bits ? `: ${bits}` : ""}${cached ? `, ${cached} answered without asking again` : ""}.${left}`;
  }
  function draw(fresh) {
    const k = d.days.indexOf(d.day), go = (x) => { day = x; at = ""; clearInterval(growing); growing = 0; $("tree").classList.remove("grow"); history.replaceState(null, "", "#" + x); load(); };
    $("day").textContent = new Date(d.day + "T12:00").toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "long" }); $("prev").disabled = k <= 0; $("next").disabled = k < 0 || k >= d.days.length - 1; $("prev").onclick = () => go(d.days[k - 1]); $("next").onclick = () => go(d.days[k + 1]);
    lineOf = new Map(); by = new Map(); all = d.lines.flatMap((l) => l.steps.map((s) => { lineOf.set(s.id, l); return s; })).filter((s) => s.kind !== "music").sort((a, b) => a.at - b.at); for (const s of all) by.set(s.id, s);
    const some = all.length > 0, off = all.filter((s) => s.move === "jump").length, typed = all.filter(own).length;
    const offNote = () => {
      if (d.observer_on === false && d.record_on === false) return ["No tree grows because ", el("a", { className: "link", href: "/tester#feat-observer", textContent: "Notice what comes back (Observer)" }), " and ", el("a", { className: "link", href: "/tester#feat-full_record", textContent: "The full record" }), " are switched off."];
      if (d.observer_on === true && d.record_on === false) return ["No tree grows because ", el("a", { className: "link", href: "/tester#feat-full_record", textContent: "The full record" }), " is switched off — the observer needs it to watch what you do."];
      return ["No tree grows because ", el("a", { className: "link", href: "/tester#feat-observer", textContent: "Notice what comes back (Observer)" }), " is switched off."];
    };
    $("sum").replaceChildren(...(
      !d.on
        ? offNote()
        : [!some ? "Nothing was noticed on this day." : `${many(all.length, "step")}, ${typed} of them typed by you.` + (off ? ` ${off === 1 ? "Once" : off === 2 ? "Twice" : off + " times"} you went off to something else.` : "")]
    ));
    $("helped").hidden = !(d.day === d.days[d.days.length - 1] || k < 0); $("helped").textContent = $("helped").hidden ? "" : helped(d.helped);
    $("asking").hidden = $("helped").hidden; $("asking").textContent = $("asking").hidden ? "" : asking(d.asking);
    $("chips").replaceChildren(some ? el("button", { type: "button", className: "chip", id: "grow", textContent: "Watch the day grow", onclick: grow }) : "", chip(priv ? "Show ordinary windows" : "Show private windows", () => { priv = !priv; at = ""; load(); }, "link"));
    $("stage").hidden = $("legend").hidden = $("treeh").hidden = !some; pieces(); if (!some) return; const sl = $("tree").scrollLeft, st = $("tree").scrollTop; tree(); if (!by.has(at)) at = all[all.length - 1].id; pick(at); if (fresh) $("tree").scrollLeft = 1e6; else { $("tree").scrollLeft = sl; $("tree").scrollTop = st; }
  }
  window.addEventListener("hashchange", () => { const h = location.hash.slice(1); if (/^\d{4}-\d\d-\d\d$/.test(h) && h !== day) { day = h; at = ""; load(); } });
  load(); setInterval(() => { if (!document.hidden) load(true); }, 30000);
})();
