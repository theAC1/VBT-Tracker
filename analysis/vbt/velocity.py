"""Geschwindigkeit aus Beschleunigung: Schwerkraftabzug, Integration, Driftkorrektur."""
from __future__ import annotations

import numpy as np

from . import G


def world_accel(R, acc):
    """Beschleunigung im Weltsystem ohne Schwerkraft."""
    a = np.einsum("nij,nj->ni", R, acc)
    a[:, 2] -= G
    return a


def integrate(a, dt):
    """Trapezregel, Start bei null."""
    v = np.zeros_like(a)
    v[1:] = np.cumsum((a[1:] + a[:-1]) * 0.5 * dt, axis=0)
    return v


def dedrift_linear(v, rests, edge=10):
    """Stueckweise lineares Driftmodell: in jeder Ruhephase ist die Geschwindigkeit null.

    Zwischen zwei Ruhephasen wird die Drift linear angenommen. Ein konstanter
    Fehler der Beschleunigung wird damit exakt entfernt.
    """
    if not rests:
        return v.copy()
    n = len(v)
    idx, val = [], []
    for i0, i1 in rests:
        m = max(1, min(edge, (i1 - i0) // 2))
        idx += [i0, i1 - 1]
        val += [v[i0:i0 + m].mean(axis=0), v[i1 - m:i1].mean(axis=0)]
    idx = np.asarray(idx, float)
    val = np.asarray(val)
    x = np.arange(n)
    drift = np.column_stack([np.interp(x, idx, val[:, k]) for k in range(v.shape[1])])
    out = v - drift
    for i0, i1 in rests:
        out[i0:i1] = 0.0
    return out


def height_constraint(v_ax, dt, anchors):
    """Weg-Bedingung: An allen Ankerpunkten ist die Hoehe gleich.

    Zwischen zwei Ankern wird ein konstanter Geschwindigkeitsfehler abgezogen,
    sodass der Weg dazwischen null ist. Anker sind z. B. die Enden der
    konzentrischen Phasen (gleiche Endlage bei jeder Wiederholung).
    """
    out = v_ax.copy()
    for ia, ib in zip(anchors[:-1], anchors[1:]):
        if ib - ia < 2:
            continue
        seg = out[ia:ib + 1]
        disp = np.sum((seg[1:] + seg[:-1]) * 0.5) * dt
        out[ia:ib] -= disp / ((ib - ia) * dt)
    return out


def principal_axis(v, v_min=0.1):
    """Hauptrichtung der Bewegung (fuer schraege Bahnen). Vorzeichen: z-Anteil positiv."""
    speed = np.linalg.norm(v, axis=1)
    moving = v[speed > v_min]
    if len(moving) < 10:
        return np.array([0.0, 0.0, 1.0])
    w, vec = np.linalg.eigh(moving.T @ moving)
    u = vec[:, -1]
    return u if u[2] >= 0 else -u
