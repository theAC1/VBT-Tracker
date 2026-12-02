"""Vergleichswerkzeug tools/compare_logs.py: gleiche, verschiedene und fehlende Samples."""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))

import compare_logs as cl  # noqa: E402


def log(indices, t0=1000, step=2336, change=None, head=()):
    lines = list(head)
    for i in indices:
        v = [i, -i, 2049, i % 7, 0, 32764]
        if change == i:
            v[5] = 32763
        lines.append(f"#B,0,{i},{t0 + i * step},1,0")
        lines.append(",".join(str(x) for x in v))
    return lines


def test_same_set_is_equal():
    usb = cl.read_samples(log(range(100, 400), head=["#H,vbt-ble-test,0.1.0,who_am_i=0x6A,IMU ok"]))
    ble = cl.read_samples(log(range(0, 500), t0=77, head=["#M,name,test", "#I,0,x,416,0.000488,0.070000"]))
    r = cl.compare(usb, ble)
    assert (r["common"], r["first"], r["last"]) == (300, 100, 399)
    assert r["different"] == [] and r["only_a"] == [] and r["only_b"] == []
    assert r["time_spread_us"] == 0


def test_different_value_is_found():
    r = cl.compare(cl.read_samples(log(range(50))), cl.read_samples(log(range(50), change=17)))
    assert r["different"] == [17]


def test_sample_missing_on_one_side():
    a = cl.read_samples(log([i for i in range(50) if i not in (20, 21)]))
    b = cl.read_samples(log(range(50)))
    r = cl.compare(a, b)
    assert r["only_b"] == [20, 21] and r["only_a"] == [] and r["different"] == []


def test_samples_outside_the_common_range_are_counted():
    """Die USB-Aufnahme beginnt spaeter, der Funk-Export hoert frueher auf: beides wird genannt."""
    usb = cl.read_samples(log(range(100, 500)))
    ble = cl.read_samples(log(range(0, 450)))
    r = cl.compare(usb, ble)
    assert (r["first"], r["last"]) == (100, 449)
    assert r["outside_a"] == (0, 50)                # 450 bis 499 fehlen dem Funk-Export am Ende
    assert r["outside_b"] == (100, 0)
    assert r["only_a"] == [] and r["only_b"] == []


def test_time_spread():
    a = cl.read_samples(log(range(10), step=2336))
    b = cl.read_samples(log(range(10), step=2340))
    assert cl.compare(a, b)["time_spread_us"] == 36


def test_lines_between_blocks_are_ignored():
    lines = log(range(3))
    lines[2:2] = ["#H,vbt-ble-test,0.1.0,who_am_i=0x6A,IMU ok", "#D,mtu,247", ""]
    assert sorted(cl.read_samples(lines)) == [0, 1, 2]


def test_cut_first_line_is_skipped():
    lines = ["12,-12,2049"] + log(range(5, 8))
    assert sorted(cl.read_samples(lines)) == [5, 6, 7]


def test_two_sets_in_one_file_are_refused():
    with pytest.raises(cl.LogError):
        cl.read_samples(log(range(10)) + log(range(10), change=3))


def test_block_with_several_samples_is_refused():
    with pytest.raises(cl.LogError):
        cl.read_samples(["#B,0,0,1000,26,0"])


def test_main_exit_codes(tmp_path, capsys):
    a = tmp_path / "a.log"
    b = tmp_path / "b.log"
    c = tmp_path / "c.log"
    a.write_text("\n".join(log(range(30))) + "\n")
    b.write_text("\n".join(log(range(30), change=4)) + "\n")
    c.write_text("\n".join(log(range(100, 130))) + "\n")
    assert cl.main(["x", str(a), str(a)]) == 0
    assert cl.main(["x", str(a), str(b)]) == 1
    assert cl.main(["x", str(a), str(c)]) == 1
    assert cl.main(["x", str(a), str(tmp_path / "fehlt.log")]) == 2
    assert "Verschiedene Rohwerte" in capsys.readouterr().out
