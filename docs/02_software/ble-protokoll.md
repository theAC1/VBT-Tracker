# BLE-Protokoll VBT Tracker, Version 0.1 (Entwurf)

Stand 28.11.2026, Software-Agent. Status: Entwurf, noch nicht auf Hardware getestet. Bis Ende M1 änderbar, danach wird v1.0 eingefroren. Kurzfassung steht in `docs/shared/schnittstellen.md`.

Kennzeichnung: **[Q]** = mit Quelle belegt (Liste am Ende), **[A]** = Annahme, noch zu prüfen, **[R]** = selbst gerechnet (Skript, nachvollziehbar aus den Formeln).

## 1. Grundsätze
- Der Sensor ist GATT-Server (Peripheral), die App ist Client (Central).
- Alle Mehrbyte-Werte Little Endian. Reservierte Felder sind 0 und werden vom Empfänger ignoriert.
- Rohdaten gehen unkalibriert in Sensor-LSB über die Leitung. Skalierung steht im Info-Paket. Grund: Jede Auswertung bleibt offline reproduzierbar.
- Primäre Zeitachse ist der Sample-Zähler, nicht die Ankunftszeit des Pakets.
- Eigene UUIDs, eigene Paketformate, eigene Opcodes. Vom gpath-Protokoll wurde nichts übernommen.

## 2. GATT-Übersicht

Basis-UUID (zufällig erzeugt): `12f8xxxx-742b-44aa-a26b-55083f6dbac5`

| Element | UUID | Eigenschaften | Zweck |
|---|---|---|---|
| VBT Service | `12f80001-...` | | Hauptdienst, wird im Advertising gesendet |
| Info | `12f80002-...` | Read | Versionen, Skalierung, Fähigkeiten |
| Control | `12f80003-...` | Write (mit Antwort), Notify | Kommandos und deren Antworten |
| Status | `12f80004-...` | Read, Notify | Zustand, Pufferstand, Akku |
| Raw | `12f80005-...` | Notify | IMU-Rohdaten |
| Rep | `12f80006-...` | Notify | Rep-Kennzahlen vom Sensor (erst M4, reserviert) |
| Battery Service | `0x180F` / `0x2A19` | Read, Notify | Akkustand in Prozent (Standard) |
| Device Information | `0x180A` | Read | Hersteller, Modell (Standard, optional) |
| SMP (OTA) | siehe Kap. 9 | | Erst mit Zephyr/MCUboot |

Firmware-Version und Geräte-ID stehen bewusst im eigenen Info-Paket, damit die App nicht von 0x180A abhängt. [A] Web Bluetooth sperrt einzelne Standard-Charakteristiken über eine Blocklist, welche genau ist vor M1 zu prüfen.

## 3. Advertising und Verbindung
- Name `VBT-XXXX` (XXXX = letzte 4 Hex-Stellen der Geräte-ID), im Scan Response. Die 128-Bit-Service-UUID steht im Advertising-Paket, damit Web Bluetooth danach filtern kann.
- Advertising-Intervall: 30 s schnell, danach langsam. Für Apple-Geräte einen der empfohlenen Werte verwenden, z. B. 318,75 ms. [Q1] Endwerte zusammen mit dem Strombudget des Hardware-Agenten.
- Verbindungsparameter, vom Sensor angefragt: Intervall 15 bis 30 ms, Latency 0, Supervision Timeout 6 s. Begründung: Apple akzeptiert Interval Min erst ab 15 ms, in Vielfachen von 15 ms, und Interval Max muss mindestens 15 ms darüber liegen. [Q1] Das Central entscheidet, der Sensor muss mit jedem Ergebnis funktionieren.
- MTU: Der Sensor akzeptiert bis 247. Web Bluetooth hat keine MTU-API, die effektive MTU kennt nur der Sensor. [Q2] Er meldet sie im Info-Paket. Erwartung [A]: Android 247 oder mehr, iOS 185. Wird in M1 pro Plattform gemessen.
- Keine Kopplung (Pairing/Bonding) in Phase 1. Begründung und Risiko siehe Kap. 10.

## 4. Paketformate

