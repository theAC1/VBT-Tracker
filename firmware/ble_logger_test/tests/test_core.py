"""Anwendungsschicht der Firmware (vbt_core): Zustaende, Kommandos, Ringpuffer, Raw-Pakete.

Die Logik laeuft als Prozess auf dem Rechner (vbt_host). Eine gedachte HAL liefert
Samples, die Tests spielen die App. Was der Sensor sendet, liest der Referenz-Codec
aus AP1. Alle Daten sind SYNTHETISCH, nichts davon lief auf einem Board.
"""
import json
import pathlib

import pytest

import vbtproto as p
from simhost import PERIOD_US, collect, rule_sample

VECTOR_DIR = pathlib.Path(__file__).resolve().parents[3] / "protocol" / "testvectors"
CONTROL = {v["name"]: v for v in json.loads((VECTOR_DIR / "control.json").read_text(encoding="utf-8"))["vectors"]}
BUF = 4096                      # VBT_BUF_SAMPLES
LIVE = 0xFFFFFFFF
START = bytes.fromhex("0100e8030200")       # set_id 1, last_dag 1000, exercise_id 2, reserviert


def fields(obj):
    return p.to_fields(obj)


def check_values(sensor, samples: dict):
    """Jedes Sample traegt die Werte, die die gedachte HAL fuer seinen Zaehlerstand erzeugt hat."""
    for idx, values in samples.items():
        assert values == rule_sample(sensor.seq0 + idx), idx


def time_of(sensor, idx, base=0):
    """Zeit des Samples idx: Die gedachte HAL liefert Zaehlerstand i zur Zeit base + (i + 1) * Periode."""
    return base + (sensor.seq0 + idx + 1) * PERIOD_US


# ---------- Grundzustand ----------

def test_idle_after_start(sensor):
    sensor.begin()
    assert fields(sensor.status()) == {"state": p.STATE_IDLE, "flags": 0, "set_id": 0, "idx_head": 0,
                                       "idx_tail": 0, "batt_mv": 0, "temp_c": 127, "error": 0}
    info = fields(sensor.info())
    assert (info["proto_major"], info["proto_minor"]) == (0, 2)
    assert (info["fw_major"], info["fw_minor"], info["fw_patch"], info["hw_rev"]) == (0, 1, 0, 0)
    assert info["odr_hz"] == 416                    # Nennrate, auch wenn der Sensor mit 428 Hz laeuft
    assert info["caps"] == 0x03                     # Raw-Stream und Replay, sonst nichts
    assert info["device_id"] == 0x1234ABCD
    assert info["buf_samples"] == BUF
    assert info["att_mtu"] == 23
    assert info["boot_count"] == 7
    assert not sensor.imu_wanted()
    assert sensor.raw() is None


def test_status_idle_usb_matches_vector(sensor):
    sensor.begin()
    sensor.cmd("usb 1")
    status = json.loads((VECTOR_DIR / "status.json").read_text(encoding="utf-8"))["vectors"]
    vector = next(v for v in status if v["name"] == "status_idle_usb")
    assert sensor.cmd("get_status") == vector["hex"]


def test_info_reports_negotiated_mtu(sensor):
    sensor.begin()
    sensor.connect(185)
    assert sensor.info().att_mtu == 185
    sensor.mtu(104)
    assert sensor.info().att_mtu == 104
    sensor.mtu(517)                                 # Kap. 3: der Sensor akzeptiert bis 247
    assert sensor.info().att_mtu == 247
    sensor.disconnect()
    assert sensor.info().att_mtu == 23


# ---------- Kommandos in jedem Zustand ----------

def enter(sensor, state):
    sensor.begin()
    if state == "IDLE":
        sensor.connect(247)
    elif state == "SETTLING":
        sensor.connect(247)
        sensor.ok(p.OP_START_SET, payload=START)
        sensor.imu_start()
    elif state in ("SET", "PAUSE"):
        sensor.start_set(stream=False)
        if state == "PAUSE":
            sensor.gen(5)
            sensor.ok(p.OP_STOP_SET)
    elif state == "ERROR":
        sensor.connect(247)
        sensor.cmd("error 1")


STATES = ("IDLE", "SETTLING", "SET", "PAUSE", "ERROR")
REPORTED = {"IDLE": p.STATE_IDLE, "SETTLING": p.STATE_IDLE, "SET": p.STATE_SET, "PAUSE": p.STATE_PAUSE,
            "ERROR": p.STATE_ERROR}
