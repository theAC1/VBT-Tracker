#!/usr/bin/env python3
"""Gefuehrte Lagen-Aufnahme fuer die Kalibrierung.

    python scripts/usb_lagen.py              # 6 Lagen, je 5 s
    python scripts/usb_lagen.py --lagen 9    # mehr Lagen, dann ist der Restfehler eine Kontrolle

Ablauf: Board in eine Lage legen und loslassen. Der Balken laeuft, solange es ruhig liegt.
Bei "gespeichert" (mit Signalton) in die naechste Lage legen. Genaue Winkel sind egal,
die Lagen muessen nur deutlich verschieden sein. Abbruch mit Ctrl-C.
"""
import argparse
import datetime as dt
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

try:
    import serial
except ImportError:
    sys.exit("pyserial fehlt. Bitte mit dem Python der Umgebung starten: ~/VBT-Tracker-Software/.venv/bin/python")

from usb_record import find_port                 # noqa: E402
from vbt.calib import fit_accel                  # noqa: E402
from vbt.guide import LagenGuide                 # noqa: E402

BAR = 24


def bar(p):
    k = int(round(p * BAR))
    return "[" + "#" * k + "." * (BAR - k) + "]"


def status_line(g, hold):
    k = len(g.lagen) + 1
    head = f"Lage {min(k, g.n_target)}/{g.n_target}"
    if g.state == "ruhig":
        return f"{head}  {bar(g.progress)} {g.progress * hold:3.1f}/{hold:.0f} s  ruhig, liegen lassen"
    if g.state == "bewegt":
        return f"{head}  {bar(0)}  bewegt: hinlegen und loslassen"
    if g.state == "fertig_warten":
        return f"{head}  jetzt in eine neue Lage legen"
    if g.state == "doppelt":
        return f"{head}  diese Lage gab es schon, bitte anders hinlegen"
    return head


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port")
    ap.add_argument("--odr", type=int, default=416, choices=(208, 416))
    ap.add_argument("--lagen", type=int, default=6, help="Anzahl Lagen, mindestens 6")
    ap.add_argument("--halten", type=float, default=5.0, help="Sekunden ruhig pro Lage")
    ap.add_argument("--max-seconds", type=float, default=900.0)
    ap.add_argument("--out", default=str(pathlib.Path(__file__).resolve().parents[1] / "data" / "raw"))
    a = ap.parse_args()
    if a.lagen < 6:
        sys.exit("Mindestens 6 Lagen, sonst ist die Kalibrierung nicht bestimmt.")

    port = a.port or find_port()
    out_dir = pathlib.Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = out_dir / f"{stamp}_lagen.log"

    with serial.Serial(port, 115200, timeout=0.2) as ser, open(path, "w") as f:
        f.write(f"#M,host_utc,{stamp}\n#M,name,lagen\n#M,note,gefuehrt {a.lagen} Lagen je {a.halten:g} s\n#M,odr_req,{a.odr}\n")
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
        print(f"Gefuehrte Aufnahme: {a.lagen} Lagen, je {a.halten:g} s ruhig. Datei: {path}")
        print("Board in die erste Lage legen und loslassen.\n")

        g = None
        t_us = None
        left = 0
        last_print = 0.0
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
                            g = LagenGuide(acc_g_per_lsb=float(p[4]), gyro_dps_per_lsb=float(p[5]), odr_hz=float(p[3]),
                                           n_target=a.lagen, hold_s=a.halten)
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
                    if ev[0] == "angenommen":
                        l = ev[1]
                        norm = float((l.acc_g ** 2).sum() ** 0.5)
                        f.write(f"#M,lage_{l.k},{l.t0_us},{l.t1_us},{l.acc_g[0]:.5f},{l.acc_g[1]:.5f},{l.acc_g[2]:.5f}\n")
                        cov = " ".join(f"{n}{'✓' if ok else '·'}" for n, ok in g.coverage().items())
                        print(f"\r\033[K\a✓ Lage {l.k} gespeichert  |a| = {norm:.4f} g   oben: {cov}")
                    elif ev[0] == "neu_zaehlen":
                        print("\r\033[K  bewegt, Zaehler beginnt neu", end="", flush=True)
                        last_print = time.time() + 0.6
                if g.state == "fertig":
                    break
                now = time.time()
                if now - last_print > 0.1:
                    last_print = now
                    print("\r\033[K" + status_line(g, a.halten), end="", flush=True)
        except KeyboardInterrupt:
            print("\nabgebrochen")
        ser.write(b"X\n")
        time.sleep(0.3)
        for raw in ser.readlines():
            f.write(raw.decode("ascii", "replace").rstrip("\r\n") + "\n")

        print()
        if g is None or len(g.lagen) < 6:
            n = 0 if g is None else len(g.lagen)
            print(f"Nur {n} Lagen erfasst, keine Kalibrierung gerechnet. Rohdaten liegen in {path}")
            return
        cal = fit_accel([l.acc_g for l in g.lagen])
        gb = sum(l.gyro_dps * l.n for l in g.lagen) / sum(l.n for l in g.lagen)
        f.write("#M,kal_bias_g," + ",".join(f"{v:.5f}" for v in cal["bias_g"]) + "\n")
        f.write("#M,kal_scale," + ",".join(f"{v:.5f}" for v in cal["scale"]) + "\n")
        f.write("#M,kal_gyro_bias_dps," + ",".join(f"{v:.4f}" for v in gb) + "\n")

    print(f"Fertig, {len(g.lagen)} Lagen. Erste Kalibrierung (Schaetzung, ein Durchgang):")
    print("  Offset  [mg]: " + ", ".join(f"{v * 1e3:+.1f}" for v in cal["bias_g"]))
    print("  Skala      : " + ", ".join(f"{v:.4f}" for v in cal["scale"]))
    print("  Kreisel-Offset [dps]: " + ", ".join(f"{v:+.3f}" for v in gb))
    print(f"  Fehler im Betrag der Schwerkraft: vorher {cal['rms_vorher_mg']:.1f} mg, nachher {cal['rms_nachher_mg']:.2f} mg")
    if len(g.lagen) < 9:
        print("  Hinweis: Mit 6 Lagen ist 'nachher' rechnerisch fast null und keine Kontrolle. Mit --lagen 9 wird es eine.")
    print(f"Datei: {path}")


if __name__ == "__main__":
    main()
