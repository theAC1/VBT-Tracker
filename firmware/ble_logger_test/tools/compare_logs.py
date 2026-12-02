#!/usr/bin/env python3
"""Vergleicht zwei Aufnahmen desselben Satzes im Logger-Textformat, Sample fuer Sample.

    python firmware/ble_logger_test/tools/compare_logs.py <usb.log> <funk.log>

Gedacht fuer die Abnahme der Funk-Test-Firmware: eine Datei kommt von
analysis/scripts/usb_record.py (Kabel), die andere aus dem Export der Web-App (Funk).
Beide tragen im Feld seq der Zeile #B den sample_index des Satzes. Verglichen werden
die Rohwerte aller Samples, die in beiden Dateien stehen.

Rueckgabe 0, wenn alle gemeinsamen Samples gleich sind und es mindestens eines gibt.
Braucht nur die Standardbibliothek.
"""
from __future__ import annotations

import sys


class LogError(Exception):
    pass


def read_samples(lines) -> dict:
    """sample_index -> (t_us, (ax, ay, az, gx, gy, gz)). Nur Bloecke mit einem Sample."""
    out = {}
    pending = None
    for number, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line:
            continue
        if line[0] == "#":
            pending = None
            p = line.split(",")
            if p[0] == "#B":
                try:
                    seq, t_us, count = int(p[2]), int(p[3]), int(p[4])
                except (ValueError, IndexError):
                    raise LogError(f"Zeile {number}: #B nicht lesbar")
                if count != 1:
                    raise LogError(f"Zeile {number}: Block mit {count} Samples, erwartet ist 1 je Block")
                pending = (seq, t_us)
            continue
        if pending is None:
            continue                     # Datenzeile ohne Kopf, zum Beispiel am abgeschnittenen Anfang
        try:
            values = tuple(int(x) for x in line.split(","))
        except ValueError:
            pending = None
            continue
        if len(values) != 6:
            pending = None
            continue
        seq, t_us = pending
        pending = None
        if seq in out and out[seq][1] != values:
            raise LogError(f"Zeile {number}: sample_index {seq} steht zweimal mit verschiedenen Werten "
                           "in der Datei. Enthaelt sie mehr als einen Satz?")
        out[seq] = (t_us, values)
    return out


def compare(a: dict, b: dict) -> dict:
    common = sorted(set(a) & set(b))
    res = {
        "count_a": len(a),
        "count_b": len(b),
        "common": len(common),
        "different": [i for i in common if a[i][1] != b[i][1]],
        "only_a": [],
        "only_b": [],
        "outside_a": (0, 0),
        "outside_b": (0, 0),
        "time_spread_us": None,
    }
    if common:
        lo, hi = common[0], common[-1]
        res["first"], res["last"] = lo, hi
        # fehlt im gemeinsamen Bereich ein Index auf einer Seite, hat diese Seite ihn verloren
        res["only_a"] = sorted(i for i in a if lo <= i <= hi and i not in b)
        res["only_b"] = sorted(i for i in b if lo <= i <= hi and i not in a)
        # Samples vor und nach dem gemeinsamen Bereich: Eine Seite hat spaeter begonnen oder
        # frueher aufgehoert. Das ist kein Fehler, soll aber nicht untergehen.
        res["outside_a"] = (sum(1 for i in a if i < lo), sum(1 for i in a if i > hi))
        res["outside_b"] = (sum(1 for i in b if i < lo), sum(1 for i in b if i > hi))
        # Die Uhren haben verschiedene Nullpunkte, vergleichbar ist nur der Abstand zum ersten Sample
        diffs = [(a[i][0] - a[lo][0]) - (b[i][0] - b[lo][0]) for i in common]
        res["time_spread_us"] = max(diffs) - min(diffs)
    return res


def short(indices, limit=10) -> str:
    text = ", ".join(str(i) for i in indices[:limit])
    return text + (f" und {len(indices) - limit} weitere" if len(indices) > limit else "")


def main(argv) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    try:
        with open(argv[1], encoding="ascii", errors="replace") as f:
            a = read_samples(f)
        with open(argv[2], encoding="ascii", errors="replace") as f:
            b = read_samples(f)
    except (OSError, LogError) as e:
        print(f"Fehler: {e}")
        return 2
    r = compare(a, b)
    print(f"Datei 1: {r['count_a']} Samples, Datei 2: {r['count_b']} Samples")
    if not r["common"]:
        print("Kein gemeinsamer sample_index. Nicht derselbe Satz?")
        return 1
    print(f"Gemeinsam: {r['common']} Samples, sample_index {r['first']} bis {r['last']}")
    print(f"Verschiedene Rohwerte: {len(r['different'])}"
          + (f" (sample_index {short(r['different'])})" if r["different"] else ""))
    print(f"Im gemeinsamen Bereich nur in Datei 1: {len(r['only_a'])}"
          + (f" (sample_index {short(r['only_a'])})" if r["only_a"] else ""))
    print(f"Im gemeinsamen Bereich nur in Datei 2: {len(r['only_b'])}"
          + (f" (sample_index {short(r['only_b'])})" if r["only_b"] else ""))
    for name, (before, after) in (("Datei 1", r["outside_a"]), ("Datei 2", r["outside_b"])):
        if before or after:
            print(f"Ausserhalb des gemeinsamen Bereichs nur in {name}: {before} davor, {after} danach")
    print(f"Zeit: Abstaende zum ersten gemeinsamen Sample weichen um hoechstens {r['time_spread_us']} us voneinander ab")
    return 1 if r["different"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
