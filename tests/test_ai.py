import json
from datetime import datetime, timezone
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from alphaforge import ai_agent
from alphaforge.broker import SimBroker
from alphaforge.live import load_config, navs


def fake_client(coins):
    out = {"market_view": "mixed", "coins": coins}
    msg = SimpleNamespace(model="claude-opus-5-5", stop_reason="end_turn",
                          usage=SimpleNamespace(input_tokens=1000, output_tokens=500),
                          content=[SimpleNamespace(type="text", text=json.dumps(out))])
    return SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: msg)))


def idea(sym, action="buy", conf=0.8, risk="low"):
    return {"symbol": sym, "action": action, "confidence": conf, "risk_level": risk, "thesis": "t",
            "reasoning": "r", "invalidation": "i", "horizon_days": 10}


@pytest.fixture
def env(tmp_path, monkeypatch):
    px = {"BTC/USD": 100_000.0, "SOL/USD": 200.0, "ETH/USD": 4_000.0}
    rng = np.random.default_rng(0)
    idx = pd.date_range("2026-08-01", periods=120)
    close = pd.DataFrame({s: p * np.exp(np.cumsum(rng.normal(0, 0.02, 120))) for s, p in px.items()}, index=idx)
    monkeypatch.setattr(ai_agent, "latest_prices", lambda b, u: {s: px[s] for s in u if s in px})
    monkeypatch.setattr(ai_agent, "daily_bars", lambda b, u, days=200: (close, close * 0 + 1e6))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    for k in ("ALPHAFORGE_AI_APPROVE", "ALPHAFORGE_AI_REJECT", "ALPHAFORGE_KILL"):
        monkeypatch.delenv(k, raising=False)
    lc = {**load_config(None), "ai": {"enabled": True, "since": "2026-01-01T00:00:00+00:00",
                                       "universe": list(px), "analyst": "claude"}}
    broker = SimBroker(str(tmp_path / "a.json"), 100_000, slippage_bps=0, commission_bps=0)
    return lc, broker, px, str(tmp_path)


def test_ledger_and_carve_out():
    fills = [{"symbol": "BTC/USD", "qty": 0.01, "price": 100_000, "client_id": "ai-x"},
             {"symbol": "BTC/USD", "qty": 0.05, "price": 100_000, "client_id": "af-cry-x"}]
    qty, cash = ai_agent.ledger_from_fills(fills, 10_000, 0.0025)
    assert qty == {"BTC/USD": pytest.approx(0.01 * 0.9975)} and cash == pytest.approx(9_000)
    pos = {"BTC/USD": {"qty": 0.06, "cls": "crypto", "mv": 6_000.0}}
    left = ai_agent.carve_out(pos, qty)["BTC/USD"]
    assert left["qty"] == pytest.approx(0.06 - 0.009975) and left["mv"] == pytest.approx(6_000 * left["qty"] / 0.06)
    assert ai_agent.carve_out(pos, {"BTC/USD": 0.06}) == {}


def test_risk_engine_verdicts():
    ac = ai_agent.load({})
    st = {"nav": 10_000, "cash": 10_000, "exposure": 0, "held": set(), "n_held": 0, "vol": {"SOL/USD": 1.2},
          "cooldown": {}, "buys_blocked": None}
    v, n, _ = ai_agent.check_buy(ac, "BTC/USD", idea("BTC/USD"), st)
    assert v == "auto" and n == pytest.approx(10_000 * 0.01 / 0.08 * 0.8)     # 1% risk at an 8% stop
    assert ai_agent.check_buy(ac, "SOL/USD", idea("SOL/USD"), st)[0] == "approve"   # vol 120% > 100%
    assert ai_agent.check_buy(ac, "ETH/USD", idea("ETH/USD", risk="high"), st)[0] == "approve"
    assert ai_agent.check_buy(ac, "ETH/USD", idea("ETH/USD", conf=0.5), st)[0] == "reject"
    assert ai_agent.check_buy(ac, "ETH/USD", idea("ETH/USD"), {**st, "buys_blocked": "daily loss limit"})[0] == "reject"
    assert ai_agent.check_buy(ac, "ETH/USD", idea("ETH/USD"), {**st, "exposure": 6_000})[0] == "reject"  # at 60% cap


