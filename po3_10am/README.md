# 10:00-PO3 / Key Open Model (Powell Trades) auf NQ und CFD

Getestet wurde eine vorgegebene Strategie, nicht nach einer neuen gesucht. Zuerst lief die Strategie mit festen Regeln, die vor dem ersten Ergebnis aufgeschrieben wurden. Danach wurden Einstieg und Ausstieg verändert. Diese Änderungen wurden nach der Methodik von `open_drive/` nur auf CFD 2016–2022 ausgewählt, eingefroren, committet und erst danach einmal auf NQ 2023–2025 geprüft.

## Ergebnis in einem Satz

**Die Strategie hat in diesen Daten keinen nachweisbaren Vorteil**, weder in der Grundform noch nach der Optimierung. Die Optimierung hat auf CFD scheinbar geholfen (+0,08 → +0,20 R je Trade), auf NQ aber verschlechtert (−0,11 → −0,29 R je Trade). Das ist das typische Muster von Overfitting.

| | CFD 2016–2022 Basis | CFD Auswahl (In-Sample) | NQ 2023–2025 Basis | NQ Auswahl (Out-of-Sample) |
|---|---|---|---|---|
| Trades | 1.365 | 447 | 665 | 216 |
| Trades pro Woche | 4,57 | 1,49 | 4,61 | 1,50 |
| Trefferquote | 23,5 % | 26,0 % | 19,7 % | 16,2 % |
| Ø Gewinn / Ø Verlust | +3,70 / −1,03 R | +3,72 / −1,03 R | +3,67 / −1,04 R | +3,56 / −1,04 R |
| **E je Trade** | **+0,079 R** | **+0,202 R** | **−0,109 R** | **−0,293 R** |
| 95-%-Intervall für E | −0,04 bis +0,20 | −0,02 bis +0,43 | −0,27 bis +0,06 | −0,56 bis +0,04 |
| Summe | +108 R | +90 R | −72 R | −63 R |
| Profitfaktor | 1,10 | 1,27 | 0,87 | 0,66 |
| t-Wert | +1,32 | +1,79 | −1,33 | −1,91 |
| Größter Drawdown | −47 R | −34 R | −111 R | −81 R |
| Längste Verlustserie | 27 | 20 | 26 | 16 |

![Kapitalkurven](results/final_equity.png)

## Die Regeln (Basis, vor dem ersten Test festgelegt)

Die Beschreibung der Strategie ist diskretionär („klarer Docht“, „HTF-Konfluenz“). Ein Backtest braucht eindeutige Regeln. Die folgende Übersetzung ist eine von mehreren möglichen; die wichtigsten Alternativen wurden in Teil 2 als Varianten getestet.

| Baustein | Regel im Code |
|---|---|
| Key Open K | Eröffnungskurs der 1-Min-Kerze um 10:00 New York (= Open der 4H-Kerze 10:00–14:00; 4H-Kerzen beginnen um 18, 22, 2, 6, 10 und 14 Uhr) |
| Manipulation (PO3) | Ab 10:00 handelt der Kurs unter K (für Long) bzw. über K (für Short). Der Docht muss mindestens 0,05 ATR tief sein („klarer Docht“). |
| Liquidität / HTF-Level | Das Manipulationstief muss Liquidität nehmen: unter das Tief 09:30–09:59, das Tief der 4H-Kerze 06:00–09:59, das Overnight-Tief (18:00–09:29) oder das Vortagestief fallen, oder in ein aktives bullisches 4H-FVG unter K tippen. Short spiegelbildlich. |
| Einstieg (CISD) | 1-Min-Change in State of Delivery: Die Serie roter Kerzen, die das Tief gebildet hat, hat einen Eröffnungskurs. Der erste Schlusskurs darüber ist das Signal. Einstieg zum Schlusskurs dieser Kerze, spätestens 11:59. |
| Stop | 1 Tick hinter dem Manipulationstief |
| Ziel | die nächste gegenüberliegende Liquidität mit mindestens 3 R Abstand: Hoch seit 09:30 („NY-AM-Hoch“), Hoch 06:00–09:59, Overnight-Hoch, Vortageshoch. Gibt es keine, wird nicht gehandelt. |
| Ausstieg | Stop, Ziel oder spätestens 15:59 zum Schlusskurs. Liegen Stop und Ziel in derselben Kerze, gilt der Stop (vorsichtige Annahme). |
| Sonstiges | höchstens 1 Trade pro Tag; der zeitlich erste Long- oder Short-Einstieg zählt |
| Kosten | NQ 1 Punkt je Trade; CFD 0,0032 ATR (derselbe Anteil der ATR wie im übrigen Repo) |
| ATR | Durchschnitt der Tagesspanne (Sitzung ab 18:00) der letzten 14 abgeschlossenen Sitzungen |

