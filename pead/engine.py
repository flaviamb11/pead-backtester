"""Close-to-close self-financing portfolio simulation."""
from dataclasses import dataclass
import numpy as np
import pandas as pd
from .config import BacktestConfig
from .data import MarketData
from .signals import EarningsSignal
from .risk import ExposurePolicy

@dataclass
class BacktestResult:
    """Daily accounting, post-trade weights, and qualifying event log."""
    config: BacktestConfig
    daily: pd.DataFrame
    weights: pd.DataFrame
    events: pd.DataFrame

class Backtester:
    """Mark existing holdings to market, charge financing, and rebalance at the close."""

    def __init__(self, config: BacktestConfig) -> None:
        self.config = config

    def run(self, data: MarketData) -> BacktestResult:
        """Simulate starting at $1, applying costs to actual drift-adjusted traded notional."""
        direction, events = EarningsSignal(self.config).generate(data)
        target = ExposurePolicy(self.config).allocate(direction)
        # Liquidate at final close; no new signals can enter on that session.
        target.iloc[-1] = 0.
        prices = data.prices.to_numpy(dtype=float)
        r = data.prices.pct_change(fill_method=None).to_numpy(dtype=float)
        weights = target.to_numpy(dtype=float)
        holdings = np.zeros(prices.shape[1])
        equity = 1.
        rows = []
        c = self.config.cost_bps/10000
        borrow_rate = self.config.borrow_bps_annual/10000/252
        for i, date in enumerate(data.prices.index):
            prev = equity
            active = holdings != 0
            desired = weights[i]
            if np.any(active & ~np.isfinite(r[i])) or np.any((desired != 0) & ~np.isfinite(prices[i])):
                raise ValueError(f"Missing price during holding or entry on {date.date()}; resolve coverage/delisting.")
            pnl = float(np.dot(holdings[active], r[i, active]))
            borrow = float(np.maximum(-holdings, 0).sum()*borrow_rate)
            marked = holdings.copy()
            marked[active] *= 1+r[i, active]
            before = equity+pnl-borrow
            if not np.isfinite(before) or before <= 0:
                raise ValueError(f"Portfolio insolvent on {date.date()}.")
            # Solve E_post = E_pre - c*sum(|E_post*w_target - marked holdings|).
            # Gross <= 1 and c <= .1 imply contraction; this keeps post-cost limits exact.
            equity = before
            for _ in range(100):
                traded = float(np.abs(equity*desired-marked).sum())
                new_equity = before-c*traded
                if abs(new_equity-equity) <= 1e-13*before:
                    equity = new_equity
                    break
                equity = new_equity
            if equity <= 0:
                raise ValueError(f"Trading costs exhaust portfolio on {date.date()}.")
            holdings = equity*desired
            traded = float(np.abs(holdings-marked).sum())
            rows.append((equity, equity/prev-1, pnl/prev, c*traded/prev,
                         borrow/prev, traded/prev, np.abs(desired).sum(), desired.sum(),
                         int((desired != 0).sum())))
        daily = pd.DataFrame(rows, index=data.prices.index, columns=["equity", "net_return",
            "gross_return", "transaction_cost", "borrow_cost", "turnover", "gross_exposure",
            "net_exposure", "active_positions"])
        return BacktestResult(self.config, daily, target, events)
