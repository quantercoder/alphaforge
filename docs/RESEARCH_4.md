# Research report 4: multi-model forecasting

Generated 2026-12-02 by `python -m alphaforge.lab`. Rules committed before the run: [PREREGISTRATION_4.md](PREREGISTRATION_4.md).

## Track A: SPY

Weekly forecasts out of sample from January 2014; each model refitted every January on data whose target ended before it.

### 5 trading days

| Model | Out-of-sample R² | DM p | Hit rate | RMSE |
|---|---|---|---|---|
| Historical mean | +0.00% |  | 57.4% | 0.0173 |
| Ridge regression | -94.31% | 1.00 | 56.3% | 0.0241 |
| Random forest | +2.92% | 0.06 | 56.3% | 0.0170 |
| Gradient boosting | -12.46% | 0.98 | 55.0% | 0.0183 |
| Neural network | -1782.12% | 1.00 | 50.8% | 0.0749 |
| ARIMA(p,1,0) | +1.08% | 0.06 | 57.2% | 0.0172 |
| Momentum rule | -0.67% | 0.90 | 48.9% | 0.0173 |
| Ensemble | -31.38% | 0.98 | 58.0% | 0.0198 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| Out-of-sample R² above 0 and Diebold-Mariano p < 0.05 | **fail** | R² -31.38%, DM p 0.98 |
| Hit rate above 50%, binomial p < 0.05 | pass | 58.0% of 622 forecasts (622 independent), p 0.00 |

### 21 trading days

| Model | Out-of-sample R² | DM p | Hit rate | RMSE |
|---|---|---|---|---|
| Historical mean | +0.00% |  | 65.8% | 0.0384 |
| Ridge regression | -429.67% | 1.00 | 55.7% | 0.0884 |
| Random forest | -5.04% | 0.97 | 58.5% | 0.0394 |
| Gradient boosting | -50.26% | 1.00 | 57.4% | 0.0471 |
| Neural network | -1822.97% | 0.96 | 51.4% | 0.1684 |
| ARIMA(p,1,0) | +0.43% | 0.25 | 65.8% | 0.0383 |
| Momentum rule | -2.14% | 0.92 | 55.7% | 0.0388 |
| Ensemble | -32.71% | 1.00 | 60.9% | 0.0442 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| Out-of-sample R² above 0 and Diebold-Mariano p < 0.05 | **fail** | R² -32.71%, DM p 1.00 |
| Hit rate above 50%, binomial p < 0.05 | pass | 60.9% of 619 forecasts (147 independent), p 0.00 |

### 63 trading days

| Model | Out-of-sample R² | DM p | Hit rate | RMSE |
|---|---|---|---|---|
| Historical mean | +0.00% |  | 73.1% | 0.0617 |
| Ridge regression | -822.65% | 0.98 | 63.3% | 0.1875 |
| Random forest | -13.87% | 0.97 | 62.6% | 0.0659 |
| Gradient boosting | -87.85% | 1.00 | 56.6% | 0.0846 |
| Neural network | -209.15% | 1.00 | 59.2% | 0.1085 |
| ARIMA(p,1,0) | +1.92% | 0.18 | 73.1% | 0.0611 |
| Momentum rule | -4.42% | 0.91 | 62.2% | 0.0631 |
| Ensemble | -49.32% | 1.00 | 63.9% | 0.0754 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| Out-of-sample R² above 0 and Diebold-Mariano p < 0.05 | **fail** | R² -49.32%, DM p 1.00 |
| Hit rate above 50%, binomial p < 0.05 | pass | 63.9% of 613 forecasts (48 independent), p 0.03 |

## Track B: point-in-time S&P 500 cross-section

| Model | Rank IC | IC t | Top 20% vs equal weight, IR | t |
|---|---|---|---|---|
| Ridge regression | -0.006 | -0.3 | -0.01 | -0.0 |
| Random forest | -0.004 | -0.2 | +0.06 | +0.2 |
| Gradient boosting | -0.001 | -0.1 | +0.16 | +0.5 |
| Neural network | +0.003 | +0.3 | +0.03 | +0.1 |
| Momentum rule | -0.007 | -0.4 | -0.05 | -0.2 |
| Ensemble | -0.001 | -0.1 | +0.08 | +0.3 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| 1. Signal | **fail** | IC -0.001, t -0.1 |
| 2. Edge vs equal weight | **fail** | IR +0.08, t +0.3 over 10.9 years |
| 3. Deflated | **fail** | 6% after 33 trials |
| 4. Stability | pass | 2016–19 -0.19, 2020–22 +0.18, 2023–now +0.16 |
| 5. Breadth | **fail** | liquid +0.17, less liquid -0.01 |
| 6. Coverage | **fail** | 83.9% of member-months priced |

## Verdict

Track A: no horizon shows out-of-sample skill over the historical mean. Track B: fails; the live strategy is unchanged.

## Amendment: first run

The first run (21 November 2026) had a defect: the neural network's target was not standardized and its forecasts diverged. Its out-of-sample R² was −1,696% (5 days), −669% (21 days) and −291% (63 days), which dragged the ensemble to −46%, −19% and −6%. Every rule failed in that run too. The tables above are after the fix ([PREREGISTRATION_4.md](PREREGISTRATION_4.md), amendment); a pass appearing only after the fix would be exploratory, not demonstrated.

## Strategy lab

| Strategy | Universe | Sharpe | Sortino | CAGR | Max DD | Since |
|---|---|---|---|---|---|---|
| Crypto trend (live sleeve) | 8 coins, daily (survivorship-biased) | 0.92 | 1.35 | 27.7% | -47.6% | 2019-05-04 |
| Bitcoin buy and hold | BTC, daily | 0.81 | 1.20 | 36.1% | -76.6% | 2019-05-04 |
| Momentum, long-only top 20% | Point-in-time S&P 500, monthly | 0.79 | 1.28 | 14.0% | -19.5% | 2012-01-31 |
| Low volatility, long-only | Point-in-time S&P 500, monthly | 0.78 | 1.26 | 11.7% | -18.7% | 2012-01-31 |
| Multi-factor (momentum + low vol + reversal) | Point-in-time S&P 500, monthly | 0.76 | 1.18 | 12.4% | -21.9% | 2012-01-31 |
| Equal weight S&P 500 (benchmark) | Point-in-time S&P 500, monthly | 0.74 | 1.15 | 13.3% | -26.9% | 2012-01-31 |
| Buy and hold SPY | SPY, daily | 0.62 | 0.87 | 10.3% | -33.7% | 2010-01-04 |
| Volatility targeting (GARCH, 15%) | SPY, daily | 0.61 | 0.84 | 9.8% | -23.8% | 2010-01-04 |
| Mean reversion (RSI-2 dips) | SPY, daily | 0.58 | 0.84 | 5.0% | -14.8% | 2010-01-04 |
| Trend following (200-day average) | SPY, daily | 0.44 | 0.59 | 5.8% | -22.0% | 2010-01-04 |
| Momentum, market-neutral long/short | Point-in-time S&P 500, monthly | 0.05 | 0.08 | 2.0% | -40.2% | 2012-01-31 |
| Short-term reversal, long/short | Point-in-time S&P 500, monthly | -0.12 | -0.17 | -0.2% | -42.2% | 2012-01-31 |
| Pairs trading (distance method) | Today's S&P 100, daily (survivorship-biased) | -0.29 | -0.41 | -1.0% | -16.5% | 2014-01-02 |
