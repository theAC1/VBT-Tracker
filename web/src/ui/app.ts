// Oberflaeche: einfache DOM-Zugriffe, kein Framework. Die Logik steckt in session/ und
// export/, hier wird nur angezeigt und bedient.

import { exportSet } from '../export/loggerFormat';
import { MockLink } from '../link/mockLink';
import type { SensorLink } from '../link/types';
import { WebBluetoothLink, webBluetoothAvailable } from '../link/webBluetooth';
import { SCENARIOS, type ScenarioName } from '../mock/scenarios';
import { MockSensor } from '../mock/sensor';
import * as P from '../protocol';
import { errText, SessionController } from '../session/controller';
import type { SetRecord } from '../session/recorder';
import { realClock } from '../util/clock';
import { LinePlot } from './plot';

const PLOT_SECONDS = 5;

function $<T extends HTMLElement = HTMLElement>(id: string): T {
  const el = document.getElementById(id);
  if (!el) throw new Error(`Element ${id} fehlt`);
  return el as T;
}

function fillTable(table: HTMLElement, rows: [string, string, boolean?][]): void {
  table.replaceChildren(...rows.map(([k, v, bad]) => {
    const tr = document.createElement('tr');
    const th = document.createElement('th');
    th.textContent = k;
    const td = document.createElement('td');
    td.textContent = v;
    if (bad) td.className = 'bad';
    tr.append(th, td);
    return tr;
  }));
}

const CONN_TEXT = {
  disconnected: 'Getrennt',
  connecting: 'Verbinde …',
  connected: 'Verbunden',
  reconnecting: 'Verbindung verloren, verbinde neu …',
} as const;

const STATE_TEXT: Record<number, string> = {
  [P.STATE_IDLE]: 'IDLE (kein Satz)',
  [P.STATE_SET]: 'SET (Satz läuft)',
  [P.STATE_PAUSE]: 'PAUSE (Satz beendet, Puffer bleibt)',
  [P.STATE_DFU_READY]: 'DFU bereit',
  [P.STATE_ERROR]: 'ERROR',
};

export class App {
  private ctl: SessionController | null = null;
  private mock: MockSensor | null = null;
  private readonly records: SetRecord[] = [];
  private readonly accPlot = new LinePlot($<HTMLCanvasElement>('plot-acc'), { unit: 'g', minRange: 2 });
  private readonly gyroPlot = new LinePlot($<HTMLCanvasElement>('plot-gyro'), { unit: 'dps', minRange: 100 });
  private plotDirty = true;
  private wakeLock: { released: boolean; release(): Promise<void> } | null = null;
  private wakeLockBusy = false;
  /** Anfrage abgelehnt: erst nach dem naechsten Satz oder Sichtbarwerden wieder fragen. */
  private wakeLockDenied = false;

