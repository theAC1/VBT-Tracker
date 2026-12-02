"""Zweite, unabhaengige Lesart der Testvektoren, direkt aus dem Protokoll v0.2.

Die Vektoren sind synthetisch (keine Messung, keine Hardware). Diese Datei
verwendet absichtlich nichts aus vbtproto: Die Offset-Tabellen sind aus
docs/02_software/ble-protokoll.md (Kap. 2, 4.1 bis 4.4, 7) abgeschrieben und
werden Feld fuer Feld am Offset gelesen. So bricht sie den Zirkel, dass der
Codec nur gegen Vektoren geprueft wird, die er selbst erzeugt hat.
"""
import datetime
import json
import struct
from pathlib import Path

import pytest

VDIR = Path(__file__).resolve().parent.parent / "testvectors"


def load(name):
    with open(VDIR / (name + ".json"), encoding="utf-8") as f:
        return json.load(f)["vectors"]


def of_kind(vectors, *kinds):
    return [v for v in vectors if v["kind"] in kinds]


# ---- Offset-Tabellen (Offset, Typ, Feldname), abgeschrieben aus Kap. 4 ----
INFO = [
    (0, "u8", "proto_major"), (1, "u8", "proto_minor"), (2, "u8", "fw_major"),
    (3, "u8", "fw_minor"), (4, "u8", "fw_patch"), (5, "u8", "hw_rev"),
    (6, "u16", "odr_hz"), (8, "f32", "acc_g_per_lsb"),
    (12, "f32", "gyro_dps_per_lsb"), (16, "u32", "caps"),
    (20, "u32", "device_id"), (24, "u16", "buf_samples"),
    (26, "u16", "att_mtu"), (28, "u16", "boot_count"),
]
STATUS = [
    (0, "u8", "state"), (1, "u8", "flags"), (2, "u16", "set_id"),
    (4, "u32", "idx_head"), (8, "u32", "idx_tail"), (12, "u16", "batt_mv"),
    (14, "i8", "temp_c"), (15, "u8", "error"),
]
RAW_HEAD = [
    (0, "u8", "type"), (1, "u8", "flags"), (2, "u16", "set_id"),
    (4, "u32", "sample_index"), (8, "u32", "t_us"), (12, "u8", "t_off"),
    (13, "u8", "n"),  # Offset 14: u16 reserviert, wird nicht gelesen
]
INFO_LEN, STATUS_LEN, RAW_HEAD_LEN, SAMPLE_LEN = 30, 16, 16, 12
SIZES = {"u8": 1, "i8": 1, "u16": 2, "i16": 2, "u32": 4, "f32": 4}


def read_field(data, offset, typ):
    chunk = data[offset:offset + SIZES[typ]]
    assert len(chunk) == SIZES[typ], "Paket zu kurz fuer Offset %d" % offset
    if typ == "f32":
        return struct.unpack("<f", chunk)[0]
    return int.from_bytes(chunk, "little", signed=typ.startswith("i"))


def read_table(data, table):
    return {name: read_field(data, off, typ) for off, typ, name in table}


# ---- Symbole: Bitnummer -> Name (Kap. 4.1 bis 4.4) ----
CAPS_KNOWN = {0: "RAW_STREAM", 1: "REPLAY", 5: "TEMPERATURE"}
CAPS_OTHER_BITS = (2, 3, 4)  # Reps auf Sensor, Flash-Log, OTA: Namen nicht festgelegt
STATUS_FLAGS = {0: "STREAM_ACTIVE", 1: "REPLAY_RUNNING", 2: "CHARGING",
                3: "USB_PRESENT", 4: "IMU_SATURATED", 5: "BUFFER_OVERWRITTEN",
                6: "TIME_SET"}
