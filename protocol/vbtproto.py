"""Referenz fuer das BLE-Protokoll VBT Tracker v0.2.

Kodiert und dekodiert alle Pakete aus docs/02_software/ble-protokoll.md:
Info, Status, Control (Anfrage, Antwort, Ereignis) und Raw. Nur Standardbibliothek.

Diese Datei legt das Protokoll nicht fest, sie setzt es um. Wo das Protokoll eine Luecke
hat, steht hier eine Annahme mit Nummer (F2, F3, ...). Die Liste dazu steht in
docs/02_software/status-bauagent.md unter "Fragen zum Protokoll". Das Rep-Paket
(Kap. 4.5, Entwurf fuer M4) ist nicht umgesetzt.

Auf der Kommandozeile (z. B. fuer Bytes aus nRF Connect):

    python vbtproto.py raw 01-00-01-00-...
    python vbtproto.py status 0108000000000000000000007f00
"""
from __future__ import annotations

import json
import struct
import sys
from dataclasses import asdict, dataclass

PROTO_MAJOR = 0
PROTO_MINOR = 2

# ---------- Kap. 2: GATT ----------
UUID_BASE = "12f8{:04x}-742b-44aa-a26b-55083f6dbac5"
UUID_SERVICE = UUID_BASE.format(0x0001)
UUID_INFO = UUID_BASE.format(0x0002)
UUID_CONTROL = UUID_BASE.format(0x0003)
UUID_STATUS = UUID_BASE.format(0x0004)
UUID_RAW = UUID_BASE.format(0x0005)
UUID_REP = UUID_BASE.format(0x0006)       # reserviert bis M4, hier nicht umgesetzt

# ---------- Kap. 4.1: Info ----------
INFO_SIZE = 30
CAP_RAW_STREAM = 1 << 0
CAP_REPLAY = 1 << 1
CAP_SENSOR_REPS = 1 << 2
CAP_FLASH_LOG = 1 << 3
CAP_OTA = 1 << 4
CAP_TEMPERATURE = 1 << 5
CAP_NAMES = {0: "RAW_STREAM", 1: "REPLAY", 2: "SENSOR_REPS", 3: "FLASH_LOG", 4: "OTA", 5: "TEMPERATURE"}

# ---------- Kap. 4.2: Status ----------
STATUS_SIZE = 16
STATE_IDLE = 0
STATE_SET = 1
STATE_PAUSE = 2
STATE_DFU_READY = 4
STATE_ERROR = 255
STATE_NAMES = {0: "IDLE", 1: "SET", 2: "PAUSE", 4: "DFU_READY", 255: "ERROR"}

ST_STREAM_ACTIVE = 1 << 0
ST_REPLAY_RUNNING = 1 << 1
ST_CHARGING = 1 << 2
ST_USB_PRESENT = 1 << 3
ST_IMU_SATURATED = 1 << 4
ST_BUFFER_OVERWRITTEN = 1 << 5
ST_TIME_SET = 1 << 6
STATUS_FLAG_NAMES = {0: "STREAM_ACTIVE", 1: "REPLAY_RUNNING", 2: "CHARGING", 3: "USB_PRESENT",
                     4: "IMU_SATURATED", 5: "BUFFER_OVERWRITTEN", 6: "TIME_SET"}
TEMP_UNAVAILABLE = 127

# ---------- Kap. 4.3: Control ----------
RSP_OK = 0
RSP_UNKNOWN_OPCODE = 1
RSP_INVALID_PARAM = 2
RSP_NOT_ALLOWED = 3
RSP_BUSY = 4
RSP_NOT_SUPPORTED = 5
RSP_MTU_TOO_SMALL = 6
RSP_HARDWARE_ERROR = 7
RSP_NAMES = {0: "OK", 1: "UNKNOWN_OPCODE", 2: "INVALID_PARAM", 3: "NOT_ALLOWED", 4: "BUSY",
             5: "NOT_SUPPORTED", 6: "MTU_TOO_SMALL", 7: "HARDWARE_ERROR"}

