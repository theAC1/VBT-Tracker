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


def realign_tilt(R, acc, rests):
    """Neigung an den Ruhephasen an der Schwerkraft neu ausrichten.

    In Ruhe zeigt die gemessene Beschleunigung nach oben. Weicht die Kreisel-Lage davon ab,
    ist das der seit der letzten Ruhephase aufgelaufene Lagefehler (Kreisel-Offset, Skala,
    Anschlag). Er wird als Drehung im Weltsystem bestimmt und zwischen zwei Ruhephasen
    gleichmaessig ueber die Zeit verteilt. Die Drehung um die Senkrechte bleibt unberuehrt,
    sie ist aus der Schwerkraft nicht bestimmbar.

    R: (N, 3, 3) Sensor nach Welt, acc: (N, 3), rests: Liste von Indexpaaren.
    Rueckgabe: korrigierte R und pro Ruhephase der seit der vorherigen Ruhephase neu
    aufgelaufene Lagefehler in Grad.
    """
    from scipy.spatial.transform import Rotation as Rot, Slerp
    n = len(R)
    ez = np.array([0.0, 0.0, 1.0])
    keys, rots, errs, prev = [], [], [], None
    for a, b in rests:
        u = np.einsum("nij,nj->ni", R[a:b], acc[a:b]).mean(axis=0)
        u = u / np.linalg.norm(u)
        axis = np.cross(u, ez)
        sn, cs = np.linalg.norm(axis), float(np.dot(u, ez))
        ang = float(np.arctan2(sn, cs))
        rv = axis / sn * ang if sn > 1e-12 else np.zeros(3)
        cur = Rot.from_rotvec(rv)
        errs.append(np.degrees(ang) if prev is None else float(np.degrees((cur * prev.inv()).magnitude())))
        prev = cur
        for i in (a, b - 1):
            if not keys or i > keys[-1]:
                keys.append(i)
                rots.append(rv)
    if len(keys) < 2:
        return R, errs
    if keys[0] > 0:
        keys.insert(0, 0)
        rots.insert(0, rots[0])
    if keys[-1] < n - 1:
        keys.append(n - 1)
        rots.append(rots[-1])
    C = Slerp(np.asarray(keys, float), Rot.from_rotvec(np.asarray(rots)))(np.arange(n, dtype=float)).as_matrix()
    return np.einsum("nij,njk->nik", C, R), errs
