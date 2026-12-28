/*
 * chatguard_content.js: AI-chat watcher (tester feature "chat_guard").
 *
 * Never blocks, redirects, or edits the chat or its input box.
 *  - watch: each prompt you send is measured by the daemon (local
 *    embedding model). The pill (focus_bar.js) shows its topic, then
 *    what the answer covers and whether it serves today's focus.
 *  - on: additionally, an answer to an off-plan prompt is folded once it
 *    has stopped changing for ~2 s. One click shows it again.
 * Prompt text goes to the loopback daemon only; the ledger stores a hash.
 */
(() => {
  "use strict";
  if (window.__dhritiChatWatch) return;
  window.__dhritiChatWatch = true;

  // Remove anything left by the pre-2026-12 guard.
  document.querySelectorAll(".dhriti-sealed").forEach((n) => n.classList.remove("dhriti-sealed"));
  document.querySelectorAll(".dhriti-card").forEach((n) => n.remove());

  const host = location.hostname;
  const SITE = {
    "chatgpt.com": { user: '[data-message-author-role="user"], [data-user-message-bubble]', bot: '[data-message-author-role="assistant"], [data-turn-response]' },
    "chat.openai.com": { user: '[data-message-author-role="user"], [data-user-message-bubble]', bot: '[data-message-author-role="assistant"], [data-turn-response]' },
    "claude.ai": { user: '[data-testid="user-message"]', bot: '.font-claude-response, .font-claude-message, [data-is-streaming]' },
    "gemini.google.com": { user: "user-query", bot: "model-response" },
    "chat.deepseek.com": { user: null, bot: ".ds-markdown" },
  }[host] || { user: null, bot: null };

  // ChatGPT keeps the chats opened before in the same page, hidden (2026-12-25): only what is laid out belongs to this one.
  const SAID = /^\s*ChatGPT said:\s*/;
  const shown = (sel) => [...document.querySelectorAll(sel)].filter((n) => n.getClientRects().length > 0);

  const level = () => (self.__dhriti ? self.__dhriti.level("chat_guard") : Promise.resolve("watch"));
  // With an active goal, "watch" becomes gentle intervention automatically.
  // An explicit "off" remains an opt-out; we never turn blocking on.
  async function goalAwareLevel() {
    const configured = await level();
    if (configured !== "watch") return { level: configured, goalAuto: false };
    try {
      const snapshot = await new Promise((resolve) => {
        chrome.runtime.sendMessage(
          { type: "DAEMON_CALL", path: "/api/focus/get", body: {} },
          (reply) => { void chrome.runtime.lastError; resolve(reply || {}); }
        );
      });
      if (snapshot && snapshot.ok && Array.isArray(snapshot.goals) && snapshot.goals.length) {
        return { level: "on", goalAuto: true };
      }
    } catch (_) { /* no live snapshot: retain the configured watch-only behaviour */ }
    return { level: configured, goalAuto: false };
  }
  const ask = (type, body) => new Promise((res) => {
    try { chrome.runtime.sendMessage({ type, body }, (r) => res(r || { ok: false, error: chrome.runtime.lastError && chrome.runtime.lastError.message })); }
    catch (e) { res({ ok: false, error: String(e) }); }
  });
  const thread = () => location.pathname.replace(/\/+$/, "") || "/";

  document.querySelectorAll("#dhriti-chatwatch").forEach((n) => n.remove());   // box of an older version
  const PLACE = { "chatgpt.com": "ChatGPT", "chat.openai.com": "ChatGPT", "claude.ai": "Claude", "gemini.google.com": "Gemini", "chat.deepseek.com": "DeepSeek", "copilot.microsoft.com": "Copilot", "grok.com": "Grok", "www.meta.ai": "Meta AI", "chat.mistral.ai": "Mistral", "poe.com": "Poe", "duck.ai": "Duck.ai" }[host] || host;
  // A new chat gets its own address only after the first message: keep one key across that change.
  // Until then the key is its own: with the bare address every new chat became one and the same (2026-12-24).
  // ChatGPT now gives a passing address (/c/local-...) before the real one: that is still the new chat (2026-12-25).
  const NEW = /^\/(new|app|chat)?$|\/local-/, fresh = () => `${host}/new-${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
  let chatKey = NEW.test(thread()) ? fresh() : host + thread(), chatAt = thread(), wasKey = "";
  const chat = () => {
    const t = thread();
    if (t !== chatAt) {
      wasKey = "";
      if (NEW.test(t)) chatKey = fresh();
      else { if (NEW.test(chatAt) && Date.now() - lastSent < 60000) wasKey = chatKey; chatKey = host + t; }      // the new chat got its address
      chatAt = t;
    }
    return chatKey;
  };
  let lastSent = 0;
  setInterval(chat, 1000);       // the address must be noticed when it comes, not at the next message

  // ------------------------------------------------------ fold an answer
  function lastBot() {
    if (!SITE.bot) return null;
    const all = shown(SITE.bot);
    let n = all[all.length - 1] || null;
    if (n && host === "chat.deepseek.com") n = n.parentElement || n;
    return n;
  }
  // Resolves with the new assistant node once its text stops changing (~2 s).
  function waitReply(before) {
    return new Promise((resolve) => {
      const t0 = Date.now();
      let last = -1, stable = 0;
      const iv = setInterval(() => {
        const n = lastBot();
        if (Date.now() - t0 > 180000) { clearInterval(iv); resolve(null); return; }
        if (!n || n === before) return;
        const len = (n.textContent || "").length;
        const streaming = n.getAttribute && n.getAttribute("data-is-streaming") === "true";
        stable = len > 0 && len === last && !streaming ? stable + 1 : 0;
        last = len;
        if (stable >= 3) { clearInterval(iv); resolve(n); }
      }, 700);
    });
  }
  // A site whose answers have no known mark: what stands after the question once it stops growing.
  function textAfter(q) {
    const flat = (s) => String(s || "").replace(/\s+/g, " "), mark = flat(q).trim().slice(0, 60);
    return new Promise((resolve) => {
      const t0 = Date.now(); let last = "", stable = 0;
      const iv = setInterval(() => {
        const all = flat((document.querySelector("main") || document.body).innerText), i = all.lastIndexOf(mark), t = i < 0 ? "" : all.slice(i + flat(q).trim().length).trim();
        stable = t.length > 20 && t === last ? stable + 1 : 0; last = t;
        if (stable >= 4 || Date.now() - t0 > 120000) { clearInterval(iv); resolve(t.slice(0, 20000)); }
      }, 700);
    });
  }
  function fold(n, res) {
    if (n.dataset.dhritiFolded) return;
    n.dataset.dhritiFolded = "1";
    const card = document.createElement("div");
    card.style.cssText = "margin:8px 0;padding:10px 14px;border:1px dashed rgba(139,120,246,.6);border-radius:10px;" +
      "font:13px system-ui,sans-serif;color:inherit;display:flex;gap:12px;align-items:center;justify-content:space-between";
    const txt = document.createElement("span");
    txt.textContent = `Answer folded: ${res.tracker ? res.tracker.off_in_a_row : "several"} replies in a row off today's focus (${res.why || "off focus"}).`;
    const btn = document.createElement("button");
    btn.textContent = "Show answer";
    btn.style.cssText = "font:inherit;cursor:pointer;padding:4px 10px;border-radius:8px;border:1px solid currentColor;background:transparent;color:inherit";
    const prev = n.style.display;
    btn.onclick = () => { n.style.display = prev; card.remove(); };
    n.style.display = "none";
    n.parentNode.insertBefore(card, n);
  }

  // ------------------------------------------------ the chat so far
  // The first exchange and the last four as they stand on the page, without the question just sent.
  // They go to the daemon on this laptop, are compared there and dropped (dhriti/chat_context.py).
  function talk(text) {
    const all = shown([SITE.user, SITE.bot].filter(Boolean).join(",") || "x-none").filter((n) => !SITE.bot || !(n.parentElement && n.parentElement.closest(SITE.bot)));
    const mine = (n) => !!SITE.user && n.matches(SITE.user), asked = all.some(mine), pairs = [];
    for (const n of all) {
      if (mine(n)) pairs.push({ q: n, a: [] });
      else if (asked && pairs.length) pairs[pairs.length - 1].a.push(n);
      else if (!asked) pairs.push({ q: null, a: [n] });        // a site whose questions cannot be told apart: the answers alone
    }
    const flat = (s, max) => String(s || "").replace(/\s+/g, " ").trim().slice(0, max), now = flat(text, 80);
    const read = (p) => ({ q: p.q ? flat(p.q.textContent, 300) : "", a: flat(p.a.map((n) => n.textContent.replace(SAID, "")).join(" "), 700) });
    const is = (p) => text !== "\u0000" && p && p.q && (flat(p.q.innerText || p.q.textContent, 400).includes(now) || !p.a.length);
    if (is(pairs[pairs.length - 1])) pairs.pop();
    const whole = (p) => ({ q: flat(p.q && (p.q.innerText || p.q.textContent), 6000), a: flat(p.a.map((n) => (n.innerText || n.textContent).replace(SAID, "")).join(" "), 20000) });
    return { first: pairs.length ? read(pairs[0]) : null, last: pairs.slice(-4).map(read), all: asked ? pairs.slice(-60).map(whole) : [] };
  }
  /** For the pill's "Read this whole chat": what stands on the page now, nothing sent to the chat. */
  window.__dhritiChat = () => ({ key: chat(), place: PLACE, all: talk("\u0000").all });

  // An older chat that is opened goes into the full record as it stands, each exchange once (dhriti/record.py).
  let stood = { at: "", n: 0, same: 0, done: "" };
  setInterval(async () => {
    try { if (!chrome.runtime.id) return; } catch (_) { return; }
    if (document.hidden || !SITE.user || stood.done === location.href) return;
    const n = shown(SITE.user + "," + SITE.bot).length;
    stood = stood.at === location.href && stood.n === n ? { ...stood, same: stood.same + 1 } : { ...stood, at: location.href, n, same: 0 };
    if (!n || stood.same < 3 || Date.now() - lastSent < 60000) return;      // still loading, or a live message that is kept by itself
    stood.done = location.href;
    const D = self.__dhriti;
    if (!D || await D.level("full_record") !== "on" || (chrome.extension.inIncognitoContext && await D.level("record_private") !== "on")) return;
    const all = talk("\u0000").all.filter((x) => x.a);
    if (all.length) chrome.runtime.sendMessage({ type: "RECORD_SEEN", body: { chat: all, place: PLACE, url: location.href } }, () => void chrome.runtime.lastError);
  }, 2000);

  // -------------------------------------------------- detect prompts sent
  const recent = new Map();
  async function onPrompt(text) {
    try { if (!chrome.runtime.id) return; } catch (_) { return; }   // cut off by an extension update
    text = (text || "").trim();
    if (text.length < 3) return;
    const key = text.replace(/\s+/g, " ").slice(0, 200);        // the box and the page break lines differently
    if (recent.has(key) && Date.now() - recent.get(key) < 15000) return;
    recent.set(key, Date.now());
    chat(); lastSent = Date.now();
    const policy = await goalAwareLevel(), lv = policy.level, goalAutoPrompt = policy.goalAuto;
    const watching = !!window.__dhritiFocus && !!self.__dhriti && await self.__dhriti.level("springboard") !== "off" && await self.__dhriti.level("checklist_overlay") !== "off";
    const D = self.__dhriti, recording = !!D && await D.level("full_record") === "on" && (!chrome.extension.inIncognitoContext || await D.level("record_private") === "on");
    if (lv === "off" && !watching && !recording) return;
    // the full record: the question at once, the answer when it stands, whether or not the model answers
    const keep = (answer) => { if (recording) try { chrome.runtime.sendMessage({ type: "RECORD_SEEN", body: { said: text, place: PLACE, url: location.href, answer } }, () => void chrome.runtime.lastError); } catch (_) { /* updated meanwhile */ } };
    if (!watching) keep("");
    const before = lastBot(), tkey = chat(), was = wasKey, F = window.__dhritiFocus;
    const live = (x) => { if (F) F.live({ place: PLACE, query: text, ...x }); };
    const daemon = (path, body) => new Promise((r) => chrome.runtime.sendMessage({ type: "DAEMON_CALL", path, body }, (a) => { void chrome.runtime.lastError; r(a || { ok: false, error: "no reply" }); }));
    if (lv !== "off" && !chrome.extension.inIncognitoContext) ask("CHAT_CHECK", { prompt: text, host, thread: thread() });   // ordinary-window dashboard counts only
    let id = "", kept = null;
    if (watching) {
      const context = talk(text);
      live({ phase: "reading", turns: context.last.length });
      const body = { text, surface: "chat", place: PLACE, key: tkey, was, context, private: !!chrome.extension.inIncognitoContext };
      kept = await daemon("/api/focus/trail_add", body);
      for (let i = 0; i < 6 && kept.error === "daemon unreachable"; i++) {     // it restarts itself after an update: a message sent just then must not be lost
        await new Promise((r) => setTimeout(r, 5000)); kept = await daemon("/api/focus/trail_add", body);
      }
      id = kept.entry ? kept.entry.id : "";
      live(!kept.ok ? { phase: "done", error: kept.error } : kept.hidden ? { phase: "done", hidden: true } : { phase: "answer", trail: kept });
    }
    // Judge the exchange, not the prompt: a short "I don't understand" is
    // on focus when the answer is about the goal. One reply never acts;
    // only several off-focus replies does (limit on the tester page).
    // Sites rename the parts of their pages (ChatGPT did): when the known mark is nowhere, what stands after the question counts.
    const byText = SITE.bot ? new Promise((r) => setTimeout(() => r(!shown(SITE.bot).length), 6000)) : Promise.resolve(true), wait = byText.then((lost) => (lost ? textAfter(text) : null));
    const node = SITE.bot ? await Promise.race([waitReply(before), wait.then((t) => (t === null ? new Promise(() => {}) : null))]) : null;
    const reply = node ? (node.innerText || node.textContent || "").replace(SAID, "").slice(0, 20000) : (await wait) || "";
    keep(reply);
    if (lv === "off" && !watching) return;
    if (id) live({ phase: "checking", trail: kept });
    const j = await daemon("/api/focus/judge", { text: `User: ${text}\nAssistant: ${reply.slice(0, 1500)}`, kind: "chat", surface: lv === "off" ? "trail" : "chat", key: tkey, trail_id: id, reply: id ? reply.slice(0, 6000) : "", private: !!chrome.extension.inIncognitoContext });
    if (id) live(j.ok ? { phase: "done", trail: j.trail, quiet: j.action === "remind" || j.granted }
      : { phase: "done", error: j.error, trail: await daemon("/api/focus/trail_none", { id }) });
    if (lv === "off" || !j || !j.ok) return;
    if (j.meta_prompt && F) {
      F.prompt({ mode: "banner", surface: "chat", title: "Butler noticed a self-analysis / meta loop",
        why: j.meta_prompt, onFocusHash: j.text_sha256, grantMinutes: 20, backLabel: "Keep going" });
      return;
    }
    if (j.action !== "remind") return;
    if (lv === "on" && !goalAutoPrompt && node) fold(node, j);
    if (F) F.prompt({ mode: "banner", surface: "chat", title: `${j.tracker.off_in_a_row} answers in a row, not about your goals`,
      why: "The chat is not blocked.", onFocusHash: j.text_sha256, grantMinutes: 20, backLabel: "Dismiss" });
  }

  // 1) Rendered user messages (most reliable where selectors are known).
  if (SITE.user) {
    let acted = 0;              // Enter or a button, by the person: a link to an older chat does not send anything
    document.addEventListener("keydown", (e) => { if (e.isTrusted && e.key === "Enter") acted = Date.now(); }, true);
    document.addEventListener("click", (e) => {
      const t = e.isTrusted && e.target && e.target.closest ? e.target : null;
      if (t && t.closest("a[href]")) acted = 0; else if (t && t.closest("button, [role='button']")) acted = Date.now();
    }, true);
    const seen = new WeakSet();
    document.querySelectorAll(SITE.user).forEach((n) => seen.add(n)); // history already on the page
    new MutationObserver(() => {
      document.querySelectorAll(SITE.user).forEach((n) => {
        if (seen.has(n)) return;
        seen.add(n);
        // An older chat that is opened, and older messages that load while scrolling (ChatGPT, 2026-12-25), are new to the page and not new.
        if (Date.now() - acted > 10000 || shown(SITE.user).pop() !== n) return;
        setTimeout(() => onPrompt(n.innerText || n.textContent), 300);
      });
    }).observe(document.documentElement, { childList: true, subtree: true });
  }
  {
    // 2) Always also: read the composer when Enter is pressed or a send button is clicked.
    // Sites rename their message elements without notice (Gemini did); this keeps
    // prompts detected either way. onPrompt drops duplicates within 15 s.
    const composerText = () => {
      const a = document.activeElement;
      const c = a && (a.tagName === "TEXTAREA" || a.isContentEditable) ? a : document.querySelector("textarea, [contenteditable='true']");
      return c ? (c.value != null ? c.value : c.innerText) : "";
    };
    document.addEventListener("keydown", (e) => {
      if (e.target && /^dhriti-/.test(e.target.id || "")) return;   // typed into Dhriti's own box, not the chat
      if (e.key === "Enter" && !e.shiftKey && !e.isComposing) onPrompt(composerText());
    }, true);
    document.addEventListener("click", (e) => {
      const b = e.target && e.target.closest && e.target.closest("button, [role='button']");
      if (b && /send|submit/i.test((b.getAttribute("aria-label") || "") + (b.getAttribute("data-testid") || "") + (b.className || ""))) onPrompt(composerText());
    }, true);
  }

})();
