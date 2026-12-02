"""Liest eine Exportdatei der Web-App mit dem echten Leser analysis/vbt/logio.py und gibt
das Ergebnis als JSON aus. Wird vom Test test/export.test.ts aufgerufen, wenn die Umgebungs-
variable VBT_PYTHON auf ein Python mit den Paketen aus analysis/requirements.txt zeigt.

    python web/scripts/check_export.py web/test/fixtures/<datei>.log
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis"))

from vbt import logio  # noqa: E402


def main(path):
    log = logio.read(path)
    out = {"bad_lines": log.bad_lines, "meta": log.meta, "notes": log.notes, "streams": {}}
    for i, s in log.streams.items():
        tm = logio.timing(s.t_us, s.odr_hz)
        out["streams"][str(i)] = {
            "name": s.name,
            "odr_hz": s.odr_hz,
            "acc_g_per_lsb": s.acc_g_per_lsb,
            "gyro_dps_per_lsb": s.gyro_dps_per_lsb,
            "n": int(len(s.t_us)),
            "width": int(s.data.shape[1]),
            "seq_first": int(s.seq[0]),
            "seq_last": int(s.seq[-1]),
            "t_first": int(s.t_us[0]),
            "t_last": int(s.t_us[-1]),
            "t_monotonic": bool((s.t_us[1:] > s.t_us[:-1]).all()),
            "flags": sorted(int(f) for f in set(s.flags.tolist())),
            "first_row": [int(v) for v in s.data[0]],
            "timing": {k: float(v) for k, v in tm.items()},
        }
    print(json.dumps(out))


if __name__ == "__main__":
    main(sys.argv[1])
