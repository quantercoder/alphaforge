"use strict";
// AlphaForge Simulator: reruns the four models in the browser on real history plus price paths you invent,
// with the settings you choose, next to the settings live.json uses now. Data: sim.json (alphaforge/simdata.py).
// The models here are ports of the Python ones (live.index_target, the crypto trend strategy, ai_agent's rule
// analyst and risk engine); differences are listed in the page notes. Nothing here trades: "use as main" and
// "run beside" hand the settings to the Control page, which asks for confirmation and commits live.json.

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const num = (v) => typeof v === "number" && isFinite(v);
const fmt = (v, d = 2) => !num(v) ? "–" : v.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
const pct = (v, d = 1, sign = true) => !num(v) ? "–" : (sign && v > 0 ? "+" : "") + (v * 100).toFixed(d) + "%";
const cls = (v) => !num(v) || Math.abs(v) < 1e-9 ? "" : v > 0 ? "up" : "dn";
const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const note = (t) => `<p class="note">${t}</p>`;
const table = (head, rows) => `<table><thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table>`;
const RAW = "https://raw.githubusercontent.com/quantercoder/alphaforge/main/";

const MODELS = {
  index: { name: "Stocks: SPY volatility target", data: "spy", ann: 252, bench: "SPY",
    paths: ["index.target_vol", "index.max_leverage", "index.trend_filter", "index.band", "index.stop_loss", "index.stop_lookback", "max_drawdown_halt"],
    how: "Holds SPY at target volatility ÷ GARCH volatility (capped at max leverage), halved below the 200-day average, cash while SPY is more than the stop-loss below its recent high; trades only when the target moves more than the band." },
  crypto: { name: "Crypto trend sleeve", data: "crypto", ann: 365, bench: "BTC/USD",
    paths: ["crypto.strategy.target_vol", "crypto.strategy.max_weight", "crypto.rebalance_days", "crypto.max_drawdown_halt"],
    how: "Every rebalance: coins up over 20, 60 and 120 days, sized by inverse volatility, scaled to the target volatility; coins in a downtrend go to cash." },
  ai: { name: "AI desk (crypto)", data: "ai", ann: 365, bench: "BTC/USD", paths: [],
    how: "Rule analyst: buys coins above their 20- and 50-day averages, up over 30 days, RSI under 70; sells on the stop, the target, max hold, or when the trend breaks." },
  ai_stocks: { name: "AI stock picks", data: "ai_stocks", ann: 252, bench: "SPY", paths: [],
    how: "The same analyst and risk engine as the crypto desk, on 20 large US stocks, whole shares." },
};
const AI_KEYS = ["stop_loss", "take_profit", "max_hold_days", "risk_per_trade", "max_position", "max_exposure", "max_positions",
  "min_confidence", "daily_loss_limit", "max_drawdown_halt", "cooldown_days"];
for (const k of ["ai", "ai_stocks"]) MODELS[k].paths = AI_KEYS.map((x) => `${k}.${x}`);

const PRESETS = {
  none: [],
  crash: [{ target: "stocks", move: -35, days: 60, shape: "straight" }],
  flash: [{ target: "stocks", move: -12, days: 10, shape: "vee" }],
  winter: [{ target: "crypto", move: -60, days: 90, shape: "straight" }],
  btcpump: [{ target: "crypto", move: 80, days: 60, shape: "straight" }],
  melt: [{ target: "stocks", move: 25, days: 90, shape: "straight" }, { target: "crypto", move: 50, days: 90, shape: "straight" }],
  nvda: [{ target: "NVDA", move: -40, days: 20, shape: "straight" }],
};

let S = null, SCHEMA = [], LIVE = null, charts = {};
const tuned = {};   // model -> {path: value}
let shocks = PRESETS.crash.map((x) => ({ ...x })), noise = 25, years = 3;  // real crashes are choppy: a smooth path has no volatility

// ---------------------------------------------------------------- helpers

const getp = (o, p) => p.split(".").reduce((a, k) => (a == null ? a : a[k]), o);
const key = (p) => p.split(".").pop();
function current(model) { const o = {}; for (const p of MODELS[model].paths) o[p] = getp(S.config, p) ?? field(p).default; return o; }
const params = (vals) => Object.fromEntries(Object.entries(vals).map(([p, v]) => [key(p), v]));
const field = (p) => SCHEMA.find((f) => f.path === p) || { path: p, label: key(p), kind: "num", min: 0, max: 1e9, step: 0.01 };

function rng(seed) { // mulberry32
  return () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
}
const hash = (s) => [...s].reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619), 2166136261);
function gauss(r) { let u = 0, v = 0; while (!u) u = r(); while (!v) v = r(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); }

function addDays(d, n, business) {
  const x = new Date(d + "T00:00:00Z");
  const step = n < 0 ? -1 : 1;
  for (let i = 0; i < Math.abs(n);) { x.setUTCDate(x.getUTCDate() + step); if (!business || (x.getUTCDay() % 6)) i++; }
  return x.toISOString().slice(0, 10);
}

// ---------------------------------------------------------------- scenario: bend the prices

