// Zeitgeber, die sich austauschen lassen. Die App nimmt die echte Uhr, die Tests eine
// von Hand gestellte. So schlaeft kein Test, und jeder Lauf ist gleich.

export type TimerId = number;

export interface Clock {
  /** Millisekunden, monoton. Nur fuer Ablaeufe und Anzeigen, nie fuer Zeitstempel der Daten. */
  now(): number;
  setTimeout(fn: () => void, ms: number): TimerId;
  clearTimeout(id: TimerId): void;
}

export const realClock: Clock = {
  now: () => performance.now(),
  setTimeout: (fn, ms) => globalThis.setTimeout(fn, ms) as unknown as TimerId,
  clearTimeout: (id) => globalThis.clearTimeout(id),
};

interface Pending { id: TimerId; at: number; order: number; fn: () => void }

/** Uhr fuer Tests: Zeit laeuft nur mit advance(). Zwischen zwei Zeitgebern werden die
 *  anstehenden Promise-Ketten abgearbeitet, damit async/await-Code mitkommt. */
export class ManualClock implements Clock {
  private t = 0;
  private nextId = 1;
  private order = 0;
  private timers: Pending[] = [];

  now(): number {
    return this.t;
  }

  setTimeout(fn: () => void, ms: number): TimerId {
    const id = this.nextId++;
    this.timers.push({ id, at: this.t + Math.max(0, ms), order: this.order++, fn });
    return id;
  }

  clearTimeout(id: TimerId): void {
    this.timers = this.timers.filter((p) => p.id !== id);
  }

  async advance(ms: number): Promise<void> {
    const end = this.t + ms;
    await flushMicrotasks();
    for (;;) {
      let next: Pending | undefined;
      for (const p of this.timers) {
        if (p.at <= end && (!next || p.at < next.at || (p.at === next.at && p.order < next.order))) next = p;
      }
      if (!next) break;
      this.timers.splice(this.timers.indexOf(next), 1);
      this.t = next.at;
      next.fn();
      await flushMicrotasks();
    }
    this.t = end;
    await flushMicrotasks();
  }
}

export async function flushMicrotasks(rounds = 50): Promise<void> {
  for (let i = 0; i < rounds; i++) await Promise.resolve();
}
