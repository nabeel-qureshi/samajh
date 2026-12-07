/* Samajh front end. Plain JavaScript, no internet needed.
   All text that comes from data is inserted with textContent (never as HTML). */
(function () {
  "use strict";
  const KEY = document.querySelector('meta[name="samajh-key"]').content;
  const app = document.getElementById("app");
  const S = { step: 1, ws: null, table: null, recipes: null, picked: null, params: {}, result: null, learn: true, previewTable: null };

  // ---------------------------------------------------------------- helpers
  function h(tag, attrs, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "class") el.className = v;
      else if (k === "text") el.textContent = v;
      else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else if (v === true) el.setAttribute(k, "");
      else el.setAttribute(k, v);
    }
    for (const kid of kids.flat()) {
      if (kid === null || kid === undefined || kid === false) continue;
      el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
    }
    return el;
  }
  const fmt = (n) => (typeof n === "number" ? n.toLocaleString("en-GB") : n);
  const plural = (n, w) => `${fmt(n)} ${w}${n === 1 ? "" : "s"}`;

  async function api(path, opts = {}) {
    opts.headers = Object.assign({ "X-Samajh-Key": KEY }, opts.headers || {});
    const r = await fetch(path, opts);
    const isJson = (r.headers.get("content-type") || "").includes("json");
    const body = isJson ? await r.json() : await r.text();
    if (!r.ok) throw new Error((body && body.error) || (body && body.detail) || String(body) || "Something went wrong");
    return body;
  }
  const post = (path, data) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });

  function busy(on, text) {
    const b = document.getElementById("busy");
    b.hidden = !on;
    if (text) document.getElementById("busy-text").textContent = text;
  }
  async function download(path, fallbackName) {
    busy(true, "Preparing your download…");
    try {
      const r = await fetch(path, { headers: { "X-Samajh-Key": KEY } });
      if (!r.ok) throw new Error(await r.text());
      const blob = await r.blob();
      const cd = r.headers.get("content-disposition") || "";
      const m = cd.match(/filename="([^"]+)"/);
      const a = h("a", { href: URL.createObjectURL(blob), download: m ? m[1] : fallbackName });
      document.body.append(a); a.click(); a.remove();
    } catch (e) { alertBox(e.message); } finally { busy(false); }
  }
  function alertBox(msg) {
    const old = document.getElementById("err"); if (old) old.remove();
    app.prepend(h("div", { id: "err", class: "error", role: "alert", text: msg }));
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
  function go(step) {
    S.step = step; render();
    app.focus({ preventScroll: true }); window.scrollTo({ top: 0 });
  }

  // ---------------------------------------------------------------- nav
  document.querySelectorAll(".steps button").forEach((b) => b.addEventListener("click", () => go(+b.dataset.step)));
  function updateNav() {
    const has = S.ws && S.ws.tables.length > 0;
    const allowed = { 1: true, 2: has, 3: has, 4: !!S.result };
    document.querySelectorAll(".steps button").forEach((b) => {
      const n = +b.dataset.step;
      b.disabled = !allowed[n];
      if (n === S.step) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current");
      b.textContent = (n < S.step && allowed[n] ? "✓ " : n + " ") + ["", "Add data", "Check data", "Ask", "Results"][n];
    });
  }

  // ---------------------------------------------------------------- step 1
  async function sendFiles(files) {
    files = [...files].filter((f) => /\.(csv|txt|tsv|xlsx|xlsm|xls|parquet)$/i.test(f.name));
    if (!files.length) { alertBox("No CSV or Excel files found. Samajh reads .csv, .txt and .xlsx files."); return; }
    const fd = new FormData();
    files.forEach((f) => fd.append("files", f, f.name));
    busy(true, `Reading ${plural(files.length, "file")}…`);
    try {
      S.ws = await api("/api/files", { method: "POST", body: fd });
      S.result = null; S.recipes = null; S.picked = null;
      go(2);
    } catch (e) { alertBox(e.message); } finally { busy(false); }
  }
  async function filesFromDrop(dt) {
    const out = [];
    const walk = (entry) => new Promise((res) => {
      if (entry.isFile) entry.file((f) => { out.push(f); res(); }, () => res());
      else if (entry.isDirectory) {
        const reader = entry.createReader(); const all = [];
        const more = () => reader.readEntries(async (ents) => {
          if (!ents.length) { for (const e of all) await walk(e); res(); } else { all.push(...ents); more(); }
        }, () => res());
        more();
      } else res();
    });
    const items = [...(dt.items || [])].map((i) => i.webkitGetAsEntry && i.webkitGetAsEntry()).filter(Boolean);
    if (items.length) { for (const it of items) await walk(it); return out; }
    return [...dt.files];
  }

  function renderStart() {
    const fileInput = h("input", { type: "file", id: "pick-files", class: "sr", multiple: true, accept: ".csv,.txt,.tsv,.xlsx,.xlsm,.xls", onchange: (e) => sendFiles(e.target.files) });
    const folderInput = h("input", { type: "file", id: "pick-folder", class: "sr", multiple: true, webkitdirectory: true, onchange: (e) => sendFiles(e.target.files) });
    const drop = h("section", { class: "drop grow", "aria-label": "Add files" },
      h("div", { class: "ico", "aria-hidden": "true" }),
      h("h2", { text: "Drop your CSV or Excel files here" }),
      h("p", { class: "soft", text: "One file or a whole folder. Monthly files with the same columns are combined, and files that share a column (like Customer ID) can be linked." }),
      h("div", { class: "btns" },
        h("button", { type: "button", class: "btn primary big", onclick: () => fileInput.click() }, "Choose files"),
        h("button", { type: "button", class: "btn big", onclick: () => folderInput.click() }, "Choose a folder")),
      h("p", { class: "muted", text: "CSV, TXT and Excel files · your original files are never changed" }),
      fileInput, folderInput);
    drop.querySelector(".ico").innerHTML = '<svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="#0F766E" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 16V4"/><path d="M7 9l5-5 5 5"/><path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3"/></svg>';
    ["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); }));
    ["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, () => drop.classList.remove("over")));
    drop.addEventListener("drop", async (e) => { e.preventDefault(); sendFiles(await filesFromDrop(e.dataTransfer)); });

    const how = h("section", { class: "card side", "aria-labelledby": "how-h" },
      h("h2", { id: "how-h", text: "How it works" }),
      h("ol", { class: "how" },
        ...[["Add files.", "We check them and show you what we found."],
            ["Pick a question.", "We tell you if your data can answer it."],
            ["Read the answer.", "Charts, what it means, what to do, and what it can’t tell you."]]
          .map(([b, t], i) => h("li", {}, h("span", { class: "num", "aria-hidden": "true", text: i + 1 }), h("span", {}, h("strong", { text: b }), " " + t)))),
      h("div", { style: "border-top:1px solid #E2E6EA;padding-top:12px" },
        h("p", { style: "font-weight:600", text: "Explanations: built-in, works offline" }),
        h("p", { class: "muted", text: "Every number is worked out on this computer. Nothing is uploaded, and no AI service is used." })));

    const pathInput = h("input", { id: "path-in", type: "text", placeholder: "e.g. D:\\Data\\Sales  or  C:\\Users\\me\\Documents\\report.xlsx", style: "flex:999 1 360px;min-width:0;max-width:none" });
    const openPath = async () => {
      const v = pathInput.value.trim();
      if (!v) { pathInput.focus(); return; }
      busy(true, "Reading the files in that folder…");
      try { S.ws = await post("/api/open_path", { path: v }); S.result = null; S.recipes = null; S.picked = null; go(2); }
      catch (e) { alertBox(e.message); } finally { busy(false); }
    };
    pathInput.addEventListener("keydown", (e) => { if (e.key === "Enter") openPath(); });
    const pathBox = h("section", { class: "card", "aria-labelledby": "path-h" },
      h("h2", { id: "path-h", style: "font-size:17px", text: "Or open a folder on this computer" }),
      h("div", { class: "field", style: "flex-direction:row;flex-wrap:wrap;gap:10px;align-items:center" },
        h("label", { for: "path-in", class: "sr", text: "Folder or file path" }), pathInput,
        h("button", { type: "button", id: "open-path", class: "btn primary", onclick: openPath }, "Open")),
      h("p", { class: "muted", text: "Paste a folder or file path (in File Explorer: right-click → Copy as path). Files are read directly, nothing is uploaded, and big files open faster this way." }));
    const kids = [
      h("div", { style: "display:flex;flex-direction:column;gap:10px" },
        h("h1", { text: "Ask your spreadsheet a question. Get a plain-English answer." }),
        h("p", { class: "lead", text: "Drop in your files, pick a question, and get charts with a clear explanation of what they mean and what to do next. No statistics background needed." })),
      h("div", { class: "row" }, drop, how),
      pathBox,
    ];
    if (S.ws && S.ws.tables.length) {
      kids.push(h("div", { class: "btns" },
        h("span", { class: "muted", text: `You already added ${plural(S.ws.files, "file")}. New files are added to them.` }),
        h("button", { type: "button", class: "btn small", onclick: () => go(2) }, "Back to my data"),
        h("button", { type: "button", class: "btn small", onclick: async () => { S.ws = await post("/api/reset", {}); S.result = null; render(); } }, "Start over")));
    }
    app.replaceChildren(...kids);
  }

  // ---------------------------------------------------------------- step 2
  async function act(action) {
    busy(true, "Updating…");
    try { S.ws = await post("/api/action", action); S.recipes = null; render(); }
    catch (e) { alertBox(e.message); } finally { busy(false); }
  }

  function issueItem(st) {
    const a = st.action || {};
    const li = h("li", {}, h("span", { text: st.text }));
    const btns = h("div", { class: "btns" });
    if (a.type === "remove_duplicates") {
      btns.append(h("button", { type: "button", class: "btn small", onclick: () => act({ type: "remove_duplicates", table: st.table }) }, `Remove ${fmt(a.count)} repeats`),
        h("button", { type: "button", class: "btn small", onclick: () => act({ type: "keep_duplicates", table: st.table }) }, "Keep them"));
    } else if (a.type === "date_order") {
      btns.append(h("button", { type: "button", class: "btn small", onclick: () => act({ type: "date_order", table: st.table, column: a.column, value: "dayfirst" }) }, "Yes, day first"),
        h("button", { type: "button", class: "btn small", onclick: () => act({ type: "date_order", table: st.table, column: a.column, value: "monthfirst" }) }, "No, month first"));
    } else if (a.type === "outliers") {
      btns.append(h("button", { type: "button", class: "btn small", onclick: () => act({ type: "remove_outliers", table: st.table, column: a.column }) }, `Remove ${fmt(a.count)} rows`),
        h("button", { type: "button", class: "btn small", onclick: () => act({ type: "dismiss", key: st.key }) }, "Keep them"));
    } else if (a.type) {
      btns.append(h("button", { type: "button", class: "btn small", onclick: () => act({ type: "dismiss", key: st.key }) }, "That’s fine"));
    }
    if (btns.childNodes.length) li.append(btns);
    return li;
  }

  async function renderPreview(box, table) {
    box.replaceChildren(h("p", { class: "muted", text: "Loading…" }));
    try {
      const p = await api("/api/preview?table=" + encodeURIComponent(table));
      const prof = S.ws.tables.find((t) => t.name === table);
      const roles = {}; (prof ? prof.columns : []).forEach((c) => (roles[c.name] = c.role));
      const words = { number: "number", category: "category", yesno: "yes/no", date: "date", id: "ID", text: "text", source: "file" };
      box.replaceChildren(h("div", { class: "tablebox" }, h("table", {},
        h("thead", {}, h("tr", {}, ...p.columns.map((c) => h("th", { scope: "col" }, c, " ", h("small", { text: "· " + (words[roles[c]] || "") }))))),
        h("tbody", {}, ...p.rows.map((r) => h("tr", {}, ...r.map((v) => h("td", { text: v }))))))));
    } catch (e) { box.replaceChildren(h("p", { class: "error", text: e.message })); }
  }

  function renderCheck() {
    const ws = S.ws;
    if (!ws || !ws.tables.length) { go(1); return; }
    const kids = [];
    kids.push(h("div", { style: "display:flex;flex-direction:column;gap:8px" },
      h("h1", { text: `${plural(ws.files, "file")} became ${plural(ws.tables.length, "table")}` }),
      h("p", { class: "lead", text: "Have a quick look. We tidied what we safely could, and list anything that needs your decision." })));
    if (ws.errors.length) kids.push(h("div", { class: "error", role: "alert" }, ...[...new Set(ws.errors)].map((e) => h("p", { text: e }))));
    if (ws.notes && ws.notes.length) kids.push(h("div", { class: "note", role: "status" }, ...[...new Set(ws.notes)].slice(-5).map((e) => h("p", { text: e }))));

    // table cards
    kids.push(h("section", { class: "grid", "aria-label": "Tables" }, ...ws.tables.map((t) => {
      const gaps = ws.steps.filter((s) => s.table === t.name && s.kind !== "done").length;
      return h("article", { class: "card" },
        h("div", { class: "qhead" }, h("h2", { text: t.name }),
          h("span", { class: "pill" + (t.sources.length > 1 ? " ok" : ""), text: t.sources.length > 1 ? `${t.sources.length} files combined` : "1 file" })),
        h("p", { class: "muted", text: t.sources.join(" · ") }),
        h("dl", { class: "stats" },
          h("div", {}, h("dt", { text: "Rows" }), h("dd", { text: fmt(t.rows) })),
          h("div", {}, h("dt", { text: "Columns" }), h("dd", { text: t.columns.length })),
          h("div", {}, h("dt", { text: "Dates" }), h("dd", { style: "font-size:15px;line-height:1.7", text: t.date_range ? `${t.date_range[0]} to ${t.date_range[1]}` : "none" }))),
        gaps ? h("p", { style: "color:#6B3A0C;font-weight:600;font-size:14px", text: `${plural(gaps, "thing")} to check below` }) : h("p", { class: "good", text: "No problems found · ready to use" }),
        h("div", { class: "btns" }, h("button", { type: "button", class: "btn small", onclick: () => download("/api/clean.csv?table=" + encodeURIComponent(t.name), "clean.csv") }, "Download clean CSV")));
    })));

    // preview
    if (!S.previewTable || !ws.tables.find((t) => t.name === S.previewTable)) S.previewTable = ws.tables[0].name;
    const pbox = h("div", {});
    const sel = h("select", { id: "prev-sel", onchange: (e) => { S.previewTable = e.target.value; renderPreview(pbox, S.previewTable); } },
      ...ws.tables.map((t) => h("option", { value: t.name, selected: t.name === S.previewTable }, t.name)));
    kids.push(h("section", { class: "card", "aria-labelledby": "prev-h" },
      h("div", { class: "qhead" }, h("h2", { id: "prev-h", text: "First rows" }),
        h("div", { class: "field", style: "flex-direction:row;align-items:center;gap:8px" }, h("label", { for: "prev-sel", class: "muted", text: "Table" }), sel)),
      pbox, h("p", { class: "muted", text: "Each column shows the type we detected: number, category, yes/no, date, ID or text." })));
    renderPreview(pbox, S.previewTable);

    // links + issues
    const links = h("section", { class: "card grow", "aria-labelledby": "links-h" },
      h("h2", { id: "links-h", text: "How your tables connect" }));
    if (!ws.links.length) {
      links.append(h("p", { class: "soft", text: ws.tables.length > 1 ? "We didn’t find a shared column (like Customer ID) between your tables, so each one is used on its own." : "With one table there is nothing to link. Add more files any time." }));
    } else {
      links.append(h("p", { class: "soft", text: "Use a link to ask questions across tables. You can skip this and work with one table at a time." }));
      ws.links.forEach((l) => {
        const miss = l.unmatched ? `${fmt(l.unmatched)} rows (${(100 - l.coverage * 100).toFixed(1)}%) in ${l.left} have no match in ${l.right}. They stay in, with the ${l.right} details left empty.` : `Every row in ${l.left} finds its match in ${l.right}.`;
        links.append(h("div", { class: "link" },
          h("div", { class: "btns" }, h("span", { class: "chip", text: l.left }), h("span", { class: "muted", text: l.left_col === l.right_col ? `linked by ${l.left_col} to` : `${l.left_col} matches ${l.right_col} in` }), h("span", { class: "chip", text: l.right })),
          h("p", { style: "font-size:15px", text: miss }),
          h("div", { class: "btns" }, l.confirmed
            ? [h("span", { class: "good", text: "✓ Linked" }), h("button", { type: "button", class: "btn small", onclick: () => act({ type: "link", id: l.id, confirmed: false }) }, "Undo")]
            : [h("button", { type: "button", class: "btn small primary", onclick: () => act({ type: "link", id: l.id, confirmed: true }) }, "Use this link")])));
      });
    }
    const pending = ws.steps.filter((s) => s.kind !== "done");
    const done = ws.steps.filter((s) => s.kind === "done");
    const issues = h("section", { class: "card side", "aria-labelledby": "fix-h" },
      h("h2", { id: "fix-h", text: pending.length ? "Needs your decision" : "All clear" }),
      pending.length ? h("ul", { class: "issues" }, ...pending.map(issueItem)) : h("p", { class: "soft", text: "Nothing needs your decision." }),
      h("details", {}, h("summary", { text: `What we changed automatically (${done.length})` }),
        h("ul", { class: "issues", style: "margin-top:8px" }, ...done.map((s) => h("li", { text: `${s.table}: ${s.text}` })))),
      h("p", { class: "muted", text: "Your original files are never changed." }));
    kids.push(h("div", { class: "row" }, links, issues));
    kids.push(h("div", { class: "btns", style: "justify-content:flex-end" },
      h("button", { type: "button", class: "btn", onclick: () => go(1) }, "Add more files"),
      h("button", { type: "button", class: "btn primary big", onclick: () => go(3) }, "Continue to questions")));
    app.replaceChildren(...kids);
  }

  // ---------------------------------------------------------------- step 3
  async function loadRecipes(table) {
    busy(true, "Checking what your data can answer…");
    try { S.recipes = await api("/api/recipes?table=" + encodeURIComponent(table)); S.table = table; }
    catch (e) { alertBox(e.message); } finally { busy(false); }
  }

  function renderAsk() {
    const ws = S.ws;
    if (!ws || !ws.tables.length) { go(1); return; }
    const tables = ws.analysis_tables;
    if (!S.table || !tables.includes(S.table)) S.table = tables[0];
    if (!S.recipes || S.recipes.table !== S.table) { loadRecipes(S.table).then(render); app.replaceChildren(h("p", { class: "muted", text: "Loading…" })); return; }
    const kids = [h("div", { style: "display:flex;flex-direction:column;gap:8px" },
      h("h1", { text: "What do you want to know?" }),
      h("p", { class: "lead", text: "Pick the question closest to yours. Each card says whether your data can answer it yet." }))];
    if (tables.length > 1) {
      kids.push(h("div", { class: "field" }, h("label", { for: "tbl", text: "Use which table?" }),
        h("select", { id: "tbl", onchange: (e) => { S.table = e.target.value; S.picked = null; S.recipes = null; render(); } },
          ...tables.map((t) => h("option", { value: t, selected: t === S.table }, t.includes(" + ") ? `${t} (linked)` : t)))));
    }
    kids.push(h("section", { class: "grid", "aria-label": "Questions" }, ...S.recipes.recipes.map((r) => {
      const status = r.ready ? (S.picked === r.id ? ["Selected", "sel"] : ["Ready", "ok"]) : ["Not ready yet", "no"];
      return h("button", { type: "button", class: "qcard", "aria-pressed": String(S.picked === r.id), disabled: !r.ready,
        onclick: () => { S.picked = r.id; S.params = {}; r.fields.forEach((f) => (S.params[f.name] = f.default)); render(); setTimeout(() => { const el = document.getElementById("setup"); if (el) el.scrollIntoView({ behavior: "smooth" }); }, 30); } },
        h("div", { class: "qhead" }, h("span", { class: "eyebrow", text: r.tag }), h("span", { class: "pill " + status[1], text: status[0] })),
        h("span", { class: "q", text: r.question }),
        h("span", { class: "soft", style: "font-size:15px", text: r.gets }),
        h("span", { class: "muted", style: r.ready ? "" : "color:#6B3A0C", text: r.reason }));
    })));
    if (S.picked) kids.push(renderSetup(S.recipes.recipes.find((r) => r.id === S.picked)));
    app.replaceChildren(...kids);
  }

  function renderSetup(r) {
    const box = h("section", { id: "setup", class: "card setup", "aria-labelledby": "setup-h" },
      h("span", { class: "eyebrow", text: "Set up · " + r.tag }),
      h("h2", { id: "setup-h", text: r.question }));
    if (!r.fields.length) box.append(h("p", { class: "soft", text: "Nothing to set up. Just press the button." }));
    r.fields.forEach((f) => box.append(fieldControl(f)));
    box.append(h("div", { class: "btns", style: "justify-content:flex-end;border-top:1px solid #E2E6EA;padding-top:14px" },
      h("button", { type: "button", class: "btn primary big", onclick: runRecipe }, "Work it out")));
    return box;
  }

  function fieldControl(f) {
    const id = "f-" + f.name;
    const help = f.help ? h("span", { class: "muted", text: f.help }) : null;
    if (f.kind === "columns") {
      const chosen = new Set(S.params[f.name] || []);
      return h("fieldset", { class: "field" }, h("legend", { text: f.label }),
        h("div", { class: "checks" }, ...(f.options || []).map((c) => h("label", { title: c },
          h("input", { type: "checkbox", checked: chosen.has(c), onchange: (e) => {
            const cur = new Set(S.params[f.name] || []); e.target.checked ? cur.add(c) : cur.delete(c); S.params[f.name] = [...cur]; } }),
          h("span", { text: c })))), help);
    }
    if (f.kind === "column") {
      return h("div", { class: "field" }, h("label", { for: id, text: f.label }),
        h("select", { id, onchange: (e) => { S.params[f.name] = e.target.value || null; refreshValueFields(f.name); } },
          f.optional ? h("option", { value: "" }, "— none —") : null,
          ...(f.options || []).map((c) => h("option", { value: c, selected: c === S.params[f.name] }, c))), help);
    }
    if (f.kind === "value") {
      const sel = h("select", { id, "data-of": f.of, onchange: (e) => (S.params[f.name] = e.target.value || null) },
        h("option", { value: "" }, "Let Samajh choose"));
      fillValues(sel, f);
      return h("div", { class: "field" }, h("label", { for: id, text: f.label }), sel, help);
    }
    if (f.kind === "choice") {
      return h("div", { class: "field" }, h("label", { for: id, text: f.label }),
        h("select", { id, onchange: (e) => (S.params[f.name] = e.target.value) },
          ...f.options.map((o) => h("option", { value: o, selected: o === String(S.params[f.name]) }, o === "auto" ? "Let Samajh choose (recommended)" : o))), help);
    }
    if (f.kind === "number") {
      return h("div", { class: "field" }, h("label", { for: id, text: f.label + (f.optional ? " (optional)" : "") }),
        h("input", { id, type: "number", value: S.params[f.name] ?? "", onchange: (e) => (S.params[f.name] = e.target.value === "" ? null : Number(e.target.value)) }), help);
    }
    return h("p", { text: f.label });
  }

  async function fillValues(sel, f) {
    const col = S.params[f.of];
    sel.querySelectorAll("option:not(:first-child)").forEach((o) => o.remove());
    if (!col) return;
    try {
      const v = await api(`/api/values?table=${encodeURIComponent(S.table)}&column=${encodeURIComponent(col)}`);
      v.values.forEach((x) => sel.append(h("option", { value: x.value, selected: x.value === S.params[f.name] }, `${x.value} (${fmt(x.rows)} rows)`)));
    } catch (e) { /* leave the automatic choice */ }
  }
  function refreshValueFields(changed) {
    const r = S.recipes.recipes.find((x) => x.id === S.picked);
    r.fields.filter((f) => f.kind === "value" && f.of === changed).forEach((f) => {
      S.params[f.name] = null;
      const sel = document.getElementById("f-" + f.name); if (sel) fillValues(sel, f);
    });
  }

  async function runRecipe() {
    busy(true, "Working it out on this computer…");
    try {
      S.result = await post("/api/run", { table: S.table, recipe: S.picked, params: S.params });
      go(4);
    } catch (e) { alertBox(e.message); } finally { busy(false); }
  }

  // ---------------------------------------------------------------- step 4
  function renderResult() {
    const r = S.result;
    if (!r) { go(3); return; }
    const toggle = h("button", { type: "button", class: "toggle", "aria-pressed": String(S.learn), onclick: () => { S.learn = !S.learn; render(); } },
      h("span", { class: "track", "aria-hidden": "true" }, h("span", { class: "knob" })), "Explain like I’m new");
    const kids = [h("div", { class: "qhead", style: "flex-wrap:wrap;align-items:flex-end" },
      h("div", { style: "display:flex;flex-direction:column;gap:8px;max-width:820px" },
        h("span", { class: "eyebrow", text: `${r.tag} · ${r.table}` }), h("h1", { text: r.headline })), toggle)];
    if (S.learn && r.learn && r.learn.length) {
      kids.push(h("section", { class: "card learn", "aria-labelledby": "learn-h" }, h("h2", { id: "learn-h", text: "How this works, in three steps" }),
        h("ol", {}, ...r.learn.map((s, i) => h("li", {}, h("span", { class: "num", "aria-hidden": "true", text: i + 1 }), h("span", {}, h("strong", { text: s.title + ". " }), s.text))))));
    }
    if (r.warnings && r.warnings.length) kids.push(h("div", { class: "note", role: "note" }, ...r.warnings.map((w) => h("p", { text: w }))));
    kids.push(h("section", { class: "card", "aria-labelledby": "sum-h" }, h("h2", { id: "sum-h", text: "In plain words" }),
      h("p", { class: "big-text", text: r.summary }),
      h("div", { class: "duo" },
        r.todo ? h("div", { class: "box do" }, h("b", { text: "What you could do" }), h("span", { text: r.todo })) : null,
        r.limits ? h("div", { class: "box cant" }, h("b", { text: "What this can’t tell you" }), h("span", { text: r.limits })) : null)));
    if (r.charts.length) {
      kids.push(h("section", { class: "charts", "aria-label": "Charts" }, ...r.charts.map((c) => h("figure", { class: "card" },
        h("figcaption", { text: c.title }), h("img", { src: "data:image/png;base64," + c.png, alt: c.alt }), c.note ? h("p", { class: "muted", text: c.note }) : null))));
    }
    r.tables.forEach((t) => kids.push(h("section", { class: "card" }, h("h2", { text: t.title }),
      h("div", { class: "tablebox" }, h("table", {}, h("thead", {}, h("tr", {}, ...t.columns.map((c) => h("th", { scope: "col", text: c })))),
        h("tbody", {}, ...t.rows.map((row) => h("tr", {}, ...row.map((v) => h("td", { text: v }))))))),
      t.note ? h("p", { class: "muted", text: t.note }) : null)));
    kids.push(h("div", { class: "row" },
      h("section", { class: "card grow", "aria-labelledby": "next-h" }, h("h2", { id: "next-h", text: "What next?" }),
        h("div", { class: "btns" },
          h("button", { type: "button", class: "btn primary", onclick: () => go(3) }, "Ask another question"),
          h("button", { type: "button", class: "btn", onclick: () => go(1) }, "Add more data"),
          h("button", { type: "button", class: "btn", onclick: () => download(`/api/result/${r.id}/report.html`, "report.html") }, "Save report"),
          h("button", { type: "button", class: "btn", onclick: () => download(`/api/result/${r.id}/data.xlsx`, "data.xlsx") }, r.has_data ? "Excel with results" : "Excel"),
          h("button", { type: "button", class: "btn", onclick: () => download(`/api/result/${r.id}/python.zip`, "python.zip") }, "Python steps")),
        h("p", { class: "muted", text: "The report opens in any browser (use Print → Save as PDF). The Python steps re-run this exact analysis, so anyone can check the work." }),
        h("details", {}, h("summary", { text: "Show the Python steps" }), h("pre", { class: "code", text: r.code }))),
      h("section", { class: "card side", "aria-labelledby": "left-h" }, h("h2", { id: "left-h", text: "What left your computer" }),
        h("p", { style: "font-size:18px;font-weight:600", text: "Nothing." }),
        h("p", { class: "soft", text: "The maths and this explanation were made on this computer with built-in templates. No AI service was used." }))));
    app.replaceChildren(...kids);
  }

  // ---------------------------------------------------------------- render
  function render() {
    updateNav();
    const old = document.getElementById("err"); if (old) old.remove();
    ({ 1: renderStart, 2: renderCheck, 3: renderAsk, 4: renderResult })[S.step]();
  }

  api("/api/workspace").then((ws) => { S.ws = ws; render(); }).catch(() => render());
})();
