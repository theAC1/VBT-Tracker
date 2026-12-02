"""Leser fuer das USB-Logger-Textformat (docs/shared/uebergaben.md, Eintrag 30.11.2026).

    #I,<imu>,<name>,<odr_hz>,<acc_g_per_lsb>,<gyro_dps_per_lsb>
    #B,<imu>,<seq>,<t_us>,<count>,<flags>      danach <count> Zeilen mit 6 (oder 3) Ganzzahlen
    #T,<imu>,<t_us>,<temp_raw>                 optional
    #M,<schluessel>,<wert>                     optional, vom Aufzeichnungsskript

t_us im Block ist die Zeit des letzten Samples. Fruehere Samples eines Blocks werden
mit dem Nenn-Abstand 1/odr zurueckgerechnet. Unbekannte und kaputte Zeilen werden
gezaehlt und uebersprungen, damit ein Abbruch mitten in der Zeile nichts zerstoert.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import G


@dataclass
class ImuStream:
    imu: int
    name: str = ""
    odr_hz: float = 0.0
    acc_g_per_lsb: float = 0.0
    gyro_dps_per_lsb: float = 0.0
    t_us: np.ndarray = field(default_factory=lambda: np.zeros(0, np.int64))
    seq: np.ndarray = field(default_factory=lambda: np.zeros(0, np.int64))
    flags: np.ndarray = field(default_factory=lambda: np.zeros(0, np.int64))
    data: np.ndarray = field(default_factory=lambda: np.zeros((0, 6), np.int64))
    temp_t_us: np.ndarray = field(default_factory=lambda: np.zeros(0, np.int64))
    temp_raw: np.ndarray = field(default_factory=lambda: np.zeros(0, np.int64))

    @property
    def acc_lsb(self) -> float:
        """m/s^2 pro LSB."""
        return self.acc_g_per_lsb * G

    @property
    def gyro_lsb(self) -> float:
        """rad/s pro LSB."""
        return np.radians(self.gyro_dps_per_lsb)

    @property
    def acc_raw(self) -> np.ndarray:
        return self.data[:, 0:3]

    @property
    def gyro_raw(self) -> np.ndarray:
        return self.data[:, 3:6]


@dataclass
class Log:
    streams: dict
    meta: dict
    bad_lines: int
    notes: list


def parse(lines) -> Log:
    streams: dict[int, ImuStream] = {}
    buf: dict[int, dict] = {}
    meta: dict[str, str] = {}
    notes: list[str] = []
    bad = 0
    pending = None          # (imu, seq, t_us, count, flags, rows)

    def stream(i):
        if i not in streams:
            streams[i] = ImuStream(imu=i)
            buf[i] = {"t": [], "seq": [], "flags": [], "data": [], "tt": [], "tv": []}
        return streams[i]

    def close_block():
        nonlocal pending, bad
        if pending is None:
            return
        imu, seq, t_us, count, flags, rows = pending
        pending = None
        if len(rows) != count or count == 0:
            bad += 1
            return
        s = stream(imu)
        dt_us = 1e6 / s.odr_hz if s.odr_hz > 0 else 0.0
        b = buf[imu]
        for k, row in enumerate(rows):
            b["t"].append(int(round(t_us - (count - 1 - k) * dt_us)))
            b["seq"].append(seq)
            b["flags"].append(flags)
            b["data"].append(row)

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line[0] == "#":
            close_block()
            p = line.split(",")
            try:
                if p[0] == "#I":
                    s = stream(int(p[1]))
                    s.name = p[2]
                    s.odr_hz = float(p[3])
                    s.acc_g_per_lsb = float(p[4])
                    s.gyro_dps_per_lsb = float(p[5])
                elif p[0] == "#B":
                    pending = (int(p[1]), int(p[2]), int(p[3]), int(p[4]), int(p[5]), [])
                    stream(pending[0])
                elif p[0] == "#T":
                    stream(int(p[1]))
                    buf[int(p[1])]["tt"].append(int(p[2]))
                    buf[int(p[1])]["tv"].append(int(p[3]))
                elif p[0] == "#M":
                    meta[p[1]] = ",".join(p[2:])
                else:
                    notes.append(line)
            except (ValueError, IndexError):
                bad += 1
                pending = None
            continue
        if pending is None:
            bad += 1
            continue
        try:
            row = [int(x) for x in line.split(",")]
        except ValueError:
            bad += 1
            pending = None
            continue
        if len(row) not in (3, 6):
            bad += 1
            pending = None
            continue
        pending[5].append(row)
        if len(pending[5]) == pending[3]:
            close_block()
    close_block()

    for i, s in streams.items():
        b = buf[i]
        width = len(b["data"][0]) if b["data"] else 6
        rows = [r for r in b["data"] if len(r) == width]
        s.data = np.array(rows, np.int64).reshape(-1, width)
        s.t_us = np.array(b["t"], np.int64)
        s.seq = np.array(b["seq"], np.int64)
        s.flags = np.array(b["flags"], np.int64)
        s.temp_t_us = np.array(b["tt"], np.int64)
        s.temp_raw = np.array(b["tv"], np.int64)
    return Log(streams=streams, meta=meta, bad_lines=bad, notes=notes)


def read(path) -> Log:
    with open(path, "r", errors="replace") as f:
        return parse(f)


def timing(t_us, odr_hz):
    """Echte Abtastrate und Luecken aus den Zeitstempeln.

    Rate = Anzahl Abstaende (plus geschaetzt verlorene) durch die Dauer. Der Median der
    Abstaende taugt dafuer nicht: Die Zeitstempel liegen auf einem Raster (30.5 us beim
    Test-Logger), der Median springt deshalb in Stufen von gut 1 %. Er dient nur dazu,
    Luecken zu erkennen (Abstand ueber 1.5 Median-Abstaenden).
    """
    t = np.asarray(t_us, float) * 1e-6
    if len(t) < 3:
        return {"n": len(t), "fs": float("nan"), "gaps": 0, "lost": 0, "jitter_us": float("nan"), "dur": 0.0}
    d = np.diff(t)
    med = float(np.median(d))
    gap = d > 1.5 * med
    lost = int(np.sum(np.round(d[gap] / med) - 1))
    fs = (len(t) - 1 + lost) / float(t[-1] - t[0])
    return {
        "n": len(t),
        "dur": float(t[-1] - t[0]),
        "fs": fs,
        "fs_median": 1.0 / med,
        "gaps": int(gap.sum()),
        "lost": lost,
        "max_gap_ms": float(d.max() * 1e3),
        "jitter_us": float(np.std(d[~gap]) * 1e6),
        "odr_dev_pct": (fs / odr_hz - 1.0) * 100.0 if odr_hz else float("nan"),
    }


def resample_uniform(t_us, data, fs):
    """Lineare Interpolation auf ein gleichmaessiges Raster. Fuellt auch Luecken,
    das ist bei langen Luecken eine Schaetzung und keine Messung."""
    t = (np.asarray(t_us, float) - float(t_us[0])) * 1e-6
    n = int(np.floor(t[-1] * fs)) + 1
    tu = np.arange(n) / fs
    d = np.asarray(data, float)
    out = np.column_stack([np.interp(tu, t, d[:, k]) for k in range(d.shape[1])])
    return tu, out
