// Wiederaufnahme nach Verbindungsabbruch gegen den Schein-Sensor (Kap. 6, W2, V3, V4).
// Gepruft wird: kein Sample doppelt, keines still verloren, Werte gleich wie erzeugt.
import { describe, expect, it } from 'vitest';
import * as P from '../src/protocol';
import { checkComplete, drive, setup, until } from './helpers';

describe('Schein-Sensor ohne Abbruch', () => {
  it('liefert einen Satz lueckenlos mit LAST', async () => {
    const { clock, sensor, ctl, truth } = setup({ scenario: 'ruhig' });
    await drive(clock, ctl.connect());
    expect(ctl.info?.proto_minor).toBe(2);
    const rec = await drive(clock, ctl.startSet());
    await clock.advance(5000);
    await drive(clock, ctl.stopSet());
    await until(clock, () => rec.complete);
    const last = Math.max(...truth.t.keys());
    expect(rec.count).toBe(last + 1);
    expect(rec.gaps).toHaveLength(0);
    expect(rec.duplicates).toBe(0);
    checkComplete(rec, truth, last);
    // echte Rate 428 Hz statt 416: rund 2140 Samples in 5 s
    expect(rec.count).toBeGreaterThan(2000);
    expect(rec.timeline().fit!.rateHz).toBeCloseTo(428.06, 0);
    sensor.shutdown();
  });

  it('meldet Satzende auch, wenn beim STOP_SET schon alles gesendet ist (F8)', async () => {
    const { clock, ctl } = setup({ scenario: 'ruhig', attMtu: 31 }); // 1 Sample pro Paket
    await drive(clock, ctl.connect());
    const rec = await drive(clock, ctl.startSet());
    await clock.advance(1000);
    await drive(clock, ctl.stopSet());
    await until(clock, () => rec.complete);
    expect(rec.count).toBeGreaterThan(300);
  });
});

