"""Mehrlagen-Kalibrierung des Beschleunigungssensors.

Idee: In Ruhe misst der Sensor nur die Schwerkraft, ihr Betrag ist in jeder Lage 1 g.
Gesucht sind Offset b und Skalenfaktor s pro Achse, so dass |s * (m - b)| = 1 g fuer alle
Lagen gilt. Die Lagen muessen nicht rechtwinklig sein, nur ruhig und verschieden.
Verfahren nach Tedaldi, Pretto, Menegatti (2014), hier ohne Achsen-Schiefstellung
(6 statt 9 Parameter). Quellen in docs/02_software/signalpipeline.md Kap. 7.

Mit genau 6 Lagen ist das Gleichungssystem gerade bestimmt: Der Restfehler wird null und
sagt nichts ueber die Guete. Erst ab etwa 9 Lagen ist der Restfehler eine Kontrolle.
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import least_squares


def fit_accel(means_g):
    """means_g: (N, 3) Mittelwerte in g, N >= 6. Rueckgabe: dict mit bias_g, scale,
    rms_vorher_mg, rms_nachher_mg, n."""
    m = np.asarray(means_g, float)
    if m.shape[0] < 6:
        raise ValueError("mindestens 6 Lagen noetig")

    def res(p):
        return np.linalg.norm((m - p[0:3]) * p[3:6], axis=1) - 1.0

    p0 = np.array([0.0, 0.0, 0.0, 1.0, 1.0, 1.0])
    sol = least_squares(res, p0)
    return {
        "bias_g": sol.x[0:3],
        "scale": sol.x[3:6],
        "rms_vorher_mg": float(np.sqrt(np.mean(res(p0) ** 2)) * 1e3),
        "rms_nachher_mg": float(np.sqrt(np.mean(res(sol.x) ** 2)) * 1e3),
        "n": int(m.shape[0]),
        "ok": bool(sol.success),
    }


def apply_accel(acc_g, cal):
    return (np.asarray(acc_g, float) - cal["bias_g"]) * cal["scale"]