Zwei Trades wurden Kerze für Kerze von Hand nachgerechnet (NQ 18.01.2023 Short, 19.01.2023 Long). Key Open, Sweep, CISD-Level, Stop, Ziel und Ergebnis stimmen mit den Regeln überein.

## Grundbegriffe, ausführlich

**R (Risiko-Einheit).** Ein Trade wird nicht in Dollar gemessen, sondern in Vielfachen dessen, was er riskiert. Abstand Einstieg bis Stop = 1 R. Wird der Stop getroffen, ist das Ergebnis −1 R (plus Kosten, daher etwa −1,03 R). Läuft der Kurs 3-mal so weit in die richtige Richtung, sind es +3 R. So werden Tage mit 10-Punkte-Stop und Tage mit 40-Punkte-Stop vergleichbar.

**E je Trade (Erwartungswert).** Der Durchschnitt aller Trade-Ergebnisse in R. Ist er positiv, verdient die Strategie im Mittel. Er hängt an Trefferquote und Gewinngröße:

  E = Trefferquote × Ø Gewinn + (1 − Trefferquote) × Ø Verlust

Beispiel NQ Basis: 0,197 × 3,67 + 0,803 × (−1,04) ≈ 0,72 − 0,84 = −0,11 R. Bei Gewinnen von rund +3,7 R und Verlusten von −1,04 R liegt die Gewinnschwelle bei einer Trefferquote von 1,04 / (3,67 + 1,04) ≈ **22 %**. CFD lag mit 23,5 % knapp darüber, NQ mit 19,7 % knapp darunter. Der ganze Unterschied zwischen „verdient“ und „verliert“ sind hier zwei bis drei Prozentpunkte Trefferquote.

**t-Wert.** Er misst, ob ein E von null unterscheidbar ist: t = E / (Standardabweichung der Trade-Ergebnisse) × √(Anzahl Trades). Die Ergebnisse streuen stark: meist −1 R, gelegentlich +3 bis +12 R. Deshalb braucht man viele Trades, um einen kleinen Vorteil zu erkennen. Faustregel: Erst ab |t| > 2 ist ein Effekt einigermaßen sicher von Zufall zu trennen, und bei vielen getesteten Varianten muss die Schwelle noch höher liegen (siehe unten). Keine Zahl in der Tabelle erreicht +2.

**Bootstrap-Intervall.** Die Trades werden 10.000-mal mit Zurücklegen neu gezogen, jedes Mal wird E berechnet. Die mittleren 95 % dieser Werte geben an, wie weit E allein durch die Auswahl der Tage schwanken kann. Alle vier Intervalle enthalten die Null, also ist keines der Ergebnisse von „kein Vorteil“ zu unterscheiden.

**Profitfaktor.** Summe aller Gewinne geteilt durch Summe aller Verluste. Unter 1 heißt: Es geht mehr verloren als gewonnen wird.

**In-Sample / Out-of-Sample.** In-Sample sind die Daten, auf denen etwas ausgewählt wurde. Dort sieht das Ergebnis fast immer gut aus, weil die Auswahl die Zufallsschwankungen dieser Daten mit ausnutzt. Out-of-Sample sind Daten, die bei der Auswahl nicht angesehen wurden. Nur dort zeigt sich, ob die Verbesserung echt ist.

