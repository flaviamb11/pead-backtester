"""CSV ingestion, point-in-time eligibility, and deterministic synthetic data."""
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, TextIO
import numpy as np
import pandas as pd

CSV = str | Path | BinaryIO | TextIO
EVENT_COLUMNS = ["date", "ticker", "actual_eps", "expected_eps"]

def _dates(values) -> pd.DatetimeIndex:
    d = pd.DatetimeIndex(pd.to_datetime(values, errors="raise"))
    if d.tz is not None or d.isna().any() or (d != d.normalize()).any():
        raise ValueError("Use calendar dates (YYYY-MM-DD), without times or timezones.")
    return d

def _price_frame(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    frame.index = _dates(frame.index)
    frame.columns = frame.columns.astype(str).str.strip().str.upper()
    if not frame.index.is_unique or not frame.columns.is_unique or len(frame) < 2 or not len(frame.columns):
        raise ValueError("Prices require unique dates, unique tickers, and at least two sessions.")
    frame = frame.sort_index().apply(pd.to_numeric, errors="raise")
    vals = frame.to_numpy(dtype=float)
    if np.isinf(vals).any() or (vals[np.isfinite(vals)] <= 0).any() or frame.isna().all(axis=0).any():
        raise ValueError("Observed prices must be finite and strictly positive. Empty ticker columns are invalid.")
    return frame

@dataclass
class MarketData:
    """Validated adjusted closes, earnings announcements and optional benchmark."""
    prices: pd.DataFrame
    earnings: pd.DataFrame
    benchmark: pd.Series | None = None
    source: str = "USER-SUPPLIED CSV DATA (unverified; may be illustrative)"
    excluded_events: int = 0

    def __post_init__(self) -> None:
        self.prices = _price_frame(self.prices)
        missing = set(EVENT_COLUMNS) - set(self.earnings.columns)
        if missing:
            raise ValueError(f"Missing earnings columns: {sorted(missing)}")
        e = self.earnings[EVENT_COLUMNS].copy()
        e["date"] = _dates(e["date"])
        if e["ticker"].isna().any():
            raise ValueError("Missing earnings ticker.")
        e["ticker"] = e["ticker"].astype(str).str.strip().str.upper()
        for col in ["actual_eps", "expected_eps"]:
            e[col] = pd.to_numeric(e[col], errors="raise")
        if not np.isfinite(e[["actual_eps", "expected_eps"]].to_numpy()).all():
            raise ValueError("EPS values must be finite; remove events with missing estimates explicitly.")
        if e.duplicated(["date", "ticker"]).any():
            raise ValueError("Duplicate earnings events per ticker/date.")
        unknown = set(e.ticker) - set(self.prices.columns)
        if unknown:
            raise ValueError(f"Event tickers absent from prices: {sorted(unknown)[:10]}")
        valid = e.date.between(self.prices.index[0], self.prices.index[-1])
        self.excluded_events += int((~valid).sum())
        self.earnings = e[valid].sort_values(["date", "ticker"]).reset_index(drop=True)
        if self.benchmark is not None:
            b = _price_frame(self.benchmark.to_frame("benchmark")).iloc[:, 0].reindex(self.prices.index)
            if b.isna().any():
                raise ValueError("Benchmark must cover every price session.")
            self.benchmark = b

    @classmethod
    def from_csv(cls, prices: CSV, earnings: CSV, benchmark: CSV | None = None,
                 membership: CSV | None = None) -> "MarketData":
        """Load original wide-price schema; optionally screen events by dated membership intervals."""
        p = pd.read_csv(prices, index_col=0)
        e = pd.read_csv(earnings, dtype={"ticker": str})
        b = None
        if benchmark is not None:
            raw = pd.read_csv(benchmark, index_col=0)
            if raw.shape[1] != 1:
                raise ValueError("Benchmark CSV must have one adjusted-close column.")
            b = raw.iloc[:, 0]
        data = cls(p, e, b)
        if membership is not None:
            m = pd.read_csv(membership, dtype={"ticker": str})
            if not {"ticker", "start_date", "end_date"} <= set(m.columns):
                raise ValueError("Membership requires ticker,start_date,end_date (inclusive).")
            m["ticker"] = m["ticker"].astype(str).str.strip().str.upper()
            m["start_date"] = _dates(m.start_date)
            m["end_date"] = _dates(m.end_date)
            if (m.start_date > m.end_date).any():
                raise ValueError("Membership interval ends before it starts.")
            filtered = data.earnings.merge(m, on="ticker", how="left")
            eligible = filtered[filtered.date.between(filtered.start_date, filtered.end_date)][EVENT_COLUMNS].drop_duplicates()
            data.excluded_events += len(data.earnings) - len(eligible)
            data.earnings = eligible.sort_values(["date", "ticker"]).reset_index(drop=True)
            data.source += " | membership screened at announcement"
        return data

    @classmethod
    def synthetic(cls, seed: int = 42, drift: float = .0005) -> "MarketData":
        """Reproduce original 30-symbol, ten-year simulation; optionally remove injected drift."""
        rng = np.random.default_rng(seed)
        dates = pd.bdate_range("2015-01-01", "2024-12-31")
        tickers = [f"S{i:02}" for i in range(30)]
        r = rng.normal(.0002, .015, (len(dates), len(tickers)))
        events = []
        for j, ticker in enumerate(tickers):
            for i in range(30+j, len(dates)-65, 63):
                surprise = rng.choice([-1, 1]) * rng.uniform(.06, .25)
                events.append((dates[i], ticker, 1+surprise, 1))
                r[i+2:i+22, j] += np.sign(surprise)*drift
        prices = pd.DataFrame(100*np.cumprod(1+r, axis=0), index=dates, columns=tickers)
        benchmark = (1+prices.pct_change(fill_method=None).mean(axis=1).fillna(0)).cumprod()*100
        label = f"SYNTHETIC DEMO | seed={seed}, injected daily drift={drift:.5f}"
        return cls(prices, pd.DataFrame(events, columns=EVENT_COLUMNS), benchmark, label)
