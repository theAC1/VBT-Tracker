// Export im Logger-Textformat. Das Beispiel unter test/fixtures entsteht aus dem Schein-
// Sensor und liegt im Repo. Der Test prueft, dass der Exporter genau diese Datei erzeugt,
// und liest sie, wenn VBT_PYTHON gesetzt ist, mit dem echten analysis/vbt/logio.py.
//
//   Beispiel neu schreiben:  VBT_UPDATE_FIXTURE=1 npx vitest run test/export.test.ts
//   mit Python pruefen:      VBT_PYTHON=<pfad zu python> npx vitest run test/export.test.ts

import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { beforeAll, describe, expect, it } from 'vitest';
import { exportSet, type ExportResult, fmtScale, utcStamp } from '../src/export/loggerFormat';
import type { SetRecord } from '../src/session/recorder';
import { drive, setup, type Truth, until } from './helpers';

const FIXTURE = fileURLToPath(new URL('./fixtures/sim_20261202T150000Z_beispiel.log', import.meta.url));
const CHECKER = fileURLToPath(new URL('../scripts/check_export.py', import.meta.url));

async function makeExample(): Promise<{ rec: SetRecord; truth: Truth; out: ExportResult }> {
  const { clock, sensor, ctl, truth } = setup({ scenario: 'luecke', seed: 1 });
  await drive(clock, ctl.connect());
  const rec = await drive(clock, ctl.startSet());
  await clock.advance(2000);
  sensor.forceDisconnect(1000);
  await clock.advance(100);
  await until(clock, () => ctl.connState === 'connected', 20_000);
  await clock.advance(2900);
  await drive(clock, ctl.stopSet());
  await until(clock, () => rec.complete);
  sensor.shutdown();
  const out = exportSet(rec, { name: 'beispiel', note: 'Testbeispiel aus dem Schein-Sensor,\nSzenario mit Lücke und kurzem Abbruch' });
  return { rec, truth, out };
}

interface Parsed {
  meta: Record<string, string>;
  info: string[];
  seq: number[];
  t: number[];
  flags: number[];
  rows: number[][];
  notes: string[];
}

/** Zweite Lesart in TypeScript, nur fuer den Aufbau. Die eigentliche Probe ist logio.py. */
function parse(text: string): Parsed {
  const p: Parsed = { meta: {}, info: [], seq: [], t: [], flags: [], rows: [], notes: [] };
  const lines = text.split('\n').filter((l) => l.length);
  for (let i = 0; i < lines.length; i++) {
    const parts = lines[i].split(',');
    if (parts[0] === '#M') p.meta[parts[1]] = parts.slice(2).join(',');
    else if (parts[0] === '#I') p.info = parts;
    else if (parts[0] === '#B') {
      expect(parts[4]).toBe('1');
      p.seq.push(Number(parts[2]));
      p.t.push(Number(parts[3]));
      p.flags.push(Number(parts[5]));
      p.rows.push(lines[++i].split(',').map(Number));
    } else p.notes.push(lines[i]);
  }
  return p;
}