const STOCKS = () => new Set(["SPY", ...Object.keys(S.ai_stocks.close)]);
const CRYPTO = () => new Set([...Object.keys(S.crypto.close), ...Object.keys(S.ai.close)]);
const horizon = () => Math.max(30, ...shocks.map((x) => +x.days + 20));

function factor(sym, k) { // price multiple k bars after today
  let f = 1;
  for (const x of shocks) {
    const hit = x.target === sym || (x.target === "stocks" && STOCKS().has(sym)) || (x.target === "crypto" && CRYPTO().has(sym));
    if (!hit) continue;
    const g = 1 + x.move / 100, n = Math.max(1, +x.days), j = Math.min(k, n);
    if (x.shape === "straight") f *= Math.pow(g, j / n);
    else if (x.shape === "gap") f *= g;
    else { const h = n / 2; f *= Math.pow(g, k <= h ? k / h : Math.max(0, n - k) / h); } // vee: down (or up) and back
  }
  return f;
}

function extend(series, sym, H, ann) {
  // noise is a Brownian bridge: random daily wiggles that end where your move ends
  const last = series[series.length - 1], r = rng(hash(sym) ^ 12345), W = [0];
  for (let k = 1; k <= H; k++) W.push(W[k - 1] + gauss(r) * noise / 100 / Math.sqrt(ann));
  const out = [];
  for (let k = 1; k <= H; k++) out.push(last * factor(sym, k) * Math.exp(W[k] - k / H * W[H]));
  return series.concat(out);
}

function panel(name, ann, business) {
  const P = S[name], H = horizon(), dates = P.dates.slice();
  for (let k = 1; k <= H; k++) dates.push(addDays(P.dates[P.dates.length - 1], k, business));
  const close = {};
  for (const [s, c] of Object.entries(P.close)) { const lastOk = c.map((v, i) => v == null ? -1 : i).filter((i) => i >= 0).pop(); if (lastOk == null) continue; const cc = c.slice(); for (let i = 0; i < cc.length; i++) if (cc[i] == null && i > 0 && cc[i - 1] != null) cc[i] = cc[i - 1]; close[s] = extend(cc, s, H, ann); }
  const volume = {};
  if (P.volume) for (const s of Object.keys(close)) { const v = P.volume[s] || []; const m = v.slice(-30).filter(num); const avg = m.length ? m.reduce((a, b) => a + b) / m.length : 0; volume[s] = v.concat(Array(H).fill(avg)); }
  return { dates, close, volume, today: P.dates.length - 1 };
}

function spyPanel() {
  const H = horizon(), P = S.spy, close = extend(P.close.slice(), "SPY", H, 252), vol = P.vol.slice(), g = P.garch;
  let h = g.h;
  for (let i = P.close.length; i < close.length; i++) { vol.push(Math.sqrt(h * 252)); const x = Math.log(close[i] / close[i - 1]) - g.mu; h = g.s2 * (1 - g.a - g.b) + g.a * x * x + g.b * h; }
  const dates = P.dates.slice();
  for (let k = 1; k <= H; k++) dates.push(addDays(P.dates[P.dates.length - 1], k, true));
  return { dates, close: { SPY: close }, vol, today: P.dates.length - 1 };
}

function startIndex(D, warm, fromDate) {
  const want = fromDate || addDays(D.dates[D.today], -Math.round(365 * years), false);
  let i = D.dates.findIndex((d) => d >= want);
  return Math.max(warm, i < 0 ? D.today : i);
}

// ---------------------------------------------------------------- the models

function simIndex(D, P, s0) {
  const c = D.close.SPY, v = D.vol, n = c.length, pre = [0];
  for (const x of c) pre.push(pre[pre.length - 1] + x);
  let nav = 1, w = 0, last = null, hw = 1, halted = false;
  const navs = [], ex = [], ev = [];
  for (let t = s0; t < n; t++) {
    if (t > s0) { const r = c[t] / c[t - 1] - 1; nav *= 1 + w * r; w = w * (1 + r) / (1 + w * r); }
    hw = Math.max(hw, nav);
    if (!halted && nav / hw - 1 < -P.max_drawdown_halt) { halted = true; nav -= Math.abs(w) * nav * 0.0007; w = 0; ev.push([t, `drawdown halt at ${pct(nav / hw - 1)}: sold everything, stopped`]); }
    if (!halted && num(v[t]) && v[t] > 0) {
      let tg = Math.min(P.max_leverage, P.target_vol / v[t]);
      const below = t >= 199 && c[t] < (pre[t + 1] - pre[t - 199]) / 200;
      if (P.trend_filter && below) tg = Math.min(tg / 2, 1);
      let stop = false;
      if (P.stop_loss > 0) { // same rule as live.index_weights: cash while SPY is stop_loss below its stop_lookback-day high
        let hi = 0;
        for (let k = Math.max(0, t - (P.stop_lookback || 63) + 1); k <= t; k++) hi = Math.max(hi, c[k]);
        if (c[t] < hi * (1 - P.stop_loss)) { stop = true; tg = 0; }
      }
      const re = last === null || Math.abs(tg - last) > P.band, nw = re ? tg : last;
      if (re || Math.abs(w - nw) > 0.25) {
        if (Math.abs(nw - w) > 0.01) ev.push([t, `${nw < w ? "cut" : "raised"} SPY to ${nw.toFixed(2)}x (${stop ? `stop-loss: ${pct(P.stop_loss, 0, false)} below its ${P.stop_lookback || 63}-day high` : `GARCH vol ${pct(v[t], 0, false)}${P.trend_filter && below ? ", below its 200-day average: halved" : ""}`})`]);
        nav -= Math.abs(nw - w) * nav * 0.0007; w = nw; last = nw;
      }
    }
    navs.push(nav); ex.push(w);
  }
  return { navs, ex, ev };
}

