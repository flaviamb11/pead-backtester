"""Interactive research dashboard. Run with python -m streamlit run dashboard.py."""
import numpy as np
import pandas as pd
import streamlit as st
from pead.config import BacktestConfig
from pead.data import MarketData
from pead.research import ResearchStudy
from pead.metrics import drawdown

st.set_page_config(page_title="PEAD | Quantitative Research", page_icon="📈", layout="wide")
st.title("Post-earnings announcement drift")
st.caption("SYSTEMATIC EQUITIES RESEARCH  /  PYTHON BACKTESTING FRAMEWORK")
st.markdown("[View code and methodology on GitHub ↗](https://github.com/flaviamb11/pead-backtester#readme)")
with st.sidebar:
    st.header("Data and strategy")
    mode = st.radio("Data source", ["Synthetic demo", "Historical CSV upload"])
    seed = 42
    inject = True
    if mode == "Synthetic demo":
        seed = st.number_input("Random seed", min_value=0, max_value=100000, value=42)
        inject = st.checkbox("Inject simulated earnings drift", value=True)
    else:
        prices_file = st.file_uploader("Adjusted prices", type="csv")
        earnings_file = st.file_uploader("Earnings announcements", type="csv")
        benchmark_file = st.file_uploader("Benchmark (optional)", type="csv")
        membership_file = st.file_uploader("Dated membership (optional)", type="csv")
    horizons = st.multiselect("Holding periods (sessions)", [5,10,20,40,60], default=[5,10,20,60])
    primary = st.selectbox("Sensitivity horizon", horizons or [20], index=(horizons.index(20) if 20 in horizons else 0))
    threshold = st.slider("Minimum EPS surprise (%)",1,30,5)/100
    direction = st.selectbox("Position direction", ["long-short","long-only","short-only"])
    cost = st.slider("Trading cost (bps per traded dollar)",0,100,10)
    borrow = st.slider("Annual short borrow cost (bps)",0,1000,100,step=25)
    gross = st.slider("Maximum gross exposure (%)",10,100,100)/100
    cap = st.slider("Maximum position (%)",1,int(gross*100),min(15,int(gross*100)))/100
    rf = st.number_input("Annual risk-free rate (%)",value=0.,step=.25,min_value=-10.,max_value=20.)/100
    train = st.slider("Development sample (%)",50,90,70)/100
    sweep = st.checkbox("Run sensitivity grid", value=False)

def run_study(data: MarketData, config: BacktestConfig, holding: tuple[int,...], split: float, grid: bool):
    return ResearchStudy(config,holding,split).run(data, sensitivity=grid)

try:
    if mode == "Synthetic demo":
        data = MarketData.synthetic(int(seed),.0005 if inject else 0.)
        st.warning("Synthetic data · 30 fictional securities across 2015–2024. No actual S&P 500 constituents or market returns are included. " +
                   ("The generator deliberately injects earnings drift." if inject else "Injected drift is disabled."))
    else:
        if prices_file is None or earnings_file is None:
            st.info("Upload wide adjusted-price CSV and earnings CSV (date, ticker, actual_eps, expected_eps). See the data documentation.")
            st.stop()
        data = MarketData.from_csv(prices_file,earnings_file,benchmark_file,membership_file)
        st.warning("User-supplied CSV data (may be illustrative). Point-in-time EPS, universe membership, corporate actions, and data licensing have not been independently verified.")
    if not horizons:
        st.info("Select at least one holding period.")
        st.stop()
    cfg = BacktestConfig(holding=primary,threshold=threshold,cost_bps=cost,borrow_bps_annual=borrow,
                        gross_limit=gross,position_limit=cap,mode=direction,risk_free_annual=rf)
    with st.spinner("Simulating portfolio and calculating research statistics..."):
        result = run_study(data,cfg,tuple(horizons),train,sweep)
except Exception as exc:
    st.error(str(exc))
    st.stop()

st.caption(f"{data.prices.index[0]:%Y-%m-%d} — {data.prices.index[-1]:%Y-%m-%d}  |  "
           f"{len(data.prices.columns)} securities  |  {len(data.earnings):,} eligible input events  |  "
           f"{data.excluded_events} excluded  |  Holdout begins {result.split_date}")
if mode == "Synthetic demo":
    st.caption("Benchmark: fictional equal-weight universe, daily rebalanced without costs.")
selected = st.selectbox("Strategy in focus", list(result.runs), index=list(result.runs).index(f"PEAD_{primary}D"))
m = result.metrics.loc[selected]
for col, label, value in zip(st.columns(4),
        ["Total return","Annualized return","Sharpe ratio","Maximum drawdown"],
        [f"{m.total_return:.2%}", f"{m.annualized_return:.2%}", f"{m.sharpe:.2f}", f"{m.max_drawdown:.2%}"]):
    col.metric(label,value)
