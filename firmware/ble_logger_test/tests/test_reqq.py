"""Warteschlange der Anfragen auf Control (vbt_reqq).

Geprueft wird die Logik: Reihenfolge, Grenze fuer "beschaeftigt", Zuordnung zur Verbindung.
Dass die beiden Tasks auf dem Board sich dabei nicht in die Quere kommen, sichert der Sketch
mit kritischen Abschnitten. Das laesst sich auf dem Rechner nicht pruefen.
"""
import pytest

SLOTS = 8       # VBT_REQQ_SLOTS
FULL = 4        # VBT_REQQ_FULL


@pytest.fixture
def q(sensor):
    assert sensor.cmd("q_init") == "ok"
    return sensor


def push(q, tag, hexdata):
    return q.cmd(f"q_push {tag} {hexdata}")


def pop(q, tag):
    return q.cmd(f"q_pop {tag}")


def test_requests_come_out_in_order(q):
    assert push(q, 1, "0101") == "stored"
    assert push(q, 1, "1002" + "0100e8030200") == "stored"
    assert pop(q, 1) == "req 0101"
    assert pop(q, 1) == "req 10020100e8030200"
    assert pop(q, 1) == "none"


def test_longest_request_is_kept_whole(q):
    data = "01" + "07" + "ab" * 242                 # 244 Byte, mehr traegt eine Notification nicht
    assert push(q, 1, data) == "stored"
    assert pop(q, 1) == "req " + data


def test_fifth_waiting_request_is_answered_busy(q):
    for seq in range(FULL):
        assert push(q, 1, f"01{seq:02x}aabb") == "stored"
    assert push(q, 1, "2009ffffffff") == "busy"     # nur Opcode und seq bleiben
    for seq in range(FULL):
        assert pop(q, 1) == f"req 01{seq:02x}aabb"
    assert pop(q, 1) == "busy 2009"                 # in der Reihenfolge des Eingangs
    assert push(q, 1, "010a") == "stored"           # danach ist wieder Platz


def test_full_queue_drops_without_damage(q):
    for seq in range(SLOTS):
        push(q, 1, f"01{seq:02x}")
    assert q.cmd("q_count") == str(SLOTS)
    assert push(q, 1, "01ff") == "dropped"
    assert [pop(q, 1) for _ in range(SLOTS)] == (
        [f"req 01{seq:02x}" for seq in range(FULL)] + [f"busy 01{seq:02x}" for seq in range(FULL, SLOTS)])
    assert pop(q, 1) == "none"


def test_busy_needs_opcode_and_seq(q):
    for seq in range(FULL):
        push(q, 1, f"01{seq:02x}")
    assert push(q, 1, "01") == "dropped"            # ohne seq laesst sich nicht antworten
    assert q.cmd("q_count") == str(FULL)


def test_requests_of_an_old_connection_are_dropped(q):
    push(q, 1, "0101")
    push(q, 1, "0102")
    push(q, 2, "0103")                              # die neue Verbindung hat schon geschrieben
    assert pop(q, 2) == "req 0103"                  # die beiden alten sind weg, die neue Anfrage nicht
    assert pop(q, 2) == "none"
    assert q.cmd("q_count") == "0"


def test_request_of_a_newer_connection_waits(q):
    """loop() kennt die neue Verbindung noch nicht: Die Anfrage bleibt liegen, statt verloren zu gehen."""
    push(q, 1, "0101")
    push(q, 2, "0102")
    assert pop(q, 1) == "req 0101"
    assert pop(q, 1) == "none"
    assert q.cmd("q_count") == "1"
    assert pop(q, 2) == "req 0102"


def test_drop_after_disconnect_keeps_the_next_connection(q):
    push(q, 1, "0101")
    push(q, 2, "0102")
    q.cmd("q_drop 1")                               # Verbindung 1 ist beendet
    assert q.cmd("q_count") == "1"
    assert pop(q, 2) == "req 0102"


def test_wraps_around_many_times(q):
    for seq in range(100):
        assert push(q, 3, f"01{seq:02x}") == "stored"
        assert push(q, 3, f"02{seq:02x}") == "stored"
        assert pop(q, 3) == f"req 01{seq:02x}"
        assert pop(q, 3) == f"req 02{seq:02x}"
    assert pop(q, 3) == "none"
