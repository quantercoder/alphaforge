"""AI desks: an analyst writes the thesis, a fixed risk engine decides, Alpaca paper executes.

Two desks share the analyst and the risk engine, each with its own pot, ledger and state (DESKS):
"ai" trades crypto (live.json "ai"), "ai_stocks" picks US stocks beside the SPY sleeve (live.json "ai_stocks").

    python -m alphaforge.ai_agent              # hourly: stops, take-profits, approvals; analysis once a day
    python -m alphaforge.ai_agent --analyze    # force an analysis now

Every run:  mark the book -> drawdown halt / kill switch -> exits (stop-loss, take-profit, max hold)
            -> approvals and rejections from the operator -> (analysis due) analyst theses -> risk engine
            -> low-risk buys go straight to Alpaca; high-risk buys wait for approval.

The analyst never sizes or places an order: by default it is a free set of trend rules
(rule_analyst); with "analyst": "claude" it is Claude via the API (paid). Either returns a thesis per coin; the risk engine applies the
operator's rules (live.json "ai" block) and is the only thing that can trade. The pot is separate
from the trend-following crypto sleeve: its holdings are the sum of its own fills (client ids
starting "ai-"), and live.navs subtracts them so the two never trade each other's coins.
"""
import argparse
import json
import math
import os
import time
import traceback
import urllib.parse
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

AI_DEFAULTS = {
    "enabled": False,
    "budget": 10_000,
    "since": None,                 # ISO time the pot started: fills after it with an "ai-" id are the pot's
    "universe": ["BTC/USD", "ETH/USD", "SOL/USD", "XRP/USD", "DOGE/USD", "LINK/USD",
                 "AVAX/USD", "LTC/USD", "DOT/USD", "UNI/USD", "AAVE/USD", "BCH/USD"],
    # the operator's controls
    "stop_loss": 0.08,             # sell when a coin falls 8% below its entry
    "take_profit": 0.16,           # sell when it rises 16% above its entry (2:1 reward to risk)
    "max_hold_days": 30,           # sell a position this old whatever the price
    "risk_per_trade": 0.01,        # lose at most 1% of the pot if the stop is hit (sizes the trade)
    "max_position": 0.20,          # one coin at most 20% of the pot
    "max_exposure": 0.60,          # coins at most 60% of the pot; the rest stays cash
    "max_positions": 4,
    "min_confidence": 0.60,        # Claude's confidence below this: no trade
    "daily_loss_limit": 0.03,      # pot down 3% on the UTC day: no new buys until tomorrow
    "max_drawdown_halt": 0.25,     # pot 25% below its peak: sell everything and halt (state/KILL_AI)
    "cooldown_days": 3,            # no re-entry in a coin for 3 days after a stop-loss
    "exit_cooldown_days": 0,       # the same after the analyst's exit ("trend broke"); 0 = may rebuy the next day
    "broker_stops": False,         # stocks only (see AI_STOCK_DEFAULTS); a resting crypto stop blocks the trend sleeve's buys
    "min_order": 25,
    "fee": 0.0025,                 # Alpaca takes crypto fees in coin; the pot's quantity is net of it
    # what makes a buy high-risk (any one sends it to the approval queue)
    "approve_vol": 1.00,           # the coin's 30-day volatility above 100% a year
    "approve_exposure": 0.40,      # the buy would take coins above 40% of the pot
    "pending_hours": 24,           # an unapproved buy expires after a day (the thesis is stale)
    # the analyst: "rules" (free, built in) or "claude" (needs an ANTHROPIC_API_KEY secret; paid per call)
    "analyst": "rules",
    "model": "claude-opus-5-5",
    "effort": "high",
    "analyze_hour_utc": 14,        # one analysis a day, on the first run at or after this hour
}

AI_STOCK_DEFAULTS = {
    **AI_DEFAULTS,
    "universe": ["NVDA", "MSFT", "AAPL", "AMZN", "GOOGL", "META", "AVGO", "TSLA", "JPM", "LLY",
                 "V", "MA", "COST", "NFLX", "AMD", "ORCL", "WMT", "XOM", "UNH", "HD"],
    "fee": 0.0,
    "approve_vol": 0.60,           # stocks swing less than coins: ask above 60% a year
    "analyze_hour_utc": 15,        # after the US open
    "broker_stops": True,          # keep each stop as a resting order at Alpaca too: fills at the open after a gap,
                                   # and if our hourly runs stop
}

# same analyst and risk engine, separate pots: state/<kind>/, state/KILL_<KIND>, site/<kind>.json
DESKS = {
    "ai": {"prefix": "ai-", "label": "AI desk", "bench": "BTC/USD", "defaults": AI_DEFAULTS},
    "ai_stocks": {"prefix": "ais-", "label": "AI stocks", "bench": "SPY", "defaults": AI_STOCK_DEFAULTS},
}

SCHEMA = {
    "type": "object",
    "properties": {
        "market_view": {"type": "string"},
        "coins": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string"},
                "action": {"type": "string", "enum": ["buy", "hold", "exit", "avoid"]},
                "confidence": {"type": "number"},
                "risk_level": {"type": "string", "enum": ["low", "medium", "high"]},
                "thesis": {"type": "string"},
                "reasoning": {"type": "string"},
                "invalidation": {"type": "string"},
                "horizon_days": {"type": "integer"},
            },
            "required": ["symbol", "action", "confidence", "risk_level", "thesis", "reasoning",
                         "invalidation", "horizon_days"],
            "additionalProperties": False,
        }},
    },
    "required": ["market_view", "coins"],
    "additionalProperties": False,
}

