> **Kopie** aus dem Claude-Projekt "VBT Tracker", Stand 02.12.2026. Massgebend ist das Original im Projekt. Nicht hier bearbeiten, siehe `README.md` in diesem Ordner.

# Schnittstellen Hardware <-> Software

## Teil Hardware (pflegt Hardware-Agent)
Abtastrate, Messbereiche, Achsdefinition, Rohdatenformat, HAL-API, Akku/Status.

**Version v0.1, 28.11.2026, Entwurf. Noch keine Hardware vorhanden, nichts gemessen.**
Legende: [B] belegt (Quellen in `docs/01_hardware/bom.md`), [A] Annahme, [O] offen.

### H1. Hardware-Basis
- Board: Seeed XIAO nRF52840 Sense, IMU onboard LSM6DS3TR-C. [B]
- `hw_rev` = 1 (XIAO Sense, Onboard-IMU, Prototyp v1).
- Firmware-Plattform M1: Arduino, Paket "Seeed nRF52 Boards" (non-mbed, Bluefruit). Gleicher Vorschlag wie vom Software-Agenten. Später Zephyr. Die HAL ist in C gehalten, damit die API beim Wechsel gleich bleibt. [A]

### H2. Abtastung und Messbereiche

| Parameter | Standard | Wählbar | Bemerkung |
|---|---|---|---|
| Abtastrate (ODR) | 208 Hz | 416 Hz | Die IMU kennt 104/208/416/833 Hz, nicht 200/400. [B] |
| Beschleunigung | ±16 g | ±2/4/8 g | |
| Drehrate | ±2000 °/s | ±125 bis ±1000 °/s | |
| Betriebsart IMU | High-Performance | | 0,90 mA [B] |
| Accel und Gyro | gleiche ODR, gemeinsam aus dem Sensor-FIFO | | kein Timer-Polling |

Empfindlichkeit laut Datenblatt (Tabelle 3), geht unverändert ins Info-Paket [B]:

| Bereich Accel | g/LSB | Bereich Gyro | dps/LSB |
|---|---|---|---|
| ±2 g | 0.000061 | ±125 °/s | 0.004375 |
| ±4 g | 0.000122 | ±250 °/s | 0.00875 |
| ±8 g | 0.000244 | ±500 °/s | 0.0175 |
| ±16 g | 0.000488 | ±1000 °/s | 0.035 |
| | | ±2000 °/s | 0.070 |

Weitere Datenblattwerte für die Signalverarbeitung [B]:
- Rauschdichte Accel 90 µg/√Hz bei ±2/4/8 g, 130 µg/√Hz bei ±16 g. Gyro 5 mdps/√Hz.
- Zero-g-Offset ±40 mg, Drift ±0,5 mg/°C. Gyro-Nullrate ±3 °/s, Drift ±0,05 °/s/°C.
- Empfindlichkeitsdrift ±0,01 %/°C (Accel), ±0,007 %/°C (Gyro).

Einschätzung [A]:
- ±16 g kostet rund 44 % mehr Rauschen als ±8 g. Das ist gegenüber Offset- und Lagefehlern klein (grob 1,3 mm/s nach 1 s Integration). Start mit ±16 g ist sinnvoll, Prüfung der Spitzenwerte nach den ersten Aufnahmen.
- Bei ±2000 °/s liegt 1 LSB (70 mdps) in der Grössenordnung des Rauschens. Bleiben die Drehraten klein, ist ±1000 °/s besser.

### H3. Achsdefinition (Gehäuse-Koordinaten)

Die HAL liefert die Werte im Gehäuse-Koordinatensystem (rechtshändig). Die Umsetzung vom Chip-System ist eine reine Vertauschung und Vorzeichenumkehr von Achsen, also verlustfrei. Keine Skalierung, keine Filterung, keine Kalibrierung in der MCU.

```
Draufsicht, Deckel oben, Magnetseite unten

   +------------------------------------+
   |              +Y ^                  |
   |                 |                  |
   |                 o-----> +X         |
   |           +Z zeigt aus dem Deckel  |
   +------------------------------------+
   <---------- lange Kante ca. 50 mm --->
```