ALWAYS_OK = {"IDLE": 0, "SETTLING": 0, "SET": 0, "PAUSE": 0, "ERROR": 0}
NOT_SUPPORTED = {s: p.RSP_NOT_SUPPORTED for s in STATES}
UNKNOWN = {s: p.RSP_UNKNOWN_OPCODE for s in STATES}
# (Name, Opcode, Nutzdaten, erwarteter Status je Zustand)
COMMANDS = [
    ("PING", p.OP_PING, b"\xde\xad", ALWAYS_OK),
    ("SET_TIME", p.OP_SET_TIME, bytes.fromhex("4008106b"), ALWAYS_OK),
    ("START_SET", p.OP_START_SET, START, {"IDLE": 0, "SETTLING": 3, "SET": 3, "PAUSE": 0, "ERROR": 7}),
    ("STOP_SET", p.OP_STOP_SET, b"", {"IDLE": 3, "SETTLING": 0, "SET": 0, "PAUSE": 3, "ERROR": 3}),
    ("END_SESSION", p.OP_END_SESSION, b"", {"IDLE": 0, "SETTLING": 0, "SET": 3, "PAUSE": 0, "ERROR": 0}),
    ("STREAM_START", p.OP_STREAM_START, bytes.fromhex("ffffffff"), ALWAYS_OK),
    ("STREAM_STOP", p.OP_STREAM_STOP, b"", ALWAYS_OK),
    ("IDENTIFY", p.OP_IDENTIFY, b"", ALWAYS_OK),
    ("REBOOT", p.OP_REBOOT, b"", ALWAYS_OK),
    ("SET_LOAD", p.OP_SET_LOAD, bytes.fromhex("dc05"), NOT_SUPPORTED),
    ("IMU_CONFIG", p.OP_IMU_CONFIG, bytes.fromhex("a0011000d007"), NOT_SUPPORTED),
    ("CAL_WRITE", p.OP_CAL_WRITE, b"", NOT_SUPPORTED),
    ("CAL_READ", p.OP_CAL_READ, b"", NOT_SUPPORTED),
    ("ENTER_DFU", p.OP_ENTER_DFU, b"", NOT_SUPPORTED),
    ("REP_REPLAY", p.OP_REP_REPLAY, bytes.fromhex("0300"), NOT_SUPPORTED),
    ("unbekannt 0x00", 0x00, b"", UNKNOWN),
    ("unbekannt 0x03", 0x03, b"\x01", UNKNOWN),
    ("unbekannt 0x7f", 0x7F, b"", UNKNOWN),
]
# Zustand, den Status nach einem angenommenen Kommando meldet, wenn er sich aendert
NEXT = {("START_SET", "PAUSE"): p.STATE_SET, ("STOP_SET", "SET"): p.STATE_PAUSE,
        ("END_SESSION", "PAUSE"): p.STATE_IDLE}
ACTIONS = {"IDENTIFY": 1, "REBOOT": 2}


@pytest.mark.parametrize("state", STATES)
@pytest.mark.parametrize("name,opcode,payload,expected", COMMANDS, ids=[c[0] for c in COMMANDS])
def test_command_in_state(sensor, state, name, opcode, payload, expected):
    enter(sensor, state)
    rsp = sensor.req(opcode, seq=0x42, payload=payload)
    assert rsp.status == expected[state]
    assert rsp.payload == (payload if name == "PING" else b"")       # F2: sonst keine Nutzdaten
    assert sensor.last_actions == ACTIONS.get(name, 0)
    assert sensor.status().state == NEXT.get((name, state), REPORTED[state])


def test_imu_runs_from_first_start_until_idle(sensor):
    """Kap. 5.1: Die IMU laeuft vom ersten START_SET bis zurueck nach IDLE durch, auch in PAUSE."""
    sensor.begin()
    assert not sensor.imu_wanted()
    sensor.start_set(stream=False)
    assert sensor.imu_wanted()
    sensor.ok(p.OP_STOP_SET)
    assert sensor.imu_wanted()
    sensor.ok(p.OP_START_SET, payload=START)
    assert sensor.imu_wanted()
    sensor.ok(p.OP_STOP_SET)
    sensor.ok(p.OP_END_SESSION)
    assert not sensor.imu_wanted()


def test_stop_while_settling_cancels_start(sensor):
    """V7: STOP_SET vor Index 0 bricht den Start ab, die IMU wird nicht mehr gebraucht."""
    enter(sensor, "SETTLING")
    assert sensor.imu_wanted()
    sensor.ok(p.OP_STOP_SET)
    assert not sensor.imu_wanted()
    assert sensor.gen(200) == (0, 0, 0)             # nichts wird gespeichert
    assert sensor.status().state == p.STATE_IDLE


# Vorbedingung je Antwort-Vektor: Zustand und MTU, in denen die Anfrage gestellt wird
ANSWER_SETUP = {
    "start_set_in_set_rsp": ("SET", 247),
    "stop_set_rsp": ("SET", 247),
    "end_session_rsp": ("PAUSE", 247),
    "stream_start_small_mtu_rsp": ("IDLE", 23),
}
# Die Test-Firmware setzt IMU_CONFIG nicht um (W4) und antwortet mit Status 5 statt mit den Werten.
ANSWER_EXCEPTIONS = {"imu_config_rsp": "220f05"}
ANSWERS = [v for v in CONTROL.values() if v["kind"] == "response" and v.get("answers")]


@pytest.mark.parametrize("v", ANSWERS, ids=[v["name"] for v in ANSWERS])
def test_answers_from_vectors(sensor, v):
    """Auf die Anfrage aus den Vektoren antwortet die Firmware mit genau den Bytes der Antwort."""
    state, mtu = ANSWER_SETUP.get(v["name"], ("IDLE", 247))
    enter(sensor, state)
    sensor.mtu(mtu)
    rsp, _ = sensor.req_raw(bytes.fromhex(CONTROL[v["answers"]]["hex"]))
    assert rsp.hex() == ANSWER_EXCEPTIONS.get(v["name"], v["hex"])


def test_answers_cover_all_vectors():
    assert len(ANSWERS) >= 20