**Overfitting.** Man passt Regeln so lange an, bis sie die Vergangenheit gut erklären. Dabei lernt man aber das Rauschen dieser Vergangenheit mit, nicht nur ein echtes Muster. Erkennungszeichen: In-Sample besser, Out-of-Sample gleich oder schlechter, und die Rangfolge der Varianten wechselt von Zeitraum zu Zeitraum.

## Teil 1: die Basisregeln unverändert

`po3_baseline.py` → `results/baseline.txt`, `results/baseline_equity.png`

**NQ 2023–2025:** 665 Trades (4,6 pro Woche), Treffer 19,7 %, E −0,109 R, Summe −72 R, t −1,33.

- Jahre: 2023 +0,02 R, 2024 −0,05 R, 2025 −0,31 R je Trade. Ab Herbst 2023 geht die Kurve fast stetig nach unten.
- Long ±0 (−0,006 R), Short −0,19 R. In einem stark steigenden Markt (NQ von 11.000 auf 25.000) waren die Shorts das Problem.
- Exits: 528 Stop, 86 Ziel, 51 Zeit. Ø Stop 27,5 Punkte (0,09 ATR).
- Auch ohne Kosten bleibt E negativ (−0,065 R). Die Kosten sind also nicht die Ursache.

**CFD 2016–2022:** 1.365 Trades, Treffer 23,5 %, E +0,079 R, Summe +108 R, t +1,32.

- **Der gesamte Gewinn stammt aus 2020** (+109 R). Die übrigen sechs Jahre zusammen: −0,5 R. 2018, 2019, 2021 und 2022 waren negativ.
- Bei 3 Punkten Kosten (auf NQ-Größe skaliert) ist auch CFD bei null.

**Weitere Beobachtungen**

- Die Basisregeln handeln an 92 % aller Tage. Das „selektive Warten auf einen klaren 4H-Docht“ lässt sich mechanisch kaum fassen: Fast jeden Tag läuft der Kurs nach 10:00 irgendwann unter oder über K und nimmt dabei irgendein Level. Strengere Varianten (tieferer Docht, nur HTF-Level, nur 4H-FVG) wurden in Teil 2 getestet und haben ebenfalls keinen stabilen Vorteil gebracht.
- Der Hebel liegt bei wenigen Trades: Ein Stop direkt hinter einem 1-Min-Docht ist klein (Median 0,09 ATR). Dadurch sind Ziele von 3 bis 12 R möglich, aber die Trefferquote ist niedrig. Auf NQ liegen die größten Gewinne bei +12 R. Ohne die drei besten Trades wären es −106 R statt −72 R.

## Teil 2: Veränderungen an Einstieg und Ausstieg (Auswahl nur auf CFD)

`po3_optimize.py` → `results/optimize_log.txt`, `selection.json`

**Vorgehen** (wie in `open_drive/`, vor dem ersten Lauf festgelegt):

1. Daten für die Auswahl: nur CFD. Stufe A = 12/2016–2020 (994 Tage), Stufe B = 2021–2022 (501 Tage). NQ wurde in diesem Schritt nicht angesehen.
2. Jede Variante ändert genau einen Parameter. Sie gilt nur als besser, wenn E je Trade **in A und in B** steigt und in beiden Stufen mindestens 1 Trade pro Woche bleibt.
3. Plateau-Regel: Bei Parametern mit Reihenfolge (z. B. Dochttiefe 0 / 0,025 / 0,05 / 0,1 …) muss auch ein Nachbarwert in A und B besser sein. Ein einzelner Ausreißer-Wert zählt nicht.
4. Die besten Varianten werden nacheinander kombiniert und nur behalten, wenn die Kombination wieder in A und B besser ist. Dann folgt ein zweiter Durchlauf um die neue Referenz.
5. Ergebnis einfrieren (`selection.json`), committen, erst danach NQ prüfen.

**Getestete Veränderungen** (15 Gruppen, 117 Varianten in zwei Durchläufen):

