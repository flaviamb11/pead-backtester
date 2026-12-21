import argparse
import numpy as np
import pandas as pd

def signals(prices, earnings, holding=20, threshold=.05):
    dates=prices.index
    positions=pd.DataFrame(0.,index=dates,columns=prices.columns)
    for e in earnings.itertuples():
        if e.ticker not in prices or not np.isfinite(e.expected_eps) or abs(e.expected_eps)<.01: continue
        surprise=(e.actual_eps-e.expected_eps)/abs(e.expected_eps)
        if not np.isfinite(surprise) or abs(surprise)<threshold: continue
        # Enter at next session close; first earned return is the following session.
        start=dates.searchsorted(pd.Timestamp(e.date).normalize(),side='right')
        positions.iloc[start:min(start+holding,len(dates)),positions.columns.get_loc(e.ticker)]=np.sign(surprise)
    return positions

def portfolio(prices, positions, cost_bps=10):
    weights=positions.div(positions.abs().sum(axis=1).replace(0,1),axis=0)
    returns=prices.pct_change(fill_method=None)
    held=weights.shift(1).fillna(0)
    if ((held!=0)&returns.isna()).any().any(): raise ValueError('Missing price during active holding; supply delisting-adjusted returns or resolve missing data.')
    gross=(held*returns).sum(axis=1)
    turnover=weights.diff().abs().sum(axis=1); turnover.iloc[0]=weights.iloc[0].abs().sum()
    return gross-turnover*cost_bps/10000

def metrics(r):
    equity=(1+r).cumprod(); peak=equity.cummax().clip(lower=1)
    vol=r.std()*np.sqrt(252)
    return dict(total_return=equity.iloc[-1]-1,annualized_return=equity.iloc[-1]**(252/len(r))-1,volatility=vol,sharpe=r.mean()*252/vol if vol else np.nan,max_drawdown=(equity/peak-1).min(),positive_day_rate=(r[r!=0]>0).mean())

def demo():
    rng=np.random.default_rng(42); dates=pd.bdate_range('2015-01-01','2024-12-31'); tickers=[f'S{i:02}' for i in range(30)]
    r=rng.normal(.0002,.015,(len(dates),len(tickers))); events=[]
    for j,t in enumerate(tickers):
        for i in range(30+j, len(dates)-65,63):
            s=rng.choice([-1,1])*rng.uniform(.06,.25); events.append((dates[i],t,1+s,1)); r[i+2:i+22,j]+=np.sign(s)*.0005
    return pd.DataFrame(100*np.cumprod(1+r,axis=0),index=dates,columns=tickers),pd.DataFrame(events,columns=['date','ticker','actual_eps','expected_eps'])

def main():
    p=argparse.ArgumentParser(); p.add_argument('--prices'); p.add_argument('--earnings'); p.add_argument('--benchmark'); p.add_argument('--cost-bps',type=float,default=10); p.add_argument('--demo',action='store_true'); a=p.parse_args()
    if a.demo: prices,earnings=demo(); print('SYNTHETIC DEMO — not historical evidence')
    else:
        if not a.prices or not a.earnings or not a.benchmark: p.error('Provide prices, earnings and benchmark CSVs, or --demo')
        prices=pd.read_csv(a.prices,index_col=0,parse_dates=True).sort_index(); earnings=pd.read_csv(a.earnings)
    results={}; series={}
    for h in [5,10,20,60]:
        r=portfolio(prices,signals(prices,earnings,h),a.cost_bps); series[f'PEAD_{h}']=r; results[f'PEAD_{h}']=metrics(r)
    if a.benchmark:
        b=pd.read_csv(a.benchmark,index_col=0,parse_dates=True).iloc[:,0].reindex(prices.index).pct_change(fill_method=None).dropna(); series['benchmark']=b; results['benchmark']=metrics(b)
    pd.DataFrame(results).T.to_csv('metrics.csv'); pd.DataFrame(series).add(1).cumprod().to_csv('equity.csv'); print(pd.DataFrame(results).T.round(4))
if __name__=='__main__': main()
