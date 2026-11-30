"""Tests auf simulierten Daten. Aufruf im Ordner analysis:  python -m pytest -q"""
import pathlib
import sys

import numpy as np
import pytest
from scipy.spatial.transform import Rotation as Rot

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import sim_eval as E  # noqa: E402
from vbt import pipeline, reps, sim  # noqa: E402

FS = 416
C = pipeline.Config


def truth(s, v=None):
    v = s.v_world[:, 2] if v is None else v
    return [reps.metrics(v, FS, p) for p in reps.concentric_phases(v, FS)]


def run(s, **kw):
    return pipeline.run(s.acc_raw, s.gyro_raw, s.acc_lsb, s.gyro_lsb, FS, C(**kw))


def test_profile_is_consistent():
    t, q, qd, qdd = sim.build_profile(
        [("rest", 0.5), ("move", 1.0, -0.4), ("hcos", 0.8, 0.4), ("vramp", 0.5, 0.0, 0.3),
         ("vramp", 0.5, 0.3, 0.0)], FS)
    assert np.allclose(np.gradient(q) * FS, qd, atol=0.02)
    assert abs(q[-1] - 0.15) < 1e-3


@pytest.mark.parametrize("orient", ["gyro", "mahony", "vqf", "vqf_offline"])
def test_ideal_sensor_gives_exact_velocity(orient):
    path, roll = E.make_set("move", 3, 0.45, 1.2, 0.8, 0.6, 0.8)
    s = sim.simulate(path, FS, np.random.default_rng(0),
                     R0=Rot.from_euler("zx", [40, 200], degrees=True), roll_segments=roll,
                     lever=(0, 0, 0), errors=sim.SensorErrors(noise=False, quantize=False))
    r = run(s, orient=orient)
    t = truth(s)
    assert len(r["reps"]) == len(t) == 3
    for e, w in zip(r["reps"], t):
        assert abs(e["mv"] - w["mv"]) < 0.003
        assert abs(e["pv"] - w["pv"]) < 0.003


def test_result_does_not_depend_on_mounting():
    path, roll = E.make_set("hcos", 4, 0.45, 1.0, 0.8, 0, 0)
    mvs = []
    for seed in range(8):
        rng = np.random.default_rng(seed)
        s = sim.simulate(path, FS, rng, R0=E.bar_R0(rng), roll_segments=roll,
                         errors=E.errors(rng, "kal"))
        mvs.append(np.mean([m["mv"] for m in run(s, height=True)["reps"]]))
    assert max(mvs) - min(mvs) < 0.02


def test_slow_reps_are_not_mistaken_for_rest():
    path, roll = E.make_set("hcos", 5, 0.40, 1.5, 2.0, 0, 0)
    rng = np.random.default_rng(3)
    s = sim.simulate(path, FS, rng, R0=E.bar_R0(rng), roll_segments=roll, errors=E.errors(rng, "kal"))
    assert len(run(s)["reps"]) == 5
    assert len(run(s, strict_rest=False)["reps"]) != 5   # die einfache Erkennung scheitert hier


def test_sticking_point_does_not_split_the_rep():
    path, _ = E.make_grind(3)
    rng = np.random.default_rng(4)
    s = sim.simulate(path, FS, rng, R0=E.bar_R0(rng), errors=E.errors(rng, "kal"))
    r = run(s)
    t = truth(s)
    assert len(r["reps"]) == len(t) == 3
    assert abs(r["reps"][0]["mv"] - t[0]["mv"]) < 0.01


def test_inclined_path_is_found():
    path, roll = E.make_set("hcos", 5, 0.40, 1.0, 0.8, 0, 0, roll_deg=0)
    rng = np.random.default_rng(5)
    axis = np.array([0.5, 0.5, np.sqrt(0.5)])
    s = sim.simulate(path, FS, rng, axis=axis, R0=Rot.random(random_state=7), roll_segments=roll,
                     errors=E.errors(rng, "kal"))
    r = run(s, mode="path", height=True)
    # Die Gierlage ist ohne Magnetometer frei, vergleichbar ist nur die Neigung der Bahn
    assert abs(np.degrees(np.arcsin(r["axis"][2])) - 45.0) < 2.0
    t = truth(s, s.qd)
    assert len(r["reps"]) == len(t)
    assert abs(r["reps"][0]["mv"] - t[0]["mv"]) < 0.02


def test_recording_must_start_and_end_at_rest():
    path = [("hcos", 1.0, -0.4), ("hcos", 0.8, 0.4)]
    s = sim.simulate(path, FS, np.random.default_rng(6))
    with pytest.raises(RuntimeError):
        run(s)