SYSTEM = """You are the analyst on a small paper-trading desk (crypto coins or US stocks; "coin" below means either). Each day you get price and volatility \
data for a fixed list of coins and the desk's current book. For every coin, write a short trade thesis and \
pick one action:
- buy: open a new long position (only for coins not held)
- hold: keep a held position
- exit: sell a held position now
- avoid: no position

You do not size trades or place orders. A separate risk engine does that with fixed rules: a stop-loss and \
take-profit on every position, a cap per coin and on total exposure, a daily loss limit and a drawdown halt. \
Shorting is not possible.

Base every claim on the data given; you have no news feed, so do not invent events. Confidence is your \
probability that the trade reaches its take-profit before its stop-loss; most days, most coins deserve \
avoid or hold, and a confidence near 0.5 is honest when the data is mixed. Rate risk_level high for coins \
with extreme volatility, a broken trend or thin evidence. Invalidation is the concrete price or condition \
that would prove the thesis wrong. Keep thesis and reasoning to two or three sentences each."""


def load(lc, kind="ai"):
    return {**DESKS[kind]["defaults"], **(lc.get(kind) or {})}


def market_hours(now):
    # ponytail: 14:30-20:00 UTC on weekdays is inside US hours in winter and summer; holidays aren't skipped
    return now.weekday() < 5 and (14, 30) <= (now.hour, now.minute) < (20, 0)


def _now():
    return datetime.now(timezone.utc)


def _iso(t=None):
    return (t or _now()).isoformat(timespec="seconds")


def _cid(f):
    return f.get("client_id") or ""


# ---------------------------------------------------------------- the pot's ledger

def ledger_from_fills(fills, budget, fee, prefix="ai-"):
    """Quantity per symbol and cash, from one pot's own fills (client ids starting `prefix`). Crypto buys are
    recorded net of the fee Alpaca takes in coin, so a full sell never asks for more than the account holds."""
    qty, cash = {}, float(budget)
    for f in fills:
        if not _cid(f).startswith(prefix) or not f.get("price"):
            continue
        q = float(f["qty"])
        cash -= q * float(f["price"])
        net = q * (1 - fee) if q > 0 and "/" in f["symbol"] else q
        qty[f["symbol"]] = qty.get(f["symbol"], 0.0) + net
    return {s: q for s, q in qty.items() if q > 1e-9}, cash


def ledger(broker, lc, kind="ai"):
    """{"qty": {...}, "cash": x} for one AI pot, or None when it is off or not started."""
    ac = load(lc, kind)
    if not ac["enabled"] or not ac["since"]:
        return None
    qty, cash = ledger_from_fills(broker.fills(ac["since"]), ac["budget"], ac["fee"], DESKS[kind]["prefix"])
    return {"qty": qty, "cash": cash}


def carve_out(pos, ai_qty):
    """Broker positions minus the AI pot's coins (scaling the broker's money fields with the quantity)."""
    out = {}
    for s, p in pos.items():
        q = ai_qty.get(s, 0.0)
        if not q:
            out[s] = p
            continue
        left = p["qty"] - q
        if left <= 0.01 * q:
            continue  # all of it is the pot's (a rest under 1% is fee rounding, not the other sleeve's)
        k = left / p["qty"]
        out[s] = {**p, "qty": left, **{f: p[f] * k for f in ("mv", "cost_basis", "upl", "day_pl") if p.get(f) is not None}}
    return out


# ---------------------------------------------------------------- data

def daily_bars(broker, symbols, days=200):
    """Daily closes and volumes from Alpaca (crypto feed for "X/USD" pairs, IEX for stocks; one kind per call):
    (close DataFrame, volume DataFrame)."""
    crypto = "/" in symbols[0]
    start = (_now() - timedelta(days=days)).strftime("%Y-%m-%d")
    rows, token = {}, None
    while True:
        q = urllib.parse.urlencode({"symbols": ",".join(symbols), "timeframe": "1Day", "start": start, "limit": 10000,
                                    **({} if crypto else {"feed": "iex", "adjustment": "all"}),
                                    **({"page_token": token} if token else {})})
        r = broker._req("GET", f"{broker.DATA}{'/v1beta3/crypto/us/bars' if crypto else '/v2/stocks/bars'}?{q}")
        for s, bars in (r.get("bars") or {}).items():
            for b in bars:
                rows.setdefault(s, {})[b["t"][:10]] = (b["c"], b["v"])
        token = r.get("next_page_token")
        if not token:
            break
    close = pd.DataFrame({s: {d: v[0] for d, v in x.items()} for s, x in rows.items()}).sort_index()
    vol = pd.DataFrame({s: {d: v[1] for d, v in x.items()} for s, x in rows.items()}).sort_index()
    close.index = vol.index = pd.to_datetime(close.index)
    return close, vol


def latest_prices(broker, symbols):
    crypto = "/" in symbols[0]
    q = urllib.parse.urlencode({"symbols": ",".join(symbols), **({} if crypto else {"feed": "iex"})})
    r = broker._req("GET", f"{broker.DATA}{'/v1beta3/crypto/us/latest/trades' if crypto else '/v2/stocks/trades/latest'}?{q}")
    return {s: float(t["p"]) for s, t in (r.get("trades") or {}).items()}


def _rsi(c, n=14):
    d = c.diff()
    up, dn = d.clip(lower=0).ewm(alpha=1 / n).mean(), (-d.clip(upper=0)).ewm(alpha=1 / n).mean()
    return 100 - 100 / (1 + up / dn)


