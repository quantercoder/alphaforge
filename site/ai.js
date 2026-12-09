"use strict";
// AlphaForge AI Desk: renders ai.json. The analyst writes theses; the risk engine decides; Alpaca paper executes.
// The desk commits ai.json hourly, so read the repository's copy first (fresh without a redeploy).

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const num = (v) => typeof v === "number" && isFinite(v);
const fmt = (v, d = 2) => !num(v) ? "–" : v.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
const px = (v) => !num(v) ? "–" : fmt(v, v >= 100 ? 2 : v >= 1 ? 4 : 6);
const usd = (v) => !num(v) ? "–" : "$" + fmt(v, 0);
const pct = (v, d = 1, sign = true) => !num(v) ? "–" : (sign && v > 0 ? "+" : "") + (v * 100).toFixed(d) + "%";
const cls = (v) => !num(v) || v === 0 ? "" : v > 0 ? "up" : "dn";
const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const table = (head, rows) => rows.length ? `<table><thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table>` : "";
const note = (t) => `<p class="note">${t}</p>`;
const when = (t) => t ? esc(t.replace("T", " ").slice(0, 16)) + " UTC" : "–";
const ACTIONS = "https://github.com/quantercoder/alphaforge/actions/workflows/ai.yml";
const VERDICT = { executed: "up", "awaiting approval": "amber", rejected: "dn", failed: "dn", expired: "mut", cancelled: "mut", info: "mut" };

let A = null, chart = null;
const KIND = new URLSearchParams(location.search).get("desk") === "stocks" ? "ai_stocks" : "ai";
const NOUN = KIND === "ai" ? "coin" : "stock";

function tick() {
  $("ny").textContent = new Date().toLocaleTimeString("en-GB", { timeZone: "America/New_York", hour12: false });
}

function renderStrip() {
  const R = A.rules, b = R.budget, last = A.bench && A.bench.length ? A.bench[A.bench.length - 1].nav : null;
  const tiles = [
    [A.label || "AI pot", `${usd(A.nav)} <small class="${cls(A.nav - b)}">${pct(A.nav / b - 1)}</small>`],
    [`${esc(A.bench_name)} buy & hold`, last ? `${usd(last)} <small class="${cls(last - b)}">${pct(last / b - 1)}</small>` : "–"],
    ["Invested", `${usd(A.exposure)} <small class="mut">${pct(A.exposure / A.nav, 0, false)} of ${pct(R.max_exposure, 0, false)} max</small>`],
    ["Drawdown", `<span class="${A.drawdown < 0 ? "dn" : ""}">${pct(A.drawdown)}</span> <small class="mut">halt ${pct(-R.max_drawdown_halt, 0)}</small>`],
    ["Status", A.halted ? '<b class="dn">HALTED</b>' : A.pending.length ? `<b class="amber">${A.pending.length} to approve</b>` : '<b class="up">trading</b>'],
    ["Stop / target", `${pct(-R.stop_loss, 0)} / ${pct(R.take_profit, 0)}`],
    ["Closed trades", A.closed.n ? `${A.closed.wins}/${A.closed.n} won <small class="${cls(A.closed.avg)}">avg ${pct(A.closed.avg)}</small>` : "none yet"],
    ["Analyst", A.costs && A.costs.calls ? `Claude: ${A.costs.calls} calls <small class="mut">≈$${fmt(A.costs.usd)}</small>` : "rules <small class=\"mut\">free</small>"],
  ];
  $("lstrip").innerHTML = tiles.map(([n, v]) => `<div class="tile"><div class="n">${n}</div><div class="v">${v}</div></div>`).join("");
}