### 4.1 Info (Read, 28 Byte)
| Offset | Typ | Feld | Bemerkung |
|---|---|---|---|
| 0 | u8 | proto_major | 0 |
| 1 | u8 | proto_minor | 1 |
| 2 | u8 | fw_major | |
| 3 | u8 | fw_minor | |
| 4 | u8 | fw_patch | |
| 5 | u8 | hw_rev | vom Hardware-Agenten vergeben |
| 6 | u16 | odr_hz | nominale Abtastrate, aktuell konfiguriert |
| 8 | f32 | acc_g_per_lsb | Skalierung Beschleunigung |
| 12 | f32 | gyro_dps_per_lsb | Skalierung Drehrate |
| 16 | u32 | caps | Bit 0 Raw-Stream, 1 Replay, 2 Reps auf Sensor, 3 Flash-Log, 4 OTA, 5 Temperatur |
| 20 | u32 | device_id | eindeutige ID des Chips (untere 32 Bit) |
| 24 | u16 | buf_samples | Kapazität des Ringpuffers in Samples |
| 26 | u16 | att_mtu | aktuell ausgehandelte MTU |

Die Skalierung wird explizit übertragen und nicht aus dem Messbereich berechnet. Grund: Bei ST-Sensoren ist die Gyro-Empfindlichkeit nicht Range/32768 (laut Datenblatt 70 mdps/LSB bei ±2000 dps, rechnerisch wären es 61). [A] Wert aus dem Gedächtnis, vom Hardware-Agenten am Datenblatt zu bestätigen.

### 4.2 Status (Read, Notify, 16 Byte)
Notify bei jeder Zustandsänderung und einmal pro Sekunde während eines Satzes.

| Offset | Typ | Feld | Bemerkung |
|---|---|---|---|
| 0 | u8 | state | 0 IDLE, 1 SET, 2 PAUSE, 3 reserviert, 4 DFU bereit, 255 ERROR |
| 1 | u8 | flags | Bit 0 Stream aktiv, 1 Replay läuft, 2 lädt, 3 USB vorhanden, 4 IMU war am Anschlag, 5 Puffer überschrieben, 6 Uhrzeit gesetzt |
| 2 | u16 | set_id | aktueller oder letzter Satz |
| 4 | u32 | idx_head | neuestes Sample im Puffer |
| 8 | u32 | idx_tail | ältestes Sample im Puffer |
| 12 | u16 | batt_mv | Akkuspannung in mV |
| 14 | i8 | temp_c | Temperatur, 127 = nicht verfügbar |
| 15 | u8 | error | 0 = kein Fehler |

### 4.3 Control (Write mit Antwort, Notify)
Anfrage: `[u8 opcode][u8 seq][Nutzdaten]`
Antwort per Notify: `[u8 opcode][u8 seq][u8 status][Nutzdaten]`
Die Richtung unterscheidet Anfrage und Antwort. `seq` wählt die App frei, die Antwort wiederholt ihn.

Status: 0 OK, 1 unbekannter Opcode, 2 ungültiger Parameter, 3 im aktuellen Zustand nicht erlaubt, 4 beschäftigt, 5 nicht unterstützt, 6 MTU zu klein, 7 Hardwarefehler.

| Opcode | Name | Nutzdaten | Phase |
|---|---|---|---|
| 0x01 | PING | beliebig, wird zurückgesendet | M1 |
| 0x02 | SET_TIME | u32 Unix-Zeit (UTC, s) | M1 |
| 0x10 | START_SET | u16 set_id, u16 last_dag (Last in 0,1 kg), u8 exercise_id, u8 reserviert | M1 |
| 0x11 | STOP_SET | keine | M1 |
| 0x12 | END_SESSION | keine, Sensor geht nach IDLE und gibt den Puffer frei | M1 |
| 0x13 | SET_LOAD | u16 last_dag | M4 |
| 0x20 | STREAM_START | u32 ab_index (0xFFFFFFFF = nur live) | M1 |
| 0x21 | STREAM_STOP | keine | M1 |
| 0x22 | IMU_CONFIG | u16 odr_hz, u8 acc_range_g, u8 reserviert, u16 gyro_range_dps. Nur in IDLE. Antwort enthält die tatsächlich gesetzten Werte | M1 |
| 0x30 | CAL_WRITE | Kalibrierdaten auf dem Sensor speichern | M4, reserviert |
| 0x31 | CAL_READ | Kalibrierdaten lesen | M4, reserviert |
| 0x40 | IDENTIFY | LED blinkt | M1 |
| 0x50 | ENTER_DFU | nur mit Bestätigung am Gerät, siehe Kap. 10 | M5 |
| 0x51 | REBOOT | keine | M1 |
| 0x60 | REP_REPLAY | u16 set_id, Rep-Pakete des Satzes erneut senden | M4, reserviert |

