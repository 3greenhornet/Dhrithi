/*
 * record_page.js: what stood in front of you, for the full record (tester switches
 * full_record and record_private; dhriti/record.py, page /record).
 *
 * A page counts after four seconds in front. Its title, headings and first lines go to the
 * daemon on this laptop only, on Google also the AI answer and the titles found. Nothing you
 * type is read here except a search that stands in the address. A page with a password box,
 * and mail, bank and message pages, are named and not read.
 */
(() => {
  "use strict";
  if (window.__dhritiRecord || window.top !== window || !/^https?:$/.test(location.protocol) || /^(127\.0\.0\.1|localhost)$/.test(location.hostname)) return;
  window.__dhritiRecord = true;
  const alive = () => { try { return !!chrome.runtime.id; } catch (_) { return false; } };
  const wanted = async () => alive() && !!self.__dhriti && await self.__dhriti.level("full_record") === "on" &&
    (!chrome.extension.inIncognitoContext || await self.__dhriti.level("record_private") === "on");
  const send = (body) => new Promise((r) => { try { chrome.runtime.sendMessage({ type: "RECORD_SEEN", body }, (a) => { void chrome.runtime.lastError; r(a || {}); }); } catch (_) { r({}); } });
  const flat = (s) => String(s || "").replace(/\s+/g, " ").trim();
  const CHAT = /(^|\.)(chatgpt\.com|chat\.openai\.com|claude\.ai|gemini\.google\.com|chat\.deepseek\.com|copilot\.microsoft\.com|grok\.com|meta\.ai|chat\.mistral\.ai|poe\.com|duck\.ai)$/;      // chatguard_content.js records these
  const google = /(^|\.)google\.[a-z.]+$/.test(location.hostname);
  const aiMode = () => google && /[?&]udm=50(&|$)/.test(location.search);

  const turns = () => (window.__dhritiTurns ? window.__dhritiTurns() : []);
  let told = {};      // "first" below holds Google's own mark of the chat: the same questions asked twice in a day are two chats
  async function chat(secs) {      // only the messages that are new or whose answer grew
    const all = turns(), news = all.filter((x) => told[x.i + x.q] !== x.a.length);
    if (!all.length || (!news.length && !secs)) return;
    const r = await send({ url: location.href, of: id, first: (new URLSearchParams(location.search).get("mtid") || "") + all[0].q, turns: (news.length ? news : [all[all.length - 1]]).map((x) => ({ ...x, fresh: Object.keys(told).length > 0 })), secs });
    if (r.ok) for (const x of news) told[x.i + x.q] = x.a.length;
  }

  function search() {
    const u = new URL(location.href);
    if (/youtube\.com$/.test(u.hostname) && u.pathname !== "/results") return "";
    for (const k of ["q", "query", "search_query", "search", "keyword", "k"]) { const v = u.searchParams.get(k); if (v && v.trim().length > 1 && !/^https?:/.test(v)) return v.trim().slice(0, 1000); }
    return "";
  }
  function answer() {      // Google's AI: AI Mode is the whole page, an overview stands above the results
    if (!google || !/^\/search/.test(location.pathname)) return "";
    if (aiMode()) return turns().length ? "" : flat((document.querySelector("[role=main]") || document.body).innerText).slice(0, 20000);      // message by message where they can be told apart
    const h = [...document.querySelectorAll("h1,h2,[role=heading],strong,div")].find((e) => /^AI Overview$/i.test(flat(e.textContent)));
    let box = h; while (box && box.parentElement && flat(box.innerText).length < 160) box = box.parentElement;
    return box ? flat(box.innerText).slice(0, 20000) : "";
  }
  function page() {
    const meta = (n) => (document.querySelector(`meta[name="${n}"],meta[property="${n}"]`) || {}).content || "";
    if (google && search()) return [...document.querySelectorAll("a h3")].slice(0, 8).map((h) => flat(h.innerText)).filter(Boolean).join("\n");
    if (/youtube\.com$/.test(location.hostname)) {
      if (search()) return [...document.querySelectorAll("#video-title")].slice(0, 8).map((n) => flat(n.textContent)).filter(Boolean).join("\n");
      const c = document.querySelector("ytd-watch-metadata ytd-channel-name a"), d = document.querySelector("#description-inline-expander, #description");
      return [c && "Channel: " + flat(c.textContent), d && flat(d.innerText).slice(0, 500)].filter(Boolean).join("\n");
    }
    const main = document.querySelector("article, main, [role=main]") || document.body, seen = new Set();
    const heads = [...document.querySelectorAll("h1,h2,h3")].map((h) => flat(h.innerText)).filter((t) => t.length > 2 && !seen.has(t) && seen.add(t)).slice(0, 8);
    let text = ""; for (const p of main.querySelectorAll("p")) { const t = flat(p.innerText); if (t.length > 40) text += t + "\n"; if (text.length > 900) break; }
    return [meta("description") || meta("og:description"), heads.join(" | "), text.slice(0, 900)].filter(Boolean).join("\n");
  }

  // A sign-in form that is folded away in a site's menu does not make the page a sign-in page.
  const signIn = () => [...document.querySelectorAll("input[type=password]")].some((n) => n.offsetParent && n.getBoundingClientRect().width > 20);

  // Everything a page says about itself, also for a page left at once: the step that opened it keeps this.
  const TAGGED = /\/(tags?|categor(y|ies)|genres?|characters?|artists?|topics?|hashtag|series|actors?|people|studios?)\//i;
  const came0 = location.pathname, metas = {};      // a site that changes its page without loading keeps the first page's description
  for (const n of document.querySelectorAll("meta[content]")) metas[n.getAttribute("name") || n.getAttribute("property")] = flat(n.content);
  const tagLink = (e) => { try { const q = new URL(e.href).searchParams; return !q.has("id") && (q.has("tag") || (q.has("tags") && !/[ +]/.test(q.get("tags").trim()))); } catch (_) { return false; } };
  // What the thing is, where a page says so itself: "Movie: ...", "director: ...", "character: ..." instead of a guess.
  function facts() {
    const out = new Set(), put = (k, v) => { v = flat(v); if (v && v.length < 160 && out.size < 80) out.add(k + ": " + v); }, name = (v) => (v && typeof v === "object" ? v.name : v);
    const walk = (o, deep) => {
      if (Array.isArray(o)) return o.slice(0, 20).forEach((x) => walk(x, deep));
      if (!o || typeof o !== "object" || deep > 3) return;
      const type = [].concat(o["@type"] || [])[0];
      if (type && o.name && !/^(ListItem|ImageObject|SearchAction|WebSite|Organization|Offer|AggregateRating)$/.test(type)) put(type, o.name);
      for (const k of ["director", "actor", "author", "creator", "character", "byArtist", "genre", "keywords", "about", "partOfSeries", "datePublished"]) for (const v of [].concat(o[k] || []).slice(0, 12)) put(k, name(v));
      if (o["@graph"]) walk(o["@graph"], deep + 1); if (o.mainEntity) walk(o.mainEntity, deep + 1);
    };
    for (const s of [...document.querySelectorAll('script[type="application/ld+json"]')].slice(0, 6)) try { walk(JSON.parse(s.textContent), 0); } catch (_) { /* not every site writes it well */ }
    if (google) {
      const t = document.querySelector('[data-attrid="title"]'), s = document.querySelector('[data-attrid="subtitle"]');
      if (t) put(s ? flat(s.innerText) : "name", t.innerText);
      for (const e of [...document.querySelectorAll('[data-attrid^="kc:/"]')].slice(0, 14)) { const x = flat(e.innerText); if (/^[^:]{3,30}:\s?.{2,120}$/.test(x)) out.add(x); }
    }
    for (const e of document.querySelectorAll("a[href]")) {       // sites that say what kind of tag it is: in the row's class or in the address
      const row = e.closest('[class*="tag-type-"]'), k = (row && /tag-type-(\w+)/.exec(row.className) || /\/tag\/([a-z]+):/.exec(e.pathname) || /\/(character|artist|actor|director|genre|series|author)s?\/[^/]+\/?$/.exec(e.pathname) || [])[1];
      if (k && !/^(general|metadata|deprecated)$/.test(k)) put(k, e.textContent.replace(/^\?\s*/, ""));
    }
    return [...out];
  }
  function about() {       // YouTube keeps the last video hidden in the page: on a list its title and tags are not this page's
    const yt = /(^|\.)youtube\.com$/.test(location.hostname), video = yt && /^\/(watch|shorts)/.test(location.pathname), all = (sel, n, f = (e) => flat(e.innerText || e.textContent)) => { const s = new Set(); for (const e of document.querySelectorAll(sel)) { const t = f(e); if (t && t.length > 1) s.add(t.slice(0, 600)); if (s.size >= n) break; } return [...s]; };
    const meta = (...ns) => { if (yt) return ""; for (const n of ns) { const e = document.querySelector(`meta[name="${n}"],meta[property="${n}"]`); if (e && e.content && !(location.pathname !== came0 && flat(e.content) === metas[n])) return flat(e.content); } return ""; };       // YouTube keeps the first page's
    const main = document.querySelector("article, main, [role=main]") || document.body;
    const tags = new Set([...document.querySelectorAll("a[href]")].filter((e) => !(yt && !e.offsetParent)).filter((e) => e.rel.split(" ").includes("tag") || TAGGED.test(e.pathname || "") || tagLink(e) || /\btags?\b/i.test(String(e.className))).map((e) => flat(e.textContent)).filter((t) => t && t.length > 1 && t.length < 80));
    return {
      description: yt && !video ? "" : yt ? [...document.querySelectorAll("ytd-watch-metadata #description, #description-inline-expander, ytd-text-inline-expander")].map((e) => flat(e.textContent)).sort((a, b) => b.length - a.length)[0] || "" : meta("description", "og:description", "twitter:description"),
      headline: yt && !video ? "" : yt ? flat((document.querySelector("ytd-watch-metadata h1") || {}).innerText) : all("h1", 1)[0] || meta("og:title"),
      headings: all("h2,h3", 15), tags: [...tags].slice(0, 40), keywords: meta("keywords", "news_keywords"), type: meta("og:type"),
      by: yt && !video ? "" : yt ? flat((document.querySelector("ytd-watch-metadata ytd-channel-name a") || {}).textContent) : meta("author", "article:author") || all('[rel="author"]', 1)[0] || "",
      facts: facts(), published: meta("article:published_time"),
      // Selective contextual capture (down from 12k chars / 200 links) — keeps meaning, cuts noise
      text: yt ? "" : flat(main && main.innerText).slice(0, 3000),
      offered: all(yt ? "#video-title, ytd-watch-next-secondary-results-renderer h3, ytd-rich-item-renderer h3" : "a[href]", 40, (e) => { const t = flat(e.innerText || (e.querySelector && (e.querySelector("img[title],img[alt]") || {}).title) || (e.querySelector && (e.querySelector("img[alt]") || {}).alt) || e.title); return t.length > 11 ? t : ""; }),
    };
  }
  // How long it stood in front, how far down you went, and of a video how much ran and what was played again.
  // And what stood on the screen: the suggestions under a search box, and the titles that passed while scrolling. An idea often starts there.
  const shown = new Set(), suggested = new Set(), passed = { n: 0 };
  const note = (set, t, max) => { t = flat(t).slice(0, 200); if (t.length > 2 && set.size < max && !set.has(t)) { set.add(t); passed.n++; } };
  function look() {
    if (signIn()) return;
    const on = (e) => { const r = e.getBoundingClientRect(); return r.width > 20 && r.height > 8 && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth; };
    for (const e of document.querySelectorAll('[role="listbox"] [role="option"],[role="listbox"] li,datalist option')) if (on(e)) note(suggested, e.getAttribute("aria-label") || e.innerText, 40);
    if (stay.secs % 2) return;
    for (const e of [...document.querySelectorAll("h1,h2,h3,h4,#video-title,a[title],a img[alt]")].slice(0, 600)) if (!e.closest("nav,header,footer") && on(e)) note(shown, e.alt || e.title || e.innerText, 80);
  }
  const stay = { url: "", secs: 0, far: 0, ran: 0, again: 0, high: 0, told: "" };
  function leaving() {
    if (!stay.url || !may || CHAT.test(location.hostname)) return;
    const detail = { secs: String(stay.secs), far: stay.far + "%", ...(stay.ran > 2 ? { "video ran": stay.ran + " s", ...(stay.again > 2 ? { "played again": stay.again + " s" } : {}) } : {}), ...(passed.n ? { suggested: [...suggested], shown: [...shown].slice(-200), "shown before": [...shown].slice(0, -200) } : {}) }, now = JSON.stringify(detail);
    if (stay.secs < 1 || now === stay.told) return;
    stay.told = now;
    try { chrome.runtime.sendMessage({ type: "RECORD_PAGE", url: stay.url, title: document.title, stay: true, detail }, () => void chrome.runtime.lastError); } catch (_) { /* updated meanwhile */ }
  }
  setInterval(() => {
    if (!alive()) return;
    if (location.href !== stay.url) { leaving(); Object.assign(stay, { url: location.href, secs: 0, far: 0, ran: 0, again: 0, high: 0, told: "" }); shown.clear(); suggested.clear(); passed.n = 0; }
    if (document.hidden || !document.hasFocus()) return;
    stay.secs++; if (may && !CHAT.test(location.hostname)) look();
    const all = document.documentElement.scrollHeight;
    stay.far = Math.max(stay.far, Math.min(100, Math.round((scrollY + innerHeight) / Math.max(all, 1) * 100)));
    const v = [...document.querySelectorAll("video")].find((x) => !x.paused && x.duration > 5);
    if (v) { stay.ran++; if (v.currentTime < stay.high - 2) stay.again++; stay.high = Math.max(stay.high, v.currentTime); }
    if (stay.secs % 30 === 0) leaving();
  }, 1000);
  document.addEventListener("visibilitychange", () => { if (document.hidden) leaving(); });
  let page0 = "", last0 = "", up = 0;
  let may = false; const ahead = () => wanted().then((y) => { may = y; }); ahead(); setInterval(ahead, 5000);      // a page that closes does not wait for an answer
  function tell() {
    if (!may || CHAT.test(location.hostname) || signIn()) return;
    const detail = about(), now = JSON.stringify(detail);
    if (now === last0) return;
    last0 = now;
    try { chrome.runtime.sendMessage({ type: "RECORD_PAGE", url: location.href, title: document.title, detail }, () => void chrome.runtime.lastError); } catch (_) { /* updated meanwhile */ }
  }
  setInterval(() => {      // soon after it opened, then once what loads late is there
    if (!alive()) return;
    if (location.href !== page0) { page0 = location.href; last0 = ""; up = 0; }
    if (document.hidden) return;
    if (++up === 1 || up === 5 || up === 20) tell();
  }, 1000);
  addEventListener("pagehide", () => { if (!last0) tell(); leaving(); });
  addEventListener("pageshow", (e) => { if (e.persisted) { page0 = location.href; last0 = ""; up = 0; Object.assign(stay, { secs: 0, far: 0, ran: 0, again: 0, high: 0, told: "" }); shown.clear(); suggested.clear(); passed.n = 0; } });      // Back brings the page as it was: it tells again for the new step

  let href = "", id = "", front = 0, kept = "", busy = false;
  async function first() {
    busy = true;
    try {
      if (!await wanted()) return;
      const at = location.href, personal = signIn();
      const r = await send(personal ? { url: at, personal, secs: front } : { url: at, title: document.title.replace(/^\(\d+\)\s*/, ""), page: page(), q: search(), answer: kept = answer(), secs: front });
      if (at === location.href) { id = r.id || "-"; front = 0; }
    } finally { busy = false; }
  }
  async function more() {
    const secs = front; front = 0;
    if (!id || id === "-" || !await wanted()) return;
    if (aiMode() && turns().length) return chat(secs);
    const a = answer(), grew = a && a !== kept;
    if (secs || grew) { if (grew) kept = a; send({ id, secs, ...(grew ? { answer: a } : {}) }); }
  }
  setInterval(() => {
    if (!alive() || CHAT.test(location.hostname)) return;
    if (location.href !== href) { if (href) more(); href = location.href; id = ""; front = 0; kept = ""; told = {}; }
    if (document.hidden || !document.hasFocus()) return;
    front++;
    if (!id && front >= 4 && !busy) first(); else if (id && (front >= 20 || (front % 4 === 0 && aiMode()))) more();
  }, 1000);
  document.addEventListener("visibilitychange", () => { if (document.hidden) more(); });
  addEventListener("pagehide", () => more());
})();
