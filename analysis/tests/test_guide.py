"""Tests fuer die gefuehrte Lagen-Aufnahme und die Mehrlagen-Kalibrierung. Daten SIMULIERT."""
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from vbt.calib import apply_accel, fit_accel     # noqa: E402
from vbt.guide import LagenGuide                 # noqa: E402

FS = 428.0
ACC = 0.000488
GYR = 0.070
BIAS = np.array([0.030, -0.020, 0.015])          # g
SCALE = np.array([1.010, 0.990, 1.020])          # wahre Korrekturfaktoren


def still(rng, direction, seconds):
    d = np.asarray(direction, float)
    d = d / np.linalg.norm(d)
    n = int(seconds * FS)
    acc = (d / SCALE + BIAS) / ACC + rng.normal(0, 3.0, (n, 3))          # rund 1.5 mg Rauschen
    gyr = np.array([-0.77, -2.25, 0.13]) / GYR + rng.normal(0, 1.0, (n, 3))
    return np.column_stack([acc, gyr]).round().astype(int)


def moving(rng, seconds):
    n = int(seconds * FS)
    acc = rng.normal(0, 400.0, (n, 3)) + np.array([0, 0, 2000])
    gyr = rng.normal(0, 700.0, (n, 3))
    return np.column_stack([acc, gyr]).round().astype(int)


def run(segments, **kw):
    g = LagenGuide(acc_g_per_lsb=ACC, gyro_dps_per_lsb=GYR, odr_hz=416.0, **kw)
    events, k = [], 0
    for seg in segments:
        for row in seg:
            events += g.feed(int(k * 1e6 / FS), list(row))
            k += 1
    return g, events


SIX = [(0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)]


def test_six_positions_are_accepted():
    rng = np.random.default_rng(0)
    segs = []
    for d in SIX:
        segs += [moving(rng, 1.5), still(rng, d, 6.5)]
    g, ev = run(segs)
    assert len(g.lagen) == 6 and g.state == "fertig"
    assert all(g.coverage().values())
    assert [e[0] for e in ev].count("angenommen") == 6


def test_short_rest_and_duplicate_are_not_accepted():
    rng = np.random.default_rng(1)
    segs = [moving(rng, 1.0), still(rng, SIX[0], 2.5),            # zu kurz
            moving(rng, 1.0), still(rng, SIX[0], 6.5),            # Lage 1
            moving(rng, 1.0), still(rng, (0.2, 0, 1), 6.5),       # 11 Grad daneben: doppelt
            moving(rng, 1.0), still(rng, SIX[2], 6.5)]            # Lage 2
    g, ev = run(segs)
    kinds = [e[0] for e in ev]
    assert len(g.lagen) == 2
    assert "neu_zaehlen" in kinds and "doppelt" in kinds


def test_hand_tremor_is_not_still():
    rng = np.random.default_rng(2)
    n = int(8 * FS)
    t = np.arange(n) / FS
    acc = np.array([0, 0, 1 / ACC]) + 60.0 * np.sin(2 * np.pi * 9 * t)[:, None] + rng.normal(0, 3, (n, 3))   # 30 mg Zittern
    gyr = (3.0 / GYR) * np.sin(2 * np.pi * 9 * t)[:, None] + rng.normal(0, 1, (n, 3))
    g, ev = run([np.column_stack([acc, gyr]).round().astype(int)])
    assert len(g.lagen) == 0


def test_calibration_recovers_bias_and_scale():
    rng = np.random.default_rng(3)
    dirs = SIX + [(1, 1, 0), (0, 1, 1), (1, 0, 1), (1, 1, 1), (-1, 1, -1), (1, -1, 0.5)]
    segs = []
    for d in dirs:
        segs += [moving(rng, 1.0), still(rng, d, 6.5)]
    g, _ = run(segs, n_target=len(dirs))
    assert len(g.lagen) == len(dirs)
    means = np.array([l.acc_g for l in g.lagen])
    cal = fit_accel(means)
    assert np.max(np.abs(cal["bias_g"] - BIAS)) < 0.002
    assert np.max(np.abs(cal["scale"] - SCALE)) < 0.003
    assert cal["rms_nachher_mg"] < 1.0 < cal["rms_vorher_mg"]
    assert np.max(np.abs(np.linalg.norm(apply_accel(means, cal), axis=1) - 1.0)) < 0.002
