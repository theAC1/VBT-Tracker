// Kodierer und Dekodierer fuer Info, Status, Control (Anfrage, Antwort, Ereignis) und Raw.
// Reiner Code ohne DOM und ohne Bluetooth. Spiegelt protocol/vbtproto.py, die Feldnamen
// sind die aus dem Protokoll, damit der Vergleich mit den Testvektoren direkt geht.

import {
  ATT_OVERHEAD, CAP_NAMES, EVENT_OPCODE_MIN, EVT_BUTTON, INFO_SIZE, OPCODE_NAMES,
  OP_IMU_CONFIG, OP_REP_REPLAY, OP_SET_LOAD, OP_SET_TIME, OP_START_SET, OP_STREAM_START,
  RAW_FLAG_NAMES, RAW_HEADER_SIZE, RAW_TYPE_IMU6, RSP_NAMES, RSP_OK, SAMPLE_SIZE,
  SAT_THRESHOLD, STATE_NAMES, STATUS_FLAG_NAMES, STATUS_SIZE, T_OFF_NONE,
} from './constants';

export type ProtocolErrorCode = 'too_short' | 'unknown_type' | 'bad_params' | 'out_of_range' | 'bad_t_off';

/** Beim Dekodieren: too_short, unknown_type, bad_params. Nur beim Kodieren: out_of_range, bad_t_off. */
export class ProtocolError extends Error {
  constructor(public readonly code: ProtocolErrorCode, message: string) {
    super(`${code}: ${message}`);
    this.name = 'ProtocolError';
  }
}

function need(data: Uint8Array, size: number, what: string): void {
  if (data.length < size) throw new ProtocolError('too_short', `${what}: ${data.length} Byte, mindestens ${size}`);
}

function view(data: Uint8Array): DataView {
  return new DataView(data.buffer, data.byteOffset, data.byteLength);
}

function checkInt(value: number, min: number, max: number, name: string): number {
  if (!Number.isInteger(value) || value < min || value > max) {
    throw new ProtocolError('out_of_range', `${name} = ${value} liegt nicht in ${min}..${max}`);
  }
  return value;
}

const U8 = 0xff;
const U16 = 0xffff;
const U32 = 0xffffffff;

/** Namen der gesetzten, bekannten Bits. Unbekannte Bits werden uebergangen (Kap. 8). */
export function flagNames(value: number, names: Record<number, string>): string[] {
  return Object.keys(names).map(Number).sort((a, b) => a - b)
    .filter((bit) => ((value >>> bit) & 1) === 1).map((bit) => names[bit]);
}

export function toHex(data: Uint8Array): string {
  let s = '';
  for (const b of data) s += b.toString(16).padStart(2, '0');
  return s;
}

export function fromHex(hex: string): Uint8Array {
  const clean = hex.replace(/0x|[\s:,-]/gi, '');
  if (clean.length % 2 !== 0 || /[^0-9a-f]/i.test(clean)) throw new Error(`kein Hex: ${hex}`);
  const out = new Uint8Array(clean.length / 2);
  for (let i = 0; i < out.length; i++) out[i] = parseInt(clean.slice(2 * i, 2 * i + 2), 16);
  return out;
}

// ---------- Info (Kap. 4.1) ----------
export interface Info {
  proto_major: number;
  proto_minor: number;
  fw_major: number;
  fw_minor: number;
  fw_patch: number;
  hw_rev: number;
  odr_hz: number;
  acc_g_per_lsb: number;
  gyro_dps_per_lsb: number;
  caps: number;
  device_id: number;
  buf_samples: number;
  att_mtu: number;
  boot_count: number;
}

/** Zusaetzliche Bytes am Ende werden ignoriert (Kap. 8). */
export function decodeInfo(data: Uint8Array): Info {
  need(data, INFO_SIZE, 'Info');
  const v = view(data);
  return {
    proto_major: v.getUint8(0),
    proto_minor: v.getUint8(1),
    fw_major: v.getUint8(2),
    fw_minor: v.getUint8(3),
    fw_patch: v.getUint8(4),
    hw_rev: v.getUint8(5),
    odr_hz: v.getUint16(6, true),
    acc_g_per_lsb: v.getFloat32(8, true),
    gyro_dps_per_lsb: v.getFloat32(12, true),
    caps: v.getUint32(16, true),
    device_id: v.getUint32(20, true),
    buf_samples: v.getUint16(24, true),
    att_mtu: v.getUint16(26, true),
    boot_count: v.getUint16(28, true),
  };
}