def features(close, volume, last):
    """One row per coin: returns, volatility, trend and range, as the analyst sees them."""
    out = {}
    for s in close:
        c = close[s].dropna()
        if len(c) < 60:
            continue
        p = last.get(s, float(c.iloc[-1]))
        r = c.pct_change()
        v = volume[s].dropna()
        out[s] = {
            "price": p,
            "ret_1d": p / c.iloc[-2] - 1, "ret_7d": p / c.iloc[-8] - 1, "ret_30d": p / c.iloc[-31] - 1,
            "ret_90d": p / c.iloc[-91] - 1 if len(c) > 91 else None,
            "vol_30d": float(r.iloc[-30:].std() * math.sqrt(365 if "/" in s else 252)),
            "vs_ma20": p / c.iloc[-20:].mean() - 1, "vs_ma50": p / c.iloc[-50:].mean() - 1,
            "rsi14": float(_rsi(c).iloc[-1]),
            "from_90d_high": p / c.iloc[-90:].max() - 1, "from_90d_low": p / c.iloc[-90:].min() - 1,
            "volume_7d_vs_30d": float(v.iloc[-7:].mean() / v.iloc[-30:].mean()) if len(v) >= 30 and v.iloc[-30:].mean() else None,
        }
    return out


# ---------------------------------------------------------------- Claude

def _fmt_table(feats):
    cols = ["price", "ret_1d", "ret_7d", "ret_30d", "ret_90d", "vol_30d", "vs_ma20", "vs_ma50", "rsi14",
            "from_90d_high", "from_90d_low", "volume_7d_vs_30d"]
    pctc = {"ret_1d", "ret_7d", "ret_30d", "ret_90d", "vol_30d", "vs_ma20", "vs_ma50", "from_90d_high", "from_90d_low"}
    lines = ["symbol," + ",".join(cols)]
    for s, f in feats.items():
        vals = []
        for k in cols:
            x = f.get(k)
            vals.append("" if x is None else f"{x:+.1%}" if k in pctc else f"{x:.4g}")
        lines.append(s + "," + ",".join(vals))
    return "\n".join(lines)


def ask_claude(ac, feats, book_view, client=None):
    """Claude's theses as a dict (the SCHEMA), plus usage. Raises on API errors; returns None on a refusal."""
    if client is None:
        import anthropic  # only needed for the paid Claude analyst
        client = anthropic.Anthropic()
    user = (f"Date (UTC): {_iso()}\n\nBook:\n{json.dumps(book_view, indent=1)}\n\n"
            f"Rules the risk engine will apply: stop-loss {ac['stop_loss']:.0%} below entry, take-profit "
            f"{ac['take_profit']:.0%} above, max hold {ac['max_hold_days']} days, minimum confidence "
            f"{ac['min_confidence']:.2f} to buy.\n\nFrom Alpaca daily bars (last 120 days) and the latest trade:\n"
            f"{_fmt_table(feats)}\n\nWrite one entry per coin in the table.")
    r = client.beta.messages.create(
        model=ac["model"], max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        output_config={"effort": ac["effort"], "format": {"type": "json_schema", "schema": SCHEMA}},
        system=[{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user}],
    )
    usage = {"model": r.model, "input": r.usage.input_tokens, "output": r.usage.output_tokens}
    if r.stop_reason == "refusal":
        return None, usage
    text = next(b.text for b in r.content if b.type == "text")
    return json.loads(text), usage


# ---------------------------------------------------------------- the free analyst

def rule_analyst(feats, held):
    """Theses from fixed trend rules, in the same shape Claude returns. No API, no cost.

    buy   above both the 20- and 50-day averages, up over 30 days, RSI under 70 (not chasing a spike)
    exit  a held coin below its 20-day average and down over the week (the trend broke)
    Confidence starts at 0.60 and adds 0.05 for each extra confirmation (up over 7 and 90 days, rising volume)."""
    coins, ups = [], 0
    for s, f in feats.items():
        name = s.split("/")[0]
        p, m20, m50 = f["price"], f["vs_ma20"], f["vs_ma50"]
        ma50 = p / (1 + m50)
        up = m20 > 0 and m50 > 0 and f["ret_30d"] > 0
        ups += up
        extra = sum([f["ret_7d"] > 0, (f["ret_90d"] or 0) > 0, (f["volume_7d_vs_30d"] or 0) > 1])
        conf = round(0.60 + 0.05 * extra, 2)
        if f["vol_30d"] > 0.9 or f["rsi14"] > 75 or f["from_90d_low"] > 1.0:
            risk = "high"
        else:
            risk = "medium" if f["vol_30d"] > 0.6 else "low"
        trend = (f"{name} is {m20:+.1%} vs its 20-day and {m50:+.1%} vs its 50-day average, "
                 f"{f['ret_30d']:+.1%} over 30 days, RSI {f['rsi14']:.0f}.")
        if s in held:
            broke = m20 < 0 and f["ret_7d"] < 0
            action = "exit" if broke else "hold"
            thesis = trend + (" The trend has broken: below the 20-day average and down on the week." if broke
                              else " The trend that justified the position is intact enough to hold.")
        elif up and f["rsi14"] < 70:
            action = "buy"
            thesis = trend + " Price trend is up on every horizon checked, without an overbought reading."
        elif up:
            action, conf = "avoid", 0.5
            thesis = trend + f" Trend is up but RSI {f['rsi14']:.0f} is overbought; waiting for a pullback."
        else:
            action, conf = "avoid", 0.5
            thesis = trend + " No uptrend: at least one of the 20-day, 50-day or 30-day checks is negative."
        coins.append({"symbol": s, "action": action, "confidence": conf, "risk_level": risk, "thesis": thesis,
                      "reasoning": f"30-day volatility {f['vol_30d']:.0%} a year; {f['from_90d_high']:+.0%} from the "
                                   f"90-day high, {f['from_90d_low']:+.0%} from the low; 7-day volume "
                                   f"{(f['volume_7d_vs_30d'] or 0):.2f}x the 30-day average.",
                      "invalidation": f"a close below the 50-day average ({ma50:.4g})", "horizon_days": 30})
    view = f"{ups} of {len(feats)} are in an uptrend (above their 20- and 50-day averages and up over 30 days)."
    return {"market_view": view, "coins": coins}


# ---------------------------------------------------------------- risk engine