| Gruppe | Werte |
|---|---|
| Dochttiefe | 0 / 0,025 / **0,05** / 0,1 / 0,15 / 0,2 / 0,3 ATR |
| Liquidität | keine / **jede inkl. 09:30–10:00 und 4H-FVG** / nur HTF-Level (4H 06–10, Overnight, Vortag) / nur 4H-FVG / HTF-Level oder 4H-FVG |
| Auslöser | **1-Min-CISD** / 5-Min-CISD / 1-Min-FVG (Einstieg zum Schluss) / Limit am 1-Min-FVG (20 Min gültig) |
| Einstieg bis | 10:30 / 11:00 / 11:30 / **12:00** / 13:00 / 14:00 |
| Bias | **keiner** / Midnight Open (Long nur unter 00:00-Open) / Judas (Long nur, wenn 09:30–10:00 gefallen) / Vortagesrichtung / Gegenteil von Midnight / Gegenteil von Judas |
| Richtung | **beide** / nur Long / nur Short |
| Mindest-Stop | **0** / 0,02 / 0,04 / 0,06 / 0,1 ATR |
| Höchst-Stop | 0,1 / 0,15 / 0,2 / 0,3 ATR / **keiner** |
| Stop-Puffer hinter dem Docht | **0** / 0,02 / 0,05 / 0,1 ATR |
| Ziel | Liquidität ab 1 / 1,5 / 2 / **3** / 4 / 5 R; festes Ziel 1 / 1,5 / 2 / 3 / 4 / 5 R; kein Ziel |
| Spätester Ausstieg | 11:00 / 12:00 / 14:00 (4H-Schluss) / **15:59** |
| Stop auf Einstand | **aus** / ab 1 / 1,5 / 2 R |
| Teilverkauf 50 % | **aus** / bei 1 / 1,5 / 2 R, Rest mit Stop auf Einstand |

(fett = Basis)

**Ausgewählt (eingefroren vor der NQ-Prüfung):**

- `liq = 2`: Nur Sweeps von HTF-Leveln zählen (Tief der 4H-Kerze 06–10, Overnight-Tief, Vortagestief). Sweeps des 09:30–10:00-Tiefs und 4H-FVGs zählen nicht mehr.
- `bias = 5`: Gehandelt wird nur in Richtung der ersten halben Stunde. Long nur, wenn K über dem 09:30-Open liegt, Short nur, wenn K darunter liegt. Das ist **das Gegenteil** der verbreiteten Judas-Swing-Idee („die erste Bewegung ist die Falle“). Schon das war ein Warnzeichen.

Alle anderen Veränderungen haben die Regel nicht bestanden. Besonders deutlich schlechter waren 5-Min-CISD, Stop-Puffer (jeder Puffer kostet viel, weil das R kleiner wird), Teilverkauf und Stop auf Einstand.

## Teil 3: Prüfung auf NQ und Overfitting-Diagnose

`po3_final.py` → `results/final.txt`, `results/variants_all.csv`

**1. Out-of-Sample-Ergebnis:** Die Auswahl ist auf NQ **schlechter** als die Basis (E −0,293 statt −0,109 R). In zwei der drei Jahre ist sie deutlich negativ (2023 −0,34 R, 2024 −0,43 R, 2025 −0,04 R). Ohne einen einzelnen +23-R-Trade am 02.09.2025 wäre sie noch tiefer im Minus. Pro Handelstag gerechnet unterscheiden sich Basis und Auswahl auf NQ nicht (t = +0,15).

**2. Wie viel Glück steckt in der CFD-Auswahl? (Zufallsfilter-Test)** Die Auswahl behält 281 von 901 Basis-Trades in A und 166 von 464 in B. Ich habe 20.000-mal zufällig gleich viele Trades gezogen und gezählt, wie oft der Zufall in A **und** B mindestens denselben Zuwachs schafft wie die Auswahl: in **1,9 %** der Fälle. Das klingt selten. Bei 117 getesteten Varianten erwartet man aber rein zufällig etwa 2 solcher „Treffer“, und genau 2 Änderungen wurden gefunden. Das Ergebnis der Auswahl ist also genau das, was der Zufall bei so vielen Versuchen liefern würde.

**3. Überträgt sich irgendeine Verbesserung von einem Zeitraum auf den nächsten?** Für alle 70 Einzel-Änderungen (je Referenz) wurde E in A, B und NQ berechnet und die Rangfolge verglichen (Spearman-Rangkorrelation; +1 = gleiche Reihenfolge, 0 = kein Zusammenhang, −1 = umgekehrte Reihenfolge):

