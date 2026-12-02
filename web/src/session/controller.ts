// Ablauf einer Session: verbinden, Info und Status lesen, Kommandos mit Antwort, Raw-Pakete
// in die Saetze verteilen, nach einem Abbruch wieder verbinden und nachfordern (Kap. 6).
// Kennt nur SensorLink, also gleich fuer echten Sensor und Schein-Sensor.

import type { SensorLink } from '../link/types';
import * as P from '../protocol';
import type { Clock, TimerId } from '../util/clock';
import { recordKey, SetRecord } from './recorder';

export type ConnState = 'disconnected' | 'connecting' | 'connected' | 'reconnecting';

export interface LinkStats {
  /** Samples der letzten Sekunde, gezaehlt bei Ankunft (Uhr des Handys, nur fuer die Anzeige). */
  samplesPerSecond: number;
  packets: number;
  replayPackets: number;
  decodeErrors: number;
  unknownTypes: number;
  drops: number;
  reconnects: number;
}

export interface ControllerOptions {
  simulation: boolean;
  responseTimeoutMs?: number;
  /** Wartezeiten zwischen den Versuchen, wieder zu verbinden. Der letzte Wert wiederholt sich. */
  reconnectDelaysMs?: number[];
  /** Nur fuer SET_TIME (Kap. 5.2). Die Daten tragen nie diese Zeit. */
  wallClock?: () => Date;
}

interface PendingCmd {
  opcode: number;
  resolve: (r: P.Response) => void;
  reject: (e: Error) => void;
  timer: TimerId;
}

export class CommandError extends Error {}

export class SessionController {
  connState: ConnState = 'disconnected';
  info: P.Info | null = null;
  status: P.Status | null = null;
  /** false, wenn die Major-Version unbekannt ist (Kap. 8): keine Messung. */
  protoOk = true;
  readonly records: SetRecord[] = [];
  current: SetRecord | null = null;
  readonly stats: LinkStats = {
    samplesPerSecond: 0, packets: 0, replayPackets: 0, decodeErrors: 0, unknownTypes: 0, drops: 0, reconnects: 0,
  };
  private bootCount: number | null = null;
  private seq = 0;
  private readonly pending = new Map<number, PendingCmd>();
  private wantConnected = false;
  private reconnectTimer: TimerId | null = null;
  private attempt = 0;
  private readonly arrivals: [number, number][] = [];
  private readonly listeners: (() => void)[] = [];
  private readonly logListeners: ((t: string) => void)[] = [];
  private readonly sampleListeners: ((r: SetRecord, fresh: number) => void)[] = [];
  private readonly opts: Required<ControllerOptions>;

  constructor(readonly link: SensorLink, private readonly clock: Clock, options: ControllerOptions) {
    this.opts = {
      responseTimeoutMs: 3000,
      reconnectDelaysMs: [500, 1000, 2000, 3000, 5000],
      wallClock: () => new Date(),
      ...options,
    };
    link.onControl((d) => this.handleControl(d));
    link.onStatus((d) => this.handleStatus(d));
    link.onRaw((d) => this.handleRaw(d));
    link.onDisconnect((byUser) => this.handleDisconnect(byUser));
  }

  get simulation(): boolean {
    return this.opts.simulation;
  }

  onChange(fn: () => void): void { this.listeners.push(fn); }
  onLog(fn: (t: string) => void): void { this.logListeners.push(fn); }
  onSamples(fn: (r: SetRecord, fresh: number) => void): void { this.sampleListeners.push(fn); }

  private changed(): void { for (const fn of this.listeners) fn(); }
  log(text: string): void { for (const fn of this.logListeners) fn(text); }

  // ---------- Verbindung ----------
  async connect(): Promise<void> {
    this.wantConnected = true;
    this.attempt = 0;
    this.setConn('connecting');
    try {
      await this.link.connect();
      await this.afterConnect();
    } catch (e) {
      this.log(`Verbinden fehlgeschlagen: ${errText(e)}`);
      if (!this.link.connected) {
        this.wantConnected = false;
        this.setConn('disconnected');
      }
      throw e;
    }
  }

  async disconnect(): Promise<void> {
    this.wantConnected = false;
    if (this.reconnectTimer !== null) this.clock.clearTimeout(this.reconnectTimer);
    this.reconnectTimer = null;
    if (this.link.connected) await this.link.disconnect();
    this.setConn('disconnected');
  }

