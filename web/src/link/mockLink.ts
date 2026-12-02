// Verbindung zum Schein-Sensor. Gleiche Schnittstelle wie Web Bluetooth, gleiche Bytes.
// SIMULATION: hier ist kein Funk im Spiel.

import type { MockPeer, MockSensor } from '../mock/sensor';
import type { Clock } from '../util/clock';
import { type BytesHandler, Listeners, type SensorLink } from './types';

const CONNECT_DELAY_MS = 40;

export class MockLink implements SensorLink, MockPeer {
  readonly kind = 'mock' as const;
  private isConnected = false;
  private readonly controlL = new Listeners<[Uint8Array]>();
  private readonly statusL = new Listeners<[Uint8Array]>();
  private readonly rawL = new Listeners<[Uint8Array]>();
  private readonly discL = new Listeners<[boolean]>();

  constructor(readonly sensor: MockSensor, private readonly clock: Clock) {}

  get name(): string {
    return `${this.sensor.name} (Simulation)`;
  }

  get connected(): boolean {
    return this.isConnected;
  }

  connect(): Promise<void> {
    return new Promise((resolve, reject) => {
      this.clock.setTimeout(() => {
        if (!this.sensor.reachable) {
          reject(new Error('Schein-Sensor nicht erreichbar (simulierter Abbruch)'));
          return;
        }
        this.isConnected = true;
        this.sensor.attach(this);
        resolve();
      }, CONNECT_DELAY_MS);
    });
  }

  async disconnect(): Promise<void> {
    if (!this.isConnected) return;
    this.isConnected = false;
    this.sensor.detach(this);
    this.discL.emit(true);
  }

  async readInfo(): Promise<Uint8Array> {
    this.need();
    return this.sensor.readInfo();
  }

  async readStatus(): Promise<Uint8Array> {
    this.need();
    return this.sensor.readStatus();
  }

  async writeControl(data: Uint8Array): Promise<void> {
    this.need();
    this.sensor.writeControl(data.slice());
  }

  onControl(h: BytesHandler): void { this.controlL.add(h); }
  onStatus(h: BytesHandler): void { this.statusL.add(h); }
  onRaw(h: BytesHandler): void { this.rawL.add(h); }
  onDisconnect(h: (byUser: boolean) => void): void { this.discL.add(h); }

  // MockPeer: Notifications kommen wie beim echten Funk asynchron und in Reihenfolge an.
  deliverControl(data: Uint8Array): void { this.later(() => this.controlL.emit(data)); }
  deliverStatus(data: Uint8Array): void { this.later(() => this.statusL.emit(data)); }
  deliverRaw(data: Uint8Array): void { this.later(() => this.rawL.emit(data)); }

  lost(): void {
    if (!this.isConnected) return;
    this.isConnected = false;
    queueMicrotask(() => this.discL.emit(false));
  }

  private later(fn: () => void): void {
    queueMicrotask(() => {
      if (this.isConnected) fn();
    });
  }

  private need(): void {
    if (!this.isConnected) throw new Error('nicht verbunden');
  }
}
