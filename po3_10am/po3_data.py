"""
Tagesdaten fuer den Test des 10:00-PO3-Modells (Powell Trades), NQ und CFD.

Je gueltigem Handelstag (Mo-Fr, 10:00-Kerze vorhanden, >= 350 RTH-Minuten):
  Raster 06:00..15:59 New York (600 Minuten, Index 0 = 06:00, 210 = 09:30, 240 = 10:00)
  mit Open/High/Low/Close, dazu alles, was um 10:00 bekannt ist:
    ATR      Durchschnitt der Tagesspanne (Sitzung ab 18:00) der letzten 14 abgeschlossenen Sitzungen
    onh/onl  Overnight-Hoch/-Tief 18:00 (Vortag) .. 09:29
    pdh/pdl  Hoch/Tief der regulaeren Sitzung (09:30-15:59) des Vortags
    pdo/pdc  Eroeffnung/Schluss der regulaeren Sitzung des Vortags
    mo       Eroeffnung 00:00 (Midnight Open)
    fvg      aktive 4H-Fair-Value-Gaps um 10:00 (4H-Kerzen 18/22/02/06/10/14 Uhr),
             bullisch und baerisch, je bis zu 8, juenger als 10 Handelstage, nicht per 4H-Schluss durchbrochen

Aufruf:  python po3_10am/po3_data.py
"""
import pickle
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CACHE = Path(__file__).resolve().parent / "cache"
NB, I0930, I1000 = 600, 210, 240
NZ = 8


def load(kind):
    """1-Min-Bars, Index = Kerzen-Open in New Yorker Zeit (wie open_drive/build_events.py)."""
    if kind == "NQ":
        df = pd.read_csv(ROOT / "Dataset_NQ_1min_2022_2025.csv",
                         usecols=["timestamp ET", "open", "high", "low", "close"])
        df.index = pd.to_datetime(df.pop("timestamp ET"), format="%m/%d/%Y %H:%M") - pd.Timedelta("1min")
        return df[~df.index.duplicated()].sort_index()
    parts = []
    for i in (1, 2):
        with zipfile.ZipFile(ROOT / f"1m_data_part{i}.zip") as z:
            parts.append(pd.read_csv(z.open(f"1m_data_part{i}.csv"), sep="\t"))
    df = pd.concat(parts)
    broker = pd.DatetimeIndex(pd.to_datetime(df["DateTime"], format="%Y.%m.%d %H:%M:%S"))
    et = broker.tz_localize("Europe/Athens", ambiguous="NaT", nonexistent="NaT") \
        .tz_convert("America/New_York").tz_localize(None)
    out = pd.DataFrame({"open": df.Open.values, "high": df.High.values, "low": df.Low.values,
                        "close": df.Close.values}, index=et)
    out = out[~out.index.isna()]
    out = out[~out.index.duplicated()].sort_index()
    return out[out.index < "2023-01-01"]


def fvg_4h(b):
    """4H-FVGs: Liste (verfuegbar ab [ns], Polaritaet, unten, oben, durchbrochen ab [ns])."""
    k = (b.index + pd.Timedelta("6h")).floor("4h") - pd.Timedelta("6h")
    h4 = b.groupby(k).agg(open=("open", "first"), high=("high", "max"),
                          low=("low", "min"), close=("close", "last"))
    t = h4.index.values.astype("datetime64[ns]").astype(np.int64)
    h, l, c = h4.high.values, h4.low.values, h4.close.values
    four = 4 * 3600 * 10**9
    out = []
    for i in range(2, len(h4)):
        if t[i] - t[i - 2] > 4 * four:                 # nur zusammenhaengende Kerzen (kein Wochenende dazwischen)
            continue
        av = t[i] + four
        for pol, lo, hi in ((1, h[i - 2], l[i]), (-1, h[i], l[i - 2])):
            if lo >= hi:
                continue
            seg = c[i + 1:]
            brk = np.flatnonzero(seg < lo) if pol == 1 else np.flatnonzero(seg > hi)
            dead = t[i + 1 + brk[0]] + four if len(brk) else np.iinfo(np.int64).max
            out.append((av, pol, lo, hi, dead))
    return np.array(out, dtype=object)


