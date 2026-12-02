import json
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
    monkeypatch.setattr(ai_agent, "crypto_bars", lambda b, u, days=120: (close, close * 0 + 1e6))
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