def size_buy(ac, nav, cash, exposure, confidence):
    """Dollar size of a new position: the stop-loss risk budget scaled by confidence, capped per coin,
    by the exposure limit and by cash."""
    risk_size = nav * ac["risk_per_trade"] / ac["stop_loss"] * confidence
    room = max(0.0, ac["max_exposure"] * nav - exposure)
    return max(0.0, min(risk_size, ac["max_position"] * nav, room, cash * 0.99))


def check_buy(ac, s, idea, st):
    """Risk engine verdict for one buy idea: ("auto" | "approve" | "reject", notional, reasons).
    st: nav, cash, exposure, held (set), n_held, vol (dict), cooldown (dict), buys_blocked (str|None)."""
    conf = min(max(float(idea.get("confidence", 0)), 0.0), 1.0)
    if st["buys_blocked"]:
        return "reject", 0.0, [st["buys_blocked"]]
    if s in st["held"]:
        return "reject", 0.0, ["already held"]
    if s not in ac["universe"]:
        return "reject", 0.0, ["not in the desk's universe"]
    if conf < ac["min_confidence"]:
        return "reject", 0.0, [f"confidence {conf:.2f} below {ac['min_confidence']:.2f}"]
    if st["n_held"] >= ac["max_positions"]:
        return "reject", 0.0, [f"already {st['n_held']} positions (max {ac['max_positions']})"]
    cd = st["cooldown"].get(s)
    if cd and cd > _iso()[:10]:
        return "reject", 0.0, [f"cooling down after a sale until {cd}"]
    notional = size_buy(ac, st["nav"], st["cash"], st["exposure"], conf)
    if notional < ac["min_order"]:
        return "reject", 0.0, ["no room: exposure limit or cash"]
    flags = []
    if idea.get("risk_level") == "high":
        flags.append("the analyst rates it high risk")
    v = st["vol"].get(s)
    if v is not None and v > ac["approve_vol"]:
        flags.append(f"30-day volatility {v:.0%} above {ac['approve_vol']:.0%}")
    if (st["exposure"] + notional) / st["nav"] > ac["approve_exposure"]:
        flags.append(f"exposure would reach {(st['exposure'] + notional) / st['nav']:.0%} (approval above {ac['approve_exposure']:.0%})")
    return ("approve" if flags else "auto"), round(notional, 2), flags


def exit_reason(ac, pos, px, now):
    """Why a held position must be sold now, or None."""
    if px <= pos["stop"]:
        return "stop-loss"
    if px >= pos["target"]:
        return "take-profit"
    if (now - datetime.fromisoformat(pos["opened"])).days >= ac["max_hold_days"]:
        return "max hold"
    return None


# ---------------------------------------------------------------- one run