function capWeights(w, cap) {
  const gross = w.reduce((a, b) => a + Math.abs(b), 0);
  if (!gross) return w;
  const capped = w.map(() => false);
  for (let it = 0; it < 20; it++) {
    const over = w.map((x) => Math.abs(x) > cap + 1e-12);
    if (!over.some(Boolean)) break;
    over.forEach((o, i) => { if (o) capped[i] = true; });
    w = w.map((x, i) => capped[i] ? Math.sign(x) * cap : x);
    const free = w.map((x, i) => !capped[i] && x !== 0), room = gross - w.reduce((a, b) => a + Math.abs(b), 0);
    const fs = w.reduce((a, x, i) => a + (free[i] ? Math.abs(x) : 0), 0);
    if (room <= 1e-12 || !fs) break;
    w = w.map((x, i) => free[i] ? x * (1 + room / fs) : x);
  }
  return w;
}

function trendTarget(D, syms, t, P) {
  const lb = 60, score = [], vol = [], R = [];
  for (const s of syms) {
    const c = D.close[s], ok = (i) => i >= 0 && num(c[i]) && c[i] > 0;
    const sc = [20, 60, 120].map((n) => ok(t) && ok(t - n) ? Math.sign(Math.log(c[t]) - Math.log(c[t - n])) : NaN);
    score.push(sc.reduce((a, b) => a + b, 0) / 3);
    const r = [];
    for (let i = t - lb + 1; i <= t; i++) r.push(ok(i) && ok(i - 1) ? c[i] / c[i - 1] - 1 : NaN);
    const x = r.filter(num), m = x.reduce((a, b) => a + b, 0) / (x.length || 1);
    vol.push(x.length > 1 ? Math.sqrt(x.reduce((a, b) => a + (b - m) ** 2, 0) / (x.length - 1)) : NaN);
    R.push(r.map((y) => num(y) ? y : 0));
  }
  let u = syms.map((_, i) => { const q = Math.max(0, score[i]) / vol[i]; return num(q) ? q : 0; });
  const su = u.reduce((a, b) => a + b, 0);
  if (!su) return syms.map(() => 0);
  let w = capWeights(u.map((x) => x / su), P.max_weight);
  const k = syms.length, mean = R.map((r) => r.reduce((a, b) => a + b, 0) / lb);
  let v = 0;
  for (let i = 0; i < k; i++) for (let j = 0; j < k; j++) {
    if (!w[i] || !w[j]) continue;
    let cv = 0;
    for (let d = 0; d < lb; d++) cv += (R[i][d] - mean[i]) * (R[j][d] - mean[j]);
    cv /= lb - 1;
    v += w[i] * w[j] * (i === j ? cv : 0.7 * cv);
  }
  v *= 252; // as portfolio.vol_target
  if (v <= 0) return w.map(() => 0);
  let scale = P.target_vol / Math.sqrt(v);
  const gross = w.reduce((a, b) => a + Math.abs(b), 0);
  if (gross * scale > P.max_leverage) scale = P.max_leverage / gross;
  return w.map((x) => Math.max(-P.max_weight, Math.min(P.max_weight, x * scale)));
}

function simCrypto(D, P, s0) {
  const syms = Object.keys(D.close), n = D.dates.length;
  let nav = 1, w = syms.map(() => 0), lastSig = null, hw = 1, halted = false;
  const navs = [], ex = [], ev = [];
  P = { max_leverage: S.config.crypto.strategy.max_leverage ?? 1, ...P };
  for (let t = s0; t < n; t++) {
    if (t > s0) {
      const r = syms.map((s) => { const c = D.close[s]; return num(c[t]) && num(c[t - 1]) && c[t - 1] > 0 ? c[t] / c[t - 1] - 1 : 0; });
      const R = w.reduce((a, x, i) => a + x * r[i], 0);
      nav *= 1 + R; w = w.map((x, i) => x * (1 + r[i]) / (1 + R));
    }
    hw = Math.max(hw, nav);
    if (!halted && nav / hw - 1 < -P.max_drawdown_halt) { halted = true; ev.push([t, `drawdown halt at ${pct(nav / hw - 1)}: sold everything, stopped`]); nav -= w.reduce((a, b) => a + Math.abs(b), 0) * nav * 0.0035; w = w.map(() => 0); }
    if (!halted && t >= 120 && (lastSig === null || t - lastSig >= P.rebalance_days)) {
      const tw = trendTarget(D, syms, t, P), turn = tw.reduce((a, x, i) => a + Math.abs(x - w[i]), 0);
      nav -= turn * nav * 0.0035;
      const was = w.reduce((a, b) => a + b, 0), now = tw.reduce((a, b) => a + b, 0);
      if (turn > 0.05) ev.push([t, now < 0.01 ? "all coins in a downtrend: sold to cash" : `rebalanced to ${pct(now, 0, false)} invested: ${syms.map((s, i) => [s, tw[i]]).filter((x) => x[1] > 0.005).sort((a, b) => b[1] - a[1]).map(([s, x]) => `${s.split("/")[0]} ${pct(x, 0, false)}`).join(", ")}${was > 0.01 && now > was ? "" : ""}`]);
      w = tw; lastSig = t;
    }
    navs.push(nav); ex.push(w.reduce((a, b) => a + b, 0));
  }
  return { navs, ex, ev };
}

