# Simulation: Vergleich der Auswerteverfahren

Automatisch erzeugt von `scripts/sim_eval.py`, 20 Läufe pro Szenario, 416 Hz.
**Nur Simulation.** Montage, Sensorfehler und Rauschen werden pro Lauf neu gewürfelt.
Fehler der mittleren konzentrischen Geschwindigkeit (MV) gegen die bekannte Wahrheit.
Spalte «gefunden»: richtig zugeordnete Wiederholungen / wahre Anzahl (erkannte Anzahl).

## A Pause, mittel, kalibriert

Wahre MV 0.60 m/s, wahre Spitze 1.05 m/s.

| Verfahren | gefunden | MV Bias m/s | MV Streuung m/s | MV mittl. Fehler % | Spitze Bias m/s |
|---|---|---|---|---|---|
| Kreisel, nur Satzgrenzen | 100/100 (100) | +0.000 | 0.002 | 0.2 | +0.001 |
| Mahony, nur Satzgrenzen | 100/100 (100) | +0.000 | 0.002 | 0.2 | +0.001 |
| VQF, nur Satzgrenzen | 100/100 (100) | +0.000 | 0.002 | 0.2 | +0.001 |
| Kreisel, Ruhephasen einfach | 100/100 (100) | +0.001 | 0.002 | 0.2 | +0.001 |
| Kreisel, Ruhephasen streng | 100/100 (100) | +0.001 | 0.002 | 0.2 | +0.001 |
| Kreisel, Ruhephasen streng + Weg | 100/100 (100) | +0.001 | 0.002 | 0.2 | +0.001 |
| VQF offline, Ruhephasen streng + Weg | 100/100 (100) | +0.001 | 0.002 | 0.2 | +0.001 |
| Kreisel, Hochpass 0,2 Hz | 100/100 (100) | -0.028 | 0.007 | 4.6 | -0.097 |

## B Pause, mittel, unkalibriert

Wahre MV 0.60 m/s, wahre Spitze 1.05 m/s.

| Verfahren | gefunden | MV Bias m/s | MV Streuung m/s | MV mittl. Fehler % | Spitze Bias m/s |
|---|---|---|---|---|---|
| Kreisel, nur Satzgrenzen | 100/100 (100) | -0.000 | 0.006 | 0.8 | -0.001 |
| Mahony, nur Satzgrenzen | 100/100 (100) | -0.000 | 0.006 | 0.8 | -0.001 |
| VQF, nur Satzgrenzen | 100/100 (100) | -0.000 | 0.006 | 0.8 | -0.001 |
| Kreisel, Ruhephasen einfach | 100/100 (100) | -0.000 | 0.006 | 0.8 | -0.001 |
| Kreisel, Ruhephasen streng | 100/100 (100) | -0.000 | 0.006 | 0.8 | -0.001 |
| Kreisel, Ruhephasen streng + Weg | 100/100 (100) | -0.000 | 0.006 | 0.8 | -0.001 |
| VQF offline, Ruhephasen streng + Weg | 100/100 (100) | -0.000 | 0.006 | 0.8 | -0.001 |
| Kreisel, Hochpass 0,2 Hz | 100/100 (100) | -0.029 | 0.009 | 4.8 | -0.099 |

## C ohne Pause, mittel, kalibriert

Wahre MV 0.57 m/s, wahre Spitze 0.88 m/s.

| Verfahren | gefunden | MV Bias m/s | MV Streuung m/s | MV mittl. Fehler % | Spitze Bias m/s |
|---|---|---|---|---|---|
| Kreisel, nur Satzgrenzen | 120/120 (120) | -0.001 | 0.002 | 0.3 | -0.001 |
| Mahony, nur Satzgrenzen | 120/120 (120) | -0.001 | 0.002 | 0.3 | -0.001 |
| VQF, nur Satzgrenzen | 120/120 (120) | -0.001 | 0.002 | 0.3 | -0.001 |
| Kreisel, Ruhephasen einfach | 120/120 (120) | -0.001 | 0.002 | 0.3 | -0.001 |
| Kreisel, Ruhephasen streng | 120/120 (120) | -0.001 | 0.002 | 0.3 | -0.001 |
| Kreisel, Ruhephasen streng + Weg | 120/120 (120) | +0.000 | 0.002 | 0.2 | +0.001 |
| VQF offline, Ruhephasen streng + Weg | 120/120 (120) | +0.000 | 0.002 | 0.2 | +0.001 |
| Kreisel, Hochpass 0,2 Hz | 120/120 (120) | -0.015 | 0.023 | 3.3 | -0.023 |

