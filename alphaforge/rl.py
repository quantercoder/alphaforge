"""Reinforcement-learning agents for the SPY sleeve and the crypto trend sleeve: each learns, from its own experience
of the prices, how much of its sleeve's normal position to hold in each market situation.

Crypto: the same agent, with the state read from BTC (20-day realized volatility instead of GARCH), sizing the
trend sleeve's whole book (capped at max_leverage, 1x), applied at each weekly rebalance. Below, SPY.

State, known at each close (36 states):
    trend      SPY above / below its 200-day average
    regime     GARCH volatility vs its 1-year median: calm (< 0.8x), normal, stressed (> 1.25x)
    momentum   20-day return up / down
    drawdown   distance below the 63-day high: < 5%, 5-10%, > 10%
Actions: hold 0, 0.5, 1 or 1.5 times the volatility-targeted weight (target_vol / GARCH vol, capped at max_leverage).
Reward: the next day's return of that position over cash, minus a risk penalty (RISK/2 x squared return), so it
prefers steady gains to wild ones.

It is Q-learning in its one-step form (a contextual bandit): our trades don't move SPY, so the future part of Q is the
same for every action and drops out. Because every action's reward follows from the price, it learns from all four
each day, not just the one it took. Learning is walk-forward: each day it acts only on what it saw before that day,
so its track record is out of sample. Memory fades (weight halves every HALF_LIFE days). It acts on the lower
confidence bound of each action's edge over the plain rule (1x) on the same days: it leaves the plain rule only when
the evidence for another action is solid, and states seen fewer than MIN_SEEN times use the plain rule.
"""
import numpy as np
import pandas as pd

ACTIONS = np.array([0.0, 0.5, 1.0, 1.5])
PLAIN = 2           # index of 1.0x: the plain volatility target
HALF_LIFE = 750     # trading days, about three years
MIN_SEEN = 60
Z = 1.0             # confidence-bound width, in standard errors
RISK = 2.0          # risk aversion
CASH = 0.04 / 252   # ponytail: fixed cash rate; pass the T-bill series if rates move far from 4%
TREND, REGIME, MOM, DD = ("above 200d", "below 200d"), ("calm", "normal", "stressed"), ("20d up", "20d down"), ("<5% off high", "5-10% off", ">10% off")


def states(spy, vol):
    sma = spy.rolling(200).mean()
    vmed = vol.rolling(252, min_periods=126).median()
    trend = (spy < sma).astype(int).values
    regime = np.where(vol < 0.8 * vmed, 0, np.where(vol > 1.25 * vmed, 2, 1))
    mom = (spy.pct_change(20) <= 0).astype(int).values
    dd = 1 - spy / spy.rolling(63, min_periods=1).max()
    ddb = np.where(dd < 0.05, 0, np.where(dd < 0.10, 1, 2))
    s = ((trend * 3 + regime) * 2 + mom) * 3 + ddb
    return s, (sma.notna() & vmed.notna() & vol.notna()).values


def label(s):
    return f"{TREND[s // 18]}, {REGIME[s // 6 % 3]} vol, {MOM[s // 3 % 2]}, {DD[s % 3]}"


def agent(market, vol, gross, unit, L, cash):
    """The learning loop, walk-forward. market and vol set the state; gross is the plain model's exposure at each
    close and unit[t] what one unit of it earned from t-1 to t. Returns (exposure, multiple, tables, states)."""
    s, ok = states(market, vol)
    gross, unit = np.asarray(gross, float), np.asarray(unit, float)
    ok = ok & np.isfinite(gross)
    n, k = len(market), len(ACTIONS)
    W, S1, S2 = np.zeros((36, k)), np.zeros((36, k)), np.zeros((36, k))
    decay = 0.5 ** (1 / HALF_LIFE)
    e, a = np.full(n, np.nan), np.full(n, np.nan)
    for t in range(n):
        if t and ok[t - 1] and np.isfinite(unit[t]):   # yesterday's choice has paid out: learn from all actions
            x = np.minimum(L, ACTIONS * gross[t - 1]) * (unit[t] - cash)
            g = x - RISK / 2 * x * x
            g = g - g[PLAIN]   # judged against the plain rule on the same day (cash has no risk, so absolute bounds favour it)
            W *= decay; S1 *= decay; S2 *= decay
            W[s[t - 1]] += 1; S1[s[t - 1]] += g; S2[s[t - 1]] += g * g
        if not ok[t]:
            continue
        i = choose(W[s[t]], S1[s[t]], S2[s[t]])
        a[t], e[t] = ACTIONS[i], min(L, ACTIONS[i] * gross[t])
    idx = market.index
    return pd.Series(e, idx), pd.Series(a, idx), (W, S1, S2), s


def run(spy, vol, ix):
    """SPY: the plain model holds target_vol / GARCH vol (capped) of SPY. Returns (weights, multiple, tables, states)."""
    base = (ix["target_vol"] / vol).clip(upper=ix["max_leverage"])
    return agent(spy, vol, base, spy.pct_change(), ix["max_leverage"], CASH)


def crypto_vol(btc):
    return np.log(btc).diff().rolling(20).std() * np.sqrt(365)


def crypto(prices, strat, max_leverage=1.0):
    """Crypto trend sleeve: the state comes from BTC (the market's leader), the plain model is the trend sleeve's own
    backtest, and the agent scales its whole book. Returns (scale factor per day, multiple, tables, states, backtest)."""
    from . import backtest
    btc = prices["BTC/USD"] if "BTC/USD" in prices else prices.iloc[:, 0]
    res = backtest.run_backtest(prices, strat)
    g = res.weights.abs().sum(axis=1)
    unit = res.gross_returns / g.shift(1).where(g.shift(1) > 0)
    e, a, tables, s = agent(btc, crypto_vol(btc), g, unit, max_leverage, 0.0)   # crypto cash on Alpaca earns nothing
    f = (e / g.where(g > 0)).fillna(a).fillna(1.0)
    return f, a, tables, s, res


def crypto_returns(f, res, strat):
    """The trend sleeve's daily returns with the agent's factor applied at each rebalance and held until the next,
    as live does; the extra trading is charged at the sleeve's cost."""
    held = f.where(res.turnover > 0).ffill().fillna(1.0)
    g = res.weights.abs().sum(axis=1)
    extra = (held.diff().abs() * g.shift(1)).fillna(0) * (strat.cost_bps + strat.slippage_bps) / 1e4
    return held.shift(1).fillna(1.0) * res.returns - extra


def choose(W, S1, S2):
    """Leave the plain rule only for an action whose edge over it stays positive at the lower confidence bound."""
    if W.min() < MIN_SEEN:
        return PLAIN
    m = S1 / W
    lcb = m - Z * np.sqrt(np.maximum(S2 / W - m * m, 0) / W)
    lcb[PLAIN] = 0.0
    return int(np.argmax(lcb))


def summary(out):
    """What the agent has learned, for the page, from run() or crypto() output: today's state and choice, and its
    choice in every state it knows."""
    w, a, (W, S1, S2), s = out[:4]
    rows = [{"state": label(i), "seen": int(round(W[i].max())), "holds": float(ACTIONS[choose(W[i], S1[i], S2[i])])}
            for i in range(36) if W[i].max() >= 1]
    return {"state_now": label(int(s[-1])), "action_now": float(a.iloc[-1]), "scale_now": float(w.iloc[-1]),
            "states": sorted(rows, key=lambda r: -r["seen"])}
