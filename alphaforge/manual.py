"""Manual orders from the Control page, kept apart from the automatic strategies.

    python -m alphaforge.manual --symbol AAPL --side buy --amount 500       # buy about $500
    python -m alphaforge.manual --symbol BTC/USD --side sell --amount all   # sell all you bought by hand

Manual orders carry client ids starting "man-". Like the AI pot, the manual holdings are the sum of those fills,
and live.navs carves them out of the broker's positions and out of the stock sleeve's NAV, so the automatic
strategies never see, size against or sell them. A manual sell can only sell what was bought by hand.
"""
import argparse
import json
import math
import os
import re
import urllib.parse
from datetime import datetime, timezone

from .ai_agent import latest_prices, ledger_from_fills

PREFIX = "man-"
SINCE = "2026-12-02T00:00:00+00:00"   # manual trading started; fills after it with a "man-" id are manual
FEE = 0.0025                          # Alpaca's crypto fee, taken in coin (stocks: none)
SYMBOL = re.compile(r"^([A-Z]{1,5}(\.[A-Z])?|[A-Z]{2,6}/USD)$")


def holdings(broker):
    qty, cash = ledger_from_fills(broker.fills(SINCE), 0.0, FEE, PREFIX)
    return qty, -cash  # quantities, and net dollars put in


def last_price(broker, symbol):
    if "/" in symbol:
        return latest_prices(broker, [symbol]).get(symbol)
    q = urllib.parse.urlencode({"feed": "iex"})
    r = broker._req("GET", f"{broker.DATA}/v2/stocks/{urllib.parse.quote(symbol)}/trades/latest?{q}")
    return float(r["trade"]["p"]) if r and r.get("trade") else None


def plan(symbol, side, amount, price, held, cap):
    """Signed quantity to send, or raise ValueError with the reason."""
    if not SYMBOL.match(symbol):
        raise ValueError(f"'{symbol}' is not a stock ticker (AAPL) or a crypto pair (BTC/USD)")
    crypto = "/" in symbol
    if side == "buy":
        usd = float(amount)
        if not 1 <= usd <= cap:
            raise ValueError(f"buy amount must be between $1 and ${cap:,.0f} (the max order size)")
        if not price:
            raise ValueError(f"no price for {symbol}")
        q = math.trunc(usd / price * 1e6) / 1e6 if crypto else math.floor(usd / price)
        if q <= 0:
            raise ValueError(f"${usd:,.0f} buys less than one share of {symbol} at {price:,.2f}")
        return q
    if side == "sell":
        have = held.get(symbol, 0.0)
        if have <= 0:
            raise ValueError(f"you hold no manual {symbol}: manual sells only sell what you bought by hand")
        q = have if str(amount).strip().lower() == "all" else min(float(amount), have)
        q = math.trunc(q * 1e6) / 1e6 if crypto else math.floor(q)
        if q <= 0:
            raise ValueError("nothing to sell")
        return -q
    raise ValueError("side must be buy or sell")


def main():
    ap = argparse.ArgumentParser(description="AlphaForge manual order")
    ap.add_argument("--config", default="live.json")
    ap.add_argument("--state", default="state")
    ap.add_argument("--alerts", default="alerts.txt")
    ap.add_argument("--symbol", required=True)
    ap.add_argument("--side", required=True)
    ap.add_argument("--amount", required=True, help="dollars for a buy; a quantity or 'all' for a sell")
    a = ap.parse_args()
    from .live import load_config, make_broker
    lc = load_config(a.config)
    broker = make_broker(lc, a.state)
    sym, side = a.symbol.strip().upper(), a.side.strip().lower()
    now = datetime.now(timezone.utc)
    rec = {"time": now.isoformat(timespec="seconds"), "symbol": sym, "side": side, "amount": a.amount,
           "actor": os.environ.get("GITHUB_ACTOR", "local")}
    try:
        cap = lc["crypto"]["max_order_notional"] if "/" in sym else lc["max_order_notional"]
        held, _ = holdings(broker)
        price = last_price(broker, sym)
        q = plan(sym, side, a.amount, price, held, cap)
        cid = f"{PREFIX}{now:%Y%m%d%H%M%S}-{sym.replace('/', '')}"
        f = broker.submit(sym, q, price, client_id=cid)
        rec.update({"qty": q, "price": price, "status": f["status"], "client_id": cid, "error": f.get("error")})
    except Exception as e:
        rec.update({"status": "refused", "error": str(e)[:300]})
    os.makedirs(a.state, exist_ok=True)
    with open(os.path.join(a.state, "manual.jsonl"), "a") as fh:
        fh.write(json.dumps(rec, default=float) + "\n")
    print(json.dumps(rec, default=float))
    if rec["status"] in ("refused", "error", "rejected"):
        with open(a.alerts, "a") as fh:
            fh.write(f"manual {side} {sym}: {rec['status']}: {rec.get('error')}\n")


if __name__ == "__main__":
    main()