OP_PING = 0x01
OP_SET_TIME = 0x02
OP_START_SET = 0x10
OP_STOP_SET = 0x11
OP_END_SESSION = 0x12
OP_SET_LOAD = 0x13
OP_STREAM_START = 0x20
OP_STREAM_STOP = 0x21
OP_IMU_CONFIG = 0x22
OP_CAL_WRITE = 0x30
OP_CAL_READ = 0x31
OP_IDENTIFY = 0x40
OP_ENTER_DFU = 0x50
OP_REBOOT = 0x51
OP_REP_REPLAY = 0x60
EVT_BUTTON = 0x80
OPCODE_NAMES = {
    0x01: "PING", 0x02: "SET_TIME", 0x10: "START_SET", 0x11: "STOP_SET", 0x12: "END_SESSION",
    0x13: "SET_LOAD", 0x20: "STREAM_START", 0x21: "STREAM_STOP", 0x22: "IMU_CONFIG",
    0x30: "CAL_WRITE", 0x31: "CAL_READ", 0x40: "IDENTIFY", 0x50: "ENTER_DFU", 0x51: "REBOOT",
    0x60: "REP_REPLAY", 0x80: "EVT_BUTTON",
}
EVENT_OPCODE_MIN = 0x80           # F3: ab hier ist ein Notify auf Control immer ein Ereignis
STREAM_LIVE_ONLY = 0xFFFFFFFF     # ab_index von STREAM_START: nur live
BUTTON_SHORT = 1
BUTTON_LONG = 2

# Nutzdaten als (struct-Format, Feldnamen). "x" ist ein reserviertes Byte: wird als 0
# geschrieben und beim Lesen uebergangen. Opcodes ohne Eintrag haben keine benannten Felder.
_REQUEST_PARAMS = {
    OP_SET_TIME: ("<I", ("unix_s",)),
    OP_START_SET: ("<HHBx", ("set_id", "last_dag", "exercise_id")),
    OP_SET_LOAD: ("<H", ("last_dag",)),
    OP_STREAM_START: ("<I", ("ab_index",)),
    OP_IMU_CONFIG: ("<HBxH", ("odr_hz", "acc_range_g", "gyro_range_dps")),
    OP_REP_REPLAY: ("<H", ("set_id",)),
}
# F2: Das Protokoll nennt fuer die Antwort auf IMU_CONFIG nur "die tatsaechlich gesetzten
# Werte". Annahme: gleicher Aufbau wie die Anfrage. Alle anderen Antworten ausser PING
# tragen keine Nutzdaten.
_RESPONSE_PARAMS = {OP_IMU_CONFIG: _REQUEST_PARAMS[OP_IMU_CONFIG]}
_EVENT_PARAMS = {EVT_BUTTON: ("<B", ("art",))}

# ---------- Kap. 4.4: Raw ----------
RAW_TYPE_IMU6 = 0x01
RAW_HEADER_SIZE = 16
SAMPLE_SIZE = 12
ATT_OVERHEAD = 3                  # Opcode und Handle einer Notification
RAW_REPLAY = 1 << 0
RAW_GAP = 1 << 1
RAW_LAST = 1 << 2
RAW_SAT = 1 << 3
RAW_FLAG_NAMES = {0: "REPLAY", 1: "GAP", 2: "LAST", 3: "SAT"}
T_OFF_NONE = 0xFF                 # dieses Paket traegt keine Zeit
# F9: Die Schwelle steht nicht im Protokoll, sondern im Auftrag an den Bau-Agenten:
# Der Kreisel klemmt bei 32764, als Anschlag gilt jeder Betrag ab 32700. Annahme: Das
# gilt fuer alle sechs Achsen, also auch fuer die Beschleunigung.
SAT_THRESHOLD = 32700

_INFO = struct.Struct("<6BHffIIHHH")
_STATUS = struct.Struct("<BBHIIHbB")
_RAW_HEAD = struct.Struct("<BBHIIBB2x")
assert _INFO.size == INFO_SIZE and _STATUS.size == STATUS_SIZE and _RAW_HEAD.size == RAW_HEADER_SIZE


class ProtocolError(ValueError):
    """code beim Dekodieren: too_short, unknown_type, bad_params.
    Nur beim Kodieren: out_of_range, bad_t_off."""

    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code


def _pack(st: struct.Struct, *values) -> bytes:
    try:
        return st.pack(*values)
    except (struct.error, OverflowError) as e:
        raise ProtocolError("out_of_range", str(e)) from None


def _need(data: bytes, size: int, what: str) -> None:
    if len(data) < size:
        raise ProtocolError("too_short", f"{what}: {len(data)} Byte, mindestens {size}")


def flag_names(value: int, names: dict) -> list:
    """Namen der gesetzten, bekannten Bits. Unbekannte Bits werden uebergangen (Kap. 8)."""
    return [name for bit, name in sorted(names.items()) if value >> bit & 1]


