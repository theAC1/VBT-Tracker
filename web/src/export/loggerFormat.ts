// Export eines Satzes im Logger-Textformat, so wie analysis/vbt/logio.py es liest:
//   #M,<schluessel>,<wert>
//   #I,<imu>,<name>,<odr_hz>,<acc_g_per_lsb>,<gyro_dps_per_lsb>
//   #B,<imu>,<seq>,<t_us>,<count>,<flags>   danach <count> Zeilen ax,ay,az,gx,gy,gz
//
// Ein Block pro Sample (count = 1), wie der USB-Logger. Grund: logio rechnet fruehere
// Samples eines Blocks mit der Nennrate zurueck. Die echte Rate liegt aber rund 3 % hoeher
// (428 statt 416 Hz), groessere Bloecke wuerden die Zeitachse an jeder Blockgrenze
// verbiegen. Die Zeit jedes Samples kommt aus den Zeitankern der Pakete (timebase.ts),
// nie aus der Uhr des Handys. <seq> ist der sample_index aus dem Protokoll.

import { T_US_MODULUS } from '../protocol/constants';
import { SF_GAP_BEFORE, SF_REPLAY, SF_SAT, type SetRecord } from '../session/recorder';

export const EXPORT_VERSION = 'vbt-web 0.1.0';

export interface ExportMeta {
  name: string;
  note: string;
}

export interface ExportResult {
  fileName: string;
  text: string;
  samples: number;
}

/** Eine Zeile, ohne Zeilenumbrueche. Kommas sind im Wert von #M erlaubt (logio fuegt sie wieder zusammen). */
// Die Datei bleibt reines ASCII: logio.py oeffnet sie mit der Systemkodierung (unter Windows
// cp1252), Umlaute aus Name, Notiz oder Meldungen wuerden sonst verstuemmelt.
const TRANSLIT: Record<string, string> = { ä: 'ae', ö: 'oe', ü: 'ue', Ä: 'Ae', Ö: 'Oe', Ü: 'Ue', ß: 'ss' };

export function toAscii(s: string): string {
  return s
    .replace(/[äöüÄÖÜß]/g, (c) => TRANSLIT[c])
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/[^\x20-\x7e]/g, '?');
}

function oneLine(s: string): string {
  return toAscii(s.replace(/[\r\n\t]+/g, ' ')).trim();
}

/** Fuer Felder, in denen ein Komma die Spalten verschieben wuerde (#I-Name, Dateiname). */
function safeToken(s: string, fallback: string): string {
  const t = oneLine(s).replace(/[^A-Za-z0-9_-]+/g, '_').replace(/^_+|_+$/g, '');
  return t || fallback;
}

/** 20261202T150000Z, wie usb_record.py. */
export function utcStamp(d: Date): string {
  return d.toISOString().replace(/[-:]/g, '').replace(/\.\d+Z$/, 'Z');
}

/** float32 aus dem Info-Paket kurz und ohne Rundungsrauschen, zum Beispiel 0.000488. */
export function fmtScale(x: number): string {
  return String(Number(x.toPrecision(7)));
}

