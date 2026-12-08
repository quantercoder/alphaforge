# Research report 4: multi-model forecasting

Generated 2026-12-08 by `python -m alphaforge.lab`. Rules committed before the run: [PREREGISTRATION_4.md](PREREGISTRATION_4.md).

## Track A: SPY

Weekly forecasts out of sample from January 2014; each model refitted every January on data whose target ended before it.

### 5 trading days

| Model | Out-of-sample R² | DM p | Hit rate | RMSE |
|---|---|---|---|---|
| Historical mean | +0.00% |  | 57.4% | 0.0173 |
| Ridge regression | -94.33% | 1.00 | 56.3% | 0.0241 |
| Random forest | +2.93% | 0.06 | 56.3% | 0.0170 |
| Gradient boosting | -12.44% | 0.98 | 54.5% | 0.0183 |
| Neural network | -1782.68% | 1.00 | 50.8% | 0.0749 |
| ARIMA(p,1,0) | +1.09% | 0.06 | 57.2% | 0.0172 |
| Momentum rule | -0.67% | 0.90 | 48.9% | 0.0173 |
| Ensemble | -31.39% | 0.98 | 58.0% | 0.0198 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| Out-of-sample R² above 0 and Diebold-Mariano p < 0.05 | **fail** | R² -31.39%, DM p 0.98 |
| Hit rate above 50%, binomial p < 0.05 | pass | 58.0% of 622 forecasts (622 independent), p 0.00 |

### 21 trading days

| Model | Out-of-sample R² | DM p | Hit rate | RMSE |
|---|---|---|---|---|
| Historical mean | +0.00% |  | 65.6% | 0.0384 |
| Ridge regression | -428.93% | 1.00 | 55.6% | 0.0883 |
| Random forest | -5.02% | 0.97 | 58.4% | 0.0394 |
| Gradient boosting | -50.44% | 1.00 | 57.3% | 0.0471 |
| Neural network | -1819.82% | 0.96 | 51.9% | 0.1683 |
| ARIMA(p,1,0) | +0.42% | 0.26 | 65.6% | 0.0383 |
| Momentum rule | -2.13% | 0.92 | 55.6% | 0.0388 |
| Ensemble | -32.65% | 1.00 | 61.0% | 0.0442 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| Out-of-sample R² above 0 and Diebold-Mariano p < 0.05 | **fail** | R² -32.65%, DM p 1.00 |
| Hit rate above 50%, binomial p < 0.05 | pass | 61.0% of 620 forecasts (147 independent), p 0.00 |

### 63 trading days

| Model | Out-of-sample R² | DM p | Hit rate | RMSE |
|---|---|---|---|---|
| Historical mean | +0.00% |  | 73.0% | 0.0618 |
| Ridge regression | -820.37% | 0.98 | 63.2% | 0.1874 |
| Random forest | -13.80% | 0.97 | 62.5% | 0.0659 |
| Gradient boosting | -87.81% | 1.00 | 56.7% | 0.0846 |
| Neural network | -155.93% | 1.00 | 59.4% | 0.0988 |
| ARIMA(p,1,0) | +1.92% | 0.18 | 73.0% | 0.0612 |
| Momentum rule | -4.41% | 0.91 | 62.1% | 0.0631 |
| Ensemble | -43.01% | 1.00 | 63.8% | 0.0739 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| Out-of-sample R² above 0 and Diebold-Mariano p < 0.05 | **fail** | R² -43.01%, DM p 1.00 |
| Hit rate above 50%, binomial p < 0.05 | pass | 63.8% of 614 forecasts (48 independent), p 0.03 |

## Track B: point-in-time S&P 500 cross-section

| Model | Rank IC | IC t | Top 20% vs equal weight, IR | t |
|---|---|---|---|---|
| Ridge regression | -0.008 | -0.5 | -0.04 | -0.1 |
| Random forest | -0.006 | -0.4 | +0.09 | +0.3 |
| Gradient boosting | -0.008 | -0.6 | -0.01 | -0.0 |
| Neural network | +0.003 | +0.3 | +0.03 | +0.1 |
| Momentum rule | -0.008 | -0.4 | -0.05 | -0.2 |
| Ensemble | -0.004 | -0.2 | +0.06 | +0.2 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| 1. Signal | **fail** | IC -0.004, t -0.2 |
| 2. Edge vs equal weight | **fail** | IR +0.06, t +0.2 over 10.9 years |
| 3. Deflated | **fail** | 7% after 33 trials |
| 4. Stability | pass | 2016–19 -0.09, 2020–22 +0.03, 2023–now +0.17 |
| 5. Breadth | **fail** | liquid +0.11, less liquid -0.03 |
| 6. Coverage | **fail** | 83.7% of member-months priced |

## Verdict

Track A: no horizon shows out-of-sample skill over the historical mean. Track B: fails; the live strategy is unchanged.

## Amendment: first run

The first run (21 November 2026) had a defect: the neural network's target was not standardized and its forecasts diverged. Its out-of-sample R² was −1,696% (5 days), −669% (21 days) and −291% (63 days), which dragged the ensemble to −46%, −19% and −6%. Every rule failed in that run too. The tables above are after the fix ([PREREGISTRATION_4.md](PREREGISTRATION_4.md), amendment); a pass appearing only after the fix would be exploratory, not demonstrated.

## Strategy lab

| Strategy | Universe | Sharpe | Sortino | CAGR | Max DD | Since |
|---|---|---|---|---|---|---|
| Crypto trend (live sleeve) | 8 coins, daily (survivorship-biased) | 0.92 | 1.35 | 27.7% | -47.6% | 2019-05-04 |
| Momentum, long-only top 20% | Point-in-time S&P 500, monthly | 0.79 | 1.28 | 14.0% | -19.5% | 2012-01-31 |
| Low volatility, long-only | Point-in-time S&P 500, monthly | 0.78 | 1.26 | 11.7% | -18.7% | 2012-01-31 |
| Bitcoin buy and hold | BTC, daily | 0.76 | 1.11 | 31.6% | -76.6% | 2019-05-04 |
| Multi-factor (momentum + low vol + reversal) | Point-in-time S&P 500, monthly | 0.75 | 1.17 | 12.3% | -21.9% | 2012-01-31 |
| Equal weight S&P 500 (benchmark) | Point-in-time S&P 500, monthly | 0.74 | 1.14 | 13.2% | -26.9% | 2012-01-31 |
| Buy and hold SPY | SPY, daily | 0.61 | 0.86 | 10.1% | -33.7% | 2010-01-04 |
| Volatility targeting (GARCH, 15%) | SPY, daily | 0.60 | 0.83 | 9.7% | -23.8% | 2010-01-04 |
| Mean reversion (RSI-2 dips) | SPY, daily | 0.58 | 0.84 | 5.0% | -14.8% | 2010-01-04 |
| Trend following (200-day average) | SPY, daily | 0.44 | 0.59 | 5.8% | -22.0% | 2010-01-04 |
| Momentum, market-neutral long/short | Point-in-time S&P 500, monthly | 0.06 | 0.08 | 2.1% | -39.8% | 2012-01-31 |
| Short-term reversal, long/short | Point-in-time S&P 500, monthly | -0.14 | -0.20 | -0.4% | -42.6% | 2012-01-31 |
| Pairs trading (distance method) | Today's S&P 100, daily (survivorship-biased) | -0.29 | -0.42 | -1.1% | -16.5% | 2014-01-02 |