def test_error_answers_from_vectors(sensor):
    enter(sensor, "ERROR")
    rsp, _ = sensor.req_raw(bytes.fromhex("1006") + START)
    assert rsp.hex() == CONTROL["start_set_hardware_error_rsp"]["hex"]
    enter(sensor, "IDLE")
    rsp, _ = sensor.req_raw(bytes.fromhex("10050100e80302"))        # start_set_short_req aus invalid.json
    assert rsp.hex() == CONTROL["start_set_invalid_param_rsp"]["hex"]
    rsp, _ = sensor.req_raw(bytes.fromhex("200c0000"))              # STREAM_START mit 2 statt 4 Byte
    assert rsp.hex() == "200c02"


def test_requests_without_answer(sensor):
    enter(sensor, "IDLE")
    assert sensor.req_raw(b"") == (None, 0)
    assert sensor.req_raw(b"\x10") == (None, 0)                     # ohne seq keine Antwort moeglich
    assert sensor.req_raw(b"\x80\x05") == (None, 0)                 # F3: saehe wie ein Ereignis aus
    assert sensor.req_raw(b"\xff\x05\x01") == (None, 0)
    assert sensor.status().state == p.STATE_IDLE


def test_ping_echo_must_fit(sensor):
    """F5: Bei MTU 23 passen 17 Byte Echo. Mehr ergibt Status 2 ohne Nutzdaten."""
    sensor.begin()
    sensor.connect(23)
    assert sensor.req(p.OP_PING, payload=bytes(range(17))).payload == bytes(range(17))
    rsp = sensor.req(p.OP_PING, payload=bytes(range(18)))
    assert (rsp.status, rsp.payload) == (p.RSP_INVALID_PARAM, b"")
    sensor.mtu(247)
    assert sensor.req(p.OP_PING, payload=bytes(range(200))).payload == bytes(range(200))


def test_set_time_sets_flag(sensor):
    enter(sensor, "IDLE")
    assert not sensor.status().flags & p.ST_TIME_SET
    sensor.ok(p.OP_SET_TIME, payload=bytes.fromhex("4008106b"))
    assert sensor.status().flags & p.ST_TIME_SET


# ---------- Satz und Stream ----------

def test_settle_then_first_packet(sensor):
    sensor.begin()
    sensor.connect(247)
    sensor.ok(p.OP_STREAM_START, ab_index=LIVE)
    sensor.ok(p.OP_START_SET, payload=START)
    assert sensor.status().state == p.STATE_IDLE    # V7: bis Index 0 laeuft
    sensor.imu_start()
    assert sensor.gen(85) == (0, 0, 0)              # 85 * 2336 us = 198,6 ms: alles verworfen
    assert sensor.status().state == p.STATE_IDLE
    assert sensor.gen(1) == (1, 0, 0)               # das erste Sample nach 200 ms ist Index 0
    sensor.seq0 = 85
    st = sensor.status()
    assert (st.state, st.set_id, st.idx_head, st.idx_tail) == (p.STATE_SET, 1, 0, 0)
    assert st.flags & p.ST_STREAM_ACTIVE
    assert sensor.raw() is None                     # live wird ein Paket erst gesendet, wenn es voll ist
    sensor.gen(17)
    assert sensor.raw() is None
    sensor.gen(1)
    pk = sensor.raw()
    assert (pk.flags, pk.set_id, pk.sample_index, len(pk.samples), pk.t_off) == (0, 1, 0, 19, 18)
    assert pk.t_us == time_of(sensor, 18)           # V10: Zeit des letzten Samples
    check_values(sensor, collect([pk]))
    assert sensor.raw() is None


def test_stop_set_sends_partial_packet_with_last(sensor):
    sensor.begin()
    sensor.start_set(set_id=7)
    sensor.gen(18 + 5)
    assert len(sensor.drain()) == 1
    sensor.ok(p.OP_STOP_SET)
    pk = sensor.raw()
    assert (pk.flags, pk.set_id, pk.sample_index, len(pk.samples), pk.t_off) == (p.RAW_LAST, 7, 19, 5, 4)
    assert pk.t_us == time_of(sensor, 23)
    assert sensor.raw() is None
    st = sensor.status()
    assert (st.state, st.idx_head) == (p.STATE_PAUSE, 23)
    assert sensor.gen(50) == (0, 0, 0)              # in PAUSE laeuft die IMU, gespeichert wird nichts


def test_stop_set_sends_empty_last_when_all_sent(sensor):
    """F8: leeres Paket mit LAST, sample_index = Anzahl Samples, keine Zeit (F7)."""
    sensor.begin()
    sensor.start_set(set_id=2)
    sensor.gen(18 + 19)
    assert len(sensor.drain()) == 2
    sensor.ok(p.OP_STOP_SET)
    assert sensor.raw_bytes().hex() == CONTROL_EMPTY_LAST
    assert sensor.raw() is None


CONTROL_EMPTY_LAST = "010402002600000000000000ff000000"   # Vektor raw_last_empty: Satz 2, 38 Samples


def test_empty_last_matches_vector():
    raw = json.loads((VECTOR_DIR / "raw.json").read_text(encoding="utf-8"))["vectors"]
    assert next(v for v in raw if v["name"] == "raw_last_empty")["hex"] == CONTROL_EMPTY_LAST


