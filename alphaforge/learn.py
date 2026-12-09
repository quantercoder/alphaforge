"""The learner: after every trading day it replays a menu of settings for each model on what prices actually did,
and names the one that has worked best lately.

    python -m alphaforge.learn

Books:
    spy     the stock sleeve: 24 rule settings (target volatility, trend filter, stop-loss) and the reinforcement-
            learning agent (alphaforge/rl.py) at three risk levels
    crypto  the crypto trend sleeve: 12 settings (target volatility, max per coin) and its RL agent at two risk levels
plus the live settings and any shadow models of that sleeve. (The AI desks have no Python replay yet.)

This is online model selection, a full-information bandit: every setting's result follows from the same prices,
so it learns about all of them without trading any. Score = Sharpe ratio over cash of the last 3 years of daily
returns, each day's weight halving every HALF_LIFE days, so recent months count most.

Writes state/learn.json. With "learn": {"auto": true} in live.json it also switches a sleeve's live settings to its
leader, but only after the leader has beaten the live settings by MARGIN for PATIENCE trading days in a row (one
lucky week can't flip it), and only to settings on the menu, all inside the Control page's safe ranges.
"""
import argparse
import itertools
import json
import os

import numpy as np
import pandas as pd

from . import backtest, test8
from .backtest import Config
from .data import download, risk_free
from .live import index_weights, load_config, load_crypto

HALF_LIFE = 126   # trading days, about six months
MARGIN = 0.3      # discounted Sharpe the leader must win by
PATIENCE = 20     # trading days in a row

SPY_KEYS = ("policy", "target_vol", "trend_filter", "stop_loss")
SPY_MENU = ([dict(zip(SPY_KEYS, ("rule",) + v)) for v in itertools.product((0.12, 0.16, 0.20, 0.25), (True, False), (0.0, 0.08, 0.12))]
            + [{"policy": "rl", "target_vol": v, "trend_filter": False, "stop_loss": 0.0} for v in (0.16, 0.20, 0.25)])
CRYPTO_KEYS = ("policy", "target_vol", "max_weight")
CRYPTO_MENU = [dict(zip(CRYPTO_KEYS, ("rule",) + v)) for v in itertools.product((0.15, 0.25, 0.35, 0.50), (0.25, 0.35, 0.50))]
CRYPTO_MENU += [{"policy": "rl", "target_vol": v, "max_weight": 0.35} for v in (0.25, 0.35)]


def spy_label(p):
    if p.get("policy") == "rl":
        return f"RL agent, {p['target_vol']:.0%} vol" + (f", stop {p['stop_loss']:.0%}" if p["stop_loss"] else "")
    return (f"{p['target_vol']:.0%} vol" + (", trend filter" if p["trend_filter"] else "")
            + (f", stop {p['stop_loss']:.0%}" if p["stop_loss"] else ""))


def crypto_label(p):
    return ("RL agent, " if p.get("policy") == "rl" else "") + f"{p['target_vol']:.0%} vol, max {p['max_weight']:.0%} a coin"


def score(r, ann=252, half_life=HALF_LIFE):
    """Discounted annualized Sharpe of daily excess returns: recent days weigh more."""
    r = np.asarray(r, float)
    w = 0.5 ** (np.arange(len(r))[::-1] / half_life)
    m = np.average(r, weights=w)
    sd = np.sqrt(np.average((r - m) ** 2, weights=w))
    return float(m / sd * np.sqrt(ann)) if sd > 0 else 0.0


def _row(name, params, live, r, ann, extra=None):
    eq = (1 + r.iloc[-126:]).cumprod()
    return {"name": name, "params": params, "live": live, "score": score(r.iloc[-3 * ann:], ann),
            "ret_6m": float(eq.iloc[-1] - 1), "maxdd_6m": float((eq / eq.cummax() - 1).min()), **(extra or {})}


def _shadows(lc, model, prefix):
    return [(c["name"], {p[len(prefix):]: v for p, v in c["params"].items() if p.startswith(prefix)})
            for c in lc.get("challengers", []) if c.get("model") == model]


def spy_book(lc, spy, rf):
    ix, ret = lc["index"], spy.pct_change().fillna(0)
    now = {k: ix.get(k, d) for k, d in zip(SPY_KEYS, ("rule", 0.2, True, 0.0))}
    cands = [("live settings", now, True)] + [("shadow: " + n, {**now, **{k: o[k] for k in SPY_KEYS if k in o}}, False)
                                              for n, o in _shadows(lc, "index", "index.")]
    cands += [(spy_label(p), p, False) for p in SPY_MENU]
    rows = []
    for name, p, live in cands:
        w, _ = index_weights(spy, {**ix, **p})
        r, _ = test8.simulate(test8.banded(w, ix["band"]), ret, rf)
        rows.append(_row(name, p, live, (r - rf.reindex(r.index).fillna(0)).dropna(), 252, {"weight_now": float(w.iloc[-1])}))
    return rows


