"""IMU-Simulator fuer Hantelbewegungen mit bekannter Wahrheit.

NUR SIMULATION. Vereinfachungen: glatte Bahnen, weisses Rauschen, konstanter
Offset, keine Stoesse, keine Schwingung der Stange, kein Filter im Sensor.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.spatial.transform import Rotation as Rot

from . import G

# Datenblattwerte LSM6DS3TR-C bei +-16 g und +-2000 dps (schnittstellen.md, H2)
ACC_LSB = 0.000488 * G                 # m/s^2 pro LSB
GYRO_LSB = np.radians(0.070)           # rad/s pro LSB
ACC_NOISE_DENSITY = 130e-6 * G         # m/s^2 / sqrt(Hz)
GYRO_NOISE_DENSITY = np.radians(5e-3)  # rad/s / sqrt(Hz)


def build_profile(segments, fs):
    """Baut eine skalare Bahn q(t) aus Segmenten.

    Segmentarten:
      ("rest", dauer)                 Stillstand
      ("move", dauer, delta)          Minimum-Jerk, Start und Ende in Ruhe
      ("hcos", dauer, delta)          halbe Kosinuswelle, Beschleunigung am Rand maximal
      ("vramp", dauer, v0, v1)        Geschwindigkeit geht glatt von v0 nach v1
    Rueckgabe: t, q, qd, qdd
    """
    total = sum(s[1] for s in segments)
    n = int(round(total * fs))
    t = np.arange(n) / fs
    q = np.zeros(n)
    qd = np.zeros(n)
    qdd = np.zeros(n)
    t0 = 0.0
    q0 = 0.0
    for seg in segments:
        kind, dur = seg[0], seg[1]
        idx = (t >= t0 - 1e-12) & (t < t0 + dur - 1e-12)
        tau = (t[idx] - t0) / dur
        if kind == "rest":
            q[idx] = q0
            dq = 0.0
        elif kind == "move":
            delta = seg[2]
            s = 10 * tau**3 - 15 * tau**4 + 6 * tau**5
            v = 30 * tau**2 - 60 * tau**3 + 30 * tau**4
            a = 60 * tau - 180 * tau**2 + 120 * tau**3
            q[idx] = q0 + delta * s
            qd[idx] = delta * v / dur
            qdd[idx] = delta * a / dur**2
            dq = delta
        elif kind == "hcos":
            delta = seg[2]
            q[idx] = q0 + delta * (1 - np.cos(np.pi * tau)) / 2
            qd[idx] = delta * np.pi / (2 * dur) * np.sin(np.pi * tau)
            qdd[idx] = delta * np.pi**2 / (2 * dur**2) * np.cos(np.pi * tau)
            dq = delta
        elif kind == "vramp":
            v0, v1 = seg[2], seg[3]
            s = 10 * tau**3 - 15 * tau**4 + 6 * tau**5
            sd = 30 * tau**2 - 60 * tau**3 + 30 * tau**4
            si = 2.5 * tau**4 - 3 * tau**5 + tau**6
            q[idx] = q0 + v0 * dur * tau + (v1 - v0) * dur * si
            qd[idx] = v0 + (v1 - v0) * s
            qdd[idx] = (v1 - v0) * sd / dur
            dq = v0 * dur + (v1 - v0) * dur * 0.5
        else:
            raise ValueError(kind)
        q0 += dq
        t0 += dur
    return t, q, qd, qdd


@dataclass
class SensorErrors:
    acc_bias: np.ndarray = field(default_factory=lambda: np.zeros(3))    # m/s^2
    acc_scale: np.ndarray = field(default_factory=lambda: np.zeros(3))   # relativ
    gyro_bias: np.ndarray = field(default_factory=lambda: np.zeros(3))   # rad/s
    noise: bool = True
    quantize: bool = True


@dataclass
class SimResult:
    fs: float
    t: np.ndarray
    acc_raw: np.ndarray      # int16, N x 3, Sensor-LSB
    gyro_raw: np.ndarray     # int16, N x 3
    acc_lsb: float
    gyro_lsb: float
    # Wahrheit
    axis: np.ndarray         # Einheitsvektor der Bahn im Weltsystem
    q: np.ndarray            # Weg entlang der Bahn
    qd: np.ndarray           # Geschwindigkeit entlang der Bahn
    v_world: np.ndarray      # Geschwindigkeit der Stangenmitte, N x 3
    R_true: np.ndarray       # Lage Sensor -> Welt, N x 3 x 3
    lever: np.ndarray        # Hebelarm im Sensorsystem


def simulate(path_segments, fs, rng, *, axis=(0.0, 0.0, 1.0), R0=None,
             roll_segments=None, lever=(0.0, 0.0, 0.0287), errors=None,
             vib_hz=0.0, vib_amp=0.0, gyro_delay=0):
    """Erzeugt IMU-Rohdaten fuer eine Bewegung entlang einer Geraden.

    path_segments: Segmente fuer den Weg q(t) entlang `axis` (Weltsystem, z nach oben).
    roll_segments: Segmente fuer den Drehwinkel um die Sensor-X-Achse (Stangenachse), rad.
    lever: Lage der IMU relativ zur Stangenachse im Sensorsystem, m.
    """
    errors = errors or SensorErrors()
    axis = np.asarray(axis, float)
    axis = axis / np.linalg.norm(axis)
    lever = np.asarray(lever, float)
    t, q, qd, qdd = build_profile(path_segments, fs)
    n = len(t)
    if roll_segments is None:
        th = thd = thdd = np.zeros(n)
    else:
        _, th, thd, thdd = build_profile(roll_segments, fs)
        if len(th) != n:
            raise ValueError("roll_segments muss gleich lang sein wie path_segments")
    if R0 is None:
        R0 = Rot.identity()
    R = R0 * Rot.from_rotvec(np.column_stack([th, np.zeros(n), np.zeros(n)]))  # Sensor -> Welt
    w_b = np.column_stack([thd, np.zeros(n), np.zeros(n)])
    al_b = np.column_stack([thdd, np.zeros(n), np.zeros(n)])
    a_lever_b = np.cross(al_b, lever) + np.cross(w_b, np.cross(w_b, lever))
    a_c = np.outer(qdd, axis)
    a_imu_w = a_c + R.apply(a_lever_b)
    if vib_amp > 0:
        # Schwingung des Sensors um die Stangenmitte waehrend der Bewegung (nicht Teil
        # der Wahrheit). Als Weg modelliert, damit sie keinen Netto-Impuls erzeugt.
        # vib_amp ist die Beschleunigungsamplitude bei voller Geschwindigkeit.
        env = np.abs(qd) / max(np.max(np.abs(qd)), 1e-9)
        d = vib_amp / (2 * np.pi * vib_hz) ** 2 * np.sin(2 * np.pi * vib_hz * t) * env
        a_vib = np.gradient(np.gradient(d)) * fs * fs
        a_imu_w = a_imu_w + np.outer(a_vib, axis)
    f_s = R.inv().apply(a_imu_w + np.array([0.0, 0.0, G]))   # spezifische Kraft
    acc = (1.0 + errors.acc_scale) * f_s + errors.acc_bias
    gyr = w_b + errors.gyro_bias
    if gyro_delay > 0:
        # Zeitversatz zwischen Gyro und Accelerometer (z. B. ungleiche Filter)
        gyr = np.vstack([np.repeat(gyr[:1], gyro_delay, axis=0), gyr[:-gyro_delay]])
    if errors.noise:
        acc = acc + rng.normal(0.0, ACC_NOISE_DENSITY * np.sqrt(fs / 2), acc.shape)
        gyr = gyr + rng.normal(0.0, GYRO_NOISE_DENSITY * np.sqrt(fs / 2), gyr.shape)
    if errors.quantize:
        acc_raw = np.clip(np.round(acc / ACC_LSB), -32768, 32767).astype(np.int16)
        gyro_raw = np.clip(np.round(gyr / GYRO_LSB), -32768, 32767).astype(np.int16)
        acc_lsb, gyro_lsb = ACC_LSB, GYRO_LSB
    else:
        # ohne Quantisierung: Werte als float durchreichen, LSB = 1
        acc_raw, gyro_raw, acc_lsb, gyro_lsb = acc, gyr, 1.0, 1.0
    return SimResult(fs=fs, t=t, acc_raw=acc_raw, gyro_raw=gyro_raw,
                     acc_lsb=acc_lsb, gyro_lsb=gyro_lsb, axis=axis, q=q, qd=qd,
                     v_world=np.outer(qd, axis), R_true=R.as_matrix(), lever=lever)
