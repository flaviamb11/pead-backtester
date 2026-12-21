"""Event-driven signal generation with conservative close-to-close timing."""
import numpy as np
import pandas as pd
from .config import BacktestConfig
from .data import MarketData

class EarningsSignal:
    """Create target directional positions known by each trading session close."""

    def __init__(self, config: BacktestConfig) -> None:
        self.config = config

    def generate(self, data: MarketData) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Enter strictly after announcement date; newer qualifying signals reset holding."""
        cfg = self.config
        dates = data.prices.index
        targets = pd.DataFrame(0., index=dates, columns=data.prices.columns)
        records = []
        for event in data.earnings.itertuples(index=False):
            if abs(event.expected_eps) < cfg.min_expected_eps:
                continue
            surprise = (event.actual_eps-event.expected_eps)/abs(event.expected_eps)
            if abs(surprise) < cfg.threshold:
                continue
            side = float(np.sign(surprise))
            if (cfg.mode == "long-only" and side < 0) or (cfg.mode == "short-only" and side > 0):
                continue
            start = dates.searchsorted(event.date, side="right")
            if start >= len(dates)-1:
                continue
            end = min(start+cfg.holding, len(dates)-1)
            j = targets.columns.get_loc(event.ticker)
            targets.iloc[start:end, j] = side
            # An opposite overlapping qualifying signal replaces earlier direction.
            records.append((event.date, event.ticker, surprise, side, dates[start], dates[end]))
        return targets, pd.DataFrame(records, columns=["announcement", "ticker", "surprise",
                              "direction", "entry_close", "scheduled_exit_close"])
