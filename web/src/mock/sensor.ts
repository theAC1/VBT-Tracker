// Schein-Sensor: ein Geraet in der App, das das Protokoll v0.2 auf Ebene der Bytes spricht.
// ALLES HIER IST SIMULATION. Es verhaelt sich so, wie status-bauagent.md die Lesarten fuer
// die Test-Firmware (AP2) vorsieht, damit App und Firmware dasselbe erwarten.
//
// Zeit: Der Schein-Sensor haengt an einer austauschbaren Uhr (Clock). In den Tests laeuft
// sie nur auf Befehl, im Browser ist es die echte Uhr.

import * as P from '../protocol';
import type { Clock, TimerId } from '../util/clock';
import { DROPS, lostInHal, makeSample, type ScenarioName } from './scenarios';
import { Rng } from './rng';

export interface MockOptions {
  scenario: ScenarioName;
  seed: number;
  /** Ausgehandelte MTU, bestimmt die Paketgroesse. */
  attMtu: number;
  /** Nach jedem Verbinden bleibt die MTU so lange (ms) bei 23 und springt dann auf attMtu.
   *  Info meldet dann 23, STREAM_START antwortet mit Status 6. 0: sofort attMtu. */
  mtuDelayMs: number;
  bufSamples: number;
  /** Echte Abtastrate. Am Board gemessen 428.06 Hz bei Nennrate 416 Hz. */
  realRateHz: number;
  odrHz: number;
  /** Einschwingzeit nach dem IMU-Start, Platzhalter aus Kap. 5.1. */
  settleMs: number;
  /** Verbindungsintervall und Pakete pro Intervall. */
  connIntervalMs: number;
  packetsPerInterval: number;
  /** MCU-Zeit beim Start in us. Nahe 2^32 laesst den Ueberlauf frueh kommen. */
  tUsStart: number;
  bootCount: number;
}

export const DEFAULT_MOCK: MockOptions = {
  scenario: 'bewegt',
  seed: 1,
  attMtu: 247,
  mtuDelayMs: 0,
  bufSamples: 5041,
  realRateHz: 428.06,
  odrHz: 416,
  settleMs: 200,
  connIntervalMs: 15,
  packetsPerInterval: 6,
  tUsStart: 4_290_000_000,
  bootCount: 7,
};

/** Was der Schein-Sensor auf der Funkstrecke sieht. MockLink setzt das um. */
export interface MockPeer {
  deliverControl(data: Uint8Array): void;
  deliverStatus(data: Uint8Array): void;
  deliverRaw(data: Uint8Array): void;
  lost(): void;
}

type InternalState = 'idle' | 'settling' | 'set' | 'pause';

/** W3 und W4 (IMU_CONFIG: feste 416 Hz wie die Test-Firmware): Antwort 5. */
const UNSUPPORTED = new Set<number>([
  P.OP_IMU_CONFIG, P.OP_SET_LOAD, P.OP_CAL_WRITE, P.OP_CAL_READ, P.OP_ENTER_DFU, P.OP_REP_REPLAY,
]);

/** ATT-MTU zu Beginn jeder Verbindung, bevor ausgehandelt ist. */
const ATT_MTU_START = 23;

const ANCHOR_EVERY = 8; // Zeitanker im Puffer: Samples mit i mod 8 = 7, wie in den Testvektoren

export class MockSensor {
  readonly opts: MockOptions;
  private readonly rng: Rng;
  private peer: MockPeer | null = null;
  private unreachableUntil = 0;
  private connectedAt = 0;
  private bootMs: number;
  private tUsStart: number;
  private bootCount: number;
  private timer: TimerId | null = null;
  private running = true;

  // IMU
  private imuOn = false;
  private imuStartUs = 0;
  private halSeq = 0;
  private seq0 = 0;