`exercise_id` und `last_dag` sind für den Sensor in Phase 1 nur Etiketten. Kalibrierung läuft in Phase 1 komplett in der App auf Rohdaten (6 Lagen aufnehmen, Matrix rechnen, pro device_id speichern), dafür braucht es kein Kommando.

### 4.4 Raw (Notify)
Kopf 12 Byte, danach n Samples zu je 12 Byte. n = (Länge - 12) / 12.

| Offset | Typ | Feld | Bemerkung |
|---|---|---|---|
| 0 | u8 | type | 0x01 = IMU, 6 Achsen, int16 |
| 1 | u8 | flags | Bit 0 REPLAY (aus Puffer), 1 GAP (davor fehlen Samples), 2 LAST (letztes Paket des Satzes) |
| 2 | u16 | set_id | |
| 4 | u32 | sample_index | Index des ersten Samples, 0 bei Satzstart |
| 8 | u32 | t_us | Zeit des ersten Samples in µs seit Boot, läuft nach 71,6 min über [R] |
| 12 | 6 x i16 | ax, ay, az, gx, gy, gz | pro Sample, Sensor-LSB, Achsen gemäss Hardware-Teil der Schnittstelle |

Der Sensor füllt ein Paket so weit, wie die MTU erlaubt. Unter MTU 27 passt kein Sample, STREAM_START antwortet dann mit Status 6.

Warum `t_us` zusätzlich zum Index: Die echte Abtastrate eines MEMS-Sensors weicht von der nominalen ab, die Genauigkeit steht laut ST nicht im Datenblatt. [Q3] Ein Fehler der Rate geht 1:1 in die Geschwindigkeit ein (v ist das Integral von a über die Zeit). Die App schätzt die echte Rate pro Satz aus `t_us` gegen `sample_index`.

### 4.5 Rep (Notify, Entwurf für M4, 24 Byte)
| Offset | Typ | Feld |
|---|---|---|
| 0 | u8 | type = 0x10 |
| 1 | u8 | flags (Bit 0 REPLAY, 1 geringe Qualität) |
| 2 | u16 | set_id |
| 4 | u16 | rep_nr |
| 6 | u16 | dauer_ms (konzentrisch) |
| 8 | u32 | sample_index_start |
| 12 | i16 | mean_v_mm_s |
| 14 | i16 | peak_v_mm_s |
| 16 | i16 | mpv_mm_s |
| 18 | u16 | rom_mm |
| 20 | u8 | algo_version |
| 21 | u8 | qualitaet |
| 22 | u16 | reserviert |

Wird erst festgelegt, wenn M2/M3 zeigen, welche Kennzahlen der Sensor sinnvoll selbst rechnen kann.

## 5. Zustandsautomat (Anwendungsschicht)

| Zustand | IMU | Bedeutung |
|---|---|---|
| IDLE | aus oder Wake-on-Motion | keine Messung |
| SET | läuft mit odr_hz | Messung, sample_index zählt ab 0, Daten in den Ringpuffer, bei aktivem Stream zusätzlich per Notify |
| PAUSE | Sparbetrieb | Satz beendet, Puffer bleibt für Nachlieferung erhalten |

Übergänge: IDLE → SET (START_SET), SET → PAUSE (STOP_SET), PAUSE → SET (START_SET), PAUSE → IDLE (END_SESSION oder Timeout, Vorschlag 10 min [A]). Die Verbindung ist davon unabhängig: Ein Satz läuft bei Verbindungsverlust weiter. Schlafen und Aufwachen gehören zur Hardware-Schicht, die Anwendungsschicht meldet nur "darf schlafen".

