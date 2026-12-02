// Verbindungsaufbau, Wiederverbinden und Nachfordern in Faellen, in denen etwas scheitert:
// STREAM_START abgelehnt (MTU noch 23), Trennen waehrend eines Versuchs, Fehler nach dem
// GATT-Verbinden. Dazu Export-Stand eines Satzes. Alles gegen Schein-Sensor oder Attrappen.
import { afterEach, describe, expect, it, vi } from 'vitest';
import { exportSet } from '../src/export/loggerFormat';
import { Listeners, type SensorLink } from '../src/link/types';
import { WebBluetoothLink } from '../src/link/webBluetooth';
import * as P from '../src/protocol';
import { SessionController } from '../src/session/controller';
import { SetRecord } from '../src/session/recorder';
import { ManualClock } from '../src/util/clock';
import { checkComplete, drive, setup, until } from './helpers';

const NOT_FETCHED = /noch nicht vollständig abgeholt/;

function streamActive(status: Uint8Array): boolean {
  return (P.decodeStatus(status).flags & P.ST_STREAM_ACTIVE) !== 0;
}

describe('STREAM_START nach dem Wiederverbinden (B1)', () => {
  it('MTU kurz auf 23: STREAM_START wird wiederholt, der Satz kommt vollständig an', async () => {
    const { clock, sensor, link, ctl, truth, log } = setup({ scenario: 'bewegt', mtuDelayMs: 2500 });
    await drive(clock, ctl.connect());
    // erster Start: auch hier zuerst Status 6, dann angenommen
    const rec = await drive(clock, ctl.startSet());
    expect(log.some((l) => l.startsWith('STREAM_START: MTU'))).toBe(true);
    await clock.advance(3000);
    sensor.forceDisconnect(1000);
    await clock.advance(100);
    expect(ctl.connState).toBe('reconnecting');
    // Waehrend der Trennung: kein neuer Satz
    await expect(ctl.startSet()).rejects.toThrow(NOT_FETCHED);
    // Verbunden, aber STREAM_START noch abgelehnt: weiterhin kein neuer Satz, nicht "connected"
    await until(clock, () => link.connected && ctl.resumePending, 20_000, 5);
    await clock.advance(600);
    expect(link.connected).toBe(true);
    expect(ctl.connState).toBe('reconnecting');
    await expect(ctl.startSet()).rejects.toThrow(NOT_FETCHED);
    expect(ctl.records).toHaveLength(1);
    await until(clock, () => ctl.connState === 'connected', 20_000, 5);
    expect(ctl.resumePending).toBe(false);
    expect(streamActive(sensor.readStatus())).toBe(true);
    await clock.advance(2000);
    await drive(clock, ctl.stopSet());
    await until(clock, () => rec.complete);
    const last = Math.max(...truth.t.keys());
    expect(rec.complete).toBe(true);
    expect(rec.gaps).toHaveLength(0);
    expect(rec.count).toBe(last + 1);
    checkComplete(rec, truth, last);
    expect(ctl.stats.reconnects).toBe(1);
    sensor.shutdown();
  });

  it('STREAM_START bleibt länger als 10 s abgelehnt: trennen, neu verbinden, nie "connected" ohne Stream', async () => {
    const { clock, sensor, link, ctl, truth } = setup({ scenario: 'ruhig', bufSamples: 20_000 });
    const states: string[] = [];
    let connectedWithoutStream = 0;
    ctl.onChange(() => {
      states.push(ctl.connState);
      if (ctl.connState === 'connected' && link.connected && !streamActive(sensor.readStatus())) connectedWithoutStream++;
    });
    await drive(clock, ctl.connect());
    const rec = await drive(clock, ctl.startSet());
    await clock.advance(2000);
    sensor.opts.mtuDelayMs = 30_000; // nach jedem Verbinden 30 s MTU 23
    sensor.forceDisconnect(500);
    await clock.advance(100);
    await until(clock, () => !!ctl.problem && /Nachfordern von Satz/.test(ctl.problem), 30_000, 10);
    expect(link.connected).toBe(false); // getrennt statt verbunden ohne Stream
    expect(ctl.connState).toBe('reconnecting');
    expect(ctl.resumePending).toBe(true);
    await expect(ctl.startSet()).rejects.toThrow(NOT_FETCHED);
    // Sensor verhaelt sich wieder normal: der naechste Versuch klappt
    sensor.opts.mtuDelayMs = 0;
    await until(clock, () => ctl.connState === 'connected', 30_000, 10);
    expect(ctl.problem).toBeNull();
    await clock.advance(1000);
    await drive(clock, ctl.stopSet());
    await until(clock, () => rec.complete);
    const last = Math.max(...truth.t.keys());
    expect(rec.gaps).toHaveLength(0);
    expect(rec.count).toBe(last + 1);
    checkComplete(rec, truth, last);
    expect(connectedWithoutStream).toBe(0);
    expect(ctl.records).toHaveLength(1);
    sensor.shutdown();
  });

  it('Stream fuer einen neuen Satz wird nie angenommen: trennen, neu verbinden, Daten ab 0 nachfordern', async () => {
    const { clock, sensor, ctl, truth } = setup({ scenario: 'ruhig', mtuDelayMs: 30_000, bufSamples: 20_000 });
    await drive(clock, ctl.connect());
    await expect(drive(clock, ctl.startSet(), 30_000)).rejects.toThrow(/Stream für Satz 1 nicht angenommen/);
    expect(ctl.connState).toBe('reconnecting');
    expect(ctl.resumePending).toBe(true);
    const rec = ctl.current!;
    expect(rec.setId).toBe(1);
    sensor.opts.mtuDelayMs = 0;
    await until(clock, () => ctl.connState === 'connected', 30_000, 10);
    await clock.advance(1000);
    await drive(clock, ctl.stopSet());
    await until(clock, () => rec.complete);
    const last = Math.max(...truth.t.keys());
    expect(rec.count).toBe(last + 1);
    checkComplete(rec, truth, last);
    sensor.shutdown();
  });
});

