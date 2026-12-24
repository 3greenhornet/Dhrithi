/* The same doors on every page, in the same order, and a mark that says whether Dhriti is working (/api/now/pulse). */
(() => {
  "use strict";
  const DOORS = [["/now", "Now"], ["/day", "Your day"], ["/trail", "Trail"], ["/noticed", "Noticed"], ["/chats", "Chats"], ["/word", "Your word"], ["/vidura", "Videos"], ["/record", "Record"], ["/dashboard", "Dashboard"], ["/tester", "Settings"], ["/find", "Find"]];
  const here = location.pathname.replace(/\/+$/, "") || "/dashboard";
  const css = document.createElement("style");
  css.textContent = `.dn { display:flex; align-items:center; gap:4px 2px; flex-wrap:wrap; padding:8px 20px; background:#10131f; border-bottom:1px solid rgba(160,167,196,.2); font:14px/1.4 "Arvo",Georgia,serif; position:relative; z-index:5; }
    .dn a { color:#a0a7c4; text-decoration:none; padding:6px 11px; border-radius:999px; white-space:nowrap; } .dn a:hover { color:#fff; background:#1d2236; } .dn a[aria-current=page] { color:#fff; background:#262c45; } .dn a:focus-visible { outline:2px solid #b4a8fb; outline-offset:2px; }
    .dn .live { margin-left:auto; display:flex; align-items:center; gap:8px; color:#c9cee3; } .dn .live i { width:9px; height:9px; border-radius:50%; background:#5a6188; flex:none; } .dn .live.on i { background:#7fe0b3; } .dn .live.busy i { animation:dnp 1.2s ease-in-out infinite; } .dn .live.bad i { background:#ffb27a; } .dn .live.gone i { background:#ff9d9d; }
    @keyframes dnp { 50% { opacity:.25; transform:scale(.7); } } @media (prefers-reduced-motion:reduce) { .dn .live.busy i { animation:none; } }
    @media (max-width:760px) { .dn { flex-wrap:nowrap; overflow-x:auto; padding:8px 12px; scrollbar-width:none; } .dn .live { order:-1; margin:0 6px 0 0; position:sticky; left:-12px; background:#10131f; } }`;
  document.head.append(css);
  const nav = document.createElement("nav"); nav.className = "dn"; nav.setAttribute("aria-label", "Dhriti's pages");
  for (const [to, name] of DOORS) { const a = document.createElement("a"); a.href = to; a.textContent = name; if (to === here) a.setAttribute("aria-current", "page"); nav.append(a); }
  const live = document.createElement("a"), dot = document.createElement("i"), words = document.createElement("span"); live.href = "/now"; live.className = "live"; words.textContent = "…"; live.append(dot, words); nav.append(live);
  document.body.prepend(nav);
  const old = document.createElement("p"); old.hidden = true; old.setAttribute("role", "status"); old.style.cssText = "margin:0;padding:9px 20px;background:#3a2430;color:#ffd9d9;font:14px/1.45 Arvo,Georgia,serif"; nav.after(old);
  let well = Date.now();
  const now = nav.querySelector("[aria-current]"); if (now && nav.scrollWidth > nav.clientWidth) nav.scrollLeft = now.offsetLeft - 110;
  const say = (cls, text, title) => { live.className = "live " + cls; words.textContent = text; live.title = title; };
  async function look() {
    try {
      const r = await fetch("/api/now/pulse", { cache: "no-store" }), d = await r.json();
      if (!r.ok) throw new Error();
      if (d.trouble.length) say("bad", d.trouble.length === 1 ? `${d.trouble[0].name}: not working` : `${d.trouble.length} parts are not working`, d.trouble.map((t) => `${t.name}: ${t.why}`).join("\n"));
      else if (d.paused) say("", "Paused", "Dhriti is paused. Watching goes on.");
      else say(d.busy.length ? "on busy" : "on", "Working", d.busy.length ? "This moment: " + d.busy.join(", ") : "Everything is working. Open to see what it does.");
      well = Date.now(); old.hidden = true;
    } catch (_) { old.hidden = false; old.textContent = `Dhriti does not answer. What stands on this page is from ${new Date(well).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })} and does not renew itself until it is back. After an update that takes about a minute; otherwise press the Dhriti icon in the browser, then Repair.`; say("gone", "Does not answer", "Dhriti's background program does not answer. After an update it needs about a minute."); }
  }
  (async function go() { if (!document.hidden) await look(); setTimeout(go, 6000); })();
  document.addEventListener("visibilitychange", () => { if (!document.hidden) look(); });
})();