def test_no_stream_no_packets_then_replay_whole_set(sensor):
    sensor.begin()
    sensor.start_set(stream=False)
    sensor.gen(40)
    assert sensor.raw() is None
    sensor.ok(p.OP_STOP_SET)
    assert sensor.raw() is None                     # LAST gibt es nur in einem laufenden Stream
    sensor.ok(p.OP_STREAM_START, ab_index=0)
    assert sensor.status().flags & p.ST_REPLAY_RUNNING
    pks = sensor.drain()
    assert [(pk.sample_index, len(pk.samples), pk.flags) for pk in pks] == [
        (0, 19, p.RAW_REPLAY), (19, 19, p.RAW_REPLAY), (38, 3, p.RAW_REPLAY | p.RAW_LAST)]
    check_values(sensor, collect(pks))
    assert not sensor.status().flags & p.ST_REPLAY_RUNNING
    assert sensor.raw() is None


def test_resume_after_disconnect_without_duplicates(sensor):
    """Kap. 6: Der Satz laeuft ueber den Abbruch weiter, die App holt ab dem naechsten erwarteten Index nach."""
    sensor.begin()
    sensor.start_set()
    sensor.gen(18 + 19 * 3)
    before = sensor.drain()
    assert len(before) == 4                         # Index 0 bis 75 sind bei der App
    sensor.gen(10)                                  # 76 bis 85 warten auf ein volles Paket
    sensor.disconnect()
    st = sensor.status()
    assert st.state == p.STATE_SET and not st.flags & p.ST_STREAM_ACTIVE
    sensor.gen(100)                                 # 86 bis 185 ohne Verbindung
    assert sensor.raw() is None                     # V4: der Stream endete mit der Verbindung

    sensor.connect(247)
    assert sensor.raw() is None                     # erst STREAM_START setzt neu auf
    sensor.ok(p.OP_STREAM_START, ab_index=76)       # W2: letzter empfangener Index + 1
    assert sensor.status().flags & p.ST_REPLAY_RUNNING
    replay = sensor.drain()
    assert all(pk.flags == p.RAW_REPLAY for pk in replay)
    assert [pk.sample_index for pk in replay] == [76, 95, 114, 133, 152, 171]
    assert len(replay[-1].samples) == 15            # V3: die Nachlieferung endet an ihrer Grenze (185)
    assert not sensor.status().flags & p.ST_REPLAY_RUNNING

    sensor.gen(19)
    live = sensor.drain()
    assert [(pk.sample_index, pk.flags, len(pk.samples)) for pk in live] == [(186, 0, 19)]

    got = collect(before + replay + live)
    assert sorted(got) == list(range(205))
    check_values(sensor, got)
    for pk in before + replay + live:
        assert pk.t_us == time_of(sensor, pk.sample_index + len(pk.samples) - 1)


def test_resume_in_pause_ends_with_last(sensor):
    sensor.begin()
    sensor.start_set()
    sensor.gen(18)
    assert len(sensor.drain()) == 1
    sensor.disconnect()
    sensor.gen(30)                                  # 19 bis 48
    sensor.connect(247)
    sensor.ok(p.OP_STOP_SET)                        # ohne Stream kein LAST
    assert sensor.raw() is None
    sensor.ok(p.OP_STREAM_START, ab_index=19)
    pks = sensor.drain()
    assert [(pk.sample_index, len(pk.samples), pk.flags) for pk in pks] == [
        (19, 19, p.RAW_REPLAY), (38, 11, p.RAW_REPLAY | p.RAW_LAST)]


def test_stream_start_at_end_of_finished_set_repeats_last(sensor):
    """Hat die App schon alle Samples, erfaehrt sie mit einem leeren LAST-Paket, dass der Satz zu Ende ist."""
    sensor.begin()
    sensor.start_set()
    sensor.gen(18)
    sensor.drain()
    sensor.ok(p.OP_STOP_SET)
    assert sensor.raw().flags == p.RAW_LAST
    assert sensor.raw() is None
    sensor.ok(p.OP_STREAM_START, ab_index=19)
    pk = sensor.raw()
    assert (pk.flags, pk.sample_index, len(pk.samples), pk.t_off) == (p.RAW_LAST, 19, 0, 0xFF)
    assert sensor.raw() is None
    sensor.ok(p.OP_STREAM_START, ab_index=LIVE)     # nur live: in PAUSE kommt nichts
    assert sensor.raw() is None


def test_stream_start_behind_end_of_finished_set_still_sends_last(sensor):
    """V13: Auch mit einem Index hinter dem letzten Sample erfaehrt die App das Satzende."""
    sensor.begin()
    sensor.start_set(stream=False)
    sensor.gen(18)                                  # Index 0 bis 18
    sensor.ok(p.OP_STOP_SET)
    sensor.ok(p.OP_STREAM_START, ab_index=500)
    pk = sensor.raw()
    assert (pk.flags, pk.sample_index, len(pk.samples), pk.t_off) == (p.RAW_LAST, 19, 0, 0xFF)
    assert sensor.raw() is None


def test_start_set_waits_until_stopped_set_is_delivered(sensor):
    """V19: Solange der Rest des gestoppten Satzes zur App unterwegs ist, antwortet START_SET mit 4."""
    sensor.begin()
    sensor.start_set(set_id=1)
    sensor.gen(30)                                  # Index 0 bis 30
    assert len(sensor.drain(1)) == 1                # 19 gesendet, 12 warten
    sensor.ok(p.OP_STOP_SET)
    busy = sensor.req(p.OP_START_SET, set_id=2, last_dag=0, exercise_id=0)
    assert busy.status == p.RSP_BUSY
    st = sensor.status()
    assert (st.state, st.set_id, st.idx_head) == (p.STATE_PAUSE, 1, 30)      # nichts verworfen
    pks = sensor.drain()
    assert [(pk.sample_index, len(pk.samples), pk.flags) for pk in pks] == [(19, 12, p.RAW_LAST)]
    sensor.ok(p.OP_START_SET, set_id=2, last_dag=0, exercise_id=0)
    assert sensor.status().set_id == 2