function features(c, vo, t, ann, rsi) {
  if (t < 60 || !num(c[t])) return null;
  const p = c[t], slice = (a, b) => c.slice(Math.max(0, a), b + 1).filter(num);
  const mean = (x) => x.reduce((a, b) => a + b, 0) / x.length;
  const rets = []; for (let i = t - 29; i <= t; i++) if (num(c[i]) && num(c[i - 1])) rets.push(c[i] / c[i - 1] - 1);
  const m = mean(rets), vol = Math.sqrt(rets.reduce((a, b) => a + (b - m) ** 2, 0) / (rets.length - 1)) * Math.sqrt(ann);
  const v7 = vo ? vo.slice(t - 6, t + 1).filter(num) : [], v30 = vo ? vo.slice(t - 29, t + 1).filter(num) : [];
  const l90 = slice(t - 89, t);
  return { p, r7: p / c[t - 7] - 1, r30: p / c[t - 30] - 1, r90: t > 90 ? p / c[t - 90] - 1 : null, vol,
    m20: p / mean(slice(t - 19, t)) - 1, m50: p / mean(slice(t - 49, t)) - 1, rsi: rsi[t],
    fromLow: p / Math.min(...l90) - 1, volr: v30.length >= 30 && mean(v30) ? mean(v7) / mean(v30) : null };
}

function rsiSeries(c, n = 14) { // pandas ewm(alpha=1/n, adjust=True) of gains and losses
  const a = 1 / n, out = [NaN]; let nu = 0, du = 0, nd = 0, dd = 0;
  for (let i = 1; i < c.length; i++) {
    const d = num(c[i]) && num(c[i - 1]) ? c[i] - c[i - 1] : 0;
    nu = Math.max(d, 0) + (1 - a) * nu; du = 1 + (1 - a) * du; nd = Math.max(-d, 0) + (1 - a) * nd; dd = 1 + (1 - a) * dd;
    out.push(100 - 100 / (1 + (nu / du) / (nd / dd)));
  }
  return out;
}

function simAI(D, P, s0, crypto) {
  const syms = Object.keys(D.close), n = D.dates.length, ann = crypto ? 365 : 252, fee = crypto ? 0.0025 : 0;
  const rsi = Object.fromEntries(syms.map((s) => [s, rsiSeries(D.close[s])]));
  const day = (t) => Date.parse(D.dates[t] + "T00:00:00Z") / 864e5;
  let cash = 1, pos = {}, cool = {}, hw = 1, prev = 1, halted = false;
  const navs = [], ex = [], ev = [];
  const value = (t) => Object.entries(pos).reduce((a, [s, p]) => a + p.q * D.close[s][t], 0);
  const sell = (s, t, why) => { const p = pos[s]; cash += p.q * D.close[s][t]; ev.push([t, `sold ${s}: ${why} (${pct(D.close[s][t] / p.entry - 1)})`]); if (why === "stop-loss") cool[s] = day(t) + P.cooldown_days; delete pos[s]; };
  for (let t = s0; t < n; t++) {
    let nav = cash + value(t);
    hw = Math.max(hw, nav);
    if (!halted && nav / hw - 1 < -P.max_drawdown_halt) { halted = true; for (const s of Object.keys(pos)) sell(s, t, "drawdown halt"); ev.push([t, `pot ${pct(nav / hw - 1)} from its peak: halted`]); }
    if (!halted) {
      for (const [s, p] of Object.entries(pos)) {
        const px = D.close[s][t];
        const why = px <= p.stop ? "stop-loss" : px >= p.target ? "take-profit" : day(t) - p.opened >= P.max_hold_days ? "max hold" : null;
        if (why) sell(s, t, why);
      }
      nav = cash + value(t);
      const blocked = nav / prev - 1 < -P.daily_loss_limit;
      let exposure = value(t);
      for (const s of syms) {
        const f = features(D.close[s], D.volume[s], t, ann, rsi[s]);
        if (!f) continue;
        const up = f.m20 > 0 && f.m50 > 0 && f.r30 > 0;
        if (pos[s]) { if (f.m20 < 0 && f.r7 < 0) { sell(s, t, "trend broke"); exposure = value(t); } continue; }
        if (!up || f.rsi >= 70 || blocked) continue;
        const conf = 0.6 + 0.05 * ((f.r7 > 0) + ((f.r90 || 0) > 0) + ((f.volr || 0) > 1));
        if (conf < P.min_confidence || Object.keys(pos).length >= P.max_positions || (cool[s] && cool[s] > day(t))) continue;
        const notional = Math.max(0, Math.min(nav * P.risk_per_trade / P.stop_loss * conf, P.max_position * nav, P.max_exposure * nav - exposure, cash * 0.99));
        if (notional * 10000 < 25) continue; // min order $25 on the $10,000 pot
        const q = crypto ? notional / f.p * (1 - fee) : Math.floor(notional * 10000 / f.p) / 10000;
        if (q <= 0) continue;
        const cost = crypto ? notional : q * f.p;
        const high = f.vol > 0.9 || f.rsi > 75 || f.fromLow > 1 || f.vol > P.approve_vol || (exposure + cost) / nav > P.approve_exposure;
        cash -= cost; exposure += cost;
        pos[s] = { q, entry: f.p, opened: day(t), stop: f.p * (1 - P.stop_loss), target: f.p * (1 + P.take_profit) };
        ev.push([t, `bought ${s} ${pct(cost / nav, 0, false)} of the pot at ${fmt(f.p, f.p >= 100 ? 2 : 4)} (confidence ${conf.toFixed(2)})${high ? ", would ask you first" : ""}`]);
      }
    }
    nav = cash + value(t);
    prev = nav;
    navs.push(nav); ex.push(value(t) / nav);
  }
  return { navs, ex, ev };
}