  // Satz und Puffer
  private state: InternalState = 'idle';
  private setId = 0;
  private head = -1;
  private tail = 0;
  private readonly data: Int16Array;
  private readonly times: Float64Array;
  private readonly slotIndex: Float64Array;
  private readonly present: Uint8Array;
  private saturated = false;
  private timeSet = false;
  private lastIndex = -1;
  private lastSent = false;
  private dropsDone = 0;
  private lastStatusMs = 0;

  // Stream
  private streamActive = false;
  private sendCursor = 0;
  private replayEnd = 0;
  private pendingGap = false;

  /** Fuer die Anzeige: IDENTIFY, Tasten, Abbrueche. */
  onEvent: (text: string) => void = () => {};
  /** Fuer Tests: jedes Sample des Satzes mit wahrer Zeit (ohne Ueberlauf), auch verlorene (lost). */
  onGenerated: ((index: number, tUs: number, sample: Int16Array, lost: boolean) => void) | null = null;

  constructor(private readonly clock: Clock, options: Partial<MockOptions> = {}) {
    this.opts = { ...DEFAULT_MOCK, ...options };
    this.rng = new Rng(this.opts.seed);
    this.bootMs = clock.now();
    this.tUsStart = this.opts.tUsStart;
    this.bootCount = this.opts.bootCount;
    const cap = this.opts.bufSamples;
    this.data = new Int16Array(cap * 6);
    this.times = new Float64Array(cap);
    this.slotIndex = new Float64Array(cap).fill(-1);
    this.present = new Uint8Array(cap);
    this.schedule();
  }

  get name(): string {
    return `VBT-${(this.deviceId & 0xffff).toString(16).toUpperCase().padStart(4, '0')}`;
  }

  get deviceId(): number {
    return (0x5100_0000 + (this.opts.seed & 0xffffff)) >>> 0;
  }

  /** Haelt die Uhr des Schein-Sensors an (Seite verlassen, Test fertig). */
  shutdown(): void {
    this.running = false;
    if (this.timer !== null) this.clock.clearTimeout(this.timer);
    this.timer = null;
    this.forceDisconnect(0);
  }

  // ---------- Verbindung ----------
  get reachable(): boolean {
    return this.running && this.clock.now() >= this.unreachableUntil;
  }

  attach(peer: MockPeer): void {
    this.peer = peer;
    this.connectedAt = this.clock.now();
  }

  /** MTU der laufenden Verbindung. Jede Verbindung beginnt mit 23 (ATT-Vorgabe). */
  get attMtu(): number {
    return this.clock.now() - this.connectedAt < this.opts.mtuDelayMs ? ATT_MTU_START : this.opts.attMtu;
  }

  /** Trennung durch die App. V4: Der Stream endet mit der Verbindung. */
  detach(peer: MockPeer): void {
    if (this.peer === peer) {
      this.peer = null;
      this.streamActive = false;
      this.lastSent = true; // kein Stream, kein LAST offen
    }
  }

  /** Simulierter Abbruch: Verbindung weg, fuer ms Millisekunden nicht erreichbar. */
  forceDisconnect(ms: number): void {
    this.unreachableUntil = this.clock.now() + ms;
    const p = this.peer;
    this.peer = null;
    this.streamActive = false; // V4
    this.lastSent = true;
    if (p) {
      if (ms > 0) this.onEvent(`Simulierter Abbruch für ${(ms / 1000).toFixed(1)} s`);
      p.lost();
    }
  }

  /** Simulierter Tastendruck (das echte Board hat keinen Taster, W4). */
  pressButton(art: number): void {
    this.sendControl(P.encodeEvent(P.makeEvent(P.EVT_BUTTON, { art })));
  }