| Referenz | A ↔ B | A ↔ NQ | B ↔ NQ |
|---|---|---|---|
| Basis | −0,03 | −0,20 | +0,05 |
| `liq=2` | +0,19 | −0,13 | −0,26 |

Alle Werte liegen nahe null oder sind negativ. Welche Variante in einem Zeitraum gut ist, sagt nichts darüber, welche im nächsten gut ist. Damit misst jede Optimierung über diese Parameter im Wesentlichen Rauschen. Das ist der klarste Nachweis von Overfitting in dieser Studie.

**4. Ein gefundener und behobener Fehler.** Im ersten Durchlauf zeigte „Ausstieg spätestens 11:00“ auf CFD und NQ t-Werte bis 7,9 und kaum Drawdown. Das war zu gut, um wahr zu sein. Ursache: Einstiege waren bis 11:59 erlaubt. Lag der späteste Ausstieg (11:00) vor dem Einstieg, rechnete die Engine mit dem 11:00-Schlusskurs, also einem Kurs aus der Vergangenheit des Trades (Look-ahead). Behoben: Das Einstiegsfenster endet jetzt spätestens zur Ausstiegszeit. Korrigiert ist die Variante in A und B schlechter als die Basis. Die eingefrorene Auswahl war nicht betroffen und ist Wert für Wert unverändert. Die Variante war an der Plateau-Regel gescheitert, und genau dafür ist diese Regel da.

**5. Explorative Kandidaten** (vor der NQ-Prüfung in `selection.json` als „nur zur Information“ markiert):

| Kandidat | CFD E | NQ E |
|---|---|---|
| Auswahl + kein Ziel (bis 15:59 halten) | +0,287 R | −0,199 R |
| Auswahl + Ausstieg 11:00 | +0,166 R | −0,053 R |
| Basis + Ausstieg 11:00 | +0,005 R | −0,017 R |

Auch hier: Was auf CFD gut aussieht, ist auf NQ negativ.

## Einordnung

- Das deckt sich mit dem Hinweis in der Strategiebeschreibung, dass automatisierte Tests „gemischte Ergebnisse“ liefern. In diesen Daten ist das Ergebnis sogar eindeutig: Auf NQ 2023–2025 ist die mechanische Umsetzung negativ, auf CFD 2016–2022 nur dank 2020 positiv.
- Die Ergebnisse gelten für **diese mechanische Übersetzung**. Ein diskretionärer Trader filtert mit Ermessen, das sich nicht exakt nachbauen lässt. Die naheliegenden Formen von Selektivität (tieferer Docht, nur HTF-Level, nur 4H-FVG, Bias-Filter, späterer oder früherer Einstieg) wurden aber getestet, und keine hat einen stabilen Vorteil gezeigt.
- Nicht modelliert: Rejection Blocks als eigenes Level, iFVG-Einstiege, Nachrichten-Tage, Slippage über 1 Punkt hinaus. Bei Stops von im Median 25–30 NQ-Punkten kostet jeder weitere Punkt Slippage rund 0,04 R je Trade.

## Dateien

| Datei | Inhalt |
|---|---|
| `po3_data.py` | Tagesraster 06:00–15:59, ATR, Overnight-/Vortages-Level, Midnight Open, aktive 4H-FVGs; Cache in `cache/` |
| `po3_engine.py` | Regeln (`BASE`) und Simulation (numba); Short = gespiegelte Long-Logik |
| `po3_baseline.py` | Teil 1 |
| `po3_optimize.py` | Teil 2, schreibt `selection.json` |
| `po3_final.py` | Teil 3 |
| `results/` | Textausgaben, Trade-Listen (CSV), Kapitalkurven |

```bash
pip install numpy pandas scipy numba matplotlib
python po3_10am/po3_data.py        # Cache bauen (~10 s)
python po3_10am/po3_baseline.py
python po3_10am/po3_optimize.py
python po3_10am/po3_final.py
```
