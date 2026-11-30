"""
Simulation des 10:00-PO3-Modells (Key Open Model) auf 1-Min-Bars.

Die Short-Seite wird als gespiegelte Long-Seite gerechnet (alle Preise mit -1 multipliziert,
Hoch und Tief vertauscht). Dadurch gilt fuer beide Richtungen exakt dieselbe Logik.

Basisregeln (BASE, vor dem ersten Test festgelegt):
  Key Open K        Eroeffnung der 10:00-Kerze (= Open der 4H-Kerze 10:00-14:00)
  Manipulation      ab 10:00 handelt der Kurs unter K (Long) bzw. ueber K (Short);
                    der Docht muss mind. 0,05 ATR tief sein ("klarer Docht")
  Liquiditaet       das Manipulationstief nimmt Liquiditaet: unter das Tief 09:30-09:59, das Tief der
                    4H-Kerze 06:00-09:59, das Overnight-Tief oder das Vortagestief, oder es tippt
                    in ein aktives bullisches 4H-FVG unterhalb von K
  Einstieg          1-Min-CISD: erster Schlusskurs ueber dem Open der Serie roter Kerzen, die das
                    Manipulationstief gebildet hat; Einstieg zum Schlusskurs, bis 11:59
  Stop              1 Tick unter dem Manipulationstief
  Ziel              naechste gegenueberliegende Liquiditaet (NY-AM-Hoch seit 09:30, Hoch 06:00-09:59,
                    Overnight-Hoch, Vortageshoch), die mindestens 3 R entfernt ist; gibt es keine,
                    wird nicht gehandelt
  Ausstieg          Stop, Ziel oder spaetestens 15:59 zum Schlusskurs; Stop zuerst, wenn beides in
                    derselben Kerze liegt
  Sonstiges         hoechstens 1 Trade pro Tag (der zeitlich erste Long- oder Short-Einstieg)
  Kosten            NQ 1 Punkt je Trade, CFD 0,0032 ATR (gleicher Anteil der ATR)
"""
import numpy as np
import pandas as pd
from numba import njit

I0930, I1000 = 210, 240

BASE = dict(
    depth=0.05,      # Mindest-Dochttiefe unter/ueber K in ATR
    liq=1,           # 0 keine, 1 jede Liquiditaet oder 4H-FVG (Basis), 2 nur HTF-Level (4H 06-10, Overnight, Vortag),
                     # 3 nur 4H-FVG, 4 HTF-Level oder 4H-FVG
    trig=0,          # 0 1-Min-CISD, 1 5-Min-CISD, 2 1-Min-FVG (Schluss der FVG-Kerze), 3 Limit am 1-Min-FVG
    t_end=360,       # letzter Einstiegs-Minutenindex (360 = 12:00, also bis 11:59)
    bias=0,          # 0 kein, 1 Midnight Open (Long nur wenn K < 00:00-Open), 2 Judas (Long nur wenn K < 09:30-Open),
                     # 3 Vortag (Long nur wenn Vortag gruen), 4 Gegenteil von 1, 5 Gegenteil von 2
    minrisk=0.0,     # Mindest-Stop in ATR (kleinere Stops werden nicht gehandelt)
    maxrisk=0.0,     # Hoechst-Stop in ATR (0 = keine Grenze)
    stopbuf=0.0,     # zusaetzlicher Abstand des Stops hinter dem Docht, in ATR
    tgt=0,           # 0 Liquiditaets-Ziel >= minrr, 1 festes Ziel rr, 2 kein Ziel (nur Zeit-Ausstieg)
    minrr=3.0,
    rr=3.0,
    exit_t=599,      # letzter Minutenindex im Trade (599 = 15:59, 480 = 14:00 4H-Schluss)
    be_r=0.0,        # Stop auf Einstand, sobald ein Schlusskurs >= be_r R im Gewinn liegt (0 = aus)
    part_r=0.0,      # Teilverkauf bei part_r R (0 = aus), danach Rest-Stop auf Einstand
    part_f=0.5,      # Anteil des Teilverkaufs
    side=0,          # 0 beide Richtungen, 1 nur Long, -1 nur Short
)