  // ---------- GATT ----------
  readInfo(): Uint8Array {
    return P.encodeInfo({
      proto_major: P.PROTO_MAJOR,
      proto_minor: P.PROTO_MINOR,
      fw_major: 0, fw_minor: 1, fw_patch: 0,
      hw_rev: 0,
      odr_hz: this.opts.odrHz,
      acc_g_per_lsb: 0.000488,
      gyro_dps_per_lsb: 0.07,
      caps: P.CAP_RAW_STREAM | P.CAP_REPLAY,
      device_id: this.deviceId,
      buf_samples: this.opts.bufSamples,
      att_mtu: this.attMtu,
      boot_count: this.bootCount,
    });
  }

  readStatus(): Uint8Array {
    let flags = 0;
    if (this.streamActive) flags |= P.ST_STREAM_ACTIVE;
    if (this.streamActive && this.sendCursor < this.replayEnd) flags |= P.ST_REPLAY_RUNNING;
    if (this.saturated) flags |= P.ST_IMU_SATURATED;
    if (this.tail > 0) flags |= P.ST_BUFFER_OVERWRITTEN; // F11
    if (this.timeSet) flags |= P.ST_TIME_SET;
    const state = this.state === 'set' ? P.STATE_SET : this.state === 'pause' ? P.STATE_PAUSE : P.STATE_IDLE; // V7
    const empty = this.head < 0;
    return P.encodeStatus({
      state, flags, set_id: this.setId,
      idx_head: empty ? 0 : this.head, // F11: leerer Puffer, beide 0
      idx_tail: empty ? 0 : this.tail,
      batt_mv: 0, // V9: 0 heisst unbekannt
      temp_c: P.TEMP_UNAVAILABLE,
      error: 0,
    });
  }

  writeControl(bytes: Uint8Array): void {
    let req: P.Request;
    try {
      req = P.decodeRequest(bytes);
    } catch {
      return; // zu kurz, kein seq zum Antworten
    }
    const after: (() => void)[] = [];
    const status = this.handle(req, after);
    if (status === null) return; // F3: Anfragen ab 0x80 bleiben ohne Antwort
    const payload = req.opcode === P.OP_PING && status === P.RSP_OK ? req.payload : new Uint8Array(0);
    this.sendControl(P.encodeResponse({ opcode: req.opcode, seq: req.seq, status, payload }));
    for (const fn of after) fn(); // V5: zuerst antworten, dann ausfuehren
  }

  private handle(req: P.Request, after: (() => void)[]): number | null {
    const op = req.opcode;
    if (op >= P.EVENT_OPCODE_MIN) return null;
    // W3: nicht unterstuetzte Opcodes der Tabelle antworten 5, egal wie lang die Nutzlast
    // ist (wie die Test-Firmware). Die Laenge wird gar nicht erst geprueft.
    if (UNSUPPORTED.has(op)) return P.RSP_NOT_SUPPORTED;
    let params: P.Params = {};
    try {
      params = P.requestParams(req);
    } catch {
      return P.RSP_INVALID_PARAM; // F4
    }
    switch (op) {
      case P.OP_PING:
        // F5: das Echo muss in eine Notification passen
        return 3 + req.payload.length > this.attMtu - P.ATT_OVERHEAD ? P.RSP_INVALID_PARAM : P.RSP_OK;
      case P.OP_SET_TIME:
        this.timeSet = true;
        after.push(() => this.notifyStatus());
        return P.RSP_OK;
      case P.OP_START_SET:
        if (this.state === 'set' || this.state === 'settling') return P.RSP_NOT_ALLOWED;
        // V19: Der Rest des gestoppten Satzes ist noch zur App unterwegs. Ein neuer Satz
        // wuerde ihn verwerfen. Die App versucht es gleich noch einmal.
        if (this.state === 'pause' && this.streamActive && !this.lastSent) return P.RSP_BUSY;
        after.push(() => this.startSet(params.set_id));
        return P.RSP_OK;
      case P.OP_STOP_SET:
        if (this.state !== 'set' && this.state !== 'settling') return P.RSP_NOT_ALLOWED;
        after.push(() => this.stopSet());
        return P.RSP_OK;
      case P.OP_END_SESSION:
        // V12: Kap. 5 kennt nur PAUSE -> IDLE. Im laufenden Satz lehnt die Test-Firmware ab,
        // sonst ginge der Rest des Satzes ohne LAST verloren. Die App stoppt zuerst.
        if (this.state === 'set') return P.RSP_NOT_ALLOWED;
        after.push(() => this.endSession());
        return P.RSP_OK;
      case P.OP_STREAM_START:
        if (P.samplesPerPacket(this.attMtu) < 1) return P.RSP_MTU_TOO_SMALL;
        after.push(() => this.streamStart(params.ab_index));
        return P.RSP_OK;
      case P.OP_STREAM_STOP:
        this.streamActive = false;
        this.lastSent = true;
        after.push(() => this.notifyStatus());
        return P.RSP_OK;
      case P.OP_IDENTIFY:
        after.push(() => this.onEvent('IDENTIFY: LED blinkt (simuliert)'));
        return P.RSP_OK;
      case P.OP_REBOOT:
        after.push(() => this.reboot());
        return P.RSP_OK;
      default:
        return P.RSP_UNKNOWN_OPCODE; // W3
    }
  }

