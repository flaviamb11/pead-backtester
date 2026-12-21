"""Strategy comparison, chronological holdout, and sensitivity analysis."""
from dataclasses import dataclass, replace
import pandas as pd
from .config import BacktestConfig
from .data import MarketData
from .engine import Backtester, BacktestResult
from .metrics import performance, hac_regression

@dataclass
class ResearchResult:
    """All generated research tables and daily results."""
    source: str
    runs: dict[str, BacktestResult]
    returns: pd.DataFrame
    equity: pd.DataFrame
    metrics: pd.DataFrame
    validation: pd.DataFrame
    split_date: str
    sensitivity: pd.DataFrame

class ResearchStudy:
    """Evaluate parameter choices with shared data and continuous portfolio paths."""

    def __init__(self, config: BacktestConfig, horizons: tuple[int, ...] = (5,10,20,60),
                 train_fraction: float = .7) -> None:
        if not horizons or not .1 <= train_fraction <= .9:
            raise ValueError("Select horizons and a training fraction between 10% and 90%.")
        self.config = config
        self.horizons = tuple(dict.fromkeys(horizons))
        self.train_fraction = train_fraction

    def run(self, data: MarketData, sensitivity: bool = True) -> ResearchResult:
        """Compare horizons, test a chronological 70/30 (default) holdout, and sweep costs."""
        runs = {f"PEAD_{h}D": Backtester(replace(self.config, holding=h)).run(data) for h in self.horizons}
        returns = pd.DataFrame({name: run.daily.net_return for name, run in runs.items()})
        # First session is the starting mark for both strategies and benchmark.
        if data.benchmark is not None:
            returns["Benchmark"] = data.benchmark.pct_change(fill_method=None).fillna(0)
        returns = returns.iloc[1:]
        if len(returns) < 4:
            raise ValueError("Research comparison needs at least five price sessions.")
        equity = (1+returns).cumprod()
        metrics = pd.DataFrame({name: performance(returns[name], self.config.risk_free_annual)
                                for name in returns}).T
        for name, run in runs.items():
            metrics.loc[name, "mean_gross_exposure"] = run.daily.gross_exposure.iloc[1:].mean()
            metrics.loc[name, "annualized_turnover"] = run.daily.turnover.iloc[1:].mean()*252
            metrics.loc[name, "event_count"] = len(run.events)
        idx = max(2, min(len(returns)-2, int(len(returns)*self.train_fraction)))
        benchmark = returns.get("Benchmark")
        rows = []
        for name, run in runs.items():
            for period, subset in [("Full", returns), ("Development", returns.iloc[:idx]), ("Holdout", returns.iloc[idx:])]:
                r = subset[name]
                b = benchmark.loc[r.index] if benchmark is not None else None
                stats = hac_regression(r, b, lags=run.config.holding, risk_free_annual=self.config.risk_free_annual)
                rows.append({"strategy":name, "period":period, "start":str(r.index[0].date()),
                             "end":str(r.index[-1].date()), **performance(r, self.config.risk_free_annual), **stats})
        sweep = []
        if sensitivity:
            # Predefined sensitivity grid for primary horizon; no parameter selection.
            for threshold in sorted({.03, .05, .10, self.config.threshold}):
                for cost in sorted({0., 10., 25., self.config.cost_bps}):
                    cfg = replace(self.config, threshold=threshold, cost_bps=cost)
                    r = Backtester(cfg).run(data).daily.net_return.iloc[1:]
                    sweep.append({"holding":cfg.holding, "threshold":threshold, "cost_bps":cost,
                                  **performance(r, self.config.risk_free_annual)})
        return ResearchResult(data.source, runs, returns, equity, metrics, pd.DataFrame(rows),
                              str(returns.index[idx].date()), pd.DataFrame(sweep))