  private setConn(s: ConnState): void {
    this.connState = s;
    this.changed();
  }

  private handleDisconnect(byUser: boolean): void {
    for (const [seq, p] of this.pending) {
      this.clock.clearTimeout(p.timer);
      p.reject(new CommandError('Verbindung getrennt'));
      this.pending.delete(seq);
    }
    if (byUser || !this.wantConnected) {
      this.setConn('disconnected');
      this.log('Getrennt');
      return;
    }
    this.stats.drops++;
    this.log('Verbindung verloren, verbinde neu');
    this.setConn('reconnecting');
    this.attempt = 0;
    this.scheduleReconnect();
  }

  private scheduleReconnect(): void {
    if (!this.wantConnected || this.reconnectTimer !== null) return;
    const d = this.opts.reconnectDelaysMs;
    const delay = d[Math.min(this.attempt, d.length - 1)];
    this.attempt++;
    this.reconnectTimer = this.clock.setTimeout(() => {
      this.reconnectTimer = null;
      void this.tryReconnect();
    }, delay);
  }

  private async tryReconnect(): Promise<void> {
    if (!this.wantConnected) return;
    try {
      await this.link.connect();
    } catch (e) {
      this.log(`Wiederverbinden: ${errText(e)}`);
      this.scheduleReconnect();
      return;
    }
    try {
      await this.afterConnect();
      this.stats.reconnects++;
      this.log('Wieder verbunden');
    } catch (e) {
      this.log(`Nach dem Wiederverbinden: ${errText(e)}`);
      // Ist die Verbindung dabei wieder weg, versucht handleDisconnect es erneut.
    }
  }

  /** Kap. 5.2 und 6: nach jedem Verbinden Info, Status, Uhrzeit, Stream. */
  private async afterConnect(): Promise<void> {
    const info = P.decodeInfo(await this.link.readInfo());
    this.info = info;
    this.protoOk = info.proto_major === P.PROTO_MAJOR;
    if (!this.protoOk) {
      this.setConn('connected');
      this.log(`Protokoll ${info.proto_major}.${info.proto_minor} unbekannt, die App kennt ${P.PROTO_MAJOR}.x. Keine Messung.`);
      return;
    }
    if (this.bootCount !== null && info.boot_count !== this.bootCount) {
      // Kap. 5.2: Satz gilt als abgebrochen, behalten wird, was angekommen ist.
      for (const r of this.records) {
        if (r.bootCount === this.bootCount && !r.complete && !r.aborted) {
          r.aborted = 'Sensor neu gestartet (boot_count geändert)';
          this.log(`Satz ${r.setId}: ${r.aborted}, ${r.count} Samples behalten`);
        }
      }
      if (this.current?.aborted) this.current = null;
    }
    this.bootCount = info.boot_count;
    const status = P.decodeStatus(await this.link.readStatus());
    this.status = status;
    this.setConn('connected');

    if (!(status.flags & P.ST_TIME_SET)) {
      const unix = Math.floor(this.opts.wallClock().getTime() / 1000) >>> 0;
      await this.command(P.OP_SET_TIME, { unix_s: unix });
    }

    const ab = this.resumeIndex(status);
    const rsp = await this.command(P.OP_STREAM_START, { ab_index: ab });
    if (rsp.status !== P.RSP_OK) this.log(`STREAM_START abgelehnt: ${rspName(rsp.status)}`);
    else if (ab !== P.STREAM_LIVE_ONLY) this.log(`STREAM_START ab Index ${ab}`);
    this.changed();
  }

  /** W2: nach Abbruch ab dem letzten erhaltenen Index plus 1 (Kap. 6.2). */
  private resumeIndex(status: P.Status): number {
    const active = status.state === P.STATE_SET || status.state === P.STATE_PAUSE;
    if (!active) return P.STREAM_LIVE_ONLY; // V2: in IDLE gibt es nichts nachzuliefern
    const key = recordKey(this.bootCount!, status.set_id);
    let rec = this.records.find((r) => r.key === key && !r.aborted);
    if (!rec) {
      // Satz, den diese Seite nicht begonnen hat (zum Beispiel nach Neuladen): ab 0 holen.
      rec = this.newRecord(status.set_id);
      this.log(`Laufender Satz ${status.set_id} auf dem Sensor gefunden, hole ab Index 0`);
    }
    this.current = rec;
    if (rec.complete) return P.STREAM_LIVE_ONLY;
    return rec.nextIndex;
  }

