/* record.js: what you did, word for word, next to what Dhriti made of it (dhriti/record.py). */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const mk = (tag, props, ...kids) => { const { aria = {}, ...p } = props || {}, e = Object.assign(document.createElement(tag), p); for (const k in aria) e.setAttribute("aria-" + k, aria[k]); e.append(...kids.filter(Boolean)); return e; };
  const api = async (path, body) => {
    const r = await fetch("/api/" + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || "Dhriti did not answer (" + r.status + ")");
    return j;
  };
  const fail = (e) => { $("msg").textContent = e.name === "TypeError" ? "Dhriti's background program is not running." : e.message; };
  const time = (t) => new Date(t * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false });
  const took = (s) => (s >= 60 ? `${Math.round(s / 60)} min in front` : s >= 1 ? `${Math.round(s)} s in front` : "");
  const WHAT = { subject: "Subject", kind: "Performer or Audience", "led here": "What led here", goal: "Goal", sentence: "In a sentence", block: "Block check" };
  const WHO = { laptop: "this laptop", groq: "Groq", browser: "the browser saw the click", list: "your block list", you: "you" };
  const KIND = { raw: "Everything you typed", moves: "Where you went", all: "What Dhriti read", said: "Searches and AI questions", page: "Pages and videos", private: "Private windows", wrong: "Marked wrong" };
  const typed = (i) => /^(search|chat|site search)$/.test(i.surface);
  const fits = { raw: () => false, moves: () => false, all: () => true, said: typed, page: (i) => !typed(i), private: (i) => i.private, wrong: (i) => i.verdict === "wrong" };
  let d = null, day = /^\d{4}-\d\d-\d\d$/.test(location.hash.slice(1)) ? location.hash.slice(1) : "", show = "raw", last = "";
  const open = new Set();
  async function load(quiet) {
    try {
      const n = await api("record/day", { day }), s = JSON.stringify(n);
      $("msg").textContent = "";
      if (quiet && (s === last || (document.activeElement && document.activeElement.tagName === "INPUT"))) return;
      d = n; last = s; draw();
    } catch (e) { fail(e); }
  }
  const act = async (path, body) => { try { await api(path, body); await load(); } catch (e) { fail(e); } };
  function draw() {
    const k = d.days.indexOf(d.day), go = (x) => { day = x; load(); };
    $("day").textContent = new Date(d.day + "T12:00").toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
    $("prev").disabled = k <= 0; $("next").disabled = k < 0 || k >= d.days.length - 1; $("prev").onclick = () => go(d.days[k - 1]); $("next").onclick = () => go(d.days[k + 1]);
    const t = d.items.filter(typed).length, s = d.score;
    $("sum").textContent = d.typed.length || d.items.length ? (d.typed.length ? `${d.typed.length} texts typed and sent, the last at ${time(d.typed[d.typed.length - 1].at)}. ` : "Nothing typed and sent yet. ") + `${t} searches and AI questions, ${d.items.length - t} pages and videos.` + (s.right + s.wrong ? ` You marked ${s.right} right and ${s.wrong} wrong so far.` : "") : d.on ? "Nothing recorded on this day." : "The record is switched off.";
    if (d.history) $("sum").textContent += ` The browsers' own history has ${d.history} visits on this day` + (d.missed ? `, with ${d.missed} searches the recorder missed.` : ", and no search the recorder missed.");
    $("chips").replaceChildren(...Object.keys(KIND).map((x) => mk("button", { type: "button", className: "chip", aria: { pressed: String(show === x) }, textContent: `${KIND[x]} ${x === "raw" ? d.typed.length : x === "moves" ? d.moves.length : d.items.filter(fits[x]).length}`, onclick: () => { show = x; draw(); } })));
    $("on").textContent = d.on ? "Stop recording" : "Start recording"; $("on").onclick = () => act("tester/feature", { id: "full_record", level: d.on ? "off" : "on" });
    $("priv").textContent = d.private ? "Stop recording private windows" : "Record private windows too"; $("priv").onclick = () => act("tester/feature", { id: "record_private", level: d.private ? "off" : "on" });
    $("wipep").onclick = () => confirm("Delete everything recorded from private windows, on every day? This cannot be undone.") && act("record/forget", { private: true });
    $("wipe").onclick = () => confirm("Delete the whole record, every day? This cannot be undone.") && act("record/forget", { all: true });
    $("end").onclick = async () => { if (!confirm("Finish the teaching? This deletes the whole record, the copied browser history, your saved AI chats, the trail, the observer's notebook and the list of places Dhriti only watched, also from the daily copies, and stops recording. This cannot be undone.")) return; try { const r = await api("record/finish", { sure: true }); await load(); $("msg").textContent = `Deleted: ${r.record} lines of the record, ${r.chats || 0} of the chats, ${r.trail || 0} of the trail, and out of ${r.copies} daily copies. Recording is off.`; } catch (e) { fail(e); } };
    $("list").replaceChildren(...(show === "raw" ? d.typed.slice().reverse().map(raw) : show === "moves" ? d.moves.slice(-400).reverse().map(moved) : []), ...d.items.filter(fits[show]).reverse().map(item));
    if (!$("list").childNodes.length) $("list").append(mk("p", { className: "none" }, !d.on ? "Recording is switched off, so nothing new appears here. Turn it on below, or see " : show === "wrong" ? "You marked nothing wrong on this day." : show === "private" && !d.private ? "Private windows are not recorded. Turn the switch on below, or see " : `Nothing under "${KIND[show]}" on this day.` + (d.typed.length && show !== "raw" ? " What you typed is under the first button." : ""), (!d.on || (show === "private" && !d.private)) ? mk("a", { className: "link", href: "/guide#privacy-modes", textContent: "Privacy & Modes" }) : "", (!d.on || (show === "private" && !d.private)) ? "." : ""));
  }
  const from = (i) => (i.led || []).length ? mk("details", { open: open.has(i.id + "led"), ontoggle: (e) => { e.target.open ? open.add(i.id + "led") : open.delete(i.id + "led"); } }, mk("summary", { textContent: "Where the words stood before" }), ...i.led.map((t) => mk("p", { textContent: t }))) : null;
  const where = (u) => { try { const x = new URL(u); return x.hostname.replace(/^www\./, "") + (x.pathname.length > 1 ? decodeURIComponent(x.pathname).slice(0, 60) : ""); } catch (_) { return ""; } };
  function moved(i) {
    const src = mk("p", { className: "src" }, i.private ? mk("span", { className: "pv", textContent: "Private window. " }) : null, [i.browser, i.how, i.by, (i.detail || {}).kind, (i.detail || {}).under && "under \"" + i.detail.under + "\""].filter(Boolean).join(", "));
    const h = mk("h2", { textContent: i.hidden ? "Saved. Words not shown here" : (i.how === "clicked" ? i.label : i.title) || where(i.url) || i.how });
    const to = i.hidden ? "" : [i.url && (i.how === "clicked" ? "leads to " : "") + where(i.url), i.came && i.came !== i.url && (i.how === "clicked" ? "on " : "from ") + where(i.came)].filter(Boolean).join(", ");
    return mk("article", { className: "it" }, mk("span", { className: "at", textContent: time(i.at) }), mk("div", { className: "you" }, src, h, to ? mk("p", { className: "src", textContent: to }) : null, (i.detail || {}).description ? mk("p", { textContent: i.detail.description.slice(0, 220) }) : null, from(i)),
      mk("div", { className: "fix" }, mk("button", { type: "button", className: "link", textContent: "Delete", onclick: () => act("record/forget", { id: i.id }) })));
  }
  const HOW = { Enter: "sent with Enter", button: "sent with a button", form: "sent with a form", "seen in the chat": "seen in the chat", address: "searched from the address bar or a link" };
  function raw(i) {
    const src = mk("p", { className: "src" }, i.private ? mk("span", { className: "pv", textContent: "Private window. " }) : null, [i.browser, i.place, HOW[i.how]].filter(Boolean).join(", "));
    const h = mk("h2", { textContent: i.hidden ? `Saved in full, ${i.size} characters. Words not shown here` : i.text });
    if (i.text.length > 420) { h.onclick = () => h.classList.toggle("all"); h.style.cursor = "pointer"; h.title = "Show all or less"; }
    const back = i.after ? mk("details", { open: open.has(i.id), ontoggle: (e) => { e.target.open ? open.add(i.id) : open.delete(i.id); } }, mk("summary", { textContent: `What came back, ${i.kept} characters` }), mk("p", { textContent: i.after })) : i.kept ? mk("p", { className: "src", textContent: `What came back is saved, ${i.kept} characters, not shown here` }) : null;
    return mk("article", { className: "it" }, mk("span", { className: "at", textContent: time(i.at) }), mk("div", { className: "you" }, src, h, back, from(i)),
      mk("div", { className: "fix" }, mk("button", { type: "button", className: "link", textContent: "Delete", onclick: () => act("record/forget", { id: i.id }) })));
  }
  function item(i) {
    const src = mk("p", { className: "src" }, i.private ? mk("span", { className: "pv", textContent: "Private window. " }) : null, i.hidden ? i.blocked ? "Blocked" : i.marked ? "Opened, would have been blocked" : "Opened" : [i.place || (i.url && new URL(i.url).hostname), took(i.secs)].filter(Boolean).join(", "));
    const fold = (name, text) => text ? mk("details", { open: open.has(i.id + name), ontoggle: (e) => { e.target.open ? open.add(i.id + name) : open.delete(i.id + name); } }, mk("summary", { textContent: name }), mk("p", { textContent: text })) : null;
    const h = mk("h2", { textContent: i.hidden ? "Words not shown here" : i.text || i.title || i.url || "No words" });
    if (i.text.length > 420) { h.onclick = () => h.classList.toggle("all"); h.style.cursor = "pointer"; h.title = "Show all or less"; }
    const you = mk("div", { className: "you" }, src, h, i.text && i.title && i.title !== i.text ? mk("p", { className: "src", textContent: "Page: " + i.title }) : null, fold(i.surface === "search" ? "Google's AI answer" : "The answer", i.answer), fold(i.surface === "search" ? "What was found" : "First lines of the page", i.page));
    const read = mk("dl", {}, ...(i.steps.length ? i.steps.flatMap((s) => [mk("dt", { textContent: `${WHAT[s.what] || s.what}, by ${WHO[s.by] || s.by}` }), mk("dd", { textContent: s.said }, s.saw ? mk("small", { textContent: s.saw }) : null)]) : [mk("dd", { textContent: typed(i) || i.surface === "youtube" ? "Not read by Dhriti." : "Only recorded. Dhriti does not read pages for their subject." })]));
    const say = (verdict, said) => act("record/say", { id: i.id, verdict, said: said || "" });
    const chip = (v, t) => mk("button", { type: "button", className: "chip", textContent: t, aria: { pressed: String(i.verdict === v) }, onclick: () => say(i.verdict === v ? "" : v, i.said) });
    const why = i.verdict === "wrong" ? mk("input", { value: i.said, maxLength: 400, placeholder: "What was it really? (optional)", aria: { label: "What was it really" }, onchange: (e) => { const v = e.target.value; e.target.blur(); say("wrong", v); } }) : null;
    return mk("article", { className: "it" }, mk("span", { className: "at", textContent: time(i.at) }), you, read,
      mk("div", { className: "fix" }, i.steps.length ? chip("right", "Right") : null, i.steps.length ? chip("wrong", "Wrong") : null, why, mk("button", { type: "button", className: "link", textContent: "Delete", onclick: () => act("record/forget", { id: i.id }) })));
  }
  load(); setInterval(() => { if (!document.hidden) load(true); }, 10000);
})();
