"""Command line interface:  python -m obp <command> ...

  gen      write instances as JSON files
  demo     quick sanity run on one small instance
  run      resumable batch of experiments -> CSV
  analyze  summary / Wilcoxon / gap / matheuristic tables from CSV files
  curve    quality-vs-time curve (Fig. 2 of the article)
"""
from __future__ import annotations

import argparse
from pathlib import Path

from .instance import generate_instance, instance_class, save_instance


def _cmd_gen(a):
    for demand in a.demand:
        for n in a.n:
            for C in a.C:
                for inst in instance_class(demand, n, C, a.count):
                    save_instance(inst, Path(a.out) / f"{inst.name}.json")
    print(f"instances written to {a.out}")


def _cmd_demo(a):
    from .methods import run_method
    inst = generate_instance(a.demand, a.n, a.C, a.k)
    print(f"{inst.name}: n={inst.n}, C={inst.C}, routing={a.routing}")
    print(f"{'method':<34}{'total':>10}{'time(s)':>10}{'iters':>8}")
    for spec in a.methods:
        r = run_method(inst, a.routing, spec, seed=0)
        print(f"{spec:<34}{r['total']:>10.1f}{r['time']:>10.2f}{r['iterations']:>8}")


def _cmd_run(a):
    from .runner import run_battery
    run_battery(a.demand, a.n, a.C, a.count, a.routing, a.methods, a.out,
                seed=a.seed, workers=a.workers)


def _cmd_analyze(a):
    from . import analysis as an
    df = an.load_results(a.results)
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    import pandas as pd
    pd.set_option("display.width", 200)
    pd.set_option("display.max_columns", 30)
    s = an.summary(df)
    s.to_csv(out / "summary.csv", index=False)
    print("\n== summary (improvement over C&W(ii), mean time) ==")
    print(s.to_string(index=False))
    mt = an.matheuristic_table(df)
    if not mt.empty:
        mt.to_csv(out / "matheuristic.csv", index=False)
        print("\n== matheuristic ==")
        print(mt.to_string(index=False))
    g = an.gap_table(df)
    if not g.empty:
        g.to_csv(out / "gap_to_exact.csv", index=False)
        print("\n== gap to the exact solution ==")
        print(g.to_string(index=False))
    if a.pairs:
        w = an.wilcoxon_table(df, a.pairs)
        w.to_csv(out / "wilcoxon.csv", index=False)
        print("\n== Wilcoxon signed-rank (paired by instance) ==")
        print(w.to_string(index=False))
    print(f"\ntables saved in {out}")


def _cmd_curve(a):
    from . import analysis as an
    df = an.load_results(a.results)
    sub = df
    for col, vals in (("demand", a.demand), ("n", a.n), ("C", a.C), ("routing", a.routing)):
        if vals:
            sub = sub[sub[col].isin(vals)]
    c = an.curve(sub, a.methods, a.step)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    c.to_csv(Path(a.out).with_suffix(".csv"), index=False)
    an.plot_curve(c, a.out, a.title)
    print(f"curve saved to {a.out} (+ .csv)")


def main(argv=None):
    p = argparse.ArgumentParser(prog="obp", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def grid(sp, with_count=True):
        sp.add_argument("--demand", nargs="+", default=["UDD"], choices=["UDD", "CBD"])
        sp.add_argument("--n", nargs="+", type=int, default=[60])
        sp.add_argument("--C", nargs="+", type=int, default=[45])
        if with_count:
            sp.add_argument("--count", type=int, default=40)

    sp = sub.add_parser("gen", help="write instances as JSON")
    grid(sp)
    sp.add_argument("--out", default="data/instances")
    sp.set_defaults(fn=_cmd_gen)

    sp = sub.add_parser("demo", help="quick sanity run on one instance")
    sp.add_argument("--demand", default="UDD", choices=["UDD", "CBD"])
    sp.add_argument("--n", type=int, default=30)
    sp.add_argument("--C", type=int, default=45)
    sp.add_argument("--k", type=int, default=0, help="instance number")
    sp.add_argument("--routing", default="s_shape", choices=["s_shape", "largest_gap"])
    sp.add_argument("--methods", nargs="+",
                    default=["fcfs", "cw", "ls", "ts", "abhc", "math_ts"])
    sp.set_defaults(fn=_cmd_demo)

    sp = sub.add_parser("run", help="resumable batch of experiments")
    grid(sp)
    sp.add_argument("--routing", nargs="+", default=["s_shape"],
                    choices=["s_shape", "largest_gap"])
    sp.add_argument("--methods", nargs="+", default=["fcfs", "cw", "ls", "ts", "abhc"])
    sp.add_argument("--out", required=True, help="CSV file (appended / resumed)")
    sp.add_argument("--seed", type=int, default=0)
    sp.add_argument("--workers", type=int, default=1)
    sp.set_defaults(fn=_cmd_run)

    sp = sub.add_parser("analyze", help="tables from result CSVs")
    sp.add_argument("--results", nargs="+", required=True)
    sp.add_argument("--pairs", nargs="*", default=[],
                    help="Wilcoxon pairs, e.g. ts:cw abhc:ts  (use A~B if labels contain ':')")
    sp.add_argument("--out-dir", default="results/analysis")
    sp.set_defaults(fn=_cmd_analyze)

    sp = sub.add_parser("curve", help="quality vs time curve")
    sp.add_argument("--results", nargs="+", required=True)
    sp.add_argument("--methods", nargs="+", required=True)
    sp.add_argument("--demand", nargs="*", default=[])
    sp.add_argument("--n", nargs="*", type=int, default=[])
    sp.add_argument("--C", nargs="*", type=int, default=[])
    sp.add_argument("--routing", nargs="*", default=[])
    sp.add_argument("--step", type=int, default=5)
    sp.add_argument("--out", default="results/curve.png")
    sp.add_argument("--title", default="")
    sp.set_defaults(fn=_cmd_curve)

    args = p.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
