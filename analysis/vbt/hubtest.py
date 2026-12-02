"""Hub-Test: Der Sensor wird zwischen zwei Flaechen mit bekanntem Hoehenunterschied bewegt,
an jedem Ende liegt er kurz ruhig. Ausgewertet wird der senkrechte Weg zwischen zwei
aufeinanderfolgenden Ruhephasen. Der ist unabhaengig vom Weg der Hand dazwischen.

Das prueft den Weg, nicht die Geschwindigkeit. Fuer die Geschwindigkeit braucht es
eine Referenz mit Zeitverlauf (Video, Seilzug).
"""
from __future__ import annotations

import numpy as np

from . import G, logio
from .pipeline import Config, run
from .rest import detect_rest

SAT = 32700          # Rohwert, ab dem ein Sample als am Anschlag gilt (int16, knapp unter 32767)


def calibrated(data, acc_g_per_lsb, cal):
    """Wendet Offset und Skala auf die Rohwerte an, Einheit bleibt LSB."""
    d = np.asarray(data, float).copy()
    if cal is not None:
        d[:, 0:3] = (d[:, 0:3] - np.asarray(cal["bias_g"]) / acc_g_per_lsb) * np.asarray(cal["scale"])
    return d


def evaluate(stream, hub_m=None, cal=None, cfg=None, min_move_m=0.05, rest_s=1.0):
    tm = logio.timing(stream.t_us, stream.odr_hz)
    fs = tm["fs"]
    if tm["lost"] == 0:
        d = stream.data.astype(float)
    else:
        _, d = logio.resample_uniform(stream.t_us, stream.data, fs)
    d = calibrated(d, stream.acc_g_per_lsb, cal)
    # Ruhephasen kommen hier nicht aus der strengen Pruefung der Pipeline: Die gefuehrte
    # Aufnahme stellt sicher, dass an jedem Ende mindestens rest_s ruhig gelegen wird.
    acc = d[:, 0:3] * stream.acc_lsb
    gyro = d[:, 3:6] * stream.gyro_lsb
    rests = detect_rest(acc, gyro, fs, min_dur_s=rest_s)
    if len(rests) < 2:
        raise RuntimeError("weniger als zwei Ruhephasen gefunden, nicht auswertbar")
    res = run(d[:, 0:3], d[:, 3:6], stream.acc_lsb, stream.gyro_lsb, fs, cfg or Config(), rests=rests)
    v = res["v_ax"]
    moves = []
    te = res.get("tilt_err_deg", [])
    for k, ((a0, a1), (b0, b1)) in enumerate(zip(rests[:-1], rests[1:])):
        seg = v[a1:b0]
        dz = float(seg.sum() / fs)
        if abs(dz) < min_move_m or len(seg) == 0:
            continue
        s = np.sign(dz)
        raw = stream.data[a1:b0] if tm["lost"] == 0 else np.zeros((0, 6))
        sat = bool(np.any(np.abs(raw) >= SAT)) if len(raw) else False
        Rr = res["R"]
        rot = float(np.degrees(np.arccos(np.clip((np.trace(Rr[a1].T @ Rr[b0]) - 1) / 2, -1, 1))))
        kinds = res.get("seg_kinds", [])
        moves.append({"kind": kinds[k] if len(kinds) > k else "", "sat": sat, "rot_deg": rot, "tilt_err_deg": float(te[k + 1]) if len(te) > k + 1 else float("nan"),
                      "dz": dz, "dur": len(seg) / fs, "v_mean": float(seg.mean()), "v_peak": float((s * seg).max() * s),
                      "t0": a1 / fs})
    good = [m for m in moves if not m["sat"]]
    up = np.array([m["dz"] for m in good if m["dz"] > 0])
    dn = np.array([-m["dz"] for m in good if m["dz"] < 0])
    out = {"fs": fs, "lost": tm["lost"], "n_rests": len(rests), "moves": moves, "up": up, "down": dn,
           "n_sat": len(moves) - len(good), "closure_m": float(sum(m["dz"] for m in good)), "dur": len(v) / fs}
    if hub_m:
        allm = np.concatenate([up, dn]) if len(up) + len(dn) else np.zeros(0)
        if len(allm):
            out["err_mean_pct"] = float((allm.mean() / hub_m - 1) * 100)
            out["err_abs_max_pct"] = float(np.max(np.abs(allm / hub_m - 1)) * 100)
            out["spread_mm"] = float(allm.std() * 1e3)
    return out
