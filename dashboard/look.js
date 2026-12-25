/* Loaded in the head, before anything is drawn: the look the person chose (Settings, How it looks).
   painting (from the start): the painting of the hour lies behind every page, blurred and dimmed. night: plain dark. paper: light. */
(() => {
  const root = document.documentElement;
  window.DhritiLook = () => {
    let look = "painting", art = "", lift = 0;
    try { look = localStorage.getItem("dhriti_look") || look; art = JSON.parse(localStorage.getItem("dhriti_behind") || '""'); lift = Number(localStorage.getItem("dhriti_lift")); } catch (_) { /* no storage */ }
    root.dataset.look = look; if (art) root.style.setProperty("--art", `url("${String(art).replace(/["\\\n]/g, encodeURIComponent)}")`); else root.style.removeProperty("--art");
    root.style.setProperty("--lift", lift >= .6 && lift <= 2.4 ? lift : .6);
    return look;
  };
  window.DhritiLook();
  // a page appears when what it says is there, not half empty: its first questions are counted, 1.2 seconds at most (base.css, .wait)
  let open = 0, over = false; const ask = window.fetch.bind(window), show = () => setTimeout(() => { if (over && !open) root.classList.remove("wait"); }, 40);
  root.classList.add("wait"); addEventListener("load", () => { over = true; show(); });
  window.fetch = (u, o) => { const p = ask(u, o); if (root.classList.contains("wait") && !/\/(pulse|fresh|gallery)/.test(String(u))) { open++; const done = () => { open--; show(); }; p.then(done, done); } return p; };
})();
