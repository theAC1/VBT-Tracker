"""Kodieren und Dekodieren gegen die Testvektoren. Alle Daten sind SYNTHETISCH."""
import json
import pathlib
import re

import pytest

import make_vectors
import vbtproto as p

VECTOR_DIR = pathlib.Path(__file__).resolve().parents[1] / "testvectors"
FILES = ("info.json", "status.json", "control.json", "raw.json")


def load(name):
    return json.loads((VECTOR_DIR / name).read_text(encoding="utf-8"))


VECTORS = [v for name in FILES for v in load(name)["vectors"]]
INVALID = load("invalid.json")["vectors"]
BY_NAME = {v["name"]: v for v in VECTORS}


def of_kind(kind):
    return [v for v in VECTORS if v["kind"] == kind]


def ids(vectors):
    return [v["name"] for v in vectors]


def test_files_are_current():
    """Die Dateien stammen aus dem Generator und sind nicht von Hand geaendert."""
    for name, text in make_vectors.build().items():
        assert (VECTOR_DIR / name).read_text(encoding="utf-8") == text, name


def test_names_unique_and_kinds_known():
    names = [v["name"] for v in VECTORS + INVALID]
    assert len(names) == len(set(names))
    assert all(v["kind"] in p.KINDS for v in VECTORS + INVALID)
    assert all(v["hex"] == v["hex"].lower() for v in VECTORS + INVALID)


@pytest.mark.parametrize("v", VECTORS, ids=ids(VECTORS))
def test_decode(v):
    obj = p.decode(v["kind"], bytes.fromhex(v["hex"]))
    assert p.to_fields(obj) == v["fields"]
    assert p.symbols(obj) == v["symbols"]
    if v["kind"] == "raw":
        a = obj.time_anchor()
        assert v["anchor"] == ({"sample_index": a[0], "t_us": a[1]} if a else None)


@pytest.mark.parametrize("v", [v for v in VECTORS if not v.get("decode_only")],
                         ids=ids([v for v in VECTORS if not v.get("decode_only")]))
def test_encode(v):
    assert p.from_fields(v["kind"], v["fields"]).encode().hex() == v["hex"]


@pytest.mark.parametrize("v", [v for v in VECTORS if v["fields"].get("params") and not v.get("decode_only")],
                         ids=ids([v for v in VECTORS if v["fields"].get("params") and not v.get("decode_only")]))
def test_encode_from_named_params(v):
    f = v["fields"]
    if v["kind"] == "request":
        obj = p.make_request(f["opcode"], f["seq"], **f["params"])
    elif v["kind"] == "response":
        obj = p.make_response(f["opcode"], f["seq"], f["status"], **f["params"])
    else:
        obj = p.make_event(f["opcode"], **f["params"])
    assert obj.encode().hex() == v["hex"]


@pytest.mark.parametrize("v", INVALID, ids=ids(INVALID))
def test_invalid_is_rejected(v):
    with pytest.raises(p.ProtocolError) as e:
        p.to_fields(p.decode(v["kind"], bytes.fromhex(v["hex"])))
    assert e.value.code == v["error"]


def test_encoder_rejects_out_of_range():
    with pytest.raises(p.ProtocolError):
        p.RawPacket(0, 1, 0, 0, 0, ((32768, 0, 0, 0, 0, 0),)).encode()
    with pytest.raises(p.ProtocolError):
        p.RawPacket(0, 1, 0, 0, 1, ((0, 0, 0, 0, 0, 0),)).encode()         # t_off zeigt hinter das Paket
    with pytest.raises(p.ProtocolError):
        p.make_request(p.OP_START_SET, 1, set_id=65536, last_dag=0, exercise_id=0)
    with pytest.raises(p.ProtocolError):
        p.make_request(p.OP_START_SET, 1, set_id=1)                        # Felder fehlen
    with pytest.raises(p.ProtocolError):
        p.make_event(0x10, art=1).encode()                                 # kein Ereignis-Opcode
    with pytest.raises(p.ProtocolError):
        p.make_response(p.OP_IMU_CONFIG, 1, p.RSP_BUSY, odr_hz=416, acc_range_g=16, gyro_range_dps=2000)
    with pytest.raises(p.ProtocolError):
        p.Info(0, 2, 0, 0, 0, 0, 416, 1e40, 0.07, 0, 0, 0, 0, 0).encode()  # passt nicht in float32


# ---------- Abdeckung, wie sie der Auftrag fuer AP1 verlangt ----------
def test_every_command_has_request_and_response():
    for opcode, name in p.OPCODE_NAMES.items():
        if opcode >= p.EVENT_OPCODE_MIN:
            continue
        assert any(v["fields"]["opcode"] == opcode for v in of_kind("request")), name
        assert any(v["fields"]["opcode"] == opcode for v in of_kind("response")), name


def test_responses_match_their_requests():
    for v in of_kind("response"):
        if "answers" in v:
            req = BY_NAME[v["answers"]]
            assert req["kind"] == "request"
            assert (req["fields"]["opcode"], req["fields"]["seq"]) == (v["fields"]["opcode"], v["fields"]["seq"])


