/* The opening page: the time of day, one true sentence about today, a way in, and a painting that changes by the day. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id), { post, el, store, art, sentences, other, onChange } = window.Dhriti;
  const now = new Date(), h = now.getHours();
  $("hello").textContent = now.toLocaleDateString(undefined, { weekday: "long" }) + (h < 5 ? " night" : h < 12 ? " morning" : h < 17 ? " afternoon" : h < 22 ? " evening" : " night");
  const long = (s) => { const m = Math.round(s / 60), a = Math.floor(m / 60), b = m % 60; return [a ? `${a} hour${a === 1 ? "" : "s"}` : "", b ? `${b} minute${b === 1 ? "" : "s"}` : ""].filter(Boolean).join(" and "); };
  async function today() {
    try {
      const d = await post("/api/screen/day", { day: "" }), p = d.parts, made = p.make, bits = [];
      if (made >= 60) bits.push(`${long(made)} in an editor or document`); if (p.join >= 60) bits.push(`${long(p.join)} asking and talking`); if (p.watch >= 60) bits.push(`${long(p.watch)} watching and reading`);
      const open = d.goals.length, done = d.finished.length;
      $("line").textContent = [bits.length ? "Today so far: " + bits.join(", ").replace(/, ([^,]*)$/, " and $1") + "." : d.on ? "Nothing recorded yet today." : "", open ? (open === 1 ? `One goal is open: ${d.goals[0].text}.` : `${["", "", "Two", "Three", "Four", "Five"][open] || open} goals are open, first: ${d.goals[0].text}.`) : done ? `${done === 1 ? "One goal is" : done + " goals are"} finished and none is open.` : "No goal is set."].filter(Boolean).join(" ");
      const t = [...d.threads].filter((x) => x.count >= 2 && x.flag !== "gone" && x.open).sort((a, b) => b.end - a.end)[0];
      if (t) { const b = $("thread"); b.hidden = false; b.dataset.dhritiGo = t.open; b.title = t.title || t.path[t.path.length - 1] || t.name; }
    } catch (e) { $("line").textContent = "Dhriti does not answer yet. After a start it takes about a minute."; }
  }
  today(); onChange(["goals", "plan", "settings"], today); setInterval(() => { if (!document.hidden) today(); }, 60000);

  // the painting and the sentence change with the part of the day; the button changes both at once, on every page
  let seen = "", have = null;
  async function hang() {
    have = await art(); const x = have.now, q = sentences().now;
    $("saying").hidden = store("dhriti_quote_off") === true || !q; if (q) { $("saying").querySelector("blockquote").textContent = q.text; $("saying").querySelector("figcaption").textContent = q.by; }
    if (!x || x.id === seen) return; seen = x.id;
    const im = $("art"); im.classList.remove("in"); im.onload = () => im.classList.add("in"); im.onerror = () => { im.onerror = null; if (have.kept.length) im.src = have.kept[0].url; }; im.src = x.url; im.alt = [x.title, x.by].filter(Boolean).join(", ");
    $("label").replaceChildren(el("em", { textContent: x.title }), [x.by && ", " + x.by, x.year && ", " + x.year].filter(Boolean).join(""), x.where ? el("span", { className: "w where", textContent: x.where }) : "");
  }
  $("next").onclick = () => {
    const p = have ? have.pool : [], all = sentences().all, q = sentences().now; if (!p.length) return;
    const x = p[(p.findIndex((e) => e.id === seen) + 1) % p.length], s = all[(all.findIndex((e) => e.text === (q || {}).text) + 1) % all.length], pick = store("dhriti_art") || {};
    if (pick.keep) store("dhriti_art", { ...pick, keep: x.id });
    other({ art: x.id, said: s ? s.text : "" });
  };
  window.addEventListener("dhriti-look", hang); onChange(["fresh"], hang); hang();
  // going in through any of the links; coming back with the browser's button finds the wall as it was
  const calm = matchMedia("(prefers-reduced-motion:reduce)"), leave = (href) => { if (calm.matches) { location.href = href; return; } document.body.classList.add("going"); setTimeout(() => { location.href = href; }, 420); };
  document.addEventListener("click", (e) => { const a = e.target.closest("a[href^='/']"); if (!a || e.defaultPrevented || e.button || e.ctrlKey || e.metaKey || e.shiftKey) return; e.preventDefault(); leave(a.getAttribute("href")); });
  addEventListener("pageshow", () => document.body.classList.remove("going"));
  document.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target === document.body) leave("/day"); });
})();
