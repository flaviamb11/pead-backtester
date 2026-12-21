"""Position and portfolio exposure limits."""
import pandas as pd
from .config import BacktestConfig

class ExposurePolicy:
    """Equal absolute allocation, capped per position; residual exposure stays in cash."""
    def __init__(self, config: BacktestConfig) -> None:
        self.config = config

    def allocate(self, signals: pd.DataFrame) -> pd.DataFrame:
        count = signals.abs().sum(axis=1).replace(0, 1)
        allocation = (self.config.gross_limit/count).clip(upper=self.config.position_limit)
        return signals.mul(allocation, axis=0)
