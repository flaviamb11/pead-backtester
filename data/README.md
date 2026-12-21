# Data contract

Historical source files are provided by the researcher. No real S&P 500 data is distributed here. The included tiny CSVs are fictional schema examples, unsuitable for empirical conclusions. Keep licensed/private exports in `data/private/` (ignored by Git).

| File | Required fields | Description |
| --- | --- | --- |
| prices.csv | date, TICKER1, TICKER2, ... | Daily adjusted close, wide format, one row per common exchange trading session. Positive numeric prices; blank cells allowed only outside active holdings and entries. |
| earnings.csv | date, ticker, actual_eps, expected_eps | Actual public release calendar date in exchange-local time; actual EPS and genuinely pre-release consensus EPS on the same accounting basis and currency. |
| benchmark.csv | date, adjusted_close | Optional total-return-adjusted benchmark with complete coverage of price dates. |
| membership.csv | ticker, start_date, end_date | Optional inclusive membership intervals. Events are screened on announcement date. End dates should be explicit. |

Dates use ISO YYYY-MM-DD. Tickers are normalized to uppercase. Duplicate dates, duplicate ticker/date events, unknown event tickers, missing EPS, and invalid prices fail validation. Events outside the price date range are excluded. Use permanent identifiers in place of tickers where possible to avoid ticker recycling; the reader treats price column labels and event identifiers as strings.

## Historical data workflow

1. Export adjusted daily closing data across the historical index universe, including entrants and exits, from a licensed source.
2. Export actual earnings release dates and consensus EPS estimates observed before release. Do not use estimates revised after release or retrospectively restated actuals.
3. Build dated membership intervals and map earnings, prices, and intervals to stable instrument identifiers.
4. Use the actual exchange calendar, ensure adjusted close series represent dividends and splits consistently, and verify terminal/delisting returns. This engine rejects missing active prices and zero/negative prices; complete-loss delistings and special corporate actions require an explicit return-based extension. Do not impute missing held prices or silently discard failed firms.
5. Run the CLI with the historical files and inspect the event log and manifest. Report the sample coverage and any exclusions separately.

Institutional sources to investigate include CRSP for historical prices and universe membership and I/B/E/S for point-in-time earnings data. Access and licensing are not assumed. CSV transformation is the responsibility of the data provider/researcher. Do not commit vendor data to a public repository.

The membership filter restricts new signals to eligible announcement-date membership. Positions may remain open for their scheduled holding window after a constituent exits. No automatic index reconstruction, delisting-return imputation, factor data, or vendor API is included.