export function encodeInfo(i: Info): Uint8Array {
  const out = new Uint8Array(INFO_SIZE);
  const v = view(out);
  v.setUint8(0, checkInt(i.proto_major, 0, U8, 'proto_major'));
  v.setUint8(1, checkInt(i.proto_minor, 0, U8, 'proto_minor'));
  v.setUint8(2, checkInt(i.fw_major, 0, U8, 'fw_major'));
  v.setUint8(3, checkInt(i.fw_minor, 0, U8, 'fw_minor'));
  v.setUint8(4, checkInt(i.fw_patch, 0, U8, 'fw_patch'));
  v.setUint8(5, checkInt(i.hw_rev, 0, U8, 'hw_rev'));
  v.setUint16(6, checkInt(i.odr_hz, 0, U16, 'odr_hz'), true);
  v.setFloat32(8, i.acc_g_per_lsb, true);
  v.setFloat32(12, i.gyro_dps_per_lsb, true);
  v.setUint32(16, checkInt(i.caps, 0, U32, 'caps'), true);
  v.setUint32(20, checkInt(i.device_id, 0, U32, 'device_id'), true);
  v.setUint16(24, checkInt(i.buf_samples, 0, U16, 'buf_samples'), true);
  v.setUint16(26, checkInt(i.att_mtu, 0, U16, 'att_mtu'), true);
  v.setUint16(28, checkInt(i.boot_count, 0, U16, 'boot_count'), true);
  return out;
}

// ---------- Status (Kap. 4.2) ----------
export interface Status {
  state: number;
  flags: number;
  set_id: number;
  idx_head: number;
  idx_tail: number;
  batt_mv: number;
  temp_c: number;
  error: number;
}

export function decodeStatus(data: Uint8Array): Status {
  need(data, STATUS_SIZE, 'Status');
  const v = view(data);
  return {
    state: v.getUint8(0),
    flags: v.getUint8(1),
    set_id: v.getUint16(2, true),
    idx_head: v.getUint32(4, true),
    idx_tail: v.getUint32(8, true),
    batt_mv: v.getUint16(12, true),
    temp_c: v.getInt8(14),
    error: v.getUint8(15),
  };
}

export function encodeStatus(s: Status): Uint8Array {
  const out = new Uint8Array(STATUS_SIZE);
  const v = view(out);
  v.setUint8(0, checkInt(s.state, 0, U8, 'state'));
  v.setUint8(1, checkInt(s.flags, 0, U8, 'flags'));
  v.setUint16(2, checkInt(s.set_id, 0, U16, 'set_id'), true);
  v.setUint32(4, checkInt(s.idx_head, 0, U32, 'idx_head'), true);
  v.setUint32(8, checkInt(s.idx_tail, 0, U32, 'idx_tail'), true);
  v.setUint16(12, checkInt(s.batt_mv, 0, U16, 'batt_mv'), true);
  v.setInt8(14, checkInt(s.temp_c, -128, 127, 'temp_c'));
  v.setUint8(15, checkInt(s.error, 0, U8, 'error'));
  return out;
}

// ---------- Control (Kap. 4.3) ----------
export interface Request { opcode: number; seq: number; payload: Uint8Array }
export interface Response { opcode: number; seq: number; status: number; payload: Uint8Array }
export interface ControlEvent { opcode: number; payload: Uint8Array }
export type Notify = ({ kind: 'response' } & Response) | ({ kind: 'event' } & ControlEvent);

type FieldType = 'u8' | 'u16' | 'u32' | 'pad8';
type Layout = ReadonlyArray<readonly [string, FieldType]>;
export type Params = Record<string, number>;

const SIZES: Record<FieldType, number> = { u8: 1, u16: 2, u32: 4, pad8: 1 };
const MAX: Record<FieldType, number> = { u8: U8, u16: U16, u32: U32, pad8: 0 };

// "pad8" ist ein reserviertes Byte: wird als 0 geschrieben und beim Lesen uebergangen.
const REQUEST_PARAMS: Record<number, Layout> = {
  [OP_SET_TIME]: [['unix_s', 'u32']],
  [OP_START_SET]: [['set_id', 'u16'], ['last_dag', 'u16'], ['exercise_id', 'u8'], ['', 'pad8']],
  [OP_SET_LOAD]: [['last_dag', 'u16']],
  [OP_STREAM_START]: [['ab_index', 'u32']],
  [OP_IMU_CONFIG]: [['odr_hz', 'u16'], ['acc_range_g', 'u8'], ['', 'pad8'], ['gyro_range_dps', 'u16']],
  [OP_REP_REPLAY]: [['set_id', 'u16']],
};
// F2: Antwort auf IMU_CONFIG wie die Anfrage. Alle anderen Antworten ausser PING ohne Nutzdaten.
const RESPONSE_PARAMS: Record<number, Layout> = { [OP_IMU_CONFIG]: REQUEST_PARAMS[OP_IMU_CONFIG] };
const EVENT_PARAMS: Record<number, Layout> = { [EVT_BUTTON]: [['art', 'u8']] };

