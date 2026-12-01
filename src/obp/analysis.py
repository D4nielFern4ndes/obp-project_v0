"""Post-processing of the result CSVs: summary, Wilcoxon, gap to optimum,
quality-vs-time curves (Fig. 2 of the article)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

CLASS = ["demand", "n", "C", "routing"]


def load_results(paths: Sequence[str]) -> pd.DataFrame:
    import glob
    files: List[str] = []
    for p in paths:                       # expand wildcards (PowerShell does not)
        files.extend(sorted(glob.glob(p)) or [p])
    df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    df = df[df["verified"] == True].copy()                      # noqa: E712
    df = df.drop_duplicates(["instance", "routing", "method", "config_hash"], keep="last")
    base = df[df["method"] == "cw"][["instance", "routing", "total"]]
    base = base.rename(columns={"total": "cw_total"})
    df = df.merge(base, on=["instance", "routing"], how="left")
    df["impr_pct"] = 100.0 * (df["cw_total"] - df["total"]) / df["cw_total"]
    return df


def summary(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby(CLASS + ["method"])
    out = g.agg(instances=("instance", "nunique"),
                impr_mean=("impr_pct", "mean"), impr_std=("impr_pct", "std"),
                time_mean=("time", "mean"), total_mean=("total", "mean"),
                iters_mean=("iterations", "mean")).reset_index()
    return out.round(3)


def _expand_extra(df: pd.DataFrame, keys: Sequence[str]) -> pd.DataFrame:
    ex = df["extra"].apply(lambda s: json.loads(s) if isinstance(s, str) else {})
    for k in keys:
        df[k] = ex.apply(lambda d: d.get(k, np.nan))
    return df


def matheuristic_table(df: pd.DataFrame) -> pd.DataFrame:
    """Gain of the solver inside each run (vs the best total reached by the
    search itself) plus pool and solver statistics."""
    m = df[df["name"].isin(["math_ts", "math_abhc"])].copy()
    if m.empty:
        return m
    keys = ["search_best", "pool_size", "solver_calls", "solver_improving_calls",
            "solver_time", "solver_share"]
    m = _expand_extra(m, keys)
    m["gain_vs_search_pct"] = 100.0 * (m["search_best"] - m["total"]) / m["search_best"]
    g = m.groupby(CLASS + ["method"])
    out = g.agg(instances=("instance", "nunique"),
                impr_vs_cw=("impr_pct", "mean"),
                gain_vs_search=("gain_vs_search_pct", "mean"),
                pool_size=("pool_size", "mean"), calls=("solver_calls", "mean"),
                improving_calls=("solver_improving_calls", "mean"),
                solver_share=("solver_share", "mean"),
                time_mean=("time", "mean")).reset_index()
    return out.round(3)


def wilcoxon_table(df: pd.DataFrame, pairs: Sequence[str]) -> pd.DataFrame:
    """pairs: 'A:B' means total(A) vs total(B), paired by instance; method
    labels may contain ':' themselves, so separate with '~' if needed."""
    from scipy.stats import wilcoxon
    rows = []
    for pair in pairs:
        sep = "~" if "~" in pair else ":"
        a, b = pair.split(sep, 1) if sep == "~" else _split_colon(df, pair)
        for key, sub in df.groupby(CLASS):
            pa = sub[sub["method"] == a].set_index("instance")["total"]
            pb = sub[sub["method"] == b].set_index("instance")["total"]
            idx = pa.index.intersection(pb.index)
            if len(idx) < 2:
                continue
            x, y = pa.loc[idx].values, pb.loc[idx].values
            try:
                p = wilcoxon(x, y).pvalue
            except ValueError:                       # all differences are zero
                p = 1.0
            rows.append(dict(zip(CLASS, key), A=a, B=b, pairs=len(idx),
                             mean_A=x.mean(), mean_B=y.mean(),
                             rel_diff_pct=100.0 * (y.mean() - x.mean()) / y.mean(),
                             p_value=p))
    return pd.DataFrame(rows).round(4)


def _split_colon(df: pd.DataFrame, pair: str):
    methods = set(df["method"])
    for i, ch in enumerate(pair):
        if ch == ":" and pair[:i] in methods and pair[i + 1:] in methods:
            return pair[:i], pair[i + 1:]
    raise ValueError(f"cannot split pair '{pair}'; use A~B with exact method labels")


def gap_table(df: pd.DataFrame) -> pd.DataFrame:
    """Gap (%) of every method to the 'exact' result, instance by instance."""
    ex = df[df["name"] == "exact"].copy()
    if ex.empty:
        return ex
    ex = _expand_extra(ex, ["optimal"])
    ex = ex[["instance", "routing", "total", "optimal", "time"]].rename(
        columns={"total": "exact_total", "time": "exact_time"})
    d = df[df["name"] != "exact"].merge(ex, on=["instance", "routing"])
    d["gap_pct"] = 100.0 * (d["total"] - d["exact_total"]) / d["exact_total"]
    g = d.groupby(CLASS + ["method"])
    out = g.agg(instances=("instance", "nunique"), gap_mean=("gap_pct", "mean"),
                gap_max=("gap_pct", "max"), proven_optimal=("optimal", "sum"),
                exact_time=("exact_time", "mean"), time_mean=("time", "mean"))
    return out.reset_index().round(3)


def curve(df: pd.DataFrame, methods: Sequence[str], step: int = 5) -> pd.DataFrame:
    """Average improvement over C&W(ii) as a function of the % of each run's
    total computing time (as in Fig. 2 of the article)."""
    grid = np.arange(0, 100 + step, step)
    rows = []
    for method in methods:
        sub = df[df["method"] == method]
        acc = []
        for _, r in sub.iterrows():
            tr = json.loads(r["trace"])
            if not tr or not r["cw_total"] or r["cw_total"] != r["cw_total"]:
                continue
            ts = np.array([p[0] for p in tr])
            vs = np.array([p[1] for p in tr])
            T = max(r["time"], ts[-1], 1e-9)
            vals = []
            for p in grid:
                t = T * p / 100.0
                i = np.searchsorted(ts, t, side="right") - 1
                v = vs[max(i, 0)]
                vals.append(100.0 * (r["cw_total"] - v) / r["cw_total"])
            acc.append(vals)
        if acc:
            mean = np.mean(acc, axis=0)
            for p, v in zip(grid, mean):
                rows.append({"method": method, "time_pct": int(p),
                             "impr_pct": round(float(v), 4), "runs": len(acc)})
    return pd.DataFrame(rows)


def plot_curve(curve_df: pd.DataFrame, out_png: str, title: str = "") -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7, 4.2))
    for method, sub in curve_df.groupby("method"):
        ax.plot(sub["time_pct"], sub["impr_pct"], marker="o", ms=3, label=method)
    ax.set_xlabel("% of total computing time")
    ax.set_ylabel("average improvement over C&W(ii) (%)")
    if title:
        ax.set_title(title)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    Path(out_png).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=200)
    plt.close(fig)
