// Zeit pro Sample aus den Zeitankern der Pakete (Kap. 4.4). Die Uhr des Handys wird dafuer
// nie verwendet.
//
// Jedes Paket traegt hoechstens einen Anker: (Index, t_us). Dazwischen wird linear
// interpoliert, ueber den Index, der auch gemeldete Luecken mitzaehlt. Vor dem ersten und
// nach dem letzten Anker wird mit der Rate aus der Regression ueber alle Anker
// weitergerechnet. Pakete ohne Zeit (t_off = 0xFF, F7, F10) liefern keinen Anker, ihre
// Samples bekommen die Zeit aus den Nachbarankern.

import { T_US_MODULUS } from '../protocol/constants';

export interface Anchor { index: number; tUs: number }

/** Loest den Ueberlauf von t_us nach 71,6 min auf. Die Anker muessen nach Index sortiert
 *  sein und duerfen nicht mehr als 2^32 us auseinander liegen. */
export function unwrapAnchors(raw: Anchor[]): Anchor[] {
  const out: Anchor[] = [];
  let offset = 0;
  let prev = -1;
  for (const a of raw) {
    if (prev >= 0 && a.tUs < prev) offset += T_US_MODULUS;
    prev = a.tUs;
    out.push({ index: a.index, tUs: a.tUs + offset });
  }
  return out;
}

export interface Fit { rateHz: number; slopeUs: number; interceptUs: number }

/** Lineare Regression t = intercept + slope * index. Braucht mindestens zwei Anker. */
export function fitRate(anchors: Anchor[]): Fit | null {
  const n = anchors.length;
  if (n < 2) return null;
  let mi = 0, mt = 0;
  for (const a of anchors) { mi += a.index; mt += a.tUs; }
  mi /= n; mt /= n;
  let sii = 0, sit = 0;
  for (const a of anchors) { sii += (a.index - mi) ** 2; sit += (a.index - mi) * (a.tUs - mt); }
  if (sii === 0) return null;
  const slope = sit / sii;
  if (!(slope > 0)) return null;
  return { slopeUs: slope, interceptUs: mt - slope * mi, rateHz: 1e6 / slope };
}

export type TimeSource = 'anchors' | 'single_anchor_nominal' | 'nominal_only';

export interface Timeline {
  /** Zeit in us fuer jeden uebergebenen Index, ganzzahlig gerundet. */
  tUs: Float64Array;
  source: TimeSource;
  anchors: number;
  fit: Fit | null;
}

/** indices aufsteigend. anchors aufsteigend nach Index, ohne Ueberlauf (unwrapAnchors). */
export function sampleTimes(indices: ArrayLike<number>, anchors: Anchor[], nominalHz: number): Timeline {
  const out = new Float64Array(indices.length);
  // Doppelte Anker auf demselben Index: der erste gilt.
  const a: Anchor[] = [];
  for (const x of anchors) if (!a.length || x.index > a[a.length - 1].index) a.push(x);
  const fit = fitRate(a);
  const nominalUs = nominalHz > 0 ? 1e6 / nominalHz : 0;

  if (a.length === 0) {
    for (let k = 0; k < indices.length; k++) out[k] = Math.round(indices[k] * nominalUs);
    return { tUs: out, source: 'nominal_only', anchors: 0, fit: null };
  }
  if (!fit) {
    const a0 = a[0];
    for (let k = 0; k < indices.length; k++) out[k] = Math.round(a0.tUs + (indices[k] - a0.index) * nominalUs);
    return { tUs: out, source: 'single_anchor_nominal', anchors: a.length, fit: null };
  }
  let j = 0;
  for (let k = 0; k < indices.length; k++) {
    const i = indices[k];
    while (j < a.length - 2 && a[j + 1].index <= i) j++;
    let t: number;
    if (i <= a[0].index) t = a[0].tUs + (i - a[0].index) * fit.slopeUs;
    else if (i >= a[a.length - 1].index) t = a[a.length - 1].tUs + (i - a[a.length - 1].index) * fit.slopeUs;
    else {
      const p = a[j], q = a[j + 1];
      t = p.tUs + ((i - p.index) * (q.tUs - p.tUs)) / (q.index - p.index);
    }
    out[k] = Math.round(t);
  }
  return { tUs: out, source: 'anchors', anchors: a.length, fit };
}
