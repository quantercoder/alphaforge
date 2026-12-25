# Research report 4: multi-model forecasting

Generated 2026-12-25 by `python -m alphaforge.lab`. Rules committed before the run: [PREREGISTRATION_4.md](PREREGISTRATION_4.md).

## Track A: SPY

Weekly forecasts out of sample from January 2014; each model refitted every January on data whose target ended before it.

### 5 trading days

| Model | Out-of-sample R² | DM p | Hit rate | RMSE |
|---|---|---|---|---|
| Historical mean | +0.00% |  | 57.3% | 0.0172 |
| Ridge regression | -98.75% | 1.00 | 56.5% | 0.0243 |
| Random forest | +2.65% | 0.08 | 56.2% | 0.0170 |
| Gradient boosting | -11.88% | 0.98 | 55.0% | 0.0182 |
| Neural network | -1612.70% | 1.00 | 51.0% | 0.0714 |
| ARIMA(p,1,0) | +1.06% | 0.07 | 57.1% | 0.0172 |
| Momentum rule | -0.67% | 0.90 | 48.8% | 0.0173 |
| Ensemble | -28.90% | 0.97 | 57.4% | 0.0196 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| Out-of-sample R² above 0 and Diebold-Mariano p < 0.05 | **fail** | R² -28.90%, DM p 0.97 |
| Hit rate above 50%, binomial p < 0.05 | pass | 57.4% of 625 forecasts (625 independent), p 0.00 |

### 21 trading days

| Model | Out-of-sample R² | DM p | Hit rate | RMSE |
|---|---|---|---|---|
| Historical mean | +0.00% |  | 65.8% | 0.0383 |
| Ridge regression | -427.82% | 1.00 | 55.7% | 0.0880 |
| Random forest | -4.78% | 0.97 | 59.2% | 0.0392 |
| Gradient boosting | -52.62% | 1.00 | 55.2% | 0.0473 |
| Neural network | -1856.90% | 0.96 | 53.0% | 0.1695 |
| ARIMA(p,1,0) | +0.44% | 0.25 | 65.8% | 0.0382 |
| Momentum rule | -2.13% | 0.92 | 55.9% | 0.0387 |
| Ensemble | -35.11% | 1.00 | 59.7% | 0.0445 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| Out-of-sample R² above 0 and Diebold-Mariano p < 0.05 | **fail** | R² -35.11%, DM p 1.00 |
| Hit rate above 50%, binomial p < 0.05 | pass | 59.7% of 623 forecasts (148 independent), p 0.01 |

### 63 trading days

| Model | Out-of-sample R² | DM p | Hit rate | RMSE |
|---|---|---|---|---|
| Historical mean | +0.00% |  | 72.6% | 0.0619 |
| Ridge regression | -811.96% | 0.98 | 63.5% | 0.1869 |
| Random forest | -13.62% | 0.97 | 62.2% | 0.0660 |
| Gradient boosting | -78.36% | 1.00 | 56.9% | 0.0827 |
| Neural network | -137.27% | 1.00 | 58.2% | 0.0954 |
| ARIMA(p,1,0) | +1.90% | 0.18 | 72.6% | 0.0613 |
| Momentum rule | -4.36% | 0.91 | 61.8% | 0.0632 |
| Ensemble | -37.45% | 1.00 | 62.9% | 0.0726 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| Out-of-sample R² above 0 and Diebold-Mariano p < 0.05 | **fail** | R² -37.45%, DM p 1.00 |
| Hit rate above 50%, binomial p < 0.05 | pass | 62.9% of 617 forecasts (48 independent), p 0.04 |

## Track B: point-in-time S&P 500 cross-section

| Model | Rank IC | IC t | Top 20% vs equal weight, IR | t |
|---|---|---|---|---|
| Ridge regression | -0.007 | -0.4 | -0.02 | -0.1 |
| Random forest | -0.005 | -0.3 | +0.08 | +0.3 |
| Gradient boosting | -0.005 | -0.4 | +0.06 | +0.2 |
| Neural network | +0.013 | +1.3 | +0.13 | +0.4 |
| Momentum rule | -0.009 | -0.5 | -0.04 | -0.1 |
| Ensemble | -0.000 | -0.0 | +0.16 | +0.5 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| 1. Signal | **fail** | IC -0.000, t -0.0 |
| 2. Edge vs equal weight | **fail** | IR +0.16, t +0.5 over 10.9 years |
| 3. Deflated | **fail** | 9% after 33 trials |
| 4. Stability | pass | 2016–19 +0.05, 2020–22 +0.07, 2023–now +0.29 |
| 5. Breadth | **fail** | liquid +0.26, less liquid -0.01 |
| 6. Coverage | **fail** | 83.6% of member-months priced |

## Verdict

Track A: no horizon shows out-of-sample skill over the historical mean. Track B: fails; the live strategy is unchanged.

## Amendment: first run

The first run (21 November 2026) had a defect: the neural network's target was not standardized and its forecasts diverged. Its out-of-sample R² was −1,696% (5 days), −669% (21 days) and −291% (63 days), which dragged the ensemble to −46%, −19% and −6%. Every rule failed in that run too. The tables above are after the fix ([PREREGISTRATION_4.md](PREREGISTRATION_4.md), amendment); a pass appearing only after the fix would be exploratory, not demonstrated.

## Strategy lab

| Strategy | Universe | Sharpe | Sortino | CAGR | Max DD | Since |
|---|---|---|---|---|---|---|
| Crypto trend (live sleeve) | 8 coins, daily (survivorship-biased) | 0.92 | 1.34 | 27.5% | -47.6% | 2019-05-04 |
| Momentum, long-only top 20% | Point-in-time S&P 500, monthly | 0.79 | 1.29 | 14.1% | -19.9% | 2012-01-31 |
| Low volatility, long-only | Point-in-time S&P 500, monthly | 0.77 | 1.25 | 11.6% | -18.7% | 2012-01-31 |
| Bitcoin buy and hold | BTC, daily | 0.77 | 1.12 | 32.3% | -76.6% | 2019-05-04 |
| Multi-factor (momentum + low vol + reversal) | Point-in-time S&P 500, monthly | 0.75 | 1.17 | 12.3% | -21.8% | 2012-01-31 |
| Equal weight S&P 500 (benchmark) | Point-in-time S&P 500, monthly | 0.74 | 1.15 | 13.3% | -27.0% | 2012-01-31 |
| Buy and hold SPY | SPY, daily | 0.62 | 0.87 | 10.2% | -33.7% | 2010-01-04 |
| Volatility targeting (GARCH, 15%) | SPY, daily | 0.61 | 0.83 | 9.8% | -23.8% | 2010-01-04 |
| Mean reversion (RSI-2 dips) | SPY, daily | 0.58 | 0.84 | 5.0% | -14.8% | 2010-01-04 |
| Trend following (200-day average) | SPY, daily | 0.44 | 0.59 | 5.8% | -22.0% | 2010-01-04 |
| Momentum, market-neutral long/short | Point-in-time S&P 500, monthly | 0.06 | 0.08 | 2.0% | -40.0% | 2012-01-31 |
| Short-term reversal, long/short | Point-in-time S&P 500, monthly | -0.13 | -0.18 | -0.2% | -42.3% | 2012-01-31 |
| Pairs trading (distance method) | Today's S&P 100, daily (survivorship-biased) | -0.29 | -0.41 | -1.0% | -16.5% | 2014-01-02 |