function run(model, vals, s0, D) {
  const P = params(vals);
  if (model === "index") return simIndex(D, P, s0);
  if (model === "crypto") return simCrypto(D, P, s0);
  return simAI(D, { approve_vol: S.config[model].approve_vol, approve_exposure: S.config[model].approve_exposure, ...P }, s0, model === "ai");
}

// ---------------------------------------------------------------- stats and drawing

function stats(navs, from, to, ann) {
  const x = navs.slice(from, to + 1);
  if (x.length < 2) return {};
  let peak = x[0], dd = 0;
  const r = [];
  for (let i = 1; i < x.length; i++) { peak = Math.max(peak, x[i]); dd = Math.min(dd, x[i] / peak - 1); r.push(x[i] / x[i - 1] - 1); }
  const m = r.reduce((a, b) => a + b, 0) / r.length, sd = Math.sqrt(r.reduce((a, b) => a + (b - m) ** 2, 0) / Math.max(1, r.length - 1));
  return { ret: x[x.length - 1] / x[0] - 1, dd, sharpe: sd ? m / sd * Math.sqrt(ann) : null };
}

function benchSeries(D, sym) { // the benchmark on this panel's dates (SPY comes from its own panel)
  if (D.close[sym]) return D.close[sym];
  const P = PAN.index, m = new Map(P.dates.map((d, i) => [d, P.close.SPY[i]]));
  let last = null;
  return D.dates.map((d) => (last = m.get(d) ?? last));
}

function panels() {
  return { index: spyPanel(), crypto: panel("crypto", 365, false), ai: panel("ai", 365, false), ai_stocks: panel("ai_stocks", 252, true) };
}

function renderModel(model, D) {
  const M = MODELS[model], warm = model === "index" ? 200 : model === "crypto" ? 121 : 91;
  const s0 = startIndex(D, warm), today = D.today;
  const cur = run(model, current(model), s0, D), tun = run(model, tuned[model], s0, D);
  const b = benchSeries(D, M.bench);
  const bench = b ? b.slice(s0).map((v) => v / b[s0]) : null;
  const iT = today - s0, end = D.dates.length - 1 - s0;
  const row = (name, r, x) => {
    const h = stats(r.navs || r, 0, iT, M.ann), sc = stats(r.navs || r, iT, end, M.ann);
    return `<tr><td class="s">${name}</td><td class="${cls(h.ret)}">${pct(h.ret)}</td><td class="dn">${pct(h.dd)}</td><td>${fmt(h.sharpe)}</td>
      <td class="${cls(sc.ret)}">${pct(sc.ret)}</td><td class="dn">${pct(sc.dd)}</td><td>${x != null ? pct(x, 0, false) : "–"}</td></tr>`;
  };
  const changed = M.paths.filter((p) => JSON.stringify(tuned[model][p]) !== JSON.stringify(current(model)[p]));
  const all = tun.ev.filter(([t]) => t > today), evs = all.slice(0, 40), asks = all.filter(([, x]) => x.endsWith("would ask you first")).length;
  const box = $("m_" + model);
  box.querySelector(".res").innerHTML =
    table(["", `History (${years}y)`, "Worst drop", "Sharpe", "In your scenario", "Worst drop", "Invested at end"], [
      row("Current settings", cur, cur.ex[cur.ex.length - 1]),
      row(`<span class="amber">Your settings</span>`, tun, tun.ex[tun.ex.length - 1]),
      bench ? row(`${M.bench} buy &amp; hold`, bench, 1) : ""])
    + (changed.length ? "" : note("Your settings equal the current ones: change a value on the left to compare."))
    + `<div class="sub">What your settings do in the scenario${asks ? ` <small class="amber">(${asks} buys would wait for your approval; the simulation assumes you approve)</small>` : ""}${all.length > 40 ? ` <small class="mut">first 40 of ${all.length}</small>` : ""}</div>`
    + (evs.length ? `<table><tbody>${evs.map(([t, x]) => `<tr><td class="mut">day ${t - today}</td><td class="l wrap">${esc(x)}</td></tr>`).join("")}</tbody></table>` : note("No trades in the scenario: the model holds what it had."))
    + `<div class="form"><button class="btn on" data-go="main" ${changed.length ? "" : "disabled"}>Use as main model…</button>
       <button class="btn" data-go="shadow">Run beside (shadow)…</button><span class="mut">Opens the Control page to confirm; nothing changes until you save there.</span></div>`;
  box.querySelectorAll("button[data-go]").forEach((btn) => btn.onclick = () => handoff(model, btn.dataset.go));
  draw(model, D, s0, cur.navs, tun.navs, bench, today);
}