class Desk:
    def __init__(self, lc, broker, state_dir="state", site_dir="site", kind="ai"):
        self.lc, self.broker, self.kind, self.ac = lc, broker, kind, load(lc, kind)
        self.crypto = kind == "ai"
        self.dir = os.path.join(state_dir, kind)
        self.kill_file = os.path.join(state_dir, f"KILL_{kind.upper()}")
        self.site = site_dir
        os.makedirs(self.dir, exist_ok=True)
        p = os.path.join(self.dir, "book.json")
        self.book = json.load(open(p)) if os.path.exists(p) else {}
        for k, v in {"positions": {}, "pending": [], "cooldown": {}, "costs": {"usd": 0.0, "calls": 0}}.items():
            self.book.setdefault(k, v)
        self.log = []      # decisions this run
        self.alerts = []

    # -- bookkeeping
    def _write(self, name, rows):
        with open(os.path.join(self.dir, name), "a") as f:
            for r in rows:
                f.write(json.dumps(r, default=float) + "\n")

    def decide(self, symbol, action, status, reason, **kw):
        self.log.append({"time": _iso(), "symbol": symbol, "action": action, "status": status, "reason": reason, **kw})

    def state(self, px):
        L = ledger(self.broker, self.lc, self.kind) or {"qty": {}, "cash": self.ac["budget"]}
        exposure = sum(q * px.get(s, 0.0) for s, q in L["qty"].items())
        return L, exposure, L["cash"] + exposure

    def order(self, symbol, qty, price, tag):
        d = _iso()[:10]
        cid = f"{DESKS[self.kind]['prefix']}{d}-{symbol.replace('/', '')}-{tag}"
        f = self.broker.submit(symbol, qty, price, client_id=cid)
        if f and f["status"] in ("error", "rejected"):
            self.alerts.append(f"ai: {symbol} {qty:+g} {f['status']}: {f.get('error', '')}")
        return f

    def open_buys(self):
        """Symbols with an open buy order from this desk at the broker."""
        if not hasattr(self.broker, "orders"):
            return set()
        live = ("new", "accepted", "pending_new", "partially_filled", "accepted_for_bidding", "held")
        try:
            return {o["symbol"] for o in self.broker.orders(limit=50) if o["status"] in live and o["qty"] > 0
                    and (o.get("client_id") or "").startswith(DESKS[self.kind]["prefix"])}
        except Exception:
            return set()

    def await_fills(self, tries=15):
        """Give this run's market buys a few seconds to fill: the ledger counts closed orders only, so a buy still
        open when sync_stops runs would go without its stop until the next hourly run."""
        if not hasattr(self.broker, "submit_stop") or not self.ac.get("broker_stops", True):
            return
        for _ in range(tries):
            waiting = self.open_buys()
            if not waiting:
                return
            time.sleep(1)
        self.alerts.append(f"{self.kind}: buy not filled yet, no stop until the next run: {', '.join(sorted(waiting))}")

    def stops(self):
        """This desk's resting stop orders at the broker, by symbol ({} when the broker has none)."""
        if not hasattr(self.broker, "submit_stop") or not self.ac.get("broker_stops", True):
            return {}
        pre = DESKS[self.kind]["prefix"]
        return {o["symbol"]: o for o in self.broker.open_orders()
                if (o.get("client_id") or "").startswith(pre) and (o.get("client_id") or "").endswith("-st")}

    def sync_stops(self, L, px):
        """One resting stop per position at its stop price, for the pot's quantity; stale ones replaced or removed.
        Runs hourly, so the broker holds the stop between runs, through gaps, and if GitHub is down. The order is a
        trailing stop (see AlpacaBroker.submit_stop) whose stop rises with the price, so each run puts it back on
        the desk's fixed stop when it has drifted more than 0.5% above (between runs it can only be tighter)."""
        if not hasattr(self.broker, "submit_stop") or not self.ac.get("broker_stops", True):
            return
        try:
            open_ = self.stops()
        except Exception as e:  # noqa: BLE001 - exits still run hourly; say so
            self.alerts.append(f"{self.kind}: could not read stop orders: {e}"[:300])
            return
        held = self.broker.positions()
        for s, pos in self.book["positions"].items():
            q = min(L["qty"].get(s, 0.0), held.get(s, {}).get("qty", 0.0))
            q = math.trunc(q * 1e9) / 1e9 if self.crypto else math.floor(q + 1e-9)
            o = open_.pop(s, None)
            if o and abs(abs(o["qty"]) - q) < 1e-9 and o.get("stop") and abs(o["stop"] / pos["stop"] - 1) < 5e-3:
                continue  # already right
            if o:
                self.broker.cancel(o["id"])
            if q > 0 and px.get(s, 0) > pos["stop"]:  # at or below the stop, the hourly exit sells it
                cid = f"{DESKS[self.kind]['prefix']}{_now():%Y-%m-%d-%H%M}-{s.replace('/', '')}-st"
                f = self.broker.submit_stop(s, q, pos["stop"], cid, px[s])
                if f["status"] in ("error", "rejected"):
                    self.alerts.append(f"{self.kind}: stop order for {s} failed: {f.get('error', '')}"[:300])
                else:
                    pos["stop_order"] = f.get("id")
        for o in open_.values():  # a stop for a position the desk no longer holds
            self.broker.cancel(o["id"])

    def sell_all(self, s, qty, px, tag, why):
        o = self.stops().get(s)
        if o:  # the resting stop holds the shares: release them first
            self.broker.cancel(o["id"])
        held = self.broker.positions().get(s, {}).get("qty", 0.0)
        q = math.trunc(min(qty, held) * 1e9) / 1e9  # never more than the account holds
        f = self.order(s, -q, px, tag) if q > 0 else None
        ok = f is not None and f["status"] not in ("error", "rejected")
        pos = self.book["positions"].get(s, {})
        pnl = px / pos["entry"] - 1 if pos.get("entry") else None
        self.decide(s, "sell", "executed" if ok else "failed", why, price=px, pnl=pnl)
        if ok:
            self.book["positions"].pop(s, None)
            days = {"sl": self.ac["cooldown_days"], "cx": self.ac["exit_cooldown_days"]}.get(tag, 0)
            if days:
                self.book["cooldown"][s] = (_now() + timedelta(days=days)).date().isoformat()
        return ok

    def buy(self, s, notional, px, idea, approved_by=None):
        q = math.trunc(notional / px * 1e6) / 1e6 if self.crypto else math.floor(notional / px)  # whole shares
        if q <= 0:
            self.decide(s, "buy", "rejected", f"${notional:,.0f} buys less than one share at {px:,.2f}", price=px)
            return False
        f = self.order(s, q, px, "buy")
        ok = f is not None and f["status"] not in ("error", "rejected")
        if ok:
            self.book["positions"][s] = {
                "entry": px, "opened": _iso(), "stop": px * (1 - self.ac["stop_loss"]),
                "target": px * (1 + self.ac["take_profit"]), "notional": notional,
                "confidence": idea.get("confidence"), "thesis": idea.get("thesis"),
                "invalidation": idea.get("invalidation"), "approved_by": approved_by}
        self.decide(s, "buy", "executed" if ok else "failed",
                    f"approved by {approved_by}" if approved_by else "risk engine: within limits",
                    price=px, notional=notional, confidence=idea.get("confidence"))
        return ok

    # -- the run
    def run(self, analyze=False, client=None):
        ac, now = self.ac, _now()
        if not ac["since"]:
            raise RuntimeError('ai.since is not set in live.json (the time the pot starts, e.g. "2026-12-02T00:00:00+00:00")')
        uni = ac["universe"]
        px = latest_prices(self.broker, uni)
        L, exposure, nav = self.state(px)

        # adopt coins the ledger holds but the book doesn't know (e.g. a run died after the order)
        for s, q in L["qty"].items():
            if s not in self.book["positions"] and s in px:
                self.book["positions"][s] = {"entry": px[s], "opened": _iso(), "stop": px[s] * (1 - ac["stop_loss"]),
                                             "target": px[s] * (1 + ac["take_profit"]), "thesis": "adopted from the ledger"}
        waiting = self.open_buys()  # bought but not filled yet (a stock order placed while the market is closed)
        for s in [s for s in self.book["positions"] if s not in L["qty"] and s not in waiting]:
            pos = self.book["positions"].pop(s)  # sold outside this run: by the broker's stop, or by hand
            hit = [f for f in self.broker.fills(pos["opened"]) if f["symbol"] == s and _cid(f).endswith("-st")]
            if hit:
                p = float(hit[-1]["price"])
                self.decide(s, "sell", "executed", "stop-loss (resting order at the broker)", price=p,
                            pnl=p / pos["entry"] - 1 if pos.get("entry") else None)
                self.book["cooldown"][s] = (now + timedelta(days=ac["cooldown_days"])).date().isoformat()

        hw = self.book["high_water"] = max(self.book.get("high_water") or nav, nav)
        day = now.date().isoformat()
        if (self.book.get("day") or {}).get("date") != day:
            self.book["day"] = {"date": day, "nav_open": nav}
        dd = nav / hw - 1
        killed = os.environ.get("ALPHAFORGE_KILL") in ("1", self.kind)
        closed = not self.crypto and not market_hours(now)  # stocks: exits and analysis wait for the market
        if dd < -ac["max_drawdown_halt"] and not os.path.exists(self.kill_file):
            with open(self.kill_file, "w") as f:
                f.write(f"{day}: AI pot drawdown {dd:.2%} breached {-ac['max_drawdown_halt']:.0%}. Delete this file to resume.\n")
            self.alerts.append(f"ai: drawdown halt at {dd:.2%}")
        halted = killed or os.path.exists(self.kill_file)

        # exits first: halt -> everything; otherwise stop / target / max hold
        for s, pos in list(self.book["positions"].items()):
            q, p = L["qty"].get(s, 0.0), px.get(s)
            if not q or p is None or closed:
                continue
            why = "halt: flatten the pot" if halted else exit_reason(ac, pos, p, now)
            if why:
                self.sell_all(s, q, p, {"stop-loss": "sl", "take-profit": "tp", "max hold": "mh"}.get(why, "kl"), why)
        if halted:
            for p in self.book["pending"]:
                self.decide(p["symbol"], "buy", "cancelled", "pot halted", id=p["id"])
            self.book["pending"] = []

        L, exposure, nav = self.state(px)
        day_ret = nav / self.book["day"]["nav_open"] - 1
        blocked = ("pot halted" if halted else
                   f"daily loss limit: pot {day_ret:+.1%} today" if day_ret < -ac["daily_loss_limit"] else None)

        # operator approvals / rejections of queued buys
        appr = {x.strip() for x in (os.environ.get("ALPHAFORGE_AI_APPROVE") or "").split(",") if x.strip()}
        rej = {x.strip() for x in (os.environ.get("ALPHAFORGE_AI_REJECT") or "").split(",") if x.strip()}
        actor = os.environ.get("GITHUB_ACTOR", "operator")
        vol = self.book.get("vol", {})
        keep = []
        for p in self.book["pending"]:
            age = (now - datetime.fromisoformat(p["created"])).total_seconds() / 3600
            if p["id"] in rej or "all" in rej:
                self.decide(p["symbol"], "buy", "rejected", f"rejected by {actor}", id=p["id"])
            elif p["id"] in appr or "all" in appr:
                st = {"nav": nav, "cash": L["cash"], "exposure": exposure, "held": set(L["qty"]), "n_held": len(L["qty"]),
                      "vol": {}, "cooldown": self.book["cooldown"], "buys_blocked": blocked}
                verdict, notional, why = check_buy(ac, p["symbol"], p["idea"], st)  # re-checked at today's numbers
                if verdict == "reject" or p["symbol"] not in px:
                    self.decide(p["symbol"], "buy", "rejected", "approved, but the risk engine now refuses: " + "; ".join(why), id=p["id"])
                elif self.buy(p["symbol"], notional, px[p["symbol"]], p["idea"], approved_by=actor):
                    L, exposure, nav = self.state(px)
            elif age > ac["pending_hours"]:
                self.decide(p["symbol"], "buy", "expired", f"not approved within {ac['pending_hours']}h", id=p["id"])
            else:
                keep.append(p)
        self.book["pending"] = keep

        # Claude, once a day (or on demand)
        last = self.book.get("last_analysis")
        due = analyze or ((last or "")[:10] != day and now.hour >= ac["analyze_hour_utc"])
        if due and closed:
            self.book["note"] = "market closed: the stock analysis runs in US market hours"
        elif due and not halted:
            if ac["analyst"] == "claude" and not os.environ.get("ANTHROPIC_API_KEY") and client is None:
                self.book["note"] = "Claude analysis skipped: the ANTHROPIC_API_KEY secret is not set"
            else:
                self.analyze(px, L, nav, exposure, blocked, client)
        if not closed:
            self.await_fills()
        L, exposure, nav = self.state(px)
        self.sync_stops(L, px)
        self.book.update({"nav": nav, "exposure": exposure, "drawdown": dd, "halted": halted, "last_run": _iso()})
        self.save()
        return self.log, self.alerts

    def analyze(self, px, L, nav, exposure, blocked, client=None):
        ac = self.ac
        close, volume = daily_bars(self.broker, ac["universe"])
        feats = features(close, volume, px)
        self.book["vol"] = {s: f["vol_30d"] for s, f in feats.items()}
        view = {"pot_value": round(nav, 2), "cash": round(L["cash"], 2), "invested": round(exposure, 2),
                "positions": {s: {"entry": p["entry"], "now": px.get(s), "pnl": px.get(s, p["entry"]) / p["entry"] - 1,
                                  "stop": p["stop"], "target": p["target"], "opened": p["opened"][:10],
                                  "thesis": p.get("thesis")} for s, p in self.book["positions"].items()}}
        if ac["analyst"] != "claude":
            out = rule_analyst(feats, set(self.book["positions"]))
        else:
            try:
                out, usage = ask_claude(ac, feats, view, client)
            except Exception as e:  # API down or bad output: no new trades today, exits still run hourly
                self.alerts.append(f"ai: Claude analysis failed: {type(e).__name__}: {str(e)[:200]}")
                return
            cost = usage["input"] * 4e-6 + usage["output"] * 20e-6  # Opus 5.5 list price; ponytail: ignores cache discounts
            self.book["costs"] = {"usd": round(self.book["costs"]["usd"] + cost, 4), "calls": self.book["costs"]["calls"] + 1}
            self.book["usage"] = usage
        self.book["last_analysis"] = _iso()
        if out is None:
            self.book["note"] = "Claude declined the analysis (refusal); no new trades today"
            return
        self.book["note"] = None
        aid = _iso()
        st = {"nav": nav, "cash": L["cash"], "exposure": exposure, "held": set(L["qty"]), "n_held": len(L["qty"]),
              "vol": self.book["vol"], "cooldown": self.book["cooldown"], "buys_blocked": blocked}
        rows = []
        for idea in out["coins"]:
            s = idea["symbol"].upper()
            s = s if "/" in s or not self.crypto else f"{s}/USD"
            verdict, notional, why = "info", 0.0, []
            if idea["action"] == "exit" and s in self.book["positions"]:
                verdict = "executed" if self.sell_all(s, L["qty"].get(s, 0.0), px[s], "cx",
                                                     "Claude: exit" if ac["analyst"] == "claude" else "trend broke (rules)") else "failed"
            elif idea["action"] == "buy":
                v, notional, why = check_buy(ac, s, idea, st)
                if v == "auto" and s in px and self.buy(s, notional, px[s], idea):
                    verdict = "executed"
                    st["cash"] -= notional
                    st["exposure"] += notional
                    st["held"].add(s)
                    st["n_held"] += 1
                elif v == "approve":
                    pid = f"{s.split('/')[0]}-{aid[:10]}"
                    self.book["pending"] = [p for p in self.book["pending"] if p["symbol"] != s] + [
                        {"id": pid, "symbol": s, "notional": notional, "flags": why, "idea": idea, "created": aid}]
                    self.decide(s, "buy", "awaiting approval", "; ".join(why), id=pid, notional=notional,
                                confidence=idea["confidence"])
                    self.alerts.append(f"ai: {s} buy ${notional:,.0f} waits for approval (id {pid}): {'; '.join(why)}")
                    verdict = "awaiting approval"
                else:
                    verdict = "rejected" if v == "reject" else "failed"
                    if v == "reject":
                        self.decide(s, "buy", "rejected", "; ".join(why), confidence=idea["confidence"])
            rows.append({"time": aid, **idea, "symbol": s, "verdict": verdict, "risk_notes": why, "notional": notional})
        self._write("theses.jsonl", rows)
        self.book["market_view"] = out["market_view"]

    def save(self):
        with open(os.path.join(self.dir, "book.json"), "w") as f:
            json.dump(self.book, f, indent=1, default=float)
        self._write("decisions.jsonl", self.log)
        d = _iso()[:10]
        nav_path = os.path.join(self.dir, "nav.csv")
        curve = pd.read_csv(nav_path, index_col=0) if os.path.exists(nav_path) else pd.DataFrame(columns=["nav"])
        curve.loc[d, "nav"] = round(self.book["nav"], 2)
        curve.sort_index().to_csv(nav_path, index_label="date")