describe('Wiederaufnahme nach Abbruch', () => {
  it('kurzer Abbruch: fordert ab letztem Index plus 1 nach, nichts doppelt, nichts fehlt', async () => {
    const { clock, sensor, ctl, truth, log } = setup({ scenario: 'bewegt' });
    await drive(clock, ctl.connect());
    const rec = await drive(clock, ctl.startSet());
    await clock.advance(4000);
    const before = rec.nextIndex;
    sensor.forceDisconnect(3000);
    await clock.advance(100);
    expect(ctl.connState).toBe('reconnecting');
    await until(clock, () => ctl.connState === 'connected');
    expect(log.some((l) => l === `STREAM_START ab Index ${before}`)).toBe(true);
    await clock.advance(3000);
    expect(rec.replayPackets).toBeGreaterThan(0);
    await drive(clock, ctl.stopSet());
    await until(clock, () => rec.complete);
    const last = Math.max(...truth.t.keys());
    expect(rec.gaps).toHaveLength(0);
    expect(rec.count).toBe(last + 1);
    checkComplete(rec, truth, last);
    expect(ctl.stats.drops).toBe(1);
    expect(ctl.stats.reconnects).toBe(1);
    sensor.shutdown();
  });

  it('Abbruch laenger als der Puffer: Rest kommt nach, der ueberschriebene Teil ist als GAP gemeldet', async () => {
    const { clock, sensor, ctl, truth } = setup({ scenario: 'ruhig', bufSamples: 2000 }); // 4.7 s Puffer
    await drive(clock, ctl.connect());
    const rec = await drive(clock, ctl.startSet());
    await clock.advance(2000);
    sensor.forceDisconnect(8000);
    await clock.advance(100);
    await until(clock, () => ctl.connState === 'connected', 20_000);
    await clock.advance(2000);
    await drive(clock, ctl.stopSet());
    await until(clock, () => rec.complete);
    const last = Math.max(...truth.t.keys());
    expect(rec.gaps).toHaveLength(1);
    expect(rec.gaps[0].reported).toBe(true);
    expect(rec.gaps[0].count).toBeGreaterThan(1000);
    expect(rec.flags().some((f) => (f & 2) !== 0)).toBe(true);
    checkComplete(rec, truth, last);
    sensor.shutdown();
  });

  it('Szenario mit Abbruch laeuft durch, zweimal getrennt, Luecke nur beim langen Ausfall', async () => {
    const { clock, sensor, ctl, truth } = setup({ scenario: 'abbruch' });
    await drive(clock, ctl.connect());
    const rec = await drive(clock, ctl.startSet());
    await until(clock, () => ctl.stats.drops === 2 && ctl.connState === 'connected', 120_000, 100);
    await clock.advance(3000);
    await drive(clock, ctl.stopSet());
    await until(clock, () => rec.complete);
    const last = Math.max(...truth.t.keys());
    expect(ctl.stats.reconnects).toBe(2);
    expect(rec.gaps).toHaveLength(1);
    checkComplete(rec, truth, last);
    sensor.shutdown();
  });

  it('Abbruch nach STOP_SET: Rest und LAST kommen nach (V3)', async () => {
    const { clock, sensor, ctl, truth } = setup({ scenario: 'ruhig', attMtu: 104 });
    await drive(clock, ctl.connect());
    const rec = await drive(clock, ctl.startSet());
    await clock.advance(1500);
    sensor.forceDisconnect(1000);
    await clock.advance(200);
    // waehrend der Trennung laeuft der Satz weiter, Stopp per Taster ist hier nicht moeglich,
    // also nach dem Wiederverbinden stoppen und gleich wieder trennen
    await until(clock, () => ctl.connState === 'connected', 20_000);
    await drive(clock, ctl.stopSet());
    sensor.forceDisconnect(500);
    await until(clock, () => rec.complete, 20_000);
    const last = Math.max(...truth.t.keys());
    checkComplete(rec, truth, last);
    expect(rec.count).toBe(last + 1);
    sensor.shutdown();
  });

  it('neuer Satz wartet, bis der Rest des gestoppten Satzes angekommen ist (V19)', async () => {
    const { clock, sensor, ctl, truth } = setup({ scenario: 'ruhig', attMtu: 104 });
    await drive(clock, ctl.connect());
    const rec = await drive(clock, ctl.startSet());
    await clock.advance(1500);
    sensor.forceDisconnect(3000); // danach liegen rund 1300 Samples zum Nachliefern bereit
    await clock.advance(200);
    await until(clock, () => ctl.connState === 'connected', 20_000);
    await drive(clock, ctl.stopSet());
    expect(rec.complete).toBe(false);
    // sofort neu starten: der Sensor lehnt ab, statt den Rest zu verwerfen
    await expect(drive(clock, ctl.startSet())).rejects.toThrow(/liefert noch den letzten Satz/);
    expect(ctl.records).toHaveLength(1);
    await until(clock, () => rec.complete, 20_000);
    const last = Math.max(...truth.t.keys());
    checkComplete(rec, truth, last);
    const next = await drive(clock, ctl.startSet()); // jetzt geht es
    expect(next.setId).toBe(rec.setId + 1);
    sensor.shutdown();
  });

  it('Neustart des Sensors waehrend der Trennung: Satz gilt als abgebrochen (Kap. 5.2)', async () => {
    const { clock, sensor, ctl } = setup({ scenario: 'ruhig' });
    await drive(clock, ctl.connect());
    const rec = await drive(clock, ctl.startSet());
    await clock.advance(1000);
    await drive(clock, ctl.command(P.OP_REBOOT));
    await until(clock, () => ctl.stats.reconnects === 1, 20_000);
    expect(rec.aborted).toMatch(/neu gestartet/);
    expect(rec.count).toBeGreaterThan(0);
    expect(ctl.current).toBeNull();
    // neuer Satz nach dem Neustart geht
    const rec2 = await drive(clock, ctl.startSet());
    expect(rec2.bootCount).toBe(rec.bootCount + 1);
    sensor.shutdown();
  });
});

