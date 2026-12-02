"""Erkennung verlorener Samples beim Polling (vbt_cadence) gegen ein simuliertes Board.

Das Modell bildet nach, was die HAL sieht: eine IMU mit fester Periode und etwas
Zittern, eine Abfrageschleife mit zufaelliger Laufzeit, die Uhr RTC2 mit 30,5 us
Aufloesung, dazu Aussetzer der Schleife. Die Laufzeiten im Modell sind Annahmen,
auf dem echten Board wurde nichts davon gemessen.

Die Schranken unten sind an diesem Modell gemessen und mit etwas Reserve gesetzt.
Sie beschreiben, was die Erkennung kann, und was nicht:
  - laeuft die Abfrage klar schneller als die IMU, gibt es keine erfundenen Luecken
  - nach einem Aussetzer stimmen Ort und Groesse der Luecke fast immer genau. Folgen zwei
    Aussetzer direkt aufeinander, kann die Zahl um 1 danebenliegen
  - wird die Abfrage zwischen dem Lesen des Sensors und dem Zeitstempel bis 1,2 ms lang
    unterbrochen, aendert das nichts. Bei laengeren Unterbrechungen entstehen einzelne
    erfundene Verluste
  - fragt die Schleife seltener ab, als die IMU liefert, ist die Erkennung unbrauchbar.
    Das ist nicht getestet, nur im README genannt
"""
from __future__ import annotations

import random
import subprocess

import pytest

STATUS_US = 100.0      # Annahme: Lesen des Statusregisters ueber I2C
STAMP_US = 10.0        # Annahme: Zeit bis zum Zeitstempel danach
READ_US = 350.0        # Annahme: Lesen der zwoelf Datenbytes
JITTER_US = 15.0       # Annahme: Zittern der Abtastzeitpunkte der IMU
IDLE_STAMP_MAX_US = 250  # wie in hal_xiao_test.cpp
SETTLE_READS = 100     # die ersten 200 ms verwirft die Firmware ohnehin (rund 85 Samples)

FAST = (100, 600)      # Laufzeit eines Schleifendurchgangs in us, gleichverteilt
SLOW = (300, 1500)


