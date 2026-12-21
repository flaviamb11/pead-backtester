"""Performance metrics and heteroskedasticity/autocorrelation-robust inference."""
import numpy as np
import pandas as pd
from scipy.stats import norm

def drawdown(equity: pd.Series) -> pd.Series:
    """Fractional loss from running peak including starting capital of one."""
    return equity/equity.cummax().clip(lower=1)-1

def performance(returns: pd.Series, risk_free_annual: float = 0.) -> dict[str, float]:
    """Annualize at 252 sessions; Sharpe uses arithmetic excess returns."""
    r = returns.astype(float)
    if len(r) < 2 or not np.isfinite(r).all() or (r <= -1).any():
        raise ValueError("Performance requires at least two finite returns above -100%.")
    eq = (1+r).cumprod()
    growth = float(eq.iloc[-1])
    vol = r.std(ddof=1)*np.sqrt(252)
    daily_rf = (1+risk_free_annual)**(1/252)-1
    excess = r-daily_rf
    downside = np.sqrt(np.mean(np.minimum(excess, 0)**2))*np.sqrt(252)
    dd = float(drawdown(eq).min())
    cagr = growth**(252/len(r))-1
    return {"total_return": growth-1, "annualized_return": cagr,
            "annualized_volatility": float(vol),
            "sharpe": float(excess.mean()*252/vol) if vol > 0 else np.nan,
            "sortino": float(excess.mean()*252/downside) if downside > 0 else np.nan,
            "max_drawdown": dd, "calmar": cagr/abs(dd) if dd < 0 else np.nan,
            "positive_day_rate": float((r > 0).mean())}

def hac_regression(returns: pd.Series, benchmark: pd.Series | None = None,
                   lags: int = 20, risk_free_annual: float = 0.) -> dict[str, float]:
    """OLS intercept with Bartlett-kernel Newey-West covariance and normal inference.

    With a benchmark, regress excess strategy returns on excess benchmark returns.
    Without one, test mean excess daily return. This is descriptive model-based inference.
    """
    frame = returns.rename("strategy").to_frame()
    if benchmark is not None:
        frame = frame.join(benchmark.rename("market"), how="inner")
    frame = frame.dropna()
    n = len(frame)
    rf = (1+risk_free_annual)**(1/252)-1
    lag = min(max(0, int(lags)), n-1)
    y = frame.strategy.to_numpy()-rf
    x = np.ones((n, 1)) if benchmark is None else np.column_stack([np.ones(n), frame.market.to_numpy()-rf])
    if n < max(30, x.shape[1]+2) or np.linalg.matrix_rank(x) < x.shape[1]:
        return {"n": n, "lags": lag, "annualized_intercept": np.nan, "beta": np.nan,
                "t_stat": np.nan, "p_value": np.nan, "ci_low": np.nan, "ci_high": np.nan}
    inv = np.linalg.inv(x.T@x)
    coef = inv@x.T@y
    residual = y-x@coef
    z = x*residual[:, None]
    meat = z.T@z
    for j in range(1, lag+1):
        gamma = z[j:].T@z[:-j]
        meat += (1-j/(lag+1))*(gamma+gamma.T)
    cov = inv@meat@inv*n/(n-x.shape[1])
    se = np.sqrt(max(0., cov[0,0]))
    t = coef[0]/se if se > 1e-15 else np.nan
    return {"n": n, "lags": lag, "annualized_intercept": float(coef[0]*252),
            "beta": float(coef[1]) if len(coef)>1 else np.nan,
            "t_stat": float(t), "p_value": float(2*norm.sf(abs(t))),
            "ci_low": float((coef[0]-1.96*se)*252), "ci_high": float((coef[0]+1.96*se)*252)}