describe('Luecke in der HAL', () => {
  it('Szenario mit Luecke: jede verlorene Stelle ist als GAP gemeldet', async () => {
    const { clock, sensor, ctl, truth } = setup({ scenario: 'luecke' });
    await drive(clock, ctl.connect());
    const rec = await drive(clock, ctl.startSet());
    await clock.advance(12_000);
    await drive(clock, ctl.stopSet());
    await until(clock, () => rec.complete);
    const last = Math.max(...truth.t.keys());
    expect(truth.lost.size).toBeGreaterThan(0);
    expect(rec.lostReported).toBe(truth.lost.size);
    checkComplete(rec, truth, last);
    sensor.shutdown();
  });
});

describe('Schein-Sensor Kommandos', () => {
  it('antwortet nach Protokoll (W3, W4, F4, Kap. 7)', async () => {
    const { clock, ctl, sensor } = setup({ scenario: 'ruhig' });
    await drive(clock, ctl.connect());
    expect((await drive(clock, ctl.command(P.OP_IMU_CONFIG, { odr_hz: 208, acc_range_g: 8, gyro_range_dps: 1000 }))).status).toBe(P.RSP_NOT_SUPPORTED);
    expect((await drive(clock, ctl.command(P.OP_SET_LOAD, { last_dag: 1000 }))).status).toBe(P.RSP_NOT_SUPPORTED);
    expect((await drive(clock, ctl.command(0x77))).status).toBe(P.RSP_UNKNOWN_OPCODE);
    expect((await drive(clock, ctl.command(P.OP_STOP_SET))).status).toBe(P.RSP_NOT_ALLOWED);
    expect((await drive(clock, ctl.command(P.OP_START_SET, {}, new Uint8Array([1, 0, 0])))).status).toBe(P.RSP_INVALID_PARAM);
    const ping = await drive(clock, ctl.command(P.OP_PING, {}, new Uint8Array([1, 2, 3])));
    expect(Array.from(ping.payload)).toEqual([1, 2, 3]);
    await expect(drive(clock, ctl.command(0x90))).rejects.toThrow();
    sensor.shutdown();
  });

  it('END_SESSION im laufenden Satz wird abgelehnt, nach STOP_SET angenommen (V12)', async () => {
    const { clock, ctl, sensor } = setup({ scenario: 'ruhig' });
    await drive(clock, ctl.connect());
    const rec = await drive(clock, ctl.startSet());
    await clock.advance(1000);
    expect((await drive(clock, ctl.command(P.OP_END_SESSION))).status).toBe(P.RSP_NOT_ALLOWED);
    await expect(drive(clock, ctl.endSession())).rejects.toThrow('Zuerst den Satz stoppen');
    expect(ctl.status?.state).toBe(P.STATE_SET);
    await drive(clock, ctl.stopSet());
    await until(clock, () => rec.complete);
    await drive(clock, ctl.endSession());
    expect(ctl.status?.state).toBe(P.STATE_IDLE);
    sensor.shutdown();
  });

  it('STOP_SET waehrend des Einschwingens bricht den Start ab (V7)', async () => {
    const { clock, ctl, sensor } = setup({ scenario: 'ruhig' });
    await drive(clock, ctl.connect());
    expect((await drive(clock, ctl.command(P.OP_START_SET, { set_id: 5, last_dag: 0, exercise_id: 0 }))).status).toBe(P.RSP_OK);
    await clock.advance(50); // Einschwingzeit 200 ms, Index 0 laeuft noch nicht
    expect((await drive(clock, ctl.command(P.OP_STOP_SET))).status).toBe(P.RSP_OK);
    await clock.advance(1000);
    expect(ctl.status?.state).toBe(P.STATE_IDLE);
    expect(ctl.status?.idx_head).toBe(0);
    expect(ctl.stats.packets).toBe(0);
    sensor.shutdown();
  });

  it('nicht unterstuetzte Opcodes antworten 5, auch mit zu kurzer Nutzlast (wie die Test-Firmware)', async () => {
    const { clock, ctl, sensor } = setup({ scenario: 'ruhig' });
    await drive(clock, ctl.connect());
    for (const op of [P.OP_SET_LOAD, P.OP_IMU_CONFIG, P.OP_REP_REPLAY, P.OP_CAL_WRITE]) {
      expect((await drive(clock, ctl.command(op, {}, new Uint8Array(0)))).status).toBe(P.RSP_NOT_SUPPORTED);
      expect((await drive(clock, ctl.command(op, {}, new Uint8Array([1])))).status).toBe(P.RSP_NOT_SUPPORTED);
    }
    sensor.shutdown();
  });

  it('Option mtuDelayMs: nach dem Verbinden zuerst MTU 23 (Info, Status 6), danach die eingestellte', async () => {
    const { clock, ctl, sensor } = setup({ scenario: 'ruhig', attMtu: 104, mtuDelayMs: 1000 });
    await drive(clock, ctl.connect());
    expect(ctl.info?.att_mtu).toBe(23);
    expect((await drive(clock, ctl.command(P.OP_STREAM_START, { ab_index: 0 }))).status).toBe(P.RSP_MTU_TOO_SMALL);
    await clock.advance(1000);
    expect(P.decodeInfo(sensor.readInfo()).att_mtu).toBe(104);
    expect((await drive(clock, ctl.command(P.OP_STREAM_START, { ab_index: 0 }))).status).toBe(P.RSP_OK);
    sensor.shutdown();
  });

  it('STREAM_START bei MTU unter 31: Status 6', async () => {
    const { clock, ctl, sensor } = setup({ scenario: 'ruhig', attMtu: 23 });
    await drive(clock, ctl.connect()); // afterConnect meldet die Ablehnung nur im Protokoll
    expect((await drive(clock, ctl.command(P.OP_STREAM_START, { ab_index: 0 }))).status).toBe(P.RSP_MTU_TOO_SMALL);
    sensor.shutdown();
  });

  it('Nachlieferung bei MTU 104 bringt Pakete ohne Zeit (t_off 0xFF), die Zeit kommt aus den Nachbarn', async () => {
    const { clock, sensor, ctl, truth } = setup({ scenario: 'ruhig', attMtu: 104 });
    await drive(clock, ctl.connect());
    const rec = await drive(clock, ctl.startSet());
    await clock.advance(1000);
    sensor.forceDisconnect(2000);
    await clock.advance(100);
    await until(clock, () => ctl.connState === 'connected', 20_000);
    await clock.advance(1000);
    await drive(clock, ctl.stopSet());
    await until(clock, () => rec.complete);
    expect(rec.packetsWithoutTime).toBeGreaterThan(0);
    const tl = rec.timeline();
    expect(tl.source).toBe('anchors');
    const idx = rec.indices();
    const t0 = truth.t.get(0)!;
    let worst = 0;
    for (let k = 0; k < idx.length; k++) {
      const tTrue = truth.t.get(idx[k])! % 2 ** 32;
      // Vergleich ohne Ueberlauf: beide relativ zum ersten Sample
      const d = Math.abs((tl.tUs[k] - tl.tUs[0]) - (tTrue - (t0 % 2 ** 32) + (tTrue < t0 % 2 ** 32 ? 2 ** 32 : 0)));
      worst = Math.max(worst, d);
    }
    // Raster des Zeitgebers 30.5 us, Interpolation zwischen Ankern
    expect(worst).toBeLessThan(62); // zwei Raster von 30.5 us
    sensor.shutdown();
  });
});
