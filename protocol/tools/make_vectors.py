"""Erzeugt die Testvektoren unter protocol/testvectors/.

    python tools/make_vectors.py           schreibt die Dateien neu
    python tools/make_vectors.py --check   prueft nur, ob die Dateien aktuell sind

Alle Werte hier sind SYNTHETISCH, keine Messung. Die Faelle stehen unten als dekodierte
Felder, die Bytes dazu baut vbtproto.py. Unabhaengig davon liest tests/test_layout.py die
Bytes direkt nach den Offset-Tabellen des Protokolls und prueft einige von Hand
geschriebene Pakete.

Regeln fuer die Raw-Vektoren, damit jede Zahl nachrechenbar ist:
    Sample mit Index i:  ax = i, ay = -i, az = 2049, gx = 3 i, gy = -3 i, gz = 7
    Zeit von Sample i:   T0 + i * 2404 us, T0 = 5 000 000  (2404 = 1e6 / 416, gerundet)
    Zeitanker im Puffer: jedes Sample mit i mod 8 = 7 (Kap. 6: hoechstens alle 8 Samples)
    Live-Pakete:         die Zeit gehoert zum letzten Sample (beim Polling ist jedes Sample
                         ein eigener Block, Frage V10 im Statusbericht)
Ausnahmen stehen in der Beschreibung des Vektors. tests/test_vectors.py prueft die Regeln.
"""
from __future__ import annotations

import json
import pathlib
import re
import struct
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import vbtproto as p                                    # noqa: E402

OUT = pathlib.Path(__file__).resolve().parents[1] / "testvectors"
HEAD = {
    "protocol": f"{p.PROTO_MAJOR}.{p.PROTO_MINOR}",
    "source": "docs/02_software/ble-protokoll.md",
    "generated_by": "protocol/tools/make_vectors.py",
    "note": "Synthetische Testdaten, keine Messwerte. Nicht von Hand ändern.",
}

T0 = 5_000_000
DT = 2404


def f32(x: float) -> float:
    """Naechster darstellbarer float32, als double. So steht er exakt im JSON."""
    return struct.unpack("<f", struct.pack("<f", x))[0]


ACC = f32(0.000488)       # +-16 g, Wert aus firmware/usb_logger_test/usb_logger_test.ino
GYRO = f32(0.070)         # +-2000 dps, Protokoll Kap. 4.1 (70 mdps/LSB)


def vec(name, kind, obj, description, assumptions=(), answers=None):
    v = {"name": name, "kind": kind, "description": description}
    if assumptions:
        v["assumptions"] = list(assumptions)
    if answers:
        v["answers"] = answers
    v["hex"] = obj.encode().hex()
    v["fields"] = p.to_fields(obj)
    v["symbols"] = p.symbols(obj)
    add_anchor(v, obj)
    return v


def add_anchor(v, obj):
    """Raw: Index und Zeit des Samples, zu dem t_us gehoert, oder null."""
    if isinstance(obj, p.RawPacket):
        a = obj.time_anchor()
        v["anchor"] = {"sample_index": a[0], "t_us": a[1]} if a else None


def vec_decode_only(name, kind, hex_, description, assumptions=()):
    """Bytes, die ein Sender nach v0.2 nie erzeugt, die ein Empfaenger aber lesen muss."""
    obj = p.decode(kind, bytes.fromhex(hex_))
    v = {"name": name, "kind": kind, "description": description}
    if assumptions:
        v["assumptions"] = list(assumptions)
    v["decode_only"] = True
    v["hex"] = hex_
    v["fields"] = p.to_fields(obj)
    v["symbols"] = p.symbols(obj)
    add_anchor(v, obj)
    return v


def bad(name, kind, hex_, error, description, assumptions=()):
    v = {"name": name, "kind": kind, "description": description}
    if assumptions:
        v["assumptions"] = list(assumptions)
    v["hex"] = hex_
    v["error"] = error
    return v