describe('Trennen waehrend eines Verbindungsversuchs (N2)', () => {
  it('waehrend link.connect: bleibt getrennt', async () => {
    const { clock, sensor, link, ctl } = setup({ scenario: 'ruhig' });
    let calls = 0;
    const orig = link.connect.bind(link);
    link.connect = () => { calls++; return orig(); };
    await drive(clock, ctl.connect());
    await drive(clock, ctl.startSet());
    await clock.advance(500);
    sensor.forceDisconnect(0);
    await until(clock, () => calls === 2, 5000, 5); // Versuch laeuft, Verbinden dauert 40 ms
    expect(link.connected).toBe(false);
    await drive(clock, ctl.disconnect());
    expect(ctl.connState).toBe('disconnected');
    await clock.advance(10_000);
    expect(ctl.connState).toBe('disconnected');
    expect(link.connected).toBe(false);
    expect(streamActive(sensor.readStatus())).toBe(false);
    expect(ctl.stats.reconnects).toBe(0);
    expect(calls).toBe(2);
    sensor.shutdown();
  });

  it('waehrend afterConnect (STREAM_START wird wiederholt): bleibt getrennt', async () => {
    const { clock, sensor, link, ctl } = setup({ scenario: 'ruhig' });
    await drive(clock, ctl.connect());
    await drive(clock, ctl.startSet());
    await clock.advance(500);
    sensor.opts.mtuDelayMs = 5000;
    sensor.forceDisconnect(0);
    await until(clock, () => link.connected, 5000, 5);
    await clock.advance(700);
    expect(ctl.connState).toBe('reconnecting');
    await drive(clock, ctl.disconnect());
    await clock.advance(10_000);
    expect(ctl.connState).toBe('disconnected');
    expect(link.connected).toBe(false);
    expect(streamActive(sensor.readStatus())).toBe(false);
    sensor.shutdown();
  });
});

/** Attrappe einer Verbindung: antwortet auf jede Anfrage mit OK. Jeder GATT-Zugriff dauert
 *  10 ms; gezaehlt wird, wie viele gleichzeitig laufen. */