function renderAlpaca() {
  const X = A.alpaca;
  if (!X) { $("accb").innerHTML = note("The account view appears after the desk's next run."); return; }
  $("accsub").textContent = `straight from Alpaca · ${when(X.asof)}`;
  const top = [["Account equity", usd(X.equity)], ["Cash", usd(X.cash)], ["Buying power", usd(X.buying_power)],
    ["Today", `<span class="${cls(X.day_pl)}">${num(X.day_pl) ? (X.day_pl > 0 ? "+" : "") + usd(X.day_pl).replace("$-", "-$") : "–"}</span>`]];
  $("accb").innerHTML = `<div class="strip in">${top.map(([n, v]) => `<div class="tile"><div class="n">${n}</div><div class="v">${v}</div></div>`).join("")}</div>`
    + (X.positions.length ? table(["Symbol", "Type", "Belongs to", "Qty", "Avg cost", "Last", "Value", "P&L", "P&L %", "Today"], X.positions.map((p) =>
      `<tr><td class="s">${esc(p.symbol)}</td><td class="mut">${p.cls === "crypto" ? "crypto" : "stock"}</td><td class="l">${esc(p.owner)}</td>
       <td>${fmt(p.qty, p.cls === "crypto" ? 4 : 0)}</td><td>${px(p.avg)}</td><td>${px(p.last)}</td><td>${usd(p.mv)}</td>
       <td class="${cls(p.upl)}">${usd(p.upl)}</td><td class="${cls(p.upl_pct)}">${pct(p.upl_pct)}</td><td class="${cls(p.day_pl)}">${usd(p.day_pl)}</td></tr>`))
      : note("No open positions at Alpaca."))
    + `<div class="sub">Latest Alpaca orders</div>`
    + table(["Time", "Symbol", "Qty", "Filled", "Price", "Status", "From"], X.orders.map((o) =>
      `<tr><td class="mut">${when(o.time)}</td><td class="s">${esc(o.symbol)}</td><td>${fmt(o.qty, 4)}</td><td>${fmt(o.filled, 4)}</td>
       <td>${px(o.price)}</td><td>${esc(o.status)}</td><td class="l">${esc(o.owner)}</td></tr>`))
    + note("This is your real Alpaca paper account (the same one as app.alpaca.markets), all stocks and crypto. The stock sleeve, the crypto trend sleeve, the two AI desks and your manual orders each trade their own slice of it.");
}

function renderPending() {
  const P = A.pending;
  $("penb").innerHTML = P.length ? table(["ID", "Symbol", "Size", "Confidence", "Claude risk", "Why it needs you", "Thesis", "Queued"], P.map((p) =>
    `<tr><td class="s"><b>${esc(p.id)}</b></td><td class="s">${esc(p.symbol)}</td><td>${usd(p.notional)}</td><td>${fmt(p.confidence)}</td>
     <td>${esc(p.risk_level)}</td><td class="l wrap amber">${p.flags.map(esc).join("<br>")}</td><td class="l wrap">${esc(p.thesis)}</td><td class="mut">${when(p.created)}</td></tr>`))
    + note(`To approve or reject: the <a href="control.html">Control</a> page (one click), or <a href="${ACTIONS}">Actions → ai → Run workflow</a> with the ID (or <b>all</b>) in <i>approve</i> or <i>reject</i>. The risk engine re-checks the buy at the price and limits of that moment. Unapproved buys expire after ${A.rules.pending_hours} hours.`)
    : note(`Nothing waiting. A buy waits here when the analyst rates it high risk, the ${NOUN}'s 30-day volatility is above ${pct(A.rules.approve_vol, 0, false)}, or the buy would take the pot above ${pct(A.rules.approve_exposure, 0, false)} invested. Everything else inside the limits trades on its own.`);
}

function renderPositions() {
  $("posb").innerHTML = A.positions.length ? table(["Symbol", "Entry", "Last", "P&L", "Stop", "to stop", "Target", "to target", "Opened", "Thesis"], A.positions.map((p) =>
    `<tr><td class="s">${esc(p.symbol)}</td><td>${px(p.entry)}</td><td>${px(p.last)}</td><td class="${cls(p.pnl)}">${pct(p.pnl)}</td>
     <td class="dn">${px(p.stop)}</td><td>${pct(p.to_stop)}</td><td class="up">${px(p.target)}</td><td>${pct(p.to_target)}</td>
     <td class="mut">${esc((p.opened || "").slice(0, 10))}${p.approved_by ? ` <small>approved ${esc(p.approved_by)}</small>` : ""}</td>
     <td class="l wrap">${esc(p.thesis)}${p.invalidation ? `<br><small class="mut">wrong if: ${esc(p.invalidation)}</small>` : ""}</td></tr>`))
    : note("No open positions: the pot is in cash.");
}

