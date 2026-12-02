#!/usr/bin/env python3
"""Gefuehrter Hub-Test: Sensor zwischen zwei Flaechen mit bekanntem Hoehenunterschied bewegen.

    python scripts/usb_hub.py --hub 0.75             # Hoehenunterschied in m (75 geht auch, dann cm)
    python scripts/usb_hub.py --hub 0.75 --wdh 8
    python scripts/usb_hub.py --hub 0.75 --datei data/raw/<aufnahme>.log     # nur neu auswerten

Ablauf: Board unten hinlegen und loslassen. Nach dem Signalton heben, oben ablegen und
loslassen, nach dem naechsten Signalton senken, und so weiter. Der Weg der Hand dazwischen
ist egal, gemessen wird der senkrechte Weg zwischen zwei Ruhephasen.
"""
import argparse
import datetime as dt
import glob
import pathlib
import sys
import time

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from vbt import logio                              # noqa: E402
from vbt.guide import HubGuide                     # noqa: E402
from vbt.hubtest import evaluate                   # noqa: E402

RAW = pathlib.Path(__file__).resolve().parents[1] / "data" / "raw"
BAR = 20


def bar(p):
    k = int(round(p * BAR))
    return "[" + "#" * k + "." * (BAR - k) + "]"


def find_cal(folder):
    """Neueste gefuehrte Lagen-Aufnahme mit Kalibrierwerten. Liest nur die #M-Zeilen."""
    for path in sorted(glob.glob(str(pathlib.Path(folder) / "*_lagen.log")), reverse=True):
        meta = {}
        with open(path, "r", errors="replace") as f:
            for line in f:
                if line.startswith("#M,kal_"):
                    p = line.strip().split(",")
                    meta[p[1]] = [float(x) for x in p[2:]]
        if "kal_bias_g" in meta and "kal_scale" in meta:
            return {"bias_g": meta["kal_bias_g"], "scale": meta["kal_scale"]}, path
    return None, None


def record(a, hub, path):
    try:
        import serial
    except ImportError:
        sys.exit("pyserial fehlt. Bitte mit dem Python der Umgebung starten: ~/VBT-Tracker-Software/.venv/bin/python")
    from usb_record import find_port
    port = a.port or find_port()
    with serial.Serial(port, 115200, timeout=0.2) as ser, open(path, "w") as f:
        f.write(f"#M,host_utc,{path.name[:16]}\n#M,name,hub\n#M,note,gefuehrt Hub {hub:.3f} m {a.wdh} Wiederholungen\n"
                f"#M,hub_m,{hub:.4f}\n#M,odr_req,{a.odr}\n")
        ser.write(b"X\n")
        time.sleep(0.3)
        ser.reset_input_buffer()
        t0 = time.time()
        hello = None
        while time.time() - t0 < 5.0 and hello is None:
            line = ser.readline().decode("ascii", "replace").strip()
            if line.startswith("#H"):
                hello = line
        if hello is None:
            sys.exit("Kein Lebenszeichen (#H) vom Board. Richtige Firmware, richtiger Port?")
        f.write(hello + "\n")
        if "who_am_i=0x6A" not in hello:
            sys.exit("IMU nicht gefunden: " + hello)
        ser.write(f"S{a.odr}\n".encode())
        print(f"Hub-Test: {a.wdh} mal heben und senken, Hub {hub:.3f} m. Datei: {path}")
        print("Board UNTEN hinlegen und loslassen.\n")

        g, t_us, left, last_print, done = None, None, 0, 0.0, False
        t0 = time.time()
        try:
            while time.time() - t0 < a.max_seconds:
                raw = ser.readline()
                if not raw:
                    continue
                line = raw.decode("ascii", "replace").rstrip("\r\n")
                f.write(line + "\n")
                if not line:
                    continue
                if line[0] == "#":
                    p = line.split(",")
                    try:
                        if p[0] == "#I":
                            g = HubGuide(acc_g_per_lsb=float(p[4]), gyro_dps_per_lsb=float(p[5]), odr_hz=float(p[3]),
                                         n_reps=a.wdh, hold_s=a.halten)
                        elif p[0] == "#B":
                            t_us, left = int(p[3]), int(p[4])
                    except (ValueError, IndexError):
                        left = 0
                    continue
                if g is None or left <= 0:
                    continue
                try:
                    row = [int(x) for x in line.split(",")]
                except ValueError:
                    continue
                if len(row) != 6:
                    continue
                left -= 1
                for ev in g.feed(t_us, row):
                    if ev[0] == "bereit":
                        rep = (ev[1] + 1) // 2
                        if ev[2] == "heben":
                            print(f"\r\033[K\a▲ {rep}/{a.wdh}  jetzt HEBEN, oben ablegen und loslassen")
                        else:
                            print(f"\r\033[K\a▼ {rep}/{a.wdh}  jetzt SENKEN, unten ablegen und loslassen")
                    elif ev[0] == "neu_zaehlen":
                        print("\r\033[K  zu frueh bewegt, Zaehler beginnt neu", end="", flush=True)
                        last_print = time.time() + 0.6
                    elif ev[0] == "fertig":
                        done = True
                if done:
                    break
                now = time.time()
                if now - last_print > 0.1:
                    last_print = now
                    if g.state == "ruhig":
                        msg = f"   {bar(g.progress)} ruhig, liegen lassen ({g.need():.0f} s)"
                    elif g.state == "bereit":
                        msg = "   bereit, jetzt bewegen"
                    else:
                        msg = "   in Bewegung, ablegen und loslassen"
                    print("\r\033[K" + msg, end="", flush=True)
        except KeyboardInterrupt:
            print("\nabgebrochen, werte aus, was da ist")
        ser.write(b"X\n")
        time.sleep(0.3)
        for raw in ser.readlines():
            f.write(raw.decode("ascii", "replace").rstrip("\r\n") + "\n")
    print("\r\033[K\a✓ Aufnahme fertig, werte aus ...\n")


