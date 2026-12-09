"""Backtest of the AI desks: the live desk code (ai_agent.Desk.run, the rule analyst and the risk engine) replayed
one day at a time on historical prices, with a replay broker and clock in place of Alpaca and "now".

    python -m alphaforge.aitest            # both desks, writes site/aitest.json
    python -m alphaforge.aitest --kind ai_stocks

Each day, at the close: exits (stop, target, max hold, halt), queued buys (all approved, a day late, as if you
pressed Approve the next morning), then the daily analysis and new buys, all filled at that close plus slippage.
Limits: stops and targets are checked at the daily close only (live checks hourly, so live exits can come earlier,
and a gap can fill worse than either); today's universe is used for the whole history (survivorship: the 20 stocks
are today's winners); the rule analyst only (Claude can't be replayed without paying for every day).
"""
import argparse
import json
import math
import os
import tempfile
from contextlib import ExitStack
from datetime import datetime, timezone
from unittest import mock

import numpy as np
import pandas as pd

from . import ai_agent
from .data import download
from .refdata import yahoo

SLIP = {"ai": 0.0010, "ai_stocks": 0.0005}   # paid on every fill, on top of the crypto fee the ledger charges


class ReplayBroker:
    """Fills every order at the replay close plus slippage; holds the desk's fills like Alpaca does."""

    def __init__(self, close, volume, fee, slip):
        self.close, self.volume, self.fee, self.slip = close, volume, fee, slip
        self.t, self._fills = None, []

    def fills(self, since=None):
        return self._fills

    def positions(self):
        q, _ = ai_agent.ledger_from_fills(self._fills, 0.0, self.fee, "")
        return {s: {"qty": v} for s, v in q.items()}

    def submit(self, symbol, qty, price, client_id=None):
        p = price * (1 + math.copysign(self.slip, qty))
        f = {"symbol": symbol, "qty": qty, "price": p, "client_id": client_id, "time": str(self.t.date()), "status": "filled"}
        self._fills.append(f)
        return f

    def last(self):
        row = self.close.loc[self.t].dropna()
        return {s: float(v) for s, v in row.items()}

    def history(self):
        return self.close.loc[:self.t], self.volume.loc[:self.t]


def prices(kind, start, lc=None):
    uni = ai_agent.load(lc or {}, kind)["universe"]
    raw = download([yahoo(s) for s in uni], start)
    names = {yahoo(s): s for s in uni}
    today = pd.Timestamp(pd.Timestamp.now(tz="UTC").date())
    raw = raw[raw.index < today]
    close = raw["Close"].rename(columns=names)
    close = close[[s for s in uni if s in close]].ffill()
    vol = raw["Volume"].rename(columns=names)[list(close.columns)].fillna(0)
    return close, vol


def replay(kind, close, volume, settings=None, start=None):
    """Run the desk over the history. Returns (nav Series, fills list, decisions list, halted date or None)."""
    ac = {**ai_agent.load({}, kind), **(settings or {}), "enabled": True, "analyst": "rules"}
    days = close.index[close.index >= pd.Timestamp(start)] if start else close.index[90:]
    ac["since"] = days[0].tz_localize("UTC").isoformat()
    broker = ReplayBroker(close, volume, ac["fee"], SLIP[kind])
    navs, decisions, halted = {}, [], None
    with tempfile.TemporaryDirectory() as tmp, ExitStack() as es:
        es.enter_context(mock.patch.object(ai_agent, "_now", lambda: broker.t.to_pydatetime().replace(hour=20, tzinfo=timezone.utc)))
        es.enter_context(mock.patch.object(ai_agent, "latest_prices", lambda b, syms: broker.last()))
        es.enter_context(mock.patch.object(ai_agent, "daily_bars", lambda b, syms, days=200: broker.history()))
        es.enter_context(mock.patch.object(ai_agent, "market_hours", lambda now: True))
        es.enter_context(mock.patch.dict(os.environ, {"ALPHAFORGE_AI_APPROVE": "all", "ALPHAFORGE_AI_REJECT": "",
                                                      "ALPHAFORGE_KILL": "", "GITHUB_ACTOR": "backtest"}))
        lc = {kind: ac}
        for t in days:
            broker.t = t
            desk = ai_agent.Desk(lc, broker, state_dir=tmp, site_dir=tmp, kind=kind)
            log, _ = desk.run()
            decisions += [{**d, "time": str(t.date())} for d in log if d["status"] in ("executed", "awaiting approval")]
            navs[t] = desk.book["nav"]
            if desk.book["halted"] and not halted:
                halted = str(t.date())
    return pd.Series(navs), broker._fills, decisions, halted


