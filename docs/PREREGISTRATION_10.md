# Pre-registration 10: the AI crypto desk

Committed before the desk's first trade (2026-12-02); amended the same day, still before any trade, to use the free rule analyst instead of Claude. Rules, analyst and data are frozen for the test window; any change restarts it and counts as a new trial.

## Question

Does the desk's analyst (fixed trend rules, `rule_analyst`), traded through the fixed risk engine of `alphaforge/ai_agent.py`, beat simply holding bitcoin, after costs, on the Alpaca paper account?

## Setup (frozen)

- Pot: $10,000 paper, from `ai.since` = 2026-12-02T00:00:00Z. Universe: the 12 coins in `AI_DEFAULTS["universe"]`.
- Analyst `"rules"`: `rule_analyst` as committed, one analysis a day. Switching to `"claude"` would be a new trial with its own window.
- Risk rules as in `live.json` > `"ai"` on this commit: stop 8%, target 16%, 1% risk per trade, max 20% per coin, 60% invested, 4 positions, minimum confidence 0.60, daily loss limit 3%, halt at 25%.
- Approvals: buys you approve count as the desk's trades; rejected and expired ones don't trade. The approval rate is reported.

## Benchmarks

1. BTC buy-and-hold from the same start, same $10,000 (primary).
2. The trend-following crypto sleeve over the same days.
3. Cash (zero return): does the desk make money at all?

## Evaluation date and data

- **2027-06-02**, using the pot's daily NAV from `state/ai/nav.csv` and closed trades from `state/ai/decisions.jsonl`.
- If fewer than 30 trades have closed by then, extend once to 2027-12-02.

## Measures

- Sharpe of daily returns (365-day annualization), maximum drawdown, total return.
- Hit rate and average return per closed trade.
- Average R: P&L ÷ the 8% stop distance.

## Pass rule

The desk **passes** only if all three hold:

1. Its Sharpe exceeds BTC buy-and-hold's. A circular block bootstrap (10-day blocks, 10,000 draws) of the daily return difference must give a one-sided p < 0.05.
2. Its total return is positive.
3. Its maximum drawdown is no worse than BTC's.

Anything else is **no demonstrated edge**.

Six months of daily data is short. A real but modest edge would very likely not reach p < 0.05, so the most likely honest outcome is *inconclusive*. A pass would mean the desk keeps running with real-money talk still off the table until a second, out-of-sample window agrees.

## Trials

1 new trial (47 in the project).

## Prior expectation

No edge. The analyst sees only public prices, which the project's eight price-based tests found no edge in; its rules are close to the trend sleeve's, so expect returns correlated with that sleeve. Its value here is discipline and explanation, not prediction: every trade has a written thesis and an invalidation, and the risk engine enforces sizing and exits that a person trading by hand often skips.