def test_desk_cycle(env, monkeypatch):
    lc, broker, px, state = env
    desk = ai_agent.Desk(lc, broker, state)
    desk.run(analyze=True, client=fake_client([idea("BTC/USD"), idea("SOL/USD", risk="high"), idea("ETH/USD", "avoid")]))
    assert "BTC/USD" in desk.book["positions"]                               # low risk: bought
    assert [p["symbol"] for p in desk.book["pending"]] == ["SOL/USD"]       # high risk: waits
    assert desk.alerts and "waits for approval" in desk.alerts[0]

    # the trend sleeve and the stock sleeve don't see the pot's coins
    nv = navs(broker, lc, {}, pd.Series(px))
    assert "BTC/USD" not in nv["positions"] and nv["ai"] == pytest.approx(10_000, rel=1e-3)
    assert nv["equity"] == pytest.approx(90_000, rel=1e-3)                  # the stock sleeve excludes the pot

    # approval executes the queued buy; a 9% drop then hits BTC's 8% stop
    monkeypatch.setenv("ALPHAFORGE_AI_APPROVE", desk.book["pending"][0]["id"])
    px["BTC/USD"] *= 0.91
    desk = ai_agent.Desk(lc, broker, state)
    log, _ = desk.run()
    acts = {(x["symbol"], x["action"], x["status"]) for x in log}
    assert ("BTC/USD", "sell", "executed") in acts and ("SOL/USD", "buy", "executed") in acts
    assert "BTC/USD" in desk.book["cooldown"] and list(desk.book["positions"]) == ["SOL/USD"]

    data = ai_agent.site_data(desk, px)
    json.dumps(data)
    assert data["positions"][0]["symbol"] == "SOL/USD" and data["closed"]["n"] == 1


def test_drawdown_halt_flattens(env):
    lc, broker, px, state = env
    desk = ai_agent.Desk(lc, broker, state)
    desk.run(analyze=True, client=fake_client([idea("BTC/USD")]))
    desk.book["high_water"] = 20_000  # pretend the pot has fallen 50% from its peak
    desk.save()
    desk = ai_agent.Desk(lc, broker, state)
    log, alerts = desk.run()
    assert desk.book["halted"] and not desk.book["positions"] and any("drawdown halt" in a for a in alerts)


def test_rule_analyst(env):
    lc, broker, px, state = env
    lc = {**lc, "ai": {**lc["ai"], "analyst": "rules"}}
    f = {"price": 110.0, "ret_1d": 0.01, "ret_7d": 0.03, "ret_30d": 0.10, "ret_90d": 0.2, "vol_30d": 0.5,
         "vs_ma20": 0.04, "vs_ma50": 0.08, "rsi14": 60.0, "from_90d_high": -0.02, "from_90d_low": 0.4,
         "volume_7d_vs_30d": 1.2}
    out = ai_agent.rule_analyst({"A/USD": f, "B/USD": {**f, "vs_ma20": -0.02, "ret_7d": -0.03}}, held={"B/USD"})
    a, b = out["coins"]
    assert (a["action"], a["confidence"], a["risk_level"]) == ("buy", 0.75, "low")
    assert b["action"] == "exit"
    assert ai_agent.rule_analyst({"A/USD": {**f, "rsi14": 80}}, set())["coins"][0]["action"] == "avoid"
    desk = ai_agent.Desk(lc, broker, state)
    desk.run(analyze=True)  # no client, no key needed
    assert desk.book["last_analysis"] and desk.book["costs"]["calls"] == 0


def test_control_ranges_block_bad_settings(tmp_path):
    from alphaforge.controls import validate
    from alphaforge.live import load_config
    assert validate(load_config("live.json")) == []
    p = tmp_path / "live.json"
    p.write_text(json.dumps({"ai": {"stop_loss": 0.9}}))
    with pytest.raises(ValueError, match="ai.stop_loss"):
        load_config(str(p))
    assert len(validate({"ai": {"analyst": "x", "max_positions": 2.5}, "index": {"enabled": "yes"}})) == 3


