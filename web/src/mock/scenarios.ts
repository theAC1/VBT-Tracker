// Szenarien des Schein-Sensors. ALLES HIER IST SIMULATION, keine Messung.
// Die Zahlen sind an den Aufnahmen vom 02.12.2026 grob angelehnt (messung-2026-12-02.md):
// echte Rate 428 Hz bei Nennrate 416 Hz, Kreisel klemmt bei 32764.

import type { Rng } from './rng';

export type ScenarioName = 'ruhig' | 'bewegt' | 'luecke' | 'abbruch';

export const SCENARIOS: { name: ScenarioName; label: string; text: string }[] = [
  { name: 'ruhig', label: 'ruhig', text: 'liegt still, nur Rauschen und Schwerkraft' },
  { name: 'bewegt', label: 'bewegt', text: 'heben und senken, alle 12 s ein kurzer Schlag bis an den Anschlag' },
  { name: 'luecke', label: 'mit Luecke', text: 'bewegt, dazu verliert der Sensor alle 2000 Samples 37 Stueck (GAP)' },
  { name: 'abbruch', label: 'mit Abbruch', text: 'bewegt, Verbindung faellt nach 5 s fuer 3 s und nach 20 s fuer 15 s aus (der zweite Ausfall ist laenger als der Puffer)' },
];

export const ACC_LSB_PER_G = 1 / 0.000488;
export const GYRO_LSB_PER_DPS = 1 / 0.07;
const G = 9.80665;
/** Kreisel klemmt am echten Board bei 32764 (messung-2026-12-02.md). */
export const GYRO_CLAMP = 32764;

function clamp(v: number, lo: number, hi: number): number {
  return Math.max(lo, Math.min(hi, Math.round(v)));
}

/** Rohwerte eines Samples zur Zeit t (Sekunden seit Beginn der IMU). */
export function makeSample(scenario: ScenarioName, t: number, rng: Rng, out: Int16Array, offset: number): void {
  // Ruhelage: leicht geneigt, kleiner Offset pro Achse.
  let ax = 0.02, ay = -0.03, az = 0.9995; // in g
  let gx = 0.35, gy = -0.21, gz = 0.56;   // in dps, Kreisel-Offset
  if (scenario !== 'ruhig') {
    const T = 1.5;
    const w = (2 * Math.PI) / T;
    const A = 0.5; // Hub in m
    az += ((A / 2) * w * w * Math.cos(w * t)) / G;
    gx += 40 * Math.sin(w * t);
    gy += 12 * Math.sin(0.5 * w * t);
    // Alle 12 s ein Schlag von 60 ms: Kreisel und Beschleunigung an den Anschlag.
    const ph = t % 12;
    if (ph > 6 && ph < 6.06) {
      gz += 2400;
      ax += 18;
    }
  }
  const acc = [ax, ay, az].map((g) => g * ACC_LSB_PER_G + rng.gauss() * 3.6);
  const gyr = [gx, gy, gz].map((d) => d * GYRO_LSB_PER_DPS + rng.gauss() * 1.0);
  for (let k = 0; k < 3; k++) out[offset + k] = clamp(acc[k], -32768, 32767);
  for (let k = 0; k < 3; k++) out[offset + 3 + k] = clamp(gyr[k], -GYRO_CLAMP, GYRO_CLAMP);
}

/** Szenario "mit Luecke": verliert der Sensor das Sample mit diesem Index? */
export function lostInHal(scenario: ScenarioName, index: number): boolean {
  return scenario === 'luecke' && index >= 1500 && (index - 1500) % 2000 < 37;
}

/** Szenario "mit Abbruch": [Index im Satz, Dauer in ms]. */
export const DROPS: ReadonlyArray<readonly [number, number]> = [
  [5 * 428, 3000],
  [20 * 428, 15000],
];