function layoutSize(layout: Layout): number {
  return layout.reduce((s, [, t]) => s + SIZES[t], 0);
}

function packParams(table: Record<number, Layout>, opcode: number, params: Params): Uint8Array {
  const layout = table[opcode];
  const given = Object.keys(params);
  if (!layout) {
    if (given.length) throw new ProtocolError('bad_params', `Opcode 0x${opcode.toString(16)} hat keine benannten Felder`);
    return new Uint8Array(0);
  }
  const names = layout.filter(([, t]) => t !== 'pad8').map(([n]) => n);
  if (given.length !== names.length || !names.every((n) => n in params)) {
    throw new ProtocolError('bad_params', `Opcode 0x${opcode.toString(16)} erwartet ${names.join(', ')}`);
  }
  const out = new Uint8Array(layoutSize(layout));
  const v = view(out);
  let off = 0;
  for (const [name, t] of layout) {
    if (t !== 'pad8') {
      const x = checkInt(params[name], 0, MAX[t], name);
      if (t === 'u8') v.setUint8(off, x);
      else if (t === 'u16') v.setUint16(off, x, true);
      else v.setUint32(off, x, true);
    }
    off += SIZES[t];
  }
  return out;
}

/** F4: zu kurze Nutzdaten sind ein Fehler, ueberzaehlige Bytes werden ignoriert (Kap. 8). */
function unpackParams(table: Record<number, Layout>, opcode: number, payload: Uint8Array): Params {
  const layout = table[opcode];
  if (!layout) return {};
  const size = layoutSize(layout);
  if (payload.length < size) {
    throw new ProtocolError('bad_params', `Opcode 0x${opcode.toString(16)}: ${payload.length} Byte, mindestens ${size}`);
  }
  const v = view(payload);
  const out: Params = {};
  let off = 0;
  for (const [name, t] of layout) {
    if (t === 'u8') out[name] = v.getUint8(off);
    else if (t === 'u16') out[name] = v.getUint16(off, true);
    else if (t === 'u32') out[name] = v.getUint32(off, true);
    off += SIZES[t];
  }
  return out;
}

export function encodeRequest(r: Request): Uint8Array {
  const out = new Uint8Array(2 + r.payload.length);
  out[0] = checkInt(r.opcode, 0, U8, 'opcode');
  out[1] = checkInt(r.seq, 0, U8, 'seq');
  out.set(r.payload, 2);
  return out;
}

export function encodeResponse(r: Response): Uint8Array {
  const out = new Uint8Array(3 + r.payload.length);
  out[0] = checkInt(r.opcode, 0, U8, 'opcode');
  out[1] = checkInt(r.seq, 0, U8, 'seq');
  out[2] = checkInt(r.status, 0, U8, 'status');
  out.set(r.payload, 3);
  return out;
}

export function encodeEvent(e: ControlEvent): Uint8Array {
  checkInt(e.opcode, EVENT_OPCODE_MIN, U8, 'Ereignis-Opcode');
  const out = new Uint8Array(3 + e.payload.length);
  out[0] = e.opcode;
  out.set(e.payload, 3);
  return out;
}

/** Richtung App an Sensor (Write auf Control). */
export function decodeRequest(data: Uint8Array): Request {
  need(data, 2, 'Anfrage');
  return { opcode: data[0], seq: data[1], payload: data.slice(2) };
}

/** Richtung Sensor an App (Notify auf Control). F3: Opcode ab 0x80 heisst Ereignis,
 *  die Bytes 1 und 2 sind dann reserviert und werden ignoriert. */
export function decodeNotify(data: Uint8Array): Notify {
  need(data, 3, 'Antwort oder Ereignis');
  if (data[0] >= EVENT_OPCODE_MIN) return { kind: 'event', opcode: data[0], payload: data.slice(3) };
  return { kind: 'response', opcode: data[0], seq: data[1], status: data[2], payload: data.slice(3) };
}

/** Anfrage mit benannten Feldern. PING: Nutzdaten direkt mit encodeRequest. */
export function makeRequest(opcode: number, seq: number, params: Params = {}): Request {
  return { opcode, seq, payload: packParams(REQUEST_PARAMS, opcode, params) };
}