function renderTheses() {
  const T = A.theses;
  $("thsub").textContent = A.last_analysis ? `${A.model} · ${when(A.last_analysis)}` : "";
  $("thb").innerHTML = (A.note ? note(`<b class="amber">${esc(A.note)}</b>`) : "")
    + (A.market_view ? `<p class="view">${esc(A.market_view)}</p>` : "")
    + (T.length ? table(["Symbol", "Analyst says", "Conf.", "Risk", "Thesis and reasoning", "Wrong if", "Risk engine"], T.map((t) =>
      `<tr><td class="s">${esc(t.symbol)}</td><td><b>${esc(t.action)}</b></td><td>${fmt(t.confidence)}</td><td>${esc(t.risk_level)}</td>
       <td class="l wrap">${esc(t.thesis)}<br><small class="mut">${esc(t.reasoning)}</small></td><td class="l wrap mut">${esc(t.invalidation)}</td>
       <td class="l wrap ${VERDICT[t.verdict] || ""}">${t.verdict === "info" ? "–" : esc(t.verdict)}${t.notional ? ` ${usd(t.notional)}` : ""}${t.risk_notes && t.risk_notes.length ? `<br><small>${t.risk_notes.map(esc).join("; ")}</small>` : ""}</td></tr>`))
      : note("No analysis yet."));
}

function renderLog() {
  $("logb").innerHTML = table(["Time", "Symbol", "Action", "Result", "Reason", "Price", "Size / P&L"], A.decisions.map((d) =>
    `<tr><td class="mut">${when(d.time)}</td><td class="s">${esc(d.symbol)}</td><td>${esc(d.action)}</td><td class="${VERDICT[d.status] || ""}">${esc(d.status)}</td>
     <td class="l wrap">${esc(d.reason)}</td><td>${px(d.price)}</td><td class="${cls(d.pnl)}">${num(d.pnl) ? pct(d.pnl) : usd(d.notional)}</td></tr>`))
    || note("No decisions yet.");
}

function renderRules() {
  const R = A.rules;
  const rows = [
    ["Budget", usd(R.budget)], ["Stop-loss", `${pct(R.stop_loss, 0, false)} below entry`], ["Take-profit", `${pct(R.take_profit, 0, false)} above entry`],
    ["Max hold", `${R.max_hold_days} days`], ["Risk per trade", `${pct(R.risk_per_trade, 1, false)} of the pot at the stop`],
    [`Max per ${NOUN}`, pct(R.max_position, 0, false)], ["Max invested", pct(R.max_exposure, 0, false)], ["Max positions", R.max_positions],
    ["Min confidence", fmt(R.min_confidence)], ["Daily loss limit", `${pct(R.daily_loss_limit, 0, false)}: no new buys that day`],
    ["Drawdown halt", `${pct(R.max_drawdown_halt, 0, false)} below peak: sell all, halt`], ["Cooldown", `${R.cooldown_days} days after a stop-loss`],
  ];
  $("rulb").innerHTML = table(["Rule", "Setting"], rows.map(([a, b]) => `<tr><td class="l">${a}</td><td class="l">${b}</td></tr>`))
    + note(`Change any of these on the <a href="control.html">Control</a> page (or in <code>live.json</code> under <code>"${KIND}"</code>). Size = pot × risk per trade ÷ stop-loss × confidence, then capped per coin, by the invested limit and by cash. ${KIND === "ai" ? "Stops are checked every hour (Alpaca has no stop orders for crypto), so a fast move can fill past the stop." : "Targets and the daily analysis run hourly in US market hours (14:30-20:00 UTC on weekdays). Each stop also rests at Alpaca as an order, so it fills at the open after an overnight gap and works even if the hourly runs stop. Whole shares only."}`);
}

function renderChart() {
  const el = $("navc");
  if (!window.LightweightCharts || !A.curve.length) { el.innerHTML = note("The curve starts after the first daily close."); return; }
  chart = LightweightCharts.createChart(el, {
    layout: { background: { color: "transparent" }, textColor: css("--dim"), fontFamily: "IBM Plex Mono" },
    grid: { vertLines: { visible: false }, horzLines: { color: css("--rule") } }, rightPriceScale: { borderVisible: false },
    timeScale: { borderVisible: false }, autoSize: true,
  });
  chart.addLineSeries({ color: css("--amber"), lineWidth: 2, title: A.label || "AI pot" }).setData(A.curve.map((r) => ({ time: r.date, value: r.nav })));
  if (A.bench && A.bench.length) {
    const seen = new Map(A.bench.map((r) => [r.date, r.nav]));
    chart.addLineSeries({ color: css("--blue"), lineWidth: 1, title: `${A.bench_name} buy & hold` }).setData([...seen].map(([t, v]) => ({ time: t, value: v })));
  }
  chart.timeScale().fitContent();
}