def crypto_book(lc, prices):
    from . import rl
    st = lc["crypto"]["strategy"]
    now = {"policy": lc["crypto"].get("policy", "rule"), "target_vol": st["target_vol"], "max_weight": st["max_weight"]}
    cands = [("live settings", now, True)] + [("shadow: " + n, {**now, **{k.split(".")[-1]: v for k, v in o.items() if k.startswith(("strategy.", "policy"))}}, False)
                                              for n, o in _shadows(lc, "crypto", "crypto.")]
    cands += [(crypto_label(p), p, False) for p in CRYPTO_MENU]
    rows = []
    for name, p, live in cands:
        strat = Config(**{**st, "target_vol": p["target_vol"], "max_weight": p["max_weight"]})
        if p["policy"] == "rl":
            f, *_, res = rl.crypto(prices, strat, strat.max_leverage)
            r = rl.crypto_returns(f, res, strat)
        else:
            r = backtest.run_backtest(prices, strat).returns
        rows.append(_row(name, p, live, r.dropna(), 365))
    return rows


def step(prev, rows, date, auto, label):
    """Update one book's streak (once per date) and decide whether to switch. Returns (state, switch_to or None)."""
    live = next(r for r in rows if r["live"])
    rows = sorted(rows, key=lambda x: -x["score"])
    lead = next(r for r in rows if not r["live"] and r["params"] != live["params"])
    wins = lead["score"] > live["score"] + MARGIN
    streak = prev.get("streak", 0)
    if prev.get("asof") != date:
        streak = (streak + 1 if prev.get("leader") == lead["name"] else 1) if wins else 0
    switch = lead["params"] if auto and streak >= PATIENCE else None
    st = {"asof": date, "leader": lead["name"], "leader_params": lead["params"], "streak": 0 if switch else streak,
          "table": rows, "switches": prev.get("switches", [])}
    if switch:
        st["switches"] = (st["switches"] + [{"date": date, "from": label(live["params"]), "to": label(switch)}])[-20:]
    return st, switch


def main():
    ap = argparse.ArgumentParser(description="Score each sleeve's settings on real prices; optionally switch")
    ap.add_argument("--config", default="live.json")
    ap.add_argument("--state", default="state")
    a = ap.parse_args()
    lc = load_config(a.config)
    auto = bool((lc.get("learn") or {}).get("auto"))
    path = os.path.join(a.state, "learn.json")
    prev = json.load(open(path)) if os.path.exists(path) else {}
    prev_books = prev.get("books", {})
    out = {"auto": auto, "patience": PATIENCE, "margin": MARGIN, "half_life": HALF_LIFE, "books": {}}
    switches = {}

    raw = download(["SPY", "^IRX"], lc["history_start"])   # the same history the live job uses
    spy = raw["Close"]["SPY"].dropna()
    rf = risk_free(raw, 252).reindex(spy.index).fillna(0)
    out["asof"] = str(spy.index[-1].date())
    out["books"]["spy"], switches["spy"] = step(prev_books.get("spy", {}), spy_book(lc, spy, rf), out["asof"], auto, spy_label)
    from . import rl
    from .live import garch_vol
    out["rl"] = {"spy": rl.summary(rl.run(spy, garch_vol(spy), {**lc["index"], "policy": "rl"}))}

    if lc["crypto"]["enabled"]:
        cprices, _ = load_crypto(lc)
        out["rl"]["crypto"] = rl.summary(rl.crypto(cprices, Config(**lc["crypto"]["strategy"]), lc["crypto"]["strategy"]["max_leverage"]))
        out["books"]["crypto"], switches["crypto"] = step(prev_books.get("crypto", {}), crypto_book(lc, cprices),
                                                          str(cprices.index[-1].date()), auto, crypto_label)

    done = []
    if any(switches.values()):
        with open(a.config) as f:
            cfg = json.load(f)
        if switches["spy"]:
            cfg["index"].update(switches["spy"])
            done.append(f"stocks -> {spy_label(switches['spy'])}")
        if switches.get("crypto"):
            c = cfg.setdefault("crypto", {})
            c["policy"] = switches["crypto"]["policy"]
            c.setdefault("strategy", {}).update({k: switches["crypto"][k] for k in ("target_vol", "max_weight")})
            done.append(f"crypto -> {crypto_label(switches['crypto'])}")
        with open(a.config, "w", newline="\n") as f:
            f.write(json.dumps(cfg, indent=2) + "\n")
        load_config(a.config)  # still inside the safe ranges, or fail loudly
        with open(os.path.join(a.state, "audit.jsonl"), "a") as f:
            f.write(json.dumps({"time": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"), "date": out["asof"],
                                "actor": "learner", "events": [f"learner switched {d}" for d in done]}) + "\n")
    with open(path, "w", newline="\n") as f:
        json.dump(out, f, indent=1)
    for k, b in out["books"].items():
        print(f"{k}: leader {b['leader']} ({b['streak']}/{PATIENCE} days)")
    for k, r in out["rl"].items():
        print(f"RL agent ({k}) today: {r['state_now']} -> {r['action_now']:g}x")
    print("".join(f"switched {d}; " for d in done) or "no switch")


if __name__ == "__main__":
    main()