@njit(cache=True)
def _scan(O, H, L, C, M, b930, b1000, atr, K, onl, pdl, onh, pdh, zlo, zhi, tick,
          depth, liq, trig, t_end, minrisk, maxrisk, stopbuf, tgt, minrr, rr):
    """Long-Setup auf Kerzen (1 oder 5 Min; M = Minutenindex des Kerzenschlusses, NaN-Kerzen = fehlend).
    Rueckgabe: (Einstiegsminute, Einstiegskurs, Stop, Ziel) oder (-1, nan, nan, nan)."""
    nb = O.shape[0]
    orl = np.inf
    amh = -np.inf                                   # NY-AM-Hoch seit 09:30
    for i in range(b930, b1000):
        if L[i] < orl:
            orl = L[i]
        if H[i] > amh:
            amh = H[i]
    h4l = np.inf
    h4h = -np.inf
    for i in range(0, b1000):
        if L[i] < h4l:
            h4l = L[i]
        if H[i] > h4h:
            h4h = H[i]
    mlow = np.inf
    mlow_i = -1
    cisd = np.nan
    crossed = True
    lim = np.nan
    lim_dead = -1
    lim_st = np.nan
    lim_tg = np.nan
    for i in range(b1000, nb):
        if M[i] >= t_end and np.isnan(lim):
            break
        if np.isnan(C[i]):
            continue
        # ------------------------------------------------ offene Limit-Order am FVG (trig 3)
        if not np.isnan(lim):
            if M[i] > lim_dead:
                lim = np.nan
            elif L[i] <= lim:
                return M[i], min(O[i], lim), lim_st, lim_tg
            if M[i] >= t_end:
                continue
        if L[i] < mlow:
            mlow = L[i]
            mlow_i = i
            lim = np.nan
            crossed = False
            # CISD-Level: Open der ersten Kerze der Serie roter Kerzen, die zum Tief gefuehrt hat
            k = i
            while k >= b930 and not (not np.isnan(C[k]) and C[k] < O[k]):
                k -= 1
            if k < b930:
                cisd = np.nan
            else:
                s = k
                while s - 1 >= b930 and not np.isnan(C[s - 1]) and C[s - 1] < O[s - 1]:
                    s -= 1
                cisd = O[s]
        # ------------------------------------------------ Bedingungen an das Manipulationstief
        ok = mlow < K - depth * atr
        if ok and liq != 0:
            lv = (mlow < h4l) or (not np.isnan(onl) and onl < K and mlow < onl) or \
                 (not np.isnan(pdl) and pdl < K and mlow < pdl)
            fz = False
            for z in range(zlo.shape[0]):
                if not np.isnan(zlo[z]) and zhi[z] < K and mlow <= zhi[z]:
                    fz = True
            if liq == 1:
                ok = lv or fz or mlow < orl
            elif liq == 2:
                ok = lv
            elif liq == 3:
                ok = fz
            else:
                ok = lv or fz
        if H[i] > amh:
            amh = H[i]
        # ------------------------------------------------ Ausloeser
        if ok and not crossed:
            st = mlow - tick - stopbuf * atr
            if trig <= 1:
                if not np.isnan(cisd) and C[i] > cisd:
                    crossed = True
                    e = C[i]
                    r = e - st
                    if r > 0 and r >= minrisk * atr and (maxrisk == 0.0 or r <= maxrisk * atr):
                        tg = _target(e, r, amh, h4h, onh, pdh, tgt, minrr, rr)
                        if not np.isnan(tg):
                            return M[i], e, st, tg
            elif i - 2 >= mlow_i and not np.isnan(H[i - 2]) and L[i] > H[i - 2]:
                # erstes 1-Min-FVG nach dem Tief (Luecke zwischen Hoch i-2 und Tief i)
                crossed = True
                e = C[i] if trig == 2 else L[i]
                r = e - st
                if r > 0 and r >= minrisk * atr and (maxrisk == 0.0 or r <= maxrisk * atr):
                    tg = _target(e, r, amh, h4h, onh, pdh, tgt, minrr, rr)
                    if not np.isnan(tg):
                        if trig == 2:
                            return M[i], e, st, tg
                        lim = e
                        lim_dead = M[i] + 20
                        lim_st = st
                        lim_tg = tg
    return -1, np.nan, np.nan, np.nan


@njit(cache=True)
def _bars5(O, H, L, C):
    n = O.shape[0] // 5
    o = np.full(n, np.nan); h = np.full(n, np.nan); l = np.full(n, np.nan); c = np.full(n, np.nan)
    m = np.empty(n, np.int64)
    for b in range(n):
        m[b] = 5 * b + 4
        for j in range(5 * b, 5 * b + 5):
            if np.isnan(C[j]):
                continue
            if np.isnan(o[b]):
                o[b] = O[j]; h[b] = H[j]; l[b] = L[j]
            h[b] = max(h[b], H[j]); l[b] = min(l[b], L[j]); c[b] = C[j]
            m[b] = j
    return o, h, l, c, m


