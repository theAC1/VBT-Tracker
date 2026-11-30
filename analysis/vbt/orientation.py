"""Lage des Sensors (Sensor -> Welt, z nach oben) aus Gyro und Accelerometer."""
from __future__ import annotations

import numpy as np
from scipy.spatial.transform import Rotation as Rot


def _expm(w):
    """Rotationsmatrix zum Drehvektor w (Rodrigues)."""
    th = float(np.sqrt(w[0] * w[0] + w[1] * w[1] + w[2] * w[2]))
    K = np.array([[0.0, -w[2], w[1]], [w[2], 0.0, -w[0]], [-w[1], w[0], 0.0]])
    if th < 1e-9:
        return np.eye(3) + K
    return np.eye(3) + np.sin(th) / th * K + (1 - np.cos(th)) / th**2 * (K @ K)


def align_to_gravity(acc_mean):
    """Lage, bei der die gemessene Ruhebeschleunigung nach oben (+z) zeigt. Gier frei."""
    a = np.asarray(acc_mean, float)
    a = a / np.linalg.norm(a)
    z = np.array([0.0, 0.0, 1.0])
    v = np.cross(a, z)
    s = np.linalg.norm(v)
    c = float(a @ z)
    if s < 1e-12:
        return np.eye(3) if c > 0 else np.diag([1.0, -1.0, -1.0])
    return _expm(v / s * np.arctan2(s, c))


def integrate_gyro(R0, gyro, dt, acc=None, kp=0.0):
    """Kreisel-Integration. Mit kp > 0 Korrektur zur Schwerkraft nach Mahony."""
    n = len(gyro)
    out = np.empty((n, 3, 3))
    R = np.array(R0, float)
    for k in range(n):
        w = gyro[k]
        if kp > 0.0:
            a = acc[k]
            na = np.sqrt(a @ a)
            if na > 0:
                v = R[2, :]                      # e_z im Sensorsystem
                w = w + kp * np.cross(a / na, v)
        R = R @ _expm(w * dt)
        out[k] = R
    return out


def vqf_orientation(gyro, acc, dt, offline=False):
    """Lage mit VQF (6D, ohne Magnetometer). Lizenz VQF: MIT."""
    import vqf as _vqf
    gyr = np.ascontiguousarray(gyro, dtype=float)
    ac = np.ascontiguousarray(acc, dtype=float)
    if offline:
        out = _vqf.offlineVQF(gyr, ac, None, dt)
    else:
        out = _vqf.VQF(dt).updateBatch(gyr, ac)
    q = np.asarray(out["quat6D"])                # w, x, y, z
    return Rot.from_quat(q[:, [1, 2, 3, 0]]).as_matrix()
