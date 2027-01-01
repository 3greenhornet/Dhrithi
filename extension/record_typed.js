/*
 * record_typed.js: every text you type and send, in any box on any site, as it is
 * (tester switches full_record and record_private; dhriti/record.py, table "typed").
 *
 * Raw on purpose: nothing here is judged, named, compared or left out for being short or repeated.
 * Sent = Enter, a form, or a button after which the box is empty, gone or changed.
 * A search in the address bar arrives as an address and is kept at once.
 * Never read: password, card and one-time-code boxes, and sign-in, bank and payment pages.
 * It goes to the daemon on this laptop only; what the daemon misses waits in the browser (background.js).
 */
(() => {
  "use strict";
  if (window.__dhritiTyped || /^(127\.0\.0\.1|localhost)$/.test(location.hostname) || !/^(https?|about):$/.test(location.protocol)) return;
  window.__dhritiTyped = true;
  const SECRET = /pass(word|wd|code|phrase)?\b|pwd|\botp\b|one.?time|cvv|cvc|security.?code|card.?(num|no)|cc-|\bpin\b|\bmpin\b|aadha?ar|\bssn\b|\bupi\b|account.?(num|no)|ifsc/i;
  const alive = () => { try { return !!chrome.runtime.id; } catch (_) { return false; } };
  const wanted = async () => alive() && !!self.__dhriti && await self.__dhriti.level("full_record") === "on" &&
    (!chrome.extension.inIncognitoContext || await self.__dhriti.level("record_private") === "on");
  const clean = (s) => String(s || "").replace(/[\u200b\ufeff]/g, "").replace(/\u00a0/g, " ").trim();
  const uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 9);

  // Never capture email/tel fields or arbitrary personal form submissions on unrelated sites.
  const TYPED_SITE = /(^|\.)(google\.[a-z.]+|bing\.com|duckduckgo\.com|search\.brave\.com|youtube\.com|chatgpt\.com|chat\.openai\.com|claude\.ai|gemini\.google\.com|chat\.deepseek\.com|chat\.qwen\.ai|qwen\.ai|perplexity\.ai|copilot\.microsoft\.com|grok\.com|meta\.ai|chat\.mistral\.ai|poe\.com|duck\.ai|chat\.z\.ai|z\.ai|github\.com|stackoverflow\.com|reddit\.com|wikipedia\.org)$/i;
  const typedSiteAllowed = () => TYPED_SITE.test(location.hostname);
  function box(n) {       // the box this happened in, or null
    if (!n || n.nodeType !== 1 || !typedSiteAllowed()) return null;
    if (n.isContentEditable) { let e = n; while (e.parentElement && e.parentElement.isContentEditable) e = e.parentElement; return e; }
    return n.tagName === "TEXTAREA" || (n.tagName === "INPUT" && /^(text|search|url|)$/.test((n.getAttribute("type") || "").toLowerCase())) ? n : null;
  }
  const secrets = new WeakSet();
  function secret(b) {
    if (secrets.has(b) || SIGN.test(location.pathname)) return true;
    const names = ["name", "id", "autocomplete", "placeholder", "aria-label"].map((a) => b.getAttribute(a) || "").join(" ").replace(/([a-z])([A-Z])/g, "$1 $2").replace(/_/g, " ");
    const yes = SECRET.test(names) || !!(b.form && b.form.querySelector('input[type="password"]'));
    if (yes) secrets.add(b);
    return yes;
  }
  const SIGN = /(^|[\/_-])(log[-_]?(in|on)|sign[-_]?(in|up|on)|register|password|recover|_sisu|sso|oauth2?|auth)([\/_.-]|$)/i;       // a user name has no name of its own on such a page
  const read = (b) => clean(b.value !== undefined ? b.value : b.innerText);

  const draft = new Map();      // box -> what stands in it, unsent
  const gone = new WeakMap();   // box -> what was sent from it and still stands there: a click elsewhere does not send it again
  let waiting = [];             // sent or not is seen a moment later
  const post = (body) => { try { chrome.runtime.sendMessage({ type: "RECORD_TYPED", body }, () => void chrome.runtime.lastError); } catch (_) { /* updated meanwhile */ } };
  const on = { yes: true };     // the switches, read ahead: a page that closes does not wait for an answer
  const look = () => wanted().then((y) => { on.yes = y; }); look(); setInterval(look, 5000);

  function sent(w) {
    if (w.done) return;
    w.done = true; waiting = waiting.filter((x) => x !== w);
    if (draft.get(w.b) === w.text) draft.delete(w.b);
    gone.set(w.b, w.text);
    if (!on.yes || !w.text) return;
    const id = uid(), body = { id, at: w.at, text: w.text.slice(0, 8000), how: w.how, url: w.url, title: document.title.slice(0, 300) };
    post(body);
    if (w.long) came(id, w.text);
  }
  function maybe(b, how, sure) {
    const text = draft.get(b) || "";
    if (!text || secret(b) || waiting.some((w) => w.b === b && w.text === text)) return;
    const w = { b, text, how, at: Date.now() / 1000, url: location.href, long: b.tagName !== "INPUT" };
    if (sure) return sent(w);
    waiting.push(w);
    setTimeout(() => {
      const now = b.isConnected ? read(b) : "";
      // Enter that only made a new line, or a button that did something else, leaves the text standing
      if (!now || location.href !== w.url || (now !== text && !now.startsWith(text) && !text.startsWith(now))) return sent(w);
      waiting = waiting.filter((x) => x !== w);
    }, 1200);
  }

  const note = (e) => { const b = box(e.composedPath()[0]); if (!b || secret(b)) return; const t = read(b); if (e.type === "input") gone.delete(b); else if (gone.get(b) === t) return; if (t) draft.set(b, t); else if (!waiting.some((w) => w.b === b)) draft.delete(b); };
  addEventListener("input", note, true);
  addEventListener("change", note, true);
  addEventListener("keydown", (e) => {
    if (e.key !== "Enter" || e.shiftKey || e.isComposing) return;
    const b = box(e.composedPath()[0]);
    if (!b || secret(b) || /^dhriti-/.test(b.id || "")) return;
    const t = read(b); if (t) draft.set(b, t);          // also text that was pasted or already there
    maybe(b, "Enter", b.tagName === "INPUT");
  }, true);
  addEventListener("submit", (e) => { for (const b of draft.keys()) if (b.form && b.form === e.target) maybe(b, "form", true); }, true);
  addEventListener("click", (e) => {
    const hit = e.composedPath().find((n) => n.matches && n.matches('button,a,[role="button"],[type="submit"],[type="image"],[role="option"],[role="menuitem"]'));
    if (!hit) return;
    const label = [hit.getAttribute("aria-label"), hit.getAttribute("data-testid"), hit.id, hit.title, hit.textContent].join(" ").slice(0, 200);
    const says = /\b(send|submit|search|post|reply|comment|ask|publish|go|save|add|tweet|share|continue|next|done)\b/i.test(label.replace(/[-_]/g, " "));
    for (const [b, t] of draft) if (b.isConnected && t) maybe(b, "button", says && b.tagName === "INPUT" && !(b.form && b.form !== hit.closest("form")));
  }, true);
  // What kind of thing it was, from where it stood on the page, with the heading above it and the words around it.
  const tagLink = (e) => { try { const q = new URL(e.href).searchParams; return !q.has("id") && !/^\d*$/.test((e.textContent || "").trim()) && (q.has("tag") || (q.has("tags") && !/[ +]/.test(q.get("tags").trim()))); } catch (_) { return false; } };
  const RELATED = /related|recommend|similar|suggest|also (like|watch|read|search|ask)|more (like|from|videos)|up next|you (may|might)|discover|trending|popular|for you/i;
  const AD_HINT = /(^|[\s_-])(ad-slot|ad-box|ad-banner|ad-container|adunit|adsbygoogle|advertisement|sponsored|doubleclick|taboola|outbrain)([\s_-]|$)/i;
  function kindOf(hit, path) {
    const up = path.slice(path.indexOf(hit)).filter((n) => n.matches), inside = (sel) => up.find((n) => n.matches(sel)), u = new URL(location.href);
    const yt = /(^|\.)youtube\.com$/.test(u.hostname), one = (s, n) => clean(s).replace(/\s+/g, " ").slice(0, n);
    let under = "", card = hit;
    for (const n of up.slice(0, 14)) {
      if (n === document.body) break;
      if ((n.innerText || "").length < 400) card = n;
      if (!under) { const h = [...n.querySelectorAll("h1,h2,h3,h4,[role=heading]")].filter((x) => !hit.contains(x) && !x.contains(hit) && x.compareDocumentPosition(hit) & 4).pop(); if (h) under = one(h.innerText, 120); }
    }
    const named = up.slice(0, 10).map((n) => [n.id, String(n.className && n.className.baseVal === undefined ? n.className : ""), n.getAttribute("aria-label")].join(" ")).join(" ");
    const search = /[?&](q|query|search|search_query|keyword|k)=/.test(u.search), link = !!hit.href;
    const isAd = link && ((hit.rel || "").split(" ").includes("sponsored") || !!inside('ins.adsbygoogle,[data-ad],[data-ad-slot],[data-ad-client],[aria-label*="advertisement" i],[aria-label*="sponsored" i]') || AD_HINT.test(named) || AD_HINT.test(under));
    const kind = isAd ? "advertisement"
      : inside('[role="option"],[role="listbox"]') ? "suggestion under a text box"
      : link && (hit.rel.split(" ").includes("tag") || /\/(tags?|categor(y|ies)|genres?|characters?|artists?|topics?|hashtag|series|actors?|people|studios?)\//i.test(hit.pathname || "") || /\btags?\b/i.test(String(hit.className)) || tagLink(hit)) ? "tag or category"
      : yt && inside("#related,ytd-watch-next-secondary-results-renderer") ? "recommended beside a video"
      : yt && inside(".ytp-ce-element,.ytp-endscreen-content,.ytp-next-button,.ytp-autonav-endscreen") ? "recommended in the player"
      : yt && link && u.pathname === "/" ? "recommended on the home page"
      : inside("nav,header,footer,[role=navigation],[role=banner],ytd-guide-renderer") ? "menu"
      : link && (RELATED.test(under) || RELATED.test(named)) ? "recommended on the page"
      : link && search ? "search result"
      : link && inside("p,blockquote,[data-message-author-role]") ? "link in the text"
      : link ? "link on the page" : "button";
    return { kind, under, around: one(card.innerText, 1200) };
  }
  // What was clicked: a link with its words and where it leads, or a button's name.
  let lastClick = "";
  const clicked = (e) => {
    if (!e.isTrusted || !on.yes || e.button === 2) return;
    const path = e.composedPath(), hit = path.find((n) => n.matches && n.matches("a[href],area[href]")) || path.find((n) => n.matches && n.matches('button,[role="button"],[role="link"],[role="tab"],[role="option"],[role="menuitem"],[type="submit"],summary'));
    if (!hit || /^dhriti-/.test(hit.id || "")) return;
    const pic = hit.querySelector && hit.querySelector("img[alt]"), url = /^https?:/.test(hit.href || "") ? hit.href : "";
    const label = clean(hit.innerText || hit.getAttribute("aria-label") || hit.title || (pic && pic.alt) || hit.value || "").replace(/\s+/g, " ").slice(0, 1500);
    const key = label + url + Math.floor(Date.now() / 700);
    if ((!label && !url) || key === lastClick) return;
    lastClick = key;
    let detail = {}; try { detail = kindOf(hit, path); } catch (_) { /* the click itself is still kept */ }
    if (!e.detail) detail.hand = "keyboard";
    post({ move: true, at: Date.now() / 1000, label, url, detail });
  };
  addEventListener("click", clicked, true);
  addEventListener("auxclick", clicked, true);          // the middle button opens a new tab

  // Words that were marked and copied: what seemed worth taking along.
  addEventListener("copy", (e) => {
    const n = e.composedPath()[0], b = box(n) || (n && n.tagName === "INPUT" ? n : null), t = clean(b && b.value !== undefined ? b.value.slice(b.selectionStart || 0, b.selectionEnd || 0) : String(getSelection()));
    if (!on.yes || t.length < 2 || SIGN.test(location.pathname) || (b && (b.type === "password" || secret(b)))) return;
    post({ move: true, how: "copied", at: Date.now() / 1000, label: t.slice(0, 1500), url: "", detail: {} });
  }, true);

  addEventListener("pagehide", () => { for (const w of [...waiting]) sent(w); });

  // What came back under a long text (an AI's answer, a reply): all of it, once it stops growing.
  function came(id, q) {
    const flat = (s) => String(s || "").replace(/\s+/g, " ").trim(), mark = flat(q).slice(0, 80), t0 = Date.now();
    let last = "", same = 0, told = "";
    const iv = setInterval(() => {
      if (!alive()) return clearInterval(iv);
      const all = flat(document.body && document.body.innerText), i = all.lastIndexOf(mark), t = i < 0 ? "" : all.slice(i + flat(q).length).trim().slice(0, 40000);
      const busy = !!document.querySelector('[data-testid="stop-button"],button[aria-label*="Stop" i],[aria-busy="true"][data-message-author-role],.result-streaming');      // it still thinks or writes
      same = t && t === last && !busy ? same + 1 : 0; last = t;
      if (t.length > 40 && t !== told && (same >= 2 || told.length * 1.5 < t.length && t.length > 400)) { told = t; post({ id, after: t }); }
      if (same >= 45 || Date.now() - t0 > 1800000) clearInterval(iv);
    }, 2000);
    addEventListener("pagehide", () => { if (last.length > 40 && last !== told) post({ id, after: last }); }, { once: true });
  }

  // Searches that never touch a box of a page: the address bar, a suggestion, a link.
  if (window.top === window) {
    let href = "";
    const PLACE = /^(q|query|search|search_query|searchterm|search_term|keyword|keywords)$/i, SHORT = /^(k|p|s|text|wd|term)$/i;      // the short ones mean a search on search pages only
    const address = () => {
      if (location.href === href || !on.yes) return;
      href = location.href;
      const u = new URL(href);
      const page = /search|results|find|\/s\b/i.test(u.pathname) || /(^|\.)(yahoo|baidu)\./.test(u.hostname);
      for (const [k, v] of u.searchParams) if ((PLACE.test(k) || (page && SHORT.test(k))) && clean(v).length > 1 && !/^https?:/.test(v)) { post({ id: uid(), at: Date.now() / 1000, text: clean(v).slice(0, 20000), how: "address", url: href, title: "" }); return; }
    };
    look().then(address); setInterval(address, 500);
  }
})();