- +X: entlang der langen Gehäusekante, an der Langhantel parallel zur Stangenachse
- +Z: senkrecht zur Auflagefläche, weg von der Stange (Magnetseite = -Z). Sensor oben auf waagrechter Stange: +Z zeigt nach oben.
- +Y: ergänzt das Rechtssystem
- Vorzeichen: Die Achse, die in Ruhe nach oben zeigt, misst +1 g. Sensor oben auf der Stange: (0, 0, +1 g).
- Drehraten: positiv nach Rechte-Hand-Regel um die jeweilige Achse.
- Zuordnung Chip-Achsen zu Gehäuse-Achsen: wird in M1 am Board ausgemessen und fest hinterlegt. [O]
- Die Montagelage ist in der Praxis beliebig (um die Stange gedreht, seitlich am Gewichtsstapel). Die Schwerkraftrichtung muss die Software immer selbst schätzen.

### H4. Rohdatenformat

```c
// Ein Sample, 12 Byte, little endian, Sensor-LSB
typedef struct __attribute__((packed)) {
    int16_t ax, ay, az;   // Beschleunigung, Gehäuse-Achsen
    int16_t gx, gy, gz;   // Drehrate, Gehäuse-Achsen
} hal_imu_sample_t;

#define HAL_IMU_BLOCK_MAX 32

typedef struct {
    uint32_t seq;         // Index des ersten Samples seit hal_imu_start(), lückenlos gezählt
    uint64_t t_us;        // MCU-Zeit des LETZTEN Samples im Block, µs seit Boot
    uint8_t  count;       // Anzahl gültiger Samples
    uint8_t  flags;       // Bit0: vor diesem Block gingen Samples verloren, Bit1: Anschlag im Block
    hal_imu_sample_t s[HAL_IMU_BLOCK_MAX];
} hal_imu_block_t;
```

- Ein Block entspricht genau einem Auslesen des Sensor-FIFO. Kein Sample doppelt, keines ausgelassen. Geht doch etwas verloren, springt `seq`, Bit0 ist gesetzt und `hal_imu_dropped()` zählt mit.
- Zeit: `t_us` gehört zum letzten Sample des Blocks (Zeitpunkt des FIFO-Interrupts). Die echte Rate ergibt sich aus `t_us` gegen `seq`. Die Zeit des ersten Samples für das Raw-Paket rechnet die Anwendungsschicht daraus.
- Standard-Blockgrösse: 4 Samples bei 208 Hz, 8 bei 416 Hz, also rund 19 ms. Einstellbar. [A]
- Reserve im Sensor-FIFO: 682 Samples, also 3,3 s bei 208 Hz und 1,6 s bei 416 Hz. [B, gerechnet aus 4096 Werten à 16 Bit]

### H5. HAL-API (Entwurf)

```c
// Rückgabe: 0 = ok, negativ = Fehler
int      hal_init(void);                                   // Pins sicher setzen (P0.14 LOW), I2C, IMU-Reset
int      hal_imu_start(uint16_t odr_hz, uint8_t acc_range_g,
                       uint16_t gyro_range_dps, hal_imu_block_cb_t cb);
int      hal_imu_stop(void);
int      hal_imu_get_scale(float *acc_g_per_lsb, float *gyro_dps_per_lsb);
uint32_t hal_imu_dropped(void);                            // verlorene Samples seit Start
uint64_t hal_time_us(void);

uint16_t hal_batt_mv(void);
bool     hal_batt_charging(void);                          // P0.17 LOW
bool     hal_usb_present(void);
int8_t   hal_temp_c(void);                                 // Temperatursensor der IMU, 127 = nicht verfügbar

void     hal_led_set(hal_led_pattern_t p);
void     hal_button_set_cb(hal_button_cb_t cb);            // Ereignisse: kurz, lang (ab 2 s)

int      hal_kv_read(uint16_t key, void *buf, uint16_t len);
int      hal_kv_write(uint16_t key, const void *buf, uint16_t len);

void     hal_may_sleep(bool allowed);                      // Anwendung meldet "darf schlafen"
hal_wake_reason_t hal_wake_reason(void);                   // Reset, Bewegung, Taster, USB
```

