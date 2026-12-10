# Research report 4: multi-model forecasting

Generated 2026-12-10 by `python -m alphaforge.lab`. Rules committed before the run: [PREREGISTRATION_4.md](PREREGISTRATION_4.md).

## Track A: SPY

Weekly forecasts out of sample from January 2014; each model refitted every January on data whose target ended before it.

### 5 trading days

| Model | Out-of-sample R² | DM p | Hit rate | RMSE |
|---|---|---|---|---|
| Historical mean | +0.00% |  | 57.3% | 0.0173 |
| Ridge regression | -94.35% | 1.00 | 56.8% | 0.0241 |
| Random forest | +2.93% | 0.06 | 56.2% | 0.0170 |
| Gradient boosting | -12.46% | 0.99 | 54.9% | 0.0183 |
| Neural network | -1782.29% | 1.00 | 50.9% | 0.0749 |
| ARIMA(p,1,0) | +1.07% | 0.07 | 57.1% | 0.0172 |
| Momentum rule | -0.67% | 0.90 | 48.8% | 0.0173 |
| Ensemble | -31.41% | 0.98 | 58.1% | 0.0198 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| Out-of-sample R² above 0 and Diebold-Mariano p < 0.05 | **fail** | R² -31.41%, DM p 0.98 |
| Hit rate above 50%, binomial p < 0.05 | pass | 58.1% of 623 forecasts (623 independent), p 0.00 |

### 21 trading days

| Model | Out-of-sample R² | DM p | Hit rate | RMSE |
|---|---|---|---|---|
| Historical mean | +0.00% |  | 65.6% | 0.0384 |
| Ridge regression | -428.82% | 1.00 | 56.1% | 0.0883 |
| Random forest | -5.02% | 0.97 | 58.4% | 0.0394 |
| Gradient boosting | -50.67% | 1.00 | 57.4% | 0.0471 |
| Neural network | -1830.26% | 0.96 | 53.2% | 0.1687 |
| ARIMA(p,1,0) | +0.42% | 0.26 | 65.6% | 0.0383 |
| Momentum rule | -2.13% | 0.92 | 55.6% | 0.0388 |
| Ensemble | -33.16% | 1.00 | 60.8% | 0.0443 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| Out-of-sample R² above 0 and Diebold-Mariano p < 0.05 | **fail** | R² -33.16%, DM p 1.00 |
| Hit rate above 50%, binomial p < 0.05 | pass | 60.8% of 620 forecasts (147 independent), p 0.00 |

### 63 trading days

| Model | Out-of-sample R² | DM p | Hit rate | RMSE |
|---|---|---|---|---|
| Historical mean | +0.00% |  | 73.0% | 0.0618 |
| Ridge regression | -820.57% | 0.98 | 63.2% | 0.1874 |
| Random forest | -13.80% | 0.97 | 62.5% | 0.0659 |
| Gradient boosting | -87.43% | 1.00 | 56.7% | 0.0845 |
| Neural network | -209.90% | 1.00 | 59.6% | 0.1087 |
| ARIMA(p,1,0) | +1.92% | 0.18 | 73.0% | 0.0612 |
| Momentum rule | -4.41% | 0.91 | 62.1% | 0.0631 |
| Ensemble | -50.00% | 1.00 | 63.8% | 0.0756 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| Out-of-sample R² above 0 and Diebold-Mariano p < 0.05 | **fail** | R² -50.00%, DM p 1.00 |
| Hit rate above 50%, binomial p < 0.05 | pass | 63.8% of 614 forecasts (48 independent), p 0.03 |

## Track B: point-in-time S&P 500 cross-section

| Model | Rank IC | IC t | Top 20% vs equal weight, IR | t |
|---|---|---|---|---|
| Ridge regression | -0.007 | -0.4 | -0.03 | -0.1 |
| Random forest | -0.005 | -0.3 | +0.10 | +0.3 |
| Gradient boosting | -0.007 | -0.5 | +0.03 | +0.1 |
| Neural network | +0.006 | +0.7 | +0.04 | +0.1 |
| Momentum rule | -0.009 | -0.5 | -0.04 | -0.1 |
| Ensemble | -0.003 | -0.2 | +0.10 | +0.3 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| 1. Signal | **fail** | IC -0.003, t -0.2 |
| 2. Edge vs equal weight | **fail** | IR +0.10, t +0.3 over 10.9 years |
| 3. Deflated | **fail** | 8% after 33 trials |
| 4. Stability | pass | 2016–19 -0.10, 2020–22 +0.05, 2023–now +0.24 |
| 5. Breadth | **fail** | liquid +0.20, less liquid -0.07 |
| 6. Coverage | **fail** | 83.7% of member-months priced |

## Verdict

Track A: no horizon shows out-of-sample skill over the historical mean. Track B: fails; the live strategy is unchanged.

## Amendment: first run

The first run (21 November 2026) had a defect: the neural network's target was not standardized and its forecasts diverged. Its out-of-sample R² was −1,696% (5 days), −669% (21 days) and −291% (63 days), which dragged the ensemble to −46%, −19% and −6%. Every rule failed in that run too. The tables above are after the fix ([PREREGISTRATION_4.md](PREREGISTRATION_4.md), amendment); a pass appearing only after the fix would be exploratory, not demonstrated.

## Strategy lab

| Strategy | Universe | Sharpe | Sortino | CAGR | Max DD | Since |
|---|---|---|---|---|---|---|
| Crypto trend (live sleeve) | 8 coins, daily (survivorship-biased) | 0.92 | 1.35 | 27.6% | -47.6% | 2019-05-04 |
| Momentum, long-only top 20% | Point-in-time S&P 500, monthly | 0.79 | 1.29 | 14.0% | -19.5% | 2012-01-31 |
| Low volatility, long-only | Point-in-time S&P 500, monthly | 0.77 | 1.25 | 11.6% | -18.7% | 2012-01-31 |
| Bitcoin buy and hold | BTC, daily | 0.76 | 1.12 | 31.9% | -76.6% | 2019-05-04 |
| Multi-factor (momentum + low vol + reversal) | Point-in-time S&P 500, monthly | 0.75 | 1.17 | 12.3% | -21.9% | 2012-01-31 |
| Equal weight S&P 500 (benchmark) | Point-in-time S&P 500, monthly | 0.74 | 1.14 | 13.2% | -26.9% | 2012-01-31 |
| Buy and hold SPY | SPY, daily | 0.61 | 0.86 | 10.1% | -33.7% | 2010-01-04 |
| Volatility targeting (GARCH, 15%) | SPY, daily | 0.60 | 0.83 | 9.8% | -23.8% | 2010-01-04 |
| Mean reversion (RSI-2 dips) | SPY, daily | 0.58 | 0.84 | 5.0% | -14.8% | 2010-01-04 |
| Trend following (200-day average) | SPY, daily | 0.44 | 0.59 | 5.8% | -22.0% | 2010-01-04 |
| Momentum, market-neutral long/short | Point-in-time S&P 500, monthly | 0.06 | 0.09 | 2.1% | -39.8% | 2012-01-31 |
| Short-term reversal, long/short | Point-in-time S&P 500, monthly | -0.13 | -0.19 | -0.3% | -42.6% | 2012-01-31 |
| Pairs trading (distance method) | Today's S&P 100, daily (survivorship-biased) | -0.30 | -0.43 | -1.1% | -16.5% | 2014-01-02 |
