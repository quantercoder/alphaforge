import numpy as np
import pandas as pd

from alphaforge import learn
from alphaforge.live import index_weights, stopped

IX = {"target_vol": 0.2, "max_leverage": 1.5, "trend_filter": False, "band": 0.1, "stop_loss": 0.10, "stop_lookback": 63}


def _spy():
    d = pd.bdate_range("2018-01-01", periods=1100)   # GARCH needs earlier years to fit on
    rng = np.random.default_rng(0)
    p = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, 1100)))
    p[1000:1020] *= np.linspace(1, 0.8, 20)   # a 20% slide
    p[1020:] *= 0.8
    return pd.Series(p, d)


def test_stop_loss_goes_to_cash_and_comes_back():
    spy = _spy()
    w, _ = index_weights(spy, IX)
    off, _ = index_weights(spy, {**IX, "stop_loss": 0.0})
    s = stopped(spy, IX)
    assert s.iloc[1019] and w.iloc[1019] == 0 and off.iloc[1019] > 0   # deep in the slide: cash
    assert not s.iloc[900] and w.iloc[900] == off.iloc[900]        # normal days: untouched
    assert not s.iloc[1099] and w.iloc[1099] > 0                    # 80 days on, the old high has rolled off: back in


def test_learner_switches_only_after_patience():
    rows = [{"name": "b", "live": False, "params": {"x": 2}, "score": 1.0},
            {"name": "a", "live": True, "params": {"x": 1}, "score": 0.0}]
    st, sw = {}, None
    for i in range(learn.PATIENCE):
        st, sw = learn.step(st, rows, f"d{i}", True, str)
        assert (sw is not None) == (i == learn.PATIENCE - 1)
    st2, sw2 = learn.step(st, rows, st["asof"], True, str)   # a re-run on the same day doesn't count again
    assert st2["streak"] == st["streak"] and sw2 is None
    st3, sw3 = learn.step({}, rows, "x", False, str)
    assert sw3 is None and st3["streak"] == 1                # off: recommends only
    close = [{**rows[0], "score": 0.1}, rows[1]]
    assert learn.step(st, close, "y", True, str)[0]["streak"] == 0   # inside the margin: no streak


def test_rl_agent_never_looks_ahead():
    from alphaforge import rl
    from alphaforge.live import garch_vol
    spy = _spy()
    ix = {**IX, "policy": "rl", "stop_loss": 0.0}
    w, a = index_weights(spy, ix)
    bent = spy.copy()
    bent.iloc[1050:] *= 0.5                      # a crash it cannot know about yet
    w2, _ = index_weights(bent, ix)
    pd.testing.assert_series_equal(w.iloc[:1050], w2.iloc[:1050])
    assert set(rl.run(spy, garch_vol(spy), ix)[1].dropna().unique()) <= set(rl.ACTIONS)
    assert (w.dropna() <= ix["max_leverage"] + 1e-12).all()


def test_crypto_rl_scales_the_trend_book():
    from alphaforge import rl
    from alphaforge.backtest import Config
    d = pd.date_range("2019-01-01", periods=900)
    rng = np.random.default_rng(1)
    prices = pd.DataFrame({c: 100 * np.exp(np.cumsum(rng.normal(0.001, 0.04, 900))) for c in ("BTC/USD", "ETH/USD", "SOL/USD")}, d)
    strat = Config(model="trend", mode="trend", target_vol=0.25, max_weight=0.35, max_leverage=1.0, cost_bps=25,
                   slippage_bps=10, cov_lookback=60, warmup=120, rebalance="W-FRI", ann=365)
    f, a, _, _, res = rl.crypto(prices, strat)
    assert set(a.dropna().unique()) <= set(rl.ACTIONS)
    g = res.weights.abs().sum(axis=1)
    assert ((f * g) <= 1.0 + 1e-9).all()                       # never above 1x gross
    r = rl.crypto_returns(f, res, strat)
    assert len(r) == len(res.returns) and np.isfinite(r).all()