# ---------- Info ----------
def info_vectors():
    base = p.Info(0, 2, 6, 7, 8, 9, 416, ACC, GYRO, p.CAP_RAW_STREAM | p.CAP_REPLAY,
                  0x1234ABCD, 5041, 247, 5)
    return [
        vec("info_416hz_mtu247", "info", base,
            "Protokoll 0.2, Firmware 6.7.8, hw_rev 9, 416 Hz, ±16 g (0,000488 g/LSB als float32 = "
            "0x39FFDA40), ±2000 dps (0,070 dps/LSB = 0x3D8F5C29), caps Raw-Stream und Replay, "
            "device_id 0x1234ABCD, Puffer 5041 Samples (Kap. 6), MTU 247, boot_count 5. "
            "Alle Ganzzahlfelder haben verschiedene Werte, damit vertauschte Felder auffallen."),
        vec("info_208hz_mtu185", "info",
            p.Info(0, 2, 0, 1, 0, 0, 208, ACC, GYRO,
                   p.CAP_RAW_STREAM | p.CAP_REPLAY | p.CAP_TEMPERATURE, 1, 2048, 185, 1),
            "208 Hz, MTU 185, caps zusätzlich Temperatur (Bit 5), device_id 1."),
        vec("info_mtu23", "info",
            p.Info(0, 2, 0, 1, 0, 0, 416, ACC, GYRO, p.CAP_RAW_STREAM, 0xCAFE0042, 5041, 23, 300),
            "MTU 23, der Wert vor dem Aushandeln. Darunter passt kein Sample in ein Raw-Paket."),
        vec("info_max_values", "info",
            p.Info(0, 2, 255, 255, 255, 255, 65535, ACC, GYRO, 0xFFFFFFFF, 0xFFFFFFFF, 65535, 65535, 65535),
            "Grösste Werte aller Ganzzahlfelder ausser der Protokollversion. In caps sind auch "
            "unbekannte Bits gesetzt, die ein Sender nach v0.2 nie setzt. Der Empfänger ignoriert sie (Kap. 8)."),
        vec("info_proto_1_0", "info",
            p.Info(1, 0, 2, 0, 0, 4, 416, ACC, GYRO, p.CAP_RAW_STREAM | p.CAP_REPLAY, 0x1234ABCD, 5041, 247, 6),
            "Protokoll 1.0: Diese Major-Version kennt eine App für 0.x nicht. Das Paket ist lesbar, "
            "die App verweigert aber die Messung und zeigt das an (Kap. 8)."),
        vec_decode_only("info_extra_bytes", "info", base.encode().hex() + "0102",
                        "Wie info_416hz_mtu247, dazu zwei Bytes am Ende, wie sie eine spätere "
                        "Minor-Version anhängen darf. Der Empfänger ignoriert sie (Kap. 8)."),
    ]


# ---------- Status ----------
def status_vectors():
    idle = p.Status(p.STATE_IDLE, p.ST_USB_PRESENT, 0, 0, 0, 0, p.TEMP_UNAVAILABLE, 0)
    return [
        vec("status_idle_usb", "status", idle,
            "Nach dem Einschalten am USB: IDLE, Puffer leer, batt_mv 0 (Test-Firmware misst den Akku "
            "nicht), Temperatur nicht verfügbar (127).", ["F11"]),
        vec("status_set_streaming", "status",
            p.Status(p.STATE_SET, p.ST_STREAM_ACTIVE | p.ST_USB_PRESENT | p.ST_TIME_SET, 3, 4279, 0, 0, 24, 0),
            "Satz 3 läuft, Stream aktiv, USB vorhanden, Uhrzeit gesetzt (flags 0x49). Im Puffer liegen "
            "die Samples 0 bis 4279, 24 Grad.", ["F11"]),
        vec("status_pause_overwritten", "status",
            p.Status(p.STATE_PAUSE, p.ST_USB_PRESENT | p.ST_IMU_SATURATED | p.ST_BUFFER_OVERWRITTEN,
                     3, 25679, 20639, 0, 25, 0),
            "PAUSE nach einem Satz mit 25680 Samples. Der Puffer fasst 5041 Samples, die ältesten sind "
            "überschrieben: idx_tail = 25679 - 5041 + 1 = 20639. IMU war am Anschlag (flags 0x38).", ["F11"]),
        vec("status_set_replay_battery", "status",
            p.Status(p.STATE_SET,
                     p.ST_STREAM_ACTIVE | p.ST_REPLAY_RUNNING | p.ST_BUFFER_OVERWRITTEN | p.ST_TIME_SET,
                     0x0102, 70000, 64960, 3912, -5, 0),
            "Nachlieferung läuft, der Puffer ist überschrieben (flags 0x63): idx_tail = 70000 - 5041 + 1 = 64960. "
            "set_id 0x0102 prüft die Byte-Reihenfolge, idx_head über 65535 die Breite, temp_c -5 das "
            "Vorzeichen (0xFB), batt_mv 3912.", ["F11"]),
        vec("status_dfu_ready", "status",
            p.Status(p.STATE_DFU_READY, p.ST_CHARGING | p.ST_USB_PRESENT, 0, 0, 0, 4150, 30, 0),
            "Zustand 4 (DFU bereit), lädt am USB (flags 0x0C). Kommt erst mit M5 vor.", ["F11"]),
        vec("status_error", "status",
            p.Status(p.STATE_ERROR, p.ST_USB_PRESENT, 0, 0, 0, 0, p.TEMP_UNAVAILABLE, 1),
            "Zustand 255 (ERROR) mit error 1. Die Bedeutung der Fehlernummern legt das Protokoll "
            "noch nicht fest.", ["F11", "F12"]),
        vec("status_max_values", "status",
            p.Status(3, 0xFF, 65535, 0xFFFFFFFF, 0xFFFFEC4F, 65535, -128, 255),
            "Grösste Werte, kleinste Temperatur. idx_tail = 4294967295 - 5041 + 1 = 4294962255. "
            "state 3 ist reserviert und hat keinen Namen, Bit 7 der flags ist unbekannt und wird "
            "ignoriert (Kap. 8).", ["F11"]),
        vec_decode_only("status_extra_bytes", "status", idle.encode().hex() + "ff",
                        "Wie status_idle_usb, dazu ein Byte am Ende. Der Empfänger ignoriert es (Kap. 8).",
                        ["F11"]),
    ]


