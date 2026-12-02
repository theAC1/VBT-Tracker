#!/usr/bin/env python3
"""Zeichnet den USB-Test-Logger auf (firmware/usb_logger_test).

    python scripts/usb_record.py --name ruhe --seconds 30
    python scripts/usb_record.py --name kniebeuge_60kg --seconds 60 --odr 416

Schreibt nach analysis/data/raw/<UTC-Zeit>_<name>.log. Abbruch mit Ctrl-C ist in Ordnung.
"""
import argparse
import datetime as dt
import pathlib
import re
import sys
import time

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    sys.exit("pyserial fehlt: pip install pyserial")

SEEED_VID = 0x2886


def find_port():
    ports = list(list_ports.comports())
    seeed = [p.device for p in ports if p.vid == SEEED_VID]
    if len(seeed) == 1:
        return seeed[0]
    names = ", ".join(f"{p.device} ({p.description})" for p in ports) or "keine"
    sys.exit(f"Port nicht eindeutig, bitte --port angeben. Gefunden: {names}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", help="z. B. /dev/ttyACM0, sonst automatisch")
    ap.add_argument("--odr", type=int, default=416, choices=(208, 416))
    ap.add_argument("--seconds", type=float, default=30.0)
    ap.add_argument("--name", default="test", help="kurzer Name der Aufnahme")
    ap.add_argument("--note", default="", help="freie Notiz, z. B. Uebung, Last, Montage")
    ap.add_argument("--out", default=str(pathlib.Path(__file__).resolve().parents[1] / "data" / "raw"))
    a = ap.parse_args()

    port = a.port or find_port()
    out_dir = pathlib.Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    name = re.sub(r"[^A-Za-z0-9_-]+", "_", a.name)
    path = out_dir / f"{stamp}_{name}.log"

    with serial.Serial(port, 115200, timeout=0.2) as ser, open(path, "w") as f:
        f.write(f"#M,host_utc,{stamp}\n#M,name,{a.name}\n#M,note,{a.note}\n#M,odr_req,{a.odr}\n")
        ser.write(b"X\n")                       # falls noch ein Stream laeuft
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
        print(hello)
        f.write(hello + "\n")
        if "who_am_i=0x6A" not in hello:
            sys.exit("IMU nicht gefunden. Kein Sense-Board oder IMU ohne Strom. Datei enthaelt nur den Kopf.")

        ser.write(f"S{a.odr}\n".encode())
        print(f"Aufnahme {a.seconds:.0f} s nach {path}")
        n = 0
        t0 = time.time()
        last = t0
        try:
            while time.time() - t0 < a.seconds:
                raw = ser.readline()
                if not raw:
                    continue
                line = raw.decode("ascii", "replace").rstrip("\r\n")
                f.write(line + "\n")
                if line and line[0] != "#":
                    n += 1
                if time.time() - last > 1.0:
                    last = time.time()
                    print(f"\r{n} Samples, {n / (last - t0):.0f} pro s", end="", flush=True)
        except KeyboardInterrupt:
            pass
        ser.write(b"X\n")
        time.sleep(0.3)
        for raw in ser.readlines():
            f.write(raw.decode("ascii", "replace").rstrip("\r\n") + "\n")
    print(f"\nfertig: {n} Samples in {path}")
    print(f"Pruefen mit: python scripts/usb_check.py {path}")


if __name__ == "__main__":
    main()