@njit(cache=True)
def _target(e, r, amh, h4h, onh, pdh, tgt, minrr, rr):
    if tgt == 1:
        return e + rr * r
    if tgt == 2:
        return np.inf
    best = np.inf
    for lv in (amh, h4h, onh, pdh):
        if not np.isnan(lv) and lv >= e + minrr * r and lv < best:
            best = lv
    if best == np.inf:
        return np.nan
    return best


@njit(cache=True)
def _exit(O, H, L, C, i0, e, st, tg, limit_fill, exit_t, be_r, part_r, part_f):
    """Ergebnis (in Preispunkten je ganzer Position), Ausstiegsminute, Grund 0 Stop 1 Ziel 2 Zeit 3 Einstand."""
    r = e - st
    stop = st
    part_done = False
    banked = 0.0
    rest = 1.0
    be_on = False
    start = i0
    if limit_fill:
        # in der Fuellkerze nur den Stop pruefen
        if L[i0] <= stop:
            return -(e - stop), i0, 0
    start = i0 + 1
    for i in range(start, exit_t + 1):
        if np.isnan(C[i]):
            continue
        if L[i] <= stop:
            px = min(O[i], stop)
            return banked + rest * (px - e), i, 3 if be_on and stop >= e else 0
        if part_r > 0 and not part_done and H[i] >= e + part_r * r:
            part_done = True
            banked = part_f * part_r * r
            rest = 1.0 - part_f
            stop = max(stop, e)
            be_on = True
        if H[i] >= tg:
            px = max(O[i], tg)
            return banked + rest * (px - e), i, 1
        if be_r > 0 and not be_on and C[i] >= e + be_r * r:
            stop = max(stop, e)
            be_on = True
    if exit_t <= i0:
        return 0.0, i0, 2
    j = exit_t
    while j > i0 and np.isnan(C[j]):
        j -= 1
    return banked + rest * (C[j] - e), j, 2


@njit(cache=True)
def _run(O, H, L, C, atr, K, onl, pdl, onh, pdh, mo, rth_o, pdc, pdo, zbl, zbh, zsl, zsh, tick, cost, ok,
         depth, liq, trig, t_end, bias, minrisk, maxrisk, stopbuf, tgt, minrr, rr, exit_t, be_r, part_r, part_f, side):
    n = O.shape[0]
    t_end = min(t_end, exit_t)      # kein Einstieg nach dem spaetesten Ausstieg (sonst Blick in die Vergangenheit)
    res = np.full((n, 8), np.nan)    # Richtung, Einstiegsminute, Einstieg, Stop, Ziel, Ausstiegsminute, R, Grund
    for d in range(n):
        if not ok[d]:
            continue
        a = atr[d]
        allow_l = True
        allow_s = True
        if bias == 1 or bias == 4:
            if np.isnan(mo[d]):
                allow_l = False; allow_s = False
            else:
                lo_ = K[d] < mo[d]
                if bias == 4:
                    lo_ = not lo_
                allow_l = lo_; allow_s = not lo_
        elif bias == 2 or bias == 5:
            lo_ = K[d] < rth_o[d]
            if bias == 5:
                lo_ = not lo_
            allow_l = lo_; allow_s = not lo_
        elif bias == 3:
            if np.isnan(pdc[d]):
                allow_l = False; allow_s = False
            else:
                allow_l = pdc[d] > pdo[d]; allow_s = not allow_l
        if side == 1:
            allow_s = False
        elif side == -1:
            allow_l = False
        li, le, ls, lt = -1, np.nan, np.nan, np.nan
        si, se, ss, stt = -1, np.nan, np.nan, np.nan
        M1 = np.arange(600)
        if allow_l:
            if trig == 1:
                o, h, l, c, m = _bars5(O[d], H[d], L[d], C[d])
                b930, b1000 = I0930 // 5, I1000 // 5
            else:
                o, h, l, c, m = O[d], H[d], L[d], C[d], M1
                b930, b1000 = I0930, I1000
            li, le, ls, lt = _scan(o, h, l, c, m, b930, b1000, a, K[d], onl[d], pdl[d], onh[d], pdh[d],
                                   zbl[d], zbh[d], tick, depth, liq, trig, t_end, minrisk, maxrisk,
                                   stopbuf, tgt, minrr, rr)
        if allow_s:
            if trig == 1:
                o, h, l, c, m = _bars5(-O[d], -L[d], -H[d], -C[d])
                b930, b1000 = I0930 // 5, I1000 // 5
            else:
                o, h, l, c, m = -O[d], -L[d], -H[d], -C[d], M1
                b930, b1000 = I0930, I1000
            si, se, ss, stt = _scan(o, h, l, c, m, b930, b1000, a, -K[d], -onh[d], -pdh[d], -onl[d], -pdl[d],
                                    -zsh[d], -zsl[d], tick, depth, liq, trig, t_end, minrisk, maxrisk,
                                    stopbuf, tgt, minrr, rr)
        if li < 0 and si < 0:
            continue
        if li >= 0 and si >= 0:
            if li == si:
                continue
            if li < si:
                si = -1
            else:
                li = -1
        if li >= 0:
            pnl, xi, why = _exit(O[d], H[d], L[d], C[d], li, le, ls, lt, trig == 3, exit_t, be_r, part_r, part_f)
            out = (1.0, float(li), le, ls, lt, float(xi), (pnl - cost[d]) / (le - ls), float(why))
            for q in range(8):
                res[d, q] = out[q]
        else:
            pnl, xi, why = _exit(-O[d], -L[d], -H[d], -C[d], si, se, ss, stt, trig == 3, exit_t, be_r, part_r, part_f)
            out = (-1.0, float(si), -se, -ss, -stt, float(xi), (pnl - cost[d]) / (se - ss), float(why))
            for q in range(8):
                res[d, q] = out[q]
    return res