# ---------------------------------------------------------------- dashboard data

def _tail(path, n):
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [json.loads(x) for x in f.readlines()[-n:] if x.strip()]


def site_data(desk, px=None, bench=None):
    """site/<kind>.json: the book, open positions with stops and targets, theses, decisions and the NAV curve."""
    ac, b = desk.ac, desk.book
    px = px or {}
    pos = []
    for s, p in b["positions"].items():
        last = px.get(s)
        pos.append({"symbol": s, **{k: p.get(k) for k in ("entry", "stop", "target", "opened", "confidence", "thesis",
                                                            "invalidation", "approved_by", "notional")},
                    "last": last, "pnl": last / p["entry"] - 1 if last else None,
                    "to_stop": p["stop"] / last - 1 if last else None, "to_target": p["target"] / last - 1 if last else None})
    nav_path = os.path.join(desk.dir, "nav.csv")
    curve = pd.read_csv(nav_path) if os.path.exists(nav_path) else pd.DataFrame(columns=["date", "nav"])
    theses = _tail(os.path.join(desk.dir, "theses.jsonl"), 200)
    latest = theses[-1]["time"] if theses else None
    decisions = _tail(os.path.join(desk.dir, "decisions.jsonl"), 100)[::-1]
    closed = [d for d in _tail(os.path.join(desk.dir, "decisions.jsonl"), 5000)
              if d["action"] == "sell" and d["status"] == "executed" and d.get("pnl") is not None]
    rules = {k: ac[k] for k in ("budget", "stop_loss", "take_profit", "max_hold_days", "risk_per_trade", "max_position",
                                "max_exposure", "max_positions", "min_confidence", "daily_loss_limit",
                                "max_drawdown_halt", "cooldown_days", "approve_vol", "approve_exposure", "pending_hours")}
    return {
        "asof": _iso(), "kind": desk.kind, "label": DESKS[desk.kind]["label"], "since": ac["since"], "model": ac["model"] if ac["analyst"] == "claude" else "rule analyst (free)", "rules": rules, "universe": ac["universe"],
        "nav": b.get("nav"), "exposure": b.get("exposure"), "drawdown": b.get("drawdown"), "halted": b.get("halted"),
        "high_water": b.get("high_water"), "day": b.get("day"), "note": b.get("note"),
        "market_view": b.get("market_view"), "last_analysis": b.get("last_analysis"), "costs": b.get("costs"),
        "positions": pos, "pending": [{k: p[k] for k in ("id", "symbol", "notional", "flags", "created")} |
                                      {"thesis": p["idea"]["thesis"], "confidence": p["idea"]["confidence"],
                                       "risk_level": p["idea"]["risk_level"]} for p in b["pending"]],
        "theses": [t for t in theses if t["time"] == latest], "decisions": decisions,
        "closed": {"n": len(closed), "wins": sum(d["pnl"] > 0 for d in closed),
                   "avg": float(np.mean([d["pnl"] for d in closed])) if closed else None},
        "curve": curve.to_dict("records"), "bench": bench, "bench_name": DESKS[desk.kind]["bench"],
    }