STATES = {0: "IDLE", 1: "SET", 2: "PAUSE", 4: "DFU_READY", 255: "ERROR"}
RAW_FLAGS = {0: "REPLAY", 1: "GAP", 2: "LAST", 3: "SAT"}
STATUS_CODES = {0: "OK", 1: "UNKNOWN_OPCODE", 2: "INVALID_PARAM",
                3: "NOT_ALLOWED", 4: "BUSY", 5: "NOT_SUPPORTED",
                6: "MTU_TOO_SMALL", 7: "HARDWARE_ERROR"}
OPCODES = {0x01: "PING", 0x02: "SET_TIME", 0x10: "START_SET", 0x11: "STOP_SET",
           0x12: "END_SESSION", 0x13: "SET_LOAD", 0x20: "STREAM_START",
           0x21: "STREAM_STOP", 0x22: "IMU_CONFIG", 0x30: "CAL_WRITE",
           0x31: "CAL_READ", 0x40: "IDENTIFY", 0x50: "ENTER_DFU",
           0x51: "REBOOT", 0x60: "REP_REPLAY", 0x80: "EVT_BUTTON"}
# Nutzdaten nach Kap. 4.3: opcode -> (Feldname, Offset, Typ). Reserviertes steht nicht drin.
PARAMS = {
    0x02: [("unix_s", 0, "u32")],
    0x10: [("set_id", 0, "u16"), ("last_dag", 2, "u16"), ("exercise_id", 4, "u8")],
    0x13: [("last_dag", 0, "u16")],
    0x20: [("ab_index", 0, "u32")],
    0x22: [("odr_hz", 0, "u16"), ("acc_range_g", 2, "u8"), ("gyro_range_dps", 4, "u16")],
    0x60: [("set_id", 0, "u16")],
    0x80: [("art", 0, "u8")],
}


def names_of(value, table):
    return {name for bit, name in table.items() if value >> bit & 1}


# ---- Info, Status, Raw ----
@pytest.mark.parametrize("v", load("info"), ids=lambda v: v["name"])
def test_info_fields(v):
    data = bytes.fromhex(v["hex"])
    if v.get("decode_only"):
        assert len(data) >= INFO_LEN
    else:
        assert len(data) == INFO_LEN
    assert read_table(data, INFO) == v["fields"]
    caps = v["fields"]["caps"]
    names = set(v["symbols"]["caps"])
    known = names_of(caps, CAPS_KNOWN)
    assert known <= names
    assert len(names - known) == sum(caps >> b & 1 for b in CAPS_OTHER_BITS)


@pytest.mark.parametrize("v", load("status"), ids=lambda v: v["name"])
def test_status_fields(v):
    data = bytes.fromhex(v["hex"])
    if v.get("decode_only"):
        assert len(data) >= STATUS_LEN
    else:
        assert len(data) == STATUS_LEN
    f = read_table(data, STATUS)
    assert f == v["fields"]
    assert STATES.get(f["state"]) == v["symbols"]["state"]
    # Bit 7 ist unbekannt (Kap. 8), also nur Bit 0 bis 6 vergleichen
    assert set(v["symbols"]["flags"]) == names_of(f["flags"], STATUS_FLAGS)


@pytest.mark.parametrize("v", load("raw"), ids=lambda v: v["name"])
def test_raw_fields(v):
    data = bytes.fromhex(v["hex"])
    f = read_table(data, RAW_HEAD)
    n = f["n"]
    if v.get("decode_only"):
        assert len(data) >= RAW_HEAD_LEN + SAMPLE_LEN * n
    else:
        assert len(data) == RAW_HEAD_LEN + SAMPLE_LEN * n
    samples = [[read_field(data, RAW_HEAD_LEN + SAMPLE_LEN * k + 2 * j, "i16")
                for j in range(6)] for k in range(n)]
    f["samples"] = samples
    assert f == v["fields"]
    assert set(v["symbols"]["flags"]) == names_of(f["flags"], RAW_FLAGS)
    # Kap. 4.4: t_us gehoert zum Sample sample_index + t_off, 0xFF heisst keine Zeit
    if f["t_off"] < n:
        assert v["anchor"] == {"sample_index": f["sample_index"] + f["t_off"], "t_us": f["t_us"]}
    else:
        assert v["anchor"] is None


