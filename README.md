# PEAD | Quantitative Research Backtester

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB)
![Research](https://img.shields.io/badge/Data-Synthetic%20demo-orange)
![CI](https://github.com/flaviamb11/pead-backtester/actions/workflows/test.yml/badge.svg)

A modular Python research framework for testing post-earnings announcement drift (PEAD): whether stocks continue moving in the direction of their earnings surprise after an announcement. Includes a cost-aware portfolio engine, risk constraints, statistical validation, sensitivity studies, reproducible reports, and an interactive Streamlit dashboard.

> **Research status:** The bundled results use a fictional 30-stock universe, 2015–2024, with 1,200 generated earnings events and deliberately injected drift. No actual S&P 500 prices, earnings data, constituent history, or empirical trading results are included. Historical CSV ingestion is implemented and tested with fictional schema examples. Results are for educational research and are not investment advice.

![Synthetic example: portfolio growth and drawdown](results/demo/performance.png)

## Quick start (Mac / Linux)

Open the project folder in VS Code, then **Terminal → New Terminal**. Python 3.10–3.12 is recommended.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python backtest.py --demo
python -m streamlit run dashboard.py
```

Open http://localhost:8501 if the dashboard does not open automatically. Stop the server with Ctrl+C. Outputs from the CLI are in `results/latest/`. Bundled example research outputs are in `results/demo/`.

Windows PowerShell: create the environment with `py -m venv .venv` and activate with `.\.venv\Scripts\Activate.ps1`. Use the same Python commands after activating.

### Run tests

```bash
python -m unittest discover -s tests -v
```

The suite covers signal timing, overlap, EPS edge cases, direction filters, position limits, daily accounting, costs, gross exposure, borrow fees, missing prices, benchmark coverage, CSV membership, drawdown, HAC regression, repeatability, report export, and an optional Streamlit smoke test. GitHub Actions runs the suite with Python 3.10 and 3.12.

## Research methodology

For announcement \(i\):

```
relative surprise = (actual EPS − expected EPS) / abs(expected EPS)
```

Qualifying positive surprises create long signals; negative surprises create short signals. Defaults are a 5% absolute surprise and at least $0.01 absolute expected EPS. This is relative earnings surprise, not standardized unexpected earnings based on historical forecast-error standard deviation.

1. **Event timing.** Enter at the first trading-session close strictly after the release date, even if the news occurred before that day's open. A position first earns the return from that entry close to the next close. After H close-to-close returns, close the position. A newer qualifying signal overrides the previous signal and restarts its horizon. Final holdings are liquidated on the last available close; terminal holding windows may be shortened.
2. **Allocation.** Equal absolute weights across active signals, subject to 100% gross exposure and 15% maximum position by default. Unallocated capital remains cash; the strategy is not necessarily dollar-neutral. Long-only and short-only modes are available.
3. **Accounting.** Mark existing dollar holdings to market first, charge daily short borrow costs, then rebalance. Transaction costs use actual traded notional relative to pre-trade holdings, including drift. A fixed-point calculation solves post-cost equity so post-trade weights satisfy limits. Cash and collateral earn zero interest; there is no leverage beyond 100% gross.
4. **Metrics.** Calculate cumulative return, CAGR using 252 sessions/year, annualized volatility, Sharpe and Sortino, drawdown from running peak including initial capital, Calmar, fraction of positive-return days (including flat days), gross exposure, and turnover. The risk-free assumption affects excess-return statistics only.
5. **Validation.** Compare 5, 10, 20, and 60 sessions. Report full sample plus chronological development and holdout subsamples (default 70/30). Parameters are fixed; no selection or tuning occurs. The portfolio path is continuous across the split, so existing positions can cross the boundary. The holdout is illustrative, not an untouched test after exploration.
6. **Inference.** Estimate daily mean excess returns or a one-benchmark excess-return regression using OLS. Report annualized arithmetic intercept, beta when available, Newey–West Bartlett-kernel covariance with holding-period lags, asymptotic two-sided p-values and approximate 95% confidence intervals. Fewer than 30 observations or rank-deficient regressions produce unavailable inference. No correction for multiple testing.
7. **Sensitivity.** Sweep surprise thresholds (3%, 5%, 10% plus configured value) and transaction costs (0, 10, 25 bps plus configured value) for the primary horizon. This is full-sample exploratory analysis.

### Synthetic demonstration (default configuration)

| Holding period | Total return | Annualized return | Sharpe | Max drawdown |
| --- | ---: | ---: | ---: | ---: |
| 5 days | 9.48% | 0.88% | 0.19 | -16.76% |
| 10 days | 18.62% | 1.66% | 0.31 | -15.64% |
| 20 days | 76.65% | 5.65% | 0.99 | -10.82% |
| 60 days | 32.07% | 2.72% | 0.62 | -11.74% |
| Fictional equal-weight benchmark | 55.72% | 4.37% | 1.00 | -10.13% |

The demo retains the original prototype's deterministic data generator. Returns differ from version 1 because the new engine models drift-adjusted turnover, position caps, short borrow fees, and ending liquidation. The simulated benchmark is a daily rebalanced equal-weight average of fictional securities before costs. The 20-day strategy is not evidence of real-market performance.

![Synthetic robustness example](results/demo/sensitivity.png)

To remove the artificial drift and inspect the result using the same random seed:

```bash
python backtest.py --demo --no-drift --holding 20 --skip-sensitivity --output results/no_drift
```

## Historical CSV ingestion

See [data/README.md](data/README.md) for schemas, membership intervals, and bias controls. Obtain appropriately licensed point-in-time data separately.

```bash
python backtest.py \
  --prices data/private/prices.csv \
  --earnings data/private/earnings.csv \
  --benchmark data/private/benchmark.csv \
  --membership data/private/membership.csv \
  --holding 5 10 20 60 --cost-bps 10 --borrow-bps 100 \
  --threshold 0.05 --position-limit 0.15 \
  --output results/latest
```

Benchmark and membership files are optional. Without dated membership, the supplied events define the universe and survivorship bias is not controlled. The optional membership filter checks eligibility at announcement date. Adjusted prices must reflect the relevant corporate actions, and active missing prices fail closed. The engine cannot represent zero-price delistings and needs additional return-based handling for complete losses. See data documentation before making empirical claims.

Exercise this input path with the included fictional schema examples:

```bash
python backtest.py --prices data/example_prices.csv --earnings data/example_earnings.csv --benchmark data/example_benchmark.csv --membership data/example_membership.csv --holding 5 20 --skip-sensitivity
```

## Software architecture

| Module | Responsibility |
| --- | --- |
| `pead/config.py` | Immutable configuration and parameter validation |
| `pead/data.py` | CSV ingestion, validation, membership filtering, synthetic generator |
| `pead/signals.py` | Event timing and directional signal generation |
| `pead/risk.py` | Target weighting and exposure limits |
| `pead/engine.py` | Self-financing simulation, accounting, drift, turnover and borrow costs |
| `pead/metrics.py` | Risk-adjusted performance and HAC inference |
| `pead/research.py` | Horizon comparison, chronological validation and parameter grid |
| `pead/report.py` | CSV outputs, provenance manifest and Matplotlib charts |
| `pead/cli.py`, `backtest.py` | Command-line entry points |
| `dashboard.py` | Streamlit front end using the same research engine |
| `tests/` | Deterministic unit and integration tests |
| `.github/workflows/test.yml` | Continuous integration |

Public class APIs include `MarketData`, `BacktestConfig`, `EarningsSignal`, `ExposurePolicy`, `Backtester`, and `ResearchStudy`. The CLI and dashboard share these classes.

## Results and interpretation

Each run exports metrics, equity paths, daily returns, risk exposures, daily turnover/costs, qualifying signal records, target weights, validation and sensitivity tables, charts, and configuration/provenance metadata. Event logs show scheduled entries and exits, not individual executed trade-level P&L; overlapping signals may replace the logged schedule.

Important limitations include nonstationarity, correlated events, omitted risk factors, repeated parameter comparisons, potential look-ahead in vendor inputs, survivorship and delisting bias, simplified borrow costs, lack of intraday execution, market impact, borrow availability, and margin rules. No hypothesis test establishes causality or guarantees profitable trading. Benchmark alpha is a descriptive single-factor intercept, not multifactor abnormal performance.

## Deploy a demo for recruiters

1. Push the project to [flaviamb11/pead-backtester](https://github.com/flaviamb11/pead-backtester).
2. Open [Streamlit Community Cloud](https://share.streamlit.io/) and sign in with GitHub.
3. Create an app from the repository, branch `main`, with main file `dashboard.py`. Requirements are defined in `requirements.txt`.
4. Check the deployed interface, then link the actual public app URL and GitHub repository from your résumé. Keep synthetic-data disclosures visible. Do not upload confidential or licensed data to a public app.

The repository can also be installed as a package with `python -m pip install -e ".[dashboard]"` and executed with `pead-backtest --demo`.

## Suggested interview discussion

Explain why next-session execution prevents same-day look-ahead, how short borrow costs and price drift affect turnover, why overlapping event signals require a policy, and why a synthetic experiment cannot establish a real trading edge. Discuss what historical data and additional robustness tests would be necessary next.
