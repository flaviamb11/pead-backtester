"""Reproducible CSV, JSON and static chart export."""
from dataclasses import asdict
from pathlib import Path
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from .research import ResearchResult
from .metrics import drawdown

def export_report(result: ResearchResult, output: str | Path) -> None:
    """Save complete research outputs with an explicit provenance manifest."""
    out = Path(output)
    out.mkdir(parents=True, exist_ok=True)
    result.metrics.to_csv(out/"metrics.csv", index_label="strategy")
    result.equity.to_csv(out/"equity.csv", index_label="date")
    result.validation.to_csv(out/"validation.csv", index=False)
    result.sensitivity.to_csv(out/"sensitivity.csv", index=False)
    result.returns.to_csv(out/"returns.csv", index_label="date")
    for name, run in result.runs.items():
        run.daily.to_csv(out/f"{name}_daily.csv", index_label="date")
        run.events.to_csv(out/f"{name}_events.csv", index=False)
        run.weights.to_csv(out/f"{name}_weights.csv", index_label="date")
    (out/"manifest.json").write_text(json.dumps({"source":result.source, "holdout_start":result.split_date,
         "configurations":{name:asdict(run.config) for name,run in result.runs.items()},
         "benchmark":"synthetic equal-weight universe" if result.source.startswith("SYNTHETIC") else
         "user-supplied adjusted close (if present)", "annualization_sessions":252}, indent=2))
    plt.style.use("seaborn-v0_8-whitegrid")
    fig, axes = plt.subplots(2, 1, figsize=(12, 8), sharex=True, height_ratios=[2,1])
    colors = ["#087E8B","#6457A6","#C8553D","#2C6794","#8292A3"]
    for i, col in enumerate(result.equity):
        kwargs = {"color":colors[i % len(colors)], "lw":1.6, "ls":"--" if col=="Benchmark" else "-"}
        axes[0].plot(result.equity.index,result.equity[col],label=col,**kwargs)
        axes[1].plot(result.equity.index,drawdown(result.equity[col])*100,**kwargs)
    for ax in axes:
        ax.axvline(pd.Timestamp(result.split_date),color="#777777",ls=":",lw=1)
        ax.spines[["top","right"]].set_visible(False)
    axes[0].set_title("Portfolio growth and drawdown",loc="left",fontsize=17,fontweight="bold")
    axes[0].set_ylabel("Growth of $1")
    axes[0].legend(ncol=3,frameon=False,loc="upper left")
    axes[1].set_ylabel("Drawdown (%)")
    fig.text(.125,.015,result.source+"  |  Dotted line: holdout begins",fontsize=9)
    fig.tight_layout(rect=[0,.035,1,1])
    fig.savefig(out/"performance.png",dpi=180,bbox_inches="tight")
    plt.close(fig)
    if not result.sensitivity.empty:
        pivot = result.sensitivity.pivot(index="threshold",columns="cost_bps",values="sharpe")
        fig, ax = plt.subplots(figsize=(7.5,4.8))
        im = ax.imshow(pivot.to_numpy(),cmap="RdYlGn",aspect="auto")
        ax.set_xticks(range(len(pivot.columns)),[f"{x:g}" for x in pivot.columns])
        ax.set_yticks(range(len(pivot.index)),[f"{x:.0%}" for x in pivot.index])
        for i in range(len(pivot.index)):
            for j in range(len(pivot.columns)):
                ax.text(j,i,f"{pivot.iloc[i,j]:.2f}",ha="center",va="center",color="#14212a")
        ax.set_xlabel("Transaction cost (bps)")
        ax.set_ylabel("Earnings surprise threshold")
        ax.set_title("Sensitivity of annualized Sharpe")
        fig.colorbar(im,ax=ax,shrink=.85)
        fig.text(.1,.015,result.source,fontsize=8)
        fig.tight_layout(rect=[0,.04,1,1])
        fig.savefig(out/"sensitivity.png",dpi=180,bbox_inches="tight")
        plt.close(fig)
