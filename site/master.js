"use strict";
// AlphaForge Overview: the whole Alpaca paper account in one view. Holdings, owners and orders come from
// ai.json (the AI desk run writes Alpaca's view hourly); the account curve and market movers from the terminals.

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const num = (v) => typeof v === "number" && isFinite(v);
const fmt = (v, d = 2) => !num(v) ? "–" : v.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
const px = (v) => !num(v) ? "–" : fmt(v, v >= 100 ? 2 : v >= 1 ? 4 : 6);
const usd = (v) => !num(v) ? "–" : (v < 0 ? "-$" : "$") + fmt(Math.abs(v), 0);
const susd = (v) => !num(v) ? "–" : (v > 0 ? "+" : "") + usd(v);
const pct = (v, d = 1, sign = true) => !num(v) ? "–" : (sign && v > 0 ? "+" : "") + (v * 100).toFixed(d) + "%";
const cls = (v) => !num(v) || v === 0 ? "" : v > 0 ? "up" : "dn";
const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const table = (head, rows) => rows.length ? `<table><thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table>` : "";
const note = (t) => `<p class="note">${t}</p>`;
const when = (t) => t ? esc(t.replace("T", " ").slice(0, 16)) + " UTC" : "–";
const RAW = "https://raw.githubusercontent.com/quantercoder/alphaforge/main/site/";
const PAGE = { "Stocks": "index.html", "Crypto trend": "crypto.html", "AI desk": "ai.html", "AI stocks": "ai.html?desk=stocks", "Manual": "control.html" };
const link = (owner) => esc(owner).replace(/(Stocks|Crypto trend|AI desk|AI stocks|Manual)/g, (m) => `<a href="${PAGE[m]}">${m}</a>`);
const dayPct = (p) => num(p.day_pl) && num(p.mv) && p.mv - p.day_pl ? p.day_pl / (p.mv - p.day_pl) : null;

async function get(name, fresh) {
  for (const u of fresh ? [RAW + name, name] : [name, RAW + name]) {
    try {
      const r = await fetch(u + "?t=" + Date.now(), { cache: "no-store" });
      if (r.ok) return await r.json();
    } catch (e) { /* next */ }
  }
  return null;
}

