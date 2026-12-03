# Research report 4: multi-model forecasting

Generated 2026-12-03 by `python -m alphaforge.lab`. Rules committed before the run: [PREREGISTRATION_4.md](PREREGISTRATION_4.md).

## Track A: SPY

Weekly forecasts out of sample from January 2014; each model refitted every January on data whose target ended before it.

### 5 trading days

| Model | Out-of-sample R² | DM p | Hit rate | RMSE |
|---|---|---|---|---|
| Historical mean | +0.00% |  | 57.4% | 0.0173 |
| Ridge regression | -94.33% | 1.00 | 56.3% | 0.0241 |
| Random forest | +2.93% | 0.06 | 56.3% | 0.0170 |
| Gradient boosting | -11.79% | 0.98 | 54.8% | 0.0183 |
| Neural network | -1782.67% | 1.00 | 50.8% | 0.0749 |
| ARIMA(p,1,0) | +1.09% | 0.06 | 57.2% | 0.0172 |
| Momentum rule | -0.67% | 0.90 | 48.9% | 0.0173 |
| Ensemble | -31.35% | 0.98 | 58.0% | 0.0198 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| Out-of-sample R² above 0 and Diebold-Mariano p < 0.05 | **fail** | R² -31.35%, DM p 0.98 |
| Hit rate above 50%, binomial p < 0.05 | pass | 58.0% of 622 forecasts (622 independent), p 0.00 |

### 21 trading days

| Model | Out-of-sample R² | DM p | Hit rate | RMSE |
|---|---|---|---|---|
| Historical mean | +0.00% |  | 65.8% | 0.0384 |
| Ridge regression | -429.67% | 1.00 | 55.7% | 0.0884 |
| Random forest | -5.04% | 0.97 | 58.5% | 0.0394 |
| Gradient boosting | -50.74% | 1.00 | 57.5% | 0.0471 |
| Neural network | -1830.20% | 0.96 | 51.4% | 0.1687 |
| ARIMA(p,1,0) | +0.43% | 0.25 | 65.8% | 0.0383 |
| Momentum rule | -2.14% | 0.92 | 55.7% | 0.0388 |
| Ensemble | -33.14% | 1.00 | 60.6% | 0.0443 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| Out-of-sample R² above 0 and Diebold-Mariano p < 0.05 | **fail** | R² -33.14%, DM p 1.00 |
| Hit rate above 50%, binomial p < 0.05 | pass | 60.6% of 619 forecasts (147 independent), p 0.01 |

### 63 trading days

| Model | Out-of-sample R² | DM p | Hit rate | RMSE |
|---|---|---|---|---|
| Historical mean | +0.00% |  | 73.1% | 0.0617 |
| Ridge regression | -822.65% | 0.98 | 63.3% | 0.1875 |
| Random forest | -13.87% | 0.97 | 62.6% | 0.0659 |
| Gradient boosting | -87.85% | 1.00 | 56.6% | 0.0846 |
| Neural network | -163.45% | 1.00 | 59.1% | 0.1002 |
| ARIMA(p,1,0) | +1.92% | 0.18 | 73.1% | 0.0611 |
| Momentum rule | -4.42% | 0.91 | 62.2% | 0.0631 |
| Ensemble | -46.41% | 1.00 | 63.1% | 0.0747 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| Out-of-sample R² above 0 and Diebold-Mariano p < 0.05 | **fail** | R² -46.41%, DM p 1.00 |
| Hit rate above 50%, binomial p < 0.05 | pass | 63.1% of 613 forecasts (48 independent), p 0.03 |

## Track B: point-in-time S&P 500 cross-section

| Model | Rank IC | IC t | Top 20% vs equal weight, IR | t |
|---|---|---|---|---|
| Ridge regression | -0.006 | -0.3 | -0.03 | -0.1 |
| Random forest | -0.003 | -0.2 | +0.10 | +0.3 |
| Gradient boosting | -0.006 | -0.5 | +0.12 | +0.4 |
| Neural network | +0.008 | +0.8 | +0.09 | +0.3 |
| Momentum rule | -0.006 | -0.3 | -0.03 | -0.1 |
| Ensemble | -0.000 | -0.0 | +0.13 | +0.4 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| 1. Signal | **fail** | IC -0.000, t -0.0 |
| 2. Edge vs equal weight | **fail** | IR +0.13, t +0.4 over 10.9 years |
| 3. Deflated | **fail** | 7% after 33 trials |
| 4. Stability | pass | 2016–19 -0.18, 2020–22 +0.13, 2023–now +0.29 |
| 5. Breadth | **fail** | liquid +0.22, less liquid -0.07 |
| 6. Coverage | **fail** | 83.7% of member-months priced |

## Verdict

Track A: no horizon shows out-of-sample skill over the historical mean. Track B: fails; the live strategy is unchanged.

## Amendment: first run

The first run (21 November 2026) had a defect: the neural network's target was not standardized and its forecasts diverged. Its out-of-sample R² was −1,696% (5 days), −669% (21 days) and −291% (63 days), which dragged the ensemble to −46%, −19% and −6%. Every rule failed in that run too. The tables above are after the fix ([PREREGISTRATION_4.md](PREREGISTRATION_4.md), amendment); a pass appearing only after the fix would be exploratory, not demonstrated.

## Strategy lab

| Strategy | Universe | Sharpe | Sortino | CAGR | Max DD | Since |
|---|---|---|---|---|---|---|
| Crypto trend (live sleeve) | 8 coins, daily (survivorship-biased) | 0.92 | 1.35 | 27.7% | -47.6% | 2019-05-04 |
| Bitcoin buy and hold | BTC, daily | 0.81 | 1.19 | 35.8% | -76.6% | 2019-05-04 |
| Momentum, long-only top 20% | Point-in-time S&P 500, monthly | 0.79 | 1.29 | 14.1% | -19.5% | 2012-01-31 |
| Low volatility, long-only | Point-in-time S&P 500, monthly | 0.77 | 1.25 | 11.6% | -18.7% | 2012-01-31 |
| Multi-factor (momentum + low vol + reversal) | Point-in-time S&P 500, monthly | 0.76 | 1.18 | 12.4% | -21.9% | 2012-01-31 |
| Equal weight S&P 500 (benchmark) | Point-in-time S&P 500, monthly | 0.74 | 1.15 | 13.2% | -26.9% | 2012-01-31 |
| Buy and hold SPY | SPY, daily | 0.62 | 0.87 | 10.2% | -33.7% | 2010-01-04 |
| Volatility targeting (GARCH, 15%) | SPY, daily | 0.61 | 0.83 | 9.8% | -23.8% | 2010-01-04 |
| Mean reversion (RSI-2 dips) | SPY, daily | 0.58 | 0.84 | 5.0% | -14.8% | 2010-01-04 |
| Trend following (200-day average) | SPY, daily | 0.44 | 0.59 | 5.8% | -22.0% | 2010-01-04 |
| Momentum, market-neutral long/short | Point-in-time S&P 500, monthly | 0.07 | 0.10 | 2.2% | -40.2% | 2012-01-31 |
| Short-term reversal, long/short | Point-in-time S&P 500, monthly | -0.12 | -0.17 | -0.2% | -42.9% | 2012-01-31 |
| Pairs trading (distance method) | Today's S&P 100, daily (survivorship-biased) | -0.29 | -0.41 | -1.0% | -16.5% | 2014-01-02 |