# ---- Control ----
@pytest.mark.parametrize("v", load("control"), ids=lambda v: v["name"])
def test_control_fields(v):
    data = bytes.fromhex(v["hex"])
    f = v["fields"]
    assert data[0] == f["opcode"]
    assert OPCODES.get(data[0]) == v["symbols"]["opcode"]
    if v["kind"] == "request":
        assert data[1] == f["seq"]
        payload = data[2:]
    elif v["kind"] == "response":
        assert data[1] == f["seq"]
        assert data[2] == f["status"]
        assert STATUS_CODES.get(data[2]) == v["symbols"]["status"]
        payload = data[3:]
    else:
        assert v["kind"] == "event"
        assert data[0] >= 0x80
        assert "seq" not in f and "status" not in f
        if not v.get("decode_only"):
            assert data[1] == 0 and data[2] == 0
        payload = data[3:]
    assert payload.hex() == f["payload_hex"]
    layout = PARAMS.get(data[0]) if payload else None
    if v["kind"] == "response" and (data[0] != 0x22 or data[2] != 0):
        layout = None  # nur die Antwort OK auf IMU_CONFIG traegt benannte Felder (Kap. 4.3)
    params = {}
    for name, off, typ in layout or []:
        params[name] = read_field(payload, off, typ)
    assert params == f["params"]


def test_responses_repeat_opcode_and_seq():
    vecs = {v["name"]: v for v in load("control")}
    for v in vecs.values():
        if "answers" in v:
            a = vecs[v["answers"]]
            assert a["kind"] == "request"
            assert (a["fields"]["opcode"], a["fields"]["seq"]) == (
                v["fields"]["opcode"], v["fields"]["seq"])


def test_ping_echoes_payload():
    vecs = {v["name"]: v for v in load("control")}
    assert vecs["ping_rsp"]["fields"]["payload_hex"] == vecs["ping_req"]["fields"]["payload_hex"]


# ---- Von Hand hergeleitete Pakete (nur aus Protokoll und description) ----
F32_ACC = struct.pack("<f", 0.000488)
F32_GYRO = struct.pack("<f", 0.070)


def b(*groups):
    return b"".join(bytes.fromhex(g) for g in groups)


