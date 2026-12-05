"use strict";
// AlphaForge Control: change risk settings, approve trades, start runs and stop sleeves.
// The site is static, so every action is a GitHub API call made with the owner's own token:
// settings are a commit to live.json, approvals and runs are workflow dispatches, the kill switch is a
// repository variable. The token stays in this browser and is sent only to api.github.com.

const OWNER = "quantercoder", REPO = "alphaforge", API = "https://api.github.com";
const RAW = `https://raw.githubusercontent.com/${OWNER}/${REPO}/main/`;
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const note = (t) => `<p class="note">${t}</p>`;
const SECTIONS = { stocks: "Stocks", crypto: "Crypto trend", ai: "AI desk (crypto)", ai_stocks: "AI stock picks" };

let token = sessionStorage.getItem("af_token") || localStorage.getItem("af_token") || "";
let SCHEMA = [], CFG = null, SHA = null, section = "stocks", login = null;

// ---------------------------------------------------------------- GitHub API

async function gh(path, opt = {}) {
  if (!token) throw new Error("connect a GitHub token first");
  const r = await fetch(API + path, {
    ...opt,
    headers: { Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", ...(opt.body ? { "Content-Type": "application/json" } : {}) },
  });
  if (r.status === 204) return null;
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(`${r.status}: ${body.message || r.statusText}`);
  return body;
}

const b64decode = (s) => new TextDecoder().decode(Uint8Array.from(atob(s.replace(/\n/g, "")), (c) => c.charCodeAt(0)));
const b64encode = (s) => btoa(String.fromCharCode(...new TextEncoder().encode(s)));

async function raw(path) {
  const r = await fetch(RAW + path + "?t=" + Date.now(), { cache: "no-store" });
  if (!r.ok) throw new Error(`${path}: ${r.status}`);
  return path.endsWith(".jsonl") ? (await r.text()).trim().split("\n").filter(Boolean).map((l) => JSON.parse(l)) : r.json();
}

async function dispatch(workflow, inputs, what) {
  await gh(`/repos/${OWNER}/${REPO}/actions/workflows/${workflow}/dispatches`, { method: "POST", body: JSON.stringify({ ref: "main", inputs }) });
  toast(`${what}: started. It takes 1 to 3 minutes; <a href="https://github.com/${OWNER}/${REPO}/actions/workflows/${workflow}">watch it run</a>.`);
}

function toast(html, bad = false) {
  const t = $("toast");
  t.innerHTML = html;
  t.className = "toast " + (bad ? "dn" : "up");
  clearTimeout(toast.t);
  toast.t = setTimeout(() => (t.className = "toast hide"), 12000);
}
const fail = (e) => toast(esc(e.message || e), true);

// ---------------------------------------------------------------- connection

function renderAuth() {
  $("authb").innerHTML = login
    ? `<p class="view">Connected as <b class="up">${esc(login)}</b>. Changes here commit to <b>${OWNER}/${REPO}</b>.
       <button id="logout" class="btn">Disconnect</button></p>`
    : `<div class="form"><label>GitHub token <input id="tok" type="password" autocomplete="off" spellcheck="false" placeholder="github_pat_..."></label>
       <label class="chk"><input id="remember" type="checkbox"> remember on this device</label>
       <button id="connect" class="btn on">Connect</button></div>
       ${note(`One-time setup: <a href="https://github.com/settings/personal-access-tokens/new">create a fine-grained token</a>.
       Repository access: <b>only ${OWNER}/${REPO}</b>. Permissions: <b>Contents</b>, <b>Actions</b> and <b>Variables</b>, each Read and write. Expiration 90 days.
       Paste it here; it stays in this browser (this tab only, unless you tick remember) and is sent only to api.github.com.
       Without it the page is read-only. Never share the token or paste it anywhere else.`)}`;
  if (login) $("logout").onclick = () => { sessionStorage.removeItem("af_token"); localStorage.removeItem("af_token"); token = ""; login = null; init(); };
  else $("connect").onclick = async () => {
    token = $("tok").value.trim();
    try {
      const u = await gh("/user");
      (($("remember").checked) ? localStorage : sessionStorage).setItem("af_token", token);
      login = u.login;
      init();
    } catch (e) { token = ""; fail(e); }
  };
}

// ---------------------------------------------------------------- settings

const getp = (o, p) => p.split(".").reduce((a, k) => (a && typeof a === "object" ? a[k] : undefined), o);
function setp(o, p, v) {
  const ks = p.split("."), last = ks.pop();
  for (const k of ks) o = o[k] = (o[k] && typeof o[k] === "object") ? o[k] : {};
  o[last] = v;
}
const shown = (f, v) => v == null ? "" : f.kind === "pct" ? +(v * 100).toFixed(2) : v;

function input(f) {
  const v = getp(CFG, f.path) ?? f.default, id = "f_" + f.path.replace(/\./g, "_");
  if (f.kind === "bool") return `<input type="checkbox" id="${id}" ${v ? "checked" : ""} ${login ? "" : "disabled"}>`;
  if (f.kind.startsWith("choice:")) return `<select id="${id}" ${login ? "" : "disabled"}>${f.kind.slice(7).split("|").map((c) => `<option${c === v ? " selected" : ""}>${esc(c)}</option>`).join("")}</select>`;
  const pct = f.kind === "pct";
  return `<input type="number" id="${id}" value="${shown(f, v)}" min="${pct ? f.min * 100 : f.min}" max="${pct ? f.max * 100 : f.max}"
           step="${pct ? +(f.step * 100).toFixed(3) : f.step}" ${login ? "" : "disabled"}> <small class="mut">${pct ? "%" : f.kind === "usd" ? "$" : ""}
           ${pct ? `${+(f.min * 100).toFixed(2)}–${+(f.max * 100).toFixed(2)}` : `${f.min}–${f.max}`}</small>`;
}

function read(f) {
  const el = $("f_" + f.path.replace(/\./g, "_"));
  if (f.kind === "bool") return el.checked;
  if (f.kind.startsWith("choice:")) return el.value;
  const x = parseFloat(el.value);
  if (!isFinite(x)) throw new Error(`${f.label}: enter a number`);
  const v = f.kind === "pct" ? +(x / 100).toFixed(6) : f.kind === "int" ? Math.round(x) : x;
  if (v < f.min || v > f.max) throw new Error(`${f.label}: allowed ${f.kind === "pct" ? `${f.min * 100}% to ${f.max * 100}%` : `${f.min} to ${f.max}`}`);
  return v;
}

function renderSettings() {
  $("settabs").innerHTML = Object.entries(SECTIONS).map(([k, n]) => `<button class="btn${k === section ? " on" : ""}" data-s="${k}">${n}</button>`).join("");
  $("settabs").querySelectorAll("button").forEach((b) => b.onclick = () => { section = b.dataset.s; renderSettings(); });
  const F = SCHEMA.filter((f) => f.section === section);
  $("setb").innerHTML = `<table class="ctl"><tbody>${F.map((f) => `<tr><td class="l"><b>${esc(f.label)}</b><br><small class="mut">${esc(f.help)}</small></td><td class="l">${input(f)}</td></tr>`).join("")}</tbody></table>
    <div class="form"><button id="save" class="btn on" ${login ? "" : "disabled"}>Save ${SECTIONS[section]} settings</button>
    <span class="mut">${login ? "Applies from the next run of that part." : "Connect a token above to edit."}</span></div>`;
  if (login) $("save").onclick = () => save(F).catch(fail);
}

async function save(F) {
  const changes = [];
  const vals = F.map((f) => [f, read(f)]);
  // re-read live.json so a change made elsewhere since the page loaded isn't overwritten
  const cur = await gh(`/repos/${OWNER}/${REPO}/contents/live.json?ref=main`);
  const cfg = JSON.parse(b64decode(cur.content));
  for (const [f, v] of vals) {
    const old = getp(cfg, f.path) ?? f.default;
    if (JSON.stringify(old) !== JSON.stringify(v)) { changes.push(`${f.label}: ${fmtv(f, old)} → ${fmtv(f, v)}`); setp(cfg, f.path, v); }
  }
  if (!changes.length) return toast("Nothing changed.");
  if (!confirm("Save these changes to live.json?\n\n" + changes.join("\n"))) return;
  const r = await gh(`/repos/${OWNER}/${REPO}/contents/live.json`, {
    method: "PUT",
    body: JSON.stringify({ message: `control: ${SECTIONS[section]}: ${changes.join("; ")}`.slice(0, 500), content: b64encode(JSON.stringify(cfg, null, 2) + "\n"), sha: cur.sha, branch: "main" }),
  });
  CFG = cfg; SHA = r.content.sha;
  toast(`Saved: ${esc(changes.join("; "))}. <a href="${esc(r.commit.html_url)}">commit</a>`);
  renderSettings();
}
const fmtv = (f, v) => v == null ? "default" : f.kind === "pct" ? `${+(v * 100).toFixed(2)}%` : f.kind === "usd" ? `$${v}` : String(v);

// ---------------------------------------------------------------- approvals and runs

async function renderApprovals() {
  const [ai, ais, meta] = await Promise.all([raw("site/ai.json").catch(() => null), raw("site/ai_stocks.json").catch(() => null), raw("state/meta.json").catch(() => null)]);
  const rows = [];
  for (const [d, n] of [[ai, "AI desk"], [ais, "AI stocks"]]) for (const p of (d && d.pending) || [])
    rows.push(`<tr><td class="s">${n}</td><td class="s">${esc(p.symbol)}</td><td class="l wrap">buy $${Math.round(p.notional).toLocaleString()} · ${esc(p.flags.join("; "))}<br><small class="mut">${esc(p.thesis)}</small></td>
      <td><button class="btn on" data-ai="${esc(p.id)}" data-a="approve">Approve</button> <button class="btn" data-ai="${esc(p.id)}" data-a="reject">Reject</button></td></tr>`);
  for (const k of ["equity", "crypto"]) {
    const w = meta && meta[k] && meta[k].awaiting;
    if (w) rows.push(`<tr><td class="s">${k === "equity" ? "Stocks" : "Crypto trend"}</td><td>${esc(w.kind)}</td><td class="l">waiting since ${esc(w.since)}</td>
      <td><button class="btn on" data-sleeve="${k}">Approve and trade now</button></td></tr>`);
  }
  $("aprb").innerHTML = (rows.length ? `<table><thead><tr><th>Part</th><th>What</th><th>Details</th><th></th></tr></thead><tbody>${rows.join("")}</tbody></table>`
    : note("Nothing is waiting for you."))
    + note("Approving re-checks the trade at that moment's prices and limits. AI desk buys expire if not approved in time; stock and crypto rebalances wait until approved.");
  $("aprb").querySelectorAll("button[data-ai]").forEach((b) => b.onclick = () =>
    dispatch("ai.yml", { [b.dataset.a]: b.dataset.ai }, `${b.dataset.a === "approve" ? "Approval" : "Rejection"} of ${b.dataset.ai}`).catch(fail));
  $("aprb").querySelectorAll("button[data-sleeve]").forEach((b) => b.onclick = () =>
    dispatch("terminal.yml", { approve: b.dataset.sleeve, trade: "true" }, `Approval of the ${b.dataset.sleeve} trade`).catch(fail));
  $("aprb").querySelectorAll("button").forEach((b) => b.disabled = !login);
}

function renderRuns() {
  const runs = [
    ["terminal.yml", { force: "equity", trade: "true" }, "Rebalance stocks now", "Moves the stock sleeve to today's target now, skipping the band. Stocks fill at the next open if the market is closed."],
    ["terminal.yml", { force: "crypto", trade: "true" }, "Rebalance crypto trend now", "New signal and trades now instead of waiting for the weekly rebalance. If every coin is in a downtrend, the target is cash."],
    ["terminal.yml", { trade: "true" }, "Run stocks + crypto trend now", "Trades only if a rebalance is due (the band and the weekly schedule apply)."],
    ["terminal.yml", {}, "Refresh the terminal", "Quotes and pages only, no trading."],
    ["ai.yml", { analyze: "true" }, "Run the AI analysis now (crypto + stocks)", "New theses; trades what the risk engine allows. The stock desk only analyses in US market hours."],
    ["ai.yml", {}, "Check AI stops now", "Stop-loss, take-profit and approvals only."],
  ];
  $("runb").innerHTML = `<table class="ctl"><tbody>${runs.map(([w, i, n, h], k) =>
    `<tr><td class="l"><b>${n}</b><br><small class="mut">${h}</small></td><td><button class="btn on" data-k="${k}" ${login ? "" : "disabled"}>Run</button></td></tr>`).join("")}</tbody></table>`
    + note("Scheduled times: stocks and crypto trend trade at 21:15 UTC on weekdays (after the US close); the AI desk checks every hour, every day.");
  $("runb").querySelectorAll("button").forEach((b) => b.onclick = () => { const [w, i, n] = runs[+b.dataset.k]; dispatch(w, i, n).catch(fail); });
}

// ---------------------------------------------------------------- manual orders

async function renderManual() {
  const ai = await raw("site/ai.json").catch(() => null);
  const mine = ((ai && ai.alpaca && ai.alpaca.positions) || []).filter((p) => /Manual/.test(p.owner));
  const log = (await raw("state/manual.jsonl").catch(() => [])).slice(-8).reverse();
  $("manb").innerHTML = `<div class="form">
      <label>Symbol <input id="msym" placeholder="AAPL or BTC/USD" maxlength="10" size="10" ${login ? "" : "disabled"}></label>
      <label>Side <select id="mside" ${login ? "" : "disabled"}><option>buy</option><option>sell</option></select></label>
      <label><span id="mlbl">Amount ($)</span> <input id="mamt" placeholder="500" maxlength="12" size="8" ${login ? "" : "disabled"}></label>
      <button id="mgo" class="btn on" ${login ? "" : "disabled"}>Send order</button></div>
    ${mine.length ? `<div class="sub">Your manual holdings</div><table><thead><tr><th>Symbol</th><th>Qty</th><th>Last</th><th>P&L</th></tr></thead><tbody>${mine.map((p) =>
      `<tr><td class="s">${esc(p.symbol)}</td><td>${esc(p.qty)}</td><td>${esc(p.last)}</td><td>${esc(p.owner)}</td></tr>`).join("")}</tbody></table>` : ""}
    ${log.length ? `<div class="sub">Recent manual orders</div><table><tbody>${log.map((o) =>
      `<tr><td class="mut">${esc((o.time || "").replace("T", " ").slice(0, 16))}</td><td class="s">${esc(o.side)} ${esc(o.symbol)}</td><td>${esc(o.qty ?? o.amount)}</td>
       <td class="${/refused|error|rejected/.test(o.status) ? "dn" : "up"}">${esc(o.status)}</td><td class="l wrap mut">${esc(o.error || "")}</td></tr>`).join("")}</tbody></table>` : ""}
    ${note("Buy: an amount in dollars. Sell: a quantity, or <b>all</b>. Manual trades are yours alone: the automatic strategies never see or sell them, and a manual sell can only sell what you bought by hand. Crypto fills right away; stocks fill now in market hours, otherwise at the next open. Max order size is the one in the risk settings.")}`;
  if (!login) return;
  $("mside").onchange = () => { $("mlbl").textContent = $("mside").value === "buy" ? "Amount ($)" : "Quantity or all"; $("mamt").placeholder = $("mside").value === "buy" ? "500" : "all"; };
  $("mgo").onclick = () => {
    const sym = $("msym").value.trim().toUpperCase(), side = $("mside").value, amt = $("mamt").value.trim().toLowerCase();
    if (!/^([A-Z]{1,5}(\.[A-Z])?|[A-Z]{2,6}\/USD)$/.test(sym)) return fail("Symbol: a stock ticker like AAPL or a crypto pair like BTC/USD");
    if (/^(BTC|ETH|SOL|XRP|DOGE|LINK|AVAX|LTC|DOT|UNI|AAVE|BCH)$/.test(sym) && !confirm(`${sym} without /USD is a STOCK ticker (for BTC: the Grayscale Bitcoin Mini Trust ETF), not the coin. For the coin itself, cancel and type ${sym}/USD. Buy the stock ${sym} anyway?`)) return;
    if (side === "buy" ? !(+amt >= 1) : !(amt === "all" || +amt > 0)) return fail(side === "buy" ? "Amount: dollars, at least 1" : "Quantity: a number or all");
    if (!confirm(`${side.toUpperCase()} ${sym}: ${side === "buy" ? "$" + amt : amt} on the Alpaca paper account?`)) return;
    dispatch("order.yml", { symbol: sym, side, amount: amt }, `Manual ${side} ${sym}`).catch(fail);
  };
}

// ---------------------------------------------------------------- kill switch

async function renderKill() {
  let cur = null, files = [];
  if (login) {
    cur = await gh(`/repos/${OWNER}/${REPO}/actions/variables/ALPHAFORGE_KILL`).then((v) => v.value).catch(() => null);
    files = (await gh(`/repos/${OWNER}/${REPO}/contents/state?ref=main`).catch(() => [])).filter((f) => /^KILL/.test(f.name));
  }
  const opts = [["1", "Stop everything"], ["equity", "Stop stocks"], ["crypto", "Stop crypto trend"], ["ai", "Stop AI desk"], ["ai_stocks", "Stop AI stocks"]];
  $("killb").innerHTML = `<p class="view">Kill switch: <b class="${cur ? "dn" : "up"}">${login ? (cur ? `ON (${esc(cur)})` : "off") : "connect to see"}</b></p>
    <div class="form">${opts.map(([v, n]) => `<button class="btn kill" data-v="${v}" ${login ? "" : "disabled"}>${n}</button>`).join("")}
    <button class="btn on" data-v="" ${login && cur ? "" : "disabled"}>Resume (switch off)</button></div>
    ${files.length ? `<p class="view dn">Halted by a drawdown limit: ${files.map((f) => `<b>${esc(f.name)}</b> <button class="btn" data-file="${esc(f.name)}" data-sha="${esc(f.sha)}">Resume</button>`).join(" ")}</p>` : ""}
    ${note("Stop sells that part's holdings on its next run and trades nothing more until you resume. Stocks run at 21:15 UTC on weekdays; crypto trend runs with them; the AI desk runs hourly. To sell right now, use <b>Run</b> above after stopping. One switch holds one value, so stopping a second part replaces the first; use Stop everything for more than one.")}`;
  $("killb").querySelectorAll("button[data-v]").forEach((b) => b.onclick = () => setKill(b.dataset.v).catch(fail));
  $("killb").querySelectorAll("button[data-file]").forEach((b) => b.onclick = async () => {
    if (!confirm(`Resume after the drawdown halt (${b.dataset.file})? Trading restarts on the next run.`)) return;
    await gh(`/repos/${OWNER}/${REPO}/contents/state/${b.dataset.file}`, { method: "DELETE", body: JSON.stringify({ message: `control: resume (${b.dataset.file})`, sha: b.dataset.sha, branch: "main" }) }).catch(fail);
    toast(`Removed ${esc(b.dataset.file)}: trading resumes on the next run.`); renderKill().catch(fail);
  });
}

async function setKill(v) {
  const base = `/repos/${OWNER}/${REPO}/actions/variables`;
  if (!v) {
    if (!confirm("Switch the kill switch off? Trading resumes on each part's next run.")) return;
    await gh(`${base}/ALPHAFORGE_KILL`, { method: "DELETE" });
    toast("Kill switch off.");
  } else {
    if (!confirm(`Set the kill switch to "${v}"? That part sells its holdings on its next run and stops trading.`)) return;
    await gh(`${base}/ALPHAFORGE_KILL`, { method: "PATCH", body: JSON.stringify({ name: "ALPHAFORGE_KILL", value: v }) })
      .catch(() => gh(base, { method: "POST", body: JSON.stringify({ name: "ALPHAFORGE_KILL", value: v }) }));
    toast(`Kill switch set to ${esc(v)}.`);
  }
  renderKill().catch(fail);
}

// ---------------------------------------------------------------- alerts

async function renderAlerts() {
  const A = (await raw("state/alerts.jsonl").catch(() => [])).slice(-15).reverse();
  $("alrb").innerHTML = (A.length ? `<table><tbody>${A.map((a) => `<tr><td class="mut">${esc((a.time || "").replace("T", " ").slice(0, 16))}</td><td class="l wrap">${esc(a.alert)}</td></tr>`).join("")}</tbody></table>` : note("No alerts."))
    + note(`How you're told: a run that raises an alert fails on purpose, and GitHub emails you. To get those emails (and only those), open
      <a href="https://github.com/settings/notifications">GitHub notification settings</a> → <b>Actions</b> → tick <b>Email</b> and <b>Only notify for failed workflows</b>.
      The GitHub mobile app can push the same notifications to your phone. AI desk alerts aren't in this list; they show on the AI Desk page's decision log.`);
}

// ---------------------------------------------------------------- from the Simulator (main settings or a shadow model)

const SIM_PREFIX = { index: /^(index\.|max_drawdown_halt$)/, crypto: /^crypto\./, ai: /^ai\./, ai_stocks: /^ai_stocks\./ };
const SIM_NAME = { index: "Stocks: SPY volatility target", crypto: "Crypto trend", ai: "AI desk (crypto)", ai_stocks: "AI stock picks" };

function simPayload() {
  const m = location.hash.match(/^#sim=(.+)$/);
  if (!m) return null;
  try {
    const P = JSON.parse(atob(decodeURIComponent(m[1])));
    return P && SIM_PREFIX[P.model] && ["main", "shadow"].includes(P.mode) && P.params && typeof P.params === "object" ? P : null;
  } catch (e) { return null; }
}

function valid(f, v) {
  if (f.kind === "bool") return typeof v === "boolean";
  if (f.kind.startsWith("choice:")) return f.kind.slice(7).split("|").includes(v);
  return typeof v === "number" && isFinite(v) && v >= f.min && v <= f.max && (f.kind !== "int" || Number.isInteger(v));
}

async function commitLive(mutate, message) {
  const cur = await gh(`/repos/${OWNER}/${REPO}/contents/live.json?ref=main`);
  const cfg = JSON.parse(b64decode(cur.content));
  mutate(cfg);
  const r = await gh(`/repos/${OWNER}/${REPO}/contents/live.json`, {
    method: "PUT", body: JSON.stringify({ message: message.slice(0, 500), content: b64encode(JSON.stringify(cfg, null, 2) + "\n"), sha: cur.sha, branch: "main" }),
  });
  CFG = cfg; SHA = r.content.sha;
  return r;
}

function renderSim() {
  const P = simPayload(), C = (CFG && CFG.challengers) || [];
  $("csim").hidden = !P && !C.length;
  let html = "";
  if (P) {
    const rows = [], bad = [];
    for (const [path, v] of Object.entries(P.params)) {
      const f = SCHEMA.find((x) => x.path === path);
      if (!f || !SIM_PREFIX[P.model].test(path) || !valid(f, v)) { bad.push(path); continue; }
      rows.push([f, v, getp(CFG, path) ?? f.default]);
    }
    const diff = rows.filter(([, v, old]) => JSON.stringify(v) !== JSON.stringify(old));
    const list = (P.mode === "main" ? diff : rows).map(([f, v, old]) => `<tr><td class="l">${esc(f.label)}</td><td>${esc(fmtv(f, old))}</td><td class="amber">${esc(fmtv(f, v))}</td></tr>`);
    html += `<p class="view">${P.mode === "main" ? "Use as the <b>main</b> settings" : `Save as a <b>shadow</b> model, tracked beside the main one without trading: <b>${esc(P.name)}</b>`} for <b>${esc(SIM_NAME[P.model])}</b></p>`
      + (list.length ? `<table><thead><tr><th>Setting</th><th>Now</th><th>${P.mode === "main" ? "New" : "Shadow"}</th></tr></thead><tbody>${list.join("")}</tbody></table>` : note("No differences from the current settings."))
      + (bad.length ? note(`<b class="dn">Ignored (unknown or outside the allowed range): ${esc(bad.join(", "))}</b>`) : "")
      + `<div class="form"><button class="btn on" id="simsave" ${login && (P.mode === "shadow" ? rows.length : diff.length) ? "" : "disabled"}>${P.mode === "main" ? "Save as main settings" : "Save shadow model"}</button>
         <button class="btn" id="simdrop">Discard</button>${login ? "" : '<span class="mut">Connect a token above first.</span>'}</div>`;
  }
  if (C.length) html += `<div class="sub">Shadow models (tracked on the Simulator page, never trade)</div><table><tbody>${C.map((c, i) =>
    `<tr><td class="s">${esc(c.name)}</td><td>${esc(SIM_NAME[c.model] || c.model)}</td><td class="mut">since ${esc((c.saved || "").slice(0, 10))}</td>
     <td><button class="btn" data-rm="${i}" ${login ? "" : "disabled"}>Remove</button></td></tr>`).join("")}</tbody></table>`;
  $("simb").innerHTML = html;
  if (P) {
    $("simdrop").onclick = () => { history.replaceState(null, "", location.pathname); renderSim(); };
    $("simsave").onclick = () => (async () => {
      const ok = rows.filter(([f, v]) => valid(f, v));
      if (P.mode === "main") {
        if (!confirm(`Change the ${SIM_NAME[P.model]} settings in live.json?\n\n` + diff.map(([f, v, o]) => `${f.label}: ${fmtv(f, o)} → ${fmtv(f, v)}`).join("\n"))) return;
        const r = await commitLive((cfg) => diff.forEach(([f, v]) => setp(cfg, f.path, v)), `simulator: ${SIM_NAME[P.model]}: ` + diff.map(([f, v, o]) => `${f.label} ${fmtv(f, o)} → ${fmtv(f, v)}`).join("; "));
        toast(`Saved as the main settings; they apply from that part's next run. <a href="${esc(r.commit.html_url)}">commit</a>`);
      } else {
        if (!confirm(`Save the shadow model "${P.name}"? It is only tracked on the Simulator page; it never trades.`)) return;
        const r = await commitLive((cfg) => {
          cfg.challengers = (cfg.challengers || []).filter((c) => c.name !== P.name).slice(-9);
          cfg.challengers.push({ name: String(P.name).slice(0, 60), model: P.model, saved: new Date().toISOString().slice(0, 19) + "Z", params: Object.fromEntries(ok.map(([f, v]) => [f.path, v])) });
        }, `simulator: shadow model ${String(P.name).slice(0, 60)}`);
        toast(`Shadow model saved. <a href="${esc(r.commit.html_url)}">commit</a> · <a href="sim.html">Simulator</a>`);
      }
      history.replaceState(null, "", location.pathname); renderSettings(); renderSim();
    })().catch(fail);
  }
  $("simb").querySelectorAll("button[data-rm]").forEach((b) => b.onclick = () => (async () => {
    const c = C[+b.dataset.rm];
    if (!confirm(`Remove the shadow model "${c.name}"?`)) return;
    await commitLive((cfg) => { cfg.challengers = (cfg.challengers || []).filter((x) => x.name !== c.name); }, `simulator: remove shadow model ${c.name}`.slice(0, 200));
    toast("Shadow model removed."); renderSim();
  })().catch(fail));
}

// ---------------------------------------------------------------- start

async function init() {
  if (token && !login) {
    try { login = (await gh("/user")).login; } catch (e) { token = ""; sessionStorage.removeItem("af_token"); localStorage.removeItem("af_token"); }
  }
  renderAuth();
  try {
    SCHEMA = await fetch("controls.json?t=" + Date.now()).then((r) => r.json());
    if (login) { const c = await gh(`/repos/${OWNER}/${REPO}/contents/live.json?ref=main`); CFG = JSON.parse(b64decode(c.content)); SHA = c.sha; }
    else CFG = await raw("live.json");
    renderSettings();
    renderSim();
  } catch (e) { $("setb").innerHTML = note("Couldn't load the settings: " + esc(e.message)); }
  renderRuns();
  for (const f of [renderApprovals, renderManual, renderKill, renderAlerts]) f().catch((e) => console.error(f.name, e));
}

function tick() { $("ny").textContent = new Date().toLocaleTimeString("en-GB", { timeZone: "America/New_York", hour12: false }); }
init();
tick();
setInterval(tick, 1000);
