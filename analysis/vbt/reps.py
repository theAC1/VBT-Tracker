"""Wiederholungen finden und Kennzahlen rechnen.

Konzentrische Phase = zusammenhaengender Bereich mit Geschwindigkeit ueber v_thr
in positiver Bahnrichtung. Dieselbe Regel gilt fuer Wahrheit und Schaetzung.
MPV: Mittel bis zu dem Punkt, an dem die Beschleunigung unter -g faellt
(Definition nach Sanchez-Medina et al. 2010, hier aus dem Gedaechtnis, Quelle
noch zu belegen).
"""
from __future__ import annotations

import numpy as np

from . import G
from .rest import _runs


def concentric_phases(v_ax, fs, v_thr=0.02, min_dur_s=0.15, min_rom=0.08):
    out = []
    for i0, i1 in _runs(v_ax > v_thr, int(round(min_dur_s * fs))):
        rom = float(np.sum(v_ax[i0:i1]) / fs)
        if rom >= min_rom:
            out.append((i0, i1))
    return out


def metrics(v_ax, fs, phase, v_peak=None):
    """Kennzahlen einer konzentrischen Phase. v_peak: optional geglaettete
    Geschwindigkeit nur fuer die Spitze (Schwingungen heben die Spitze sonst an)."""
    i0, i1 = phase
    v = v_ax[i0:i1]
    ip = int(np.argmax(v))
    pv = float(v[ip]) if v_peak is None else float(np.max(v_peak[i0:i1]))
    a = np.gradient(v) * fs
    below = np.flatnonzero(a[ip:] < -G)
    iend = ip + int(below[0]) if len(below) else len(v)
    return {
        "i0": i0, "i1": i1,
        "mv": float(v.mean()),
        "pv": pv,
        "mpv": float(v[:max(iend, 1)].mean()),
        "rom": float(v.sum() / fs),
        "dur": (i1 - i0) / fs,
    }


def match(est, true):
    """Ordnet geschaetzte Phasen den wahren zu (groesste Ueberlappung)."""
    pairs = []
    for t in true:
        best, ov = None, 0
        for e in est:
            o = min(e["i1"], t["i1"]) - max(e["i0"], t["i0"])
            if o > ov:
                best, ov = e, o
        if best is not None and ov > 0.5 * (t["i1"] - t["i0"]):
            pairs.append((best, t))
    return pairs
