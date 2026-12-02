"""Tests fuer den Logger-Leser. Alle Daten hier sind SIMULIERT, keine Messung."""
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))

from vbt import logio, sim                      # noqa: E402
import usb_check                                # noqa: E402
from sim_eval import make_set                   # noqa: E402

FS = 416.0


def synth_log(acc_raw, gyro_raw, fs=FS, drop=(), block=1, t0=1_000_000, odr_err=0.0, tick_us=0.0):
    """Baut Logger-Text aus Rohwerten. drop: Indizes, die fehlen (wie beim Polling)."""
    lines = ["#M,name,simuliert", "#H,vbt-usb-test,1,who_am_i=0x6A,IMU ok (LSM6DS3TR-C)",
             f"#I,0,SIM,{fs:g},0.000488,0.070000"]
    dt_us = 1e6 / (fs * (1.0 + odr_err))

    def stamp(k):
        t = t0 + k * dt_us
        if tick_us:
            t = np.floor(t / tick_us) * tick_us            # Zeitraster wie RTC2 am Board
        return int(t)
    keep = [k for k in range(len(acc_raw)) if k not in set(drop)]
    seq = 0
    for b in range(0, len(keep), block):
        idx = keep[b:b + block]
        lines.append(f"#B,0,{seq},{stamp(idx[-1])},{len(idx)},0")
        for k in idx:
            a, g = acc_raw[k], gyro_raw[k]
            lines.append(f"{a[0]},{a[1]},{a[2]},{g[0]},{g[1]},{g[2]}")
        seq += 1
        if b % 400 == 0:
            lines.append(f"#T,0,{stamp(idx[-1])},512")
    lines.append("#D,stop,seq=0,i2c_errors=0")
    return lines


def sim_set(seed=1, n=3):
    rng = np.random.default_rng(seed)
    path, roll = make_set("move", n, 0.5, 1.5, 0.8, 0.3, 1.0)
    r = sim.simulate(path, FS, rng, roll_segments=roll)
    return r


def test_roundtrip_values_and_scale():
    r = sim_set()
    log = logio.parse(synth_log(r.acc_raw, r.gyro_raw))
    s = log.streams[0]
    assert log.bad_lines == 0
    assert s.name == "SIM" and s.odr_hz == FS
    assert np.array_equal(s.acc_raw, r.acc_raw) and np.array_equal(s.gyro_raw, r.gyro_raw)
    assert abs(s.acc_lsb - r.acc_lsb) < 1e-12 and abs(s.gyro_lsb - r.gyro_lsb) < 1e-12
    assert log.meta["name"] == "simuliert"
    assert len(s.temp_raw) > 0 and s.temp_raw[0] == 512


def test_block_times_are_back_calculated():
    r = sim_set()
    a = logio.parse(synth_log(r.acc_raw, r.gyro_raw, block=1)).streams[0]
    b = logio.parse(synth_log(r.acc_raw, r.gyro_raw, block=32)).streams[0]
    assert len(a.t_us) == len(b.t_us)
    assert np.max(np.abs(a.t_us - b.t_us)) <= 2          # Rundung
    assert np.array_equal(a.data, b.data)


def test_timing_finds_rate_and_gaps():
    r = sim_set()
    drop = [500, 501, 502, 2000]
    s = logio.parse(synth_log(r.acc_raw, r.gyro_raw, drop=drop, odr_err=0.02)).streams[0]
    tm = logio.timing(s.t_us, s.odr_hz)
    assert abs(tm["odr_dev_pct"] - 2.0) < 0.05
    assert tm["gaps"] == 2 and tm["lost"] == 4


def test_rate_is_not_fooled_by_timestamp_raster():
    """Fall aus der ersten echten Aufnahme (02.12.2026): Sensor laeuft rund 2.9 % schneller
    als die Nennrate, Zeitstempel im 30.5-us-Raster. Der Median der Abstaende lag daneben."""
    r = sim_set()
    s = logio.parse(synth_log(r.acc_raw, r.gyro_raw, odr_err=0.0293, tick_us=1e6 / 32768)).streams[0]
    tm = logio.timing(s.t_us, s.odr_hz)
    assert abs(tm["odr_dev_pct"] - 2.93) < 0.05
    assert abs(tm["fs_median"] / tm["fs"] - 1.0) > 0.005          # der Median waere falsch
    assert tm["gaps"] == 0


def test_broken_lines_are_skipped():
    r = sim_set()
    lines = synth_log(r.acc_raw[:200], r.gyro_raw[:200])
    lines.insert(10, "12,34,xx")                         # kaputte Datenzeile
    lines.insert(40, "#B,0,abc")                         # kaputter Kopf
    lines.append("#B,0,999,5000000,1,0")                 # Abbruch mitten im Block
    log = logio.parse(lines)
    assert log.bad_lines >= 3
    assert 190 <= len(log.streams[0].t_us) < 200


def test_resample_fills_gap_on_uniform_grid():
    t = np.array([0, 1000, 2000, 5000, 6000])            # us, Luecke von 2 Samples
    d = np.arange(5, dtype=float).reshape(-1, 1) * 10
    tu, out = logio.resample_uniform(t, d, 1000.0)
    assert len(tu) == 7
    assert abs(out[3, 0] - (20 + 10 / 3)) < 1e-9


def test_check_report_end_to_end(tmp_path):
    r = sim_set(n=3)
    p = tmp_path / "sim.log"
    p.write_text("\n".join(synth_log(r.acc_raw, r.gyro_raw, drop=[777])) + "\n")
    text, log = usb_check.report(str(p), want_reps=True)
    assert "Wiederholungen: 3" in text
    assert "Luecken 1" in text
    assert "|a| = " in text