@pytest.mark.parametrize("way", ["stream_stop", "disconnect", "no_stream"])
def test_start_set_does_not_wait_without_a_listener(sensor, way):
    """V19: Holt niemand den Rest ab, startet der neue Satz sofort (V1)."""
    sensor.begin()
    sensor.start_set(set_id=1, stream=(way != "no_stream"))
    sensor.gen(30)
    sensor.ok(p.OP_STOP_SET)
    if way == "stream_stop":
        sensor.ok(p.OP_STREAM_STOP)
    elif way == "disconnect":
        sensor.disconnect()
        sensor.connect(247)
    sensor.ok(p.OP_START_SET, set_id=2, last_dag=0, exercise_id=0)
    assert sensor.status().state == p.STATE_SET


def test_start_set_waits_again_after_resume_in_pause(sensor):
    sensor.begin()
    sensor.start_set(set_id=1, stream=False)
    sensor.gen(30)
    sensor.ok(p.OP_STOP_SET)
    sensor.ok(p.OP_STREAM_START, ab_index=0)        # die App holt den beendeten Satz nach
    assert sensor.req(p.OP_START_SET, set_id=2, last_dag=0, exercise_id=0).status == p.RSP_BUSY
    sensor.drain()
    sensor.ok(p.OP_START_SET, set_id=2, last_dag=0, exercise_id=0)


def test_stream_start_variants_during_set(sensor):
    sensor.begin()
    sensor.start_set(stream=False)
    sensor.gen(29)                                  # Index 0 bis 29
    sensor.ok(p.OP_STREAM_START, ab_index=1000)     # liegt in der Zukunft: nur live
    assert sensor.raw() is None
    sensor.gen(19)
    assert [(pk.sample_index, pk.flags) for pk in sensor.drain()] == [(30, 0)]
    sensor.ok(p.OP_STREAM_START, ab_index=49)       # genau das naechste Sample: nichts nachzuliefern
    assert not sensor.status().flags & p.ST_REPLAY_RUNNING
    assert sensor.raw() is None
    sensor.gen(19)
    assert [(pk.sample_index, pk.flags) for pk in sensor.drain()] == [(49, 0)]
    sensor.ok(p.OP_STREAM_START, ab_index=0)        # V2: ein zweites STREAM_START setzt neu auf
    pks = sensor.drain()
    assert pks[0].sample_index == 0 and all(pk.flags == p.RAW_REPLAY for pk in pks)
    assert sorted(collect(pks)) == list(range(68))


def test_stream_stop_keeps_recording(sensor):
    sensor.begin()
    sensor.start_set()
    sensor.gen(18)
    sensor.drain()
    sensor.ok(p.OP_STREAM_STOP)
    assert not sensor.status().flags & p.ST_STREAM_ACTIVE
    sensor.gen(40)
    assert sensor.raw() is None
    assert sensor.status().idx_head == 58
    sensor.ok(p.OP_STREAM_START, ab_index=19)
    assert sorted(collect(sensor.drain())) == list(range(19, 59))   # alles Verpasste wird nachgeliefert


def test_stream_start_needs_mtu_31(sensor):
    sensor.begin()
    sensor.connect(30)
    assert sensor.req(p.OP_STREAM_START, ab_index=LIVE).status == p.RSP_MTU_TOO_SMALL
    assert not sensor.status().flags & p.ST_STREAM_ACTIVE
    sensor.mtu(31)
    sensor.ok(p.OP_STREAM_START, ab_index=LIVE)
    assert sensor.status().flags & p.ST_STREAM_ACTIVE


@pytest.mark.parametrize("mtu,per", [(31, 1), (104, 7), (185, 13), (247, 19)])
def test_packet_size_follows_mtu(sensor, mtu, per):
    sensor.begin()
    sensor.start_set(mtu=mtu)
    sensor.gen(per * 4 - 1)
    pks = sensor.drain()
    assert [len(pk.samples) for pk in pks] == [per] * 4
    assert [pk.t_off for pk in pks] == [per - 1] * 4
    for pk in pks:
        assert len(pk.encode()) == 16 + 12 * per <= mtu - 3
    check_values(sensor, collect(pks))


def test_mtu_change_during_stream(sensor):
    sensor.begin()
    sensor.start_set(mtu=247)
    sensor.gen(18)
    assert len(sensor.drain()[0].samples) == 19
    sensor.mtu(104)
    sensor.gen(7)
    assert len(sensor.raw().samples) == 7
    sensor.mtu(23)                                  # kein Raw-Paket passt mehr
    sensor.gen(30)
    assert sensor.raw() is None
    sensor.mtu(247)
    pks = sensor.drain()
    assert sorted(collect(pks)) == list(range(26, 45))              # nichts ging verloren