function draw(model, D, s0, a, b, c, today) {
  const el = $("c_" + model);
  if (!window.LightweightCharts) { el.innerHTML = note("Chart library didn't load."); return; }
  if (charts[model]) charts[model].remove();
  const ch = charts[model] = LightweightCharts.createChart(el, {
    layout: { background: { color: "transparent" }, textColor: css("--dim"), fontFamily: "IBM Plex Mono" },
    grid: { vertLines: { visible: false }, horzLines: { color: css("--rule") } }, rightPriceScale: { borderVisible: false },
    timeScale: { borderVisible: false }, autoSize: true,
  });
  const data = (x) => x.map((v, i) => ({ time: D.dates[s0 + i], value: +(v * 100).toFixed(3) }));
  if (c) ch.addLineSeries({ color: css("--dim"), lineWidth: 1, title: MODELS[model].bench }).setData(data(c));
  const s1 = ch.addLineSeries({ color: css("--blue"), lineWidth: 1, title: "current" });
  s1.setData(data(a));
  ch.addLineSeries({ color: css("--amber"), lineWidth: 2, title: "yours" }).setData(data(b));
  s1.setMarkers([{ time: D.dates[today], position: "aboveBar", color: css("--amber"), shape: "arrowDown", text: "today → scenario" }]);
  ch.timeScale().fitContent();
}

function form(model) {
  const M = MODELS[model];
  return `<table class="ctl"><tbody>${M.paths.map((p) => {
    const f = field(p), v = tuned[model][p], id = `i_${p.replace(/\./g, "_")}`;
    const pc = f.kind === "pct";
    const inp = f.kind === "bool" ? `<input type="checkbox" id="${id}" ${v ? "checked" : ""}>`
      : `<input type="number" id="${id}" value="${pc ? +(v * 100).toFixed(3) : v}" min="${pc ? f.min * 100 : f.min}" max="${pc ? f.max * 100 : f.max}" step="${pc ? +(f.step * 100).toFixed(3) : f.step}">${pc ? " %" : ""}`;
    const now = current(model)[p];
    return `<tr><td class="l"><b>${esc(f.label)}</b><br><small class="mut">now ${esc(f.kind === "bool" ? (now ? "on" : "off") : pc ? pct(now, 1, false) : now)}</small></td><td class="l">${inp}</td></tr>`;
  }).join("")}</tbody></table><div class="form"><button class="btn" data-reset="${model}">Reset to current</button></div>`;
}

function bindForm(model) {
  for (const p of MODELS[model].paths) {
    const f = field(p), el = $(`i_${p.replace(/\./g, "_")}`);
    el.onchange = () => {
      let v = f.kind === "bool" ? el.checked : parseFloat(el.value);
      if (f.kind !== "bool") {
        if (!num(v)) return;
        if (f.kind === "pct") v = v / 100;
        if (f.kind === "int") v = Math.round(v);
        v = Math.min(f.max, Math.max(f.min, v));
      }
      tuned[model][p] = v;
      recompute(model);
    };
  }
  $("m_" + model).querySelector(`button[data-reset]`).onclick = () => { tuned[model] = current(model); renderForms(model); recompute(model); };
}

function renderForms(only) {
  for (const m of only ? [only] : Object.keys(MODELS)) { $("m_" + m).querySelector(".frm").innerHTML = form(m); bindForm(m); }
}

let PAN = null;
function recompute(only) {
  if (!only) PAN = panels();
  for (const m of only ? [only] : Object.keys(MODELS)) {
    try { renderModel(m, PAN[m]); } catch (e) { console.error(m, e); $("m_" + m).querySelector(".res").innerHTML = note("Simulation failed: " + esc(e.message)); }
  }
  if (!only) renderShadows();
}

// ---------------------------------------------------------------- scenario editor