# Stellen, die die description nicht nennt (set_id, t_us, idx_tail), stehen
# als Dezimalwert aus fields und sind hier von Hand nach Hex umgerechnet.
HAND = {
    "info_416hz_mtu247": b(
        "0002",      # proto 0.2
        "060708",    # fw 6.7.8
        "09",        # hw_rev 9
        "a001",      # 416 = 0x01A0
    ) + F32_ACC + F32_GYRO + b(
        "03000000",  # caps Bit 0 und 1 = 3
        "cdab3412",  # 0x1234ABCD little endian
        "b113",      # 5041 = 0x13B1
        "f700",      # 247 = 0xF7
        "0500",      # boot_count 5
    ),
    "status_idle_usb": b(
        "00",        # IDLE
        "08",        # Bit 3 USB
        "0000",      # set_id 0
        "00000000", "00000000",  # head, tail
        "0000",      # batt_mv 0
        "7f",        # temp 127
        "00",        # error
    ),
    "status_set_replay_battery": b(
        "01",        # SET
        "63",        # Bit 0, 1, 5, 6
        "0201",      # 0x0102
        "70110100",  # 70000 = 0x00011170
        "c0fd0000",  # 64960 = 0x0000FDC0
        "480f",      # 3912 = 0x0F48
        "fb",        # -5 = 256 - 5
        "00",
    ),
    "ping_req": b("01", "01", "deadbeef"),  # opcode, seq, Nutzdaten
    "ping_rsp": b("01", "01", "00", "deadbeef"),  # opcode, seq, Status OK, Echo
    "set_time_req": b("02", "02", "4008106b"),  # 0x6B100840 little endian
    "start_set_req": b(
        "10", "03",  # opcode, seq
        "0100",      # set_id 1
        "e803",      # 1000 = 0x03E8
        "02",        # exercise_id
        "00",        # reserviert
    ),
    "stream_start_live_req": b("20", "0a", "ffffffff"),
    "imu_config_req": b(
        "22", "0f",  # opcode, seq 15
        "a001",      # 416 Hz
        "10",        # 16 g
        "00",        # reserviert
        "d007",      # 2000 = 0x07D0
    ),
    "evt_button_short": b("80", "00", "00", "01"),  # opcode, 0, 0, art 1
    "raw_mtu31_single": b(
        "01", "00",  # type IMU, keine Flags
        "0200",      # set_id 2
        "05000000",  # sample_index 5
        "347a4c00",  # 5012020 = 0x004C7A34
        "00", "01",  # t_off 0, n 1
        "0000",      # reserviert
        "0500", "fbff", "0108", "0f00", "f1ff", "0700",  # 5 -5 2049 15 -15 7
    ),
    "raw_last_empty": b(
        "01", "04",  # IMU, LAST
        "0200",
        "26000000",  # 38
        "00000000",  # t_us 0 (Annahme der description)
        "ff", "00",  # keine Zeit, n 0
        "0000",
    ),
    "raw_max_header": b(
        "01", "0f",  # alle vier Flags
        "ffff", "feffffff", "ffffffff",
        "00", "01", "0000",
        "0080", "ff7f", "ffff", "0000", "0100", "0180",  # -32768 32767 -1 0 1 -32767
    ),
}


def test_set_time_value():
    t = datetime.datetime(2026, 12, 2, 12, 0, 0, tzinfo=datetime.timezone.utc)
    assert int(t.timestamp()) == 1796212800 == 0x6B100840


def test_hand_float_values_match_description():
    assert F32_ACC.hex() == "40daff39"  # 0x39FFDA40, laut description
    assert F32_GYRO.hex() == "295c8f3d"  # 0x3D8F5C29


@pytest.mark.parametrize("name", sorted(HAND))
def test_hand_derived(name):
    allv = {v["name"]: v for f in ("info", "status", "control", "raw") for v in load(f)}
    assert allv[name]["hex"] == HAND[name].hex()


# ---- Kap. 7: Samples pro Paket ----
def per_packet(mtu):
    payload = mtu - 3  # 3 Byte ATT-Kopf
    return max(0, (payload - 16) // 12)


@pytest.mark.parametrize("mtu,n", [(247, 19), (185, 13), (104, 7), (31, 1), (30, 0)])
def test_samples_per_packet(mtu, n):
    assert per_packet(mtu) == n


def test_raw_vectors_not_above_19_samples():
    for v in load("raw"):
        assert v["fields"]["n"] <= 19
        assert v["fields"]["n"] <= per_packet(247)


# ---- Kap. 2: GATT ----
def test_gatt_uuids():
    d = json.loads((VDIR / "gatt.json").read_text(encoding="utf-8"))
    names = ["service", "info", "control", "status", "raw", "rep"]
    assert [u["name"] for u in d["uuids"]] == names
    for i, u in enumerate(d["uuids"], start=1):
        assert u["uuid"] == "12f8%04x-742b-44aa-a26b-55083f6dbac5" % i
        plain = bytes.fromhex(u["uuid"].replace("-", ""))
        assert len(plain) == 16
        assert u["bytes_le_hex"] == plain[::-1].hex()
    assert {u["name"]: u["uuid16"] for u in d["standard_uuids"]} == {
        "battery_service": "180f", "battery_level": "2a19", "device_information": "180a"}