def build(kind):
    b = load(kind)
    t = b.index
    O, H, L, C = (b[c].values.astype(float) for c in ("open", "high", "low", "close"))
    tns = t.values.astype("datetime64[ns]").astype(np.int64)
    clock = (t.hour * 60 + t.minute).values
    sess = (t + pd.Timedelta("6h")).normalize()
    g = b.groupby(sess)
    atr14 = (g.high.max() - g.low.min()).rolling(14).mean().shift(1)
    Z = fvg_4h(b)
    zav = np.array([z[0] for z in Z], dtype=np.int64)
    zdead = np.array([z[4] for z in Z], dtype=np.int64)
    dnum = t.normalize().values
    recs, G = [], {k: [] for k in ("O", "H", "L", "C")}
    fb, fs = [], []
    prev = None
    first = pd.Timestamp("2016-12-01" if kind == "CFD" else "2023-01-01")
    for d in np.unique(dnum):
        day = pd.Timestamp(d)
        if day.dayofweek > 4:
            continue
        i0, i1 = np.searchsorted(dnum, d), np.searchsorted(dnum, d, side="right")
        ck = clock[i0:i1]
        rth = (ck >= 570) & (ck < 960)
        if rth.sum() < 350 or not np.any(ck == 600):
            continue
        m = (ck >= 360) & (ck < 960)
        pos = np.arange(i0, i1)[m]
        idx = ck[m] - 360
        gr = {}
        for nm, arr in (("O", O), ("H", H), ("L", L), ("C", C)):
            x = np.full(NB, np.nan)
            x[idx] = arr[pos]
            gr[nm] = x
        d_ns = day.value
        js = np.searchsorted(tns, d_ns - 6 * 3600 * 10**9)
        je = np.searchsorted(tns, d_ns + 570 * 60 * 10**9)
        jm = np.searchsorted(tns, d_ns)
        t10 = d_ns + 600 * 60 * 10**9
        rec = dict(day=day, kind=kind, atr=float(atr14.get(day, np.nan)),
                   onh=H[js:je].max() if je - js >= 200 else np.nan,
                   onl=L[js:je].min() if je - js >= 200 else np.nan,
                   mo=O[jm] if jm < len(tns) and tns[jm] == d_ns else np.nan,
                   K=gr["O"][I1000],
                   rth_o=gr["O"][I0930] if not np.isnan(gr["O"][I0930]) else np.nan,
                   dh=np.nanmax(gr["H"][I0930:]), dl=np.nanmin(gr["L"][I0930:]),
                   dc=gr["C"][~np.isnan(gr["C"])][-1])
        ok = prev is not None and (day - prev["day"]).days <= 5
        for k in ("dh", "dl", "dc", "rth_o"):
            rec["p" + k] = prev[k] if ok else np.nan
        rec["tradable"] = bool(day >= first and not np.isnan(rec["atr"]))
        # aktive 4H-FVGs um 10:00, nicht aelter als 14 Kalendertage
        act = np.flatnonzero((zav <= t10) & (zdead > t10) & (zav > t10 - 14 * 86400 * 10**9))
        zb = np.full((NZ, 2), np.nan)
        zs = np.full((NZ, 2), np.nan)
        nb = ns = 0
        for j in act[::-1]:                              # juengste zuerst
            pol, lo, hi = Z[j][1], Z[j][2], Z[j][3]
            if pol == 1 and nb < NZ:
                zb[nb] = (lo, hi); nb += 1
            elif pol == -1 and ns < NZ:
                zs[ns] = (lo, hi); ns += 1
        fb.append(zb); fs.append(zs)
        recs.append(rec)
        for k in G:
            G[k].append(gr[k])
        prev = rec
    D = pd.DataFrame(recs)
    return dict(D=D, fvg_bull=np.array(fb), fvg_bear=np.array(fs), **{k: np.array(v) for k, v in G.items()})


def get(kind):
    f = CACHE / f"po3_{kind}.pkl"
    if not f.exists():
        CACHE.mkdir(exist_ok=True)
        S = build(kind)
        with open(f, "wb") as fh:
            pickle.dump(S, fh)
    with open(f, "rb") as fh:
        return pickle.load(fh)


if __name__ == "__main__":
    for kind in ("NQ", "CFD"):
        S = get(kind)
        D = S["D"]
        print(kind, len(D), "Tage,", int(D.tradable.sum()), "handelbar,",
              D.day.min().date(), "-", D.day.max().date(), "| Ø ATR", round(D.atr.mean(), 1), flush=True)