  // ---------- Zustandsautomat (Kap. 5) ----------
  private clearBuffer(): void {
    this.head = -1;
    this.tail = 0;
    this.present.fill(0);
    this.slotIndex.fill(-1);
    this.lastIndex = -1;
    this.lastSent = false;
    this.sendCursor = 0;
    this.replayEnd = 0;
    this.pendingGap = false;
    this.dropsDone = 0;
  }

  private startSet(setId: number): void {
    const nowUs = this.mcuUs();
    this.clearBuffer(); // V1: der Puffer des alten Satzes wird verworfen
    this.setId = setId;
    this.saturated = false; // V8
    if (!this.imuOn) {
      this.imuOn = true;
      this.imuStartUs = nowUs;
      this.halSeq = 0;
      const settle = Math.ceil((this.opts.settleMs * 1000) / this.periodUs());
      this.seq0 = settle;
      this.state = 'settling'; // V7: Status meldet IDLE, bis Index 0 laeuft
    } else {
      this.generate(nowUs);
      this.seq0 = this.halSeq;
      this.state = 'set';
    }
    this.notifyStatus();
  }

  private stopSet(): void {
    this.generate(this.mcuUs());
    if (this.state === 'settling') {
      // V7: STOP_SET vor Index 0 bricht den Start ab. Kein Satz, kein LAST, zurueck nach IDLE.
      this.endSession();
      return;
    }
    this.state = 'pause';
    this.lastIndex = this.head;
    this.lastSent = !this.streamActive; // LAST geht nur an einen laufenden Stream
    this.notifyStatus();
  }

  private endSession(): void {
    this.state = 'idle';
    this.imuOn = false;
    this.clearBuffer();
    this.notifyStatus();
  }

  private reboot(): void {
    this.clock.setTimeout(() => {
      this.forceDisconnect(1000);
      this.bootCount = (this.bootCount + 1) & 0xffff;
      this.bootMs = this.clock.now();
      this.tUsStart = 1_000_000;
      this.state = 'idle';
      this.imuOn = false;
      this.timeSet = false;
      this.setId = 0;
      this.clearBuffer();
      this.onEvent('Neustart (simuliert)');
    }, 50);
  }

