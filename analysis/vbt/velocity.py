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


def find_impacts(acc, fs, impact_g=2.5, jerk_g_per_s=300.0, near_s=0.012):
    """Stoss = Betrag der Beschleunigung ueber impact_g UND in unmittelbarer Naehe ein Ruck
    ueber jerk_g_per_s. Der Ruck trennt den Stoss (Aufsetzen, Ablage) von einer kraeftigen,
    aber vom Menschen erzeugten Beschleunigung. Rueckgabe: boolesche Maske pro Sample.
    Schwellen aus zwei Hub-Aufnahmen vom 02.12.2026 abgeleitet, noch nicht unabhaengig bestaetigt."""
    from . import G
    amag = np.linalg.norm(acc, axis=1) / G
    jerk = np.r_[0.0, np.linalg.norm(np.diff(acc, axis=0), axis=1)] / G * fs
    k = max(1, int(round(near_s * fs)))
    hot = jerk > jerk_g_per_s
    near = np.convolve(hot.astype(float), np.ones(2 * k + 1), "same") > 0
    return (amag > impact_g) & near


def dedrift_impact(v, rests, impact, fs):
    """Driftmodell mit Stoss.

    Zwischen zwei Ruhephasen wird der Fehler der Beschleunigung linear vom Wert in der
    ersten zum Wert in der zweiten Ruhephase angenommen (Steigung der rohen Geschwindigkeit
    in Ruhe). Was danach am Ende als Geschwindigkeit uebrig bleibt, wird
    - ohne Stoss gleichmaessig verteilt (wie dedrift_linear),
    - mit Stoss als Sprung am letzten Stoss-Sample angesetzt.

    Grund (Hub-Tests am echten Board, 02.12.2026): Beim Aufsetzen ging regelmaessig
    Geschwindigkeit verloren (bis 0.8 m/s), vermutlich weil der Stoss den Messbereich im
    Sensor kurz ueberschreitet. Der Verlust entsteht im Stoss, nicht verteilt ueber den Weg.
    """
    out = v.copy()
    if not rests:
        return out, []
    out[:rests[0][0]] -= v[rests[0][0]]
    out[rests[-1][1]:] -= v[rests[-1][1] - 1]
    kinds = []
    for (a0, a1), (b0, b1) in zip(rests[:-1], rests[1:]):
        n = b0 - a1
        if n <= 0:
            continue
        ba = (v[a1 - 1] - v[a0]) * fs / max(a1 - a0 - 1, 1)
        bb = (v[b1 - 1] - v[b0]) * fs / max(b1 - b0 - 1, 1)
        t = (np.arange(n) + 1) / fs
        T = n / fs
        seg = v[a1:b0] - v[a1 - 1] - (np.outer(t, ba) + np.outer(t * t / (2 * T), bb - ba))
        hit = np.where(impact[a1:b0])[0]
        if len(hit):
            seg[hit[-1]:] -= seg[-1]
            kinds.append("stoss")
        else:
            seg -= np.outer(np.arange(1, n + 1) / n, seg[-1])
            kinds.append("rampe")
        out[a1:b0] = seg
    for i0, i1 in rests:
        out[i0:i1] = 0.0
    return out, kinds