class FakeLink implements SensorLink {
  readonly kind = 'ble' as const;
  readonly name = 'Attrappe';
  connected = false;
  failReadInfo = false;
  connects = 0;
  disconnects = 0;
  active = 0;
  maxActive = 0;
  readonly statesAtStreamStart: string[] = [];
  ctl: SessionController | null = null;
  private readonly controlL = new Listeners<[Uint8Array]>();
  private readonly discL = new Listeners<[boolean]>();

  constructor(private readonly clock: ManualClock) {}

  async connect(): Promise<void> {
    this.connects++;
    this.connected = true;
  }

  async disconnect(): Promise<void> {
    this.disconnects++;
    if (!this.connected) return;
    this.connected = false;
    this.discL.emit(true);
  }

  private async op<T>(fn: () => T): Promise<T> {
    this.active++;
    this.maxActive = Math.max(this.maxActive, this.active);
    await new Promise<void>((r) => this.clock.setTimeout(r, 10));
    this.active--;
    if (!this.connected) throw new Error('GATT Server is disconnected');
    return fn();
  }

  readInfo(): Promise<Uint8Array> {
    return this.op(() => {
      if (this.failReadInfo) throw new Error('GATT Error: Not supported');
      return P.encodeInfo({
        proto_major: P.PROTO_MAJOR, proto_minor: P.PROTO_MINOR, fw_major: 0, fw_minor: 1, fw_patch: 0, hw_rev: 0,
        odr_hz: 416, acc_g_per_lsb: 0.000488, gyro_dps_per_lsb: 0.07, caps: P.CAP_RAW_STREAM | P.CAP_REPLAY,
        device_id: 0x12345678, buf_samples: 4096, att_mtu: 247, boot_count: 1,
      });
    });
  }

  readStatus(): Promise<Uint8Array> {
    return this.op(() => P.encodeStatus({
      state: P.STATE_IDLE, flags: P.ST_TIME_SET, set_id: 0, idx_head: 0, idx_tail: 0,
      batt_mv: 0, temp_c: P.TEMP_UNAVAILABLE, error: 0,
    }));
  }

  writeControl(data: Uint8Array): Promise<void> {
    return this.op(() => {
      const req = P.decodeRequest(data);
      if (req.opcode === P.OP_STREAM_START) this.statesAtStreamStart.push(this.ctl?.connState ?? '');
      const rsp = P.encodeResponse({ opcode: req.opcode, seq: req.seq, status: P.RSP_OK, payload: new Uint8Array(0) });
      queueMicrotask(() => this.controlL.emit(rsp));
    });
  }

  onControl(h: (d: Uint8Array) => void): void { this.controlL.add(h); }
  onStatus(): void {}
  onRaw(): void {}
  onDisconnect(h: (byUser: boolean) => void): void { this.discL.add(h); }
}

function fakeSetup() {
  const clock = new ManualClock();
  const link = new FakeLink(clock);
  const ctl = new SessionController(link, clock, { simulation: true });
  link.ctl = ctl;
  return { clock, link, ctl };
}

