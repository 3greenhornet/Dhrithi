/* Loaded in the head, before anything is drawn: the look the person chose (Settings, How it looks).
   painting (from the start): the painting of the hour lies behind every page, blurred and dimmed. night: plain dark. paper: light. */
(() => {
  const root = document.documentElement;
  const LOGOS = ["bird-d", "wing-d", "monogram-d", "ribbon-d"];
  const COLORS = ["lavender", "ivory", "mint"];
  const iconChoice = () => {
    let logo = "bird-d", color = "lavender";
    try {
      const l = localStorage.getItem("dhriti_icon");
      const c = localStorage.getItem("dhriti_icon_color");
      if (LOGOS.includes(l)) logo = l;
      if (COLORS.includes(c)) color = c;
    } catch (_) { /* no storage */ }
    return { logo, color };
  };
  const setFavicon = (logo, color) => {
    let link = document.querySelector('link[rel="icon"]');
    if (!link) {
      link = document.createElement("link");
      link.rel = "icon";
      link.type = "image/png";
      document.head.appendChild(link);
    }
    link.href = `/icons/${logo}-${color}-tile.png`;
  };
  window.DhritiIcon = () => {
    const { logo, color } = iconChoice();
    const isPaper = root.dataset.look === "paper";
    setFavicon(logo, color);
    return {
      logo,
      color,
      markUrl: `/icons/${logo}-${color}${isPaper ? "-paper" : ""}.png`,
      tileUrl: `/icons/${logo}-${color}-tile.png`,
    };
  };
  window.DhritiLook = () => {
    let look = "painting", art = "", lift = 0;
    try { look = localStorage.getItem("dhriti_look") || look; art = JSON.parse(localStorage.getItem("dhriti_behind") || '""'); lift = Number(localStorage.getItem("dhriti_lift")); } catch (_) { /* no storage */ }
    root.dataset.look = look; if (art) root.style.setProperty("--art", `url("${String(art).replace(/["\\\n]/g, encodeURIComponent)}")`); else root.style.removeProperty("--art");
    root.style.setProperty("--lift", lift >= .6 && lift <= 2.4 ? lift : .6);
    window.DhritiIcon();
    return look;
  };
  window.DhritiLook();
  // a page appears when what it says is there, not half empty: its first questions are counted, 1.2 seconds at most (base.css, .wait)
  let open = 0, over = false; const ask = window.fetch.bind(window), show = () => setTimeout(() => { if (over && !open) root.classList.remove("wait"); }, 40);
  root.classList.add("wait"); addEventListener("load", () => { over = true; show(); });
  window.fetch = (u, o) => { const p = ask(u, o); if (root.classList.contains("wait") && !/\/(pulse|fresh|gallery)/.test(String(u))) { open++; const done = () => { open--; show(); }; p.then(done, done); } return p; };
})();
