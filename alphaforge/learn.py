"""The learner: after every trading day it scores a fixed menu of SPY-model settings on what SPY actually did,
and names the one that has worked best lately.

    python -m alphaforge.learn

This is online model selection, a full-information bandit (the simplest kind of reinforcement learning): every
setting's result follows from the same prices, so it learns about all of them without trading any. Recent days
count more (the weight halves every HALF_LIFE days), so it adapts when the market changes character.

Writes state/learn.json. With "learn": {"auto": true} in live.json it also switches the live SPY settings to the
leader, but only after the leader has beaten the live settings by MARGIN for PATIENCE trading days in a row (one
lucky week can't flip it), and only to settings on the menu, all inside the Control page's safe ranges.
"""
import argparse
import itertools
import json
import os

import numpy as np
import pandas as pd

from . import test8
from .data import download, risk_free
from .live import index_weights, load_config

HALF_LIFE = 126   # trading days, about six months
MARGIN = 0.3      # discounted Sharpe the leader must win by
PATIENCE = 20     # trading days in a row
KEYS = ("target_vol", "trend_filter", "stop_loss")
MENU = [dict(zip(KEYS, v)) for v in itertools.product((0.12, 0.16, 0.20, 0.25), (True, False), (0.0, 0.08, 0.12))]


def label(p):
    return (f"{p['target_vol']:.0%} vol" + (", trend filter" if p["trend_filter"] else "")
            + (f", stop {p['stop_loss']:.0%}" if p["stop_loss"] else ""))


def score(r, half_life=HALF_LIFE):
    """Discounted annualized Sharpe of daily excess returns: recent days weigh more."""
    r = np.asarray(r, float)
    w = 0.5 ** (np.arange(len(r))[::-1] / half_life)
    m = np.average(r, weights=w)
    sd = np.sqrt(np.average((r - m) ** 2, weights=w))
    return float(m / sd * np.sqrt(252)) if sd > 0 else 0.0


def candidates(lc):
    ix = lc["index"]
    out = [{"name": "live settings", "live": True, "params": {k: ix.get(k, 0.0) for k in KEYS}, "ix": ix}]
    for c in lc.get("challengers", []):
        if c.get("model") == "index":
            over = {p.split(".", 1)[1]: v for p, v in c["params"].items() if p.startswith("index.")}
            out.append({"name": "shadow: " + c["name"], "params": {k: {**ix, **over}.get(k, 0.0) for k in KEYS}, "ix": {**ix, **over}})
    out += [{"name": label(p), "params": p, "ix": {**ix, **p}} for p in MENU]
    return out


def evaluate(spy, rf, lc):
    ret = spy.pct_change().fillna(0)
    rows = []
    for c in candidates(lc):
        w, _ = index_weights(spy, c["ix"])
        r, _ = test8.simulate(test8.banded(w, c["ix"]["band"]), ret, rf)
        ex = (r - rf.reindex(r.index).fillna(0)).iloc[-756:]  # the last 3 years; the decay does the rest
        eq = (1 + r.iloc[-126:]).cumprod()
        rows.append({"name": c["name"], "params": c["params"], "live": c.get("live", False), "score": score(ex),
                     "ret_6m": float(eq.iloc[-1] - 1), "maxdd_6m": float((eq / eq.cummax() - 1).min()),
                     "weight_now": float(w.iloc[-1])})
    return sorted(rows, key=lambda x: -x["score"])


def step(prev, rows, date, auto):
    """Update the streak (once per date) and decide whether to switch. Returns (state, switch_to or None)."""
    live = next(r for r in rows if r["live"])
    lead = next(r for r in rows if not r["live"] and r["params"] != live["params"])
    wins = lead["score"] > live["score"] + MARGIN
    streak = prev.get("streak", 0)
    if prev.get("asof") != date:
        streak = (streak + 1 if prev.get("leader") == lead["name"] else 1) if wins else 0
    switch = lead["params"] if auto and streak >= PATIENCE else None
    st = {"asof": date, "leader": lead["name"], "leader_params": lead["params"], "streak": 0 if switch else streak,
          "patience": PATIENCE, "margin": MARGIN, "half_life": HALF_LIFE, "auto": auto, "table": rows,
          "switches": prev.get("switches", [])}
    if switch:
        st["switches"] = (st["switches"] + [{"date": date, "from": live["params"], "to": switch}])[-20:]
    return st, switch


def main():
    ap = argparse.ArgumentParser(description="Score the SPY-model settings on real prices; optionally switch")
    ap.add_argument("--config", default="live.json")
    ap.add_argument("--state", default="state")
    a = ap.parse_args()
    lc = load_config(a.config)
    raw = download(["SPY", "^IRX"], "2014-01-01")
    spy = raw["Close"]["SPY"].dropna()
    rf = risk_free(raw, 252).reindex(spy.index).fillna(0)
    path = os.path.join(a.state, "learn.json")
    prev = json.load(open(path)) if os.path.exists(path) else {}
    st, switch = step(prev, evaluate(spy, rf, lc), str(spy.index[-1].date()), bool((lc.get("learn") or {}).get("auto")))
    if switch:
        with open(a.config) as f:
            cfg = json.load(f)
        cfg["index"].update(switch)
        with open(a.config, "w", newline="\n") as f:
            f.write(json.dumps(cfg, indent=2) + "\n")
        load_config(a.config)  # still inside the safe ranges, or fail loudly
        with open(os.path.join(a.state, "audit.jsonl"), "a") as f:
            f.write(json.dumps({"time": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"), "date": st["asof"],
                                "actor": "learner", "events": [f"learner switched SPY settings to {label(switch)}"]}) + "\n")
    with open(path, "w", newline="\n") as f:
        json.dump(st, f, indent=1)
    print(f"leader {st['leader']} ({st['streak']}/{PATIENCE} days)" + (f"; switched to {label(switch)}" if switch else ""))


if __name__ == "__main__":
    main()
