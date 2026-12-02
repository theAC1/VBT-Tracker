"""Paketbau der Firmware (vbt_packet) gegen die Testvektoren aus AP1.

Der C++-Code, der auf dem Board die Pakete baut, laeuft hier auf dem Rechner
und muss Byte fuer Byte liefern, was in protocol/testvectors steht.
Alle Daten sind SYNTHETISCH.
"""
import json
import pathlib

import pytest

import vbtproto as p

VECTOR_DIR = pathlib.Path(__file__).resolve().parents[3] / "protocol" / "testvectors"


def load(name):
    return json.loads((VECTOR_DIR / name).read_text(encoding="utf-8"))


def vectors(name, kind):
    return [v for v in load(name)["vectors"] if v["kind"] == kind]


def encodable(vs):
    return [v for v in vs if not v.get("decode_only")]


def ids(vs):
    return [v["name"] for v in vs]


INFO = encodable(vectors("info.json", "info"))
STATUS = encodable(vectors("status.json", "status"))
RAW = encodable(vectors("raw.json", "raw"))
REQUESTS = vectors("control.json", "request")
RESPONSES = encodable(vectors("control.json", "response"))
INVALID_REQUESTS = vectors("invalid.json", "request")


def test_vectors_found():
    """Schuetzt davor, dass ein Test wegen leerer Liste nichts prueft."""
    assert len(INFO) >= 3 and len(STATUS) >= 5 and len(RAW) >= 15
    assert len(REQUESTS) >= 20 and len(RESPONSES) >= 20 and len(INVALID_REQUESTS) >= 4


@pytest.mark.parametrize("v", INFO, ids=ids(INFO))
def test_info(sensor, v):
    f = v["fields"]
    out = sensor.cmd(
        "info {proto_major} {proto_minor} {fw_major} {fw_minor} {fw_patch} {hw_rev} {odr_hz} "
        "{acc_g_per_lsb!r} {gyro_dps_per_lsb!r} {caps} {device_id} {buf_samples} {att_mtu} {boot_count}".format(**f))
    assert out == v["hex"]


@pytest.mark.parametrize("v", STATUS, ids=ids(STATUS))
def test_status(sensor, v):
    f = v["fields"]
    out = sensor.cmd("status {state} {flags} {set_id} {idx_head} {idx_tail} {batt_mv} {temp_c} {error}".format(**f))
    assert out == v["hex"]


@pytest.mark.parametrize("v", RESPONSES, ids=ids(RESPONSES))
def test_response(sensor, v):
    f = v["fields"]
    out = sensor.cmd(f"rsp {f['opcode']} {f['seq']} {f['status']} {f['payload_hex'] or '-'} 244")
    assert out == v["hex"]


def test_response_must_fit(sensor):
    """Passt die Antwort nicht in die Notification, baut die Firmware keine halbe."""
    assert sensor.cmd("rsp 1 2 0 deadbeef 7") == "010200deadbeef"
    assert sensor.cmd("rsp 1 2 0 deadbeef 6") == "-"
    assert sensor.cmd("rsp 1 2 0 - 3") == "010200"
    assert sensor.cmd("rsp 1 2 0 - 2") == "-"


@pytest.mark.parametrize("v", RAW, ids=ids(RAW))
def test_raw(sensor, v):
    f = v["fields"]
    values = " ".join(str(x) for s in f["samples"] for x in s)
    out = sensor.cmd(f"rawpkt {f['flags']} {f['set_id']} {f['sample_index']} {f['t_us']} {f['t_off']} {f['n']} {values}")
    assert out == v["hex"]


PARAM_ORDER = ("unix_s", "set_id", "last_dag", "exercise_id", "ab_index", "odr_hz", "acc_range_g", "gyro_range_dps")


@pytest.mark.parametrize("v", REQUESTS, ids=ids(REQUESTS))
def test_parse_request(sensor, v):
    """Auch die Vektoren mit reservierten oder zusaetzlichen Bytes (decode_only) muessen lesbar sein."""
    f = v["fields"]
    out = sensor.cmd(f"parse {v['hex']}").split()
    assert out[0] == "ok"
    opcode, seq, payload_len = int(out[1]), int(out[2]), int(out[3])
    assert (opcode, seq, payload_len) == (f["opcode"], f["seq"], len(f["payload_hex"]) // 2)
    got = dict(zip(PARAM_ORDER, map(int, out[4:])))
    for key, value in f["params"].items():
        if key in got:
            assert got[key] == value, key


@pytest.mark.parametrize("v", INVALID_REQUESTS, ids=ids(INVALID_REQUESTS))
def test_parse_invalid_request(sensor, v):
    out = sensor.cmd(f"parse {v['hex'] or '-'}").split()
    assert out[0] == {"too_short": "short", "bad_params": "bad"}[v["error"]]


@pytest.mark.parametrize("mtu", list(range(20, 60)) + [103, 104, 115, 116, 185, 247, 248, 512])
def test_samples_per_packet(sensor, mtu):
    """Kap. 4.4: (MTU - 3 - 16) / 12 abgerundet. Ueber MTU 247 geht die Firmware nicht hinaus (Kap. 3)."""
    assert int(sensor.cmd(f"spp {mtu}")) == p.samples_per_packet(min(mtu, 247))


def test_samples_per_packet_known_values(sensor):
    assert [int(sensor.cmd(f"spp {m}")) for m in (23, 30, 31, 104, 185, 247)] == [0, 0, 1, 7, 13, 19]


@pytest.mark.parametrize("value", [0, 1, 32699, 32700, 32764, 32767, -32699, -32700, -32764, -32768])
@pytest.mark.parametrize("axis", range(6))
def test_saturation_rule(sensor, axis, value):
    """F9: Anschlag ab Betrag 32700 auf einer der sechs Achsen, gleich wie im Referenz-Codec."""
    sample = [5, -5, 2049, 15, -15, 7]
    sample[axis] = value
    assert sensor.cmd("sat " + " ".join(map(str, sample))) == ("1" if p.is_saturated([sample]) else "0")


def test_uuids(sensor):
    """Die UUIDs der Firmware sind die aus Kap. 2, in der Byte-Reihenfolge des Bluefruit-Stacks."""
    gatt = {u["name"]: u["bytes_le_hex"] for u in load("gatt.json")["uuids"]}
    for name in ("service", "info", "control", "status", "raw"):
        assert sensor.cmd(f"uuid {name}") == gatt[name], name