function render(X, eq, cr) {
  const P = X.positions, total = X.equity, invested = P.reduce((s, p) => s + (p.mv || 0), 0);
  const curve = eq && eq.account && eq.account.curve || [], start = curve.length ? curve[0] : null;
  $("built").textContent = when(X.asof);
  $("lstrip").innerHTML = [
    ["Total portfolio", `<b>${usd(total)}</b>`],
    ["Today", `<span class="${cls(X.day_pl)}">${susd(X.day_pl)}</span> <small class="${cls(X.day_pl)}">${pct(X.day_pl / (total - X.day_pl))}</small>`],
    ["Since start", start ? `<span class="${cls(total - start)}">${susd(total - start)}</span> <small class="${cls(total - start)}">${pct(total / start - 1)}</small>` : "–"],
    ["Invested", `${usd(invested)} <small class="mut">${pct(invested / total, 0, false)}</small>`],
    ["Cash", usd(X.cash)],
    ["Positions", P.length],
  ].map(([n, v]) => `<div class="tile"><div class="n">${n}</div><div class="v">${v}</div></div>`).join("");

  const parts = X.parts || [];
  const sum = parts.reduce((s, p) => s + p.value, 0);
  $("partsb").innerHTML = !parts.length ? note("The split appears after the next hourly AI desk run.") : table(["Part", "What it trades", "Value", "Share", ""], parts.map((p) =>
    `<tr><td class="s"><a href="${esc(p.page)}">${esc(p.name)}</a></td><td class="l mut">${esc(WHAT[p.name] || "")}</td><td>${usd(p.value)}</td>
     <td>${pct(p.value / total, 0, false)}</td><td class="l" style="width:22%"><span class="bar" style="width:${Math.max(1, 100 * p.value / total)}%"></span></td></tr>`)
    .concat([`<tr><td class="s"><b>Total</b></td><td></td><td><b>${usd(sum)}</b></td><td>${Math.abs(sum - total) < 50 ? "= Alpaca" : `Alpaca ${usd(total)}`}</td><td></td></tr>`]))
    || note("The split appears after the next hourly AI desk run.");

  const mv = P.filter((p) => num(dayPct(p))).sort((a, b) => Math.abs(dayPct(b)) - Math.abs(dayPct(a))).slice(0, 8);
  $("moveb").innerHTML = table(["Symbol", "Today", "$", "Part"], mv.map((p) =>
    `<tr><td class="s">${esc(p.symbol)}</td><td class="${cls(p.day_pl)}">${pct(dayPct(p))}</td><td class="${cls(p.day_pl)}">${susd(p.day_pl)}</td><td class="l">${link(p.owner)}</td></tr>`))
    || note("No holdings moved today (markets closed, or nothing held).");

  $("chgb").innerHTML = table(["Time", "Side", "Symbol", "Qty", "Price", "Value", "Status", "Placed by"], X.orders.slice(0, 12).map((o) =>
    `<tr><td class="mut">${when(o.time)}</td><td class="${o.qty > 0 ? "up" : "dn"}">${o.qty > 0 ? "BUY" : "SELL"}</td><td class="s">${esc(o.symbol)}</td>
     <td>${fmt(Math.abs(o.qty), o.symbol.includes("/") ? 4 : 0)}</td><td>${px(o.price)}</td><td>${num(o.price) ? usd(Math.abs(o.filled || o.qty) * o.price) : "–"}</td>
     <td>${esc(o.status)}</td><td class="l">${link(o.owner)}</td></tr>`)) || note("No orders yet.");

  $("holdb").innerHTML = table(["Symbol", "Type", "Belongs to", "Qty", "Avg cost", "Last", "Value", "Weight", "Today", "Unrealized"], P.map((p) =>
    `<tr><td class="s">${esc(p.symbol)}</td><td class="mut">${p.cls === "crypto" ? "crypto" : "stock"}</td><td class="l">${link(p.owner)}</td>
     <td>${fmt(p.qty, p.cls === "crypto" ? 4 : 0)}</td><td>${px(p.avg)}</td><td>${px(p.last)}</td><td>${usd(p.mv)}</td><td>${pct(p.mv / total, 1, false)}</td>
     <td class="${cls(p.day_pl)}">${susd(p.day_pl)} <small>${pct(dayPct(p))}</small></td><td class="${cls(p.upl)}">${susd(p.upl)} <small>${pct(p.upl_pct)}</small></td></tr>`))
    + note("Belongs to: the part of the system that bought it. A symbol held by two parts shows each share (for example \"Stocks 80% + Manual 20%\"). Each part only ever sells its own share.");

  const movers = [];
  for (const [D, page] of [[eq, "index.html"], [cr, "crypto.html"]]) {
    if (!D || !D.quotes) continue;
    for (const [s, q] of Object.entries(D.quotes)) if (num(q.pct)) movers.push({ s, q, page, name: (D.names && D.names[s] || [])[0] || "" });
  }
  movers.sort((a, b) => b.q.pct - a.q.pct);
  const row = (m) => `<tr><td class="s"><a href="${m.page}#${encodeURIComponent(m.s)}">${esc(m.s)}</a></td><td class="l mut">${esc(m.name)}</td><td>${px(m.q.last)}</td><td class="${cls(m.q.pct)}">${pct(m.q.pct)}</td></tr>`;
  $("mktb").innerHTML = movers.length ? `<div class="split"><div><div class="sub">Up most</div>${table(["Symbol", "Name", "Last", "Change"], movers.slice(0, 6).map(row))}</div>
    <div><div class="sub">Down most</div>${table(["Symbol", "Name", "Last", "Change"], movers.slice(-6).reverse().map(row))}</div></div>` : note("No market data.");

  const el = $("curvec");
  if (!window.LightweightCharts || curve.length < 2) { el.innerHTML = note("No account history yet."); return; }
  const ch = LightweightCharts.createChart(el, {
    layout: { background: { color: "transparent" }, textColor: css("--dim"), fontFamily: "IBM Plex Mono" },
    grid: { vertLines: { visible: false }, horzLines: { color: css("--rule") } }, rightPriceScale: { borderVisible: false },
    timeScale: { borderVisible: false }, autoSize: true,
  });
  const pts = new Map(eq.account.dates.map((d, i) => [d, curve[i]]));
  pts.set(X.asof.slice(0, 10), total);
  ch.addLineSeries({ color: css("--amber"), lineWidth: 2, title: "Account" }).setData([...pts].sort().map(([t, v]) => ({ time: t, value: v })));
  ch.timeScale().fitContent();
}

const WHAT = {
  "Stocks (SPY sleeve)": "SPY, sized to a volatility target",
  "Crypto trend": "8 coins, weekly trend signal",
  "AI desk (crypto)": "12 coins, analyst + risk engine",
  "AI stocks": "20 large US stocks, analyst + risk engine",
  "Manual": "your own buys from the Control page",
};

Promise.all([get("ai.json", true), get("data.json"), get("crypto.json")]).then(([ai, eq, cr]) => {
  if (!ai || !ai.alpaca) { $("lstrip").innerHTML = note("The account view appears after the next hourly AI desk run."); return; }
  render(ai.alpaca, eq, cr);
}).catch((e) => console.error(e));
const tick = () => { $("ny").textContent = new Date().toLocaleTimeString("en-GB", { timeZone: "America/New_York", hour12: false }); };
tick();
setInterval(tick, 1000);