describe('Export im Logger-Textformat', () => {
  let ex: Awaited<ReturnType<typeof makeExample>>;
  beforeAll(async () => {
    ex = await makeExample();
    if (process.env.VBT_UPDATE_FIXTURE) writeFileSync(FIXTURE, ex.out.text);
  });

  it('erzeugt genau das Beispiel im Repo', () => {
    expect(existsSync(FIXTURE)).toBe(true);
    expect(ex.out.fileName).toBe('sim_20261202T150000Z_beispiel.log');
    expect(ex.out.text).toBe(readFileSync(FIXTURE, 'utf-8').replace(/\r\n/g, '\n'));
  });

  it('hat Kopf, Bloecke und Kennzeichnung als Simulation', () => {
    const p = parse(ex.out.text);
    expect(p.meta.simulation).toBe('ja');
    expect(p.meta.quelle).toMatch(/SIMULATION/);
    expect(p.meta.name).toBe('beispiel');
    expect(p.meta.note).toBe('Testbeispiel aus dem Schein-Sensor, Szenario mit Luecke und kurzem Abbruch');
    expect(p.info).toEqual(['#I', '0', 'SIMULATION_Schein-Sensor', '416', '0.000488', '0.07']);
    // device_id aus dem Info-Paket, acht Hex-Stellen
    expect(ex.out.text).toMatch(/^#M,device_id,0x[0-9a-f]{8}$/m);
    expect(p.meta.device_id).toBe(`0x${ex.rec.info.device_id.toString(16).padStart(8, '0')}`);
    expect(p.meta.device_id).toBe('0x51000001'); // Schein-Sensor mit Startwert 1
    expect(p.seq.length).toBe(ex.rec.count);
    for (let k = 1; k < p.seq.length; k++) {
      expect(p.seq[k]).toBeGreaterThan(p.seq[k - 1]);
      expect(p.t[k]).toBeGreaterThan(p.t[k - 1]);
    }
    // Der Satz laeuft ueber den Ueberlauf von t_us: die Zeit muss weiter steigen
    expect(p.t[p.t.length - 1]).toBeGreaterThan(2 ** 32);
    expect(p.t[0]).toBeLessThan(2 ** 32);
    expect(p.notes.some((n) => n.startsWith('#D,luecke,ab=1500,anzahl=37,gemeldet=ja'))).toBe(true);
    expect(p.flags.some((f) => f & 1)).toBe(true); // nachgeliefert
    expect(p.flags.filter((f) => f & 2)).toHaveLength(ex.rec.gaps.length);
  });

  it('Zeit pro Sample stimmt mit der wahren Zeit des Schein-Sensors auf zwei Raster des Zeitgebers (61 us)', () => {
    const p = parse(ex.out.text);
    const t0True = ex.truth.t.get(p.seq[0])!;
    for (let k = 0; k < p.seq.length; k++) {
      const dTrue = ex.truth.t.get(p.seq[k])! - t0True;
      expect(Math.abs(p.t[k] - p.t[0] - dTrue)).toBeLessThan(62); // je Zeitpunkt hoechstens ein Raster von 30.5 us
      expect(p.rows[k]).toEqual(ex.truth.data.get(p.seq[k]));
    }
  });

  it('Hilfen: Zeitstempel und Skalierung', () => {
    expect(utcStamp(new Date(Date.UTC(2026, 11, 2, 15, 4, 5, 678)))).toBe('20261202T150405Z');
    expect(fmtScale(Math.fround(0.000488))).toBe('0.000488');
    expect(fmtScale(Math.fround(0.07))).toBe('0.07');
  });

  const py = process.env.VBT_PYTHON;
  it.skipIf(!py)('analysis/vbt/logio.py liest das Beispiel (VBT_PYTHON)', () => {
    const json = execFileSync(py!, [CHECKER, FIXTURE], { encoding: 'utf-8', maxBuffer: 1 << 26 });
    const r = JSON.parse(json);
    expect(r.bad_lines).toBe(0);
    expect(r.meta.simulation).toBe('ja');
    expect(Object.keys(r.streams)).toEqual(['0']);
    const s = r.streams['0'];
    expect(s.n).toBe(ex.rec.count);
    expect(s.width).toBe(6);
    expect(s.odr_hz).toBe(416);
    expect(s.acc_g_per_lsb).toBe(0.000488);
    expect(s.seq_first).toBe(0);
    expect(s.t_monotonic).toBe(true);
    expect(s.first_row).toEqual(ex.truth.data.get(0));
    // echte Rate aus den Zeitstempeln, so wie usb_check.py sie rechnet
    expect(s.timing.fs).toBeGreaterThan(427.5);
    expect(s.timing.fs).toBeLessThan(428.6);
    expect(s.timing.lost).toBe(37);
    expect(s.timing.gaps).toBe(1);
  });
});

describe('Export bleibt ASCII', () => {
  it('schreibt Umlaute um und ersetzt Unlesbares', async () => {
    const { toAscii } = await import('../src/export/loggerFormat');
    expect(toAscii('Grösse Übung für Rücken, Straße, café')).toBe('Groesse Uebung fuer Ruecken, Strasse, cafe');
    expect(toAscii('Last 100 kg 💪')).toBe('Last 100 kg ??');
  });
});