## 6. Verhalten bei Verbindungsabbruch
1. Der Sensor schreibt immer zuerst in den Ringpuffer (RAM). Notify liest daraus. Ist die Sendewarteschlange voll, bleibt das Sample im Puffer und geht nicht verloren.
2. Nach dem Wiederverbinden liest die App den Status, sendet STREAM_START mit dem nächsten erwarteten Index. Der Sensor liefert ab dort nach (Flag REPLAY), schneller als Echtzeit, danach live.
3. Ist der Index schon überschrieben, startet der Sensor beim ältesten vorhandenen Sample und setzt GAP. Die App erkennt die Lücke am Indexsprung.
4. Die App interpoliert Lücken nicht. Betroffene Reps werden als ungültig markiert und nicht in Kennzahlen gezählt.

Puffergrösse [R]: 12 Byte pro Sample. 64 kB RAM reichen für 26 s bei 208 Hz oder 13 s bei 416 Hz. Vorschlag 64 kB, mit dem Hardware-Agenten abzustimmen. Der 2-MB-QSPI-Flash des Boards [Q4] würde roh für 14 min bei 208 Hz reichen. Das ist eine Option für M4 (Sätze ohne Handy), nicht für M1.

## 7. Durchsatz und Latenz [R]

Rechnung: Samples pro Paket = (MTU - 3 - 12) / 12, abgerundet.

| ODR | MTU | Samples/Paket | Pakete/s | Datenrate | Füllzeit Paket |
|---|---|---|---|---|---|
| 208 Hz | 247 | 19 | 10,9 | 2,6 kB/s (21 kbit/s) | 91 ms |
| 208 Hz | 185 | 14 | 14,9 | 2,7 kB/s | 67 ms |
| 208 Hz | 104 | 7 | 29,7 | 2,9 kB/s | 34 ms |
| 416 Hz | 247 | 19 | 21,9 | 5,3 kB/s (42 kbit/s) | 46 ms |
| 416 Hz | 185 | 14 | 29,7 | 5,3 kB/s | 34 ms |
| 416 Hz | 104 | 7 | 59,4 | 5,7 kB/s | 17 ms |

Untergrenze der Kapazität, wenn pro Verbindungsintervall nur ein Paket durchgeht: 30 ms und MTU 185 ergeben 33 Pakete/s, also 6,1 kB/s. 208 Hz hat damit in jedem Fall Reserve. 416 Hz bei kleiner MTU (104, 59 Pakete/s) braucht mehrere Pakete pro Intervall. Das ist üblich, aber nicht garantiert und wird in M1 gemessen. MTU 104 wurde für Chrome auf einer Plattform berichtet. [Q2]

Latenz bis zur App: Füllzeit des Pakets plus höchstens ein Verbindungsintervall, also rund 50 bis 120 ms. Für Feedback nach jeder Wiederholung reicht das. Die Zahlen sind gerechnet, nicht gemessen.

## 8. Versionierung
- `proto_major` ändert bei jeder inkompatiblen Änderung. Die App verweigert die Messung, wenn sie die Major-Version nicht kennt, und zeigt das an.
- `proto_minor` ändert bei kompatiblen Erweiterungen: neue Opcodes, neue Pakettypen, neue Felder am Paketende.
- Empfänger ignorieren unbekannte Pakettypen, unbekannte Flag-Bits und zusätzliche Bytes am Ende.
- 0.x ist Entwurf. Jede Änderung braucht einen Eintrag in `docs/shared/entscheidungen.md`.
- Testvektoren (Hex-Dump plus erwartete Dekodierung) liegen später unter `/protocol/testvectors` und gelten für Firmware, Python und Web gleich.