def table(r, hub):
    out = ["  Nr  Richtung  Weg [m]  Abweichung  Dauer [s]  Drehung  Lagefehler  v Spitze [m/s]  Ende"]
    for k, m in enumerate(r["moves"], 1):
        d = "hoch  " if m["dz"] > 0 else "runter"
        if m["sat"]:
            out.append(f"  {k:2d}  {d}    ---      Sensor am Anschlag, nicht auswertbar ({m['dur']:.1f} s)")
            continue
        err = (abs(m["dz"]) / hub - 1) * 100
        out.append(f"  {k:2d}  {d}    {abs(m['dz']):.3f}   {err:+6.1f} %     {m['dur']:4.1f}     {m['rot_deg']:4.0f} Grad  {m['tilt_err_deg']:4.1f} Grad     {abs(m['v_peak']):.2f}        {'Stoss' if m['kind'] == 'stoss' else 'weich'}")
    return "\n".join(out)


def summary(r, hub):
    n = len(r["up"]) + len(r["down"])
    if n == 0:
        return "  keine Hubbewegung erkannt"
    allm = np.concatenate([r["up"], r["down"]])
    out = [f"  Bewegungen ausgewertet: {len(r['up'])} hoch, {len(r['down'])} runter, Ruhephasen {r['n_rests']}"
           + (f", {r['n_sat']} wegen Anschlag verworfen" if r["n_sat"] else ""),
           f"  Weg im Mittel {allm.mean():.3f} m, Soll {hub:.3f} m, Abweichung {r['err_mean_pct']:+.1f} % ({(allm.mean() - hub) * 100:+.1f} cm)",
           f"  Streuung {r['spread_mm']:.0f} mm, groesste Einzelabweichung {r['err_abs_max_pct']:.1f} %"]
    if len(r["up"]) and len(r["down"]):
        out.append(f"  hoch {r['up'].mean():.3f} m, runter {r['down'].mean():.3f} m, Median der Einzelabweichung {np.median(np.abs(allm / hub - 1)) * 100:.1f} %")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hub", type=float, required=True, help="Hoehenunterschied in m (Werte ueber 3 gelten als cm)")
    ap.add_argument("--wdh", type=int, default=5, help="Anzahl heben und senken")
    ap.add_argument("--halten", type=float, default=2.0, help="Sekunden ruhig an jedem Ende")
    ap.add_argument("--port")
    ap.add_argument("--odr", type=int, default=416, choices=(208, 416))
    ap.add_argument("--max-seconds", type=float, default=600.0)
    ap.add_argument("--datei", help="vorhandene Aufnahme neu auswerten, nichts aufzeichnen")
    ap.add_argument("--ohne-kal", action="store_true", help="Kalibrierung nicht anwenden")
    ap.add_argument("--out", default=str(RAW))
    a = ap.parse_args()
    hub = a.hub / 100.0 if a.hub > 3 else a.hub

    if a.datei:
        path = pathlib.Path(a.datei)
    else:
        out_dir = pathlib.Path(a.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        path = out_dir / f"{stamp}_hub.log"
        record(a, hub, path)

    log = logio.read(path)
    if not log.streams:
        sys.exit("Keine IMU-Daten in der Datei.")
    s = log.streams[min(log.streams)]
    cal, cal_file = (None, None) if a.ohne_kal else find_cal(a.out)
    variants = [("mit Kalibrierung aus " + pathlib.Path(cal_file).name, cal)] if cal else []
    variants.append(("ohne Kalibrierung", None))
    print(f"Hub laut Massband: {hub:.3f} m   Abtastrate {logio.timing(s.t_us, s.odr_hz)['fs']:.2f} Hz")
    for k, (name, c) in enumerate(variants):
        try:
            r = evaluate(s, hub_m=hub, cal=c)
        except RuntimeError as e:
            print(f"\n{name}: nicht auswertbar ({e})")
            continue
        print(f"\n{name}:")
        if k == 0:
            print(table(r, hub))
        print(summary(r, hub))
    print("\nDrehung = Unterschied der Lage zwischen Anfang und Ende. Ende = ob beim Ablegen ein Stoss erkannt wurde.")
    print("Lagefehler = Fehler der Kreisel-Lage am Ende der Bewegung, wird an jeder Ruhephase korrigiert.")
    print("Einordnung: Das prueft den Weg, nicht die Geschwindigkeit. Die Soll-Hoehe ist so genau wie dein Massband.")
    print(f"Datei: {path}")


if __name__ == "__main__":
    main()