/** Benannte Felder gibt es nur bei Status OK, eine Fehlerantwort hat keine Nutzdaten (F2). */
export function makeResponse(opcode: number, seq: number, status: number = RSP_OK, params: Params = {}): Response {
  if (status !== RSP_OK) {
    if (Object.keys(params).length) throw new ProtocolError('bad_params', 'eine Fehlerantwort hat keine Nutzdaten');
    return { opcode, seq, status, payload: new Uint8Array(0) };
  }
  return { opcode, seq, status, payload: packParams(RESPONSE_PARAMS, opcode, params) };
}

export function makeEvent(opcode: number, params: Params = {}): ControlEvent {
  return { opcode, payload: packParams(EVENT_PARAMS, opcode, params) };
}

export function requestParams(r: Request): Params {
  return unpackParams(REQUEST_PARAMS, r.opcode, r.payload);
}

export function responseParams(r: Response): Params {
  if (r.status !== RSP_OK) return {};
  return unpackParams(RESPONSE_PARAMS, r.opcode, r.payload);
}

export function eventParams(e: ControlEvent): Params {
  return unpackParams(EVENT_PARAMS, e.opcode, e.payload);
}

// ---------- Raw (Kap. 4.4) ----------
export interface RawPacket {
  type: number;
  flags: number;
  set_id: number;
  /** Index des ersten Samples im Paket. */
  sample_index: number;
  /** Zeit des Samples sample_index + t_off, untere 32 Bit. */
  t_us: number;
  /** 0xFF: keine Zeit. */
  t_off: number;
  n: number;
  /** n mal ax, ay, az, gx, gy, gz hintereinander. */
  samples: Int16Array;
}

/** Unbekannter Pakettyp: ProtocolError unknown_type, der Empfaenger uebergeht das Paket (Kap. 8).
 *  Zusaetzliche Bytes am Ende werden ignoriert. F8: n = 0 ist zulaessig.
 *  F13: der Typ wird vor der Laenge geprueft. */
export function decodeRaw(data: Uint8Array): RawPacket {
  need(data, 1, 'Raw');
  if (data[0] !== RAW_TYPE_IMU6) throw new ProtocolError('unknown_type', `Raw-Typ 0x${data[0].toString(16)}`);
  need(data, RAW_HEADER_SIZE, 'Raw-Kopf');
  const v = view(data);
  const n = v.getUint8(13);
  need(data, RAW_HEADER_SIZE + n * SAMPLE_SIZE, `Raw mit n = ${n}`);
  const samples = new Int16Array(n * 6);
  for (let k = 0; k < n * 6; k++) samples[k] = v.getInt16(RAW_HEADER_SIZE + 2 * k, true);
  return {
    type: data[0],
    flags: v.getUint8(1),
    set_id: v.getUint16(2, true),
    sample_index: v.getUint32(4, true),
    t_us: v.getUint32(8, true),
    t_off: v.getUint8(12),
    n,
    samples,
  };
}

export function encodeRaw(p: RawPacket): Uint8Array {
  const n = p.samples.length / 6;
  if (!Number.isInteger(n)) throw new ProtocolError('out_of_range', 'ein Sample hat 6 Werte');
  if (n > 255) throw new ProtocolError('out_of_range', 'n ist ein u8');
  if (p.n !== n) throw new ProtocolError('out_of_range', `n = ${p.n}, aber ${n} Samples`);
  if (p.t_off !== T_OFF_NONE && p.t_off >= n) throw new ProtocolError('bad_t_off', `t_off ${p.t_off} bei n ${n}`);
  const out = new Uint8Array(RAW_HEADER_SIZE + n * SAMPLE_SIZE);
  const v = view(out);
  v.setUint8(0, checkInt(p.type, 0, U8, 'type'));
  v.setUint8(1, checkInt(p.flags, 0, U8, 'flags'));
  v.setUint16(2, checkInt(p.set_id, 0, U16, 'set_id'), true);
  v.setUint32(4, checkInt(p.sample_index, 0, U32, 'sample_index'), true);
  v.setUint32(8, checkInt(p.t_us, 0, U32, 't_us'), true);
  v.setUint8(12, checkInt(p.t_off, 0, U8, 't_off'));
  v.setUint8(13, n);
  for (let k = 0; k < n * 6; k++) v.setInt16(RAW_HEADER_SIZE + 2 * k, p.samples[k], true);
  return out;
}

/** Index und t_us des Samples, zu dem die Zeit gehoert, oder null.
 *  F7: bei t_off = 0xFF wird t_us nicht gelesen. F10: t_off von n bis 0xFE heisst ebenfalls keine Zeit. */