## 9. OTA-Update
- Prototyp mit Arduino: Das Board wird mit dem Adafruit nRF52 Bootloader geliefert. [Q5] Dieser kann DFU über BLE, laut Forum auch auf dem XIAO mit dem Bluefruit-Stack (`bledfu`). [Q6] Einschränkung: kein Rollback bei fehlerhaftem Update. [Q7] Für den Prototyp reicht USB (UF2).
- Später mit Zephyr / nRF Connect SDK: MCUboot plus MCUmgr/SMP über BLE. Das ist der von Nordic dokumentierte Weg für die nRF52-Serie. [Q8] Das Board wird von Zephyr unterstützt (`xiao_ble/nrf52840/sense`). [Q4]
- Offene Risiken: Partitionierung (1 MB interner Flash für zwei Slots, oder zweiter Slot im QSPI-Flash). Im Nordic-Forum gibt es Berichte über Build-Probleme mit MCUboot und externem Flash auf genau diesem Board. [Q9] Der Wechsel des Bootloaders braucht voraussichtlich einen SWD-Programmer. [A] Vor einem Kauf Juan fragen.
- SMP belegt einen eigenen Standard-Service. Die UUID wird vor der Umsetzung aus der Zephyr-Doku übernommen, nicht aus dem Gedächtnis.

## 10. Sicherheit
- Phase 1 ohne Pairing. Die Daten sind Bewegungsdaten eines Trainingsgeräts, der Schutzbedarf der Funkstrecke ist gering.
- Risiko: Jeder in Funkreichweite kann sich verbinden und Kommandos senden. Darum gilt: ENTER_DFU wirkt nur, wenn das Gerät am USB hängt oder eine Taste gedrückt wird. Dafür braucht es eine Taste oder die USB-Erkennung (Bedarf an den Hardware-Agenten gemeldet).
- Der Sensor akzeptiert nur eine Verbindung gleichzeitig.
- Pairing mit Verschlüsselung wird neu bewertet, falls der Sensor an Dritte geht.

## 11. Offene Punkte
1. MTU und Pakete pro Intervall auf Chrome Android, Chrome Linux und iOS (Bluefy) messen.
2. Ringpuffergrösse und Flash-Nutzung mit dem Hardware-Agenten festlegen.
3. Abtastrate endgültig wählen, nachdem in M2 Aufnahmen mit 416 Hz offline auf 208 und 104 Hz reduziert und verglichen wurden.
4. Web-Bluetooth-Blocklist gegen die verwendeten Standard-UUIDs prüfen.
5. Rep-Paket erst nach M3 festlegen.

## Quellen
- [Q1] Apple, QA1931, Advertising- und Verbindungsparameter: https://developer.apple.com/library/archive/qa/qa1931/_index.html
- [Q2] Web Bluetooth CG, Issue 383 (keine MTU-API, MTU-Verhalten): https://github.com/WebBluetoothCG/web-bluetooth/issues/383
- [Q3] ST Community, LSM6DS3 ODR-Genauigkeit nicht im Datenblatt (betrifft LSM6DS3, für LSM6DS3TR-C als gleich angenommen): https://community.st.com/mems-sensors-48/lsm6ds3-characteristics-4983
- [Q4] Zephyr, Board XIAO BLE (Sense): https://docs.zephyrproject.org/latest/boards/seeed/xiao_ble/doc/index.html
- [Q5] Zephyr-Doku zum Board (Auslieferung mit Adafruit nRF52 Bootloader), gleiche Seite wie [Q4]
- [Q6] Seeed-Forum, OTA DFU mit XIAO BLE Sense aus Arduino: https://forum.seeedstudio.com/t/xiao-ble-sense-ota-dfu-from-arduino-ide-code/292567
- [Q7] ESPHome, Adafruit-Bootloader ohne OTA-Rollback: https://esphome.io/components/ota/adafruit_ble/
- [Q8] Nordic, FOTA auf nRF52 über MCUmgr/SMP: https://developer.nordicsemi.com/nRF_Connect_SDK/doc-legacy/2.7.0/nrf/device_guides/nrf52/fota_update.html
- [Q9] Nordic DevZone, MCUboot und externer Flash auf XIAO BLE Sense: https://devzone.nordicsemi.com/f/nordic-q-a/113318/mcuboot-exfat-usb-filesystem-and-flash-region-overflows/497836