# ---------- Control ----------
def control_vectors():
    out = []

    def pair(name, req, rsp, description, rsp_description=None, assumptions=(), rsp_name=None):
        out.append(vec(f"{name}_req", "request", req, description, assumptions))
        out.append(vec(rsp_name or f"{name}_rsp", "response", rsp, rsp_description or "Antwort OK ohne Nutzdaten.",
                       assumptions, answers=f"{name}_req"))

    pair("ping", p.Request(p.OP_PING, 1, bytes.fromhex("deadbeef")),
         p.Response(p.OP_PING, 1, p.RSP_OK, bytes.fromhex("deadbeef")),
         "PING mit vier Byte Nutzdaten.", "Die Antwort sendet die Nutzdaten zurück.")
    pair("ping_empty", p.Request(p.OP_PING, 0), p.Response(p.OP_PING, 0, p.RSP_OK),
         "PING ohne Nutzdaten, seq 0.")
    pair("set_time", p.make_request(p.OP_SET_TIME, 2, unix_s=1796212800), p.make_response(p.OP_SET_TIME, 2),
         "SET_TIME auf 02.12.2026 12:00:00 UTC = 1796212800 = 0x6B100840.")
    pair("start_set", p.make_request(p.OP_START_SET, 3, set_id=1, last_dag=1000, exercise_id=2),
         p.make_response(p.OP_START_SET, 3),
         "START_SET: Satz 1, Last 100,0 kg (1000 = 0x03E8), Übung 2, reserviertes Byte 0.")
    pair("start_set_in_set", p.make_request(p.OP_START_SET, 4, set_id=0x0102, last_dag=0, exercise_id=255),
         p.make_response(p.OP_START_SET, 4, p.RSP_NOT_ALLOWED),
         "START_SET, während schon ein Satz läuft. set_id 0x0102 prüft die Byte-Reihenfolge.",
         "Status 3: im aktuellen Zustand nicht erlaubt.")
    out.append(vec("start_set_invalid_param_rsp", "response", p.make_response(p.OP_START_SET, 5, p.RSP_INVALID_PARAM),
                   "Status 2 auf ein START_SET mit zu kurzen Nutzdaten (die Anfrage steht in invalid.json "
                   "als start_set_short_req).", ["F4"]))
    out.append(vec("start_set_hardware_error_rsp", "response",
                   p.make_response(p.OP_START_SET, 6, p.RSP_HARDWARE_ERROR),
                   "Status 7: Hardwarefehler, zum Beispiel wenn die IMU nicht startet."))
    pair("stop_set", p.make_request(p.OP_STOP_SET, 7), p.make_response(p.OP_STOP_SET, 7), "STOP_SET.")
    pair("end_session", p.make_request(p.OP_END_SESSION, 8), p.make_response(p.OP_END_SESSION, 8), "END_SESSION.")
    pair("set_load", p.make_request(p.OP_SET_LOAD, 9, last_dag=1500),
         p.make_response(p.OP_SET_LOAD, 9, p.RSP_NOT_SUPPORTED),
         "SET_LOAD mit 150,0 kg (1500 = 0x05DC). Phase M4.",
         "Status 5: nicht unterstützt. So antwortet die Test-Firmware für M1.")
    pair("stream_start_live", p.make_request(p.OP_STREAM_START, 10, ab_index=p.STREAM_LIVE_ONLY),
         p.make_response(p.OP_STREAM_START, 10), "STREAM_START nur live (ab_index 0xFFFFFFFF).")
    pair("stream_start_replay", p.make_request(p.OP_STREAM_START, 11, ab_index=4280),
         p.make_response(p.OP_STREAM_START, 11),
         "STREAM_START mit Nachlieferung ab Index 4280 (0x000010B8), wie nach einem Verbindungsabbruch.")
    pair("stream_start_small_mtu", p.make_request(p.OP_STREAM_START, 12, ab_index=0),
         p.make_response(p.OP_STREAM_START, 12, p.RSP_MTU_TOO_SMALL),
         "STREAM_START ab Index 0 bei einer MTU unter 31.", "Status 6: MTU zu klein (Kap. 4.4).")
    out.append(vec("stream_start_busy_rsp", "response", p.make_response(p.OP_STREAM_START, 13, p.RSP_BUSY),
                   "Status 4: beschäftigt. Wann der Sensor das meldet, legt das Protokoll nicht fest, "
                   "der Vektor prüft nur die Kodierung."))
    pair("stream_stop", p.make_request(p.OP_STREAM_STOP, 14), p.make_response(p.OP_STREAM_STOP, 14), "STREAM_STOP.")
    pair("imu_config", p.make_request(p.OP_IMU_CONFIG, 15, odr_hz=416, acc_range_g=16, gyro_range_dps=2000),
         p.make_response(p.OP_IMU_CONFIG, 15, odr_hz=416, acc_range_g=16, gyro_range_dps=2000),
         "IMU_CONFIG: 416 Hz (0x01A0), ±16 g, reserviertes Byte 0, ±2000 dps (0x07D0).",
         "Antwort OK mit den tatsächlich gesetzten Werten. Annahme: gleicher Aufbau wie die Anfrage.", ["F2"])
    pair("imu_config_unsupported", p.make_request(p.OP_IMU_CONFIG, 16, odr_hz=208, acc_range_g=8, gyro_range_dps=1000),
         p.make_response(p.OP_IMU_CONFIG, 16, p.RSP_NOT_SUPPORTED),
         "IMU_CONFIG: 208 Hz, ±8 g, ±1000 dps.",
         "Status 5: nicht unterstützt. So antwortet die Test-Firmware, sie läuft fest mit 416 Hz. "
         "Annahme: Eine Fehlerantwort trägt keine Nutzdaten.", ["F2", "W4"])
    pair("cal_write", p.make_request(p.OP_CAL_WRITE, 17), p.make_response(p.OP_CAL_WRITE, 17, p.RSP_NOT_SUPPORTED),
         "CAL_WRITE (reserviert für M4). Die Nutzdaten sind im Protokoll noch nicht festgelegt, "
         "der Vektor hat keine.", "Status 5: nicht unterstützt.", ["F6"])
    pair("cal_read", p.make_request(p.OP_CAL_READ, 18), p.make_response(p.OP_CAL_READ, 18, p.RSP_NOT_SUPPORTED),
         "CAL_READ (reserviert für M4), ohne Nutzdaten.", "Status 5: nicht unterstützt.", ["F6"])
    pair("identify", p.make_request(p.OP_IDENTIFY, 19), p.make_response(p.OP_IDENTIFY, 19),
         "IDENTIFY, die LED blinkt. Annahme: keine Nutzdaten.", assumptions=["F6"])
    pair("enter_dfu", p.make_request(p.OP_ENTER_DFU, 20), p.make_response(p.OP_ENTER_DFU, 20, p.RSP_NOT_SUPPORTED),
         "ENTER_DFU (M5). Annahme: keine Nutzdaten.", "Status 5: nicht unterstützt.", ["F6"])
    pair("reboot", p.make_request(p.OP_REBOOT, 255), p.make_response(p.OP_REBOOT, 255), "REBOOT mit dem grössten seq 255.")
    pair("rep_replay", p.make_request(p.OP_REP_REPLAY, 22, set_id=3),
         p.make_response(p.OP_REP_REPLAY, 22, p.RSP_NOT_SUPPORTED),
         "REP_REPLAY für Satz 3 (reserviert für M4).", "Status 5: nicht unterstützt.")
    pair("unknown_opcode", p.Request(0x7F, 23, bytes.fromhex("01")), p.Response(0x7F, 23, p.RSP_UNKNOWN_OPCODE),
         "Opcode 0x7F steht nicht in der Tabelle.", "Status 1: unbekannter Opcode.")
    out.append(vec("unknown_status_rsp", "response", p.Response(p.OP_IDENTIFY, 24, 8),
                   "Antwort mit dem Statuswert 8, den v0.2 nicht kennt. Lesbar, der Status hat keinen Namen. "
                   "Die App behandelt ihn als Fehler."))
    out.append(vec("evt_button_short", "event", p.make_event(p.EVT_BUTTON, art=p.BUTTON_SHORT),
                   "Ereignis EVT_BUTTON, kurzer Druck. Die Bytes 1 und 2 sind 0."))
    out.append(vec("evt_button_long", "event", p.make_event(p.EVT_BUTTON, art=p.BUTTON_LONG),
                   "Ereignis EVT_BUTTON, langer Druck ab 2 s."))
    out.append(vec("evt_unknown", "event", p.Event(0x81, bytes.fromhex("0102")),
                   "Ereignis mit unbekanntem Opcode 0x81. Der Empfänger übergeht es (Kap. 8).", ["F3"]))
    out.append(vec_decode_only("start_set_extra_req", "request", "1018" + "0100e80302" + "5a" + "ff",
                               "START_SET mit reserviertem Byte 0x5A und einem zusätzlichen Byte am Ende. "
                               "Beides wird ignoriert, die benannten Felder (params) sind die von start_set_req.",
                               ["F4"]))
    out.append(vec_decode_only("error_rsp_with_payload", "response", "200d04" + "b8100000",
                               "Fehlerantwort (Status 4) mit Nutzdaten, die v0.2 nicht vorsieht. Der Empfänger "
                               "liest daraus keine Felder.", ["F2"]))
    out.append(vec_decode_only("high_opcode_rsp", "event", "900501",
                               "Kollision: Antwortet der Sensor auf eine Anfrage mit Opcode 0x90 nach Kap. 4.3 mit "
                               "Status 1, sieht das für die App wie ein unbekanntes Ereignis aus. Die App sendet "
                               "deshalb nie Opcodes ab 0x80.", ["F3"]))
    out.append(vec_decode_only("evt_button_reserved_nonzero", "event", "80070901",
                               "EVT_BUTTON, bei dem die reservierten Bytes 1 und 2 nicht 0 sind. "
                               "Der Empfänger ignoriert sie und liest ein Ereignis.", ["F3"]))
    return out


