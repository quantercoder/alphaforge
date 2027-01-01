# Research report 4: multi-model forecasting

Generated 2027-01-01 by `python -m alphaforge.lab`. Rules committed before the run: [PREREGISTRATION_4.md](PREREGISTRATION_4.md).

## Track A: SPY

Weekly forecasts out of sample from January 2014; each model refitted every January on data whose target ended before it.

### 5 trading days

| Model | Out-of-sample R² | DM p | Hit rate | RMSE |
|---|---|---|---|---|
| Historical mean | +0.00% |  | 57.2% | 0.0172 |
| Ridge regression | -98.77% | 1.00 | 55.8% | 0.0243 |
| Random forest | +2.67% | 0.08 | 56.1% | 0.0170 |
| Gradient boosting | -12.11% | 0.98 | 54.6% | 0.0183 |
| Neural network | -1610.56% | 1.00 | 51.3% | 0.0713 |
| ARIMA(p,1,0) | +1.06% | 0.07 | 57.0% | 0.0172 |
| Momentum rule | -0.67% | 0.90 | 48.7% | 0.0173 |
| Ensemble | -28.82% | 0.97 | 57.0% | 0.0196 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| Out-of-sample R² above 0 and Diebold-Mariano p < 0.05 | **fail** | R² -28.82%, DM p 0.97 |
| Hit rate above 50%, binomial p < 0.05 | pass | 57.0% of 626 forecasts (626 independent), p 0.00 |

### 21 trading days

| Model | Out-of-sample R² | DM p | Hit rate | RMSE |
|---|---|---|---|---|
| Historical mean | +0.00% |  | 65.9% | 0.0383 |
| Ridge regression | -427.39% | 1.00 | 55.9% | 0.0880 |
| Random forest | -4.76% | 0.96 | 59.5% | 0.0392 |
| Gradient boosting | -53.60% | 1.00 | 55.1% | 0.0475 |
| Neural network | -1858.76% | 0.96 | 53.5% | 0.1695 |
| ARIMA(p,1,0) | +0.44% | 0.25 | 65.9% | 0.0382 |
| Momentum rule | -2.13% | 0.92 | 55.9% | 0.0387 |
| Ensemble | -35.11% | 1.00 | 59.9% | 0.0445 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| Out-of-sample R² above 0 and Diebold-Mariano p < 0.05 | **fail** | R² -35.11%, DM p 1.00 |
| Hit rate above 50%, binomial p < 0.05 | pass | 59.9% of 624 forecasts (148 independent), p 0.01 |

### 63 trading days

| Model | Out-of-sample R² | DM p | Hit rate | RMSE |
|---|---|---|---|---|
| Historical mean | +0.00% |  | 72.5% | 0.0619 |
| Ridge regression | -810.07% | 0.98 | 63.8% | 0.1868 |
| Random forest | -13.62% | 0.97 | 62.1% | 0.0660 |
| Gradient boosting | -80.07% | 1.00 | 57.1% | 0.0831 |
| Neural network | -137.73% | 1.00 | 56.3% | 0.0955 |
| ARIMA(p,1,0) | +1.88% | 0.18 | 72.5% | 0.0613 |
| Momentum rule | -4.36% | 0.91 | 61.7% | 0.0632 |
| Ensemble | -37.72% | 1.00 | 62.6% | 0.0727 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| Out-of-sample R² above 0 and Diebold-Mariano p < 0.05 | **fail** | R² -37.72%, DM p 1.00 |
| Hit rate above 50%, binomial p < 0.05 | pass | 62.6% of 618 forecasts (49 independent), p 0.04 |

## Track B: point-in-time S&P 500 cross-section

| Model | Rank IC | IC t | Top 20% vs equal weight, IR | t |
|---|---|---|---|---|
| Ridge regression | -0.008 | -0.5 | -0.03 | -0.1 |
| Random forest | -0.006 | -0.4 | +0.06 | +0.2 |
| Gradient boosting | -0.007 | -0.5 | +0.06 | +0.2 |
| Neural network | +0.009 | +0.9 | +0.22 | +0.7 |
| Momentum rule | -0.009 | -0.5 | -0.03 | -0.1 |
| Ensemble | -0.002 | -0.1 | +0.10 | +0.3 |

| Rule (ensemble) | Result | Evidence |
|---|---|---|
| 1. Signal | **fail** | IC -0.002, t -0.1 |
| 2. Edge vs equal weight | **fail** | IR +0.10, t +0.3 over 10.9 years |
| 3. Deflated | **fail** | 6% after 33 trials |
| 4. Stability | pass | 2016–19 -0.13, 2020–22 +0.09, 2023–now +0.23 |
| 5. Breadth | **fail** | liquid +0.21, less liquid -0.09 |
| 6. Coverage | **fail** | 83.6% of member-months priced |

## Verdict

Track A: no horizon shows out-of-sample skill over the historical mean. Track B: fails; the live strategy is unchanged.

## Amendment: first run

The first run (21 November 2026) had a defect: the neural network's target was not standardized and its forecasts diverged. Its out-of-sample R² was −1,696% (5 days), −669% (21 days) and −291% (63 days), which dragged the ensemble to −46%, −19% and −6%. Every rule failed in that run too. The tables above are after the fix ([PREREGISTRATION_4.md](PREREGISTRATION_4.md), amendment); a pass appearing only after the fix would be exploratory, not demonstrated.

## Strategy lab

| Strategy | Universe | Sharpe | Sortino | CAGR | Max DD | Since |
|---|---|---|---|---|---|---|
| Crypto trend (live sleeve) | 8 coins, daily (survivorship-biased) | 0.92 | 1.34 | 27.4% | -47.6% | 2019-05-04 |
| Momentum, long-only top 20% | Point-in-time S&P 500, monthly | 0.79 | 1.28 | 14.0% | -19.9% | 2012-01-31 |
| Bitcoin buy and hold | BTC, daily | 0.77 | 1.12 | 32.3% | -76.6% | 2019-05-04 |
| Low volatility, long-only | Point-in-time S&P 500, monthly | 0.76 | 1.22 | 11.4% | -18.7% | 2012-01-31 |
| Multi-factor (momentum + low vol + reversal) | Point-in-time S&P 500, monthly | 0.74 | 1.16 | 12.2% | -21.8% | 2012-01-31 |
| Equal weight S&P 500 (benchmark) | Point-in-time S&P 500, monthly | 0.73 | 1.13 | 13.1% | -27.0% | 2012-01-31 |
| Buy and hold SPY | SPY, daily | 0.61 | 0.86 | 10.1% | -33.7% | 2010-01-04 |
| Volatility targeting (GARCH, 15%) | SPY, daily | 0.60 | 0.82 | 9.7% | -23.8% | 2010-01-04 |
| Mean reversion (RSI-2 dips) | SPY, daily | 0.58 | 0.84 | 5.0% | -14.8% | 2010-01-04 |
| Trend following (200-day average) | SPY, daily | 0.44 | 0.59 | 5.8% | -22.0% | 2010-01-04 |
| Momentum, market-neutral long/short | Point-in-time S&P 500, monthly | 0.07 | 0.09 | 2.1% | -40.0% | 2012-01-31 |
| Short-term reversal, long/short | Point-in-time S&P 500, monthly | -0.13 | -0.18 | -0.2% | -42.3% | 2012-01-31 |
| Pairs trading (distance method) | Today's S&P 100, daily (survivorship-biased) | -0.29 | -0.42 | -1.1% | -16.5% | 2014-01-02 |
