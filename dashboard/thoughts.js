/* The day as a tree (dhriti/observer.py). Every line of thought is a branch; press a point to see how you got there. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id), { el, post, note, say } = window.Dhriti, NS = "http://www.w3.org/2000/svg";
  const sv = (tag, at, ...kids) => { const e = document.createElementNS(NS, tag); for (const k in at || {}) if (at[k] !== "") e.setAttribute(k, at[k]); e.append(...kids.filter(Boolean)); return e; };
  const time = (t) => new Date(t * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false }), many = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`, cut = (t, n) => (t.length > n ? t.slice(0, n - 1).trim() + "…" : t);
  const HOW = { again: "the same words again", question: "a question about it", seen: "the words stood there", found: "found there", offered: "opened from there", name: "the same words", quality: "the same quality", subject: "the same subject", next: "right after it", chat: "said in the same chat", known: "known to belong together", later: "found its place later" };
  const text = (s) => (s.hidden ? "Not shown: a word of your list" : s.text || s.surface), own = (s) => s.kind === "search" || s.kind === "ask", chip = (t, f, c = "chip") => el("button", { type: "button", className: c, textContent: t, onclick: f });
  let d = null, day = /^\d{4}-\d\d-\d\d$/.test(location.hash.slice(1)) ? location.hash.slice(1) : "", priv = false, last = "", at = "", busy = false, growing = 0, by = new Map(), lineOf = new Map(), all = [];
  const fail = (e) => { $("msg").textContent = say(e); };
  async function load(quiet) {
    try { const n = await post("/api/observer/view", { day, private: priv }), s = JSON.stringify([n.lines, n.days, n.on]); $("msg").textContent = ""; if (quiet && (s === last || busy || growing)) return; d = n; last = s; draw(!quiet); } catch (e) { fail(e); }
  }
  const back = (s) => { const w = [], seen = new Set(); for (let x = s; x && !seen.has(x.id); x = by.get(x.parent)) { w.push(x); seen.add(x.id); } return w; };

  function tree() {
    const gap = 40, row = 74, top = 66, left = 46, place = new Map(), lanes = [], g = sv("svg", { role: "group", "aria-label": `${many(d.lines.length, "line")} with ${many(all.length, "step")}` }), nth = new Map(all.map((s, i) => [s.id, i]));
    const lines = d.lines.map((l) => ({ ...l, steps: l.steps.filter((s) => nth.has(s.id)) })).filter((l) => l.steps.length).sort((a, b) => nth.get(a.steps[0].id) - nth.get(b.steps[0].id));
    let wide = 0;
    for (const l of lines) {
      const a = left + nth.get(l.steps[0].id) * gap, said = cut(text(l.steps[0]), l.steps.length > 1 ? 44 : 30), z = Math.max(left + nth.get(l.steps[l.steps.length - 1].id) * gap, a + said.length * 7.9), from = by.get(l.steps[0].parent), near = from && place.has(from.id) ? place.get(from.id)[2] : 0;
      let k = -1; for (let j = near ? near : 0; j < lanes.length; j++) if (lanes[j] < a - 24) { k = j; break; } if (k < 0) { k = lanes.findIndex((e) => e < a - 24); if (k < 0) k = lanes.length; }
      lanes[k] = z; l.said = said; l.y = top + k * row; wide = Math.max(wide, z); for (const s of l.steps) place.set(s.id, [left + nth.get(s.id) * gap, l.y, k]);
    }
    const W = Math.max(wide + 60, 320), H = top + lanes.length * row; g.setAttribute("width", W); g.setAttribute("height", H); g.setAttribute("viewBox", `0 0 ${W} ${H}`);
    let hr = ""; all.forEach((s, i) => { const h = new Date(s.at * 1000).getHours(); if (h === hr) return; hr = h; const x = left + i * gap; if (i) g.append(sv("line", { x1: x - gap / 2, x2: x - gap / 2, y1: 0, y2: H, class: "late", "data-n": i })); const t = sv("text", { x: x - (i ? gap / 2 - 7 : 6), y: 20, class: "hr late", "data-n": i }); t.textContent = time(s.at); g.append(t); });
    for (const s of all) { const p = place.get(s.parent), [x, y] = place.get(s.id); if (!p) continue; const dx = x - p[0], c = p[1] === y ? (dx > gap * 1.5 ? `M${p[0]} ${y}Q${(p[0] + x) / 2} ${y + 22} ${x} ${y}` : `M${p[0]} ${y}L${x} ${y}`) : `M${p[0]} ${p[1]}C${p[0] + Math.min(34, dx * 0.6)} ${p[1]} ${x - Math.min(60, dx * 0.7)} ${y} ${x} ${y}`; g.append(sv("path", { d: c, class: ["late", s.sure === "maybe" ? "maybe" : "", s.move === "jump" ? "jump" : ""].join(" ").trim(), "data-to": s.id, "data-n": nth.get(s.id) })); }
    for (const l of lines) { const t = sv("text", { x: place.get(l.steps[0].id)[0] - 7, y: l.y - 16, class: "late", "data-n": nth.get(l.steps[0].id) }); t.textContent = l.said; g.append(t); }
    for (const s of all) { const [x, y] = place.get(s.id), tip = sv("title"); tip.textContent = `${time(s.at)} ${text(s)}`; const e = sv("g", { class: `pt late${own(s) ? " own" : ""}${s.parent ? "" : " new"}`, tabindex: "0", role: "button", "aria-label": `${time(s.at)} ${text(s)}`, "data-id": s.id, "data-n": nth.get(s.id) }, tip, sv("rect", { x: x - gap / 2, y: y - 18, width: gap, height: 36 }), sv("circle", { cx: x, cy: y, r: 7 })); e.onclick = () => pick(s.id); e.onkeydown = (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); pick(s.id); } else if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") { ev.preventDefault(); const n = all[nth.get(s.id) + (ev.key === "ArrowRight" ? 1 : -1)]; if (n) { pick(n.id); g.querySelector(`[data-id="${CSS.escape(n.id)}"]`).focus(); } } }; g.append(e); }
    $("tree").replaceChildren(g);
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
      el("h3", { textContent: way.length > 1 ? "How you got here" : "It starts here" }), way.length > 1 || s.from ? el("ol", { className: "way" }, ...(way[0].parent && way[0].from ? [el("li", {}, way[0].from, el("small", { textContent: "earlier" }))] : []), ...way.map((x, i) => el("li", { className: way[i + 1] && way[i + 1].sure === "maybe" ? "maybe" : "" }, x.id === s.id ? el("span", { textContent: text(x) }) : el("button", { type: "button", textContent: text(x), onclick: () => pick(x.id) }), el("small", { textContent: [time(x.at), x.parent ? (x.sure === "maybe" ? "perhaps " : "") + (HOW[x.bridge] || "came from it") + (x.words.length && /name|quality|question/.test(x.bridge) ? ": " + x.words.join(", ") : "") + (x.sure === "you" ? ", your word" : "") : "new"].join(", ") })))) : el("p", { className: "hint", textContent: "Nothing before it explains it." }),
      kids.length ? el("h3", { textContent: "And then" }) : "", ...kids.map((x) => el("p", {}, chip(text(x), () => pick(x.id), "link"))),
      g && g.seems ? el("div", {}, el("h3", { textContent: "This line" }), g.by === "you" ? el("p", { textContent: g.seems }) : el("p", {}, el("em", { textContent: `Seems to be ${g.seems}.` }))) : "", wrong(s));
    box.scrollTop = 0;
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
  function draw(fresh) {
    const k = d.days.indexOf(d.day), go = (x) => { day = x; at = ""; clearInterval(growing); growing = 0; $("tree").classList.remove("grow"); history.replaceState(null, "", "#" + x); load(); };
    $("day").textContent = new Date(d.day + "T12:00").toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "long" }); $("prev").disabled = k <= 0; $("next").disabled = k < 0 || k >= d.days.length - 1; $("prev").onclick = () => go(d.days[k - 1]); $("next").onclick = () => go(d.days[k + 1]);
    lineOf = new Map(); by = new Map(); all = d.lines.flatMap((l) => l.steps.map((s) => { lineOf.set(s.id, l); return s; })).filter((s) => s.kind !== "music").sort((a, b) => a.at - b.at); for (const s of all) by.set(s.id, s);
    const some = all.length > 0, off = all.filter((s) => s.move === "jump").length, typed = all.filter(own).length;
    $("sum").textContent = !d.on ? "The observer is switched off, so no tree grows." : !some ? "Nothing was noticed on this day." : `${many(all.length, "step")}, ${typed} of them typed by you.` + (off ? ` ${off === 1 ? "Once" : off === 2 ? "Twice" : off + " times"} you went off to something else.` : "") ;
    $("chips").replaceChildren(some ? el("button", { type: "button", className: "chip", id: "grow", textContent: "Watch the day grow", onclick: grow }) : "", chip(priv ? "Show ordinary windows" : "Show private windows", () => { priv = !priv; at = ""; load(); }, "link"));
    $("stage").hidden = $("legend").hidden = !some; if (!some) return; const sl = $("tree").scrollLeft, st = $("tree").scrollTop; tree(); if (!by.has(at)) at = all[all.length - 1].id; pick(at); if (fresh) $("tree").scrollLeft = 1e6; else { $("tree").scrollLeft = sl; $("tree").scrollTop = st; }
  }
  window.addEventListener("hashchange", () => { const h = location.hash.slice(1); if (/^\d{4}-\d\d-\d\d$/.test(h) && h !== day) { day = h; at = ""; load(); } });
  load(); setInterval(() => { if (!document.hidden) load(true); }, 30000);
})();
