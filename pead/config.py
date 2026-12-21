"""Validated strategy and simulation parameters."""
from dataclasses import dataclass
from typing import Literal
import math

@dataclass(frozen=True)
class BacktestConfig:
    """All costs and limits are applied independently for each strategy run."""
    holding: int = 20
    threshold: float = .05
    min_expected_eps: float = .01
    cost_bps: float = 10
    borrow_bps_annual: float = 100
    gross_limit: float = 1.0
    position_limit: float = .15
    mode: Literal["long-short", "long-only", "short-only"] = "long-short"
    risk_free_annual: float = 0.0

    def __post_init__(self) -> None:
        values = (self.threshold, self.min_expected_eps, self.cost_bps,
                  self.borrow_bps_annual, self.gross_limit, self.position_limit,
                  self.risk_free_annual)
        if not all(math.isfinite(x) for x in values):
            raise ValueError("Parameters must be finite.")
        if not isinstance(self.holding, int) or self.holding < 1:
            raise ValueError("Holding period must be a positive integer.")
        if self.threshold <= 0 or self.min_expected_eps <= 0:
            raise ValueError("Surprise threshold and minimum absolute expected EPS must be positive.")
        if not 0 <= self.cost_bps <= 1000 or not 0 <= self.borrow_bps_annual <= 10000:
            raise ValueError("Invalid transaction or annual borrow cost.")
        if not 0 < self.position_limit <= self.gross_limit <= 1:
            raise ValueError("Require 0 < position cap <= gross cap <= 100%.")
        if self.mode not in ("long-short", "long-only", "short-only") or self.risk_free_annual <= -1:
            raise ValueError("Invalid direction mode or risk-free rate.")
