"""Gefuehrte Lagen-Aufnahme: erkennt live, ob der Sensor ruhig liegt, zaehlt die Haltezeit
und nimmt eine Lage erst an, wenn sie sich deutlich von den bisherigen unterscheidet.

Reine Logik ohne Ein- und Ausgabe, damit sie mit simulierten Daten testbar ist.
Schwellen sind Startwerte aus der ersten Aufnahme (Rauschen 1.3 bis 1.6 mg und
0.05 bis 0.14 dps), keine belegten Grenzwerte.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

import numpy as np


@dataclass
class Lage:
    k: int
    acc_g: np.ndarray           # Mittel der Beschleunigung in g
    gyro_dps: np.ndarray        # Mittel der Drehrate in dps
    n: int
    t0_us: int
    t1_us: int


@dataclass
class LagenGuide:
    acc_g_per_lsb: float
    gyro_dps_per_lsb: float
    odr_hz: float
    n_target: int = 6
    hold_s: float = 5.0
    win_s: float = 0.5
    gyro_std_dps: float = 0.6
    acc_std_mg: float = 10.0
    drift_deg: float = 1.5          # Lage darf waehrend der Haltezeit nicht wandern
    min_angle_deg: float = 30.0     # Mindestabstand zu schon erfassten Lagen
    lagen: list = field(default_factory=list)
    state: str = "bewegt"           # bewegt | ruhig | fertig_warten | doppelt | fertig
    progress: float = 0.0

    def __post_init__(self):
        self._win = deque(maxlen=max(8, int(self.win_s * self.odr_hz)))
        self._step = max(1, int(self.odr_hz // 40))
        self._i = 0
        self._still = False
        self._reset_acc()

    def _reset_acc(self):
        self._sum = np.zeros(6)
        self._n = 0
        self._t0 = None
        self.progress = 0.0

    @staticmethod
    def _angle(a, b):
        c = float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))
        return float(np.degrees(np.arccos(max(-1.0, min(1.0, c)))))

    def _window_still(self):
        if len(self._win) < self._win.maxlen:
            return False
        w = np.array(self._win, float)
        acc_std = w[:, 0:3].std(axis=0) * self.acc_g_per_lsb * 1e3
        gyro_std = w[:, 3:6].std(axis=0) * self.gyro_dps_per_lsb
        return bool(np.all(acc_std < self.acc_std_mg) and np.all(gyro_std < self.gyro_std_dps))

    def feed(self, t_us, row):
        """Ein Sample (6 Rohwerte). Gibt eine Liste von Ereignissen zurueck:
        ("ruhig",), ("neu_zaehlen",), ("angenommen", Lage), ("doppelt", winkel), ("bewegt",), ("fertig",)"""
        ev = []
        if self.state == "fertig":
            return ev
        self._win.append(row)
        self._i += 1
        if self._i % self._step == 0:
            self._still = self._window_still()
        still = self._still

        if self.state in ("fertig_warten", "doppelt"):
            if not still:
                self.state = "bewegt"
                ev.append(("bewegt",))
            return ev

        if self.state == "bewegt":
            if still:
                self.state = "ruhig"
                self._reset_acc()
                self._t0 = t_us
                ev.append(("ruhig",))
            return ev

        # state == "ruhig"
        if not still:
            self.state = "bewegt"
            self._reset_acc()
            ev.append(("neu_zaehlen",))
            return ev
        r = np.asarray(row, float)
        if self._n > 20:
            cur = np.array(self._win, float)[:, 0:3].mean(axis=0)
            if self._angle(cur, self._sum[0:3] / self._n) > self.drift_deg:
                self._reset_acc()
                self._t0 = t_us
                ev.append(("neu_zaehlen",))
                return ev
        self._sum += r
        self._n += 1
        self.progress = min(1.0, (t_us - self._t0) * 1e-6 / self.hold_s)
        if self.progress >= 1.0:
            m = self._sum / self._n
            acc_g = m[0:3] * self.acc_g_per_lsb
            for l in self.lagen:
                ang = self._angle(acc_g, l.acc_g)
                if ang < self.min_angle_deg:
                    self.state = "doppelt"
                    self._reset_acc()
                    ev.append(("doppelt", ang))
                    return ev
            lage = Lage(len(self.lagen) + 1, acc_g, m[3:6] * self.gyro_dps_per_lsb, self._n, self._t0, t_us)
            self.lagen.append(lage)
            ev.append(("angenommen", lage))
            self._reset_acc()
            if len(self.lagen) >= self.n_target:
                self.state = "fertig"
                ev.append(("fertig",))
            else:
                self.state = "fertig_warten"
        return ev

    def coverage(self):
        """Welche der sechs Achsrichtungen (Chip-Achsen) zeigt in einer erfassten Lage nach oben
        (innerhalb 45 Grad)."""
        names = ["+X", "-X", "+Y", "-Y", "+Z", "-Z"]
        dirs = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], float)
        out = {}
        for name, d in zip(names, dirs):
            out[name] = any(self._angle(l.acc_g, d) < 45.0 for l in self.lagen)
        return out


@dataclass
class HubGuide:
    """Fuehrung fuer den Hub-Test: abwechselnd ruhig liegen (unten, oben, unten, ...) und
    bewegen. Zaehlt eine Ruhephase erst, wenn hold_s am Stueck ruhig gelegen wurde.
    Die Fuehrung weiss nicht, wo der Sensor liegt. Sie zaehlt nur Ruhe und Bewegung, die
    Auswertung danach bestimmt Richtung und Weg."""
    acc_g_per_lsb: float
    gyro_dps_per_lsb: float
    odr_hz: float
    n_reps: int = 5
    hold_s: float = 2.0
    hold_ends_s: float = 3.0        # erste und letzte Ruhephase laenger
    win_s: float = 0.5
    gyro_std_dps: float = 0.6
    acc_std_mg: float = 10.0
    state: str = "bewegt"           # bewegt | ruhig | bereit | fertig
    k: int = 0                      # Zahl der abgeschlossenen Ruhephasen
    progress: float = 0.0

    def __post_init__(self):
        self._win = deque(maxlen=max(8, int(self.win_s * self.odr_hz)))
        self._step = max(1, int(self.odr_hz // 40))
        self._i = 0
        self._still = False
        self._t0 = None

    @property
    def n_rests(self):
        return 2 * self.n_reps + 1

    def need(self):
        return self.hold_ends_s if self.k in (0, self.n_rests - 1) else self.hold_s

    def _window_still(self):
        if len(self._win) < self._win.maxlen:
            return False
        w = np.array(self._win, float)
        acc_std = w[:, 0:3].std(axis=0) * self.acc_g_per_lsb * 1e3
        gyro_std = w[:, 3:6].std(axis=0) * self.gyro_dps_per_lsb
        return bool(np.all(acc_std < self.acc_std_mg) and np.all(gyro_std < self.gyro_std_dps))

    def feed(self, t_us, row):
        """Ereignisse: ("ruhig",), ("neu_zaehlen",), ("bereit", k, "heben"|"senken"), ("unterwegs",), ("fertig",)"""
        ev = []
        if self.state == "fertig":
            return ev
        self._win.append(row)
        self._i += 1
        if self._i % self._step == 0:
            self._still = self._window_still()
        still = self._still
        if self.state == "bereit":
            if not still:
                self.state = "bewegt"
                ev.append(("unterwegs",))
            return ev
        if self.state == "bewegt":
            if still:
                self.state = "ruhig"
                self._t0 = t_us
                self.progress = 0.0
                ev.append(("ruhig",))
            return ev
        if not still:                                   # ruhig, aber zu frueh bewegt
            self.state = "bewegt"
            self.progress = 0.0
            ev.append(("neu_zaehlen",))
            return ev
        self.progress = min(1.0, (t_us - self._t0) * 1e-6 / self.need())
        if self.progress >= 1.0:
            self.k += 1
            self.progress = 0.0
            if self.k >= self.n_rests:
                self.state = "fertig"
                ev.append(("fertig",))
            else:
                self.state = "bereit"
                ev.append(("bereit", self.k, "heben" if self.k % 2 == 1 else "senken"))
        return ev