- Abweichung vom Wunsch `imu_read(buf, max)`: Die HAL übergibt jeden FIFO-Block per Callback (Task-Kontext, nicht Interrupt). Grund: Der Zeitstempel bleibt eindeutig einem Sample zugeordnet, und es gibt nur einen Puffer (den Ringpuffer der Anwendung). Der Callback kopiert und kehrt sofort zurück.
- Die HAL belegt: internen I2C-Bus der IMU, P0.11, P1.08, P0.13, P0.14, P0.31, P0.17, die drei LED-Pins und D1 (Taster). Alle anderen Pins sind frei, D6/D7 (UART) bleiben für Debug.

### H6. Akku- und Statuswerte
- `hal_batt_mv()`: Messung über P0.31 (AIN7) mit Spannungsteiler, P0.14 dauerhaft LOW. [B]
- Eckwerte für die Prozentrechnung: 4,20 V = voll (Ladeschlussspannung) [B], 3,0 V = Abschaltung durch die Schutzschaltung [B, Händlerangabe]. Als "leer" in der App schlage ich 3,50 V vor [A], weil der 3,3-V-Regler darunter voraussichtlich nicht mehr sauber regelt. Echte Entladekurve folgt in M3.
- Während des Ladens ist die Spannung nicht aussagekräftig, dann `hal_batt_charging()` anzeigen.
- Empfohlenes Abfrageintervall 30 bis 60 s. [A]

### H7. Pinbelegung (Auszug)

| Funktion | Pin | Beleg |
|---|---|---|
| IMU I2C SDA / SCL | P0.07 / P0.27, Adresse 0x6A | [B] Forum und Zephyr-DTS, am Board zu prüfen |
| IMU INT1 | P0.11 | [B] Seeed-Wiki |
| IMU Speisung | P1.08 (HIGH = ein) | [B] Seeed-Wiki |
| Akku-Messung ein | P0.14 (LOW = ein, nie HIGH) | [B] |
| Akku-ADC | P0.31 / AIN7 | [B] |
| Ladestrom | P0.13 (hochohmig = 50 mA, LOW = 100 mA), Arduino-Pin 22 | [B] |
| Ladeanzeige | P0.17 (LOW = lädt) | [B] |
| LED rot / grün / blau | P0.26 / P0.30 / P0.06 | [B] |
| Taster | D1 = P0.03 gegen GND, interner Pull-up | [A] |

### H8. Antworten auf die Übergabe SW -> HW vom 28.11.2026