function renderScenario() {
  const targets = [["stocks", "All stocks (SPY + 20 AI stocks)"], ["crypto", "All crypto"], ["SPY", "SPY"],
    ...[...CRYPTO()].sort().map((s) => [s, s]), ...Object.keys(S.ai_stocks.close).map((s) => [s, s])];
  $("scnb").innerHTML = `<div class="form">Presets: ${Object.entries({ none: "No shock (history only)", crash: "Stock crash −35%", flash: "Flash crash −12% and back", winter: "Crypto winter −60%", btcpump: "Crypto rally +80%", melt: "Melt-up", nvda: "NVDA −40%" })
      .map(([k, n]) => `<button class="btn" data-p="${k}">${n}</button>`).join("")}</div>
    <table class="ctl"><thead><tr><th>Asset</th><th>Move</th><th>Over</th><th>Shape</th><th></th></tr></thead><tbody>${shocks.map((x, i) => `<tr>
      <td class="l"><select data-i="${i}" data-k="target">${targets.map(([v, n]) => `<option value="${esc(v)}" ${v === x.target ? "selected" : ""}>${esc(n)}</option>`).join("")}</select></td>
      <td class="l"><input type="number" data-i="${i}" data-k="move" value="${x.move}" min="-95" max="500" step="1"> %</td>
      <td class="l"><input type="number" data-i="${i}" data-k="days" value="${x.days}" min="1" max="365" step="1"> days</td>
      <td class="l"><select data-i="${i}" data-k="shape">${[["straight", "steady"], ["gap", "all on day 1"], ["vee", "there and back (V)"]].map(([v, n]) => `<option value="${v}" ${v === x.shape ? "selected" : ""}>${n}</option>`).join("")}</select></td>
      <td><button class="btn" data-del="${i}">remove</button></td></tr>`).join("")}</tbody></table>
    <div class="form"><button class="btn" id="addshock">+ add a price move</button>
      <label>Random daily noise <input type="number" id="noise" value="${noise}" min="0" max="200" step="5"> % a year</label>
      <label>History shown <select id="years">${[1, 2, 3, 5, 10].map((y) => `<option ${y === years ? "selected" : ""}>${y}</option>`).join("")}</select> years</label>
      <button class="btn on" id="runsim">Run simulation</button></div>
    ${note(`Moves start the day after the last close (${esc(S.spy.dates[S.spy.dates.length - 1])}) and run ${horizon()} days. Assets without a move stay flat (plus the noise). Keep some noise: a perfectly smooth fall has no volatility, and the volatility models react to volatility, not to direction. Moves on the same asset multiply. AI stock data goes back about 3 years, the AI coin data about 3 years.`)}`;
  $("scnb").querySelectorAll("[data-p]").forEach((b) => b.onclick = () => { shocks = PRESETS[b.dataset.p].map((x) => ({ ...x })); renderScenario(); recompute(); });
  $("scnb").querySelectorAll("[data-i]").forEach((el) => el.onchange = () => { const x = shocks[+el.dataset.i]; x[el.dataset.k] = el.type === "number" ? +el.value : el.value; });
  $("scnb").querySelectorAll("[data-del]").forEach((b) => b.onclick = () => { shocks.splice(+b.dataset.del, 1); renderScenario(); });
  $("addshock").onclick = () => { shocks.push({ target: "stocks", move: -20, days: 30, shape: "straight" }); renderScenario(); };
  $("noise").onchange = (e) => { noise = Math.max(0, +e.target.value || 0); };
  $("years").onchange = (e) => { years = +e.target.value; };
  $("runsim").onclick = () => { renderScenario(); recompute(); };
}

// ---------------------------------------------------------------- hand-off to the Control page, shadows

function handoff(model, mode) {
  let name = MODELS[model].name;
  if (mode === "shadow") {
    name = prompt("A name for this shadow model (it is tracked beside the main one, without trading):", `${MODELS[model].name} variant`);
    if (!name) return;
  }
  const payload = { mode, model, name: name.slice(0, 60), params: tuned[model] };
  location.href = "control.html#sim=" + encodeURIComponent(btoa(JSON.stringify(payload)));
}

function renderShadows() {
  const C = (LIVE && LIVE.challengers) || [];
  if (!C.length) { $("shdb").innerHTML = note("No shadow models yet. Tune a model below and press <b>Run beside (shadow)</b>: it is saved to live.json and tracked here from that day against the main model, on real prices, without trading."); return; }
  const rows = C.map((c) => {
    const D = PAN[c.model], M = MODELS[c.model];
    if (!D || !M) return "";
    const s = D.dates.findIndex((d) => d >= c.saved.slice(0, 10));
    if (s < 0 || s >= D.today) return `<tr><td class="s">${esc(c.name)}</td><td>${esc(M.name)}</td><td class="mut">${esc(c.saved.slice(0, 10))}</td><td colspan="3" class="mut">tracking starts after the next close</td></tr>`;
    const main = run(c.model, current(c.model), s, D).navs, sh = run(c.model, { ...current(c.model), ...c.params }, s, D).navs;
    const k = D.today - s, a = main[k] - 1, b = sh[k] - 1;
    return `<tr><td class="s">${esc(c.name)}</td><td>${esc(M.name)}</td><td class="mut">${esc(c.saved.slice(0, 10))}</td>
      <td class="${cls(a)}">${pct(a)}</td><td class="${cls(b)}">${pct(b)}</td><td class="${cls(b - a)}">${pct(b - a)}</td></tr>`;
  });
  $("shdb").innerHTML = table(["Shadow", "Model", "Since", "Main model", "Shadow", "Difference"], rows)
    + note("Both are simulated from the shadow's start on real closes (no scenario), with the same code as the cards below. Promote one with <b>Use as main model</b> on its card after loading its settings, or remove it on the Control page.");
}

