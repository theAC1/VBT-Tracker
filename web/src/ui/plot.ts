// Einfache Linienanzeige auf einem Canvas. Duennt fuer die Anzeige aus: pro Pixelspalte
// werden Minimum und Maximum gezeichnet, damit kurze Spitzen (Anschlag) sichtbar bleiben.
// Gespeichert wird davon unabhaengig jedes Sample (recorder.ts).

export interface Series {
  label: string;
  color: string;
  /** Wert des Samples k im Fenster. */
  value: (k: number) => number;
}

export interface PlotSpec {
  unit: string;
  /** kleinster Bereich der y-Achse, symmetrisch um 0 */
  minRange: number;
}

export class LinePlot {
  private readonly ctx: CanvasRenderingContext2D;

  constructor(private readonly canvas: HTMLCanvasElement, private readonly spec: PlotSpec) {
    const ctx = canvas.getContext('2d');
    if (!ctx) throw new Error('Canvas nicht verfügbar');
    this.ctx = ctx;
  }

  draw(count: number, series: Series[], seconds: number): void {
    const c = this.canvas;
    const dpr = window.devicePixelRatio || 1;
    const w = Math.max(1, Math.round(c.clientWidth * dpr));
    const h = Math.max(1, Math.round(c.clientHeight * dpr));
    if (c.width !== w || c.height !== h) {
      c.width = w;
      c.height = h;
    }
    const ctx = this.ctx;
    const css = getComputedStyle(c);
    const fg = css.getPropertyValue('--plot-fg').trim() || '#444';
    const grid = css.getPropertyValue('--plot-grid').trim() || '#ddd';
    ctx.clearRect(0, 0, w, h);

    // Bereich der y-Achse aus den Daten, mindestens minRange
    let peak = this.spec.minRange;
    for (const s of series) for (let k = 0; k < count; k++) peak = Math.max(peak, Math.abs(s.value(k)));
    const range = niceCeil(peak);
    const padL = 44 * dpr, padB = 4 * dpr, padT = 4 * dpr;
    const plotW = w - padL, plotH = h - padB - padT;
    const y = (v: number) => padT + plotH / 2 - (v / range) * (plotH / 2);

    ctx.font = `${11 * dpr}px system-ui, sans-serif`;
    ctx.fillStyle = fg;
    ctx.strokeStyle = grid;
    ctx.lineWidth = 1;
    ctx.textBaseline = 'middle';
    for (const v of [-range, -range / 2, 0, range / 2, range]) {
      ctx.beginPath();
      ctx.moveTo(padL, y(v));
      ctx.lineTo(w, y(v));
      ctx.stroke();
      ctx.fillText(`${fmt(v)}`, 2 * dpr, Math.min(h - 6 * dpr, Math.max(6 * dpr, y(v))));
    }
    ctx.textBaseline = 'top';
    ctx.fillText(`${this.spec.unit}, ${seconds} s`, padL + 4 * dpr, padT);

    if (count < 2) return;
    const cols = Math.max(1, Math.floor(plotW));
    ctx.lineWidth = 1.5 * dpr;
    for (const s of series) {
      ctx.strokeStyle = s.color;
      ctx.beginPath();
      for (let col = 0; col < cols; col++) {
        const a = Math.floor((col * count) / cols);
        const b = Math.max(a + 1, Math.floor(((col + 1) * count) / cols));
        let lo = Infinity, hi = -Infinity;
        for (let k = a; k < b && k < count; k++) {
          const v = s.value(k);
          if (v < lo) lo = v;
          if (v > hi) hi = v;
        }
        if (lo === Infinity) continue;
        const x = padL + col;
        if (col === 0) ctx.moveTo(x, y(hi));
        else ctx.lineTo(x, y(hi));
        if (lo !== hi) ctx.lineTo(x, y(lo));
      }
      ctx.stroke();
    }
  }
}

function niceCeil(v: number): number {
  const p = 10 ** Math.floor(Math.log10(v));
  for (const m of [1, 2, 2.5, 5, 10]) if (m * p >= v) return m * p;
  return 10 * p;
}

function fmt(v: number): string {
  return Math.abs(v) >= 100 || v === 0 ? v.toFixed(0) : v.toFixed(1);
}