def rtc(t_us: float) -> int:
    """Zeit wie hal_time_us: ganze Ticks von 32768 Hz, in Mikrosekunden."""
    return (int(t_us * 32768 // 1_000_000) * 15625) >> 9


def simulate(period, seconds, loop, stall_prob=0.0, stall=(0, 0), seed=1, preempt_prob=0.0, preempt=(0, 0)):
    """Liefert je gelesenem Sample (Lesezeit, Fenster, wirklich verlorene Samples davor).

    stall: Die Schleife steht zwischen zwei Abfragen. preempt: Die Abfrage wird zwischen dem
    Lesen des Statusregisters und dem Zeitstempel unterbrochen (eine andere Task, ein Interrupt).
    """
    rnd = random.Random(seed)
    jit = random.Random(seed + 1000)
    pre = random.Random(seed + 2000)
    t = 5000.0
    phase = rnd.uniform(0, period)
    k_next = int((t - phase) // period) + 1
    s_next = phase + k_next * period + jit.uniform(-JITTER_US, JITTER_US)
    last = k_next - 1
    t_idle = t
    reads = []
    end = seconds * 1e6
    while t < end:
        t += rnd.uniform(*loop)
        if stall_prob and rnd.random() < stall_prob:
            t += rnd.uniform(*stall)
        t_status = t + STATUS_US
        newest = None
        while s_next <= t_status:
            newest = k_next
            k_next += 1
            s_next = phase + k_next * period + jit.uniform(-JITTER_US, JITTER_US)
        t_stamp = t_status + STAMP_US
        if preempt_prob and pre.random() < preempt_prob:
            t_stamp += pre.uniform(*preempt)
        if newest is None:
            # wie hal_imu_poll: dauerte die Abfrage auffaellig lange, gilt die Zeit davor
            t_idle = t if rtc(t_stamp) - rtc(t) > IDLE_STAMP_MAX_US else t_stamp
            t = t_stamp - STAMP_US
            continue
        reads.append((rtc(t_stamp), rtc(t_stamp) - rtc(t_idle), newest - last - 1))
        last = newest
        t_idle = t_stamp
        t = t_stamp + READ_US
    return reads


def flatten(text):
    """Antwort von cad als Liste: verlorene Samples vor jeder Lesung, in der Reihenfolge der Lesungen.

    Ein zurueckgehaltenes Sample ("-") erscheint bei der naechsten Lesung. Haelt die letzte Lesung
    eines zurueck, ist die Liste um 1 kuerzer als die Zahl der Lesungen.
    """
    out = []
    for tok in text.split():
        if tok != "-":
            out += [int(x) for x in tok.split(",")]
    return out


def detect(host_exe, reads, odr=416):
    lines = [f"cad_reset {odr}"]
    for i in range(0, len(reads), 2000):
        lines.append("cad " + " ".join(f"{r[0]} {r[1]}" for r in reads[i:i + 2000]))
    res = subprocess.run([str(host_exe)], input="\n".join(lines) + "\n", capture_output=True, text=True, check=True)
    return flatten(" ".join(res.stdout.splitlines()[1:]))


def wrong_reads(reads, reported, skip=0):
    return [i for i, (r, x) in enumerate(zip(reads, reported)) if i >= skip and r[2] != x]


# ---------- von Hand nachrechenbare Faelle ----------
# Die IMU tastet zu den Zeiten T0 + k * P ab. Normal wird Sample k 300 us danach gelesen,
# die Abfrage 400 us davor fand noch nichts.

T0 = 10_000


def step(sensor, t, w):
    """Eine Lesung, Antwort als Text: "-" (zurueckgehalten) oder Zahlen mit Komma."""
    return sensor.cmd(f"cad {t} {w}")


def normal(sensor, k, period=2404):
    return step(sensor, T0 + k * period + 300, 400)


def test_regular_reads_report_no_loss(sensor):
    sensor.cmd("cad_reset 416")
    assert all(normal(sensor, k) == "0" for k in range(300))


def test_single_lost_sample(sensor):
    sensor.cmd("cad_reset 416")
    assert all(normal(sensor, k) == "0" for k in range(100))
    # Sample 100 wurde verpasst, die Schleife war aber gleich wieder da: eindeutige Lesung
    assert normal(sensor, 101) == "1"
    assert normal(sensor, 102) == "0"


@pytest.mark.parametrize("lost", [1, 2, 5, 40, 416, 4160])
def test_pause_ending_just_after_a_sample(sensor, lost):
    sensor.cmd("cad_reset 416")
    for k in range(100):
        normal(sensor, k)
    # Die Schleife stand. Gelesen wird Sample 99 + lost + 1, 50 us nachdem es entstand.
    a = 100 + lost
    t = T0 + a * 2404 + 50
    assert step(sensor, t, t - (T0 + 99 * 2404 + 300)) == "-"       # wird zurueckgehalten
    assert normal(sensor, a + 1) == f"{lost},0"                     # Luecke vor dem zurueckgehaltenen
    assert normal(sensor, a + 2) == "0"


@pytest.mark.parametrize("lost", [1, 2, 5, 40, 416, 4160])
def test_pause_ending_just_before_a_sample(sensor, lost):
    sensor.cmd("cad_reset 416")
    for k in range(100):
        normal(sensor, k)
    # Gelesen wird Sample 99 + lost + 1, 50 us bevor das naechste entsteht. Der Zeit nach
    # sieht das fast gleich aus wie der Fall oben, es ist aber ein Sample frueher.
    a = 100 + lost
    t = T0 + (a + 1) * 2404 - 50
    assert step(sensor, t, t - (T0 + 99 * 2404 + 300)) == "-"
    # das naechste Sample liegt sofort bereit: keine Abfrage ohne Daten dazwischen
    assert step(sensor, T0 + (a + 1) * 2404 + 300, 350) == f"{lost},0"
    assert normal(sensor, a + 2) == "0"


def test_two_pauses_in_a_row_use_the_rule_of_thumb(sensor):
    sensor.cmd("cad_reset 416")
    for k in range(100):
        normal(sensor, k)
    t1 = T0 + 110 * 2404 + 1200                  # Sample 110 gelesen, 10 verloren
    assert step(sensor, t1, t1 - (T0 + 99 * 2404 + 300)) == "-"
    t2 = T0 + 130 * 2404 + 1200                  # gleich die naechste Pause: Sample 130, 19 verloren
    assert step(sensor, t2, t2 - t1) == "10"     # das erste wird jetzt nach der Faustregel eingeordnet
    assert normal(sensor, 131) == "19,0"


def test_real_rate_is_tracked(sensor):
    # Das Board lief mit 428 Hz statt 416 Hz (Periode 2336 us statt 2404 us)
    sensor.cmd("cad_reset 416")
    assert all(normal(sensor, k, 2336) == "0" for k in range(2000))
    t = T0 + 2049 * 2336 + 1000                  # 50 Perioden Pause, mit der Nennperiode waeren es 48,6
    assert step(sensor, t, t - (T0 + 1999 * 2336 + 300)) == "-"
    assert normal(sensor, 2050, 2336) == "49,0"


def test_reset_starts_again(sensor):
    sensor.cmd("cad_reset 416")
    normal(sensor, 0)
    t = T0 + 5 * 2404 + 900
    assert step(sensor, t, t - T0) == "-"
    sensor.cmd("cad_reset 416")                   # verwirft auch das zurueckgehaltene Sample
    assert step(sensor, 90_000_000, 400) == "0"   # erstes Sample nach dem Neustart, keine Luecke


def test_time_beyond_32_bit(sensor):
    sensor.cmd("cad_reset 416")
    base = (1 << 32) - 50 * 2404
    assert all(step(sensor, base + k * 2404 + 300, 400) == "0" for k in range(100))


# ---------- simuliertes Board ----------

@pytest.mark.parametrize("period", [2185, 2273, 2336, 2404, 2500, 2630, 2671])
@pytest.mark.parametrize("seed", [1, 2])
def test_fast_polling_never_invents_a_gap(host_exe, period, seed):
    # Nennperiode 2404 us, Rate bis 10 % daneben (2185 bis 2671 us). Die Schleife fragt alle
    # 100 bis 600 us ab.
    reads = simulate(period, 30, FAST, seed=seed)
    assert sum(r[2] for r in reads) == 0
    reported = detect(host_exe, reads)
    assert len(reported) == len(reads)            # nichts wurde zurueckgehalten
    assert wrong_reads(reads, reported) == []


@pytest.mark.parametrize("period", [2336, 2404])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_slower_polling_at_the_real_rate(host_exe, period, seed):
    # Schleife 300 bis 1500 us: manche Abfragen liegen schon fast eine Periode auseinander
    reads = simulate(period, 30, SLOW, seed=seed)
    assert wrong_reads(reads, detect(host_exe, reads), skip=SETTLE_READS) == []


@pytest.mark.parametrize("period", [2180, 2273, 2500, 2630])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_slower_polling_off_nominal_settles(host_exe, period, seed):
    # Weit neben der Nennrate braucht die geschaetzte Periode laenger, danach ist Ruhe
    reads = simulate(period, 30, SLOW, seed=seed)
    assert wrong_reads(reads, detect(host_exe, reads), skip=1000) == []


STALLS = {
    "kurz": dict(stall_prob=0.01, stall=(1000, 5000)),
    "mittel": dict(stall_prob=0.002, stall=(3000, 40000)),
    "lang": dict(stall_prob=0.0005, stall=(90000, 110000)),
    "sekunde": dict(stall_prob=0.00005, stall=(900000, 1100000)),
}


@pytest.mark.parametrize("period", [2336, 2404])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_short_preemption_after_the_sensor_read_changes_nothing(host_exe, period, seed):
    # 1 % der Abfragen werden nach dem Lesen des Statusregisters 0,6 bis 1,2 ms lang unterbrochen
    reads = simulate(period, 60, FAST, seed=seed, preempt_prob=0.01, preempt=(600, 1200))
    assert sum(r[2] for r in reads) == 0
    assert wrong_reads(reads, detect(host_exe, reads)) == []


@pytest.mark.parametrize("period", [2336, 2404])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_long_preemption_after_the_sensor_read_is_a_known_limit(host_exe, period, seed):
    # Unterbrechungen von 1,2 bis 2 ms: Dabei gehen wirklich Samples verloren (hier 4 bis 10 in
    # 60 s), gemeldet werden bis 5 mehr. Gemessen, mit Reserve. Kein Soll, sondern die Grenze.
    reads = simulate(period, 60, FAST, seed=seed, preempt_prob=0.01, preempt=(1200, 2000))
    reported = detect(host_exe, reads)
    true_lost = sum(r[2] for r in reads)
    assert true_lost <= sum(reported) <= true_lost + 8


@pytest.mark.parametrize("period", [2336, 2404, 2671])
@pytest.mark.parametrize("name", list(STALLS))
@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_stalls_are_counted(host_exe, period, name, seed):
    reads = simulate(period, 120, FAST, seed=seed * period, **STALLS[name])
    reported = detect(host_exe, reads)
    assert len(reads) - len(reported) in (0, 1)   # hoechstens das letzte ist noch zurueckgehalten
    events = sum(1 for r in reads if r[2])
    assert events >= 5
    wrong = wrong_reads(reads, reported)
    # Gemessen: in diesen 60 Laeufen mit zusammen rund 23000 Luecken sind 6 Lesungen falsch
    # eingeordnet, nie mehr als 2 in einem Lauf, jede um genau 1 daneben.
    assert len(wrong) <= 3
    assert all(abs(reads[i][2] - reported[i]) == 1 for i in wrong)
    # sample_index laeuft dem wahren Zaehler der IMU nie mehr als 2 davon oder hinterher
    drift, worst = 0, 0
    for r, x in zip(reads, reported):
        drift += x - r[2]
        worst = max(worst, abs(drift))
    assert worst <= 2