export function exportSet(rec: SetRecord, meta: ExportMeta): ExportResult {
  const info = rec.info;
  const tl = rec.timeline();
  const idx = rec.indices();
  const data = rec.data();
  const flags = rec.flags();
  let offset = 0;
  // Vor dem ersten Anker zurueckgerechnete Zeiten koennen kurz nach einem Ueberlauf negativ
  // werden. Dann alles um 2^32 verschieben, die Abstaende bleiben gleich.
  if (tl.tUs.length && tl.tUs[0] < 0) offset = T_US_MODULUS;

  const name = oneLine(meta.name) || `satz_${rec.setId}`;
  const lines: string[] = [];
  const m = (k: string, v: string | number) => lines.push(`#M,${k},${v}`);
  m('host_utc', utcStamp(rec.startedAt));
  m('name', name);
  m('note', oneLine(meta.note));
  if (rec.simulation) {
    m('simulation', 'ja');
    m('quelle', 'SIMULATION Schein-Sensor der Web-App, keine Messung');
  } else {
    m('simulation', 'nein');
    m('quelle', 'BLE Web-App');
  }
  m('geraet', oneLine(rec.deviceName));
  m('device_id', `0x${info.device_id.toString(16).padStart(8, '0')}`);
  m('firmware', `${info.fw_major}.${info.fw_minor}.${info.fw_patch}`);
  m('protokoll', `${info.proto_major}.${info.proto_minor}`);
  m('hw_rev', info.hw_rev);
  m('boot_count', rec.bootCount);
  m('set_id', rec.setId);
  m('att_mtu', info.att_mtu);
  // hw_rev 0 traegt die Test-Firmware (AP2). Sie hat keine Achsentabelle und sendet die Achsen
  // des Chips, wie der USB-Logger. Erst mit der HAL gilt die Zuordnung aus dem Protokoll.
  m('achsen', info.hw_rev === 0
    ? 'Chip-Achsen (hw_rev 0, Test-Firmware ohne Achsentabelle)'
    : 'Gehaeuse-Achsen (Protokoll Kap. 1)');
  m('samples', rec.count);
  m('satz_vollstaendig', rec.complete ? 'ja (LAST erhalten)' : 'nein (kein LAST erhalten)');
  if (rec.aborted) m('abgebrochen', oneLine(rec.aborted));
  m('luecken_gemeldet', `${rec.gaps.filter((g) => g.reported).length} Luecken, ${rec.lostReported} Samples`);
  m('luecken_ungemeldet', `${rec.gaps.filter((g) => !g.reported).length} Luecken, ${rec.lostUnreported} Samples`);
  m('doppelt_verworfen', rec.duplicates);
  m('pakete_live', rec.livePackets);
  m('pakete_nachgeliefert', rec.replayPackets);
  m('pakete_ohne_zeit', rec.packetsWithoutTime);
  m('anschlag_samples', rec.satSamples);
  m('zeitbasis', {
    anchors: 'Zeitanker der Pakete, dazwischen linear nach Index interpoliert, an den Enden mit der Regressionsrate',
    single_anchor_nominal: 'nur ein Zeitanker, Abstand mit der Nennrate gerechnet',
    nominal_only: 'kein Zeitanker, Zeit aus Index und Nennrate (ab 0)',
  }[tl.source]);
  m('zeitanker', tl.anchors);
  if (tl.fit) m('rate_aus_ankern_hz', tl.fit.rateHz.toFixed(3));
  m('flags_bits', '1 nachgeliefert, 2 davor fehlen Samples, 8 am Anschlag');
  m('export', EXPORT_VERSION);
  for (const g of rec.gaps) lines.push(`#D,luecke,ab=${g.from},anzahl=${g.count},gemeldet=${g.reported ? 'ja' : 'nein'}`);
  const imuName = rec.simulation ? 'SIMULATION_Schein-Sensor' : `VBT_BLE_${safeToken(rec.deviceName, 'Sensor')}`;
  lines.push(`#I,0,${imuName},${info.odr_hz},${fmtScale(info.acc_g_per_lsb)},${fmtScale(info.gyro_dps_per_lsb)}`);
  for (let k = 0; k < idx.length; k++) {
    const f = flags[k] & (SF_REPLAY | SF_GAP_BEFORE | SF_SAT);
    const d = data.subarray(6 * k, 6 * k + 6);
    lines.push(`#B,0,${idx[k]},${tl.tUs[k] + offset},1,${f}`);
    lines.push(`${d[0]},${d[1]},${d[2]},${d[3]},${d[4]},${d[5]}`);
  }
  const prefix = rec.simulation ? 'sim_' : '';
  const fileName = `${prefix}${utcStamp(rec.startedAt)}_${safeToken(name, 'satz')}.log`;
  return { fileName, text: lines.join('\n') + '\n', samples: rec.count };
}
