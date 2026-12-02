// Eine Verbindung zu einem Sensor, auf Ebene der Bytes. Zwei Umsetzungen: Web Bluetooth
// (echter Sensor) und der Schein-Sensor. Alles darueber (Dekodieren, Satz, Nachfordern)
// kennt nur diese Schnittstelle und weiss nicht, welche es ist.

export type LinkKind = 'ble' | 'mock';

export type BytesHandler = (data: Uint8Array) => void;

export interface SensorLink {
  readonly kind: LinkKind;
  /** Name fuer die Anzeige, zum Beispiel VBT-1A2B. */
  readonly name: string;
  readonly connected: boolean;
  /** Verbindet (erneut) und meldet die Notifications von Control, Status und Raw an. */
  connect(): Promise<void>;
  /** Trennt auf Wunsch der App. Loest onDisconnect mit byUser = true aus. */
  disconnect(): Promise<void>;
  readInfo(): Promise<Uint8Array>;
  readStatus(): Promise<Uint8Array>;
  /** Write mit Antwort auf Control. */
  writeControl(data: Uint8Array): Promise<void>;
  onControl(handler: BytesHandler): void;
  onStatus(handler: BytesHandler): void;
  onRaw(handler: BytesHandler): void;
  onDisconnect(handler: (byUser: boolean) => void): void;
}

/** Kleine Hilfe fuer beide Umsetzungen: Listen von Empfaengern. */
export class Listeners<T extends unknown[]> {
  private list: ((...args: T) => void)[] = [];
  add(fn: (...args: T) => void): void {
    this.list.push(fn);
  }
  emit(...args: T): void {
    for (const fn of this.list) fn(...args);
  }
}