function renderLearner(L) {
  if (!L || !L.books) { $("lrnb").innerHTML = note("The learner's first scores appear after the next trading run."); return; }
  const NAMES = { spy: "Stocks (SPY)", crypto: "Crypto trend" };
  const row = (r) => `<tr><td class="s l">${r.live ? "<b>" + esc(r.name) + "</b>" : esc(r.name)}</td><td class="${cls(r.score)}">${r.score.toFixed(2)}</td>
    <td class="${cls(r.ret_6m)}">${pct(r.ret_6m)}</td><td class="dn">${pct(r.maxdd_6m)}</td></tr>`;
  const book = ([k, B]) => {
    const live = B.table.find((r) => r.live), top = B.table.filter((r) => !r.live).slice(0, 6), sw = (B.switches || []).slice(-1)[0];
    return `<div><div class="sub">${esc(NAMES[k] || k)}: leader <b>${esc(B.leader)}</b>, ${B.streak}/${L.patience} days${sw ? ` · last switch ${esc(sw.date)} to ${esc(sw.to)}` : ""}</div>
      ${table(["Settings", "Score", "6 months", "Worst fall"], top.concat(live ? [live] : []).map(row))}</div>`;
  };
  const RLN = { spy: ["SPY", "the volatility target"], crypto: ["the crypto trend book", "the trend book"] };
  const rlOne = ([k, R]) => `<div><div class="sub">RL agent: sizes ${RLN[k][0]}</div><p class="view">Today: <b>${esc(R.state_now)}</b> → <b>${R.action_now}x</b> ${RLN[k][1]}.</p>`
    + table(["Market situation", "Days seen", "It holds"], R.states.slice(0, 10).map((x) => `<tr><td class="l">${esc(x.state)}</td><td>${x.seen}</td><td>${x.holds}x</td></tr>`)) + "</div>";
  const rl = L.rl && L.rl.spy ? `<div class="split">${Object.entries(L.rl).map(rlOne).join("")}</div>`
    + note("Reinforcement learning: each agent learns from the prices which multiple of its sleeve's normal position (0, 0.5, 1 or 1.5x) pays best in each market situation, after a risk penalty, and moves away from 1x only when its edge holds up statistically. Learning is walk-forward, so its results in the tables above are out of sample. Experience fades over about three years. The crypto agent reads the market from BTC.") : "";
  $("lrnb").innerHTML = `<p class="view">A sleeve switches only after its leader wins by ${L.margin} for ${L.patience} trading days in a row. Auto-switch is <b>${L.auto ? "on" : "off (recommends only; turn it on on the Control page)"}</b>. As of ${esc(L.asof)}.</p>`
    + `<div class="split">${Object.entries(L.books).map(book).join("")}</div>` + rl
    + note(`Score: Sharpe ratio over cash on real prices, recent days counting more (weight halves every ${L.half_life} trading days). Scores this close together are mostly noise, which is why it waits for a clear, lasting lead. The AI desks are not in the learner yet.`);
}

// ---------------------------------------------------------------- start

async function getJSON(urls) {
  for (const u of urls) { try { const r = await fetch(u + "?t=" + Date.now(), { cache: "no-store" }); if (r.ok) return await r.json(); } catch (e) { /* next */ } }
  return null;
}

async function init() {
  let L;
  [S, SCHEMA, LIVE, L] = await Promise.all([getJSON(["sim.json"]), getJSON(["controls.json"]), getJSON([RAW + "live.json"]), getJSON([RAW + "state/learn.json"])]);
  renderLearner(L);
  if (!S) { $("scnb").innerHTML = note("sim.json isn't published yet: it is built by the next terminal run."); return; }
  SCHEMA = SCHEMA || [];
  $("built").textContent = S.asof.replace("T", " ").slice(0, 16) + " UTC";
  $("models").innerHTML = Object.entries(MODELS).map(([k, M]) => `<section class="p simm" id="m_${k}"><h2><span>${esc(M.name)}</span><small>${esc(M.how)}</small></h2>
    <div class="simgrid"><div class="frm"></div><div><div class="chart" id="c_${k}" style="height:240px"></div><div class="res"></div></div></div></section>`).join("");
  for (const m of Object.keys(MODELS)) tuned[m] = current(m);
  renderForms();
  renderScenario();
  recompute();
}

init().catch((e) => { console.error(e); $("scnb").innerHTML = note("The simulator failed to load: " + esc(e.message)); });
const tick = () => { $("ny").textContent = new Date().toLocaleTimeString("en-GB", { timeZone: "America/New_York", hour12: false }); };
tick();
setInterval(tick, 1000);
