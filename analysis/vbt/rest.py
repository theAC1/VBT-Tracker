"""Ruhe-Erkennung aus Gyro und Accelerometer.

Prinzip wie beim SHOE-Detektor (beide Sensoren ueber ein kurzes Fenster), aber
ueber die Streuung statt ueber den Betrag. So stoert ein Gyro-Offset nicht.
Grenze des Verfahrens: Gleichfoermige Bewegung ist von Ruhe nicht unterscheidbar.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import uniform_filter1d

from . import G


def _runs(mask, min_len):
    """Zusammenhaengende True-Bereiche als Liste (i0, i1), i1 exklusiv."""
    m = np.concatenate([[False], mask, [False]])
    d = np.diff(m.astype(np.int8))
    starts = np.flatnonzero(d == 1)
    ends = np.flatnonzero(d == -1)
    return [(int(a), int(b)) for a, b in zip(starts, ends) if b - a >= min_len]


def detect_rest(acc, gyro, fs, win_s=0.25, gyro_std_thr=np.radians(0.6),
                acc_std_thr=0.10, g_ref=G, g_tol=0.8, min_dur_s=0.3):
    """Kandidaten fuer Ruhephasen.

    g_ref: erwarteter Betrag der Beschleunigung in Ruhe. Mit dem Wert aus einer
    sicheren Ruhephase desselben Satzes kann g_tol eng gewaehlt werden. Das
    verhindert falsche Ruhephasen bei langsamer, beschleunigter Bewegung.
    """
    n = max(3, int(round(win_s * fs)))

    def roll_var(x):
        m = uniform_filter1d(x, n, axis=0, mode="nearest")
        m2 = uniform_filter1d(x * x, n, axis=0, mode="nearest")
        return np.clip(m2 - m * m, 0.0, None).sum(axis=1)

    g_std = np.sqrt(roll_var(gyro))
    a_std = np.sqrt(roll_var(acc))
    a_norm = uniform_filter1d(np.linalg.norm(acc, axis=1), n, mode="nearest")
    mask = (g_std < gyro_std_thr) & (a_std < acc_std_thr) & (np.abs(a_norm - g_ref) < g_tol)
    return _runs(mask, int(round(min_dur_s * fs)))
