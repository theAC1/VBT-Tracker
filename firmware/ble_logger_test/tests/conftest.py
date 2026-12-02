"""Baut das Pruefprogramm vbt_host aus den Quellen der Firmware und stellt es den Tests bereit.

Aufruf aus dem Repository:  python -m pytest firmware/ble_logger_test/tests
Braucht einen C++-Compiler. Gesucht wird in dieser Reihenfolge: Umgebungsvariable CXX,
g++, clang++, c++, zig (als "zig c++", auch unter .tools/ im Repository).
"""
from __future__ import annotations

import glob
import os
import pathlib
import shlex
import shutil
import subprocess
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
SKETCH = HERE.parent
REPO = SKETCH.parents[1]
sys.path.insert(0, str(REPO / "protocol"))      # Referenz-Codec vbtproto aus AP1
sys.path.insert(0, str(HERE))

from simhost import Sensor  # noqa: E402

SOURCES = ["tests/vbt_host.cpp", "vbt_packet.cpp", "vbt_core.cpp", "vbt_cadence.cpp", "vbt_reqq.cpp"]
FLAGS = ["-std=c++11", "-O1", "-Wall", "-Wextra", "-Werror"]


def find_compiler():
    if os.environ.get("CXX"):
        return shlex.split(os.environ["CXX"])
    for name in ("g++", "clang++", "c++"):
        if shutil.which(name):
            return [name]
    zig = shutil.which("zig")
    if not zig:
        hits = [h for h in sorted(glob.glob(str(REPO / ".tools" / "zig*" / "zig*"))) if os.path.isfile(h)]
        zig = hits[0] if hits else None
    return [zig, "c++"] if zig else None


@pytest.fixture(scope="session")
def host_exe(tmp_path_factory):
    compiler = find_compiler()
    if compiler is None:
        pytest.fail("Kein C++-Compiler gefunden (CXX, g++, clang++, c++, zig). Ohne ihn laeuft kein Test.")
    exe = tmp_path_factory.mktemp("vbt_host") / ("vbt_host.exe" if os.name == "nt" else "vbt_host")
    cmd = compiler + FLAGS + [str(SKETCH / s) for s in SOURCES] + ["-o", str(exe)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        pytest.fail("vbt_host liess sich nicht bauen:\n" + " ".join(cmd) + "\n" + res.stdout + res.stderr)
    return exe


@pytest.fixture
def sensor(host_exe):
    s = Sensor(host_exe)
    yield s
    s.close()