def test_new_set_from_pause_starts_at_index_0_without_settling(sensor):
    sensor.begin()
    sensor.start_set(set_id=1)
    sensor.gen(30)
    sensor.ok(p.OP_STOP_SET)
    sensor.drain()
    sensor.ok(p.OP_START_SET, set_id=2, last_dag=1200, exercise_id=3)
    st = sensor.status()
    assert (st.state, st.set_id, st.idx_head, st.idx_tail) == (p.STATE_SET, 2, 0, 0)
    assert sensor.gen(1) == (1, 0, 0)               # Kap. 5.1: aus PAUSE ohne Wartezeit
    sensor.seq0 = sensor.seq - 1
    sensor.gen(18)
    pk = sensor.raw()                               # der Stream laeuft weiter
    assert (pk.set_id, pk.sample_index, pk.flags, len(pk.samples)) == (2, 0, 0, 19)
    check_values(sensor, collect([pk]))


def test_old_set_is_gone_after_new_start(sensor):
    """V1: Ein neuer Satz verwirft den Puffer des alten."""
    sensor.begin()
    sensor.start_set(set_id=1, stream=False)
    sensor.gen(100)
    sensor.ok(p.OP_STOP_SET)
    sensor.ok(p.OP_START_SET, set_id=2, last_dag=0, exercise_id=0)
    sensor.gen(5)
    sensor.ok(p.OP_STOP_SET)
    sensor.ok(p.OP_STREAM_START, ab_index=0)
    pks = sensor.drain()
    assert [(pk.set_id, pk.sample_index, len(pk.samples)) for pk in pks] == [(2, 0, 5)]
    assert pks[0].flags == p.RAW_REPLAY | p.RAW_LAST


def test_end_session_and_pause_timeout(sensor):
    sensor.begin(pause_timeout_us=1_000_000)
    sensor.start_set()
    sensor.gen(50)
    sensor.ok(p.OP_STOP_SET)
    stopped = sensor.now
    sensor.cmd(f"tick {stopped + 999_999}")
    assert sensor.status().state == p.STATE_PAUSE
    sensor.cmd(f"tick {stopped + 1_000_000}")       # Kap. 5: PAUSE faellt nach der Wartezeit auf IDLE
    st = sensor.status()
    assert (st.state, st.idx_head, st.idx_tail) == (p.STATE_IDLE, 0, 0)
    assert not sensor.imu_wanted()
    assert sensor.raw() is None

    sensor.begin()
    sensor.start_set()
    sensor.gen(50)
    sensor.ok(p.OP_STOP_SET)
    sensor.ok(p.OP_END_SESSION)
    assert sensor.status().state == p.STATE_IDLE
    assert not sensor.imu_wanted()
    assert sensor.raw() is None                     # der Puffer ist freigegeben


# ---------- Luecken ----------

def test_overwritten_buffer_is_reported_with_gap(sensor):
    """Kap. 6, Punkt 3: Was ueberschrieben ist, wird nie stillschweigend uebersprungen."""
    sensor.begin()
    sensor.start_set()
    sensor.drain()
    sensor.disconnect()
    sensor.gen(5000)                                # Index 1 bis 5000, der Puffer fasst 4096
    st = sensor.status()
    assert (st.idx_head, st.idx_tail) == (5000, 905)
    assert st.flags & p.ST_BUFFER_OVERWRITTEN
    sensor.connect(247)
    sensor.ok(p.OP_STREAM_START, ab_index=1)
    pks = sensor.drain()
    assert (pks[0].sample_index, pks[0].flags) == (905, p.RAW_REPLAY | p.RAW_GAP)
    assert all(pk.flags == p.RAW_REPLAY for pk in pks[1:])
    got = collect(pks)
    assert sorted(got) == list(range(905, 5001))
    check_values(sensor, got)


def test_slow_link_overwrites_and_reports_gap(sensor):
    """Die App ist verbunden, holt aber nichts ab: Der Lesezeiger wird ueberholt."""
    sensor.begin()
    sensor.start_set()
    sensor.gen(6000)
    pks = sensor.drain()
    assert (pks[0].sample_index, pks[0].flags) == (6001 - BUF, p.RAW_GAP)
    assert all(pk.flags == 0 for pk in pks[1:])
    got = collect(pks)
    assert sorted(got) == list(range(6001 - BUF, 6001 - BUF + 19 * len(pks)))
    check_values(sensor, got)


def test_samples_lost_in_hal_are_reported_with_gap(sensor):
    """Kap. 4.4: Verliert die HAL Samples, springt der Index und das naechste Paket traegt GAP."""
    sensor.begin()
    sensor.start_set()
    sensor.gen(18)
    sensor.drain()                                  # 0 bis 18 gesendet
    sensor.gen(5)                                   # 19 bis 23
    sensor.lose(3)                                  # 24 bis 26 fehlen
    assert sensor.gen(30) == (30, 27, 56)           # 27 bis 56
    pks = sensor.drain()
    assert [(pk.sample_index, len(pk.samples), pk.flags) for pk in pks] == [(19, 5, 0), (27, 19, p.RAW_GAP)]
    assert sensor.status().idx_head == 56
    sensor.ok(p.OP_STOP_SET)
    pks += sensor.drain()
    assert (pks[-1].sample_index, len(pks[-1].samples), pks[-1].flags) == (46, 11, p.RAW_LAST)
    got = collect(pks)
    assert sorted(got) == list(range(19, 24)) + list(range(27, 57))
    check_values(sensor, got)
    for pk in pks:
        assert pk.t_us == time_of(sensor, pk.sample_index + len(pk.samples) - 1)


