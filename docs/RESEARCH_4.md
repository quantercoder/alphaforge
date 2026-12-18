# Research report 4: multi-model forecasting

Generated 2026-12-18 by `python -m alphaforge.lab`. Rules committed before the run: [PREREGISTRATION_4.md](PREREGISTRATION_4.md).

## Track A: SPY

Weekly forecasts out of sample from January 2014; each model refitted every January on data whose target ended before it.

### 5 trading days

| Model | Out-of-sample R² | DM p | Hit rate | RMSE |
|---|---|---|---|---|
| Historical mean | +0.00% |  | 57.2% | 0.0173 |
| Ridge regression | -94.68% | 1.00 | 55.6% | 0.0241 |
| Random forest | +2.77% | 0.07 | 56.4% | 0.0170 |
| Gradient boosting | -12.33% | 0.98 | 54.5% | 0.0183 |
| Neural network | -1781.94% | 1.00 | 50.3% | 0.0749 |
| ARIMA(p,1,0) | +1.07% | 0.07 | 57.1% | 0.0172 |
| Momentum rule | -0.67% | 0.90 | 48.7% | 0.0173 |
| Ensemble | -31.67% | 0.98 | 57.7% | 0.0198 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| Out-of-sample R² above 0 and Diebold-Mariano p < 0.05 | **fail** | R² -31.67%, DM p 0.98 |
| Hit rate above 50%, binomial p < 0.05 | pass | 57.7% of 624 forecasts (624 independent), p 0.00 |

### 21 trading days

| Model | Out-of-sample R² | DM p | Hit rate | RMSE |
|---|---|---|---|---|
| Historical mean | +0.00% |  | 65.6% | 0.0383 |
| Ridge regression | -428.74% | 1.00 | 55.1% | 0.0882 |
| Random forest | -5.00% | 0.97 | 58.4% | 0.0393 |
| Gradient boosting | -49.38% | 1.00 | 57.6% | 0.0469 |
| Neural network | -1873.00% | 0.96 | 52.4% | 0.1703 |
| ARIMA(p,1,0) | +0.44% | 0.25 | 65.6% | 0.0383 |
| Momentum rule | -2.13% | 0.92 | 55.6% | 0.0388 |
| Ensemble | -34.87% | 1.00 | 60.5% | 0.0445 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| Out-of-sample R² above 0 and Diebold-Mariano p < 0.05 | **fail** | R² -34.87%, DM p 1.00 |
| Hit rate above 50%, binomial p < 0.05 | pass | 60.5% of 622 forecasts (148 independent), p 0.01 |

### 63 trading days

| Model | Out-of-sample R² | DM p | Hit rate | RMSE |
|---|---|---|---|---|
| Historical mean | +0.00% |  | 72.7% | 0.0619 |
| Ridge regression | -813.63% | 0.98 | 63.1% | 0.1872 |
| Random forest | -13.63% | 0.97 | 62.3% | 0.0660 |
| Gradient boosting | -85.63% | 1.00 | 56.5% | 0.0844 |
| Neural network | -204.25% | 1.00 | 56.0% | 0.1080 |
| ARIMA(p,1,0) | +1.90% | 0.18 | 72.7% | 0.0613 |
| Momentum rule | -4.37% | 0.91 | 61.9% | 0.0633 |
| Ensemble | -49.96% | 1.00 | 63.6% | 0.0758 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| Out-of-sample R² above 0 and Diebold-Mariano p < 0.05 | **fail** | R² -49.96%, DM p 1.00 |
| Hit rate above 50%, binomial p < 0.05 | pass | 63.6% of 616 forecasts (48 independent), p 0.03 |

## Track B: point-in-time S&P 500 cross-section

| Model | Rank IC | IC t | Top 20% vs equal weight, IR | t |
|---|---|---|---|---|
| Ridge regression | -0.006 | -0.4 | +0.00 | +0.0 |
| Random forest | -0.003 | -0.2 | +0.13 | +0.4 |
| Gradient boosting | -0.006 | -0.4 | +0.09 | +0.3 |
| Neural network | +0.007 | +0.7 | +0.14 | +0.5 |
| Momentum rule | -0.008 | -0.4 | -0.03 | -0.1 |
| Ensemble | -0.002 | -0.1 | +0.10 | +0.3 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| 1. Signal | **fail** | IC -0.002, t -0.1 |
| 2. Edge vs equal weight | **fail** | IR +0.10, t +0.3 over 10.9 years |
| 3. Deflated | **fail** | 6% after 33 trials |
| 4. Stability | pass | 2016–19 -0.22, 2020–22 +0.16, 2023–now +0.23 |
| 5. Breadth | **fail** | liquid +0.19, less liquid -0.03 |
| 6. Coverage | **fail** | 83.6% of member-months priced |

## Verdict

Track A: no horizon shows out-of-sample skill over the historical mean. Track B: fails; the live strategy is unchanged.

## Amendment: first run

The first run (21 November 2026) had a defect: the neural network's target was not standardized and its forecasts diverged. Its out-of-sample R² was −1,696% (5 days), −669% (21 days) and −291% (63 days), which dragged the ensemble to −46%, −19% and −6%. Every rule failed in that run too. The tables above are after the fix ([PREREGISTRATION_4.md](PREREGISTRATION_4.md), amendment); a pass appearing only after the fix would be exploratory, not demonstrated.

## Strategy lab

| Strategy | Universe | Sharpe | Sortino | CAGR | Max DD | Since |
|---|---|---|---|---|---|---|
| Crypto trend (live sleeve) | 8 coins, daily (survivorship-biased) | 0.92 | 1.34 | 27.5% | -47.6% | 2019-05-04 |
| Momentum, long-only top 20% | Point-in-time S&P 500, monthly | 0.79 | 1.29 | 14.1% | -19.5% | 2012-01-31 |
| Low volatility, long-only | Point-in-time S&P 500, monthly | 0.76 | 1.22 | 11.4% | -18.7% | 2012-01-31 |
| Bitcoin buy and hold | BTC, daily | 0.75 | 1.09 | 30.8% | -76.6% | 2019-05-04 |
| Multi-factor (momentum + low vol + reversal) | Point-in-time S&P 500, monthly | 0.74 | 1.15 | 12.2% | -21.9% | 2012-01-31 |
| Equal weight S&P 500 (benchmark) | Point-in-time S&P 500, monthly | 0.74 | 1.14 | 13.2% | -26.9% | 2012-01-31 |
| Buy and hold SPY | SPY, daily | 0.61 | 0.86 | 10.1% | -33.7% | 2010-01-04 |
| Volatility targeting (GARCH, 15%) | SPY, daily | 0.60 | 0.83 | 9.7% | -23.8% | 2010-01-04 |
| Mean reversion (RSI-2 dips) | SPY, daily | 0.58 | 0.84 | 5.0% | -14.8% | 2010-01-04 |
| Trend following (200-day average) | SPY, daily | 0.44 | 0.59 | 5.8% | -22.0% | 2010-01-04 |
| Momentum, market-neutral long/short | Point-in-time S&P 500, monthly | 0.07 | 0.10 | 2.2% | -39.8% | 2012-01-31 |
| Short-term reversal, long/short | Point-in-time S&P 500, monthly | -0.12 | -0.18 | -0.2% | -42.6% | 2012-01-31 |
| Pairs trading (distance method) | Today's S&P 100, daily (survivorship-biased) | -0.29 | -0.42 | -1.1% | -16.5% | 2014-01-02 |