def test_every_status_code_state_and_flag_occurs():
    assert {v["fields"]["status"] for v in of_kind("response")} >= set(p.RSP_NAMES)
    assert {v["fields"]["state"] for v in of_kind("status")} >= set(p.STATE_NAMES)
    assert {n for v in of_kind("status") for n in v["symbols"]["flags"]} == set(p.STATUS_FLAG_NAMES.values())
    assert {n for v in of_kind("info") for n in v["symbols"]["caps"]} == set(p.CAP_NAMES.values())
    assert {v["fields"]["params"].get("art") for v in of_kind("event")} >= {p.BUTTON_SHORT, p.BUTTON_LONG}


def test_raw_coverage():
    raw = of_kind("raw")
    values = [x for v in raw for s in v["fields"]["samples"] for x in s]
    assert {13, 19} <= {v["fields"]["n"] for v in raw}
    assert {"REPLAY", "GAP", "LAST", "SAT"} == {n for v in raw for n in v["symbols"]["flags"]}
    assert any(v["fields"]["t_off"] == p.T_OFF_NONE for v in raw)
    assert min(values) == -32768 and max(values) == 32767
    assert any(-32700 < x < 0 for x in values)


@pytest.mark.parametrize("v", of_kind("raw"), ids=ids(of_kind("raw")))
def test_raw_consistency(v):
    f = v["fields"]
    assert f["n"] == len(f["samples"])
    assert bool(f["flags"] & p.RAW_SAT) == p.is_saturated(f["samples"])
    assert f["n"] <= p.samples_per_packet(247)
    if not v.get("decode_only"):
        assert len(v["hex"]) // 2 == p.RAW_HEADER_SIZE + f["n"] * p.SAMPLE_SIZE


# ---------- Herleitbarkeit: die Regeln aus tools/make_vectors.py, hier noch einmal ausgeschrieben ----------
FREE_SAMPLES = {"raw_sat_gyro", "raw_sat_threshold", "raw_below_threshold", "raw_int16_extremes", "raw_max_header"}
T0 = {"raw_wrap_before": 4_294_930_000, "raw_wrap_after": 4_294_930_000}


@pytest.mark.parametrize("v", of_kind("raw"), ids=ids(of_kind("raw")))
def test_raw_follows_generation_rules(v):
    f = v["fields"]
    if v["name"] not in FREE_SAMPLES:
        for k, s in enumerate(f["samples"]):
            i = f["sample_index"] + k
            assert s == [i, -i, 2049, 3 * i, -3 * i, 7]
    if v["anchor"] and v["name"] != "raw_max_header":
        i = v["anchor"]["sample_index"]
        assert v["anchor"]["t_us"] == (T0.get(v["name"], 5_000_000) + i * 2404) % 2**32
    if f["flags"] & p.RAW_REPLAY and v["anchor"] and v["name"] != "raw_max_header":
        assert v["anchor"]["sample_index"] % 8 == 7            # Zeitanker im Puffer
        assert f["n"] - 1 - f["t_off"] < 8                     # und zwar der letzte im Paket
    if f["t_off"] == p.T_OFF_NONE and not v.get("decode_only"):
        assert f["t_us"] == 0                                  # F7
        assert all((f["sample_index"] + k) % 8 != 7 for k in range(f["n"]))


@pytest.mark.parametrize("v", of_kind("status"), ids=ids(of_kind("status")))
def test_status_buffer_is_consistent(v):
    """F11: head und tail inklusiv, Bit 5 genau dann, wenn alte Samples ueberschrieben sind."""
    f = v["fields"]
    assert f["idx_head"] >= f["idx_tail"]
    assert bool(f["flags"] & p.ST_BUFFER_OVERWRITTEN) == (f["idx_tail"] > 0)
    if f["idx_tail"] > 0:
        assert f["idx_head"] - f["idx_tail"] + 1 == 5041       # Kapazitaet aus Kap. 6


def test_arithmetic_in_descriptions():
    """Jede Rechnung der Form "a + b * c = d" und "1000 = 0x03E8" in den Beschreibungen stimmt."""
    sums = hexes = 0
    for v in VECTORS + INVALID:
        for expr, result in re.findall(r"((?:\d+ [-+*] )+\d+) = (\d+)", v["description"]):
            assert eval(expr) == int(result), (v["name"], expr)        # nur Ziffern und + - *
            sums += 1
        for dec, hx in re.findall(r"\b(\d+) = 0x([0-9A-Fa-f]+)", v["description"]):
            assert int(dec) == int(hx, 16), (v["name"], dec, hx)
            hexes += 1
    assert sums >= 15 and hexes >= 3                               # der Test greift wirklich


def test_gatt_file():
    gatt = load("gatt.json")
    expect = {"service": p.UUID_SERVICE, "info": p.UUID_INFO, "control": p.UUID_CONTROL,
              "status": p.UUID_STATUS, "raw": p.UUID_RAW, "rep": p.UUID_REP}
    assert {u["name"]: u["uuid"] for u in gatt["uuids"]} == expect
    for u in gatt["uuids"]:
        assert bytes.fromhex(u["bytes_le_hex"])[::-1].hex() == u["uuid"].replace("-", "")


def test_command_line_accepts_separators(capsys):
    assert p.parse_hex("01-00:de AD,0xbe") == bytes.fromhex("0100deadbe")
    assert p.main(["status", BY_NAME["status_idle_usb"]["hex"]]) == 0
    assert json.loads(capsys.readouterr().out)["symbols"]["state"] == "IDLE"
    assert p.main(["raw", "0100"]) == 1
