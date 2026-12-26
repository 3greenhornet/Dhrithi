/* A poem on a cloth of chimes (physics_chimes.js), or as plain text. */
(async () => {
  "use strict";
  const $ = (id) => document.getElementById(id), { el, store } = window.Dhriti, LANDS = { japan: "Japan", china: "China", india: "India", vietnam: "Vietnam", iran: "Iran", kazakhstan: "Kazakhstan", russia: "Russia", norway: "Norway", italy: "Italy", france: "France", uk: "Britain", usa: "America", brazil: "Brazil" };
  const [kept, news] = await Promise.all([fetch("/poems.json").then((r) => r.json()).catch(() => []), window.Dhriti.get("/api/fresh").catch(() => null)]), poems = [...((news && news.all.poem) || []), ...kept]; if (!poems.length) { $("who").textContent = "The poems could not be read."; return; }
  let i = news && news.now.poem ? poems.findIndex((p) => p.title === news.now.poem.title && p.author === news.now.poem.author) : Math.floor(Date.now() / 288e5) % poems.length;
  const show = () => { const p = poems[i]; window.DhritiChimes?.setPoem(p); $("who").replaceChildren(p.title, el("span", { textContent: p.author })); $("text").replaceChildren(el("h1", { textContent: p.title }), ...p.stanzas.map((s) => { const x = el("p"); s.forEach((l, n) => x.append(...(n ? [el("br")] : []), l)); return x; }), el("p", { className: "w", textContent: p.author })); };
  $("another").onclick = () => { i = (i + 1) % poems.length; show(); };
  $("land").replaceChildren(...Object.entries(LANDS).map(([value, textContent]) => el("option", { value, textContent }))); $("land").value = store("dhriti_land") || "japan"; const land = () => { store("dhriti_land", $("land").value); window.DhritiChimes?.setCountry($("land").value); }; $("land").onchange = land;
  $("plain").onclick = () => { const on = $("text").hidden; $("text").hidden = !on; document.querySelector(".poem").hidden = on; $("plain").textContent = on ? "Back to the cloth" : "Read it as text"; $("plain").setAttribute("aria-pressed", String(on)); };
  // how it sounds and hangs: kept in this browser
  const KNOBS = [["chimeVolume", "Loudness", 0, 1, .01, .28], ["gridW", "Strings", 11, 61, 2, 33], ["gravity", "Weight", 0, 2, .05, .2], ["mouseSize", "How far your hand reaches", 100, 10000, 100, 5000], ["mouseStrength", "How hard it pushes", 1, 10, 1, 4]];
  const tune = () => { const saved = store("dhriti_cloth") || {}, now = Object.fromEntries(KNOBS.map(([k, , , , , d]) => [k, saved[k] ?? d])); window.DhritiChimes?.updateConfig(now); return now; };
  function knobs() {
    const now = tune();
    $("cloth").replaceChildren(...KNOBS.map(([k, name, min, max, step]) => { const i = el("input", { type: "range" }); i.min = min; i.max = max; i.step = step; i.value = now[k]; i.oninput = () => { store("dhriti_cloth", { ...(store("dhriti_cloth") || {}), [k]: +i.value }); tune(); if (k === "gridW") window.DhritiChimes?.rebuild(); }; return el("label", {}, el("span", { textContent: name }), i); }),
      el("button", { type: "button", className: "link", textContent: "As it was", onclick: () => { store("dhriti_cloth", null); knobs(); window.DhritiChimes?.rebuild(); } }));
  }
  knobs(); show(); land(); document.fonts.ready.then(show);
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) $("plain").click();
})();