def test_rebalance_now_skips_the_band(tmp_path):
    from alphaforge.live import index_step
    rng = np.random.default_rng(2)
    idx = pd.bdate_range("2019-01-01", periods=1600)
    spy = pd.Series(500 * np.exp(np.cumsum(rng.normal(0.0004, 0.01, 1600))), idx)
    prices = pd.DataFrame({"SPY": spy})
    sc = {"cls": "us_equity", "fractional": False, "min_trade_notional": 0, "max_order_notional": 1e9,
          "index": {"symbol": "SPY", "target_vol": 0.2, "max_leverage": 1.5, "trend_filter": True, "band": 5.0, "repair": 5.0}}
    broker = SimBroker(str(tmp_path / "a.json"), 100_000, 0, 0)
    px = prices.iloc[-1]
    m = {"index_w": 0.5}
    held = {"SPY": {"qty": 50_000 // px["SPY"], "avg_cost": px["SPY"], "cls": "us_equity"}}
    assert index_step(sc, prices, broker, dict(m), 100_000, held, px, "t")[0] == []    # inside the band: no trade
    fills, ev = index_step(sc, prices, broker, dict(m), 100_000, held, px, "t", forced=True)
    assert fills and "rebalanced" in ev[-1]


def test_manual_orders_stay_out_of_the_strategies(tmp_path):
    from alphaforge import manual
    held = {"AAPL": 3.0}
    assert manual.plan("AAPL", "buy", "500", 190.0, {}, 25_000) == 2
    assert manual.plan("BTC/USD", "buy", "100", 50_000.0, {}, 5_000) == pytest.approx(0.002)
    assert manual.plan("AAPL", "sell", "all", 190.0, held, 25_000) == -3
    for bad in [("AAPL; rm", "buy", "5"), ("AAPL", "buy", "99999"), ("MSFT", "sell", "all"), ("AAPL", "short", "1")]:
        with pytest.raises(ValueError):
            manual.plan(*bad, 190.0, held, 25_000)
    b = SimBroker(str(tmp_path / "a.json"), 100_000, 0, 0)
    b.submit("SPY", 10, 500.0, client_id="af-equ-x")
    b.submit("SPY", 2, 500.0, client_id="man-1-SPY")
    nv = navs(b, load_config(None), {}, pd.Series({"SPY": 500.0}))
    assert nv["positions"]["SPY"]["qty"] == 10 and nv["manual"] == 1_000
    assert nv["equity"] == pytest.approx(99_000)   # the sleeve excludes the manual shares


def test_stock_desk_is_a_separate_pot(env, monkeypatch):
    lc, broker, px, state = env
    spx = {"NVDA": 180.0, "MSFT": 500.0}
    idx = pd.date_range("2026-06-01", periods=150, freq="B")
    path = np.cumprod(np.where(np.arange(150) % 2 == 0, 1.015, 0.99))  # zig-zag uptrend, RSI about 60
    close = pd.DataFrame({s: p * path / path[-1] for s, p in spx.items()}, index=idx)
    monkeypatch.setattr(ai_agent, "latest_prices", lambda b, u: {s: {**px, **spx}[s] for s in u if s in {**px, **spx}})
    monkeypatch.setattr(ai_agent, "daily_bars", lambda b, u, days=200: (close, close * 0 + 1e6))
    lc = {**lc, "ai_stocks": {"enabled": True, "since": "2026-01-01T00:00:00+00:00", "universe": list(spx)}}
    open_ = datetime(2026, 12, 2, 16, 0, tzinfo=timezone.utc)   # a Wednesday, market open
    monkeypatch.setattr(ai_agent, "_now", lambda: open_)
    desk = ai_agent.Desk(lc, broker, state, kind="ai_stocks")
    desk.run(analyze=True)
    L = ai_agent.ledger(broker, lc, "ai_stocks")
    assert L["qty"] and all(float(q).is_integer() for q in L["qty"].values())        # whole shares
    assert all(f["client_id"].startswith("ais-") for f in broker.fills("2026-01-01"))
    assert ai_agent.ledger(broker, lc)["qty"] == {}                                    # not the crypto pot's
    nv = navs(broker, lc, {}, pd.Series({**px, **spx}))
    assert not nv["positions"]                                                         # the stock sleeve doesn't see them
    assert nv["ai"] == pytest.approx(10_000 + 10_000)                                  # both pots, at cost
    n = len(broker.fills("2026-01-01"))
    monkeypatch.setattr(ai_agent, "_now", lambda: datetime(2026, 12, 5, 16, 0, tzinfo=timezone.utc))  # Saturday
    desk = ai_agent.Desk(lc, broker, state, kind="ai_stocks")
    desk.run(analyze=True)
    assert len(broker.fills("2026-01-01")) == n and "market closed" in desk.book["note"]


def test_unfilled_buy_stays_in_the_book(env, monkeypatch):
    lc, broker, px, state = env
    lc = {**lc, "ai_stocks": {"enabled": True, "since": "2026-01-01T00:00:00+00:00", "universe": ["TSLA"]}}
    monkeypatch.setattr(ai_agent, "latest_prices", lambda b, u: {"TSLA": 411.0})
    monkeypatch.setattr(ai_agent, "_now", lambda: datetime(2026, 12, 5, 14, 0, tzinfo=timezone.utc))  # Saturday
    desk = ai_agent.Desk(lc, broker, state, kind="ai_stocks")
    desk.book["positions"]["TSLA"] = {"entry": 411.0, "opened": "2026-12-05T13:58:43+00:00", "stop": 378.12, "target": 476.76}
    broker.orders = lambda limit=50: [{"symbol": "TSLA", "qty": 2.0, "status": "accepted", "client_id": "ais-2026-12-05-TSLA-buy"}]
    desk.run()
    assert "TSLA" in desk.book["positions"]          # waiting for Monday's open, not "sold"
    broker.orders = lambda limit=50: []
    desk.run()
    assert "TSLA" not in desk.book["positions"]      # no fill and no open order: gone


class StopBroker(SimBroker):
    """SimBroker plus Alpaca's resting stop orders: fills them when the price is at or below the stop."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.resting, self.n = {}, 0

    def open_orders(self):
        return list(self.resting.values())

    def submit_stop(self, symbol, qty, stop, client_id, last):
        assert last > stop
        self.n += 1
        o = {"id": f"o{self.n}", "symbol": symbol, "qty": -qty, "stop": stop, "client_id": client_id, "status": "new"}
        self.resting[o["id"]] = o
        return o

    def cancel(self, order_id, wait=0):
        self.resting.pop(order_id, None)

    def trigger(self, symbol, price):
        for o in [o for o in self.resting.values() if o["symbol"] == symbol and price <= o["stop"]]:
            self.resting.pop(o["id"])
            self.submit(symbol, o["qty"], price, client_id=o["client_id"])


def test_broker_stops_rest_at_the_broker(env, monkeypatch):
    lc, _, px, state = env
    import os
    broker = StopBroker(os.path.join(state, "b.json"), 100_000, slippage_bps=0, commission_bps=0)
    lc["ai"]["broker_stops"] = True        # the code path is the stock desk's (crypto keeps them off by default)
    desk = ai_agent.Desk(lc, broker, state)
    desk.run(analyze=True, client=fake_client([idea("BTC/USD")]))
    (o,) = broker.open_orders()                                   # one resting stop for the new position
    pos = desk.book["positions"]["BTC/USD"]
    q = ai_agent.ledger(broker, lc)["qty"]["BTC/USD"]
    assert o["symbol"] == "BTC/USD" and o["stop"] == pytest.approx(pos["stop"]) and -o["qty"] == pytest.approx(q, rel=1e-6)
    assert o["client_id"].startswith("ai-") and o["client_id"].endswith("-st")

    ai_agent.Desk(lc, broker, state).run()                       # nothing changed: the same order stays
    assert [x["id"] for x in broker.open_orders()] == [o["id"]]

    broker.trigger("BTC/USD", pos["stop"] * 0.99)                # price gaps below the stop between runs
    d = ai_agent.Desk(lc, broker, state)
    d.run()
    assert "BTC/USD" not in d.book["positions"] and "BTC/USD" in d.book["cooldown"]
    assert any(x["reason"].startswith("stop-loss (resting") for x in d.log)
    assert broker.open_orders() == [] and ai_agent.ledger(broker, lc)["qty"] == {}


class SlowBroker(StopBroker):
    """Like Alpaca: a market buy stays open for a moment, and only filled orders show in fills() and positions()."""
    open_buy, polls = None, 0

    def submit(self, symbol, qty, price, client_id=None):
        if qty < 0:
            return super().submit(symbol, qty, price, client_id)
        self.open_buy, self.polls = (symbol, qty, price, client_id), 3
        return {"symbol": symbol, "qty": qty, "price": price, "client_id": client_id, "status": "new"}

    def orders(self, limit=200):
        if self.open_buy:
            self.polls -= 1
            if self.polls <= 0:
                super().submit(*self.open_buy)
                self.open_buy = None
        return [{"symbol": self.open_buy[0], "qty": self.open_buy[1], "client_id": self.open_buy[3], "status": "new"}] if self.open_buy else []


def test_new_buy_gets_its_stop_in_the_same_run(env, monkeypatch):
    lc, _, px, state = env
    import os
    monkeypatch.setattr(ai_agent.time, "sleep", lambda s: None)
    broker = SlowBroker(os.path.join(state, "b.json"), 100_000, slippage_bps=0, commission_bps=0)
    lc["ai"]["broker_stops"] = True
    _, alerts = ai_agent.Desk(lc, broker, state).run(analyze=True, client=fake_client([idea("BTC/USD")]))
    assert [o["symbol"] for o in broker.open_orders()] == ["BTC/USD"] and not alerts


@pytest.mark.parametrize("days", [0, 5])
def test_exit_cooldown(env, days):
    lc, broker, px, state = env
    lc["ai"]["exit_cooldown_days"] = days
    ai_agent.Desk(lc, broker, state).run(analyze=True, client=fake_client([idea("BTC/USD")]))
    d = ai_agent.Desk(lc, broker, state)
    d.run(analyze=True, client=fake_client([idea("BTC/USD", "exit")]))
    assert ("BTC/USD" in d.book["cooldown"]) is bool(days)


def test_desk_sell_cancels_its_stop_first(env, monkeypatch):
    lc, _, px, state = env
    import os
    broker = StopBroker(os.path.join(state, "b.json"), 100_000, slippage_bps=0, commission_bps=0)
    lc["ai"]["broker_stops"] = True
    desk = ai_agent.Desk(lc, broker, state)
    desk.run(analyze=True, client=fake_client([idea("BTC/USD")]))
    assert broker.open_orders()
    d = ai_agent.Desk(lc, broker, state)
    d.run(analyze=True, client=fake_client([idea("BTC/USD", "exit")]))
    assert "BTC/USD" not in d.book["positions"] and broker.open_orders() == []


def test_crypto_desk_keeps_stops_off_the_broker(env):
    lc, _, px, state = env
    import os
    broker = StopBroker(os.path.join(state, "b.json"), 100_000, slippage_bps=0, commission_bps=0)
    ai_agent.Desk(lc, broker, state).run(analyze=True, client=fake_client([idea("BTC/USD")]))
    assert broker.open_orders() == []      # a resting crypto stop would block the trend sleeve's buys (wash-trade rule)
    assert ai_agent.load({}, "ai_stocks")["broker_stops"] is True


def test_backtest_replays_the_live_desk():
    from alphaforge import aitest
    idx = pd.bdate_range("2023-01-02", periods=260)
    rng = np.random.default_rng(4)
    syms = ["NVDA", "MSFT", "AAPL"]
    trend = np.linspace(0, 0.6, 260)[:, None]
    close = pd.DataFrame(100 * np.exp(trend + np.cumsum(rng.normal(0, 0.01, (260, 3)), axis=0)), idx, syms)
    vol = close * 0 + 1e6
    nav, fills, decisions, halted = aitest.replay("ai_stocks", close, vol, {"universe": syms})
    assert nav.iloc[0] == pytest.approx(10_000) and len(nav) == 260 - 90
    assert fills and all(f["client_id"].startswith("ais-") for f in fills)       # the live desk's own orders
    assert all(float(f["qty"]).is_integer() for f in fills)                       # whole shares
    assert nav.iloc[-1] > 10_000 and halted is None                               # a steady uptrend pays
    qty, cash = ai_agent.ledger_from_fills(fills, 10_000, 0.0, "ais-")
    assert cash + sum(q * close[s].iloc[-1] for s, q in qty.items()) == pytest.approx(nav.iloc[-1], rel=1e-6)