  /** V2: in jedem Zustand erlaubt. Ein Index hinter dem neuesten heisst nur live. */
  private streamStart(ab: number): void {
    this.generate(this.mcuUs());
    this.streamActive = true;
    this.pendingGap = false;
    if (ab === P.STREAM_LIVE_ONLY || ab > this.head) {
      this.sendCursor = this.head + 1;
      this.replayEnd = 0;
    } else {
      this.sendCursor = ab;
      this.replayEnd = this.head + 1; // V3: Nachlieferung endet an dieser Grenze
    }
    // V13: Nennt die App im beendeten Satz einen Index, erfaehrt sie das Satzende (noch
    // einmal), notfalls mit dem leeren Paket mit LAST (F8). Das gilt auch fuer einen Index
    // hinter dem letzten Sample. Nur "live" bekommt nichts.
    if (this.state === 'pause') this.lastSent = ab === P.STREAM_LIVE_ONLY;
    this.notifyStatus();
  }

  // ---------- Zeit und IMU ----------
  private periodUs(): number {
    return 1e6 / this.opts.realRateHz;
  }

  /** MCU-Zeit seit dem Start, ohne Ueberlauf. */
  private mcuUs(): number {
    return this.tUsStart + (this.clock.now() - this.bootMs) * 1000;
  }

  /** Zeitstempel eines HAL-Samples auf dem 32,768-kHz-Raster wie im USB-Logger. */
  private halTime(seq: number): number {
    const t = this.imuStartUs + seq * this.periodUs();
    return Math.round((Math.floor((t * 32768) / 1e6) * 1e6) / 32768);
  }

  private generate(nowUs: number): void {
    if (!this.imuOn) return;
    const cap = this.opts.bufSamples;
    const tmp = new Int16Array(6);
    while (this.halTime(this.halSeq) <= nowUs) {
      const seq = this.halSeq++;
      const t = this.halTime(seq);
      makeSample(this.opts.scenario, (t - this.imuStartUs) / 1e6, this.rng, tmp, 0);
      if (this.state === 'settling' && seq >= this.seq0) {
        this.state = 'set';
        this.notifyStatus();
      }
      if (this.state !== 'set' || seq < this.seq0) continue; // Einschwingen, PAUSE: verwerfen
      const index = seq - this.seq0;
      const slot = index % cap;
      this.head = index;
      this.tail = Math.max(this.tail, index - cap + 1);
      this.slotIndex[slot] = index;
      this.times[slot] = t;
      const lost = lostInHal(this.opts.scenario, index);
      this.onGenerated?.(index, t, tmp, lost);
      if (lost) {
        this.present[slot] = 0; // in der HAL verloren: Index springt, GAP folgt
        continue;
      }
      this.present[slot] = 1;
      this.data.set(tmp, slot * 6);
      if (P.isSaturated(tmp)) this.saturated = true;
    }
  }

  private has(index: number): boolean {
    if (index < this.tail || index > this.head) return false;
    const slot = index % this.opts.bufSamples;
    return this.slotIndex[slot] === index && this.present[slot] === 1;
  }

  // ---------- Takt ----------
  private schedule(): void {
    if (!this.running) return;
    this.timer = this.clock.setTimeout(() => this.tick(), this.opts.connIntervalMs);
  }

  private tick(): void {
    this.timer = null;
    this.generate(this.mcuUs());
    if (this.opts.scenario === 'abbruch' && this.state === 'set' && this.peer && this.dropsDone < DROPS.length) {
      const [at, ms] = DROPS[this.dropsDone];
      if (this.head >= at) {
        this.dropsDone++;
        this.forceDisconnect(ms);
      }
    }
    if (this.peer && this.streamActive) {
      for (let k = 0; k < this.opts.packetsPerInterval; k++) {
        const pkt = this.buildPacket();
        if (!pkt) break;
        this.peer.deliverRaw(pkt);
      }
    }
    const now = this.clock.now();
    if (this.state === 'set' && now - this.lastStatusMs >= 1000) this.notifyStatus();
    this.schedule();
  }

  private notifyStatus(): void {
    this.lastStatusMs = this.clock.now();
    this.peer?.deliverStatus(this.readStatus());
  }

  private sendControl(bytes: Uint8Array): void {
    this.peer?.deliverControl(bytes);
  }

