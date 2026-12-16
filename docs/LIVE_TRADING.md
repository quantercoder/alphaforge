# Live trading

AlphaForge runs a daily job, `python -m alphaforge.live`, that turns two strategies' signals into orders:

| Sleeve | Strategy | Rebalance | Terminal page |
|---|---|---|---|
| **Equities** | index mode (live on paper): SPY at a volatility target, checked daily (see Configuration); otherwise the multi-factor stock strategy ([MATH.md](MATH.md)), month-end plus a 2-week swap | daily check, 10% band | `index.html` |
| **Crypto** | trend-following on 8 coins ([MATH.md §16](MATH.md#16-the-crypto-sleeve)) | every 7 days | `crypto.html` |

The sleeves share one broker account but are kept apart: each has its own NAV, high-water mark, drawdown halt and kill switch, and neither ever trades the other's positions. The crypto sleeve starts with a fixed budget (`crypto.budget`, \$10,000) and then moves only with its own P&L; the equity sleeve is the rest of the account ([MATH.md §13.0](MATH.md#130-sleeves)).

**How the account is split.** Five parts share the one Alpaca account, and their values add up to its equity (the Overview page shows them):

| Part | Owns | Value |
|---|---|---|
| Stock sleeve | SPY (client ids `af-equ`) | the rest of the account |
| Crypto trend | 8 coins (`af-cry`) | budget + its own P&L |
| AI desk (crypto) | `ai-` fills since `ai.since` | \$10,000 + its P&L |
| AI stock picks | `ais-` fills since `ai_stocks.since` | \$10,000 + its P&L |
| Manual | `man-` fills (Control page) | market value |

The AI pots and manual buys are funded from the stock sleeve. That money is a transfer, not a loss: the run records the total moved (`moved` = AI budgets + net manual dollars) in `state/meta.json` and `state/equity.csv`. It lowers the stock sleeve's high-water mark by the same amount, so the drawdown halt and the paper-vs-backtest returns only see real P&L.

It runs against one of two brokers:

| Broker | What it is | Money at risk |
|---|---|---|
| `sim` (default) | Paper account stored in `state/account.json` | none |
| `alpaca` | [Alpaca](https://alpaca.markets) paper account | none |
| `alpaca` + `live_money` | Alpaca live account | **real** |

## What one run does

For each sleeve:

1. Downloads prices (equities from 2014, crypto from 2019; for crypto only complete UTC days).
2. **Freshness check (Alpaca only).** Asks Alpaca's market calendar for the latest NYSE close. Yahoo sometimes publishes a close hours late, and GitHub often starts the nightly job late, so that session can be missing. Missing sessions are then filled from Alpaca's daily bars (SIP, or IEX on the free plan). If they still can't be filled, the run trades on the latest prices it has and raises an alert. Separately, it refuses to trade at all if the latest close is older than `max_data_age_days`.
3. Works out the sleeve's NAV and updates its high-water mark.
4. **Halt check.** If the sleeve's NAV is more than `max_drawdown_halt` below its peak, the job flattens that sleeve and writes `state/KILL` (equities) or `state/KILL_CRYPTO`. It does the same whenever that file exists or `ALPHAFORGE_KILL` is `1` (all sleeves), `equity` or `crypto`.
5. Simulator only: fills the orders queued yesterday at today's close.
6. Every 10 trading days between month-ends (`swap_every`), sells the 2 holdings with the worst P&L since purchase (`swap_count`) and buys the 2 highest-scoring stocks it doesn't own, provided each scores higher than the one it replaces. See [MATH.md §13.4](MATH.md#134-two-week-swap-of-the-worst-performers).
7. On its signal day (month-end for equities, every 7 days for crypto), computes target weights with the same function the backtest uses and stores them (the terminal's drift column compares against them). Alpaca equity orders fill at the next open; crypto orders fill immediately. Simulator orders wait for the next run.
   - With `require_approval` on, a due rebalance or swap is held instead: the sleeve is marked *awaiting*, one alert goes out, and it trades on the first run started with *approve* ([MATH.md §17.6](MATH.md#176-approval-audit-permissions)).
8. Writes `state/equity.csv` (account and both sleeve NAVs), `state/positions.csv` (every holding that day: quantity, price, value, weight in its sleeve), `state/orders.jsonl`, `state/audit.jsonl` (one line per run: who, how, which commit, what happened) and `state/alerts.jsonl`, checks the broker for rejected or canceled orders, then rebuilds `site/data.json` and `site/crypto.json` with the desk analytics ([MATH.md §17](MATH.md#17-desk-analytics)).

**Alerts.** A drawdown halt, a rejected order, or a broker cancellation of one of the job's orders is written to `alerts.txt`, and the GitHub job then fails on purpose. GitHub emails the repository owner about failed scheduled runs, so a problem reaches you without watching the site. The page still deploys and the state is still committed first.

**Retries are safe.** Every order has a deterministic id (`af-equ-2026-10-30-rb-AAPL-0`), so a re-run on the same day sends nothing twice: the broker rejects the duplicates and the job records them as `duplicate`, not as errors.

The order-sizing math, filters and controls are specified in [MATH.md §13](MATH.md#13-live-execution).

## Run it locally

```bash
pip install -r requirements.txt
python -m alphaforge.live                 # one trading day on the simulator
python -m alphaforge.live --quotes-only   # refresh the terminal without trading
python -m http.server 8600 --directory site   # open http://localhost:8600
```

Run it once per weekday after 16:00 New York time. Running twice on the same day is safe: the equity row for that date is overwritten, and no new signal fires until the next month-end.

## Automation (GitHub Actions)

`.github/workflows/terminal.yml` runs on GitHub's servers:

| When (UTC, Mon–Fri) | What |
|---|---|
| 21:15 | Trading run: `python -m alphaforge.live`, then commits `state/` (account, equity curve, orders) to `main` |
| every 30 min, 13:00–20:30 | Quote refresh: `--quotes-only`, no trading |
| on push to `site/`, `alphaforge/` or `live.json` | Quote refresh and redeploy |
| 12:30 (workflow `lab`) | Rebuilds the Lab (`site/lab.json`, `docs/RESEARCH_4.md`) and the Multi-Asset page (`site/multiasset.json`, `docs/RESEARCH_9.md`), then commits them; the 13:00 refresh deploys them. No broker keys. |
| `research` workflow (manual only) | *check*: tests access to FRED and SEC EDGAR. *fred*: test 6. *edgar*: test 7. Uses the `FRED_API_KEY` and `SEC_USER_AGENT` secrets; commits reports to `docs/`; places no trades |
| Run workflow (manual) | *trade*: run the trading step now. *approve*: `equity`, `crypto` or `all` releases a rebalance or swap waiting for approval and trades it |

Every run redeploys the terminal to GitHub Pages. `state/` in git is the audit trail: each commit is one trading day. To pause automation, disable the workflow under **Actions → terminal → ⋯ → Disable workflow**. To stop trading but keep quotes, set the repository variable `ALPHAFORGE_KILL` to `1` (Settings → Secrets and variables → Actions → Variables).

GitHub may delay scheduled runs by several minutes at busy times, and pauses schedules in repos with no activity for 60 days.

## Configuration: `live.json`

```json
{
  "broker": "alpaca",
  "live_money": false,
  "capital": 100000,
  "strategy": {"mode": "long_only", "target_vol": 0.12, "max_weight": 0.1, "max_leverage": 1.0,
               "swap_every": 10, "swap_count": 2,
               "factor_weights": {"momentum": 1.0, "reversal": 0.0, "low_vol": 0.0, "quality_trend": 0.0},
               "max_sector": 0.4, "max_beta": 1.2, "turnover_penalty": 0.001, "vol_model": "garch"},
  "min_trade_notional": 200,
  "max_order_notional": 25000,
  "max_drawdown_halt": 0.2,
  "crypto": {"enabled": true, "budget": 10000}
}
```

`crypto` accepts any key from `CRYPTO_DEFAULTS` in `live.py`: `universe`, `strategy` (target vol 25%, max 35% per coin), `rebalance_days` (7), `cash_buffer` (2%), `max_drawdown_halt` (50%), `max_order_notional` (\$5,000). Set `"enabled": false` to stop the crypto strategy; coins then stay where they are and are excluded from the equity sleeve's NAV.

`watchlist` (optional, defaults to the S&P 100) lists extra tickers the terminal shows. It doesn't change what the strategy trades; that's `universe`. Use Yahoo symbols, for example `BRK-B`.

**Index mode (option A, live on paper since November 2026).** With `"index": {"enabled": true, ...}` the equity sleeve no longer trades the momentum stocks. It holds SPY at weight $w = \min(1.5, 0.20/\sigma^{\text{GARCH}})$, halved (at most 1.0×) while SPY is below its 200-day average: test 8's R2 ([RESEARCH_8.md](RESEARCH_8.md)). It is checked after every close. The target only moves when it changes by more than `band` (0.10), as tested. The book is also brought back to target if it sits more than `repair` (0.25) away, for example after a rejected order, or still holds anything other than SPY. The first run sells the momentum stocks. Above 1× the position uses margin. The drawdown halt is 45% (the tested worst drawdown was −37%), and `max_order_notional` is 150,000 so the index can be bought in one order. The momentum research (signals, backtest, forecasts) stays on the terminal for comparison; the Next trade panel, limits and the paper-vs-backtest tracker follow the index. **Stop-loss** (`stop_loss`, 0 = off, the default; `stop_lookback`, 63 days): the target is 0 (cash) while SPY closes more than `stop_loss` below its highest close of the last `stop_lookback` trading days, and the model buys back by itself once SPY is within that distance again (or once the old high rolls out of the window). It is untested out of sample: try it in the Simulator first. Set `"enabled": false` to go back to momentum. Expect S&P-like returns with smaller crashes, not more return: after realistic borrowing costs it does not beat SPY (test 8's sensitivity table).

`factor_weights` is momentum only since October 2026: the four-factor blend had no predictive power because low volatility predicts backwards on these names ([MATH.md §5](MATH.md#5-alpha-blending)). `max_sector`, `max_beta` and `turnover_penalty` switch on the optimizer: each rebalance is the portfolio closest to the simple target with every sector at or under 40%, beta at or under 1.2, and small trades skipped ([MATH.md §9.5](MATH.md#95-constrained-construction-optimizer)). Swaps also refuse to add to a full sector. Remove the three keys to go back to the simple construction. `vol_model: "garch"` forecasts each stock's volatility with GARCH(1,1) for the volatility target ([MATH.md §9.6](MATH.md#96-garch11-volatility-live-since-november-2026)); remove it to use the 63-day sample. `hold_buffer` and the crypto `trend_exit` exist but are off: they failed the pre-registered test ([RESEARCH_3.md](RESEARCH_3.md)).

`strategy` accepts any `backtest.Config` field, so whatever you test in the dashboard can be run live unchanged. Keep `long_only` unless your broker account allows short selling.

**Approval.** Add `"require_approval": true` (top level for stocks, inside `"crypto"` for coins) and a due rebalance or swap waits instead of trading. The terminal's *Next trade* panel shows the orders it would place; to release them, open GitHub → Actions → terminal → **Run workflow** and choose *approve: equity* (or *crypto*, *all*). The sleeve keeps waiting, with one alert, until you do, so a month-end rebalance is never skipped.

**Limits.** `"limits"` overrides the monitoring limits on the terminal, for example `{"max_sector": 0.5, "max_beta": 1.3, "var_pct": 0.03, "max_te": 0.15}` (crypto: inside `"crypto"`). Defaults are in `terminal.LIMITS`. These only light up the terminal; the hard limits above (`max_order_notional`, `max_weight`, `max_leverage`, `max_drawdown_halt`) are what the job enforces.

**Audit trail.** Every trading run appends a line to `state/audit.jsonl` (time, GitHub user, trigger, run, commit, what it did, alerts) and alerts to `state/alerts.jsonl`. Both are committed, so the history can't be quietly edited.

## Connect Alpaca (paper)

1. Create a paper account at alpaca.markets and generate an API key.
2. Set the keys as environment variables on the machine that runs the job: `ALPACA_KEY_ID` and `ALPACA_SECRET_KEY`. In GitHub Actions, store them as repository **secrets**, never in the repo.
3. Set `"broker": "alpaca"` in `live.json`.

With Alpaca connected, the terminal reads everything from your account: the **Paper book** shows Alpaca's positions and prices, the **Order blotter** shows Alpaca's orders with filled quantity, average fill price and status, and the **Paper account** tab shows equity, cash, buying power, day P&L and Alpaca's own daily equity history. These refresh on every run (every 30 minutes in market hours). Before placing a new rebalance the job cancels any orders still open, so a rerun never doubles up.

Each sleeve manages every position in its asset class. A stock bought by hand is part of the equity sleeve and will be sold at the next rebalance if the model doesn't want it; a coin bought by hand becomes part of the crypto sleeve. Orders you place by hand are never canceled by the job, and the blotter marks them "manual". For manual trading, use a separate paper account.

## Real money

Two separate switches have to agree before an order reaches the live endpoint:

1. `"live_money": true` in `live.json` (a committed, reviewable change), and
2. `ALPHAFORGE_CONFIRM_LIVE=yes` in the job's environment, from a repository **secret** of that name (not a variable: the Control page's token can write variables but not secrets).

If only one is set, the job stops with an error and sends nothing.

Before you flip them, be clear about what the evidence supports. The market-neutral version has no statistically meaningful edge, and the long-only backtest is inflated by survivorship bias ([MATH.md §14](MATH.md#14-statistical-caveats)). Run on paper for months first, and compare paper fills with the backtest over the same period.

## Before real money: a pass/fail rule

Decide this before looking at results, write it down, and stick to it. A sensible template:

1. **Time:** at least 6 months of paper trading through the Alpaca account (12 is better), including at least one month-end rebalance per month and one market drop of 5% or more.
2. **Tracking:** the paper equity sleeve's daily returns correlate with the backtest's over the same days at 0.9 or better, and the average slippage on the blotter stays within the 7 bps the backtest assumes.
3. **Benchmark:** the paper sleeve does not trail an equal-weight portfolio of the same 30 names by more than its lower volatility explains. [RESEARCH.md](RESEARCH.md) shows the backtest itself doesn't clear this bar, so expect to fail it.
4. **Controls:** the kill switch has been tested on paper (set `ALPHAFORGE_KILL=equity` for one run and confirm the sleeve flattens), and an alert email has actually arrived.

The terminal tracks points 1–3 live: Performance → **Paper vs backtest** compares the paper sleeve with a backtest started the same day and shows each rule's status ([MATH.md §17.9](MATH.md#179-paper-against-backtest)).

If any point fails, stay on paper. That decision is yours; this repository will not flip the switches.

**Outside money is a different bar.** Managing other people's money needs a demonstrated edge, not a good-looking backtest. The pre-registered test ([PREREGISTRATION.md](PREREGISTRATION.md), [RESEARCH.md §7](RESEARCH.md#7-pre-registered-edge-test)) found **no demonstrated edge** over holding the same 30 stocks in equal weight. It also can't be completed without survivorship-free data. Taking outside money also brings legal duties (in the US, typically registering as an investment adviser and, for a pooled fund, the fund's own rules). Get qualified legal advice before accepting any.

## AI stock picks

A fourth pot, built the same way as the AI crypto desk (same analyst, same risk engine, same controls): **$10,000** that picks from 20 large US stocks (NVDA, MSFT, AAPL, AMZN, GOOGL, META, AVGO, TSLA, JPM, LLY, V, MA, COST, NFLX, AMD, ORCL, WMT, XOM, UNH, HD) beside the SPY sleeve. Settings: `live.json` → `"ai_stocks"`, or the Control page tab **AI stock picks**. Page: **AI Desk → Stocks** (`ai.html?desk=stocks`). Client ids start `ais-`; `live.navs` carves the pot out of the stock sleeve, so the SPY strategy never sees or sells these shares (and its NAV is about $10,000 smaller).

Differences from the crypto desk: IEX daily bars; whole shares only; volatility annualised over 252 days; a buy needs approval above 60% volatility; targets and the daily analysis (after 15:00 UTC) run only between 14:30 and 20:00 UTC on weekdays. **Stops also rest at Alpaca** (`broker_stops`, on by default here): each run keeps one sell order per position for the pot's shares, so a stop fills at the open after an overnight gap and still works if our hourly runs stop. It is a trailing stop with a dollar trail of price − stop, because Alpaca's wash-trade protection rejects every new buy of a symbol while a plain sell stop rests on it, and trailing stops are exempt. Its stop starts at the desk's stop and rises with the price; each run puts it back when it has drifted more than 0.5% above, so between runs it can only be tighter than the rule. Before the desk sells a position itself (target, max hold, the analyst's exit, halt) it cancels that order first. A position the broker's stop sold is logged as a stop-loss and starts the cooldown. After buying, the run waits up to 15 seconds for the fill so the new position gets its stop at once. Client ids end `-st`. US holidays aren't skipped (an order then waits for the next open). Benchmark: SPY buy and hold from the pot's start.

This is not a tested edge: the Lab found no stock-picking rule that beat the index reliably after costs. It runs on paper so you can watch the picks against SPY.

## AI crypto desk

A third pot on the same paper account, separate from the two sleeves: **$10,000** that an AI analyst trades in 12 coins under fixed risk rules. Code: [`alphaforge/ai_agent.py`](../alphaforge/ai_agent.py). Page: **AI Desk** (`site/ai.html`). Workflow: `.github/workflows/ai.yml`, hourly, every day. GitHub drops many scheduled runs (in early December 2026 the hourly cron fired about once every 9 hours), so each run starts the next one itself: a `chained` run waits until the coming hh:07, outside the desk's concurrency group so approvals never queue behind it. The cron is a backup that restarts the chain only when no other `ai` run is queued or running. To stop the hourly runs, disable the workflow in Actions (or switch the desks off in `live.json`).

```
Alpaca crypto bars (120 days) --> features per coin (returns, 30-day vol, vs 20/50-day average, RSI, range)
   --> analyst: action, confidence, risk level, thesis, reasoning, invalidation per coin
         "rules" (default, free): fixed trend rules, rule_analyst()
         "claude" (optional, paid): Claude via the API, needs an ANTHROPIC_API_KEY secret
   --> risk engine (fixed rules below; the only thing that can trade)
         low risk  --> market order on Alpaca paper (client id "ai-...")
         high risk --> approval queue (alert + email), you approve or reject in Actions
   --> every hour: stop-loss, take-profit, max hold, daily loss limit, drawdown halt
```

**The analyst never sizes or places an order.** It runs once a day, on the first run after 14:00 UTC, or on demand (Run workflow > analyze). By default it is a free set of trend rules:
- **buy:** above the 20- and 50-day averages, up over 30 days, and RSI under 70 (so it doesn't chase a spike).
- **exit:** a held coin falls below its 20-day average and is down on the week.
- **confidence:** starts at 0.60 and rises 0.05 for each extra confirmation: up over 7 days, up over 90 days, rising volume.
- **risk level:** high when 30-day volatility is above 90%, RSI is above 75, or the coin has doubled off its 90-day low.

Each coin gets a written thesis, reasoning and invalidation level, at no cost. To use Claude instead, set `"analyst": "claude"` and add an `ANTHROPIC_API_KEY` repository secret. That costs a few cents to about $0.20 a day; it sees the same numbers and returns the same JSON, with server-side refusal fallbacks. If Claude's API fails, the desk makes no new buys that day; exits keep running.

**The rules** (`live.json` > `"ai"`, defaults in `AI_DEFAULTS`):

| Rule | Default | What it does |
|---|---|---|
| `stop_loss` | 8% | sell when the coin is 8% below entry (checked hourly) |
| `take_profit` | 16% | sell at +16% (2:1 reward to risk) |
| `max_hold_days` | 30 | sell a position this old |
| `risk_per_trade` | 1% | size = pot × 1% ÷ stop × confidence, so a stop-out costs at most ~1% of the pot |
| `max_position` / `max_exposure` / `max_positions` | 20% / 60% / 4 | caps per coin, in total, and on the number of coins |
| `min_confidence` | 0.60 | Claude's confidence below this: no trade |
| `daily_loss_limit` | 3% | pot down 3% on the UTC day: no new buys until the next day |
| `max_drawdown_halt` | 25% | pot 25% below its peak: sell everything, write `state/KILL_AI` |
| `cooldown_days` | 3 | no re-entry in a coin for 3 days after its stop-loss |
| `exit_cooldown_days` | 0 | the same after the analyst's own exit (trend broke); 0 = it may rebuy the next day |
| `approve_vol` / `approve_exposure` | 100% / 40% | a buy needs your approval if the coin's 30-day vol is above 100%, if the buy takes the pot above 40% invested, or if the analyst rates it `high` risk |

Why 8% / 16%: the coins' 30-day volatility is about 45 to 70% a year, roughly 2.5 to 3.5% a day. An 8% stop is about 2.5 to 3 daily moves away, so ordinary noise doesn't trigger it. Tighter stops get hit by noise; wider ones make each loss larger than the sizing assumes.

**Approving.** A high-risk buy fails that run with an alert, and GitHub emails you. Open **Actions > ai > Run workflow** and enter its ID from the AI Desk page (or `all`) under *approve*, or under *reject*. The risk engine checks it again at that moment's price and limits. Unapproved buys expire after 24 hours.

**Keeping the pots apart.** The pot's holdings are the sum of its own fills, with client ids starting `ai-`, since `ai.since`. Buys are recorded net of Alpaca's 0.25% coin fee. `live.navs` subtracts these from the broker's positions, so the trend sleeve never sees or sells the pot's coins, even in the same coin. The stock sleeve's NAV is the account minus both crypto pots.

**Stopping it.** Set `ALPHAFORGE_KILL` to `ai` (or `1`), or create `state/KILL_AI`. The next hourly run sells the pot and stops. Set `"enabled": false` to switch the desk off entirely. Delete the file to resume.

**Limits of the design.**
- Crypto stops are market sells at the next hourly check. Alpaca has no trailing stops for crypto, and a resting crypto stop-limit would block the crypto trend sleeve and manual buys of the same coin (wash-trade protection). So `broker_stops` is off for the crypto desk. A fast move can fill well past the stop, and GitHub can delay scheduled runs. The stock desk's stops rest at Alpaca (see AI stock picks).
- The pot's cash is bookkeeping inside one account; Alpaca doesn't ring-fence it.
- The analyst's theses are not a demonstrated edge. Test 10 ([PREREGISTRATION_10.md](PREREGISTRATION_10.md)) decides that, and every earlier test in this project found none.

## Control page

`control.html`: one page for direct control, no code edits. The site is static, so each button is a GitHub API call made with **your own token**, which stays in your browser:

| On the page | What it does on GitHub |
|---|---|
| Risk settings (Stocks / Crypto trend / AI desk / AI stock picks) | commits the changed values to `live.json` (you confirm the list first) |
| From the Simulator | appears when the Simulator sends settings (`control.html#sim=...`). **Main:** shows each change (old → new), refuses unknown settings or values outside the safe ranges, and commits on confirmation. **Shadow:** adds the settings to `live.json` → `challengers` (name, model, start time), which no trading code reads. The shadow list has a Remove button |
| Approve / Reject | starts `ai.yml` with `approve`/`reject`, or `terminal.yml` with `approve` and `trade` |
| Run now | starts the workflow by hand; **Rebalance stocks / crypto trend now** passes `force`, which skips the band and the weekly schedule (and counts as approval) |
| Manual order | starts `order.yml` (`alphaforge/manual.py`): buy for a dollar amount, sell a quantity or all. A bare coin ticker such as `BTC` is a stock ticker (for BTC, a Bitcoin ETF), so the page asks before sending it; the coin is `BTC/USD`. Manual trades use client ids `man-`; `live.navs` carves them out like the AI pot, funded from the stock sleeve, so no strategy sees or sells them. A manual sell can only sell manual holdings. Max order size and paper-only rules apply |
| Kill switch / Resume | sets or deletes the `ALPHAFORGE_KILL` repository variable; Resume after a drawdown halt deletes `state/KILL*` |
| Alerts | reads `state/alerts.jsonl`; failed runs are what GitHub emails you about |

**Token:** a fine-grained personal access token, only for this repository, with Contents, Actions and Variables set to read and write, expiring in 90 days. Create it at github.com/settings/personal-access-tokens/new. Without a token the page is read-only.

**Safe ranges:** every setting the page can change has a range in `alphaforge/controls.py`. `live.load_config` refuses to trade if any value is outside its range, whether it was typed on the page or by hand. The page also checks the ranges before saving. The page cannot change `live_money`, the broker or the schedules.

Changes apply from each part's next run: stocks and crypto trend at 21:15 UTC on weekdays, the AI desk hourly.

## Simulator

`sim.html` (`site/sim.js`) reruns the four models in the browser, on real closes plus price moves you choose that start the day after the last close. It never trades.

| Model | How the browser runs it |
|---|---|
| Stocks (SPY) | the live rule exactly: weight = min(max leverage, target vol / GARCH vol), halved below the 200-day average, cash under the stop-loss, band and 0.25 repair, drawdown halt; 7 bp per unit traded. History uses the live job's GARCH volatility (`models.garch_filtered_vol`); invented days continue the same GARCH(1,1) recursion with this year's parameters |
| Crypto trend | a port of the Python: trend score over 20/60/120 days, inverse-volatility weights, `cap_weights`, 60-day shrunk covariance and `vol_target`; rebalance every `rebalance_days`; 35 bp per unit traded |
| AI desks | a port of `rule_analyst` and the risk engine (sizing, caps, stop, target, max hold, daily loss limit, cooldown, drawdown halt); crypto fee in coin, whole shares for stocks |

Price moves: steady, all on day 1, or there and back, on all stocks, all crypto or one symbol; moves on the same asset multiply. Noise is a Brownian bridge, so it wiggles the path but ends where your move ends. It defaults to 25% a year because a perfectly smooth fall has no volatility, and the volatility models react to volatility, not to direction.

**Shadow models** are saved in `live.json` → `challengers` through the Control page. The Simulator replays each one and the main settings from the shadow's start date on real closes, and shows both returns.

**Learner** (`alphaforge/learn.py`, run after every trading run): replays a menu of settings for each sleeve on real closes. Stocks: 24 rule settings (target volatility 12/16/20/25%, trend filter on/off, stop-loss off/8%/12%) and the RL agent at 16/20/25% volatility. Crypto trend: 12 settings (target volatility 15/25/35/50%, max per coin 25/35/50%) and its RL agent at 25/35% volatility. The live settings and the sleeve's shadow models are scored too. Score = Sharpe ratio over cash across the last 3 years, each day's weight halving every 126 trading days, so recent months count most. Because every setting's result follows from the same prices, it learns about all of them without trading any (a full-information bandit). A sleeve's leader must beat its live settings by 0.3 for 20 trading days in a row. With `"learn": {"auto": true}` (Control page → Stocks) it then writes the leader into `live.json` (`index`, or `crypto.strategy`), logs it in `state/audit.jsonl` as actor `learner`, and the next run trades it. Off (the default), it only recommends. State: `state/learn.json`, shown on the Simulator page. It only chooses among the menu, and a lead built on a few months of one market is weak evidence. The AI desks are not in it (no Python replay of the analyst yet).

**RL agent** (`alphaforge/rl.py`, `"index": {"policy": "rl"}`): a reinforcement-learning agent that sizes SPY instead of the rule and the trend filter. State at each close: above/below the 200-day average, GARCH volatility against its 1-year median (calm/normal/stressed), 20-day return up/down, and distance below the 63-day high (<5%, 5–10%, >10%): 36 states. Actions: 0, 0.5, 1 or 1.5× the volatility-targeted weight, capped at max leverage. Reward: the next day's return over cash minus a risk penalty (risk aversion 2). It is one-step Q-learning, which is a contextual bandit, because our trades don't move SPY. It learns from every action each day, walk-forward, with memory halving every 750 days. It leaves 1× only when an action's edge over 1× on the same days stays positive at one standard error below its mean, after at least 60 days in that state. Out of sample it was level with the rule on Sharpe (0.69 against 0.69 since 2000, 0.74 against 0.75 since 2017): a little more return with deeper falls. It enters live trading only if you choose it, or if the learner picks it in auto mode. **Crypto RL agent** (`"crypto": {"policy": "rl"}`): the same agent, with the state read from BTC (20-day realized volatility instead of GARCH) and no cash interest. It scales the trend sleeve's whole target book by 0, 0.5, 1 or 1.5x at each weekly rebalance, then caps each coin at `max_weight` and the book at 1x gross. It learns from the trend model's own backtest returns. The learner's replay holds the factor between rebalances and charges the extra trading, but it skips the per-coin cap, so live results can be slightly lower than the replay. Since 2021, out of sample: Sharpe 0.71 against 0.70 for the plain trend model, worst fall −50% against −48%.

Limits: daily closes only (live stops are checked hourly, so a real stop can fill earlier); every flagged AI buy counts as approved (they are listed as "would ask you first"); no slippage beyond the fixed costs; the AI analyst's volume input uses the 30-day average for invented days. The crypto and AI code is a reimplementation, so its numbers can differ slightly from the live job's. A good result on past prices or on one made-up path is not evidence of an edge.

Data: `site/sim.json` (SPY since 2014 with its GARCH volatility, the crypto sleeve's coins, about 3 years of both AI universes, and the current settings), built by `python -m alphaforge.simdata` in the terminal workflow before each deploy. It is not committed.

## Stopping it

- **Now:** the Kill switch on the Control page, or set the repository variable `ALPHAFORGE_KILL` to `1` (everything), `equity`, `crypto`, `ai` or `ai_stocks`, or create `state/KILL` / `state/KILL_CRYPTO` / `state/KILL_AI` / `state/KILL_AI_STOCKS`. The next trading run flattens that sleeve and trades nothing more in it.
- **Resume:** delete the file (and unset the variable). A drawdown halt always needs a person to do this.
- **Alpaca directly:** "Close all positions" in the Alpaca dashboard works at any time, independent of this code.

## Known gaps

- The trading calendar uses US federal holidays as a stand-in for NYSE holidays; the catch-up rule covers mismatches. The freshness check uses Alpaca's real exchange calendar, but the month-end and swap counting still use the federal approximation.
- Missing sessions filled from Alpaca use its SIP feed, or IEX on the free plan. An IEX close can differ from the consolidated close by a few cents, and IEX volume is a small share of total volume.
- The freshness check covers stocks only. Crypto uses complete UTC days from Yahoo, which haven't lagged in practice.
- History written before the check (October 2026) lacks NAV rows for 9 and 13 October; trades and positions from those days are unaffected.
- Workflow state commits retry the push three times; append-only logs (`state/*.jsonl`) merge with git's `union` driver (`.gitattributes`), so two runs adding lines at once keep both. One manual order line lost this way on 2 December 2026 was restored from its run's log.
- The `sim` broker's fills use the close plus fixed slippage, with no partial fills or market impact.
- The AI stock desk's market-hours window (14:30–20:00 UTC on weekdays) doesn't skip US holidays; an order placed then waits for the next open.
- `moved` (money handed to the AI pots and manual buys) was backfilled for 2–4 December 2026 from the account split, which includes those pots' small P&L for those days.
- Reconciliation is by alert, not repair: rejected, canceled or expired orders raise an alert, and the next rebalance re-targets the book. There is no intraday retry.
- The Alpaca account pays no interest on cash, while the backtest credits idle cash with the T-bill rate; the SPY RL agent and the learner do the same (the agent at a fixed 4% a year), which slightly favours holding cash.
- Whole shares only, which leaves up to one share of tracking error per name.
- The factor risk model and the limits are for monitoring. Portfolio construction still uses the shrunk covariance and caps of [MATH.md §6–9](MATH.md#6-from-alpha-to-weights); sector, beta and turnover are not constrained by an optimizer, so a soft limit can stay red until the next rebalance changes the book.
- The risk model's styles are price-based (no fundamentals), estimated on today's S&P 100 members, with watch-only names downloaded from about 800 days back.
- Approval is a GitHub workflow run, not a button on the page: the page holds no credentials, so it cannot start a run itself.
