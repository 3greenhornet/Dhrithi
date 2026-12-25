/* One search over everything Dhriti kept (dhriti/find.py). The words go to this laptop's daemon only and never into the address. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const mk = (tag, props, ...kids) => { const e = Object.assign(document.createElement(tag), props || {}); e.append(...kids.filter(Boolean)); return e; };
  const when = (at) => at ? new Date(at * 1000).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "";
  function marked(text, words) {
    const re = new RegExp(`(?<![\\p{L}\\p{N}])(${words.map((w) => w.replace(/[^\p{L}\p{N}_]/gu, "")).filter(Boolean).join("|")})`, "giu"), out = []; let at = 0;
    for (const m of text.matchAll(re)) { out.push(text.slice(at, m.index), mk("mark", { textContent: m[0] })); at = m.index + m[0].length; }
    return [...out, text.slice(at)].filter(Boolean);
  }
  let turn = 0;
  async function look() {
    const q = $("q").value.trim(), mine = ++turn;
    if (q.length < 2) { $("out").replaceChildren(); return; }
    $("msg").textContent = "Looking…";
    try {
      const r = await fetch("/api/find", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ q }) }), d = await r.json();
      if (mine !== turn) return;
      if (!r.ok) throw new Error(d.error);
      const n = d.groups.reduce((a, g) => a + g.n, 0), words = d.q.split(" ");
      $("msg").textContent = (n ? `${n} found.` : "Nothing found with all these words. Fewer words find more.") + (d.kept_back ? ` ${d.kept_back} more from private windows or hidden: see Record.` : "");
      $("out").replaceChildren(...d.groups.map((g) => mk("section", {}, mk("h2", { textContent: g.name }), mk("p", { className: "hint", textContent: g.n > g.hits.length ? `The newest ${g.hits.length} of ${g.n}.` : "" }),
        mk("ul", { className: "found" }, ...g.hits.map((h) => mk("li", {}, mk("a", { href: h.href }, ...marked(h.text, words)), mk("span", { className: "w", textContent: [h.sub, when(h.at)].filter(Boolean).join(" · ") })))))));
    } catch (e) { if (mine === turn) { $("msg").textContent = e.name === "TypeError" ? "Dhriti does not answer." : `${e.message[0].toUpperCase()}${e.message.slice(1)}.`; $("out").replaceChildren(); } }
  }
  try { const h = sessionStorage.getItem("dhriti_find"); sessionStorage.removeItem("dhriti_find"); if (h) { $("q").value = h; look(); } } catch (_) { /* no storage */ }       // from the map; never through the address
  let t = 0;
  $("q").addEventListener("input", () => { clearTimeout(t); t = setTimeout(look, 250); });
  $("ask").addEventListener("submit", (e) => { e.preventDefault(); clearTimeout(t); look(); });
})();