  /** Naechstes Raw-Paket aus dem Puffer oder null, wenn gerade keines faellig ist. */
  private buildPacket(): Uint8Array | null {
    if (this.state === 'idle' || this.state === 'settling') return null;
    const spp = P.samplesPerPacket(this.attMtu);
    let start = this.sendCursor;
    let gap = this.pendingGap;
    if (start < this.tail) {
      start = this.tail; // Kap. 6.3: schon ueberschrieben, beim aeltesten beginnen, GAP
      gap = true;
    }
    while (start <= this.head && !this.has(start) && !(this.lastIndex >= 0 && start > this.lastIndex)) {
      start++; // in der HAL verloren
      gap = true;
    }
    const stopped = this.state === 'pause';
    if (stopped && start > this.lastIndex) {
      this.sendCursor = start;
      this.pendingGap = gap;
      if (this.lastSent) return null;
      this.lastSent = true;
      // F8: leeres Paket mit LAST, sample_index = Anzahl Samples des Satzes, keine Zeit (F7)
      return P.encodeRaw({
        type: P.RAW_TYPE_IMU6, flags: P.RAW_LAST | (gap ? P.RAW_GAP : 0), set_id: this.setId,
        sample_index: this.lastIndex + 1, t_us: 0, t_off: P.T_OFF_NONE, n: 0, samples: new Int16Array(0),
      });
    }
    if (start > this.head) {
      this.sendCursor = start;
      this.pendingGap = gap;
      return null;
    }
    const replay = start < this.replayEnd;
    const limit = Math.min(this.head, replay ? this.replayEnd - 1 : this.head, stopped ? this.lastIndex : this.head);
    let end = start;
    while (end < limit && end - start + 1 < spp && this.has(end + 1)) end++;
    const count = end - start + 1;
    const boundary = end < this.head; // Grenze: Luecke, Ende der Nachlieferung oder Satzende
    if (!replay && !stopped && count < spp && !boundary) {
      this.sendCursor = start;
      this.pendingGap = gap;
      return null; // live: warten, bis das Paket voll ist
    }
    const samples = new Int16Array(count * 6);
    for (let i = 0; i < count; i++) {
      const slot = (start + i) % this.opts.bufSamples;
      samples.set(this.data.subarray(slot * 6, slot * 6 + 6), i * 6);
    }
    let tOff: number = P.T_OFF_NONE;
    if (replay) {
      // Nachgeliefert: Zeit des letzten Zeitankers im Paket, sonst keine Zeit
      for (let i = end; i >= start; i--) {
        if (i % ANCHOR_EVERY === ANCHOR_EVERY - 1) {
          tOff = i - start;
          break;
        }
      }
    } else {
      tOff = count - 1; // V10: live gehoert die Zeit zum letzten Sample
    }
    const last = stopped && end === this.lastIndex;
    let flags = 0;
    if (replay) flags |= P.RAW_REPLAY;
    if (gap) flags |= P.RAW_GAP;
    if (last) flags |= P.RAW_LAST;
    if (P.isSaturated(samples)) flags |= P.RAW_SAT;
    const tUs = tOff === P.T_OFF_NONE ? 0 : this.times[(start + tOff) % this.opts.bufSamples] % P.T_US_MODULUS;
    this.sendCursor = end + 1;
    this.pendingGap = false;
    if (last) this.lastSent = true;
    const wasReplay = replay && end + 1 >= this.replayEnd;
    const pkt = P.encodeRaw({
      type: P.RAW_TYPE_IMU6, flags, set_id: this.setId, sample_index: start,
      t_us: tUs, t_off: tOff, n: count, samples,
    });
    if (wasReplay) this.notifyStatusLater();
    return pkt;
  }

  private notifyStatusLater(): void {
    this.clock.setTimeout(() => this.notifyStatus(), 0); // Ende der Nachlieferung, Flag REPLAY_RUNNING faellt
  }
}
