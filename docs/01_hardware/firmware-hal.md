# Firmware-HAL (Hardware-Schicht)

Stand 02.12.2026, Hardware-Agent. Status: Plan. Auf Hardware gelaufen ist nur, was als «gemessen» markiert ist (Test-Logger des Software-Agenten, ein Board).

Legende: [B] belegt, [A] Annahme, [O] offen, [R] gerechnet.

Grundlage: Board-Paket «Seeed nRF52 Boards» 1.1.13 (Arduino, Bluefruit). Befunde aus dessen Quelltext stammen vom Software-Agenten (`uebergaben.md`, 02.12.2026). API-Wunschliste: `schnittstellen.md` H8 und `abstimmung.md`.

## 1. Reihenfolge in `hal_init()`

| # | Schritt | Beleg |
|---|---|---|
| 1 | P0.14 (VBAT_ENABLE) als Ausgang LOW. Erste Anweisung überhaupt | Regel aus `bom.md` Kap. 6, siehe Kap. 2 |
| 2 | P1.08 (`PIN_LSM6DS3TR_C_POWER`) als Ausgang HIGH mit hoher Treiberstärke (H0H1), dann warten | [B] Quelltext Board-Paket, gemessen 02.12.2026 |
| 3 | `Wire1` mit 400 kHz, WHO_AM_I lesen, Sollwert 0x6A | [B] gemessen 02.12.2026 an einem Board |
| 4 | RTC2 für `hal_time_us()` starten (Kap. 3) | [B] gemessen 02.12.2026 |
| 5 | IMU einstellen, FIFO starten (Kap. 4) | |
| 6 | Taster D1 mit internem Pull-up, Entprellung in der HAL | [A] |

Die Wartezeit nach Schritt 2 übernehme ich aus der Seeed-Bibliothek, bis die Einschwingzeit gemessen ist (Kap. 4).

## 2. P0.14 ist beim Start kurz HIGH

Befund SW: `initVariant()` setzt P0.14 als Ausgang HIGH, bevor `setup()` läuft. Meine Regel «nie HIGH» wird also bei jedem Start kurz verletzt.

Bewertung:
- Mit P0.14 HIGH (3,3 V) liegt P0.31 über dem Teiler 1 MΩ / 510 kΩ bei 3,3 V + (VBAT − 3,3 V) x 0,338 [R]. Bei 3,7 V Akku sind das 3,44 V, bei voll geladenen 4,2 V rund 3,60 V [R].
- Das ist die Grenze, vor der das Seeed-Wiki warnt [B, `bom.md` Kap. 6]. Die Grenze von 3,6 V habe ich nicht am Nordic-Datenblatt nachgelesen [A].
- Der Strom in den Pin ist durch 1 MΩ auf unter 1 µA begrenzt [R]. Die Dauer ist die Zeit von `initVariant()` bis zur ersten Zeile in `setup()`, vermutlich Millisekunden [A, nicht gemessen].
- Steht der Hauptschalter auf AUS, ist der Akku getrennt und das Problem entfällt.

Entscheid für den Prototyp: **Keine eigene Variant-Datei.** Das Risiko ist klein, ein eigener Board-Eintrag erschwert jedes Update des Pakets. P0.14 bleibt die erste Anweisung in `setup()`. Für die Produkt-Firmware (Zephyr) steht die Belegung in unserer eigenen Board-Definition, dann ist der Pin von Anfang an LOW.

Prüfung in M1: Spannung an P0.31 nach dem Start mit dem Multimeter messen (erwartet rund ein Drittel der Akkuspannung).

## 3. Zeitbasis `hal_time_us()`

- Quelle: RTC2 am 32,768-kHz-Quarz. Auflösung 30,52 µs, Zähler 24 Bit, Überlauf alle 512 s, per Überlauf-Interrupt auf 64 Bit verlängert [B, Befund und Messung SW 02.12.2026].
- `micros()` des Pakets taugt nicht (Raster rund 1 ms, FreeRTOS-Tick) [B, Befund SW].
- RTC2 wird im Paket nicht benutzt [B, Befund SW]. RTC0 belegt nach meinem Wissen der SoftDevice, RTC1 der FreeRTOS-Tick [A].
- Der Quarz ist bestückt und im Paket aktiv (`USE_LFXO`) [B].
- Reicht das Raster? Der Zeitstempel eines Blocks liegt höchstens ±15 µs daneben. Die Software schätzt die Rate über viele Blöcke, über 60 s macht das weniger als 0,001 % aus [R]. Es reicht.