  start(): void {
    const sel = $<HTMLSelectElement>('mock-scenario');
    for (const s of SCENARIOS) sel.add(new Option(s.label, s.name));
    const showText = () => { $('mock-text').textContent = SCENARIOS.find((s) => s.name === sel.value)?.text ?? ''; };
    sel.addEventListener('change', showText);
    showText();

    if (!webBluetoothAvailable()) {
      const hint = $('ble-hint');
      hint.hidden = false;
      hint.textContent = 'Web Bluetooth fehlt in diesem Browser. Nötig ist Chrome auf Android oder auf dem Desktop, '
        + 'über HTTPS oder localhost. Unter Linux zusätzlich chrome://flags/#enable-experimental-web-platform-features. '
        + 'Der Schein-Sensor geht trotzdem.';
      $<HTMLButtonElement>('btn-ble').disabled = true;
    }

    $('btn-ble').addEventListener('click', () => void this.connectBle());
    $('btn-mock').addEventListener('click', () => void this.connectMock());
    $('btn-disconnect').addEventListener('click', () => void this.run(() => this.ctl!.disconnect()));
    $('btn-start').addEventListener('click', () => void this.run(() => this.ctl!.startSet()));
    $('btn-stop').addEventListener('click', () => void this.run(() => this.ctl!.stopSet()));
    $('btn-end').addEventListener('click', () => void this.run(() => this.endSession()));
    $('btn-identify').addEventListener('click', () => void this.run(() => this.ctl!.identify()));
    $('btn-mock-drop').addEventListener('click', () => this.mock?.forceDisconnect(3000));
    $('btn-mock-button').addEventListener('click', () => this.mock?.pressButton(P.BUTTON_SHORT));

    window.addEventListener('beforeunload', (e) => {
      // Warnen, solange ein Satz Samples hat, die in keinem Export stecken. Ein Export
      // mitten im Satz zaehlt nur fuer die Samples, die damals da waren.
      if (this.records.some((r) => r.hasUnexported)) e.preventDefault();
    });
    // Der Browser gibt den Wake Lock frei, sobald die Seite verdeckt ist. Beim Zurueckkehren
    // wieder anfragen, wenn ein Satz laeuft.
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible') {
        this.wakeLockDenied = false;
        this.syncWakeLock();
      }
    });

    setInterval(() => this.render(), 250);
    const loop = () => {
      if (this.plotDirty) this.drawPlots();
      requestAnimationFrame(loop);
    };
    requestAnimationFrame(loop);
    this.render();
  }

  private async endSession(): Promise<void> {
    const ctl = this.ctl!;
    if (ctl.restMissing()) {
      const id = ctl.current?.setId;
      const ok = window.confirm(`Satz ${id} ist noch nicht vollständig angekommen. `
        + 'Beim Beenden der Session gibt der Sensor seinen Puffer sofort frei, der Rest des Satzes geht verloren. '
        + 'Trotzdem beenden?');
      if (!ok) return;
    }
    await ctl.endSession();
  }

  private async run(fn: () => Promise<unknown>): Promise<void> {
    try {
      await fn();
    } catch (e) {
      this.log(`Fehler: ${errText(e)}`);
    }
    this.render();
  }

  private async connectBle(): Promise<void> {
    let link: WebBluetoothLink;
    try {
      link = await WebBluetoothLink.choose();
    } catch (e) {
      this.log(`Keine Auswahl: ${errText(e)}`);
      return;
    }
    await this.useLink(link, false);
  }

  private async connectMock(): Promise<void> {
    const scenario = $<HTMLSelectElement>('mock-scenario').value as ScenarioName;
    const attMtu = Number($<HTMLSelectElement>('mock-mtu').value);
    const seed = Math.max(0, Math.floor(Number($<HTMLInputElement>('mock-seed').value) || 0));
    const sensor = new MockSensor(realClock, { scenario, attMtu, seed });
    sensor.onEvent = (t) => this.log(`Schein-Sensor: ${t}`);
    this.mock = sensor;
    this.log(`Schein-Sensor gestartet: Szenario ${scenario}, MTU ${attMtu}, Startwert ${seed}`);
    await this.useLink(new MockLink(sensor, realClock), true);
  }

  private async useLink(link: SensorLink, simulation: boolean): Promise<void> {
    if (this.ctl) {
      await this.ctl.disconnect().catch(() => {});
    }
    if (!simulation && this.mock) {
      this.mock.shutdown();
      this.mock = null;
    }
    if (simulation && this.ctl?.link instanceof MockLink && this.ctl.link.sensor !== this.mock) {
      this.ctl.link.sensor.shutdown();
    }
    const ctl = new SessionController(link, realClock, { simulation });
    this.ctl = ctl;
    ctl.onLog((t) => this.log(t));
    ctl.onChange(() => this.render());
    ctl.onSamples(() => { this.plotDirty = true; });
    await this.run(() => ctl.connect());
  }

  /** Wake Lock an, solange der Sensor einen laufenden Satz meldet, egal wie er gestartet
   *  wurde (Knopf, Taster am Sensor, Satz nach dem Neuladen gefunden). */
  private syncWakeLock(): void {
    void this.keepAwake(this.ctl?.status?.state === P.STATE_SET);
  }

  private async keepAwake(on: boolean): Promise<void> {
    // Kann: Bildschirm waehrend eines Satzes anlassen. Fehlt die API, geht es ohne.
    const nav = navigator as Navigator & {
      wakeLock?: { request(type: 'screen'): Promise<{ released: boolean; release(): Promise<void> }> };
    };
    if (this.wakeLock?.released) this.wakeLock = null; // vom Browser freigegeben (Seite verdeckt)
    if (!on) this.wakeLockDenied = false;
    if (this.wakeLockBusy || (on && this.wakeLockDenied)) return;
    this.wakeLockBusy = true;
    try {
      if (on && nav.wakeLock && !this.wakeLock && document.visibilityState === 'visible') {
        this.wakeLock = await nav.wakeLock.request('screen');
      }
      if (!on && this.wakeLock) {
        await this.wakeLock.release();
        this.wakeLock = null;
      }
    } catch {
      this.wakeLock = null;
      if (on) this.wakeLockDenied = true;
    } finally {
      this.wakeLockBusy = false;
    }
  }

  private log(text: string): void {
    const ol = $('log');
    const li = document.createElement('li');
    const t = new Date();
    li.textContent = `${t.toLocaleTimeString('de-CH')} ${text}`;
    ol.prepend(li);
    while (ol.children.length > 200) ol.lastChild?.remove();
  }

  // ---------- Anzeige ----------
  private render(): void {
    const ctl = this.ctl;
    // Saetze aller Verbindungen dieser Seite bleiben in der Liste, auch nach dem Trennen.
    for (const r of ctl?.records ?? []) if (!this.records.includes(r)) this.records.push(r);
    const sim = !!ctl?.simulation;
    $('sim-banner').hidden = !sim;
    this.syncWakeLock();

    const cs = $('conn-state');
    cs.textContent = ctl ? `${CONN_TEXT[ctl.connState]}${ctl.connState !== 'disconnected' ? `: ${ctl.link.name}` : ''}` : 'Getrennt';
    cs.className = `state ${ctl?.connState === 'connected' ? (sim ? 'sim' : 'ok') : ctl?.connState === 'reconnecting' ? 'bad' : ''}`;

    const connected = ctl?.connState === 'connected';
    const prob = $('conn-problem');
    prob.hidden = !ctl?.problem;
    prob.textContent = ctl?.problem ?? '';
    const ready = connected && ctl!.protoOk;
    const st = ctl?.status;
    $<HTMLButtonElement>('btn-disconnect').disabled = !ctl || ctl.connState === 'disconnected';
    $<HTMLButtonElement>('btn-start').disabled = !ready || st?.state === P.STATE_SET || ctl!.resumePending;
    $<HTMLButtonElement>('btn-stop').disabled = !ready || st?.state !== P.STATE_SET;
    $<HTMLButtonElement>('btn-end').disabled = !ready || st?.state === P.STATE_SET;
    $<HTMLButtonElement>('btn-identify').disabled = !connected;
    $<HTMLButtonElement>('btn-mock-drop').disabled = !(sim && connected);
    $<HTMLButtonElement>('btn-mock-button').disabled = !(sim && connected);

    const cur = ctl?.current;
    const ss = $('set-state');
    if (!ctl || !connected) {
      ss.textContent = ctl?.connState === 'reconnecting' && cur && ctl.resumePending
        ? `Satz ${cur.setId} ist noch nicht vollständig abgeholt, die Daten kommen nach dem Wiederverbinden nach. Bis dahin startet kein neuer Satz.`
        : '';
    }
    else if (!ctl.protoOk) ss.textContent = 'Protokollversion unbekannt: keine Messung möglich.';
    else if (cur) {
      ss.textContent = `Satz ${cur.setId}: ${cur.count} Samples${cur.complete ? ', vollständig' : ''}${cur.aborted ? `, ${cur.aborted}` : ''}`
        + (ctl.resumePending ? ', Stream wird angefordert …' : '');
    }
    else ss.textContent = 'Kein Satz';

    this.renderInfo();
    this.renderQuality();
    this.renderRecords();
  }

  private renderInfo(): void {
    const ctl = this.ctl;
    const i = ctl?.info;
    if (!i) {
      fillTable($('info'), [['Info', 'noch nicht gelesen']]);
    } else {
      const spp = P.samplesPerPacket(i.att_mtu);
      fillTable($('info'), [
        ['Gerät', ctl!.link.name],
        ['Firmware', `${i.fw_major}.${i.fw_minor}.${i.fw_patch}`],
        ['Protokoll', `${i.proto_major}.${i.proto_minor}${ctl!.protoOk ? '' : ' (unbekannt, keine Messung)'}`, !ctl!.protoOk],
        ['Hardware-Revision', String(i.hw_rev)],
        ['Abtastrate (nominal)', `${i.odr_hz} Hz`],
        ['Skalierung', `${(i.acc_g_per_lsb * 1000).toPrecision(4)} mg/LSB, ${(i.gyro_dps_per_lsb * 1000).toPrecision(4)} mdps/LSB`],
        ['Fähigkeiten', P.flagNames(i.caps, P.CAP_NAMES).join(', ') || 'keine'],
        ['device_id', `0x${i.device_id.toString(16).padStart(8, '0')}`],
        ['Ringpuffer', `${i.buf_samples} Samples`],
        ['MTU (vom Sensor gemeldet)', `${i.att_mtu}, ${spp} Samples pro Paket`, spp < 1],
        ['boot_count', String(i.boot_count)],
      ]);
    }
    const s = ctl?.status;
    if (!s) {
      fillTable($('status'), [['Status', 'noch nicht gelesen']]);
      return;
    }
    const charging = (s.flags & P.ST_CHARGING) !== 0;
    fillTable($('status'), [
      ['Zustand', STATE_TEXT[s.state] ?? `unbekannt (${s.state})`, s.state === P.STATE_ERROR],
      ['Flags', P.flagNames(s.flags, P.STATUS_FLAG_NAMES).join(', ') || 'keine'],
      ['set_id', String(s.set_id)],
      ['Puffer idx_tail bis idx_head', `${s.idx_tail} bis ${s.idx_head}`],
      // V9: 0 heisst unbekannt. Kap. 4.2: beim Laden sagt die Spannung nichts.
      ['Akku', charging ? 'lädt' : s.batt_mv === 0 ? 'unbekannt' : `${(s.batt_mv / 1000).toFixed(2)} V (geschätzt)`],
      ['Temperatur', s.temp_c === P.TEMP_UNAVAILABLE ? 'nicht verfügbar' : `${s.temp_c} °C`],
      ['Fehler', s.error === 0 ? 'keiner' : `Code ${s.error}`, s.error !== 0], // F12
    ]);
  }

  private renderQuality(): void {
    const ctl = this.ctl;
    if (!ctl) {
      fillTable($('quality'), [['', 'nicht verbunden']]);
      return;
    }
    const r = ctl.current;
    const st = ctl.stats;
    const rate = ctl.updateRate();
    const backlog = ctl.backlog();
    const fit = r && r.count > 100 ? r.timeline().fit : null;
    const rows: [string, string, boolean?][] = [
      ['Samples pro Sekunde (Empfang)', String(rate)],
      ['Rückstand zum Sensor', backlog === null ? 'noch keine' : `${backlog} Samples`, (backlog ?? 0) > 500],
      ['Echte Rate aus den Zeitankern', fit ? `${fit.rateHz.toFixed(2)} Hz` : 'noch keine'],
      ['Gemeldete Lücken (GAP)', r ? `${r.gaps.filter((g) => g.reported).length}, ${r.lostReported} Samples` : 'noch keine', !!r && r.lostReported > 0],
      ['Lücken ohne GAP', r ? `${r.gaps.filter((g) => !g.reported).length}, ${r.lostUnreported} Samples` : 'noch keine', !!r && r.lostUnreported > 0],
      ['Nachgelieferte Pakete', `${st.replayPackets} von ${st.packets}`],
      ['Doppelt erhalten, verworfen', r ? `${r.duplicates} Samples` : 'noch keine'],
      ['Pakete ohne Zeit', r ? String(r.packetsWithoutTime) : 'noch keine'],
      ['Am Anschlag (SAT)', r ? `${r.satSamples} Samples in ${r.satPackets} Paketen` : 'noch keine', !!r && r.satSamples > 0],
      ['Abbrüche, wieder verbunden', `${st.drops}, ${st.reconnects}`, st.drops > st.reconnects],
      ['Defekte Pakete', String(st.decodeErrors), st.decodeErrors > 0],
      ['Unbekannte Pakettypen (übergangen)', String(st.unknownTypes)],
    ];
    fillTable($('quality'), rows);
  }

  private renderRecords(): void {
    const ul = $('records');
    if (!this.records.length) {
      ul.replaceChildren(Object.assign(document.createElement('li'), { textContent: 'Noch keine Aufnahme.', className: 'hint' }));
      return;
    }
    // Nur neu bauen, wenn sich etwas geaendert hat, damit der Knopf beim Antippen bleibt.
    const sig = this.records.map((r) => `${r.key}/${r.count}/${r.complete}/${r.aborted}/${r.exportedCount}`).join('|');
    if (ul.dataset.sig === sig) return;
    ul.dataset.sig = sig;
    ul.replaceChildren(...[...this.records].reverse().map((r) => {
      const li = document.createElement('li');
      const meta = document.createElement('span');
      meta.className = 'meta';
      const secs = r.info.odr_hz ? r.count / r.info.odr_hz : 0;
      meta.textContent = `Satz ${r.setId} (Start ${r.startedAt.toLocaleTimeString('de-CH')}): ${r.count} Samples, ca. ${secs.toFixed(1)} s`;
      const tags: [string, string][] = [];
      if (r.simulation) tags.push(['Simulation', 'sim']);
      if (r.complete) tags.push(['vollständig', '']);
      else if (!r.aborted) tags.push(['läuft', '']);
      if (r.aborted) tags.push(['abgebrochen', 'bad']);
      if (r.gaps.length) tags.push([`${r.gaps.length} Lücken`, 'bad']);
      if (r.fullyExported) tags.push(['exportiert', '']);
      else if (r.exportedCount > 0) tags.push(['teilweise exportiert', 'bad']);
      for (const [t, c] of tags) {
        const s = document.createElement('span');
        s.className = `tag ${c}`;
        s.textContent = t;
        meta.append(s);
      }
      const btn = document.createElement('button');
      btn.textContent = 'Exportieren';
      btn.disabled = r.count === 0;
      btn.addEventListener('click', () => this.download(r));
      li.append(meta, btn);
      return li;
    }));
  }

  private download(r: SetRecord): void {
    const out = exportSet(r, { name: $<HTMLInputElement>('rec-name').value, note: $<HTMLTextAreaElement>('rec-note').value });
    const blob = new Blob([out.text], { type: 'text/plain' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = out.fileName;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 10_000);
    r.markExported(out.samples);
    this.log(`Exportiert: ${out.fileName} (${out.samples} Samples)`);
    this.render();
  }

  private drawPlots(): void {
    this.plotDirty = false;
    const r = this.ctl?.current;
    if (!r) {
      this.accPlot.draw(0, [], PLOT_SECONDS);
      this.gyroPlot.draw(0, [], PLOT_SECONDS);
      return;
    }
    const n = Math.min(r.count, Math.round(PLOT_SECONDS * (r.info.odr_hz || 416) * 1.03));
    const data = r.data();
    const base = r.count - n;
    const ka = r.info.acc_g_per_lsb, kg = r.info.gyro_dps_per_lsb;
    const css = getComputedStyle(document.documentElement);
    const col = (v: string) => css.getPropertyValue(v).trim();
    const at = (k: number, ax: number) => data[(base + k) * 6 + ax];
    this.accPlot.draw(n, [
      { label: 'ax', color: col('--c-x'), value: (k) => at(k, 0) * ka },
      { label: 'ay', color: col('--c-y'), value: (k) => at(k, 1) * ka },
      { label: 'az', color: col('--c-z'), value: (k) => at(k, 2) * ka },
      { label: '|a|', color: col('--c-n'), value: (k) => Math.hypot(at(k, 0), at(k, 1), at(k, 2)) * ka },
    ], PLOT_SECONDS);
    this.gyroPlot.draw(n, [
      { label: 'gx', color: col('--c-x'), value: (k) => at(k, 3) * kg },
      { label: 'gy', color: col('--c-y'), value: (k) => at(k, 4) * kg },
      { label: 'gz', color: col('--c-z'), value: (k) => at(k, 5) * kg },
    ], PLOT_SECONDS);
  }
}