# ---------- Info ----------
@dataclass(frozen=True)
class Info:
    proto_major: int
    proto_minor: int
    fw_major: int
    fw_minor: int
    fw_patch: int
    hw_rev: int
    odr_hz: int
    acc_g_per_lsb: float
    gyro_dps_per_lsb: float
    caps: int
    device_id: int
    buf_samples: int
    att_mtu: int
    boot_count: int

    def encode(self) -> bytes:
        return _pack(_INFO, *asdict(self).values())


def decode_info(data: bytes) -> Info:
    """Zusaetzliche Bytes am Ende werden ignoriert (Kap. 8)."""
    _need(data, INFO_SIZE, "Info")
    return Info(*_INFO.unpack_from(data))


# ---------- Status ----------
@dataclass(frozen=True)
class Status:
    state: int
    flags: int
    set_id: int
    idx_head: int
    idx_tail: int
    batt_mv: int
    temp_c: int
    error: int

    def encode(self) -> bytes:
        return _pack(_STATUS, *asdict(self).values())


def decode_status(data: bytes) -> Status:
    _need(data, STATUS_SIZE, "Status")
    return Status(*_STATUS.unpack_from(data))


# ---------- Control ----------
@dataclass(frozen=True)
class Request:
    opcode: int
    seq: int
    payload: bytes = b""

    def encode(self) -> bytes:
        return _pack(struct.Struct("<BB"), self.opcode, self.seq) + self.payload


@dataclass(frozen=True)
class Response:
    opcode: int
    seq: int
    status: int
    payload: bytes = b""

    def encode(self) -> bytes:
        return _pack(struct.Struct("<BBB"), self.opcode, self.seq, self.status) + self.payload


@dataclass(frozen=True)
class Event:
    opcode: int
    payload: bytes = b""

    def encode(self) -> bytes:
        if not EVENT_OPCODE_MIN <= self.opcode <= 0xFF:
            raise ProtocolError("out_of_range", "Ereignis-Opcode liegt zwischen 0x80 und 0xFF")
        return bytes([self.opcode, 0, 0]) + self.payload


def decode_request(data: bytes) -> Request:
    """Richtung App an Sensor (Write auf Control)."""
    _need(data, 2, "Anfrage")
    return Request(data[0], data[1], bytes(data[2:]))


def decode_notify(data: bytes):
    """Richtung Sensor an App (Notify auf Control): Antwort oder Ereignis.

    F3: Opcode ab 0x80 heisst Ereignis. Die Bytes 1 und 2 sind dann reserviert und
    werden ignoriert."""
    _need(data, 3, "Antwort oder Ereignis")
    if data[0] >= EVENT_OPCODE_MIN:
        return Event(data[0], bytes(data[3:]))
    return Response(data[0], data[1], data[2], bytes(data[3:]))


def _pack_params(table: dict, opcode: int, params: dict) -> bytes:
    if opcode not in table:
        if params:
            raise ProtocolError("bad_params", f"Opcode 0x{opcode:02x} hat keine benannten Felder")
        return b""
    fmt, names = table[opcode]
    if set(params) != set(names):
        raise ProtocolError("bad_params", f"Opcode 0x{opcode:02x} erwartet {names}")
    return _pack(struct.Struct(fmt), *(params[n] for n in names))


def _unpack_params(table: dict, opcode: int, payload: bytes) -> dict:
    """F4: zu kurze Nutzdaten sind ein Fehler, ueberzaehlige Bytes werden ignoriert (Kap. 8)."""
    if opcode not in table:
        return {}
    fmt, names = table[opcode]
    st = struct.Struct(fmt)
    if len(payload) < st.size:
        raise ProtocolError("bad_params", f"Opcode 0x{opcode:02x}: {len(payload)} Byte, mindestens {st.size}")
    return dict(zip(names, st.unpack_from(payload)))


def make_request(opcode: int, seq: int, **params) -> Request:
    """Anfrage mit benannten Feldern. PING: Request(OP_PING, seq, nutzdaten)."""
    return Request(opcode, seq, _pack_params(_REQUEST_PARAMS, opcode, params))


