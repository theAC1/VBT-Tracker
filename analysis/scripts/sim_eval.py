"""Vergleich der Auswerteverfahren auf SIMULIERTEN Daten.

Aufruf:  python scripts/sim_eval.py [anzahl_laeufe]
Schreibt results/sim_eval.md. Alle Zahlen gelten nur fuer das Simulationsmodell.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
from scipy.spatial.transform import Rotation as Rot

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from vbt import G, pipeline, reps, sim  # noqa: E402

FS = 416
LEVER = (0.0, 0.0, 0.0287)


def make_set(kind, n, rom, t_ecc, t_con, p_bot, p_top, roll_deg=3.0, rest=2.0):
    amp = np.radians(roll_deg)
    path, roll = [("rest", rest)], [("rest", rest)]
    for _ in range(n):
        path.append((kind, t_ecc, -rom)); roll.append((kind, t_ecc, amp))
        if p_bot > 0:
            path.append(("rest", p_bot)); roll.append(("rest", p_bot))
        path.append((kind, t_con, rom)); roll.append((kind, t_con, -amp))
        if p_top > 0:
            path.append(("rest", p_top)); roll.append(("rest", p_top))
    path.append(("rest", rest)); roll.append(("rest", rest))
    return path, roll


def make_grind(n, rest=2.0):
    """Schwere Wiederholung: konzentrisch mit Plateau bei 0,04 m/s (Sticking Point)."""
    con = [("vramp", 0.3, 0.0, 0.45), ("vramp", 0.3, 0.45, 0.04), ("vramp", 0.6, 0.04, 0.04),
           ("vramp", 0.3, 0.04, 0.40), ("vramp", 0.4, 0.40, 0.0)]
    rom = sum(s[1] * (s[2] + s[3]) / 2 for s in con)
    path = [("rest", rest)]
    for _ in range(n):
        path += [("move", 1.5, -rom), ("rest", 0.5)] + con + [("rest", 1.0)]
    path.append(("rest", rest))
    return path, None


def bar_R0(rng):
    """Sensor irgendwo rund um die waagrechte Stange, Stange beliebig gedreht."""
    return Rot.from_euler("zx", [rng.uniform(0, 360), rng.uniform(0, 360)], degrees=True)


def errors(rng, level):
    if level == "kal":      # Restfehler nach Kalibrierung (Annahme)
        return sim.SensorErrors(acc_bias=rng.normal(0, 0.003 * G, 3),
                                acc_scale=rng.normal(0, 0.002, 3),
                                gyro_bias=np.radians(rng.normal(0, 0.3, 3)))
    # unkalibriert: Offset und Gyro-Nullrate nach Datenblatt, Skalierung +-2 % (Annahme)
    return sim.SensorErrors(acc_bias=rng.uniform(-0.040, 0.040, 3) * G,
                            acc_scale=rng.uniform(-0.02, 0.02, 3),
                            gyro_bias=np.radians(rng.uniform(-3, 3, 3)))


C = pipeline.Config
METHODS = [
    ("Kreisel, nur Satzgrenzen", C(orient="gyro", dedrift="set")),
    ("Mahony, nur Satzgrenzen", C(orient="mahony", dedrift="set")),
    ("VQF, nur Satzgrenzen", C(orient="vqf", dedrift="set")),
    ("Kreisel, Ruhephasen einfach", C(orient="gyro", dedrift="rests", strict_rest=False)),
    ("Kreisel, Ruhephasen streng", C(orient="gyro", dedrift="rests")),
    ("Kreisel, Ruhephasen streng + Weg", C(orient="gyro", dedrift="rests", height=True)),
    ("VQF offline, Ruhephasen streng + Weg", C(orient="vqf_offline", dedrift="rests", height=True)),
    ("Kreisel, Hochpass 0,2 Hz", C(orient="gyro", dedrift="highpass")),
]
EXTRA_METHODS = [
    ("Kreisel, Ruhephasen streng + Weg, mit Hebelarm",
     C(orient="gyro", dedrift="rests", height=True, lever=LEVER)),
    ("wie oben, Spitze mit Tiefpass 10 Hz",
     C(orient="gyro", dedrift="rests", height=True, lever=LEVER, peak_lp_hz=10.0)),
]

SCENARIOS = [
    # Name, Segmente, Fehlerstufe, Bahn, Zusatz fuer Config, Zusatz fuer Simulation, Hebelarm-Verfahren
    ("A Pause, mittel, kalibriert", make_set("move", 5, 0.45, 1.2, 0.8, 0.6, 0.8), "kal", "senkrecht", {}, {}, False),
    ("B Pause, mittel, unkalibriert", make_set("move", 5, 0.45, 1.2, 0.8, 0.6, 0.8), "roh", "senkrecht", {}, {}, False),
    ("C ohne Pause, mittel, kalibriert", make_set("hcos", 6, 0.45, 1.0, 0.8, 0, 0), "kal", "senkrecht", {}, {}, False),
    ("D ohne Pause, mittel, unkalibriert", make_set("hcos", 6, 0.45, 1.0, 0.8, 0, 0), "roh", "senkrecht", {}, {}, False),
    ("E ohne Pause, schnell und leicht", make_set("hcos", 8, 0.50, 0.5, 0.35, 0, 0), "kal", "senkrecht", {}, {}, False),
    ("F ohne Pause, langsam und schwer", make_set("hcos", 5, 0.40, 1.5, 2.0, 0, 0), "kal", "senkrecht", {}, {}, False),
    ("G ohne Pause, 12 Wiederholungen", make_set("hcos", 12, 0.45, 1.0, 0.8, 0, 0), "kal", "senkrecht", {}, {}, False),
    ("H Beinpresse 45 Grad, ohne Pause", make_set("hcos", 6, 0.40, 1.0, 0.8, 0, 0, roll_deg=0), "kal", "45", {"mode": "path"}, {}, False),
    ("I Stange dreht 15 Grad pro Wiederholung", make_set("hcos", 6, 0.45, 1.0, 0.8, 0, 0, roll_deg=15), "kal", "senkrecht", {}, {}, True),
    ("K Sticking Point, mit Pausen", make_grind(4), "kal", "senkrecht", {}, {}, False),
    ("L Stress: unkalibriert, Drehung 10 Grad, Schwingung 15 Hz, Gyro 5 ms versetzt",
     make_set("hcos", 6, 0.45, 1.0, 0.8, 0, 0, roll_deg=10), "roh", "senkrecht", {},
     {"vib_hz": 15.0, "vib_amp": 2.0, "gyro_delay": 2}, True),
]


def run_scenario(segs, level, bahn, extra, simkw, with_lever, n_runs, seed0):
    path, roll = segs
    methods = list(METHODS) + (EXTRA_METHODS if with_lever else [])
    rows = {m[0]: {"mv": [], "pv": [], "true_mv": [], "n_true": 0, "n_hit": 0, "n_est": 0}
            for m in methods}
    for k in range(n_runs):
        rng = np.random.default_rng(seed0 + k)
        if bahn == "45":
            yaw = rng.uniform(0, 2 * np.pi)
            axis = (np.cos(yaw) * np.sqrt(0.5), np.sin(yaw) * np.sqrt(0.5), np.sqrt(0.5))
            R0 = Rot.random(random_state=int(rng.integers(1 << 31)))
        else:
            # leicht schraege Bahn, wie bei freien Hanteln ueblich (4,6 Grad)
            axis = (0.0, 0.08, 1.0)
            R0 = bar_R0(rng)
        s = sim.simulate(path, FS, rng, axis=axis, R0=R0, roll_segments=roll,
                         lever=LEVER, errors=errors(rng, level), **simkw)
        v_true = s.qd if bahn == "45" else s.v_world[:, 2]
        true = [reps.metrics(v_true, FS, p) for p in reps.concentric_phases(v_true, FS)]
        for mname, cfg in methods:
            cfg = pipeline.Config(**{**cfg.__dict__, **extra})
            r = pipeline.run(s.acc_raw, s.gyro_raw, s.acc_lsb, s.gyro_lsb, FS, cfg)
            row = rows[mname]
            row["n_true"] += len(true)
            row["n_est"] += len(r["reps"])
            for e, t in reps.match(r["reps"], true):
                row["n_hit"] += 1
                row["mv"].append(e["mv"] - t["mv"])
                row["pv"].append(e["pv"] - t["pv"])
                row["true_mv"].append(t["mv"])
    return rows, float(np.mean([t["mv"] for t in true])), float(np.mean([t["pv"] for t in true]))


def main():
    n_runs = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    out = ["# Simulation: Vergleich der Auswerteverfahren", "",
           f"Automatisch erzeugt von `scripts/sim_eval.py`, {n_runs} Läufe pro Szenario, {FS} Hz.",
           "**Nur Simulation.** Montage, Sensorfehler und Rauschen werden pro Lauf neu gewürfelt.",
           "Fehler der mittleren konzentrischen Geschwindigkeit (MV) gegen die bekannte Wahrheit.",
           "Spalte «gefunden»: richtig zugeordnete Wiederholungen / wahre Anzahl (erkannte Anzahl).", ""]
    for i, (name, segs, level, bahn, extra, simkw, with_lever) in enumerate(SCENARIOS):
        rows, mv, pv = run_scenario(segs, level, bahn, extra, simkw, with_lever, n_runs, 1000 * (i + 1))
        block = [f"## {name}", "", f"Wahre MV {mv:.2f} m/s, wahre Spitze {pv:.2f} m/s.", "",
                 "| Verfahren | gefunden | MV Bias m/s | MV Streuung m/s | MV mittl. Fehler % | Spitze Bias m/s |",
                 "|---|---|---|---|---|---|"]
        for mname, row in rows.items():
            e = np.asarray(row["mv"]); tm = np.asarray(row["true_mv"]); p = np.asarray(row["pv"])
            found = f"{row['n_hit']}/{row['n_true']} ({row['n_est']})"
            if len(e) == 0:
                block.append(f"| {mname} | {found} | | | | |")
                continue
            block.append(f"| {mname} | {found} | {e.mean():+.3f} | {e.std():.3f} | "
                         f"{np.mean(np.abs(e) / tm) * 100:.1f} | {p.mean():+.3f} |")
        block.append("")
        print("\n".join(block))
        out += block
    res = pathlib.Path(__file__).resolve().parents[1] / "results"
    res.mkdir(exist_ok=True)
    (res / "sim_eval.md").write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