def owner(cid):
    cid = cid or ""
    return ("AI desk" if cid.startswith("ai-") else "AI stocks" if cid.startswith("ais-") else "Manual" if cid.startswith("man-") else
            "Stocks" if cid.startswith("af-equ") else
            "Crypto trend" if cid.startswith("af-cry") else "by hand")


def alpaca_view(broker, lc):
    """The real Alpaca paper account as the broker reports it: totals, every position (stocks and crypto)
    with the part of the system it belongs to, and the latest orders."""
    from . import manual
    acct = broker.account()
    ai = (ledger(broker, lc) or {"qty": {}})["qty"]
    ais = (ledger(broker, lc, "ai_stocks") or {"qty": {}})["qty"]
    man, _ = manual.holdings(broker)
    pos = []
    for s, p in sorted(broker.positions().items(), key=lambda kv: -(kv[1].get("mv") or 0)):
        parts = {"Manual": man.get(s, 0.0), "AI desk": ai.get(s, 0.0), "AI stocks": ais.get(s, 0.0)}
        rest = p["qty"] - sum(parts.values())
        parts = {k: v for k, v in parts.items() if v > 0}
        if rest > 0.01 * p["qty"]:
            parts = {("Stocks" if p["cls"] == "us_equity" else "Crypto trend"): rest, **parts}
        who = " + ".join(k if len(parts) == 1 else f"{k} {v / p['qty']:.0%}" for k, v in parts.items()) or "?"
        pos.append({"symbol": s, "cls": p["cls"], "qty": p["qty"], "avg": p["avg_cost"], "last": p.get("last"),
                    "mv": p.get("mv"), "upl": p.get("upl"), "upl_pct": p.get("upl_pct"), "day_pl": p.get("day_pl"),
                    "owner": who})
    orders = [{**{k: o[k] for k in ("time", "symbol", "qty", "filled", "price", "status")}, "owner": owner(o.get("client_id"))}
              for o in broker.orders(limit=20)]
    return {"asof": _iso(), **acct, "positions": pos, "orders": orders}


