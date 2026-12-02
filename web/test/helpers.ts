// Gemeinsamer Aufbau fuer Tests: Schein-Sensor, Verbindung und Session an einer Uhr, die
// nur auf Befehl laeuft. Kein Test wartet echte Zeit ab.
import { MockLink } from '../src/link/mockLink';
import { type MockOptions, MockSensor } from '../src/mock/sensor';
import { SessionController } from '../src/session/controller';
import { ManualClock } from '../src/util/clock';

export interface Truth {
  t: Map<number, number>;
  data: Map<number, number[]>;
  lost: Set<number>;
}

export function setup(options: Partial<MockOptions> = {}) {
  const clock = new ManualClock();
  const sensor = new MockSensor(clock, options);
  const truth: Truth = { t: new Map(), data: new Map(), lost: new Set() };
  sensor.onGenerated = (index, tUs, sample, lost) => {
    truth.t.set(index, tUs);
    truth.data.set(index, Array.from(sample));
    if (lost) truth.lost.add(index);
  };
  const link = new MockLink(sensor, clock);
  const ctl = new SessionController(link, clock, {
    simulation: true,
    wallClock: () => new Date(Date.UTC(2026, 11, 2, 15, 0, 0)),
  });
  const log: string[] = [];
  ctl.onLog((t) => log.push(t));
  return { clock, sensor, link, ctl, truth, log };
}

/** Laesst die Uhr laufen, bis die Bedingung gilt, hoechstens maxMs. */
export async function until(clock: ManualClock, cond: () => boolean, maxMs = 120_000, stepMs = 50): Promise<void> {
  for (let t = 0; t < maxMs; t += stepMs) {
    if (cond()) return;
    await clock.advance(stepMs);
  }
  if (!cond()) throw new Error('Bedingung nicht erreicht');
}

/** Laesst die Uhr in kleinen Schritten laufen, bis das Promise erfuellt ist. */
export async function drive<T>(clock: ManualClock, p: Promise<T>, maxMs = 20_000): Promise<T> {
  let done = false;
  let value: T | undefined;
  let error: unknown;
  let failed = false;
  p.then((v) => { done = true; value = v; }, (e) => { done = true; failed = true; error = e; });
  for (let t = 0; t < maxMs && !done; t += 5) await clock.advance(5);
  if (!done) throw new Error('Promise nicht erfuellt');
  if (failed) throw error;
  return value as T;
}