Antwort auf SW-Punkt 1 vom 30.11.2026: `hal_time_us()` stützt sich auf den Quarz, Auflösung 30,52 µs.

## 4. IMU LSM6DS3TR-C

| Punkt | Stand |
|---|---|
| Einstellung | 416 Hz, ±16 g, ±2000 dps, BDU an, FIFO kontinuierlich mit Schwelle |
| Echte Rate | 428,05 bis 428,08 Hz an einem Board, +2,9 % [B, Messung SW 02.12.2026] |
| Toleranz der Rate | Im Datenblatt nicht gefunden. Bei verwandten Chips nennt ST eine Abweichung von rund 2 % (1 Hz bei 52 Hz, eine Standardabweichung, LSM6DSO) und Unterschiede zwischen Fertigungslosen [B, ST-Forum]. +2,9 % passt dazu. Zweites Board messen |
| FIFO-Tiefe (L5) | ST nennt «bis 4 kByte» [B]. Plan konservativ: 4096 Byte / 12 Byte pro Sample = 341 Samples, 0,8 s bei 428 Hz [R, Aufbau der FIFO-Wörter nicht geprüft]. Schwelle 32 Samples (75 ms). Höchster Füllstand wird in M1 gemessen |
| Filter (Punkt 7) | Vorerst Grundeinstellung des Sensors, kein zusätzlicher Tiefpass [A]. Bandbreite und Laufzeit von Beschleunigung und Kreisel sind **offen**: Datenblatt und AN5130 konnte ich in dieser Sitzung nicht lesen [O] |
| Einschwingzeit (L4) | Platzhalter 200 ms bleibt [A]. Messung in M1: Rohdaten ab dem Start, Zeit bis Mittelwert und Rauschen stabil sind [O] |
| Achsdrehung | Vorzeichenumkehr sättigt: −32768 wird +32767, kein Überlauf (Antwort auf SW-Rückfrage (a)) |
| Anschlag | Der Kreisel klemmt bei 32764, nicht 32767 [B, Messung SW]. Die HAL meldet Rohwerte unverändert, die Prüfung macht die Software |
| Schock | 10 000 g für 0,2 ms [B, Datenblatt DocID030071, siehe `bom.md` Kap. 4] |

## 5. API-Ergänzungen (L2, L3)

| Funktion | Umsetzung | Beleg |
|---|---|---|
| `hal_device_id()` | 64 Bit aus dem Register FICR DEVICEID des nRF52840 | [A, Registername aus dem Gedächtnis, am Nordic-Datenblatt prüfen] |
| `hal_reboot(mode)` | `normal`: Systemreset. `bootloader`: Wert in GPREGRET schreiben, dann Reset. Der Adafruit-Bootloader startet dann im DFU-Modus | [A, Wert für GPREGRET im Bootloader-Quelltext prüfen] |

Eintrag in `schnittstellen.md` folgt, sobald beide Punkte geprüft sind.

## 6. Offen

1. Filter und Laufzeit (Punkt 7), Einschwingzeit (L4): Datenblatt DocID030071 und AN5130 lesen.
2. Freier RAM (Punkt 10): in M1 messen.
3. Rate und P0.31 am zweiten Board messen.
4. `hal_device_id()` und `hal_reboot()` an den Quellen prüfen.

## Quellen

- Befunde zum Board-Paket und Messung: `docs/shared/uebergaben.md` (SW, 02.12.2026), `docs/02_software/messung-2026-12-02.md`
- ST-Forum, Abweichung der Rate bei LSM6DSO: https://community.st.com/mems-sensors-48/lsm6dso-x-actual-odr-vs-configuration-34928
- ST-Forum, Rate je nach Fertigungslos: https://community.st.com/t5/mems-sensors/lower-than-expected-sampling-rate-for-accelerometer-and/td-p/82219
- ST Produktseite LSM6DS3TR-C (FIFO 4 kByte): https://st.com/en/mems-and-sensors/lsm6ds3tr-c.html