  private newRecord(setId: number): SetRecord {
    const rec = new SetRecord(setId, this.bootCount!, this.info!, this.opts.simulation, this.link.name, this.opts.wallClock());
    this.records.push(rec);
    return rec;
  }

  // ---------- Kommandos ----------
  async command(opcode: number, params: P.Params = {}, payload?: Uint8Array): Promise<P.Response> {
    if (!this.link.connected) throw new CommandError('nicht verbunden');
    // F3: Die App sendet nie Opcodes ab 0x80.
    if (opcode >= P.EVENT_OPCODE_MIN) throw new CommandError('Opcode ab 0x80 ist für Ereignisse reserviert');
    const seq = this.seq;
    this.seq = (this.seq + 1) & 0xff;
    const req = payload ? { opcode, seq, payload } : P.makeRequest(opcode, seq, params);
    const done = new Promise<P.Response>((resolve, reject) => {
      const timer = this.clock.setTimeout(() => {
        this.pending.delete(seq);
        reject(new CommandError(`${P.OPCODE_NAMES[opcode] ?? opcode}: keine Antwort`));
      }, this.opts.responseTimeoutMs);
      this.pending.set(seq, { opcode, resolve, reject, timer });
    });
    try {
      await this.link.writeControl(P.encodeRequest(req));
    } catch (e) {
      const p = this.pending.get(seq);
      if (p) {
        this.clock.clearTimeout(p.timer);
        this.pending.delete(seq);
      }
      throw e;
    }
    return done;
  }

  private async commandOk(opcode: number, params: P.Params = {}): Promise<P.Response> {
    const rsp = await this.command(opcode, params);
    if (rsp.status !== P.RSP_OK) throw new CommandError(`${P.OPCODE_NAMES[opcode]}: ${rspName(rsp.status)}`);
    return rsp;
  }

  private handleControl(data: Uint8Array): void {
    let n: P.Notify;
    try {
      n = P.decodeNotify(data);
    } catch {
      this.stats.decodeErrors++;
      return;
    }
    if (n.kind === 'event') {
      this.handleEvent(n);
      return;
    }
    const p = this.pending.get(n.seq);
    if (!p || p.opcode !== n.opcode) {
      this.log(`Antwort ohne Anfrage: ${P.OPCODE_NAMES[n.opcode] ?? n.opcode} seq ${n.seq}`);
      return;
    }
    this.clock.clearTimeout(p.timer);
    this.pending.delete(n.seq);
    p.resolve({ opcode: n.opcode, seq: n.seq, status: n.status, payload: n.payload });
  }

  private handleEvent(e: P.ControlEvent): void {
    if (e.opcode !== P.EVT_BUTTON) return; // Kap. 8: unbekannte Ereignisse uebergehen
    let art = 0;
    try {
      art = P.eventParams(e).art;
    } catch {
      this.stats.decodeErrors++;
      return;
    }
    // Kap. 5.3, Vorschlag: kurz = Satz starten oder stoppen, lang = ohne Funktion.
    this.log(`Taster ${art === P.BUTTON_SHORT ? 'kurz' : art === P.BUTTON_LONG ? 'lang' : art}`);
    if (art !== P.BUTTON_SHORT) return;
    const running = this.status?.state === P.STATE_SET;
    (running ? this.stopSet() : this.startSet()).catch((err) => this.log(errText(err)));
  }

  private handleStatus(data: Uint8Array): void {
    try {
      this.status = P.decodeStatus(data);
    } catch {
      this.stats.decodeErrors++;
      return;
    }
    this.changed();
  }