# ---------- Raw ----------
def sample(i: int):
    return (i, -i, 2049, 3 * i, -3 * i, 7)


def t_of(i: int, t0: int = T0) -> int:
    return (t0 + i * DT) & 0xFFFFFFFF


def ruled(flags, set_id, first, n, t_off, t0=T0):
    """Paket nach den Regeln aus dem Dateikopf."""
    t_us = 0 if t_off == p.T_OFF_NONE else t_of(first + t_off, t0)
    return p.RawPacket(flags, set_id, first, t_us, t_off, tuple(sample(first + k) for k in range(n)))


def explicit(flags, set_id, first, t_off, samples):
    """Paket mit frei gewaehlten Samples. Die Zeit folgt trotzdem der Regel."""
    return p.RawPacket(flags, set_id, first, t_of(first + t_off), t_off, tuple(samples))


def raw_vectors():
    single = ruled(0, 2, 5, 1, 0).encode().hex()
    full13 = ruled(0, 2, 0, 13, 12).encode().hex()
    no_time = ruled(p.RAW_REPLAY, 5, 16, 7, p.T_OFF_NONE).encode().hex()
    calm = (10, -20, 2049, 30, -40, 7)
    return [
        # Satz 1: MTU 247
        vec("raw_mtu247_first", "raw", ruled(0, 1, 0, 19, 18),
            "Erstes Paket von Satz 1 bei MTU 247: 19 Samples, 16 + 19 * 12 = 244 Byte. Die Zeit gehört "
            "zum letzten Sample (t_off 18): 5000000 + 18 * 2404 = 5043272."),
        vec("raw_mtu247_second", "raw", ruled(0, 1, 19, 19, 18),
            "Folgt lückenlos auf raw_mtu247_first: sample_index 19, Zeit von Sample 37: "
            "5000000 + 37 * 2404 = 5088948."),
        # Satz 2: MTU 185, 38 Samples, eine Luecke
        vec("raw_mtu185_first", "raw", ruled(0, 2, 0, 13, 12),
            "Erstes Paket von Satz 2 bei MTU 185: 13 Samples, 16 + 13 * 12 = 172 Byte. "
            "Zeit von Sample 12: 5000000 + 12 * 2404 = 5028848."),
        vec("raw_mtu185_gap", "raw", ruled(p.RAW_GAP, 2, 18, 13, 12),
            "Folgt auf raw_mtu185_first (Samples 0 bis 12). Die Samples 13 bis 17 gingen verloren: "
            "sample_index springt auf 18, GAP ist gesetzt, die Lücke ist 5 Samples lang."),
        vec("raw_last_partial", "raw", ruled(p.RAW_LAST, 2, 31, 7, 6),
            "Folgt auf raw_mtu185_gap. Letztes Paket von Satz 2, nicht voll: Samples 31 bis 37 mit LAST."),
        vec("raw_last_empty", "raw", ruled(p.RAW_LAST, 2, 38, 0, p.T_OFF_NONE),
            "Annahme: Sind beim STOP_SET alle Samples schon gesendet, kommt ein leeres Paket mit LAST. "
            "n = 0, t_off = 0xFF, sample_index = Anzahl Samples des Satzes (hier 38). Variante zu "
            "raw_last_partial, nicht dessen Folge.", ["F7", "F8"]),
        vec("raw_mtu31_single", "raw", ruled(0, 2, 5, 1, 0),
            "Kleinstes Paket mit Daten: MTU 31, ein Sample (Index 5 von Satz 2), 16 + 1 * 12 = 28 Byte. "
            "Zeit: 5000000 + 5 * 2404 = 5012020."),
        # Satz 5: Nachlieferung aus dem Puffer
        vec("raw_mtu185_replay", "raw", ruled(p.RAW_REPLAY, 5, 260, 13, 11),
            "Nachlieferung aus dem Puffer, Samples 260 bis 272 von Satz 5. Letzter Zeitanker im Paket ist "
            "Sample 271 (271 mod 8 = 7), also t_off 11 und t_us: 5000000 + 271 * 2404 = 5651484."),
        vec("raw_mtu185_replay_gap", "raw", ruled(p.RAW_REPLAY | p.RAW_GAP, 5, 4000, 13, 7),
            "Nachlieferung, der angefragte Index war schon überschrieben: Start beim ältesten Sample "
            "4000 mit REPLAY und GAP (Kap. 6). Zeitanker ist Sample 4007 (t_off 7): "
            "5000000 + 4007 * 2404 = 14632828."),
        vec("raw_replay_last", "raw", ruled(p.RAW_REPLAY | p.RAW_LAST, 5, 4013, 3, 2),
            "Folgt auf raw_mtu185_replay_gap. Das letzte Paket von Satz 5 wird nachgeliefert: Samples 4013 "
            "bis 4015 mit REPLAY und LAST. Annahme: LAST steht auch bei der Nachlieferung.", ["V3"]),
        vec("raw_mtu104_no_time", "raw", ruled(p.RAW_REPLAY, 5, 8, 7, p.T_OFF_NONE),
            "Nachlieferung bei MTU 104 (7 Samples), Samples 8 bis 14. Darin liegt kein Zeitanker "
            "(die Anker sind 7 und 15): t_off = 0xFF. Annahme: t_us ist dann 0.", ["F7"]),
        # Satz 6: MTU 104 live
        vec("raw_mtu104_live", "raw", ruled(0, 6, 0, 7, 6),
            "Erstes Paket von Satz 6 bei MTU 104: 7 Samples, 16 + 7 * 12 = 100 Byte. "
            "Zeit von Sample 6: 5000000 + 6 * 2404 = 5014424."),
        vec("raw_unknown_flag_bits", "raw", ruled(0xF2, 6, 44, 1, 0),
            "flags 0xF2: GAP und die unbekannten Bits 4 bis 7, die ein Sender nach v0.2 nie setzt. "
            "Der Empfänger ignoriert unbekannte Bits (Kap. 8)."),
        # Satz 3: Anschlag und Grenzwerte, Samples frei gewaehlt
        vec("raw_sat_gyro", "raw",
            explicit(p.RAW_SAT, 3, 100, 2, (calm, (10, -20, 2049, 32764, -40, 7), (10, -20, 2049, 30, -40, -32764))),
            "Kreisel am Anschlag: gx = 32764 (dort klemmt der Kreisel am Board) und gz = -32764. SAT ist gesetzt. "
            "Zeit von Sample 102: 5000000 + 102 * 2404 = 5245208.", ["F9"]),
        vec("raw_sat_threshold", "raw",
            explicit(p.RAW_SAT, 3, 103, 1, ((32700, 0, 0, 0, 0, 0), (0, 0, 0, 0, 0, -32700))),
            "Genau an der Schwelle: 32700 (hier auf der Beschleunigung) und -32700 (Kreisel) gelten als "
            "Anschlag, SAT ist gesetzt.", ["F9"]),
        vec("raw_below_threshold", "raw",
            explicit(0, 3, 105, 1, ((32699, 0, 0, 0, 0, 0), (0, 0, 0, 0, 0, -32699))),
            "Knapp unter der Schwelle: 32699 und -32699 sind kein Anschlag, SAT ist nicht gesetzt.", ["F9"]),
        vec("raw_int16_extremes", "raw",
            explicit(p.RAW_SAT, 3, 107, 2, ((32767, -32768, 0, 1, -1, 256), (-32768,) * 6, (32767,) * 6)),
            "Grösster und kleinster int16 (0x7FFF = ff7f, 0x8000 = 0080 auf der Leitung), dazu 0, 1, -1 "
            "(ffff) und 256 (0001). SAT ist gesetzt."),
        vec("raw_max_header", "raw",
            p.RawPacket(p.RAW_REPLAY | p.RAW_GAP | p.RAW_LAST | p.RAW_SAT, 65535, 0xFFFFFFFE, 0xFFFFFFFF, 0,
                        ((-32768, 32767, -1, 0, 1, -32767),)),
            "Alle vier Flags (0x0F) und die grössten Werte im Kopf: set_id 65535, sample_index "
            "0xFFFFFFFE, t_us 0xFFFFFFFF. Folgt keiner Regel."),
        # Satz 4: Ueberlauf von t_us
        vec("raw_wrap_before", "raw", ruled(0, 4, 0, 13, 12, t0=4_294_930_000),
            "Kurz vor dem Überlauf von t_us. In Satz 4 gilt T0 = 4294930000. Zeit von Sample 12: "
            "4294930000 + 12 * 2404 = 4294958848."),
        vec("raw_wrap_after", "raw", ruled(0, 4, 13, 13, 12, t0=4_294_930_000),
            "Folgt auf raw_wrap_before, nach dem Überlauf. Zeit von Sample 25: 4294930000 + 25 * 2404 = "
            "4294990100, davon die unteren 32 Bit: 4294990100 - 4294967296 = 22804. Die App löst den "
            "Überlauf auf (Kap. 4.4)."),
        # Nur lesen: Toleranz des Empfaengers
        vec_decode_only("raw_trailing_bytes", "raw", single + "aabb",
                        "Wie raw_mtu31_single, dazu zwei Bytes hinter den Samples. Der Empfänger ignoriert sie (Kap. 8)."),
        vec_decode_only("raw_reserved_nonzero", "raw", single[:28] + "3412" + single[32:],
                        "Wie raw_mtu31_single, aber das reservierte Feld (Offset 14) ist 0x1234. "
                        "Der Empfänger ignoriert es (Kap. 1)."),
        vec_decode_only("raw_no_time_t_us_nonzero", "raw", no_time[:16] + "78563412" + no_time[24:],
                        "Samples 16 bis 22 von Satz 5 ohne Zeit (t_off = 0xFF), in t_us steht trotzdem 0x12345678. "
                        "Der Empfänger verwendet den Wert nicht.", ["F7"]),
        vec_decode_only("raw_t_off_equals_n", "raw", full13[:24] + "0d" + full13[26:],
                        "Wie raw_mtu185_first, aber t_off = 13 bei n = 13: Das Sample, zu dem die Zeit gehören "
                        "soll, liegt nicht im Paket. Annahme: Die Samples gelten, die Zeit nicht.", ["F10"]),
        vec_decode_only("raw_empty_with_t_off", "raw", "0104020026000000" + "00000000" + "00" + "00" + "0000",
                        "Wie raw_last_empty, aber t_off = 0 bei n = 0. Ein leeres Paket kann keine Zeit tragen, "
                        "der Empfänger liest es als Paket ohne Zeit.", ["F8", "F10"]),
    ]


