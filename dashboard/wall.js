/* The opening page: the time of day, one true sentence about today, a way in, and a painting that changes by the day. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id), { get, post, el, store } = window.Dhriti;
  const now = new Date(), h = now.getHours();
  $("hello").textContent = now.toLocaleDateString(undefined, { weekday: "long" }) + (h < 5 ? " night" : h < 12 ? " morning" : h < 17 ? " afternoon" : h < 22 ? " evening" : " night");
  const long = (s) => { const m = Math.round(s / 60), a = Math.floor(m / 60), b = m % 60; return [a ? `${a} hour${a === 1 ? "" : "s"}` : "", b ? `${b} minute${b === 1 ? "" : "s"}` : ""].filter(Boolean).join(" and "); };
  (async () => {
    try {
      const d = await post("/api/screen/day", { day: "" }), p = d.parts, made = p.make, bits = [];
      if (made >= 60) bits.push(`${long(made)} in an editor or document`); if (p.join >= 60) bits.push(`${long(p.join)} asking and talking`); if (p.watch >= 60) bits.push(`${long(p.watch)} watching and reading`);
      const open = d.goals.length, done = d.finished.length;
      $("line").textContent = [bits.length ? "Today so far: " + bits.join(", ").replace(/, ([^,]*)$/, " and $1") + "." : d.on ? "Nothing recorded yet today." : "", open ? (open === 1 ? `One goal is open: ${d.goals[0].text}.` : `${["", "", "Two", "Three", "Four", "Five"][open] || open} goals are open, first: ${d.goals[0].text}.`) : done ? `${done === 1 ? "One goal is" : done + " goals are"} finished and none is open.` : "No goal is set."].filter(Boolean).join(" ");
      const t = [...d.threads].filter((x) => x.count >= 2 && x.flag !== "gone" && x.open).sort((a, b) => b.end - a.end)[0];
      if (t) { const b = $("thread"); b.hidden = false; b.dataset.dhritiGo = t.open; b.title = t.title || t.path[t.path.length - 1] || t.name; }
    } catch (e) { $("line").textContent = "Dhriti does not answer yet. After a start it takes about a minute."; }
  })();

  const SAID = [["Our life is frittered away by detail.", "Henry David Thoreau, Walden"], ["My experience is what I agree to attend to.", "William James, The Principles of Psychology"], ["Such as are thy habitual thoughts, such also will be the character of thy mind; for the soul is dyed by the thoughts.", "Marcus Aurelius, Meditations, translated by George Long"],
    ["It is not that we have a short time to live, but that we waste a lot of it.", "Seneca, On the Shortness of Life"], ["Simplicity is prerequisite for reliability.", "Edsger W. Dijkstra"], ["Attention is the rarest and purest form of generosity.", "Simone Weil, in a letter"]];
  const nth = Math.floor((now - new Date(now.getFullYear(), 0, 0)) / 864e5), own = (store("dhriti_quotes_own") || []).map((q) => [q.text, q.author || ""]), all = own.length ? own : SAID, [text, by] = all[nth % all.length];
  $("saying").hidden = store("dhriti_quote_off") === true; $("saying").querySelector("blockquote").textContent = text; $("saying").querySelector("figcaption").textContent = by;

  (async () => {
    const mine = await get("/api/gallery/images").then((d) => (d.images || []).map((x) => ({ id: "mine:" + (x.filename || x.name || x.url), url: x.url, title: (x.title || x.filename || x.name || "").replace(/\.\w+$/, "").replace(/_?\d{9,}$/, "").replace(/_+/g, " ").trim(), by: "" }))).catch(() => []);
    const ours = await fetch("/art/paintings.json").then((r) => r.json()).then((a) => a.map((x) => ({ ...x, url: `/art/${x.id}.jpg` }))).catch(() => []);
    const every = [...ours, ...mine], pick = store("dhriti_art") || {}, set = every.filter((x) => (pick.from === "mine" ? x.id.startsWith("mine:") : pick.from === "ours" ? !x.id.startsWith("mine:") : true)), pool = set.length ? set : every;
    if (!pool.length) return;
    let i = pick.keep ? Math.max(0, pool.findIndex((x) => x.id === pick.keep)) : nth % pool.length;
    const hang = () => { const x = pool[i], im = $("art"); im.classList.remove("in"); im.onload = () => im.classList.add("in"); im.src = x.url; im.alt = [x.title, x.by].filter(Boolean).join(", "); $("label").replaceChildren(el("em", { textContent: x.title }), [x.by && ", " + x.by, x.year && ", " + x.year].filter(Boolean).join("")); };
    hang(); $("next").hidden = pool.length < 2;
    $("next").onclick = () => { i = (i + 1) % pool.length; hang(); if (pick.keep) store("dhriti_art", { ...pick, keep: pool[i].id }); };
  })();
  document.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target === document.body) location.href = "/day"; });
})();
