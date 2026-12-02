// Codec gegen ALLE Testvektoren aus protocol/testvectors. Die JSON-Dateien werden beim
// Testlauf von der Platte gelesen (import.meta.glob), nicht kopiert.
import { describe, expect, it } from 'vitest';
import * as P from '../src/protocol';

interface Vector {
  name: string;
  kind: P.Kind;
  hex: string;
  fields?: Record<string, unknown>;
  symbols?: Record<string, unknown>;
  anchor?: { sample_index: number; t_us: number } | null;
  decode_only?: boolean;
  error?: string;
}
interface VectorFile { vectors: Vector[] }

const files = import.meta.glob<VectorFile>('../../protocol/testvectors/*.json', { eager: true, import: 'default' });
const byFile = (name: string): VectorFile => {
  const key = Object.keys(files).find((k) => k.endsWith(`/${name}`));
  if (!key) throw new Error(`Testvektoren ${name} nicht gefunden`);
  return files[key];
};

const VALID = ['info.json', 'status.json', 'control.json', 'raw.json'].flatMap((f) => byFile(f).vectors);
const INVALID = byFile('invalid.json').vectors;

function fromFields(kind: P.Kind, f: Record<string, unknown>): P.Decoded {
  const num = (k: string) => f[k] as number;
  switch (kind) {
    case 'info': return { kind, value: f as unknown as P.Info };
    case 'status': return { kind, value: f as unknown as P.Status };
    case 'request': return { kind, value: { opcode: num('opcode'), seq: num('seq'), payload: P.fromHex(f.payload_hex as string) } };
    case 'response': return { kind, value: { opcode: num('opcode'), seq: num('seq'), status: num('status'), payload: P.fromHex(f.payload_hex as string) } };
    case 'event': return { kind, value: { opcode: num('opcode'), payload: P.fromHex(f.payload_hex as string) } };
    case 'raw': {
      const samples = Int16Array.from((f.samples as number[][]).flat());
      return { kind, value: { type: num('type'), flags: num('flags'), set_id: num('set_id'), sample_index: num('sample_index'), t_us: num('t_us'), t_off: num('t_off'), n: num('n'), samples } };
    }
  }
}

describe('Testvektoren vorhanden', () => {
  it('liest alle Dateien mit der erwarteten Anzahl Faelle', () => {
    // Zahlen laut protocol/README.md und status-bauagent.md: 92 gueltige, 15 ungueltige.
    expect(byFile('info.json').vectors).toHaveLength(6);
    expect(byFile('status.json').vectors).toHaveLength(8);
    expect(byFile('control.json').vectors).toHaveLength(53);
    expect(byFile('raw.json').vectors).toHaveLength(25);
    expect(INVALID).toHaveLength(15);
  });
});

describe.each(VALID.map((v) => [v.name, v] as const))('Vektor %s', (_name, v) => {
  it('dekodiert auf fields und symbols', () => {
    const d = P.decode(v.kind, P.fromHex(v.hex));
    expect(P.toFields(d)).toEqual(v.fields);
    expect(P.symbols(d)).toEqual(v.symbols);
    if (v.kind === 'raw' && d.kind === 'raw') expect(P.timeAnchor(d.value)).toEqual(v.anchor);
  });

  if (!v.decode_only) {
    it('kodiert aus fields wieder auf dieselben Bytes', () => {
      expect(P.toHex(P.encode(fromFields(v.kind, v.fields!)))).toBe(v.hex);
    });
    const params = v.fields?.params as Record<string, number> | undefined;
    if (params && Object.keys(params).length) {
      it('kodiert aus den benannten Feldern', () => {
        const f = v.fields!;
        let bytes: Uint8Array;
        if (v.kind === 'request') bytes = P.encodeRequest(P.makeRequest(f.opcode as number, f.seq as number, params));
        else if (v.kind === 'response') bytes = P.encodeResponse(P.makeResponse(f.opcode as number, f.seq as number, f.status as number, params));
        else bytes = P.encodeEvent(P.makeEvent(f.opcode as number, params));
        expect(P.toHex(bytes)).toBe(v.hex);
      });
    }
  }
});

describe.each(INVALID.map((v) => [v.name, v] as const))('ungueltig %s', (_name, v) => {
  it(`wird mit ${v.error} abgelehnt`, () => {
    let err: unknown;
    try {
      P.toFields(P.decode(v.kind, P.fromHex(v.hex)));
    } catch (e) {
      err = e;
    }
    expect(err).toBeInstanceOf(P.ProtocolError);
    expect((err as P.ProtocolError).code).toBe(v.error);
  });
});

describe('UUIDs aus gatt.json', () => {
  const gatt = files[Object.keys(files).find((k) => k.endsWith('/gatt.json'))!] as unknown as {
    uuids: { name: string; uuid: string }[];
  };
  const ours: Record<string, string> = {
    service: P.UUID_SERVICE, info: P.UUID_INFO, control: P.UUID_CONTROL,
    status: P.UUID_STATUS, raw: P.UUID_RAW, rep: P.UUID_REP,
  };
  it.each(gatt.uuids.map((u) => [u.name, u.uuid] as const))('%s', (name, uuid) => {
    expect(ours[name]).toBe(uuid);
  });
});

describe('Hilfsfunktionen', () => {
  it('Samples pro Paket nach Kap. 7', () => {
    expect(P.samplesPerPacket(247)).toBe(19);
    expect(P.samplesPerPacket(185)).toBe(13);
    expect(P.samplesPerPacket(104)).toBe(7);
    expect(P.samplesPerPacket(31)).toBe(1);
    expect(P.samplesPerPacket(30)).toBe(0);
    expect(P.samplesPerPacket(23)).toBe(0);
  });
  it('Anschlag ab Betrag 32700 (F9)', () => {
    expect(P.isSaturated([32699, -32699])).toBe(false);
    expect(P.isSaturated([0, -32700])).toBe(true);
    expect(P.isSaturated([32764])).toBe(true);
  });
  it('Kodieren prueft Wertebereiche', () => {
    expect(() => P.makeRequest(P.OP_STREAM_START, 1, { ab_index: 2 ** 32 })).toThrow(P.ProtocolError);
    expect(() => P.makeRequest(P.OP_START_SET, 1, { set_id: 1 })).toThrow(P.ProtocolError);
    expect(() => P.makeResponse(P.OP_STOP_SET, 1, P.RSP_BUSY, { x: 1 })).toThrow(P.ProtocolError);
  });
});
