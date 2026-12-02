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
  /** STREAM_START wird so lange wiederholt (Status 4, Status 6, keine Antwort, GATT-Fehler). */
  streamRetryMs?: number;
  /** Pause zwischen zwei Versuchen von STREAM_START. */
  streamRetryIntervalMs?: number;
}

/** Ablehnung von STREAM_START, die eine Wiederholung nicht behebt. */
class FatalStreamError extends Error {}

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
  /** Letzter Fehler beim Verbinden oder Nachfordern, fuer die Anzeige. null, sobald verbunden. */
  problem: string | null = null;
  /** true, solange der Stream eines unvollstaendigen Satzes nicht wieder laeuft. Dann wird
   *  kein neuer Satz gestartet, weil START_SET den Rest auf dem Sensor verwerfen wuerde. */
  resumePending = false;
  private bootCount: number | null = null;
  private seq = 0;
  private readonly pending = new Map<number, PendingCmd>();
  private wantConnected = false;
  /** Zaehlt jedes Verbinden und Trennen durch die App. Ein Versuch mit alter Nummer bricht ab. */
  private gen = 0;
  /** Ein Verbindungsversuch (connect und afterConnect) laeuft. */
  private connecting = false;
  private gattQueue: Promise<unknown> = Promise.resolve();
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
      streamRetryMs: 10_000,
      streamRetryIntervalMs: 500,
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
  // Ablauf: establish() verbindet und arbeitet afterConnect() ab. Erst danach heisst der
  // Zustand "connected". Scheitert etwas nach dem Verbinden, wird die Verbindung getrennt.
  // Beim ersten Verbinden geht es dann zurueck auf "disconnected", sonst in die Schleife zum
  // Wiederverbinden. Will die App nicht mehr verbunden sein (Trennen, anderer Sensor), bricht
  // jeder Schritt ab und trennt.
  async connect(): Promise<void> {
    this.wantConnected = true;
    this.gen++;
    this.attempt = 0;
    this.problem = null;
    this.setConn('connecting');
    try {
      await this.establish();
    } catch (e) {
      this.log(`Verbinden fehlgeschlagen: ${errText(e)}`);
      if (this.wantConnected) this.problem = `Verbinden fehlgeschlagen: ${errText(e)}`;
      this.wantConnected = false;
      this.setConn('disconnected');
      throw e;
    }
  }

  async disconnect(): Promise<void> {
    this.wantConnected = false;
    this.gen++;
    if (this.reconnectTimer !== null) this.clock.clearTimeout(this.reconnectTimer);
    this.reconnectTimer = null;
    this.setConn('disconnected');
    // Immer an die Verbindung weitergeben: auch eine halb aufgebaute (GATT verbunden,
    // Dienste noch nicht gefunden) muss getrennt werden.
    await this.link.disconnect().catch(() => {});
  }

  private setConn(s: ConnState): void {
    this.connState = s;
    this.changed();
  }

  /** Verbinden und afterConnect, danach "connected". Wirft, wenn etwas scheitert, und
   *  laesst dann keine Verbindung offen. */
  private async establish(): Promise<void> {
    const gen = this.gen;
    this.connecting = true;
    try {
      await this.link.connect();
      this.ensureWanted(gen);
      await this.afterConnect(gen);
      this.ensureWanted(gen);
    } catch (e) {
      await this.link.disconnect().catch(() => {});
      throw e;
    } finally {
      this.connecting = false;
    }
    this.problem = null;
    this.setConn('connected');
  }

  private ensureWanted(gen: number): void {
    if (!this.wantConnected || gen !== this.gen) throw new CommandError('Verbindungsaufbau abgebrochen, Trennen gewünscht');
  }

  private handleDisconnect(byUser: boolean): void {
    for (const [seq, p] of this.pending) {
      this.clock.clearTimeout(p.timer);
      p.reject(new CommandError('Verbindung getrennt'));
      this.pending.delete(seq);
    }
    // Waehrend eines Verbindungsversuchs entscheidet der Versuch selbst, wie es weitergeht.
    if (this.connecting) return;
    if (!this.wantConnected) {
      this.setConn('disconnected');
      this.log('Getrennt');
      return;
    }
    // Die App hat selbst getrennt, weil etwas gescheitert ist. Wer getrennt hat, plant neu.
    if (byUser) return;
    this.stats.drops++;
    this.log('Verbindung verloren, verbinde neu');
    if (this.current && !this.current.complete && !this.current.aborted) this.resumePending = true;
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
      await this.establish();
    } catch (e) {
      this.log(`Wiederverbinden: ${errText(e)}`);
      if (!this.wantConnected) return;
      // Verbindung ist getrennt (establish), also neu versuchen. Nie verbunden ohne Stream.
      this.problem = `Wiederverbinden gescheitert: ${errText(e)}. Die Verbindung ist getrennt, neuer Versuch folgt.`;
      this.changed();
      this.scheduleReconnect();
      return;
    }
    this.stats.reconnects++;
    this.log('Wieder verbunden');
  }

  /** Trennt nach einem Fehler und geht in die Schleife zum Wiederverbinden. */
  private async dropAndReconnect(reason: string): Promise<void> {
    this.problem = reason;
    this.log(reason);
    if (this.current && !this.current.complete && !this.current.aborted) this.resumePending = true;
    if (!this.wantConnected) return;
    this.setConn('reconnecting');
    await this.link.disconnect().catch(() => {});
    this.attempt = 0;
    this.scheduleReconnect();
  }

  /** Kap. 5.2 und 6: nach jedem Verbinden Info, Status, Uhrzeit, Stream. */
  private async afterConnect(gen: number): Promise<void> {
    const info = P.decodeInfo(await this.gatt(() => this.link.readInfo()));
    this.ensureWanted(gen);
    this.info = info;
    this.protoOk = info.proto_major === P.PROTO_MAJOR;
    if (!this.protoOk) {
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
      this.resumePending = false;
    }
    this.bootCount = info.boot_count;
    const status = P.decodeStatus(await this.gatt(() => this.link.readStatus()));
    this.ensureWanted(gen);
    this.status = status;

    if (!(status.flags & P.ST_TIME_SET)) {
      const unix = Math.floor(this.opts.wallClock().getTime() / 1000) >>> 0;
      await this.command(P.OP_SET_TIME, { unix_s: unix });
      this.ensureWanted(gen);
    }

    const rec = this.resumeRecord(status);
    if (!rec || rec.complete) {
      // Nichts nachzuliefern, nur live. Scheitert das, geht nichts verloren: der naechste
      // Satz fordert seinen Stream selbst an (startSet).
      this.resumePending = false;
      const rsp = await this.command(P.OP_STREAM_START, { ab_index: P.STREAM_LIVE_ONLY });
      if (rsp.status !== P.RSP_OK) this.log(`STREAM_START (nur live) abgelehnt: ${rspName(rsp.status)}`);
      return;
    }
    // Ein unvollstaendiger Satz liegt auf dem Sensor. Bis sein Stream wieder laeuft, darf
    // kein neuer Satz starten, START_SET wuerde den Rest verwerfen.
    this.resumePending = true;
    try {
      await this.streamStartRetry(() => rec.nextIndex, gen);
    } catch (e) {
      throw new CommandError(`Nachfordern von Satz ${rec.setId} gescheitert (${errText(e)})`);
    }
    this.resumePending = false;
    this.log(`STREAM_START ab Index ${rec.nextIndex}`);
  }

  /** STREAM_START mit Wiederholung. Status 6 (MTU noch zu klein), Status 4 (beschaeftigt),
   *  keine Antwort und GATT-Fehler werden alle streamRetryIntervalMs wiederholt, bis
   *  streamRetryMs um sind. Jeder Versuch nimmt den dann aktuellen Index. */
  private async streamStartRetry(index: () => number, gen: number): Promise<void> {
    const deadline = this.clock.now() + this.opts.streamRetryMs;
    let tries = 0;
    for (;;) {
      let why: string;
      tries++;
      try {
        const rsp = await this.command(P.OP_STREAM_START, { ab_index: index() });
        if (rsp.status === P.RSP_OK) {
          if (tries > 1) this.log(`STREAM_START angenommen nach ${tries} Versuchen`);
          return;
        }
        why = rspName(rsp.status);
        if (rsp.status !== P.RSP_MTU_TOO_SMALL && rsp.status !== P.RSP_BUSY) throw new FatalStreamError(`STREAM_START: ${why}`);
      } catch (e) {
        if (e instanceof FatalStreamError) throw e;
        why = errText(e);
      }
      this.ensureWanted(gen);
      if (!this.link.connected) throw new CommandError(`STREAM_START: ${why}, Verbindung weg`);
      if (this.clock.now() + this.opts.streamRetryIntervalMs > deadline) {
        throw new CommandError(`STREAM_START nach ${tries} Versuchen nicht angenommen, zuletzt ${why}`);
      }
      if (tries === 1) this.log(`STREAM_START: ${why}, versuche es wieder`);
      await this.sleep(this.opts.streamRetryIntervalMs);
      this.ensureWanted(gen);
    }
  }

  private sleep(ms: number): Promise<void> {
    return new Promise((resolve) => this.clock.setTimeout(resolve, ms));
  }

  /** Alle Lese- und Schreibzugriffe auf GATT nacheinander. Chrome lehnt einen zweiten
   *  Zugriff ab, solange einer laeuft ("GATT operation already in progress"). */
  private gatt<T>(op: () => Promise<T>): Promise<T> {
    const run = this.gattQueue.then(op, op);
    this.gattQueue = run.catch(() => {});
    return run;
  }

  /** W2: Satz, der nach dem Verbinden nachzufordern ist, ab nextIndex (Kap. 6.2).
   *  null in IDLE, da gibt es nichts nachzuliefern (V2). */
  private resumeRecord(status: P.Status): SetRecord | null {
    const active = status.state === P.STATE_SET || status.state === P.STATE_PAUSE;
    if (!active) return null;
    const key = recordKey(this.bootCount!, status.set_id);
    let rec = this.records.find((r) => r.key === key && !r.aborted);
    if (!rec) {
      // Satz, den diese Seite nicht begonnen hat (zum Beispiel nach Neuladen): ab 0 holen.
      rec = this.newRecord(status.set_id);
      this.log(`Laufender Satz ${status.set_id} auf dem Sensor gefunden, hole ab Index 0`);
    }
    this.current = rec;
    return rec;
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
      await this.gatt(() => this.link.writeControl(P.encodeRequest(req)));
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
    if (this.connState !== 'connected' || !this.link.connected) throw new CommandError('nicht verbunden');
    if (!this.protoOk) throw new CommandError('Protokollversion unbekannt, keine Messung');
  }

  /** Der aktuelle Satz laeuft oder ist gestoppt, aber noch nicht vollstaendig angekommen. */
  restMissing(): boolean {
    const r = this.current, s = this.status;
    if (!r || r.complete || r.aborted || !s || s.set_id !== r.setId) return false;
    return s.state === P.STATE_SET || s.state === P.STATE_PAUSE;
  }

  async startSet(): Promise<SetRecord> {
    // START_SET verwirft den Puffer des gestoppten Satzes. Solange dessen Rest nicht wieder
    // fliesst, schuetzt die Regel "beschaeftigt" (Status 4) des Sensors nicht: kein Stream.
    if (this.resumePending) {
      const id = this.current ? `Satz ${this.current.setId}` : 'Der letzte Satz';
      throw new CommandError(`${id} ist noch nicht vollständig abgeholt. Ein neuer Satz würde den Rest auf dem Sensor verwerfen. Bitte warten, bis die Verbindung wieder steht und die Daten nachkommen.`);
    }
    this.requireReady();
    // V6: Info vor jedem Satz neu lesen, att_mtu kann sich geaendert haben.
    this.info = P.decodeInfo(await this.gatt(() => this.link.readInfo()));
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
      // Status 4 kommt auch, wenn die Warteschlange des Sensors voll ist.
      if (rsp.status === P.RSP_BUSY) throw new CommandError('Der Sensor liefert noch den letzten Satz oder ist beschäftigt. Gleich noch einmal starten.');
      if (rsp.status !== P.RSP_OK) throw new CommandError(`${P.OPCODE_NAMES[P.OP_START_SET]}: ${rspName(rsp.status)}`);
    } catch (e) {
      this.records.splice(this.records.indexOf(rec), 1);
      throw e;
    }
    this.current = rec;
    this.log(`Satz ${setId} gestartet`);
    // Ab Index 0 anfordern: was schon im Puffer liegt, kommt nach, danach live. Bis das steht,
    // gilt der Satz als nicht abgeholt.
    this.resumePending = true;
    this.changed();
    try {
      await this.streamStartRetry(() => rec.nextIndex, this.gen);
    } catch (e) {
      if (!this.wantConnected) throw e;
      const text = `Stream für Satz ${setId} nicht angenommen (${errText(e)}). Der Satz läuft auf dem Sensor weiter. Trenne und verbinde neu, dann werden die Daten nachgefordert.`;
      await this.dropAndReconnect(text);
      throw new CommandError(text);
    }
    this.resumePending = false;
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