def make_response(opcode: int, seq: int, status: int = RSP_OK, **params) -> Response:
    """Antwort. PING: Response(OP_PING, seq, RSP_OK, nutzdaten der Anfrage).
    Benannte Felder gibt es nur bei Status OK, eine Fehlerantwort hat keine Nutzdaten (F2)."""
    if status != RSP_OK:
        if params:
            raise ProtocolError("bad_params", "eine Fehlerantwort hat keine Nutzdaten")
        return Response(opcode, seq, status)
    return Response(opcode, seq, status, _pack_params(_RESPONSE_PARAMS, opcode, params))


def make_event(opcode: int, **params) -> Event:
    return Event(opcode, _pack_params(_EVENT_PARAMS, opcode, params))


def request_params(req: Request) -> dict:
    return _unpack_params(_REQUEST_PARAMS, req.opcode, req.payload)


def response_params(rsp: Response) -> dict:
    """Benannte Felder gibt es nur bei Status OK."""
    if rsp.status != RSP_OK:
        return {}
    return _unpack_params(_RESPONSE_PARAMS, rsp.opcode, rsp.payload)


def event_params(evt: Event) -> dict:
    return _unpack_params(_EVENT_PARAMS, evt.opcode, evt.payload)


# ---------- Raw ----------
@dataclass(frozen=True)
class RawPacket:
    flags: int
    set_id: int
    sample_index: int             # Index des ersten Samples im Paket
    t_us: int                     # Zeit des Samples sample_index + t_off, untere 32 Bit
    t_off: int                    # 0xFF: keine Zeit
    samples: tuple                # n mal (ax, ay, az, gx, gy, gz)
    type: int = RAW_TYPE_IMU6

    @property
    def n(self) -> int:
        return len(self.samples)

    def encode(self) -> bytes:
        n = len(self.samples)
        if n > 255:
            raise ProtocolError("out_of_range", "n ist ein u8")
        if self.t_off != T_OFF_NONE and self.t_off >= n:
            raise ProtocolError("bad_t_off", f"t_off {self.t_off} bei n {n}")
        if any(len(s) != 6 for s in self.samples):
            raise ProtocolError("out_of_range", "ein Sample hat 6 Werte")
        head = _pack(_RAW_HEAD, self.type, self.flags, self.set_id, self.sample_index,
                     self.t_us, self.t_off, n)
        flat = [v for s in self.samples for v in s]
        return head + _pack(struct.Struct(f"<{len(flat)}h"), *flat)

    def time_anchor(self):
        """(Index, t_us) des Samples, zu dem die Zeit gehoert, oder None.
        F10: Zeigt t_off hinter das Paket, traegt es keine brauchbare Zeit."""
        if self.t_off >= len(self.samples):
            return None
        return self.sample_index + self.t_off, self.t_us


def decode_raw(data: bytes) -> RawPacket:
    """Unbekannter Pakettyp: ProtocolError mit code unknown_type, der Empfaenger
    uebergeht das Paket (Kap. 8). Zusaetzliche Bytes am Ende werden ignoriert.
    F8: n = 0 ist zulaessig. F10: Ein t_off von n bis 0xFE ist nicht festgelegt. Die
    Samples bleiben gueltig, nur die Zeit entfaellt (siehe time_anchor)."""
    _need(data, 1, "Raw")
    if data[0] != RAW_TYPE_IMU6:            # vor der Laenge: ein neuer Typ darf kuerzer sein
        raise ProtocolError("unknown_type", f"Raw-Typ 0x{data[0]:02x}")
    _need(data, RAW_HEADER_SIZE, "Raw-Kopf")
    typ, flags, set_id, sample_index, t_us, t_off, n = _RAW_HEAD.unpack_from(data)
    _need(data, RAW_HEADER_SIZE + n * SAMPLE_SIZE, f"Raw mit n = {n}")
    flat = struct.unpack_from(f"<{6 * n}h", data, RAW_HEADER_SIZE)
    samples = tuple(tuple(flat[i:i + 6]) for i in range(0, 6 * n, 6))
    return RawPacket(flags, set_id, sample_index, t_us, t_off, samples, typ)


