#!/usr/bin/env python3
"""Erste Auswertung einer USB-Aufnahme: Zeitbasis, Luecken, Ruhewerte, optional Wiederholungen.

    python scripts/usb_check.py data/raw/<datei>.log [--reps] [--mode path]

Alle Zahlen sind Messwerte dieser einen Aufnahme, keine Kennwerte des Sensors.
"""
import argparse
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from vbt import G, logio                     # noqa: E402
from vbt.pipeline import Config, run         # noqa: E402
from vbt.rest import detect_rest             # noqa: E402


def report(path, want_reps=False, mode="vertical"):
    log = logio.read(path)
    out = [f"Datei: {path}"]
    for k, v in log.meta.items():
        out.append(f"  {k}: {v}")
    out.append(f"  unlesbare Zeilen: {log.bad_lines}")
    if not log.streams:
        out.append("Keine IMU-Daten in der Datei.")
        return "\n".join(out), None

    for i, s in sorted(log.streams.items()):
        out.append(f"\nIMU {i}: {s.name}, Nennrate {s.odr_hz:g} Hz, {len(s.t_us)} Samples")
        if len(s.t_us) < 50 or s.data.shape[1] != 6:
            out.append("  zu wenig Daten oder kein 6-Achsen-Kanal, keine Auswertung")
            continue
        tm = logio.timing(s.t_us, s.odr_hz)
        out.append(f"  Dauer {tm['dur']:.1f} s")
        out.append(f"  Abtastrate {tm['fs']:.2f} Hz (Samples durch Dauer), Abweichung von der Nennrate {tm['odr_dev_pct']:+.2f} %")
        out.append(f"  Luecken {tm['gaps']}, geschaetzt verlorene Samples {tm['lost']}, groesster Abstand {tm['max_gap_ms']:.1f} ms")
        out.append(f"  Streuung der Abstaende ohne Luecken {tm['jitter_us']:.0f} us (Polling plus 30.5 us Zeitraster)")
        sat = int(np.sum(np.abs(s.data) >= 32700))
        out.append(f"  Werte am Anschlag (Betrag ab 32700): {sat}")
        if len(s.temp_raw):
            tc = 25.0 + s.temp_raw / 256.0
            out.append(f"  Chip-Temperatur {tc.min():.1f} bis {tc.max():.1f} Grad C")

        fs = tm["fs"]
        if tm["lost"] == 0:
            d = s.data.astype(float)             # lueckenlos: Rohwerte, Interpolation wuerde das Rauschen glaetten
        else:
            _, d = logio.resample_uniform(s.t_us, s.data, fs)
        acc = d[:, 0:3] * s.acc_lsb
        gyro = d[:, 3:6] * s.gyro_lsb
        rests = detect_rest(acc, gyro, fs)
        if not rests:
            out.append("  keine Ruhephase gefunden")
        else:
            a, b = max(rests, key=lambda r: r[1] - r[0])
            ar, gr = acc[a:b], np.degrees(gyro[a:b])
            am = ar.mean(axis=0)
            out.append(f"  Ruhephasen: {len(rests)}, laengste {(b - a) / fs:.1f} s")
            out.append(f"    |a| = {np.linalg.norm(am) / G:.4f} g (Soll 1, Abweichung = Offset und Skalenfehler, unkalibriert)")
            tilt = np.degrees(np.arccos(min(1.0, abs(am[2]) / np.linalg.norm(am))))
            out.append(f"    Neigung der Chip-Z-Achse gegen die Senkrechte: {tilt:.1f} Grad")
            out.append("    a  Mittel [g]:        " + ", ".join(f"{v / G:+.4f}" for v in am))
            out.append("    a  Rauschen [mg]:     " + ", ".join(f"{v / G * 1e3:.2f}" for v in ar.std(axis=0)))
            out.append("    Kreisel Offset [dps]: " + ", ".join(f"{v:+.3f}" for v in gr.mean(axis=0)))
            out.append("    Kreisel Rauschen [dps]: " + ", ".join(f"{v:.3f}" for v in gr.std(axis=0)))

        if want_reps:
            try:
                res = run(d[:, 0:3], d[:, 3:6], s.acc_lsb, s.gyro_lsb, fs, Config(mode=mode))
            except RuntimeError as e:
                out.append(f"  Wiederholungen: nicht auswertbar ({e})")
            else:
                out.append(f"  Wiederholungen: {len(res['reps'])} (Modus {mode}, Pipeline bisher nur an Simulation geprueft)")
                for k, r in enumerate(res["reps"], 1):
                    out.append(f"    {k}: MV {r['mv']:.3f} m/s, Spitze {r['pv']:.3f} m/s, Weg {r['rom']:.3f} m, Dauer {r['dur']:.2f} s")
    return "\n".join(out), log


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--reps", action="store_true", help="Pipeline laufen lassen (Aufnahme muss in Ruhe beginnen und enden)")
    ap.add_argument("--mode", default="vertical", choices=("vertical", "path"))
    a = ap.parse_args()
    text, _ = report(a.file, a.reps, a.mode)
    print(text)


if __name__ == "__main__":
    main()
