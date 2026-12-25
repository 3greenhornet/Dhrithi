/* A poem on a cloth of chimes (physics_chimes.js), or as plain text. */
(async () => {
  "use strict";
  const $ = (id) => document.getElementById(id), { el, store } = window.Dhriti, LANDS = { japan: "Japan", china: "China", india: "India", vietnam: "Vietnam", iran: "Iran", kazakhstan: "Kazakhstan", russia: "Russia", norway: "Norway", italy: "Italy", france: "France", uk: "Britain", usa: "America", brazil: "Brazil" };
  const [kept, news] = await Promise.all([fetch("/poems.json").then((r) => r.json()).catch(() => []), window.Dhriti.get("/api/fresh").catch(() => null)]), poems = [...((news && news.all.poem) || []), ...kept]; if (!poems.length) { $("who").textContent = "The poems could not be read."; return; }
  let i = news && news.now.poem ? poems.findIndex((p) => p.title === news.now.poem.title && p.author === news.now.poem.author) : Math.floor(Date.now() / 288e5) % poems.length;
  const show = () => { const p = poems[i]; window.DhritiChimes?.setPoem(p); $("who").textContent = `${p.title}, ${p.author}`; $("text").replaceChildren(el("h1", { textContent: p.title }), ...p.stanzas.map((s) => { const x = el("p"); s.forEach((l, n) => x.append(...(n ? [el("br")] : []), l)); return x; }), el("p", { className: "w", textContent: p.author })); };
  $("another").onclick = () => { i = (i + 1) % poems.length; show(); };
  $("land").replaceChildren(...Object.entries(LANDS).map(([value, textContent]) => el("option", { value, textContent }))); $("land").value = store("dhriti_land") || "japan"; const land = () => { store("dhriti_land", $("land").value); window.DhritiChimes?.setCountry($("land").value); }; $("land").onchange = land;
  $("plain").onclick = () => { const on = $("text").hidden; $("text").hidden = !on; document.querySelector(".poem").hidden = on; $("plain").textContent = on ? "Back to the cloth" : "Read it as text"; $("plain").setAttribute("aria-pressed", String(on)); };
  show(); land(); document.fonts.ready.then(show);
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) $("plain").click();
})();