function renderBacktest(B) {
  if (!B) { $("btb").innerHTML = note("The backtest appears after the next Lab run (weekdays, 12:30 UTC)."); return; }
  const S = B.stats, T = B.trades, row = (n, x) => `<tr><td class="s l">${n}</td><td class="${cls(x.cagr)}">${pct(x.cagr)}</td><td>${num(x.sharpe) ? x.sharpe.toFixed(2) : "–"}</td><td class="dn">${pct(x.maxdd, 0)}</td><td>${pct(x.vol, 0, false)}</td><td class="${cls(x.total)}">${pct(x.total, 0)}</td></tr>`;
  $("btsub").textContent = `${B.start} to ${B.end}, live settings`;
  $("btb").innerHTML = table(["", "A year", "Sharpe", "Worst fall", "Volatility", "Total"], [row(`${esc(B.label)} (rules)`, S.desk), row(`${esc(B.bench_name)} buy & hold`, S.bench), row(`All ${B.universe.length} ${NOUN}s, equal weight`, S.equal)])
    + `<p class="view">${T.n} trades, ${pct(T.win_rate, 0, false)} winners, average ${pct(T.avg)} (wins ${pct(T.avg_win)}, losses ${pct(T.avg_loss)}), held ${fmt(T.avg_days, 0)} days on average. Exits: ${T.by_exit.cx} trend broke, ${T.by_exit.mh} max hold, ${T.by_exit.tp} take-profit, ${T.by_exit.sl} stop-loss${T.by_exit.kl ? `, ${T.by_exit.kl} halt` : ""}.${B.halted ? ` <b class="dn">The drawdown halt fired on ${esc(B.halted)} and stopped it.</b>` : ""}</p>`
    + note(`The live desk code (rule analyst and risk engine) run on every day's close since ${esc(B.start)}, filled at that close plus slippage, every flagged buy approved a day late. Limits: stops are checked at the close only (live checks hourly); today's ${NOUN} list is used throughout, which flatters the result (survivorship: today's winners); the desk is mostly in cash, so compare risk as well as return. Claude as the analyst can't be replayed.`);
  const el = $("btc");
  if (!window.LightweightCharts) return;
  const ch = LightweightCharts.createChart(el, { layout: { background: { color: "transparent" }, textColor: css("--dim"), fontFamily: "IBM Plex Mono" },
    grid: { vertLines: { visible: false }, horzLines: { color: css("--rule") } }, rightPriceScale: { borderVisible: false, mode: 1 }, timeScale: { borderVisible: false }, autoSize: true });
  const C = B.curve, line = (k, color, title, w) => ch.addLineSeries({ color, lineWidth: w, title }).setData(C.dates.map((d, i) => ({ time: d, value: C[k][i] })));
  line("desk", css("--amber"), B.label, 2); line("bench", css("--blue"), B.bench_name, 1); line("equal", css("--dim"), "equal weight", 1);
  ch.timeScale().fitContent();
}

async function load() {
  const urls = [`https://raw.githubusercontent.com/quantercoder/alphaforge/main/site/${KIND}.json`, `${KIND}.json`];
  for (const u of urls) {
    try {
      const r = await fetch(u + "?t=" + Date.now(), { cache: "no-store" });
      if (r.ok) return await r.json();
    } catch (e) { /* next */ }
  }
  throw new Error(`${KIND}.json unavailable`);
}

load().then((d) => {
  A = d;
  $("built").textContent = when(A.asof);
  $("navtitle").firstChild.textContent = `${A.label} vs ${A.bench_name} buy & hold `;
  $("rulsub").textContent = `live.json → "${KIND}"`;
  for (const f of [renderStrip, renderAlpaca, renderPending, renderPositions, renderTheses, renderLog, renderRules, renderChart]) {
    try { f(); } catch (e) { console.error(f.name, e); }
  }
  fetch("aitest.json?t=" + Date.now(), { cache: "no-store" }).then((r) => r.ok ? r.json() : null).catch(() => null)
    .then((T) => { try { renderBacktest(T && T[KIND]); } catch (e) { console.error("renderBacktest", e); } });
}).catch((e) => { $("lstrip").innerHTML = note("This desk hasn't published data yet: it appears after its first hourly run."); console.error(e); });
$(`d-${KIND}`).classList.add("on");
tick();
setInterval(tick, 1000);