def parts(broker, lc, state_dir, desk_navs):
    """The account split by the part of the system that owns it; the values add up to the account equity."""
    from .live import navs
    p = os.path.join(state_dir, "meta.json")
    meta = json.load(open(p)) if os.path.exists(p) else {}
    nv = navs(broker, lc, meta, pd.Series(dtype=float))
    rows = [("Stocks (SPY sleeve)", nv["equity"], "index.html"),
            ("Crypto trend", nv.get("crypto", nv["crypto_mv"]), "crypto.html"),
            ("AI desk (crypto)", desk_navs.get("ai"), "ai.html"),
            ("AI stocks", desk_navs.get("ai_stocks"), "ai.html?desk=stocks"),
            ("Manual", nv["manual"], "control.html")]
    return [{"name": n, "value": v, "page": u} for n, v, u in rows if v]


def bench_curve(broker, ac, sym):
    """Buy and hold of the benchmark from the pot's start, scaled to the budget."""
    close, _ = daily_bars(broker, [sym], days=max(10, (_now() - datetime.fromisoformat(ac["since"])).days + 3))
    c = close[sym]
    c = c[c.index >= pd.Timestamp(ac["since"][:10])]
    out = [{"date": str(d.date()), "nav": round(ac["budget"] * v / c.iloc[0], 2)} for d, v in c.items()]
    last = latest_prices(broker, [sym]).get(sym)
    if last and out:
        out.append({"date": _iso()[:10], "nav": round(ac["budget"] * last / c.iloc[0], 2)})
    return out


def main():
    ap = argparse.ArgumentParser(description="AlphaForge AI desks (crypto and stock picks)")
    ap.add_argument("--config", default="live.json")
    ap.add_argument("--state", default="state")
    ap.add_argument("--site", default="site")
    ap.add_argument("--alerts", default="alerts.txt")
    ap.add_argument("--analyze", action="store_true", help="run the analysis now")
    a = ap.parse_args()
    from .live import load_config, make_broker
    lc = load_config(a.config)
    broker, alerts, out = None, [], {}
    for kind in DESKS:
        if not load(lc, kind)["enabled"]:
            print(f"{kind}: disabled in live.json")
            continue
        broker = broker or make_broker(lc, a.state)
        try:  # one desk failing must not stop the other
            desk = Desk(lc, broker, a.state, a.site, kind)
            log, al = desk.run(analyze=a.analyze)
            alerts += al
            for x in log:
                print("  ", kind, x)
            try:
                bench = bench_curve(broker, desk.ac, DESKS[kind]["bench"])
            except Exception as e:
                print(f"{kind}: benchmark unavailable:", e)
                bench = None
            out[kind] = site_data(desk, latest_prices(broker, desk.ac["universe"]), bench)
            print(kind, json.dumps({k: desk.book.get(k) for k in ("nav", "exposure", "drawdown", "halted", "note")}, default=float))
        except Exception as e:
            traceback.print_exc()
            alerts.append(f"{kind}: run failed: {type(e).__name__}: {str(e)[:200]}")
    if broker:
        try:
            acct = alpaca_view(broker, lc)
            acct["parts"] = parts(broker, lc, a.state, {k: d["nav"] for k, d in out.items()})
        except Exception as e:
            print("alpaca account view unavailable:", e)
            acct = None
        for kind, data in out.items():
            with open(os.path.join(a.site, f"{kind}.json"), "w") as f:
                json.dump({**data, "alpaca": acct}, f, default=float, separators=(",", ":"))
    if alerts:
        with open(a.alerts, "a") as f:
            f.write("\n".join(alerts) + "\n")
        print("ALERTS:\n" + "\n".join(alerts))


if __name__ == "__main__":
    main()