| Nr. | Thema | Antwort |
|---|---|---|
| 1 | 208 / 416 Hz | Bestätigt, beide Raten stehen im Datenblatt. [B] |
| 2 | FIFO statt Timer, Verlustzähler | Ja, siehe H4 und `hal_imu_dropped()`. |
| 3 | Zeitstempel, Taktgenauigkeit | µs pro Block für das letzte Sample. Taktquelle (Quarz oder RC) am Board noch nicht geprüft. [O] |
| 4 | ±16 g, ±2000 °/s | Einverstanden. Rauschwerte in H2. [B] |
| 5 | Skalierung | Tabelle in H2. [B] Dein Wert 70 mdps/LSB stimmt. |
| 6 | 6 x int16, unkalibriert, ungefiltert | Ja. Einzige Bearbeitung: Achsen vertauschen/Vorzeichen (H3), verlustfrei. Bitte bestätigen. |
| 7 | Filter im Sensor | Noch nicht dokumentiert. [O] Kommt mit Registerwerten und Bandbreiten in `docs/01_hardware/firmware-hal.md`. |
| 8 | Achsen | H3. X längs zur Stange, Z nach oben bei Montage oben auf der Stange. |
| 9 | Starre Kopplung | Übernommen: Auflage am Gehäuse hart (PETG), Board starr verschraubt oder geklemmt. TPU nur als äusserer Stossschutz, nicht im Kraftfluss zwischen Stange und IMU. Klopftest kommt in den Testplan. |
| 10 | 64 kB Ringpuffer, QSPI-Flash | 64 kB von 256 kB RAM erscheinen machbar, freier Speicher wird in M1 gemessen. [A] QSPI-Flash ist nicht von der HAL belegt und wird standardmässig in den Tiefschlaf versetzt. [A] |
| 11 | API | H5. Abweichung: Block-Callback statt `imu_read`. |
| 12 | Akku in mV | Ja, Eckwerte in H6. |
| 13 | Bestätigung für DFU | Taster an D1 und `hal_usb_present()` stehen zur Verfügung. |
| 14 | Framework, IMU im Bluefruit-Paket | Einverstanden mit Arduino + "Seeed nRF52 Boards". Im Seeed-Forum läuft die Seeed-LSM6DS3-Bibliothek zusammen mit `bluefruit.h`. [B] Den FIFO-Betrieb schreibe ich als eigenen Registertreiber über I2C, unabhängig von der Bibliothek. Endgültig bestätigt erst beim Bring-up. [A] |
| 15 | BLE-Parameter | Übernommen für das Strombudget (Intervall 15 bis 30 ms, 11 bis 30 Notifications/s). |
| 16 | SWD-Pads | Gehäuse v1 lässt die Pads auf der Board-Unterseite zugänglich. Kein Kauf eines Programmers ohne Juan. |

## Teil BLE-Protokoll (pflegt Software-Agent)
Services, UUIDs, Paketformate, Kommandos, Versionierung.

Stand 30.11.2026, Protokoll v0.2, Entwurf, noch keine Implementierung. Details, Begründungen und Quellen: `docs/02_software/ble-protokoll.md`, Änderungen gegenüber v0.1 dort in Kap. 12. Bei Widerspruch gilt das Detaildokument.

### Bestätigung des Hardware-Teils v0.1 durch die Software (30.11.2026)
- Achsdrehung in der HAL (H3, nur Vertauschen und Vorzeichen): einverstanden, fest pro `hw_rev`. Offen: -32768 soll bei Vorzeichenumkehr zu +32767 werden.
- Block-Callback mit Zeit des letzten Samples (H4, H5): einverstanden.
- Akku leer bei 3,50 V (H6): einverstanden als Annahme, die App zeigt den Akkustand als geschätzt.
- Der Satz in H4 "Die Zeit des ersten Samples für das Raw-Paket rechnet die Anwendungsschicht daraus" gilt ab v0.2 nicht mehr: Das Raw-Paket trägt die Zeit des Blockendes unverändert (Feld `t_off`).

### Grundsätze
- Sensor = GATT-Server, App = Client. Little Endian. Reservierte Felder = 0.
- Rohdaten unkalibriert und ungefiltert in Sensor-LSB, in Gehäuse-Achsen (H3). Skalierung im Info-Paket.
- Zeitachse = Sample-Zähler ab Satzstart, dazu pro Paket ein Wertepaar (Index, MCU-Zeit).

### Services und Charakteristiken
Basis-UUID `12f8xxxx-742b-44aa-a26b-55083f6dbac5`

| Element | xxxx | Eigenschaften | Inhalt |
|---|---|---|---|
| VBT Service | 0001 | | im Advertising |
| Info | 0002 | Read | 30 Byte: proto_major u8, proto_minor u8, fw_major u8, fw_minor u8, fw_patch u8, hw_rev u8, odr_hz u16, acc_g_per_lsb f32, gyro_dps_per_lsb f32, caps u32, device_id u32, buf_samples u16, att_mtu u16, boot_count u16 |
| Control | 0003 | Write, Notify | Anfrage `[opcode u8][seq u8][Daten]`, Antwort `[opcode u8][seq u8][status u8][Daten]`, Ereignis vom Sensor `[opcode ab 0x80][0][0][Daten]` |
| Status | 0004 | Read, Notify | 16 Byte: state u8, flags u8, set_id u16, idx_head u32, idx_tail u32, batt_mv u16, temp_c i8, error u8 |
| Raw | 0005 | Notify | Kopf 16 Byte + n x 12 Byte |
| Rep | 0006 | Notify | reserviert für M4 |