  private handleRaw(data: Uint8Array): void {
    let p: P.RawPacket;
    try {
      p = P.decodeRaw(data);
    } catch (e) {
      if (e instanceof P.ProtocolError && e.code === 'unknown_type') this.stats.unknownTypes++;
      else this.stats.decodeErrors++;
      return;
    }
    if (this.bootCount === null || !this.info) return;
    this.stats.packets++;
    if (p.flags & P.RAW_REPLAY) this.stats.replayPackets++;
    const key = recordKey(this.bootCount, p.set_id);
    let rec = this.records.find((r) => r.key === key && !r.aborted);
    if (!rec) {
      rec = this.newRecord(p.set_id);
      this.log(`Daten von Satz ${p.set_id}, den diese Seite nicht begonnen hat`);
    }
    if (this.current !== rec && p.n > 0) this.current = rec;
    const fresh = rec.ingest(p);
    const now = this.clock.now();
    this.arrivals.push([now, fresh]);
    for (const fn of this.sampleListeners) fn(rec, fresh);
    if (p.flags & P.RAW_LAST) {
      this.log(`Satz ${rec.setId} vollständig: ${rec.count} Samples`);
      this.changed();
    }
  }

  /** Samples pro Sekunde ueber die letzte Sekunde. */
  updateRate(): number {
    const now = this.clock.now();
    while (this.arrivals.length && this.arrivals[0][0] < now - 1000) this.arrivals.shift();
    this.stats.samplesPerSecond = this.arrivals.reduce((s, a) => s + a[1], 0);
    return this.stats.samplesPerSecond;
  }

  /** Samples, die auf dem Sensor liegen und hier noch fehlen (aus dem Status). */
  backlog(): number | null {
    const s = this.status, r = this.current;
    if (!s || !r || s.set_id !== r.setId || (s.state !== P.STATE_SET && s.state !== P.STATE_PAUSE)) return null;
    if (r.count === 0 && s.idx_head === 0) return 0;
    return Math.max(0, s.idx_head + 1 - r.nextIndex);
  }

  // ---------- Bedienung ----------
  private requireReady(): void {
    if (!this.link.connected) throw new CommandError('nicht verbunden');
    if (!this.protoOk) throw new CommandError('Protokollversion unbekannt, keine Messung');
  }

  async startSet(): Promise<SetRecord> {
    this.requireReady();
    // V6: Info vor jedem Satz neu lesen, att_mtu kann sich geaendert haben.
    this.info = P.decodeInfo(await this.link.readInfo());
    if (this.bootCount !== null && this.info.boot_count !== this.bootCount) {
      throw new CommandError('Sensor wurde neu gestartet, bitte neu verbinden');
    }
    const used = this.records.filter((r) => r.bootCount === this.bootCount).map((r) => r.setId);
    let setId = (Math.max(this.status?.set_id ?? 0, 0, ...used) + 1) & 0xffff;
    if (setId === 0) setId = 1;
    const rec = this.newRecord(setId);
    try {
      const rsp = await this.command(P.OP_START_SET, { set_id: setId, last_dag: 0, exercise_id: 0 });
      // V19: Der Sensor liefert noch den Rest des letzten Satzes und wuerde ihn sonst verwerfen.
      if (rsp.status === P.RSP_BUSY) throw new CommandError('Der Sensor liefert noch den letzten Satz. Gleich noch einmal starten.');
      if (rsp.status !== P.RSP_OK) throw new CommandError(`${P.OPCODE_NAMES[P.OP_START_SET]}: ${rspName(rsp.status)}`);
    } catch (e) {
      this.records.splice(this.records.indexOf(rec), 1);
      throw e;
    }
    this.current = rec;
    this.log(`Satz ${setId} gestartet`);
    // Ab Index 0 anfordern: was schon im Puffer liegt, kommt nach, danach live.
    await this.commandOk(P.OP_STREAM_START, { ab_index: 0 });
    this.changed();
    return rec;
  }

  async stopSet(): Promise<void> {
    this.requireReady();
    await this.commandOk(P.OP_STOP_SET);
    this.log('Satz gestoppt, warte auf das letzte Paket');
  }

  async endSession(): Promise<void> {
    this.requireReady();
    // V12: Im laufenden Satz lehnt der Sensor ab. Erst stoppen, damit der Rest samt LAST ankommt.
    if (this.status?.state === P.STATE_SET) throw new CommandError('Zuerst den Satz stoppen');
    await this.commandOk(P.OP_END_SESSION);
    this.log('Session beendet, Sensor gibt den Puffer frei');
  }

  async identify(): Promise<void> {
    if (!this.link.connected) throw new CommandError('nicht verbunden');
    await this.commandOk(P.OP_IDENTIFY);
    this.log('IDENTIFY gesendet');
  }
}

export function rspName(status: number): string {
  return `${P.RSP_NAMES[status] ?? 'unbekannt'} (${status})`;
}

export function errText(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}
