"""site/sim.json: the price history and model state the Simulator page needs to rerun every model in the browser.

    python -m alphaforge.simdata

The page (site/sim.js) reimplements the four models (SPY volatility target, crypto trend, the two AI desks) on
these closes. For SPY it uses the exact GARCH volatility the live job uses (models.garch_filtered_vol) and the
current year's GARCH parameters, so price paths the user invents continue the same variance recursion.
"""
import argparse
import json
import os

import numpy as np
import pandas as pd

from . import ai_agent
from .data import download
from .live import CRYPTO_DEFAULTS, load_config, load_crypto
from .models import garch_filtered_vol
from .refdata import yahoo
from .vol import garch_fit


def _r(x, sig=6):
    return [None if not np.isfinite(v) else float(f"{v:.{sig}g}") for v in np.asarray(x, float)]


def garch_now(spy):
    """This year's GARCH(1,1) parameters (fitted on prior years, as garch_filtered_vol does) and the variance
    forecast for the day after the last close: what a new day of returns updates."""
    r = np.log(spy).diff().dropna()
    y = r.index[-1].year
    past, cur = r[r.index < f"{y}-01-01"], r[r.index >= f"{y}-01-01"]
    f = garch_fit(past.iloc[-756:].values[:, None])
    a, b, s2, mu = float(f["a"][0]), float(f["b"][0]), float(f["s2"][0]), float(past.iloc[-756:].mean())
    h = float(f["h_next"][0])
    # garch_filtered_vol carries h across years; refilter this year from its stored value to stay identical
    vol = garch_filtered_vol(r)
    h = float(vol.loc[cur.index[0]] ** 2 / 252) if len(cur) else h
    for v in cur.values - mu:
        h = s2 * (1 - a - b) + a * v * v + b * h
    return {"a": a, "b": b, "s2": s2, "mu": mu, "h": h}


def panel(close, volume=None):
    out = {"dates": [str(d.date()) for d in close.index], "close": {s: _r(close[s]) for s in close}}
    if volume is not None:
        out["volume"] = {s: _r(volume[s], 4) for s in close}
    return out


def build(lc):
    raw = download(["SPY"], "2014-01-01")
    spy = raw["Close"]["SPY"].dropna() if isinstance(raw.columns, pd.MultiIndex) else raw["Close"].dropna()
    vol = garch_filtered_vol(np.log(spy).diff()).reindex(spy.index)
    out = {"asof": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"),
           "spy": {"dates": [str(d.date()) for d in spy.index], "close": _r(spy), "vol": _r(vol), "garch": garch_now(spy)}}
    cc = {**CRYPTO_DEFAULTS, **lc["crypto"]}
    cprices, _ = load_crypto({**lc, "crypto": cc})
    out["crypto"] = panel(cprices)
    for kind in ai_agent.DESKS:
        uni = ai_agent.load(lc, kind)["universe"]
        rawk = download([yahoo(s) for s in uni], str((pd.Timestamp.now() - pd.Timedelta(days=1100)).date()))
        today = pd.Timestamp(pd.Timestamp.now(tz="UTC").date())
        rawk = rawk[rawk.index < today]
        names = {yahoo(s): s for s in uni}
        close = rawk["Close"].rename(columns=names)[[s for s in uni if yahoo(s) in rawk["Close"]]].ffill()
        vol_ = rawk["Volume"].rename(columns=names)[list(close.columns)]
        out[kind] = panel(close, vol_)
    out["config"] = {"index": lc["index"], "max_drawdown_halt": lc["max_drawdown_halt"],
                     "crypto": {**cc, "strategy": {**CRYPTO_DEFAULTS["strategy"], **cc.get("strategy", {})}},
                     "ai": ai_agent.load(lc, "ai"), "ai_stocks": ai_agent.load(lc, "ai_stocks")}
    return out


def main():
    ap = argparse.ArgumentParser(description="Write site/sim.json for the Simulator page")
    ap.add_argument("--config", default="live.json")
    ap.add_argument("--site", default="site")
    a = ap.parse_args()
    data = build(load_config(a.config))
    with open(os.path.join(a.site, "sim.json"), "w") as f:
        json.dump(data, f, separators=(",", ":"), default=float)
    print("sim.json:", {k: len(v["dates"]) for k, v in data.items() if isinstance(v, dict) and "dates" in v})


if __name__ == "__main__":
    main()