def samples_per_packet(att_mtu: int) -> int:
    """Kap. 7: (MTU - 3 - 16) / 12, abgerundet. Unter MTU 31 passt kein Sample."""
    return max(0, min(255, (att_mtu - ATT_OVERHEAD - RAW_HEADER_SIZE) // SAMPLE_SIZE))


def is_saturated(samples) -> bool:
    """Wert fuer das Flag SAT: mindestens ein Rohwert mit Betrag ab SAT_THRESHOLD (F9)."""
    return any(abs(v) >= SAT_THRESHOLD for s in samples for v in s)


# ---------- Bruecke zu den Testvektoren (protocol/testvectors/*.json) ----------
KINDS = ("info", "status", "request", "response", "event", "raw")


def decode(kind: str, data: bytes):
    if kind == "info":
        return decode_info(data)
    if kind == "status":
        return decode_status(data)
    if kind == "request":
        return decode_request(data)
    if kind == "raw":
        return decode_raw(data)
    if kind in ("response", "event", "notify"):
        obj = decode_notify(data)
        if kind == "response" and not isinstance(obj, Response):
            raise ProtocolError("unknown_type", "Opcode ab 0x80 ist ein Ereignis, keine Antwort")
        if kind == "event" and not isinstance(obj, Event):
            raise ProtocolError("unknown_type", "Opcode unter 0x80 ist eine Antwort, kein Ereignis")
        return obj
    raise ValueError(f"unbekannte Paketart {kind}")


def to_fields(obj) -> dict:
    """Dekodierte Felder so, wie sie in den Testvektoren unter "fields" stehen."""
    if isinstance(obj, (Info, Status)):
        return asdict(obj)
    if isinstance(obj, Request):
        return {"opcode": obj.opcode, "seq": obj.seq, "payload_hex": obj.payload.hex(),
                "params": request_params(obj)}
    if isinstance(obj, Response):
        return {"opcode": obj.opcode, "seq": obj.seq, "status": obj.status,
                "payload_hex": obj.payload.hex(), "params": response_params(obj)}
    if isinstance(obj, Event):
        return {"opcode": obj.opcode, "payload_hex": obj.payload.hex(), "params": event_params(obj)}
    if isinstance(obj, RawPacket):
        return {"type": obj.type, "flags": obj.flags, "set_id": obj.set_id,
                "sample_index": obj.sample_index, "t_us": obj.t_us, "t_off": obj.t_off,
                "n": obj.n, "samples": [list(s) for s in obj.samples]}
    raise TypeError(type(obj).__name__)


def from_fields(kind: str, f: dict):
    if kind == "info":
        return Info(**f)
    if kind == "status":
        return Status(**f)
    if kind == "request":
        return Request(f["opcode"], f["seq"], bytes.fromhex(f["payload_hex"]))
    if kind == "response":
        return Response(f["opcode"], f["seq"], f["status"], bytes.fromhex(f["payload_hex"]))
    if kind == "event":
        return Event(f["opcode"], bytes.fromhex(f["payload_hex"]))
    if kind == "raw":
        return RawPacket(f["flags"], f["set_id"], f["sample_index"], f["t_us"], f["t_off"],
                         tuple(tuple(s) for s in f["samples"]), f["type"])
    raise ValueError(f"unbekannte Paketart {kind}")


def symbols(obj) -> dict:
    """Namen zu den Zahlen. Unbekannte Werte: None bei Einzelwerten, bei Bits uebergangen."""
    if isinstance(obj, Info):
        return {"caps": flag_names(obj.caps, CAP_NAMES)}
    if isinstance(obj, Status):
        return {"state": STATE_NAMES.get(obj.state), "flags": flag_names(obj.flags, STATUS_FLAG_NAMES)}
    if isinstance(obj, Response):
        return {"opcode": OPCODE_NAMES.get(obj.opcode), "status": RSP_NAMES.get(obj.status)}
    if isinstance(obj, (Request, Event)):
        return {"opcode": OPCODE_NAMES.get(obj.opcode)}
    if isinstance(obj, RawPacket):
        return {"flags": flag_names(obj.flags, RAW_FLAG_NAMES)}
    raise TypeError(type(obj).__name__)


def parse_hex(text: str) -> bytes:
    """Hex mit oder ohne Trenner (Leerzeichen, Bindestrich, Doppelpunkt, 0x)."""
    for sep in ("0x", "0X", "-", ":", ",", " ", "\t", "\n"):
        text = text.replace(sep, "")
    return bytes.fromhex(text)


def main(argv) -> int:
    if len(argv) < 2 or argv[0] not in KINDS + ("notify",):
        print("Aufruf: python vbtproto.py <" + "|".join(KINDS + ("notify",)) + "> <hex>")
        return 2
    try:
        obj = decode(argv[0], parse_hex("".join(argv[1:])))
        print(json.dumps({"fields": to_fields(obj), "symbols": symbols(obj)}, indent=2))
    except ValueError as e:                 # auch kaputtes Hex
        print(f"Fehler: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
