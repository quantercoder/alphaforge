"""The settings the Control page may change, with their safe ranges.

One list serves both sides: scripts/make_pages.py writes it to site/controls.json for the page's form, and
live.load_config calls validate() so a value outside its range (typed on the page or by hand) stops the run
with an error instead of trading. live_money and the broker are deliberately not here: the page can't touch them.
"""
import json

# (section, key path in live.json, label, kind, min, max, step, help)
CONTROLS = [
    # ---- stocks
    ("stocks", "index.enabled", "Index mode (SPY, risk-targeted)", "bool", None, None, None,
     "On: the stock sleeve holds SPY sized to the target volatility. Off: the momentum stock strategy."),
    ("stocks", "index.target_vol", "Target volatility", "pct", 0.05, 0.40, 0.01, "How much the sleeve may swing a year."),
    ("stocks", "index.max_leverage", "Max leverage", "num", 0.0, 2.0, 0.05, "SPY exposure cap as a multiple of the sleeve."),
    ("stocks", "index.trend_filter", "Halve below the 200-day average", "bool", None, None, None, "Cut risk when SPY is in a downtrend."),
    ("stocks", "index.band", "Rebalance band", "pct", 0.02, 0.50, 0.01, "Only trade when the target moves this far (fewer trades)."),
    ("stocks", "index.policy", "Who sizes SPY", "choice:rule|rl", None, None, None,
     "rule: the volatility target (with the trend filter). rl: the reinforcement-learning agent (trend filter ignored)."),
    ("stocks", "index.stop_loss", "Stop-loss (0 = off)", "pct", 0.0, 0.30, 0.01,
     "Hold cash while SPY is this far below its recent high; buys back once it recovers to within this distance."),
    ("stocks", "index.stop_lookback", "Stop-loss: recent high over (days)", "int", 5, 252, 1, "The window for the recent high."),
    ("stocks", "learn.auto", "Learner may change these settings", "bool", None, None, None,
     "Off: the learner only recommends. On: it switches the SPY settings itself when one wins clearly for 20 days in a row."),
    ("stocks", "strategy.target_vol", "Momentum strategy: target volatility", "pct", 0.05, 0.30, 0.01, "Used when index mode is off."),
    ("stocks", "strategy.max_weight", "Momentum strategy: max per stock", "pct", 0.02, 0.30, 0.01, "Used when index mode is off."),
    ("stocks", "max_drawdown_halt", "Drawdown halt", "pct", 0.05, 0.60, 0.01, "Sell everything and stop when the sleeve falls this far from its peak."),
    ("stocks", "max_order_notional", "Max order size ($)", "usd", 1000, 500000, 1000, "Fat-finger limit per order."),
    ("stocks", "min_trade_notional", "Min trade size ($)", "usd", 0, 10000, 50, "Skip smaller trades."),
    ("stocks", "require_approval", "Ask me before each rebalance", "bool", None, None, None,
     "The trade waits until you approve it here."),
    # ---- crypto trend sleeve
    ("crypto", "crypto.enabled", "Crypto trend sleeve on", "bool", None, None, None, "Off: it stops trading (holdings stay)."),
    ("crypto", "crypto.policy", "Who sizes the crypto book", "choice:rule|rl", None, None, None,
     "rule: the trend model as is. rl: the reinforcement-learning agent scales the whole book (0 to 1.5x, never above 1x gross)."),
    ("crypto", "crypto.strategy.target_vol", "Target volatility", "pct", 0.05, 0.60, 0.01, "How much the sleeve may swing a year."),
    ("crypto", "crypto.strategy.max_weight", "Max per coin", "pct", 0.05, 1.00, 0.01, "Largest share of the sleeve in one coin."),
    ("crypto", "crypto.rebalance_days", "Rebalance every (days)", "int", 1, 30, 1, "How often it re-targets."),
    ("crypto", "crypto.max_drawdown_halt", "Drawdown halt", "pct", 0.05, 0.80, 0.01, "Sell everything and stop at this fall from the peak."),
    ("crypto", "crypto.max_order_notional", "Max order size ($)", "usd", 100, 50000, 100, "Fat-finger limit per order."),
    ("crypto", "crypto.require_approval", "Ask me before each rebalance", "bool", None, None, None, "The trade waits until you approve it here."),
    # ---- AI desk
    ("ai", "ai.enabled", "AI desk on", "bool", None, None, None, "Off: no analysis, no trades, no stop checks."),
    ("ai", "ai.analyst", "Analyst", "choice:rules|claude", None, None, None,
     "rules: free trend rules. claude: Claude via the API (needs the ANTHROPIC_API_KEY secret, paid)."),
    ("ai", "ai.stop_loss", "Stop-loss", "pct", 0.01, 0.50, 0.005, "Sell when a coin is this far below its entry."),
    ("ai", "ai.take_profit", "Take-profit", "pct", 0.01, 2.00, 0.005, "Sell when a coin is this far above its entry."),
    ("ai", "ai.max_hold_days", "Max hold (days)", "int", 1, 365, 1, "Sell a position this old."),
    ("ai", "ai.risk_per_trade", "Risk per trade", "pct", 0.001, 0.05, 0.001, "Share of the pot lost if the stop is hit (sets the size)."),
    ("ai", "ai.max_position", "Max per coin", "pct", 0.01, 1.00, 0.01, "Largest share of the pot in one coin."),
    ("ai", "ai.max_exposure", "Max invested", "pct", 0.05, 1.00, 0.01, "The rest stays cash."),
    ("ai", "ai.max_positions", "Max positions", "int", 1, 12, 1, "Coins held at once."),
    ("ai", "ai.min_confidence", "Min confidence", "num", 0.50, 0.95, 0.01, "Weaker ideas are skipped."),
    ("ai", "ai.daily_loss_limit", "Daily loss limit", "pct", 0.005, 0.50, 0.005, "Down this much today: no new buys until tomorrow."),
    ("ai", "ai.max_drawdown_halt", "Drawdown halt", "pct", 0.05, 0.80, 0.01, "Sell everything and stop at this fall from the peak."),
    ("ai", "ai.cooldown_days", "Cooldown after a stop (days)", "int", 0, 30, 1, "No re-entry in that coin for this long."),
    ("ai", "ai.approve_vol", "Ask me if a coin's volatility is above", "pct", 0.20, 5.00, 0.05, "30-day volatility, a year."),
    ("ai", "ai.approve_exposure", "Ask me if invested would exceed", "pct", 0.05, 1.00, 0.01, "Share of the pot in coins after the buy."),
    ("ai", "ai.pending_hours", "Approval expires after (hours)", "int", 1, 168, 1, "Unapproved buys are dropped."),
    ("ai", "ai.analyze_hour_utc", "Daily analysis hour (UTC)", "int", 0, 23, 1, "First hourly run at or after this hour."),
]
# ---- AI stock picks: the same rows under "ai_stocks"
CONTROLS += [("ai_stocks", "ai_stocks" + p[2:], lab.replace("AI desk", "AI stock picks").replace("coin", "stock"),
              k, lo, hi, st, h.replace("coin", "stock"))
             for sec, p, lab, k, lo, hi, st, h in CONTROLS if sec == "ai"]


def _get(cfg, path):
    for k in path.split("."):
        if not isinstance(cfg, dict) or k not in cfg:
            return None
        cfg = cfg[k]
    return cfg


def validate(cfg):
    """List of problems with the Control-page settings in a loaded config (empty when all are fine)."""
    bad = []
    for _, path, label, kind, lo, hi, _, _ in CONTROLS:
        v = _get(cfg, path)
        if v is None:
            continue  # unset: the code default applies
        if kind == "bool":
            ok = isinstance(v, bool)
        elif kind.startswith("choice:"):
            ok = v in kind[7:].split("|")
        else:
            ok = isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi
            ok = ok and (kind != "int" or float(v).is_integer())
        if not ok:
            bad.append(f"{path} = {v!r} ({label}) is outside the allowed {kind} range"
                       + (f" {lo} to {hi}" if lo is not None else ""))
    return bad


def schema():
    return [dict(zip(("section", "path", "label", "kind", "min", "max", "step", "help"), c)) for c in CONTROLS]


if __name__ == "__main__":
    print(json.dumps(schema(), indent=1))
