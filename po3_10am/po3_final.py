"""
Teil 3: Pruefung der eingefrorenen Auswahl (selection.json) auf NQ 2023-2025 und Overfitting-Diagnose.

  1. Basis vs. Auswahl auf CFD (In-Sample) und NQ (Out-of-Sample), Jahr fuer Jahr, Long/Short
  2. Bootstrap-Konfidenzintervall fuer E je Trade auf NQ; gepaarter Vergleich Basis vs. Auswahl je Tag
  3. Zufallsfilter-Test: Wie oft erreicht ein zufaellig gewaehlter Teil der Basis-Trades (gleiche Groesse)
     in A und B mindestens den Zuwachs der Auswahl? (= Wie viel Glueck steckt in der Auswahl?)
  4. Alle 117 getesteten Einzel-Aenderungen: Rangkorrelation A <-> B <-> NQ, und wie viele der in A und B
     besseren Varianten auch auf NQ besser sind
  5. Explorative Kandidaten (nur zur Information)

Aufruf:  python po3_10am/po3_final.py
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parent))
import po3_data
import po3_engine as E
from po3_optimize import GROUPS, SPLIT

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
SEL = json.load(open(HERE / "selection.json"))
rng = np.random.default_rng(7)


def line(nm, T, nd):
    st = E.stats(T, nd)
    if st["n"] == 0:
        return f"{nm:28s} keine Trades"
    return (f"{nm:28s} n={st['n']:4d} ({st['per_week']:.2f}/W) Treffer {st['hit']*100:4.1f} % | "
            f"Ø+ {st['avg_win']:+.2f} Ø- {st['avg_loss']:+.2f} | E {st['E']:+.3f} R | Summe {st['sum']:+7.1f} | "
            f"PF {st['pf']:.2f} | t {st['t']:+.2f} | MaxDD {st['maxdd']:.1f} | Serie {st['streak']}")


def boot_ci(R, n=10000):
    m = rng.choice(R, size=(n, len(R)), replace=True).mean(axis=1)
    return np.percentile(m, [2.5, 97.5])


if __name__ == "__main__":
    L = []
    data = {k: (po3_data.get(k),) for k in ("CFD", "NQ")}
    data = {k: (S, E.prep(S), int(S["D"].tradable.sum())) for k, (S,) in data.items()}
    P = SEL["params"]
    L.append(f"Eingefrorene Aenderungen: {json.dumps(SEL['changes'])}  (aus {SEL['n_tested']} getesteten Varianten)")
    res = {}
    fig, axs = plt.subplots(1, 2, figsize=(13, 4.5))
    for (kind, (S, A, nd)), ax in zip(data.items(), axs):
        L.append(f"\n=== {kind} " + ("(In-Sample, Auswahl)" if kind == "CFD" else "(Out-of-Sample, einmalige Pruefung)"))
        for nm, p in (("Basis", {}), ("Auswahl", P)):
            T = E.run(S, p, A)
            res[(kind, nm)] = T
            L.append(line(nm, T, nd))
            for sd, m in (("  Long", T.dir > 0), ("  Short", T.dir < 0)):
                L.append(line(sd, T[m], nd))
            yr = T.groupby(T.day.dt.year).R.agg(["count", "mean", "sum"])
            L.append("  Jahre: " + " | ".join(f"{y}: n={r['count']:.0f} E={r['mean']:+.3f} S={r['sum']:+.1f}" for y, r in yr.iterrows()))
            lo, hi = boot_ci(T.R.values)
            L.append(f"  95-%-Bootstrap-Intervall fuer E: [{lo:+.3f}, {hi:+.3f}]")
            ax.plot(T.day, T.R.cumsum(), label=nm)
        # gepaarter Vergleich je Handelstag (kein Trade = 0 R)
        days = S["D"].day[S["D"].tradable]
        a = res[(kind, "Basis")].set_index("day").R.reindex(days).fillna(0).values
        b = res[(kind, "Auswahl")].set_index("day").R.reindex(days).fillna(0).values
        d = b - a
        L.append(f"  Auswahl minus Basis je Handelstag: {d.mean():+.4f} R/Tag, t = {d.mean()/d.std(ddof=1)*np.sqrt(len(d)):+.2f}")
        ax.axhline(0, color="grey", lw=0.8); ax.grid(alpha=0.3); ax.legend()
        ax.set_title(f"{kind}: kumuliert in R")
    fig.tight_layout(); fig.savefig(OUT / "final_equity.png", dpi=110)
    res[("NQ", "Auswahl")].to_csv(OUT / "selection_trades_NQ.csv", index=False)
    res[("CFD", "Auswahl")].to_csv(OUT / "selection_trades_CFD.csv", index=False)

    # ---------------------------------------------------- 3. Zufallsfilter-Test auf CFD
    TB, TS = res[("CFD", "Basis")], res[("CFD", "Auswahl")]
    k_a, k_b = int((TS.day < SPLIT).sum()), int((TS.day >= SPLIT).sum())
    ra, rb = TB.R[TB.day < SPLIT].values, TB.R[TB.day >= SPLIT].values
    ga = TS.R[TS.day < SPLIT].mean() - ra.mean()
    gb = TS.R[TS.day >= SPLIT].mean() - rb.mean()
    N = 20000
    sa = np.array([rng.choice(ra, k_a, replace=False).mean() for _ in range(N)]) - ra.mean()
    sb = np.array([rng.choice(rb, k_b, replace=False).mean() for _ in range(N)]) - rb.mean()
    p_both = np.mean((sa >= ga) & (sb >= gb))
    L.append(f"\n=== Zufallsfilter-Test (CFD): Auswahl behaelt {k_a}/{len(ra)} (A) und {k_b}/{len(rb)} (B) Basis-Tage")
    L.append(f"  Zuwachs der Auswahl: A {ga:+.3f} R, B {gb:+.3f} R")
    L.append(f"  Anteil Zufallsfilter mit mind. gleichem Zuwachs in A und B: {p_both*100:.2f} % "
             f"(nur A: {np.mean(sa >= ga)*100:.1f} %, nur B: {np.mean(sb >= gb)*100:.1f} %)")
    L.append(f"  Bei {SEL['n_tested']} getesteten Varianten erwartet man rein zufaellig etwa "
             f"{SEL['n_tested']*p_both:.1f} solcher Treffer (grobe Abschaetzung, Varianten sind nicht unabhaengig)")

    # ---------------------------------------------------- 4. alle Einzel-Aenderungen A / B / NQ
    rows = []
    for ref_nm, ref in (("Basis", {}), ("liq=2", {"liq": 2})):
        for name, _, vals in GROUPS:
            for ch in vals:
                p = dict(ref); p.update(ch)
                r = {}
                for kind in ("CFD", "NQ"):
                    S, A, nd = data[kind]
                    T = E.run(S, p, A)
                    if kind == "CFD":
                        r["A"] = T.R[T.day < SPLIT].mean(); r["B"] = T.R[T.day >= SPLIT].mean()
                    else:
                        r["NQ"] = T.R.mean(); r["nNQ"] = len(T)
                rows.append(dict(ref=ref_nm, group=name, change=json.dumps(ch), **r))
    V = pd.DataFrame(rows)
    V.to_csv(OUT / "variants_all.csv", index=False)
    L.append("\n=== Alle Einzel-Aenderungen (je Referenz): Uebertragen sich Verbesserungen?")
    for ref_nm, g in V.groupby("ref", sort=False):
        b0 = g[g.change.isin([json.dumps(c) for c in ([{"liq": 1}] if ref_nm == "Basis" else [{"liq": 2}])])].iloc[0]
        L.append(f"  Referenz {ref_nm}: A {b0.A:+.3f}, B {b0.B:+.3f}, NQ {b0.NQ:+.3f}  ({len(g)} Varianten)")
        for x, y in (("A", "B"), ("A", "NQ"), ("B", "NQ")):
            rho, pv = spearmanr(g[x], g[y])
            L.append(f"    Rangkorrelation {x:2s} <-> {y:2s}: {rho:+.2f} (p={pv:.3f})")
        up = g[(g.A > b0.A) & (g.B > b0.B)]
        L.append(f"    in A und B besser: {len(up)}; davon auch auf NQ besser: {(up.NQ > b0.NQ).sum()}")
        for _, r in up.iterrows():
            L.append(f"      {r.change:34s} A {r.A:+.3f} B {r.B:+.3f} NQ {r.NQ:+.3f} (n={r.nNQ})")
        up_a = g[g.A > b0.A]
        L.append(f"    nur in A besser: {len(up_a)}; davon auf NQ besser: {(up_a.NQ > b0.NQ).sum()}")

    # ---------------------------------------------------- 5. explorative Kandidaten
    L.append("\n=== Explorative Kandidaten (nicht nach der Regel ausgewaehlt, nur zur Information)")
    for nm, p in SEL["exploratory"].items():
        for kind in ("CFD", "NQ"):
            S, A, nd = data[kind]
            T = E.run(S, p, A)
            yr = T.groupby(T.day.dt.year).R.mean()
            L.append(line(f"{nm} {kind}", T, nd) + " | Jahre " + " ".join(f"{y}:{v:+.2f}" for y, v in yr.items()))
    txt = "\n".join(L)
    (OUT / "final.txt").write_text(txt + "\n")
    print(txt)
