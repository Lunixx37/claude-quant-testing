"""
Teil 2: Veraenderungen an Einstieg und Ausstieg, Auswahl NUR auf CFD (Methodik wie open_drive/):
  Stufe A = CFD 2016-12 .. 2020, Stufe B = CFD 2021 .. 2022. NQ wird hier nicht angefasst.

Auswahlregel (vor dem ersten Lauf festgelegt):
  1. Jede Variante aendert genau einen Parameter gegenueber der Referenz.
  2. Eine Variante gilt als besser, wenn E je Trade in A UND in B steigt und in beiden Stufen
     mindestens 1 Trade pro Woche bleibt. Rangfolge nach dem kleineren der beiden Zuwaechse.
  3. Plateau: Bei geordneten Parametern muss mindestens ein Nachbarwert ebenfalls in A und B besser sein.
  4. Pro Parameter wird der beste zulaessige Wert genommen; die Gewinner werden der Reihe nach
     (groesster Zuwachs zuerst) kombiniert und nur behalten, wenn die Kombination in A und B besser ist.
  5. Danach ein zweiter Durchlauf von 1.-4. um die neue Referenz. Ergebnis -> selection.json (einfrieren).

Aufruf:  python po3_10am/po3_optimize.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import po3_data
import po3_engine as E

OUT = Path(__file__).resolve().parent / "results"
OUT.mkdir(exist_ok=True)
SPLIT = pd.Timestamp("2021-01-01")

# Parametergruppen: (Name, geordnet?, Liste von Aenderungen)
GROUPS = [
    ("Dochttiefe (ATR)", True, [dict(depth=v) for v in (0.0, 0.025, 0.05, 0.1, 0.15, 0.2, 0.3)]),
    ("Liquiditaet", False, [dict(liq=v) for v in (0, 1, 2, 3, 4)]),
    ("Ausloeser", False, [dict(trig=v) for v in (0, 1, 2, 3)]),
    ("Einstieg bis", True, [dict(t_end=v) for v in (270, 300, 330, 360, 420, 480)]),
    ("Bias", False, [dict(bias=v) for v in (0, 1, 2, 3, 4, 5)]),
    ("Richtung", False, [dict(side=v) for v in (0, 1, -1)]),
    ("Mindest-Stop (ATR)", True, [dict(minrisk=v) for v in (0.0, 0.02, 0.04, 0.06, 0.1)]),
    ("Hoechst-Stop (ATR)", True, [dict(maxrisk=v) for v in (0.1, 0.15, 0.2, 0.3, 0.0)]),
    ("Stop-Puffer (ATR)", True, [dict(stopbuf=v) for v in (0.0, 0.02, 0.05, 0.1)]),
    ("Ziel: Liquiditaet ab x R", True, [dict(tgt=0, minrr=v) for v in (1.0, 1.5, 2.0, 3.0, 4.0, 5.0)]),
    ("Ziel: fest x R", True, [dict(tgt=1, rr=v) for v in (1.0, 1.5, 2.0, 3.0, 4.0, 5.0)]),
    ("Ziel: keines", False, [dict(tgt=2)]),
    ("Spaetester Ausstieg", True, [dict(exit_t=v) for v in (300, 360, 480, 599)]),
    ("Einstand ab x R", True, [dict(be_r=v) for v in (0.0, 1.0, 1.5, 2.0)]),
    ("Teilverkauf 50 % bei x R", True, [dict(part_r=v) for v in (0.0, 1.0, 1.5, 2.0)]),
]


def evaluate(S, A, P, nd):
    T = E.run(S, P, A)
    out = {}
    for nm, m, n in (("A", T.day < SPLIT, nd[0]), ("B", T.day >= SPLIT, nd[1])):
        st = E.stats(T[m], n)
        out[nm] = dict(n=st["n"], per_week=st.get("per_week", 0), E=st.get("E", np.nan),
                       sum=st.get("sum", 0), hit=st.get("hit", np.nan), t=st.get("t", np.nan))
    return out


def better(r, ref):
    ok = all(r[s]["E"] > ref[s]["E"] and r[s]["per_week"] >= 1.0 for s in "AB")
    return ok, min(r[s]["E"] - ref[s]["E"] for s in "AB")


def sweep(S, A, nd, ref_p, log, n_tested):
    ref = evaluate(S, A, ref_p, nd)
    log.append(f"\nReferenz {json.dumps({k: v for k, v in ref_p.items() if E.BASE[k] != v})}: "
               f"A E={ref['A']['E']:+.3f} (n={ref['A']['n']}), B E={ref['B']['E']:+.3f} (n={ref['B']['n']})")
    winners = []
    for name, ordered, vals in GROUPS:
        rows = []
        for ch in vals:
            p = dict(ref_p); p.update(ch)
            if p == ref_p:
                rows.append((ch, ref, False, 0.0, True))
                continue
            r = evaluate(S, A, p, nd)
            n_tested[0] += 1
            ok, gain = better(r, ref)
            rows.append((ch, r, ok, gain, False))
        log.append(f"  {name}")
        for j, (ch, r, ok, gain, isref) in enumerate(rows):
            plateau = (not ordered) or any(rows[k][2] or rows[k][4] and False for k in (j - 1, j + 1) if 0 <= k < len(rows))
            if ordered:
                plateau = any(rows[k][2] for k in (j - 1, j + 1) if 0 <= k < len(rows))
            flag = "REF" if isref else ("besser" + ("" if plateau else ", aber ohne Plateau") if ok else "")
            log.append(f"    {json.dumps(ch):32s} A: n={r['A']['n']:4d} E={r['A']['E']:+.3f} S={r['A']['sum']:+7.1f} | "
                       f"B: n={r['B']['n']:4d} E={r['B']['E']:+.3f} S={r['B']['sum']:+6.1f}  {flag}")
            if ok and plateau:
                winners.append((gain, name, ch))
    best = {}
    for gain, name, ch in winners:
        if name not in best or gain > best[name][0]:
            best[name] = (gain, ch)
    # Ziel-Gruppen schliessen sich gegenseitig aus -> nur die beste Ziel-Variante
    tg = [k for k in best if k.startswith("Ziel")]
    if len(tg) > 1:
        keep = max(tg, key=lambda k: best[k][0])
        for k in tg:
            if k != keep:
                best.pop(k)
    cur_p, cur = dict(ref_p), ref
    for name, (gain, ch) in sorted(best.items(), key=lambda kv: -kv[1][0]):
        p = dict(cur_p); p.update(ch)
        r = evaluate(S, A, p, nd)
        n_tested[0] += 1
        ok, g2 = better(r, cur)
        log.append(f"  Kombination + {name} {json.dumps(ch)}: A E={r['A']['E']:+.3f}, B E={r['B']['E']:+.3f} -> "
                   f"{'uebernommen' if ok else 'verworfen'}")
        if ok:
            cur_p, cur = p, r
    return cur_p, cur


if __name__ == "__main__":
    S = po3_data.get("CFD")
    A = E.prep(S)
    D = S["D"]
    nd = (int((D.tradable & (D.day < SPLIT)).sum()), int((D.tradable & (D.day >= SPLIT)).sum()))
    log = [f"Auswahl nur auf CFD. Stufe A: {nd[0]} Handelstage (2016-12 bis 2020), Stufe B: {nd[1]} (2021-2022)"]
    n_tested = [0]
    p = dict(E.BASE)
    for rnd in (1, 2):
        log.append(f"\n================ Durchlauf {rnd}")
        p_new, r = sweep(S, A, nd, p, log, n_tested)
        if p_new == p:
            log.append("  keine Aenderung mehr")
            break
        p = p_new
    final = evaluate(S, A, p, nd)
    changes = {k: v for k, v in p.items() if E.BASE[k] != v}
    log.append(f"\nGetestete Varianten insgesamt: {n_tested[0]}")
    log.append(f"Eingefroren: {json.dumps(changes)}  A E={final['A']['E']:+.3f}, B E={final['B']['E']:+.3f}")
    (OUT / "optimize_log.txt").write_text("\n".join(log) + "\n")
    json.dump(dict(params=p, changes=changes, n_tested=n_tested[0], cfd=final),
              open(Path(__file__).resolve().parent / "selection.json", "w"), indent=1)
    print("\n".join(log))
