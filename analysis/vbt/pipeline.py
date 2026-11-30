"""Pipeline von Rohdaten zu Kennzahlen pro Wiederholung.

Annahme: Die Aufnahme eines Satzes beginnt und endet in Ruhe (Hantel in der
Ablage). Die App stellt das sicher, sonst ist der Satz nicht auswertbar.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import orientation as ori
from . import reps as rp
from . import velocity as vel
from .rest import detect_rest


@dataclass
class Config:
    orient: str = "gyro"         # "gyro", "mahony", "vqf", "vqf_offline"
    mahony_kp: float = 0.5
    dedrift: str = "rests"       # "set" = nur erste und letzte Ruhephase, "rests" = alle,
                                 # "highpass" = wie "set", danach Hochpass (Vergleichsverfahren)
    hp_fc: float = 0.2           # Grenzfrequenz des Hochpasses in Hz
    strict_rest: bool = True     # Ruhephasen im Satz streng pruefen (siehe find_rests)
    g_tol: float = 0.08          # m/s^2, erlaubte Abweichung vom Ruhebetrag des Satzes
    v_gate: float = 0.03         # m/s, hoechste Geschwindigkeit im ersten Durchgang
    height: bool = False         # Weg-Bedingung an den Enden der konzentrischen Phasen
    starts_at_top: bool = True   # Satz beginnt in der Endlage (Kniebeuge, Bankdruecken)
    mode: str = "vertical"       # "vertical" oder "path" (Hauptrichtung der Bewegung)
    lever: tuple | None = None   # Hebelarm im Sensorsystem, m. None = keine Korrektur
    peak_lp_hz: float = 0.0      # Tiefpass nur fuer die Spitzengeschwindigkeit, 0 = aus


def find_rests(acc, gyro, fs, v_first_pass, cfg: Config):
    """Ruhephasen in zwei Stufen.

    1. Grob: erste und letzte Ruhephase der Aufnahme (Satzgrenzen).
    2. Streng: Kandidaten im Satz muessen den Ruhebetrag der ersten Ruhephase
       treffen und im ersten Durchgang (nur Satzgrenzen) fast keine Geschwindigkeit
       haben. Das verwirft langsame Bewegung und den Sticking Point, solange
       dieser schneller als v_gate ist. Langsamer ist er von Ruhe nicht trennbar.
    """
    coarse = detect_rest(acc, gyro, fs)
    if len(coarse) < 2:
        return coarse, coarse
    first, last = coarse[0], coarse[-1]
    if not cfg.strict_rest:
        return coarse, [first, last]
    g_ref = float(np.linalg.norm(acc[first[0]:first[1]], axis=1).mean())
    cand = detect_rest(acc, gyro, fs, acc_std_thr=0.06, g_ref=g_ref, g_tol=cfg.g_tol,
                       min_dur_s=0.4)
    speed = np.linalg.norm(v_first_pass, axis=1)
    inner = [c for c in cand
             if c[0] >= first[1] and c[1] <= last[0] and speed[c[0]:c[1]].mean() < cfg.v_gate]
    return [first] + inner + [last], [first, last]


def run(acc_raw, gyro_raw, acc_lsb, gyro_lsb, fs, cfg: Config):
    dt = 1.0 / fs
    acc = np.asarray(acc_raw, float) * acc_lsb
    gyro = np.asarray(gyro_raw, float) * gyro_lsb
    coarse = detect_rest(acc, gyro, fs)
    if len(coarse) < 2:
        raise RuntimeError("Aufnahme beginnt oder endet nicht in Ruhe, Satz nicht auswertbar")
    i0, i1 = coarse[0]
    gyro = gyro - gyro[i0:i1].mean(axis=0)              # Gyro-Offset aus der ersten Ruhe
    if cfg.orient in ("gyro", "mahony"):
        R0 = ori.align_to_gravity(acc[i0:i1].mean(axis=0))
        kp = cfg.mahony_kp if cfg.orient == "mahony" else 0.0
        R = ori.integrate_gyro(R0, gyro, dt, acc, kp)
    elif cfg.orient in ("vqf", "vqf_offline"):
        R = ori.vqf_orientation(gyro, acc, dt, offline=cfg.orient == "vqf_offline")
    else:
        raise ValueError(cfg.orient)
    v_raw = vel.integrate(vel.world_accel(R, acc), dt)
    if cfg.lever is not None:
        v_raw = v_raw - np.einsum("nij,nj->ni", R,
                                  np.cross(gyro, np.asarray(cfg.lever, float)))
    bounds = [coarse[0], coarse[-1]]
    v_first = vel.dedrift_linear(v_raw, bounds)
    rests, _ = find_rests(acc, gyro, fs, v_first, cfg)
    used = rests if cfg.dedrift == "rests" else bounds
    v = vel.dedrift_linear(v_raw, used)
    if cfg.dedrift == "highpass":
        from scipy.signal import butter, filtfilt
        b, a = butter(2, cfg.hp_fc / (fs / 2), "high")
        v = filtfilt(b, a, v, axis=0)
        for a0, a1 in used:
            v[a0:a1] = 0.0
    axis = vel.principal_axis(v) if cfg.mode == "path" else np.array([0.0, 0.0, 1.0])
    v_ax = v @ axis
    phases = rp.concentric_phases(v_ax, fs)
    if cfg.height and phases:
        anchors = [p[1] - 1 for p in phases]
        if cfg.starts_at_top:
            anchors = [bounds[0][1] - 1] + anchors
        v_ax = vel.height_constraint(v_ax, dt, anchors)
        for a0, a1 in used:
            v_ax[a0:a1] = 0.0
        phases = rp.concentric_phases(v_ax, fs)
    v_peak = None
    if cfg.peak_lp_hz > 0:
        from scipy.signal import butter, filtfilt
        b, a = butter(2, cfg.peak_lp_hz / (fs / 2))
        v_peak = filtfilt(b, a, v_ax)
    return {
        "v_ax": v_ax, "axis": axis, "rests": rests, "used_rests": used, "R": R,
        "reps": [rp.metrics(v_ax, fs, p, v_peak) for p in phases],
    }
