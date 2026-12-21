"""Deterministic tests for timing, accounting, data validation and inference."""
import io
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
import numpy as np
import pandas as pd
from pead.config import BacktestConfig
from pead.data import MarketData
from pead.signals import EarningsSignal
from pead.engine import Backtester
from pead.metrics import performance, hac_regression, drawdown
from pead.research import ResearchStudy
from pead.report import export_report

def tiny(prices=None, expected=1., actual=1.2, date="2024-01-05"):
    idx = pd.bdate_range("2024-01-05",periods=5)
    close = pd.DataFrame({"A":prices or [100,100,110,121,121]},index=idx)
    events = pd.DataFrame([(date,"A",actual,expected)],columns=["date","ticker","actual_eps","expected_eps"])
    return MarketData(close,events)

CFG = BacktestConfig(holding=2,position_limit=1.,cost_bps=0,borrow_bps_annual=0)

class SignalsAndRisk(unittest.TestCase):
    def test_no_lookahead_and_exact_horizon(self):
        data = tiny()
        signal,log = EarningsSignal(CFG).generate(data)
        self.assertEqual(signal.A.tolist(),[0,1,1,0,0])
        self.assertEqual(str(log.entry_close.iloc[0].date()),"2024-01-08")
        r = Backtester(CFG).run(data).daily.net_return
        np.testing.assert_allclose(r,[0,0,.1,.1,0],atol=1e-12)

    def test_weekend_event(self):
        sig,_ = EarningsSignal(CFG).generate(tiny(date="2024-01-06"))
        self.assertEqual(sig.A.tolist(),[0,1,1,0,0])

    def test_negative_eps_and_direction(self):
        data = tiny(expected=-1, actual=-1.2)
        sig,_ = EarningsSignal(CFG).generate(data)
        self.assertEqual(sig.A.iloc[1],-1)
        self.assertFalse(EarningsSignal(replace(CFG,mode="long-only")).generate(data)[0].any().any())

    def test_small_consensus_exclusion(self):
        self.assertFalse(EarningsSignal(CFG).generate(tiny(expected=.001))[0].any().any())

    def test_overlap_replaces_and_resets(self):
        d=tiny()
        e=pd.concat([d.earnings,pd.DataFrame([["2024-01-08","A",.5,1]],columns=d.earnings.columns)],ignore_index=True)
        d=MarketData(d.prices,e)
        sig,_=EarningsSignal(CFG).generate(d)
        self.assertEqual(sig.A.tolist(),[0,1,-1,-1,0])

    def test_position_and_gross_limits(self):
        d=MarketData.synthetic()
        cfg=replace(CFG,position_limit=.1,gross_limit=.6)
        w=Backtester(cfg).run(d).weights
        self.assertLessEqual(w.abs().max().max(),.1+1e-12)
        self.assertLessEqual(w.abs().sum(axis=1).max(),.6+1e-12)

    def test_invalid_config(self):
        with self.assertRaises(ValueError):
            BacktestConfig(position_limit=.9,gross_limit=.5)

class Accounting(unittest.TestCase):
    def test_costs_and_cash_equity(self):
        run=Backtester(replace(CFG,cost_bps=10)).run(tiny([100]*5)).daily
        expected=(1/1.001)*.999
        self.assertAlmostEqual(run.equity.iloc[-1],expected,places=10)
        self.assertGreater(run.transaction_cost.sum(),0)
        np.testing.assert_allclose(run.net_return,run.gross_return-run.transaction_cost-run.borrow_cost,atol=1e-11)

    def test_short_borrow(self):
        d=tiny([100]*5,actual=.8)
        cheap=Backtester(CFG).run(d).daily
        costly=Backtester(replace(CFG,borrow_bps_annual=100)).run(d).daily
        self.assertAlmostEqual(cheap.equity.iloc[-1],1.)
        self.assertLess(costly.equity.iloc[-1],1.)
        self.assertGreater(costly.borrow_cost.sum(),0)

    def test_actual_turnover_includes_drift(self):
        d=tiny()
        # Two assets with different returns, both targets half the portfolio.
        p=d.prices.assign(B=100)
        e=pd.concat([d.earnings,d.earnings.assign(ticker="B")])
        run=Backtester(CFG).run(MarketData(p,e)).daily
        self.assertGreater(run.turnover.iloc[2],0)
        self.assertAlmostEqual(run.gross_return.iloc[2],.05)

    def test_missing_active_price(self):
        with self.assertRaisesRegex(ValueError,"Missing price"):
            Backtester(CFG).run(tiny([100,100,np.nan,121,121]))

    def test_final_position_liquidation(self):
        result=Backtester(replace(CFG,holding=60)).run(tiny())
        self.assertEqual(result.weights.iloc[-1].abs().sum(),0)

class DataResearch(unittest.TestCase):
    def test_duplicate_earnings_rejected(self):
        d=tiny()
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            MarketData(d.prices,pd.concat([d.earnings,d.earnings]))

    def test_csv_roundtrip_and_membership(self):
        d=tiny()
        p=io.StringIO(d.prices.to_csv())
        e=io.StringIO(d.earnings.to_csv(index=False))
        m=io.StringIO("ticker,start_date,end_date\nA,2024-01-08,2024-02-01\n")
        out=MarketData.from_csv(p,e,membership=m)
        self.assertEqual(len(out.earnings),0)
        self.assertEqual(out.excluded_events,1)

    def test_benchmark_missing_rejected(self):
        d=tiny()
        with self.assertRaisesRegex(ValueError,"Benchmark"):
            MarketData(d.prices,d.earnings,d.prices.A.iloc[:-1])

    def test_drawdown_initial_capital(self):
        r=pd.Series([-.1,.1])
        self.assertAlmostEqual(performance(r)["max_drawdown"],-.1)
        self.assertAlmostEqual(drawdown(pd.Series([.9,.99])).iloc[0],-.1)

    def test_hac_known_beta(self):
        rng=np.random.default_rng(21)
        b=pd.Series(rng.normal(0,.01,500))
        y=.0003+1.5*b+rng.normal(0,.001,500)
        result=hac_regression(y,b,10)
        self.assertAlmostEqual(result["beta"],1.5,delta=.03)
        self.assertTrue(0<=result["p_value"]<=1)
        self.assertLess(result["ci_low"],result["annualized_intercept"])

    def test_reproducibility(self):
        a,b=MarketData.synthetic(),MarketData.synthetic()
        pd.testing.assert_frame_equal(a.prices,b.prices)
        self.assertFalse(a.prices.equals(MarketData.synthetic(drift=0).prices))

    def test_end_to_end_export(self):
        data=MarketData.synthetic()
        result=ResearchStudy(CFG,(5,20)).run(data,sensitivity=False)
        self.assertEqual(len(result.validation),6)
        self.assertEqual(result.validation.query("period=='Holdout'").start.nunique(),1)
        self.assertTrue((result.validation.query("period=='Development'").end < result.split_date).all())
        with tempfile.TemporaryDirectory() as tmp:
            export_report(result,tmp)
            self.assertTrue((Path(tmp)/"performance.png").stat().st_size>1000)
            self.assertIn("SYNTHETIC",(Path(tmp)/"manifest.json").read_text())

if __name__=="__main__":
    unittest.main()