tabs = st.tabs(["Performance","Risk","Statistical validation","Sensitivity","Methodology"])
percent = ["total_return","annualized_return","annualized_volatility","max_drawdown","positive_day_rate","mean_gross_exposure"]
fmt = {c:("{:.2%}" if c in percent else "{:.2f}") for c in result.metrics.columns}
with tabs[0]:
    st.subheader("Growth of $1")
    st.line_chart(result.equity)
    st.subheader("Strategy comparison")
    st.dataframe(result.metrics.style.format(fmt,na_rep="—"),use_container_width=True)
    st.download_button("Download performance CSV",result.metrics.to_csv(),"metrics.csv","text/csv")
    st.download_button("Download daily equity CSV",result.equity.to_csv(),"equity.csv","text/csv")
with tabs[1]:
    st.subheader("Drawdown (%)")
    st.line_chart(result.equity.apply(drawdown)*100)
    st.subheader("Portfolio exposure (%)")
    daily = result.runs[selected].daily
    st.line_chart(daily[["gross_exposure","net_exposure"]]*100)
    st.subheader("Rolling annualized volatility (63 sessions)")
    st.line_chart(result.returns.rolling(63).std()*np.sqrt(252)*100)
    st.dataframe(daily[["transaction_cost","borrow_cost","turnover","active_positions"]].tail(20),use_container_width=True)
    st.download_button("Download daily accounting CSV",daily.to_csv(),"daily.csv","text/csv")
    st.download_button("Download qualifying events CSV",result.runs[selected].events.to_csv(index=False),"events.csv","text/csv")
with tabs[2]:
    st.subheader("Chronological validation")
    st.caption("Fixed parameters run continuously. Development and holdout periods are scored separately. No automatic strategy selection is performed.")
    cols = ["strategy","period","n","annualized_return","sharpe","annualized_intercept","beta","t_stat","p_value","ci_low","ci_high","lags"]
    display = result.validation[cols].copy()
    st.dataframe(display.style.format({"annualized_return":"{:.2%}","sharpe":"{:.2f}",
         "annualized_intercept":"{:.2%}","beta":"{:.2f}","t_stat":"{:.2f}","p_value":"{:.4f}",
         "ci_low":"{:.2%}","ci_high":"{:.2%}"},na_rep="—"),use_container_width=True)
    st.caption("Newey–West HAC inference uses holding-period lags. Intercept is benchmark-adjusted if a benchmark is provided, otherwise mean excess return. P-values are unadjusted for multiple testing.")
    st.download_button("Download validation CSV",result.validation.to_csv(index=False),"validation.csv","text/csv")
with tabs[3]:
    st.subheader("Cost and surprise-threshold sensitivity")
    if result.sensitivity.empty:
        st.info("Enable the sensitivity grid in the sidebar to compare parameter assumptions.")
    else:
        matrix = result.sensitivity.pivot(index="threshold",columns="cost_bps",values="sharpe")
        matrix.index = [f"{v:.0%}" for v in matrix.index]
        st.caption(f"Annualized Sharpe, {primary}-session strategy. Full sample, exploratory analysis.")
        st.dataframe(matrix.style.format("{:.2f}").background_gradient(cmap="RdYlGn",axis=None),use_container_width=True)
        st.download_button("Download sensitivity CSV",result.sensitivity.to_csv(index=False),"sensitivity.csv","text/csv")
with tabs[4]:
    st.markdown("""
**Research hypothesis** — Earnings surprises may be associated with subsequent stock returns.

**Signal** — (Actual EPS − expected EPS) / |expected EPS|. Near-zero expected EPS is excluded. Positive surprises generate long signals and negative surprises generate short signals, subject to direction settings.

**Timing** — Enter at the first trading close strictly after the announcement date. Earn the subsequent close-to-close returns. A newer qualifying event resets the position. All holdings are liquidated on the final close.

**Accounting** — Equal absolute target weights with gross and per-security limits. Existing dollar exposures drift with prices before rebalancing. Costs apply to actual traded notional; daily borrow fees apply to shorts. Cash earns no interest. The risk-free rate is used for excess-return statistics only.

**Validation** — Annualization assumes 252 sessions. Newey–West HAC standard errors account for some serial dependence. The benchmark regression has one factor. Multiple tests, data mining and nonstationarity limit inference.

**Data and limitations** — Synthetic results demonstrate software behavior. Actual research requires licensed point-in-time earnings expectations, historical membership, actual exchange sessions, corporate-action-adjusted prices and complete delisting returns. Missing prices on held securities raise errors. This engine does not implement point-in-time vendor reconstruction, intraday fills, hard-to-borrow constraints, market impact, cash interest or margin calls. This is educational quantitative research, not investment advice.
""")