## D ohne Pause, mittel, unkalibriert

Wahre MV 0.57 m/s, wahre Spitze 0.88 m/s.

| Verfahren | gefunden | MV Bias m/s | MV Streuung m/s | MV mittl. Fehler % | Spitze Bias m/s |
|---|---|---|---|---|---|
| Kreisel, nur Satzgrenzen | 120/120 (120) | -0.001 | 0.005 | 0.7 | -0.002 |
| Mahony, nur Satzgrenzen | 120/120 (120) | -0.001 | 0.005 | 0.7 | -0.002 |
| VQF, nur Satzgrenzen | 120/120 (120) | -0.001 | 0.005 | 0.7 | -0.002 |
| Kreisel, Ruhephasen einfach | 120/120 (120) | -0.001 | 0.005 | 0.7 | -0.002 |
| Kreisel, Ruhephasen streng | 120/120 (120) | -0.001 | 0.005 | 0.7 | -0.002 |
| Kreisel, Ruhephasen streng + Weg | 120/120 (120) | +0.000 | 0.005 | 0.7 | +0.001 |
| VQF offline, Ruhephasen streng + Weg | 120/120 (120) | +0.000 | 0.005 | 0.7 | +0.001 |
| Kreisel, Hochpass 0,2 Hz | 120/120 (120) | -0.016 | 0.023 | 3.3 | -0.023 |

## E ohne Pause, schnell und leicht

Wahre MV 1.43 m/s, wahre Spitze 2.24 m/s.

| Verfahren | gefunden | MV Bias m/s | MV Streuung m/s | MV mittl. Fehler % | Spitze Bias m/s |
|---|---|---|---|---|---|
| Kreisel, nur Satzgrenzen | 160/160 (160) | -0.006 | 0.006 | 0.5 | -0.010 |
| Mahony, nur Satzgrenzen | 160/160 (160) | -0.001 | 0.018 | 1.0 | +0.054 |
| VQF, nur Satzgrenzen | 160/160 (160) | -0.006 | 0.006 | 0.5 | -0.009 |
| Kreisel, Ruhephasen einfach | 160/160 (160) | -0.006 | 0.006 | 0.5 | -0.010 |
| Kreisel, Ruhephasen streng | 160/160 (160) | -0.006 | 0.006 | 0.5 | -0.010 |
| Kreisel, Ruhephasen streng + Weg | 160/160 (160) | -0.008 | 0.009 | 0.7 | -0.002 |
| VQF offline, Ruhephasen streng + Weg | 160/160 (160) | -0.007 | 0.009 | 0.7 | -0.002 |
| Kreisel, Hochpass 0,2 Hz | 160/160 (160) | -0.014 | 0.030 | 1.6 | -0.012 |

## F ohne Pause, langsam und schwer

Wahre MV 0.21 m/s, wahre Spitze 0.31 m/s.

