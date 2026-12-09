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
        st, sw = learn.step(st, rows, f"d{i}", auto=True)
        assert (sw is not None) == (i == learn.PATIENCE - 1)
    st2, sw2 = learn.step(st, rows, st["asof"], auto=True)   # a re-run on the same day doesn't count again
    assert st2["streak"] == st["streak"] and sw2 is None
    st3, sw3 = learn.step({}, rows, "x", auto=False)
    assert sw3 is None and st3["streak"] == 1                # off: recommends only
    close = [{**rows[0], "score": 0.1}, rows[1]]
    assert learn.step(st, close, "y", auto=True)[0]["streak"] == 0   # inside the margin: no streak
