"""Command-line interface, compatible with the original demo command."""
import argparse
from .config import BacktestConfig
from .data import MarketData
from .research import ResearchStudy
from .report import export_report

def main() -> None:
    parser = argparse.ArgumentParser(description="PEAD quantitative research backtester")
    parser.add_argument("--demo", action="store_true", help="Use reproducible synthetic data.")
    parser.add_argument("--no-drift", action="store_true", help="Disable injected drift in demo.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--prices")
    parser.add_argument("--earnings")
    parser.add_argument("--benchmark")
    parser.add_argument("--membership")
    parser.add_argument("--holding", nargs="+", type=int, default=[5,10,20,60])
    parser.add_argument("--threshold", type=float, default=.05)
    parser.add_argument("--cost-bps", type=float, default=10)
    parser.add_argument("--borrow-bps", type=float, default=100)
    parser.add_argument("--gross-limit", type=float, default=1.)
    parser.add_argument("--position-limit", type=float, default=.15)
    parser.add_argument("--mode", choices=["long-short","long-only","short-only"], default="long-short")
    parser.add_argument("--risk-free", type=float, default=0.)
    parser.add_argument("--train-fraction", type=float, default=.7)
    parser.add_argument("--output", default="results/latest")
    parser.add_argument("--skip-sensitivity", action="store_true")
    args = parser.parse_args()
    if args.demo:
        if any([args.prices,args.earnings,args.benchmark,args.membership]):
            parser.error("Choose demo or historical files, not both.")
        data = MarketData.synthetic(args.seed, 0. if args.no_drift else .0005)
    else:
        if not args.prices or not args.earnings:
            parser.error("Provide --demo or both --prices and --earnings.")
        data = MarketData.from_csv(args.prices,args.earnings,args.benchmark,args.membership)
    cfg = BacktestConfig(holding=20 if 20 in args.holding else args.holding[0], threshold=args.threshold,
                         cost_bps=args.cost_bps, borrow_bps_annual=args.borrow_bps,
                         gross_limit=args.gross_limit, position_limit=args.position_limit,
                         mode=args.mode, risk_free_annual=args.risk_free)
    study = ResearchStudy(cfg,tuple(args.holding),args.train_fraction)
    result = study.run(data, sensitivity=not args.skip_sensitivity)
    export_report(result,args.output)
    print(data.source)
    print(f"{len(data.earnings)} eligible input events; {data.excluded_events} excluded by dates/membership.")
    print(result.metrics.round(4).to_string())
    print(f"Holdout begins {result.split_date}; reports saved to {args.output}")

if __name__ == "__main__":
    main()
