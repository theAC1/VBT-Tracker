// Speichert jedes Sample eines Satzes, genau einmal, und fuehrt Buch ueber Luecken,
// Nachlieferung und Anschlag. Die Anzeige darf ausduennen, dieser Speicher nie.

import * as P from '../protocol';
import { type Anchor, sampleTimes, type Timeline, unwrapAnchors } from './timebase';

/** Flags pro Sample im Speicher und im Export (#B, letzte Spalte). Eigene Festlegung,
 *  siehe README: Bit 0 nachgeliefert, Bit 1 davor fehlen Samples, Bit 3 am Anschlag. */
export const SF_REPLAY = 1 << 0;
export const SF_GAP_BEFORE = 1 << 1;
export const SF_SAT = 1 << 3;

export interface Gap {
  /** erster fehlender Index */
  from: number;
  count: number;
  /** true: vom Sensor mit GAP gemeldet. false: Indexsprung ohne GAP (darf nicht vorkommen). */
  reported: boolean;
}

class Growable<T extends Int16Array | Uint32Array | Uint8Array> {
  arr: T;
  length = 0;
  constructor(private readonly make: (n: number) => T, private readonly width: number) {
    this.arr = make(4096 * width);
  }
  ensure(extra: number): void {
    const need = (this.length + extra) * this.width;
    if (need <= this.arr.length) return;
    let size = this.arr.length;
    while (size < need) size *= 2;
    const next = this.make(size);
    next.set(this.arr.subarray(0, this.length * this.width));
    this.arr = next;
  }
}

export class SetRecord {
  readonly samples = new Growable<Int16Array>((n) => new Int16Array(n), 6);
  readonly indexArr = new Growable<Uint32Array>((n) => new Uint32Array(n), 1);
  readonly flagArr = new Growable<Uint8Array>((n) => new Uint8Array(n), 1);
  readonly anchorsRaw: Anchor[] = [];
  readonly gaps: Gap[] = [];
  /** naechster erwarteter Index. W2: STREAM_START nach Abbruch fordert ab hier nach. */
  nextIndex = 0;
  duplicates = 0;
  livePackets = 0;
  replayPackets = 0;
  satPackets = 0;
  satSamples = 0;
  /** Paket mit LAST erhalten. */
  complete = false;
  /** Grund, falls der Satz abgebrochen ist (Neustart des Sensors, Kap. 5.2). */
  aborted: string | null = null;
  /** Pakete mit Samples, aber ohne Zeit (t_off = 0xFF, F7, F10). */
  packetsWithoutTime = 0;
  /** GAP gesetzt, ohne dass ein Index fehlt. */
  gapFlagsWithoutJump = 0;
  /** Anzahl Samples beim letzten Export. Kommen danach Samples dazu, ist der Satz wieder
   *  nicht vollstaendig exportiert. */
  exportedCount = 0;

  constructor(
    readonly setId: number,
    readonly bootCount: number,
    readonly info: P.Info,
    readonly simulation: boolean,
    readonly deviceName: string,
    /** Nur Etikett fuer Datei und Metadaten, keine Zeitachse. */
    readonly startedAt: Date,
  ) {}

  get key(): string {
    return recordKey(this.bootCount, this.setId);
  }

  get count(): number {
    return this.indexArr.length;
  }

  get lostReported(): number {
    return this.gaps.filter((g) => g.reported).reduce((s, g) => s + g.count, 0);
  }

  get lostUnreported(): number {
    return this.gaps.filter((g) => !g.reported).reduce((s, g) => s + g.count, 0);
  }

  /** Nach einem Export: so viele Samples sind in der Datei. */
  markExported(samples: number): void {
    this.exportedCount = samples;
  }

  /** true, wenn Samples vorliegen, die in keinem Export stecken. */
  get hasUnexported(): boolean {
    return this.count > this.exportedCount;
  }

  /** Alles, was bisher angekommen ist, steckt in einem Export. */
  get fullyExported(): boolean {
    return this.count > 0 && !this.hasUnexported;
  }

  /** Nimmt ein Raw-Paket dieses Satzes auf. Gibt die Anzahl neuer Samples zurueck. */
  ingest(p: P.RawPacket): number {
    const replay = (p.flags & P.RAW_REPLAY) !== 0;
    const gapFlag = (p.flags & P.RAW_GAP) !== 0;
    if (replay) this.replayPackets++;
    else this.livePackets++;
    if (p.flags & P.RAW_SAT) this.satPackets++;

    const start = p.sample_index;
    let gapBefore = false;
    if (start > this.nextIndex) {
      this.gaps.push({ from: this.nextIndex, count: start - this.nextIndex, reported: gapFlag });
      gapBefore = true;
      this.nextIndex = start;
    } else if (gapFlag && start === this.nextIndex) {
      this.gapFlagsWithoutJump++;
    }
    const skip = Math.min(p.n, Math.max(0, this.nextIndex - start));
    this.duplicates += skip;
    const fresh = p.n - skip;

    const a = P.timeAnchor(p);
    if (!a && p.n > 0) this.packetsWithoutTime++;
    if (a) {
      const lastA = this.anchorsRaw[this.anchorsRaw.length - 1];
      if (!lastA || a.sample_index > lastA.index) this.anchorsRaw.push({ index: a.sample_index, tUs: a.t_us });
    }

    if (fresh > 0) {
      this.samples.ensure(fresh);
      this.indexArr.ensure(fresh);
      this.flagArr.ensure(fresh);
      for (let k = skip; k < p.n; k++) {
        const row = p.samples.subarray(6 * k, 6 * k + 6);
        const pos = this.indexArr.length;
        this.samples.arr.set(row, pos * 6);
        this.indexArr.arr[pos] = start + k;
        let f = replay ? SF_REPLAY : 0;
        if (k === skip && gapBefore) f |= SF_GAP_BEFORE;
        if (P.isSaturated(row)) {
          f |= SF_SAT;
          this.satSamples++;
        }
        this.flagArr.arr[pos] = f;
        this.samples.length++;
        this.indexArr.length++;
        this.flagArr.length++;
      }
      this.nextIndex = start + p.n;
    }
    if (p.flags & P.RAW_LAST) this.complete = true;
    return fresh;
  }

  indices(): Uint32Array {
    return this.indexArr.arr.subarray(0, this.count);
  }

  data(): Int16Array {
    return this.samples.arr.subarray(0, this.count * 6);
  }

  flags(): Uint8Array {
    return this.flagArr.arr.subarray(0, this.count);
  }

  anchors(): Anchor[] {
    return unwrapAnchors(this.anchorsRaw);
  }

  timeline(): Timeline {
    return sampleTimes(this.indices(), this.anchors(), this.info.odr_hz);
  }
}

export function recordKey(bootCount: number, setId: number): string {
  return `${bootCount}:${setId}`;
}