# ---------- Ungueltige Pakete ----------
def invalid_vectors():
    info = info_vectors()[0]["hex"]
    status = status_vectors()[0]["hex"]
    raw13 = ruled(0, 2, 0, 13, 12).encode().hex()
    raw1 = ruled(0, 2, 5, 1, 0).encode().hex()
    return [
        bad("info_29_bytes", "info", info[:-2], "too_short", "Info mit 29 statt 30 Byte."),
        bad("status_15_bytes", "status", status[:-2], "too_short", "Status mit 15 statt 16 Byte."),
        bad("request_empty", "request", "", "too_short", "Leerer Write auf Control."),
        bad("request_1_byte", "request", "10", "too_short", "Anfrage ohne seq."),
        bad("notify_2_bytes", "response", "1003", "too_short", "Antwort ohne Status."),
        bad("start_set_short_req", "request", "1005" + "0100e80302", "bad_params",
            "START_SET mit 5 statt 6 Byte Nutzdaten. Der Sensor antwortet mit Status 2 "
            "(start_set_invalid_param_rsp in control.json).", ["F4"]),
        bad("stream_start_short_req", "request", "200b" + "ffffff", "bad_params",
            "STREAM_START mit 3 statt 4 Byte Nutzdaten.", ["F4"]),
        bad("imu_config_short_rsp", "response", "220f00" + "a001", "bad_params",
            "Antwort OK auf IMU_CONFIG mit 2 statt 6 Byte Nutzdaten.", ["F2"]),
        bad("evt_button_no_payload", "event", "800000", "bad_params", "EVT_BUTTON ohne das Byte art.", ["F4"]),
        bad("raw_empty", "raw", "", "too_short", "Leere Notification auf Raw."),
        bad("raw_header_15_bytes", "raw", raw13[:30], "too_short", "Raw-Kopf mit 15 statt 16 Byte."),
        bad("raw_missing_sample", "raw", raw13[:-24], "too_short",
            "Kopf sagt n = 13, es folgen aber nur 12 Samples."),
        bad("raw_cut_mid_sample", "raw", raw1[:-2], "too_short", "n = 1, vom Sample fehlt das letzte Byte."),
        bad("raw_unknown_type", "raw", "02" + raw1[2:], "unknown_type",
            "Raw-Typ 0x02 ist nicht bekannt. Kein Fehler der Verbindung: Der Empfänger übergeht das Paket (Kap. 8)."),
        bad("raw_unknown_type_short", "raw", "0200", "unknown_type",
            "Unbekannter Raw-Typ mit nur 2 Byte. Der Typ wird vor der Länge geprüft, denn ein künftiger "
            "Pakettyp darf einen kürzeren Kopf haben. Der Empfänger übergeht das Paket (Kap. 8).", ["F13"]),
    ]