| Verfahren | gefunden | MV Bias m/s | MV Streuung m/s | MV mittl. Fehler % | Spitze Bias m/s |
|---|---|---|---|---|---|
| Kreisel, nur Satzgrenzen | 100/100 (100) | -0.000 | 0.001 | 0.5 | -0.001 |
| Mahony, nur Satzgrenzen | 100/100 (100) | -0.000 | 0.001 | 0.5 | -0.001 |
| VQF, nur Satzgrenzen | 100/100 (100) | -0.000 | 0.001 | 0.5 | -0.001 |
| Kreisel, Ruhephasen einfach | 0/100 (0) | | | | |
| Kreisel, Ruhephasen streng | 100/100 (100) | -0.000 | 0.001 | 0.5 | -0.001 |
| Kreisel, Ruhephasen streng + Weg | 100/100 (100) | +0.000 | 0.001 | 0.3 | +0.000 |
| VQF offline, Ruhephasen streng + Weg | 100/100 (100) | +0.000 | 0.001 | 0.3 | +0.000 |
| Kreisel, Hochpass 0,2 Hz | 100/100 (100) | -0.049 | 0.010 | 23.5 | -0.077 |

## G ohne Pause, 12 Wiederholungen

Wahre MV 0.57 m/s, wahre Spitze 0.88 m/s.

| Verfahren | gefunden | MV Bias m/s | MV Streuung m/s | MV mittl. Fehler % | Spitze Bias m/s |
|---|---|---|---|---|---|
| Kreisel, nur Satzgrenzen | 240/240 (240) | -0.001 | 0.002 | 0.3 | -0.001 |
| Mahony, nur Satzgrenzen | 240/240 (240) | -0.001 | 0.002 | 0.3 | -0.001 |
| VQF, nur Satzgrenzen | 240/240 (240) | -0.001 | 0.002 | 0.3 | -0.001 |
| Kreisel, Ruhephasen einfach | 240/240 (240) | -0.001 | 0.002 | 0.3 | -0.001 |
| Kreisel, Ruhephasen streng | 240/240 (240) | -0.001 | 0.002 | 0.3 | -0.001 |
| Kreisel, Ruhephasen streng + Weg | 240/240 (240) | -0.000 | 0.002 | 0.3 | +0.000 |
| VQF offline, Ruhephasen streng + Weg | 240/240 (240) | -0.000 | 0.002 | 0.3 | +0.000 |
| Kreisel, Hochpass 0,2 Hz | 240/240 (240) | -0.012 | 0.017 | 2.4 | -0.018 |

## H Beinpresse 45 Grad, ohne Pause

Wahre MV 0.51 m/s, wahre Spitze 0.79 m/s.

| Verfahren | gefunden | MV Bias m/s | MV Streuung m/s | MV mittl. Fehler % | Spitze Bias m/s |
|---|---|---|---|---|---|
| Kreisel, nur Satzgrenzen | 120/120 (120) | -0.001 | 0.003 | 0.4 | -0.002 |
| Mahony, nur Satzgrenzen | 120/120 (120) | -0.040 | 0.028 | 8.4 | -0.064 |
| VQF, nur Satzgrenzen | 120/120 (120) | +0.018 | 0.008 | 3.6 | +0.035 |
| Kreisel, Ruhephasen einfach | 120/120 (120) | -0.001 | 0.002 | 0.3 | -0.002 |
| Kreisel, Ruhephasen streng | 120/120 (120) | -0.001 | 0.002 | 0.3 | -0.002 |
| Kreisel, Ruhephasen streng + Weg | 120/120 (120) | +0.000 | 0.001 | 0.2 | -0.000 |
| VQF offline, Ruhephasen streng + Weg | 120/120 (120) | -0.000 | 0.002 | 0.3 | -0.000 |
| Kreisel, Hochpass 0,2 Hz | 120/120 (120) | -0.014 | 0.020 | 3.3 | -0.021 |

## I Stange dreht 15 Grad pro Wiederholung

Wahre MV 0.57 m/s, wahre Spitze 0.88 m/s.