Dazu Battery Service 0x180F (Akkustand in Prozent, linear 3,50 bis 4,20 V, geschätzt) und optional Device Information 0x180A. OTA-Service erst mit Zephyr/MCUboot.

### Raw-Paket
| Offset | Typ | Feld |
|---|---|---|
| 0 | u8 | type = 0x01 |
| 1 | u8 | flags: Bit 0 REPLAY, 1 GAP, 2 LAST, 3 SAT (Anschlag im Paket) |
| 2 | u16 | set_id |
| 4 | u32 | sample_index des ersten Samples (0 bei Satzstart) |
| 8 | u32 | t_us des Samples `sample_index + t_off` (µs seit Boot, untere 32 Bit, Überlauf erlaubt) |
| 12 | u8 | t_off, 0xFF = Paket ohne Zeit |
| 13 | u8 | n, Anzahl Samples |
| 14 | u16 | reserviert |
| 16 | n x 6 x i16 | ax, ay, az, gx, gy, gz |

n ergibt sich aus der MTU: 19 Samples bei MTU 247, 13 bei MTU 185.

### Kommandos (Control)
0x01 PING, 0x02 SET_TIME, 0x10 START_SET (set_id u16, last_dag u16, exercise_id u8, reserviert u8), 0x11 STOP_SET, 0x12 END_SESSION, 0x20 STREAM_START (ab_index u32), 0x21 STREAM_STOP, 0x22 IMU_CONFIG (odr_hz u16, acc_range_g u8, reserviert u8, gyro_range_dps u16), 0x40 IDENTIFY, 0x51 REBOOT. Reserviert: 0x13, 0x30, 0x31, 0x50, 0x60.

Ereignis: 0x80 EVT_BUTTON (art u8: 1 = kurz, 2 = lang ab 2 s).

Status-Codes: 0 OK, 1 unbekannt, 2 Parameter, 3 Zustand, 4 beschäftigt, 5 nicht unterstützt, 6 MTU zu klein, 7 Hardware.

### Zustände
IDLE (0, IMU aus), SET (1, IMU läuft), PAUSE (2, IMU läuft weiter, Samples werden verworfen). Ein Satz läuft bei Verbindungsverlust weiter, Daten gehen in den Ringpuffer und werden nach STREAM_START ab Index nachgeliefert.

### Was die Anwendungsschicht mit der HAL macht (ab v0.2)
- `sample_index = seq - seq0`, `seq0` = HAL-Zähler beim ersten Sample des Satzes.
- Nach `hal_imu_start()` werden die Samples der Einschwingzeit verworfen. Dauer vom Hardware-Agenten, noch offen, Platzhalter 200 ms. [A]
- Ringpuffer: 12 Byte pro Sample plus ein Zeitanker (8 Byte) höchstens alle 8 Samples. 64 kB reichen für 24 s bei 208 Hz.
- `boot_count` wird bei jedem Start über `hal_kv` gelesen, erhöht und geschrieben.
- `hal_may_sleep(true)` bis HW-M3 nur in IDLE ohne Verbindung.
- Tastendrücke (kurz, lang) gehen als Ereignis an die App. Lang bestätigt später zusätzlich den DFU-Modus.
- Die 6-Lagen-Kalibrierung rechnet die App, nicht die Firmware.

### Versionierung
proto_major = inkompatibel, proto_minor = kompatible Erweiterung. Empfänger ignorieren unbekannte Pakettypen, Flag-Bits und zusätzliche Bytes am Ende. 0.x ist Entwurf und darf sich inkompatibel ändern, v1.0 wird nach M1 eingefroren.

### Was der Software-Teil von der Hardware-Schicht braucht
Siehe Einträge vom 28.11.2026 und 30.11.2026 in `docs/shared/uebergaben.md`.
