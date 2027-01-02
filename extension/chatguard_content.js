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
  function fold(n,res,iv) {
    if(n.dataset.dhritiFolded)return;n.dataset.dhritiFolded="1";iv=iv||{};
    const card=document.createElement("section");card.className="dhriti-butler-fold";card.style.cssText="margin:12px 0;padding:13px 16px;border:1px solid #cbbd9f;border-left:4px solid #a47b3f;border-radius:5px;background:#f4f0e6;color:#21392f;font:15px/1.55 'Lora',Georgia,serif;box-shadow:0 5px 18px rgba(20,34,27,.1);";
    const title=document.createElement("div");title.textContent="I have folded this one answer from view, Sir.";title.style.cssText="color:#244b3d;font:400 21px/1.25 'Poiret One',Georgia,serif;margin-bottom:5px;";
    const reason=document.createElement("p");reason.textContent="The answer was judged outside the active goal. I have not blocked the chat or removed the answer; you may read it below.";reason.style.cssText="margin:0;color:#45564a;";
    const detail=document.createElement("details");detail.style.cssText="margin-top:10px;padding-top:8px;border-top:1px solid #d8c9aa;";
    const summary=document.createElement("summary");summary.textContent="Why I intervened";summary.style.cssText="cursor:pointer;color:#244b3d;font:600 10px/1.5 Montserrat,sans-serif;letter-spacing:.08em;";
    const list=document.createElement("dl");list.style.cssText="display:grid;grid-template-columns:120px minmax(0,1fr);gap:5px 9px;margin:9px 0 0;font:12px/1.5 Montserrat,sans-serif;";
    const scoreVal = iv.confidence != null ? iv.confidence : (res.score != null ? res.score : null);
    const scoreTxt = scoreVal != null ? (typeof scoreVal === "number" ? scoreVal.toFixed(2) : String(scoreVal)) : "Not supplied";
    const topicVal = res.topic || (res.trail_entry && res.trail_entry.topic) || "";
    const facts=[
      ["Active goal",iv.goal||res.closest_goal||"No named goal supplied"],
      ...(topicVal ? [["Detected topic", topicVal]] : []),
      ["Assessment",iv.reason||res.why||"No further explanation was returned."],
      ["Similarity / score",scoreTxt],
      ["Decision source",iv.decision_source||res.by||"Focus Judge"],
      ["Consecutive replies",String((iv.streak||(res.tracker||{}).off_in_a_row)||"—")],
      ["Setting",iv.setting||"On"],
    ];
    facts.forEach(([label,value])=>{const dt=document.createElement("dt");dt.textContent=label;dt.style.cssText="margin:0;color:#7a776a;font-weight:600;";const dd=document.createElement("dd");dd.textContent=String(value);dd.style.cssText="margin:0;color:#34483b;overflow-wrap:anywhere;";list.append(dt,dd);});
    detail.append(summary,list);
    const actRow=document.createElement("div");actRow.style.cssText="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px;";
    const btn=document.createElement("button");btn.type="button";btn.textContent="Show this answer";btn.style.cssText="background:#244b3d;color:#f8f4e9;border:1px solid #244b3d;border-radius:4px;padding:7px 12px;font:600 11px/1.4 Montserrat,sans-serif;cursor:pointer;";
    const previous=n.style.display;btn.onclick=()=>{n.style.display=previous;card.remove();if(!chrome.extension.inIncognitoContext)chrome.runtime.sendMessage({type:"DAEMON_CALL",path:"/api/focus/intervention",body:{stage:"revealed",surface:"chat",setting:iv.setting||"on",private:false}},()=>void chrome.runtime.lastError);};
    actRow.append(btn);
    if(res.text_sha256&&!chrome.extension.inIncognitoContext){
      const fix=document.createElement("button");fix.type="button";fix.textContent="This belongs to my goal";fix.style.cssText="background:transparent;color:#244b3d;border:1px solid #244b3d;border-radius:4px;padding:7px 12px;font:600 11px/1.4 Montserrat,sans-serif;cursor:pointer;";
      fix.onclick=()=>{fix.disabled=true;fix.textContent="Saved — showing…";chrome.runtime.sendMessage({type:"DAEMON_CALL",path:"/api/focus/correct",body:{text_sha256:res.text_sha256,on_focus:true,source:"chatguard_fold"}},()=>{void chrome.runtime.lastError;n.style.display=previous;card.remove();});};
      actRow.append(fix);
    }
    card.append(title,reason,detail,actRow);if(n.parentNode)n.parentNode.insertBefore(card,n);n.style.display="none";
    if(!chrome.extension.inIncognitoContext)chrome.runtime.sendMessage({type:"DAEMON_CALL",path:"/api/focus/intervention",body:{stage:"folded",surface:"chat",prompt_sha256:res.text_sha256||"",streak:(res.tracker||{}).off_in_a_row||0,
      threshold:iv.threshold||3,setting:iv.setting||"on",decision_source:iv.decision_source||res.by||"focus judge",reason:iv.reason||res.why||"",
      confidence:iv.confidence==null?res.score:iv.confidence,private:false}},()=>void chrome.runtime.lastError);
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
    const iv=j.intervention||{setting:lv,goal:j.closest_goal||"",reason:j.why||"",decision_source:j.by||"Focus Judge",confidence:j.score,streak:(j.tracker||{}).off_in_a_row||0,threshold:(j.limits||{}).chat_in_a_row||3};
    const streak=Number((j.tracker||{}).off_in_a_row||0),threshold=Number(iv.threshold||3);
    const salutation=(iv.address||"sir").toLowerCase()==="sir"?"Sir,":(iv.address||"Sir")+",";
    const details=[{label:"Conversation",value:PLACE},{label:"Completed replies",value:streak+" consecutive replies judged outside the goal"},
      {label:"Active goal",value:iv.goal||j.closest_goal||"No goal was supplied to this check."},{label:"Assessment",value:iv.reason||j.why||"No further reason was returned."},
      {label:"Decision source",value:iv.decision_source||j.by||"Focus Judge"},{label:"Confidence score",value:iv.confidence==null?(j.score==null?"Not supplied":String(j.score)):String(iv.confidence)}];
    const report=stage=>{if(chrome.extension.inIncognitoContext)return;try{chrome.runtime.sendMessage({type:"DAEMON_CALL",path:"/api/focus/intervention",body:{
      stage,surface:"chat",prompt_sha256:j.text_sha256||"",streak,threshold,setting:iv.setting||lv,decision_source:iv.decision_source||j.by||"focus judge",
      reason:iv.reason||j.why||"",confidence:iv.confidence==null?j.score:iv.confidence,private:false}},()=>void chrome.runtime.lastError);}catch(_){}};
    if(j.meta_prompt&&F&&F.butler){F.butler(j.meta_prompt,"butler",{persistent:true,details:[{label:"Kind",value:"Self-analysis loop notice"},{label:"Decision source",value:"Dhriti's conversation-pattern observer"}]});report("meta_notice");return;}
    if(j.verdict==="off"&&streak===2&&streak<threshold&&F&&F.butler){
      const remaining=threshold-streak,canFold=iv.setting==="on"&&!goalAutoPrompt&&iv.fold_allowed!==false;
      const next=canFold?(remaining===1?"If the next completed reply also falls outside this goal, your On setting allows me to fold that one answer from view. I will not close the conversation, and you can reveal the answer.":`Your On setting permits me to fold only the particular answer if ${remaining} more consecutive replies fall outside this goal. The conversation itself remains open.`)
        :"Your current setting is Watch. I will not fold an answer or stop this conversation. At the attention threshold I shall remind you, leaving every reply available.";
      F.butler(`${salutation} I have now seen two completed replies in this conversation that do not appear to serve “${iv.goal||j.closest_goal||"the active goal"}”. This is my assessment, not a certainty. ${next}`,"butler",
        {persistent:true,correctHash:chrome.extension.inIncognitoContext?"":j.text_sha256,details:[...details,{label:"Threshold",value:String(threshold)+" consecutive off-goal replies"},{label:"What happens next",value:next}]});
      report("warning_shown");
    }
    if(j.action!=="remind")return;
    if(iv.setting==="on"&&!goalAutoPrompt&&node){fold(node,j,iv);return;}
    if(F&&F.butler){const msg=`${salutation} I have reached the ${streak}-reply attention threshold for this goal. Your setting is Watch, so this is a reminder only: I have not hidden an answer or blocked the conversation.`;
      F.butler(msg,"butler",{persistent:true,correctHash:chrome.extension.inIncognitoContext?"":j.text_sha256,details:[...details,{label:"Action taken",value:"Reminder only; the chat and all replies remain available."}]});report("reminder_shown");}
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
