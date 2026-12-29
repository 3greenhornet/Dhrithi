/* In-app Guide & FAQ reader: serves the live repository docs with categories,
   instant search, and a safe DOM-based markdown renderer (zero raw innerHTML). */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id), { el, get, post, say, note } = window.Dhriti;
  let active = location.hash.slice(1) || "user-guide";
  let armedRecipe = "";

  async function renderRecipesBox() {
    const wrap = el("section", { className: "g-rwrap" }, el("p", { className: "hint", textContent: "Loading one-click recipes…" }));
    try {
      const r = await get("/api/tester/recipes");
      const list = r.recipes || [], undo = r.undo;
      const head = el("div", { className: "g-rhead" },
        el("strong", { textContent: "One-Click Recipes (applies all switches together)" }),
        undo ? el("button", {
          type: "button", className: "chip",
          textContent: `Undo “${undo.label}”`,
          onclick: async () => {
            try {
              const res = await post("/api/tester/recipe", { undo: true });
              note(`Restored ${res.restored.length} switch${res.restored.length === 1 ? "" : "es"}.`);
              loadDoc("recipes");
            } catch (e) { $("msg").textContent = say(e); }
          },
        }) : el("span", { className: "hint", textContent: "Undo appears here after you apply a recipe." }));
      const cards = list.map((rec) => {
        const changes = Object.entries(rec.set).map(([k, v]) => `${k} → ${v}`).join(" · ");
        const armed = armedRecipe === rec.id;
        return el("div", { className: "g-rcard" + (rec.active ? " on" : "") },
          el("h3", { textContent: rec.title + (rec.active ? " · active" : "") }),
          el("p", { textContent: rec.desc }),
          el("p", { className: "hint", textContent: changes }),
          el("button", {
            type: "button",
            className: "chip" + (rec.active ? "" : " main"),
            textContent: rec.active ? "Already active" : armed ? "Press again to turn blocking ON" : "Apply",
            disabled: rec.active,
            onclick: async () => {
              if (rec.confirm && armedRecipe !== rec.id) {
                armedRecipe = rec.id;
                loadDoc("recipes");
                return;
              }
              armedRecipe = "";
              try {
                const res = await post("/api/tester/recipe", { id: rec.id });
                const skip = res.skipped && res.skipped.length ? ` (${res.skipped.join(", ")} kept locked)` : "";
                note(`Applied “${rec.title}”${skip}. Use Undo above to revert.`);
                loadDoc("recipes");
              } catch (e) { $("msg").textContent = say(e); }
            },
          }));
      });
      wrap.replaceChildren(head, el("div", { className: "g-recipes" }, ...cards), el("hr"));
    } catch (e) {
      wrap.replaceChildren(el("p", { className: "hint", textContent: "One-click recipes unavailable: " + say(e) }));
    }
    return wrap;
  }

  function inline(text) {
    const out = [];
    const rx = /(`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*|\[[^\]]+\]\([^)]+\))/g;
    let last = 0, m;
    while ((m = rx.exec(text)) !== null) {
      if (m.index > last) out.push(text.slice(last, m.index));
      const tok = m[0];
      if (tok.startsWith("`")) out.push(el("code", { textContent: tok.slice(1, -1) }));
      else if (tok.startsWith("**")) out.push(el("strong", { textContent: tok.slice(2, -2) }));
      else if (tok.startsWith("*")) out.push(el("em", { textContent: tok.slice(1, -1) }));
      else {
        const lm = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(tok);
        if (lm && /^(https?:\/\/|\/)/.test(lm[2])) out.push(el("a", { className: "link", href: lm[2], target: "_blank", rel: "noopener noreferrer", textContent: lm[1] }));
        else out.push(lm ? lm[1] : tok);
      }
      last = rx.lastIndex;
    }
    if (last < text.length) out.push(text.slice(last));
    return out;
  }

  function renderMd(md) {
    const lines = String(md || "").replace(/\r\n/g, "\n").split("\n");
    const root = document.createDocumentFragment();
    let i = 0;
    while (i < lines.length) {
      const line = lines[i];
      if (!line.trim()) { i++; continue; }
      if (/^```/.test(line.trim())) {
        const buf = []; i++;
        while (i < lines.length && !/^```/.test(lines[i].trim())) { buf.push(lines[i]); i++; }
        i++;
        root.append(el("pre", {}, el("code", { textContent: buf.join("\n") })));
        continue;
      }
      if (/^#{1,4}\s/.test(line)) {
        const lvl = line.match(/^#+/)[0].length;
        root.append(el(`h${lvl}`, {}, ...inline(line.slice(lvl + 1).trim())));
        i++; continue;
      }
      if (/^>\s?/.test(line)) {
        const buf = [];
        while (i < lines.length && /^>\s?/.test(lines[i])) { buf.push(lines[i].replace(/^>\s?/, "")); i++; }
        root.append(el("blockquote", {}, ...inline(buf.join(" "))));
        continue;
      }
      if (/^\|.*\|$/.test(line.trim()) && i + 1 < lines.length && /^\|[\s:-]+\|/.test(lines[i + 1].trim())) {
        const splitRow = (r) => r.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
        const head = splitRow(line); i += 2;
        const body = [];
        while (i < lines.length && /^\|.*\|$/.test(lines[i].trim())) { body.push(splitRow(lines[i])); i++; }
        root.append(el("table", {},
          el("thead", {}, el("tr", {}, ...head.map((c) => el("th", {}, ...inline(c))))),
          el("tbody", {}, ...body.map((r) => el("tr", {}, ...r.map((c) => el("td", {}, ...inline(c))))))));
        continue;
      }
      if (/^[-*]\s+/.test(line.trim())) {
        const items = [];
        while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
          items.push(el("li", {}, ...inline(lines[i].trim().replace(/^[-*]\s+/, ""))));
          i++;
        }
        root.append(el("ul", {}, ...items));
        continue;
      }
      if (/^\d+\.\s+/.test(line.trim())) {
        const items = [];
        while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
          items.push(el("li", {}, ...inline(lines[i].trim().replace(/^\d+\.\s+/, ""))));
          i++;
        }
        root.append(el("ol", {}, ...items));
        continue;
      }
      if (/^---+$/.test(line.trim())) { root.append(el("hr")); i++; continue; }
      const pbuf = [line]; i++;
      while (i < lines.length && lines[i].trim() && !/^(#{1,4}\s|```|>|[-*]\s|\d+\.\s|\||---+$)/.test(lines[i].trim())) {
        pbuf.push(lines[i]); i++;
      }
      root.append(el("p", {}, ...inline(pbuf.join(" "))));
    }
    return root;
  }

  function drawNav(docs, currentId) {
    const groups = new Map();
    for (const d of docs) {
      if (!groups.has(d.category)) groups.set(d.category, []);
      groups.get(d.category).push(d);
    }
    const nodes = [];
    for (const [cat, list] of groups) {
      nodes.push(el("div", { className: "g-cat", textContent: cat }));
      for (const d of list) {
        nodes.push(el("button", {
          type: "button",
          className: "g-item" + (d.id === currentId ? " on" : ""),
          textContent: d.title,
          onclick: () => loadDoc(d.id),
        }));
      }
    }
    $("gnav").replaceChildren(...nodes);
  }

  async function loadDoc(id) {
    active = id;
    history.replaceState(null, "", "#" + id);
    $("gclear").hidden = true;
    $("msg").textContent = "";
    try {
      const r = await get(`/api/guide?id=${encodeURIComponent(id)}`);
      const docs = r.docs || [];
      drawNav(docs, id);
      const doc = docs.find((d) => d.id === id) || docs[0];
      if (!doc || !doc.text) { $("gdoc").replaceChildren(el("p", { className: "hint", textContent: "That document was not found." })); return; }
      const meta = el("p", { className: "hint", textContent: `${doc.category} · ${doc.path}` });
      if (id === "recipes") {
        const box = await renderRecipesBox();
        $("gdoc").replaceChildren(meta, box, renderMd(doc.text));
      } else {
        $("gdoc").replaceChildren(meta, renderMd(doc.text));
      }
      window.scrollTo(0, 0);
    } catch (e) {
      $("msg").textContent = say(e);
    }
  }

  $("gsearch").onsubmit = async (e) => {
    e.preventDefault();
    const q = $("gq").value.trim();
    if (!q) return loadDoc(active);
    $("gclear").hidden = false;
    $("msg").textContent = "";
    try {
      const r = await get(`/api/guide?q=${encodeURIComponent(q)}`);
      const docs = r.docs || [];
      drawNav(docs, "");
      const hits = docs.filter((d) => d.match);
      $("gdoc").replaceChildren(
        el("h2", { textContent: `${hits.length} document${hits.length === 1 ? "" : "s"} matching “${q}”` }),
        ...(hits.length ? hits.map((h) => {
          const open = () => loadDoc(h.id);
          return el("div", {
            className: "g-hit",
            role: "button",
            tabIndex: 0,
            aria: { label: `Open ${h.title}` },
            onclick: open,
            onkeydown: (e) => {
              if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); }
            },
          },
          el("strong", { textContent: `${h.title} ` }),
          el("span", { className: "hint", textContent: `(${h.category} · ${h.path})` }),
          h.snippet ? el("p", { className: "w", textContent: `…${h.snippet}…` }) : "");
        })
          : [el("p", { className: "hint", textContent: "No matches found." })])
      );
    } catch (err) {
      $("msg").textContent = say(err);
    }
  };
  $("gclear").onclick = () => { $("gq").value = ""; loadDoc(active); };

  loadDoc(active);
})();