def test_hal_loss_is_also_reported_in_replay(sensor):
    sensor.begin()
    sensor.start_set(stream=False)
    sensor.gen(10)                                  # 0 bis 10
    sensor.lose(4)                                  # 11 bis 14 fehlen
    sensor.gen(10)                                  # 15 bis 24
    sensor.lose(1)                                  # 25 fehlt
    sensor.gen(3)                                   # 26 bis 28
    sensor.ok(p.OP_STOP_SET)
    sensor.ok(p.OP_STREAM_START, ab_index=0)
    pks = sensor.drain()
    R, G, L = p.RAW_REPLAY, p.RAW_GAP, p.RAW_LAST
    assert [(pk.sample_index, len(pk.samples), pk.flags) for pk in pks] == [
        (0, 11, R), (15, 10, R | G), (26, 3, R | G | L)]
    # Nachlieferung ab einem Index, der selbst verloren ging
    sensor.ok(p.OP_STREAM_START, ab_index=12)
    assert (sensor.raw().sample_index, ) == (15, )


def test_loss_larger_than_buffer(sensor):
    sensor.begin()
    sensor.start_set()
    sensor.gen(18)
    sensor.drain()
    sensor.lose(10_000)
    sensor.gen(19)
    pks = sensor.drain()
    assert [(pk.sample_index, len(pk.samples), pk.flags) for pk in pks] == [(10_019, 19, p.RAW_GAP)]
    check_values(sensor, collect(pks))


# ---------- Anschlag ----------

def test_saturation_flag_per_packet_and_per_set(sensor):
    sensor.begin()
    sensor.start_set(mtu=31)                        # ein Sample pro Paket
    sensor.drain()
    quiet = (5, -5, 2049, 15, -15, 7)
    sensor.sample(quiet)
    assert sensor.raw().flags == 0
    assert not sensor.status().flags & p.ST_IMU_SATURATED
    sensor.sample((0, 0, 0, 0, -32764, 0))          # der Gyro bleibt am Board bei 32764 stehen
    assert sensor.raw().flags == p.RAW_SAT
    sensor.sample(quiet)
    assert sensor.raw().flags == 0                  # das Flag gilt pro Paket
    assert sensor.status().flags & p.ST_IMU_SATURATED    # im Status bleibt es fuer den Satz stehen
    sensor.sample((32699, 0, 0, 0, 0, 0))
    assert sensor.raw().flags == 0
    sensor.ok(p.OP_STOP_SET)
    assert sensor.status().flags & p.ST_IMU_SATURATED
    assert sensor.raw().flags == p.RAW_LAST         # V19: erst wenn das Satzende gesendet ist
    sensor.ok(p.OP_START_SET, set_id=2, last_dag=0, exercise_id=0)
    assert not sensor.status().flags & p.ST_IMU_SATURATED    # V8: ein neuer Satz beginnt ohne


# ---------- Senden, wenn die Warteschlange voll ist ----------

def test_peek_without_commit_repeats_packet(sensor):
    """Kann der Sketch ein Paket nicht absetzen, bestaetigt er es nicht und bekommt es wieder."""
    sensor.begin()
    sensor.start_set()
    sensor.gen(18 + 19)
    first = sensor.raw_bytes(commit=False)
    assert sensor.raw_bytes(commit=False) == first
    sensor.gen(40)                                  # waehrenddessen laufen Samples ein
    assert sensor.raw_bytes(commit=False) == first
    assert sensor.raw_bytes() == first
    assert sensor.raw().sample_index == 19
    sensor.ok(p.OP_STOP_SET)
    rest = sensor.drain(limit=2)                    # 38 bis 75 in zwei vollen Paketen
    assert [pk.sample_index for pk in rest] == [38, 57]
    last = sensor.raw_bytes(commit=False)
    assert p.decode_raw(last).flags == p.RAW_LAST
    assert sensor.raw_bytes(commit=False) == last   # auch LAST geht nicht verloren
    assert sensor.raw_bytes() == last
    assert sensor.raw() is None


def test_commit_without_peek_is_harmless(sensor):
    sensor.begin()
    sensor.start_set()
    sensor.gen(18)
    sensor.cmd("raw_commit")
    assert sensor.raw().sample_index == 0


# ---------- Zeit ----------

def test_blocks_put_the_time_of_the_last_block_end_into_the_packet(sensor):
    """Kap. 4.4: Liefert die HAL Bloecke, hat nur das letzte Sample jedes Blocks eine gemessene Zeit.

    Die Test-HAL liefert immer einzelne Samples. Der Fall ist fuer die echte HAL mit Sensor-FIFO.
    """
    sensor.begin()
    sensor.start_set()                              # Index 0 ist ein einzelnes Sample
    assert sensor.block(10) == 10                   # Index 1 bis 10, Blockende bei 10
    assert sensor.block(10) == 10                   # Index 11 bis 20, Blockende bei 20
    assert sensor.block(10) == 10                   # Index 21 bis 30, Blockende bei 30
    pk = sensor.raw()
    assert (pk.sample_index, len(pk.samples), pk.t_off) == (0, 19, 10)
    assert pk.t_us == time_of(sensor, 10)
    sensor.ok(p.OP_STOP_SET)
    pk = sensor.raw()                               # Index 19 bis 30, Blockenden bei 20 und 30
    assert (pk.sample_index, len(pk.samples), pk.t_off, pk.flags) == (19, 12, 11, p.RAW_LAST)
    assert pk.t_us == time_of(sensor, 30)
    check_values(sensor, collect([pk]))


