// Verbindung ueber Web Bluetooth. NIE AUF HARDWARE GELAUFEN: Der Bau-Agent hat kein Board.
// Geschrieben nach der Web-Bluetooth-Spezifikation und ble-protokoll.md Kap. 2 und 3.

import { UUID_CONTROL, UUID_INFO, UUID_RAW, UUID_SERVICE, UUID_STATUS } from '../protocol/constants';
import { type BytesHandler, Listeners, type SensorLink } from './types';

export function webBluetoothAvailable(): boolean {
  return typeof navigator !== 'undefined' && 'bluetooth' in navigator && !!navigator.bluetooth;
}

function bytesOf(v: DataView): Uint8Array {
  // Kopie: Chrome darf den Puffer der Characteristic beim naechsten Ereignis wiederverwenden.
  return new Uint8Array(v.buffer.slice(v.byteOffset, v.byteOffset + v.byteLength));
}

export class WebBluetoothLink implements SensorLink {
  readonly kind = 'ble' as const;
  private control?: BluetoothRemoteGATTCharacteristic;
  private status?: BluetoothRemoteGATTCharacteristic;
  private info?: BluetoothRemoteGATTCharacteristic;
  private byUser = false;
  private readonly controlL = new Listeners<[Uint8Array]>();
  private readonly statusL = new Listeners<[Uint8Array]>();
  private readonly rawL = new Listeners<[Uint8Array]>();
  private readonly discL = new Listeners<[boolean]>();

  private constructor(private readonly device: BluetoothDevice) {
    device.addEventListener('gattserverdisconnected', () => {
      const byUser = this.byUser;
      this.byUser = false;
      this.control = this.status = this.info = undefined;
      this.discL.emit(byUser);
    });
  }

  /** Zeigt die Geraeteauswahl des Browsers. Braucht eine Benutzeraktion (Klick). */
  static async choose(): Promise<WebBluetoothLink> {
    const device = await navigator.bluetooth.requestDevice({
      // Kap. 3: Die 128-Bit-Service-UUID steht im Advertising, danach wird gefiltert.
      filters: [{ services: [UUID_SERVICE] }],
    });
    return new WebBluetoothLink(device);
  }

  get name(): string {
    return this.device.name ?? 'unbekannt';
  }

  get connected(): boolean {
    return !!this.device.gatt?.connected && !!this.control;
  }

  async connect(): Promise<void> {
    if (!this.device.gatt) throw new Error('Gerät hat keinen GATT-Server');
    // Wiederverbinden mit demselben Geraet geht ohne neue Auswahl und ohne Klick.
    const server = await this.device.gatt.connect();
    try {
      const service = await server.getPrimaryService(UUID_SERVICE);
      const info = await service.getCharacteristic(UUID_INFO);
      const control = await service.getCharacteristic(UUID_CONTROL);
      const status = await service.getCharacteristic(UUID_STATUS);
      const raw = await service.getCharacteristic(UUID_RAW);
      // Die Empfaenger werden nur einmal pro Characteristic-Objekt angehaengt. Ob der Browser
      // nach dem Wiederverbinden dieselben oder neue Objekte liefert, ist hier egal.
      this.listen(control, this.controlL);
      this.listen(status, this.statusL);
      this.listen(raw, this.rawL);
      // Reihenfolge: Control zuerst, damit keine Antwort verloren geht. Raw zuletzt.
      await control.startNotifications();
      await status.startNotifications();
      await raw.startNotifications();
      // Erst jetzt gilt die Verbindung als hergestellt (connected).
      this.info = info;
      this.control = control;
      this.status = status;
    } catch (e) {
      // GATT ist verbunden, aber Dienst oder Notifications fehlen: nicht halb verbunden
      // liegen lassen, sonst haelt der Browser die Verbindung und niemand trennt sie.
      this.control = this.status = this.info = undefined;
      if (this.device.gatt.connected) {
        this.byUser = true;
        this.device.gatt.disconnect();
      }
      throw e;
    }
  }

  private readonly hooked = new WeakSet<BluetoothRemoteGATTCharacteristic>();

  private listen(c: BluetoothRemoteGATTCharacteristic, l: Listeners<[Uint8Array]>): void {
    if (this.hooked.has(c)) return;
    this.hooked.add(c);
    c.addEventListener('characteristicvaluechanged', () => {
      if (c.value) l.emit(bytesOf(c.value));
    });
  }

  async disconnect(): Promise<void> {
    if (this.device.gatt?.connected) {
      this.byUser = true;
      this.device.gatt.disconnect();
    }
  }

  async readInfo(): Promise<Uint8Array> {
    if (!this.info) throw new Error('nicht verbunden');
    return bytesOf(await this.info.readValue());
  }

  async readStatus(): Promise<Uint8Array> {
    if (!this.status) throw new Error('nicht verbunden');
    return bytesOf(await this.status.readValue());
  }

  async writeControl(data: Uint8Array): Promise<void> {
    if (!this.control) throw new Error('nicht verbunden');
    await this.control.writeValueWithResponse(data as Uint8Array<ArrayBuffer>);
  }

  onControl(h: BytesHandler): void { this.controlL.add(h); }
  onStatus(h: BytesHandler): void { this.statusL.add(h); }
  onRaw(h: BytesHandler): void { this.rawL.add(h); }
  onDisconnect(h: (byUser: boolean) => void): void { this.discL.add(h); }
}
