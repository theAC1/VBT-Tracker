"""Bedient ein laufendes vbt_host: die Firmware-Logik als Prozess auf dem Rechner.

Was der Sensor sendet, wird mit dem Referenz-Codec aus AP1 (protocol/vbtproto.py)
dekodiert. Damit prueft jeder Test auch, dass die Firmware Pakete baut, die der
Referenz-Dekodierer versteht.
"""
from __future__ import annotations

import subprocess

import vbtproto as p

PERIOD_US = 2336            # 428 Hz, die am Board gemessene Rate (Messbericht 02.12.2026)
SETTLE_US = 200_000


def rule_sample(seq: int) -> tuple:
    """Regel der mit 'gen' erzeugten Samples, gespiegelt aus vbt_host.cpp."""
    return (seq % 1000, -(seq % 1000), 2049, (seq // 1000) % 1000, -(seq % 7), 7)


class Sensor:
    def __init__(self, exe):
        self.proc = subprocess.Popen([str(exe)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     text=True, bufsize=1)
        self.seq = 0            # naechster Zaehlerstand der gedachten HAL
        self.now = 0            # Zeit des letzten Samples in us

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=10)
        finally:
            if self.proc.poll() is None:
                self.proc.kill()

    def cmd(self, text: str) -> str:
        self.proc.stdin.write(text + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        assert line, f"vbt_host hat sich beendet bei: {text[:80]}"
        line = line.rstrip("\r\n")
        assert not line.startswith("ERR"), line
        return line

    # ---------- Aufbau ----------

    def begin(self, settle_us=SETTLE_US, pause_timeout_us=600_000_000, boot_count=7,
              device_id=0x1234ABCD, odr=416):
        assert self.cmd(f"begin 0 1 0 0 {odr} {device_id} {boot_count} {settle_us} {pause_timeout_us}") == "ok"
        self.seq = 0
        self.now = 0

    def connect(self, mtu=247):
        self.cmd(f"connect {mtu}")

    def mtu(self, mtu):
        self.cmd(f"mtu {mtu}")

    def disconnect(self):
        self.cmd("disconnect")

    # ---------- Kommandos ----------

    def req_raw(self, data: bytes, now=None):
        """Sendet Bytes auf Control. Ergebnis: (Antwortbytes oder None, Aktionen)."""
        now = self.now if now is None else now
        rsp, actions = self.cmd(f"req {now} {data.hex() or '-'}").split()
        return (None if rsp == "-" else bytes.fromhex(rsp)), int(actions)

    def req(self, opcode: int, seq: int = 1, payload: bytes = b"", now=None, **params):
        """Sendet eine Anfrage. Ergebnis: dekodierte Antwort (vbtproto.Response)."""
        data = p.make_request(opcode, seq, **params).encode() if params else bytes([opcode, seq]) + payload
        rsp, actions = self.req_raw(data, now)
        assert rsp is not None, "keine Antwort"
        out = p.decode_notify(rsp)
        assert isinstance(out, p.Response) and out.opcode == opcode and out.seq == seq
        self.last_actions = actions
        return out

    def ok(self, opcode: int, **kw):
        rsp = self.req(opcode, **kw)
        assert rsp.status == p.RSP_OK, f"Status {rsp.status} auf Opcode 0x{opcode:02x}"
        return rsp

    # ---------- IMU ----------

    def imu_wanted(self) -> bool:
        return self.cmd("imu_wanted") == "1"

    def imu_start(self):
        """Was der Sketch tut, wenn imu_wanted von 0 auf 1 geht."""
        self.seq = 0
        self.cmd(f"imu_started {self.now}")

    def gen(self, count: int, period=PERIOD_US):
        """count Samples der gedachten HAL im Abstand period. Ergebnis: (gespeichert, erster, letzter Index)."""
        t0 = self.now + period
        stored, first, last = map(int, self.cmd(f"gen {count} {self.seq} {t0} {period}").split()[1:])
        self.seq += count
        self.now = t0 + (count - 1) * period
        return stored, first, last

    def block(self, count: int, period=PERIOD_US):
        """Ein Block der HAL mit count Samples: nur das letzte hat eine gemessene Zeit. Ergebnis: gespeichert."""
        t_last = self.now + count * period
        stored = int(self.cmd(f"block {count} {self.seq} {t_last} {period}").split()[1])
        self.seq += count
        self.now = t_last
        return stored

    def lose(self, count: int, period=PERIOD_US):
        """Die HAL verliert count Samples: Zaehler und Zeit laufen weiter, nichts wird geliefert."""
        self.seq += count
        self.now += count * period

    def sample(self, values, period=PERIOD_US):
        self.now += period
        out = self.cmd(f"sample {self.seq} {self.now} " + " ".join(str(v) for v in values))
        self.seq += 1
        return int(out.split()[1]) if out.startswith("stored") else None

    # ---------- Ausgang ----------

    def raw(self):
        h = self.cmd("raw")
        return None if h == "-" else p.decode_raw(bytes.fromhex(h))

    def raw_bytes(self, commit=True):
        h = self.cmd("raw" if commit else "raw_peek")
        return None if h == "-" else bytes.fromhex(h)

    def drain(self, limit=1_000_000):
        out = self.cmd(f"drain {limit}")
        return [] if out == "-" else [p.decode_raw(bytes.fromhex(h)) for h in out.split()]

    def status(self) -> p.Status:
        return p.decode_status(bytes.fromhex(self.cmd("get_status")))

    def info(self) -> p.Info:
        return p.decode_info(bytes.fromhex(self.cmd("get_info")))

    def status_due(self, now=None) -> bool:
        return self.cmd(f"status_due {self.now if now is None else now}") == "1"

    def status_sent(self, now=None):
        self.cmd(f"status_sent {self.now if now is None else now}")

    # ---------- haeufige Ablaeufe ----------

    def start_set(self, set_id=1, stream=True, mtu=247):
        """Verbinden, Stream an, Satz starten und einschwingen lassen. Danach liegt Index 0 im Puffer."""
        self.connect(mtu)
        if stream:
            self.ok(p.OP_STREAM_START, ab_index=0xFFFFFFFF)
        self.ok(p.OP_START_SET, set_id=set_id, last_dag=1000, exercise_id=2)
        assert self.imu_wanted()
        self.imu_start()
        settle = -(-SETTLE_US // PERIOD_US)         # Samples bis zum Ende der Einschwingzeit
        stored, first, last = self.gen(settle)
        assert (stored, first, last) == (1, 0, 0)   # nur das letzte liegt nach den 200 ms
        self.seq0 = self.seq - 1                    # HAL-Zaehler von Index 0
        return self


def collect(packets) -> dict:
    """Alle Samples aus Raw-Paketen als {sample_index: Werte}. Doppelte Indizes sind ein Fehler."""
    out = {}
    for pk in packets:
        for k, values in enumerate(pk.samples):
            idx = pk.sample_index + k
            assert idx not in out, f"Index {idx} doppelt gesendet"
            out[idx] = tuple(values)
    return out