describe('Fehler nach dem GATT-Verbinden (N1, N3) und GATT nacheinander (N4)', () => {
  it('Lesen von Info scheitert: Verbindung wird getrennt, Anzeige zurueck auf getrennt', async () => {
    const { clock, link, ctl } = fakeSetup();
    link.failReadInfo = true;
    await expect(drive(clock, ctl.connect())).rejects.toThrow(/Not supported/);
    expect(link.connected).toBe(false);
    expect(link.disconnects).toBeGreaterThan(0);
    expect(ctl.connState).toBe('disconnected');
    expect(ctl.problem).toMatch(/Verbinden fehlgeschlagen/);
    await clock.advance(10_000);
    expect(link.connects).toBe(1); // kein Wiederverbinden nach einem gescheiterten ersten Versuch
  });

  it('"connected" erst nach afterConnect, alle GATT-Zugriffe nacheinander', async () => {
    const { clock, link, ctl } = fakeSetup();
    await drive(clock, ctl.connect());
    expect(link.statesAtStreamStart).toEqual(['connecting']);
    expect(ctl.connState).toBe('connected');
    await drive(clock, Promise.all([ctl.identify(), ctl.identify(), ctl.command(P.OP_PING), ctl.startSet()]));
    expect(link.maxActive).toBe(1);
  });

  describe('Web Bluetooth mit Attrappe des Browsers', () => {
    afterEach(() => vi.unstubAllGlobals());

    it('Dienst nicht gefunden: GATT wird getrennt, Controller meldet getrennt', async () => {
      const handlers: (() => void)[] = [];
      let gattDisconnects = 0;
      const gatt = {
        connected: false,
        async connect() {
          gatt.connected = true;
          return { getPrimaryService: async () => { throw new Error('NotFoundError: No Services matching UUID found'); } };
        },
        disconnect() {
          gattDisconnects++;
          if (!gatt.connected) return;
          gatt.connected = false;
          for (const h of handlers) h();
        },
      };
      const device = { name: 'VBT-TEST', gatt, addEventListener: (_t: string, h: () => void) => handlers.push(h) };
      vi.stubGlobal('navigator', { bluetooth: { requestDevice: async () => device } });
      const link = await WebBluetoothLink.choose();
      const clock = new ManualClock();
      const ctl = new SessionController(link, clock, { simulation: false });
      await expect(drive(clock, ctl.connect())).rejects.toThrow(/NotFoundError/);
      expect(gatt.connected).toBe(false);
      expect(gattDisconnects).toBe(1);
      expect(ctl.connState).toBe('disconnected');
      await clock.advance(10_000);
      expect(gatt.connected).toBe(false);
    });
  });
});

describe('Export-Stand eines Satzes (N5)', () => {
  function raw(index: number, n: number): P.RawPacket {
    return {
      type: P.RAW_TYPE_IMU6, flags: 0, set_id: 1, sample_index: index, t_us: 1000 + index * 2400,
      t_off: n - 1, n, samples: new Int16Array(6 * n),
    };
  }

  it('Export mitten im Satz zaehlt nur fuer die Samples, die damals da waren', () => {
    const info = P.decodeInfo(P.encodeInfo({
      proto_major: P.PROTO_MAJOR, proto_minor: P.PROTO_MINOR, fw_major: 0, fw_minor: 1, fw_patch: 0, hw_rev: 0,
      odr_hz: 416, acc_g_per_lsb: 0.000488, gyro_dps_per_lsb: 0.07, caps: 0,
      device_id: 1, buf_samples: 4096, att_mtu: 247, boot_count: 1,
    }));
    const rec = new SetRecord(1, 1, info, true, 'Test', new Date(Date.UTC(2026, 11, 2)));
    expect(rec.hasUnexported).toBe(false);
    rec.ingest(raw(0, 10));
    expect(rec.hasUnexported).toBe(true);
    const out = exportSet(rec, { name: 'x', note: '' });
    rec.markExported(out.samples);
    expect(rec.hasUnexported).toBe(false);
    expect(rec.fullyExported).toBe(true);
    rec.ingest(raw(10, 10));
    expect(rec.hasUnexported).toBe(true);
    expect(rec.fullyExported).toBe(false);
    rec.markExported(exportSet(rec, { name: 'x', note: '' }).samples);
    expect(rec.hasUnexported).toBe(false);
  });
});

describe('Session beenden mit fehlendem Rest (N6)', () => {
  it('restMissing gilt nach STOP_SET, bis LAST da ist', async () => {
    const { clock, sensor, ctl } = setup({ scenario: 'ruhig', attMtu: 104 });
    await drive(clock, ctl.connect());
    const rec = await drive(clock, ctl.startSet());
    await clock.advance(1500);
    sensor.forceDisconnect(3000);
    await clock.advance(200);
    await until(clock, () => ctl.connState === 'connected', 20_000);
    await drive(clock, ctl.stopSet());
    expect(rec.complete).toBe(false);
    expect(ctl.restMissing()).toBe(true);
    await until(clock, () => rec.complete, 20_000);
    expect(ctl.restMissing()).toBe(false);
    sensor.shutdown();
  });
});