# ---------- GATT ----------
def gatt_file():
    uuids = [("service", p.UUID_SERVICE), ("info", p.UUID_INFO), ("control", p.UUID_CONTROL),
             ("status", p.UUID_STATUS), ("raw", p.UUID_RAW), ("rep", p.UUID_REP)]
    return dict(HEAD, **{
        "note": "UUIDs aus Kap. 2. bytes_le_hex ist dieselbe UUID mit dem niederwertigsten Byte zuerst, "
                "so steht sie im Advertising-Paket und so erwartet sie der Bluefruit-Stack. "
                "standard_uuids sind die 16-Bit-Nummern der Standarddienste aus Kap. 2.",
        "uuid_base": "12f8xxxx-742b-44aa-a26b-55083f6dbac5",
        "uuids": [{"name": n, "uuid": u, "bytes_le_hex": bytes.fromhex(u.replace("-", ""))[::-1].hex()}
                  for n, u in uuids],
        "standard_uuids": [{"name": "battery_service", "uuid16": "180f"},
                           {"name": "battery_level", "uuid16": "2a19"},
                           {"name": "device_information", "uuid16": "180a"}],
    })


def dumps(obj) -> str:
    text = json.dumps(obj, ensure_ascii=False, indent=2)
    # Zahlenlisten (ein Sample) auf eine Zeile, sonst wird ein Raw-Paket ueber 100 Zeilen lang
    text = re.sub(r"\[\s*(-?\d+(?:,\s*-?\d+)*)\s*\]", lambda m: "[" + re.sub(r"\s+", " ", m.group(1)) + "]", text)
    return text + "\n"


def build() -> dict:
    return {
        "gatt.json": dumps(gatt_file()),
        "info.json": dumps(dict(HEAD, vectors=info_vectors())),
        "status.json": dumps(dict(HEAD, vectors=status_vectors())),
        "control.json": dumps(dict(HEAD, vectors=control_vectors())),
        "raw.json": dumps(dict(HEAD, vectors=raw_vectors())),
        "invalid.json": dumps(dict(HEAD, **{
            "note": "Pakete, die ein Empfänger ablehnen oder übergehen muss. error ist der erwartete Grund.",
            "vectors": invalid_vectors()})),
    }


def main(argv) -> int:
    stale = []
    for name, text in build().items():
        path = OUT / name
        if "--check" in argv:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                stale.append(name)
        else:
            path.write_text(text, encoding="utf-8", newline="\n")
            print("geschrieben:", path.name)
    if stale:
        print("nicht aktuell:", ", ".join(stale))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