def trades(fills):
    """Round trips from the fills: entry, exit, return, days held."""
    open_, out = {}, []
    for f in fills:
        s, cid = f["symbol"], f["client_id"] or ""
        if f["qty"] > 0:
            open_[s] = f
        elif s in open_:
            b = open_.pop(s)
            out.append({"symbol": s, "entry": b["time"], "exit": f["time"], "ret": f["price"] / b["price"] - 1,
                        "days": (pd.Timestamp(f["time"]) - pd.Timestamp(b["time"])).days, "why": cid.rsplit("-", 1)[-1]})
    return out


def stats(nav, ann):
    r = nav.pct_change().dropna()
    yrs = len(r) / ann
    return {"cagr": float((nav.iloc[-1] / nav.iloc[0]) ** (1 / yrs) - 1) if yrs > 0 else None,
            "vol": float(r.std() * math.sqrt(ann)), "sharpe": float(r.mean() / r.std() * math.sqrt(ann)) if r.std() else None,
            "maxdd": float((nav / nav.cummax() - 1).min()), "total": float(nav.iloc[-1] / nav.iloc[0] - 1)}


def report(kind, lc=None, start="2015-01-01"):
    """The desk with its live settings (live.json) over all the history available."""
    settings = {k: v for k, v in ai_agent.load(lc or {}, kind).items() if k not in ("since", "enabled", "analyst")}
    close, volume = prices(kind, start, lc)
    ann = 365 if kind == "ai" else 252
    nav, fills, decisions, halted = replay(kind, close, volume, settings)
    tr = trades(fills)
    bench_sym = ai_agent.DESKS[kind]["bench"]
    if bench_sym in close:
        bench = close[bench_sym]
    else:
        raw = download([bench_sym], start)["Close"]
        bench = (raw[bench_sym] if isinstance(raw, pd.DataFrame) else raw).ffill()
    bench = bench.reindex(nav.index).ffill()
    ew = (1 + close.pct_change().loc[nav.index].mean(axis=1).fillna(0)).cumprod()   # equal weight, rebalanced daily
    budget = settings["budget"]
    curves = {"desk": nav / budget, "bench": bench / bench.iloc[0], "equal": ew / ew.iloc[0]}
    rets = np.array([t["ret"] for t in tr])
    years = {str(y): {k: float(v.loc[str(y)].iloc[-1] / v.loc[:str(y - 1)].iloc[-1] - 1) if len(v.loc[:str(y - 1)]) else
                      float(v.loc[str(y)].iloc[-1] / v.loc[str(y)].iloc[0] - 1) for k, v in curves.items()}
             for y in sorted({d.year for d in nav.index})}
    return {
        "kind": kind, "label": ai_agent.DESKS[kind]["label"], "start": str(nav.index[0].date()), "end": str(nav.index[-1].date()),
        "universe": list(close.columns), "bench_name": bench_sym, "halted": halted,
        "stats": {k: stats(v, ann) for k, v in curves.items()},
        "trades": {"n": len(tr), "win_rate": float((rets > 0).mean()) if len(tr) else None,
                   "avg": float(rets.mean()) if len(tr) else None, "avg_win": float(rets[rets > 0].mean()) if (rets > 0).any() else None,
                   "avg_loss": float(rets[rets <= 0].mean()) if (rets <= 0).any() else None,
                   "avg_days": float(np.mean([t["days"] for t in tr])) if tr else None,
                   "by_exit": {w: int(sum(t["why"] == w for t in tr)) for w in ("sl", "tp", "mh", "cx", "kl")},
                   "last": tr[-15:]},
        "years": years,
        "curve": {"dates": [str(d.date()) for d in nav.index[::3]], **{k: [round(float(x), 4) for x in v.iloc[::3]] for k, v in curves.items()}},
        "settings": {k: v for k, v in settings.items() if isinstance(v, (int, float)) and not isinstance(v, bool)},
        "asof": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def main():
    ap = argparse.ArgumentParser(description="Backtest the AI desks with the live desk code")
    ap.add_argument("--kind", choices=list(ai_agent.DESKS), action="append")
    ap.add_argument("--site", default="site")
    ap.add_argument("--config", default="live.json")
    a = ap.parse_args()
    from .live import load_config
    lc = load_config(a.config)
    out = {k: report(k, lc) for k in (a.kind or list(ai_agent.DESKS))}
    with open(os.path.join(a.site, "aitest.json"), "w") as f:
        json.dump(out, f, separators=(",", ":"))
    for k, r in out.items():
        s, b, t = r["stats"]["desk"], r["stats"]["bench"], r["trades"]
        print(f"{k} {r['start']}..{r['end']}: desk {s['cagr']:+.1%}/yr Sharpe {s['sharpe']:.2f} maxDD {s['maxdd']:.0%} | "
              f"{r['bench_name']} {b['cagr']:+.1%}/yr Sharpe {b['sharpe']:.2f} maxDD {b['maxdd']:.0%} | "
              f"{t['n']} trades, win {t['win_rate'] or 0:.0%}, exits {t['by_exit']}, halted {r['halted']}")


if __name__ == "__main__":
    main()