def prep(S):
    """Arrays fuer _run aus dem Cache von po3_data.get()."""
    D = S["D"]
    kind = D.kind.iloc[0]
    tick = 0.25 if kind == "NQ" else 0.1
    cost = np.full(len(D), 1.0) if kind == "NQ" else 0.0032 * D.atr.values
    f = lambda c: D[c].values.astype(float)
    return (S["O"], S["H"], S["L"], S["C"], f("atr"), f("K"), f("onl"), f("pdl"), f("onh"), f("pdh"),
            f("mo"), f("rth_o"), f("pdc"), f("prth_o"),
            np.ascontiguousarray(S["fvg_bull"][:, :, 0]), np.ascontiguousarray(S["fvg_bull"][:, :, 1]),
            np.ascontiguousarray(S["fvg_bear"][:, :, 0]), np.ascontiguousarray(S["fvg_bear"][:, :, 1]),
            tick, cost, D.tradable.values.astype(np.bool_))


ORDER = ("depth", "liq", "trig", "t_end", "bias", "minrisk", "maxrisk", "stopbuf", "tgt", "minrr", "rr",
         "exit_t", "be_r", "part_r", "part_f", "side")


def run(S, P, arrs=None, **kw):
    p = dict(BASE)
    p.update(P)
    p.update(kw)
    arrs = arrs if arrs is not None else prep(S)
    args = []
    for k in ORDER:
        v = p[k]
        args.append(int(v) if k in ("liq", "trig", "t_end", "bias", "tgt", "exit_t", "side") else float(v))
    res = _run(*arrs, *args)
    D = S["D"]
    m = ~np.isnan(res[:, 0])
    T = pd.DataFrame(res[m], columns=["dir", "i_in", "entry", "stop", "target", "i_out", "R", "why"])
    T.insert(0, "day", D.day.values[m])
    T["atr"] = D.atr.values[m]
    T["risk_pts"] = (T.entry - T.stop).abs()
    T["t_in"] = [f"{(6 * 60 + int(i)) // 60:02d}:{(6 * 60 + int(i)) % 60:02d}" for i in T.i_in]
    T["t_out"] = [f"{(6 * 60 + int(i)) // 60:02d}:{(6 * 60 + int(i)) % 60:02d}" for i in T.i_out]
    T["why"] = T.why.map({0: "Stop", 1: "Ziel", 2: "Zeit", 3: "Einstand"})
    return T


def stats(T, ndays=None):
    if len(T) == 0:
        return dict(n=0)
    R = T.R.values
    eq = np.cumsum(R)
    dd = (eq - np.maximum.accumulate(np.r_[0, eq])[1:]).min()
    streak = best = 0
    for r in R:
        streak = streak + 1 if r <= 0 else 0
        best = max(best, streak)
    w, l = R[R > 0], R[R <= 0]
    weeks = ndays / 5 if ndays else np.nan
    return dict(n=len(R), per_week=len(R) / weeks if ndays else np.nan, long=int((T.dir > 0).sum()),
                short=int((T.dir < 0).sum()), hit=(R > 0).mean(), avg_win=w.mean() if len(w) else 0,
                avg_loss=l.mean() if len(l) else 0, E=R.mean(), sum=R.sum(),
                pf=w.sum() / -l.sum() if len(l) and l.sum() < 0 else np.inf,
                t=R.mean() / R.std(ddof=1) * np.sqrt(len(R)) if len(R) > 1 else np.nan,
                maxdd=dd, streak=best, med_risk_atr=(T.risk_pts / T.atr).median(),
                med_risk_pts=T.risk_pts.median())
