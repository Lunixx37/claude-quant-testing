"""
Teil 1: Test des 10:00-PO3-Modells mit den Basisregeln (BASE in po3_engine.py), ohne jede Anpassung,
auf NQ 2023-2025 und CFD 2016-2022.

Aufruf:  python po3_10am/po3_baseline.py
Ausgabe: po3_10am/results/baseline.txt, baseline_trades_{NQ,CFD}.csv, baseline_equity.png
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import po3_data
import po3_engine as E

OUT = Path(__file__).resolve().parent / "results"
OUT.mkdir(exist_ok=True)


def fmt(st):
    return (f"Trades {st['n']:5d} ({st['per_week']:.2f}/Woche, L {st['long']} / S {st['short']}) | "
            f"Treffer {st['hit']*100:5.1f} % | Ø Gewinn {st['avg_win']:+.2f} R, Ø Verlust {st['avg_loss']:+.2f} R | "
            f"E {st['E']:+.3f} R | Summe {st['sum']:+7.1f} R | PF {st['pf']:.2f} | t {st['t']:+.2f} | "
            f"MaxDD {st['maxdd']:.1f} R | Verlustserie {st['streak']} | Stop Median {st['med_risk_pts']:.1f} Pkt "
            f"({st['med_risk_atr']:.3f} ATR)")


def report(kind, lines, ax):
    S = po3_data.get(kind)
    A = E.prep(S)
    nd = int(S["D"].tradable.sum())
    T = E.run(S, {}, A)
    T.to_csv(OUT / f"baseline_trades_{kind}.csv", index=False)
    lines.append(f"\n=== {kind}  ({S['D'].day[S['D'].tradable].min().date()} bis {S['D'].day.max().date()}, {nd} Handelstage)")
    lines.append("Gesamt          " + fmt(E.stats(T, nd)))
    for nm, m in (("Long", T.dir > 0), ("Short", T.dir < 0)):
        lines.append(f"{nm:15s} " + fmt(E.stats(T[m], nd)))
    lines.append("Ausgang: " + ", ".join(f"{k} {v}" for k, v in T.why.value_counts().items()))
    lines.append("Ø R je Ausgang: " + ", ".join(f"{k} {v:+.2f}" for k, v in T.groupby('why').R.mean().items()))
    yr = T.groupby(T.day.dt.year).R.agg(["count", "mean", "sum"])
    lines.append("Jahr: " + " | ".join(f"{y}: n={r['count']:.0f} E={r['mean']:+.3f} S={r['sum']:+.1f}" for y, r in yr.iterrows()))
    hr = T.groupby(T.t_in.str[:4] + "x").R.agg(["count", "mean"])
    lines.append("Einstiegszeit (10-Min-Block): " + " | ".join(f"{k}: n={r['count']:.0f} E={r['mean']:+.2f}" for k, r in hr.iterrows()))
    # geplantes Chance-Risiko-Verhaeltnis
    plan = ((T.target - T.entry).abs() / T.risk_pts)
    T["plan_rr"] = plan
    q = pd.cut(plan, [0, 4, 6, 10, 1e9], labels=["3-4", "4-6", "6-10", ">10"])
    g = T.groupby(q, observed=True).agg(n=("R", "size"), hit=("R", lambda r: (r > 0).mean()), E=("R", "mean"))
    lines.append("Geplantes CRV: " + " | ".join(f"{k}: n={r.n} Treffer={r.hit*100:.0f}% E={r.E:+.2f}" for k, r in g.iterrows()))
    # Kosten
    cs = []
    for c in (0.0, 1.0, 2.0, 3.0):
        cc = c if kind == "NQ" else c * 0.0032 * S["D"].atr.values
        A2 = A[:-2] + (np.full(len(S["D"]), c) if kind == "NQ" else cc,) + A[-1:]
        cs.append(f"{c:.0f} Pkt: E {E.run(S, {}, A2).R.mean():+.3f}")
    lines.append("Kosten je Trade (CFD skaliert): " + " | ".join(cs))
    ax.plot(T.day, T.R.cumsum(), label=f"{kind}")
    return T


if __name__ == "__main__":
    lines = ["10:00-PO3-Modell, Basisregeln (siehe po3_engine.py)"]
    fig, axs = plt.subplots(1, 2, figsize=(13, 4.5))
    for kind, ax in zip(("NQ", "CFD"), axs):
        report(kind, lines, ax)
        ax.axhline(0, color="grey", lw=0.8)
        ax.set_title(f"{kind}: Basisregeln, kumuliert in R")
        ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "baseline_equity.png", dpi=110)
    txt = "\n".join(lines)
    (OUT / "baseline.txt").write_text(txt + "\n")
    print(txt)