| Verfahren | gefunden | MV Bias m/s | MV Streuung m/s | MV mittl. Fehler % | Spitze Bias m/s |
|---|---|---|---|---|---|
| Kreisel, nur Satzgrenzen | 120/120 (120) | -0.000 | 0.004 | 0.6 | -0.000 |
| Mahony, nur Satzgrenzen | 120/120 (120) | -0.001 | 0.004 | 0.6 | -0.000 |
| VQF, nur Satzgrenzen | 120/120 (120) | -0.000 | 0.004 | 0.6 | -0.000 |
| Kreisel, Ruhephasen einfach | 120/120 (120) | -0.000 | 0.004 | 0.6 | -0.000 |
| Kreisel, Ruhephasen streng | 120/120 (120) | -0.000 | 0.004 | 0.6 | -0.000 |
| Kreisel, Ruhephasen streng + Weg | 120/120 (120) | +0.001 | 0.004 | 0.6 | +0.002 |
| VQF offline, Ruhephasen streng + Weg | 120/120 (120) | +0.001 | 0.004 | 0.6 | +0.002 |
| Kreisel, Hochpass 0,2 Hz | 120/120 (120) | -0.015 | 0.023 | 3.2 | -0.022 |
| Kreisel, Ruhephasen streng + Weg, mit Hebelarm | 120/120 (120) | -0.000 | 0.001 | 0.2 | -0.000 |
| wie oben, Spitze mit Tiefpass 10 Hz | 120/120 (120) | -0.000 | 0.001 | 0.2 | -0.000 |

## K Sticking Point, mit Pausen

Wahre MV 0.17 m/s, wahre Spitze 0.45 m/s.

| Verfahren | gefunden | MV Bias m/s | MV Streuung m/s | MV mittl. Fehler % | Spitze Bias m/s |
|---|---|---|---|---|---|
| Kreisel, nur Satzgrenzen | 80/80 (80) | -0.000 | 0.001 | 0.6 | -0.000 |
| Mahony, nur Satzgrenzen | 80/80 (80) | -0.000 | 0.001 | 0.6 | -0.000 |
| VQF, nur Satzgrenzen | 80/80 (80) | -0.000 | 0.001 | 0.6 | -0.000 |
| Kreisel, Ruhephasen einfach | 0/80 (160) | | | | |
| Kreisel, Ruhephasen streng | 80/80 (80) | +0.000 | 0.001 | 0.3 | +0.000 |
| Kreisel, Ruhephasen streng + Weg | 80/80 (80) | +0.000 | 0.000 | 0.2 | +0.000 |
| VQF offline, Ruhephasen streng + Weg | 80/80 (80) | +0.000 | 0.000 | 0.2 | +0.000 |
| Kreisel, Hochpass 0,2 Hz | 0/80 (160) | | | | |

## L Stress: unkalibriert, Drehung 10 Grad, Schwingung 15 Hz, Gyro 5 ms versetzt

Wahre MV 0.57 m/s, wahre Spitze 0.88 m/s.

| Verfahren | gefunden | MV Bias m/s | MV Streuung m/s | MV mittl. Fehler % | Spitze Bias m/s |
|---|---|---|---|---|---|
| Kreisel, nur Satzgrenzen | 120/120 (120) | -0.001 | 0.008 | 1.1 | +0.020 |
| Mahony, nur Satzgrenzen | 120/120 (120) | -0.001 | 0.008 | 1.1 | +0.020 |
| VQF, nur Satzgrenzen | 120/120 (120) | -0.001 | 0.008 | 1.1 | +0.020 |
| Kreisel, Ruhephasen einfach | 120/120 (120) | -0.001 | 0.008 | 1.1 | +0.020 |
| Kreisel, Ruhephasen streng | 120/120 (120) | -0.001 | 0.008 | 1.1 | +0.020 |
| Kreisel, Ruhephasen streng + Weg | 120/120 (120) | +0.001 | 0.008 | 1.2 | +0.023 |
| VQF offline, Ruhephasen streng + Weg | 120/120 (120) | +0.001 | 0.008 | 1.2 | +0.023 |
| Kreisel, Hochpass 0,2 Hz | 120/120 (120) | -0.015 | 0.023 | 3.3 | -0.001 |
| Kreisel, Ruhephasen streng + Weg, mit Hebelarm | 120/120 (120) | +0.000 | 0.007 | 1.1 | +0.022 |
| wie oben, Spitze mit Tiefpass 10 Hz | 120/120 (120) | +0.000 | 0.007 | 1.1 | +0.005 |