def test_packet_without_block_end_carries_no_time(sensor):
    sensor.begin()
    sensor.start_set(mtu=67)                        # 4 Samples pro Paket
    assert sensor.block(10) == 10                   # Index 1 bis 10
    pks = sensor.drain()
    assert [(pk.sample_index, len(pk.samples), pk.t_off) for pk in pks] == [(0, 4, 0), (4, 4, 0xFF)]
    assert pks[0].t_us == time_of(sensor, 0)        # Index 0 kam einzeln und ist gemessen
    assert pks[1].time_anchor() is None                  # F7: kein Zeitanker in diesem Paket


def test_time_wraps_at_32_bit(sensor):
    """t_us traegt die unteren 32 Bit der Sensorzeit, nach rund 71,6 min beginnt es von vorn."""
    sensor.begin()
    base = 2**32 - 300_000
    sensor.now = base
    sensor.start_set()
    sensor.gen(18 + 19 * 3)
    pks = sensor.drain()
    times = [time_of(sensor, pk.sample_index + 18, base) for pk in pks]
    assert times[0] < 2**32 < times[-1]
    assert [pk.t_us for pk in pks] == [t % 2**32 for t in times]


# ---------- Status ----------

def test_status_is_due_on_change_and_every_second_in_set(sensor):
    sensor.begin()
    assert sensor.status_due(0)                     # noch nie gesendet
    sensor.status_sent(0)
    assert not sensor.status_due(5_000_000)         # IDLE: nur bei Aenderung
    sensor.cmd("usb 1")
    assert sensor.status_due(5_000_000)
    sensor.status_sent(5_000_000)
    assert not sensor.status_due(5_000_001)

    sensor.start_set()
    assert sensor.status_due()                      # Zustand und Flags haben sich geaendert
    sensor.status_sent()
    t0 = sensor.now
    assert not sensor.status_due(t0 + 999_999)
    assert sensor.status_due(t0 + 1_000_000)        # Kap. 4.2: einmal pro Sekunde waehrend eines Satzes
    sensor.status_sent(t0 + 1_000_000)
    sensor.ok(p.OP_STOP_SET)
    assert sensor.status_due(t0 + 1_000_001)
    sensor.status_sent(t0 + 1_000_001)
    assert not sensor.status_due(t0 + 60_000_000)   # PAUSE: nur bei Aenderung


def test_error_state(sensor):
    sensor.begin()
    sensor.connect(247)
    sensor.cmd("error 1")
    st = sensor.status()
    assert (st.state, st.error) == (p.STATE_ERROR, 1)
    assert sensor.status_due()
    assert not sensor.imu_wanted()
    assert sensor.req(p.OP_START_SET, payload=START).status == p.RSP_HARDWARE_ERROR
    assert sensor.gen(300) == (0, 0, 0)


# ---------- Dauerlauf ----------

def run_stream(sensor, total, per_round, drain_limit):
    """Satz mit total Samples. Pro Runde kommen per_round Samples, die App holt hoechstens drain_limit Pakete."""
    sensor.begin()
    sensor.start_set()
    pks = []
    have = 1
    while have < total:
        n = min(per_round, total - have)
        assert sensor.gen(n)[0] == n
        have += n
        pks += sensor.drain(drain_limit)
    sensor.ok(p.OP_STOP_SET)
    pks += sensor.drain()
    return pks


def test_60_seconds_at_428_hz_without_gap(sensor):
    """Abnahme-Ablauf auf dem Rechner: 60 s Stream, lueckenlos, jede Zeit und jeder Wert stimmt."""
    total = 428 * 60
    pks = run_stream(sensor, total, per_round=107, drain_limit=1_000_000)
    got = collect(pks)
    assert sorted(got) == list(range(total))
    check_values(sensor, got)
    assert all(pk.flags == 0 for pk in pks[:-1]) and pks[-1].flags == p.RAW_LAST
    assert all(len(pk.samples) == 19 for pk in pks[:-1])
    for pk in pks:
        assert pk.t_us == time_of(sensor, pk.sample_index + len(pk.samples) - 1)
    st = sensor.status()
    # Der Puffer fasst 4096 Samples (rund 9,6 s). Aeltere sind ueberschrieben, die App hat sie aber schon.
    # F11: Bit 5 sagt nur, dass idx_tail nicht mehr 0 ist, nicht dass der App etwas fehlt.
    assert (st.state, st.idx_head, st.idx_tail) == (p.STATE_PAUSE, total - 1, total - BUF)
    assert st.flags & p.ST_BUFFER_OVERWRITTEN


def test_link_slower_than_imu_catches_up_without_gap(sensor):
    """Die Funkstrecke schafft eine Weile weniger als die IMU liefert. Der Puffer faengt es auf."""
    total = 107 * 60
    pks = run_stream(sensor, total, per_round=107, drain_limit=3)   # 57 von 107 Samples pro Runde
    got = collect(pks)
    assert sorted(got) == list(range(total))
    check_values(sensor, got)
    assert all(pk.flags & ~p.RAW_LAST == 0 for pk in pks)           # kein GAP, kein REPLAY
    assert [pk.flags for pk in pks].count(p.RAW_LAST) == 1 and pks[-1].flags == p.RAW_LAST