export function timeAnchor(p: RawPacket): { sample_index: number; t_us: number } | null {
  if (p.t_off >= p.n) return null;
  return { sample_index: p.sample_index + p.t_off, t_us: p.t_us };
}

/** Kap. 7: (MTU - 3 - 16) / 12, abgerundet. Unter MTU 31 passt kein Sample. */
export function samplesPerPacket(attMtu: number): number {
  return Math.max(0, Math.min(255, Math.floor((attMtu - ATT_OVERHEAD - RAW_HEADER_SIZE) / SAMPLE_SIZE)));
}

/** F9: mindestens ein Rohwert mit Betrag ab 32700 auf einer der sechs Achsen. */
export function isSaturated(samples: ArrayLike<number>): boolean {
  for (let k = 0; k < samples.length; k++) if (Math.abs(samples[k]) >= SAT_THRESHOLD) return true;
  return false;
}

// ---------- Bruecke zu den Testvektoren und zur Anzeige ----------
export type Kind = 'info' | 'status' | 'request' | 'response' | 'event' | 'raw';
export type Decoded =
  | { kind: 'info'; value: Info }
  | { kind: 'status'; value: Status }
  | { kind: 'request'; value: Request }
  | { kind: 'response'; value: Response }
  | { kind: 'event'; value: ControlEvent }
  | { kind: 'raw'; value: RawPacket };

export function decode(kind: Kind, data: Uint8Array): Decoded {
  switch (kind) {
    case 'info': return { kind, value: decodeInfo(data) };
    case 'status': return { kind, value: decodeStatus(data) };
    case 'request': return { kind, value: decodeRequest(data) };
    case 'raw': return { kind, value: decodeRaw(data) };
    case 'response':
    case 'event': {
      const n = decodeNotify(data);
      if (n.kind !== kind) {
        throw new ProtocolError('unknown_type', kind === 'response'
          ? 'Opcode ab 0x80 ist ein Ereignis, keine Antwort'
          : 'Opcode unter 0x80 ist eine Antwort, kein Ereignis');
      }
      if (n.kind === 'response') return { kind: 'response', value: { opcode: n.opcode, seq: n.seq, status: n.status, payload: n.payload } };
      return { kind: 'event', value: { opcode: n.opcode, payload: n.payload } };
    }
  }
}

/** Dekodierte Felder so, wie sie in protocol/testvectors unter "fields" stehen. */
export function toFields(d: Decoded): Record<string, unknown> {
  switch (d.kind) {
    case 'info':
    case 'status':
      return { ...d.value };
    case 'request':
      return { opcode: d.value.opcode, seq: d.value.seq, payload_hex: toHex(d.value.payload), params: requestParams(d.value) };
    case 'response':
      return {
        opcode: d.value.opcode, seq: d.value.seq, status: d.value.status,
        payload_hex: toHex(d.value.payload), params: responseParams(d.value),
      };
    case 'event':
      return { opcode: d.value.opcode, payload_hex: toHex(d.value.payload), params: eventParams(d.value) };
    case 'raw': {
      const p = d.value;
      const samples: number[][] = [];
      for (let i = 0; i < p.n; i++) samples.push(Array.from(p.samples.subarray(6 * i, 6 * i + 6)));
      return { type: p.type, flags: p.flags, set_id: p.set_id, sample_index: p.sample_index, t_us: p.t_us, t_off: p.t_off, n: p.n, samples };
    }
  }
}

/** Namen zu den Zahlen. Unbekannte Einzelwerte: null, unbekannte Bits werden uebergangen. */
export function symbols(d: Decoded): Record<string, unknown> {
  switch (d.kind) {
    case 'info': return { caps: flagNames(d.value.caps, CAP_NAMES) };
    case 'status': return { state: STATE_NAMES[d.value.state] ?? null, flags: flagNames(d.value.flags, STATUS_FLAG_NAMES) };
    case 'response': return { opcode: OPCODE_NAMES[d.value.opcode] ?? null, status: RSP_NAMES[d.value.status] ?? null };
    case 'request':
    case 'event': return { opcode: OPCODE_NAMES[d.value.opcode] ?? null };
    case 'raw': return { flags: flagNames(d.value.flags, RAW_FLAG_NAMES) };
  }
}

export function encode(d: Decoded): Uint8Array {
  switch (d.kind) {
    case 'info': return encodeInfo(d.value);
    case 'status': return encodeStatus(d.value);
    case 'request': return encodeRequest(d.value);
    case 'response': return encodeResponse(d.value);
    case 'event': return encodeEvent(d.value);
    case 'raw': return encodeRaw(d.value);
  }
}
