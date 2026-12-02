# Abstimmung Hardware <-> Software

Stand 28.11.2026, nach M0 beider Agenten. Erstellt von der Koordination (Claude im Auftrag von Juan). Diese Datei schreibt nur die Koordination, beide Agenten lesen sie.

Kennzeichnung: [B] belegt (Agenten-Dokument oder Quelle), [A] Annahme, [O] offen, [R] gerechnet.

## 1. Stand in Kürze

- **Hardware ist auf Software abgestimmt.** Der HW-Agent hat die SW-Dokumente gelesen und alle 16 Punkte der Übergabe im Hardware-Teil von `schnittstellen.md` beantwortet (H1 bis H8).
- **Software ist noch nicht auf Hardware abgestimmt.** Der SW-Agent hat seine Dokumente geschrieben, bevor es `docs/01_hardware/` und den Hardware-Teil gab. Der nächste Schritt liegt also beim SW-Agenten.
- Kein harter Widerspruch. Es gibt 3 Rückfragen von HW an SW (Kap. 3) und 8 Lücken zwischen HAL und Protokoll, die noch keiner der beiden bemerkt hat (Kap. 4).

## 2. Einig, keine Aktion nötig

| Thema | Stand |
|---|---|
| Firmware-Plattform M1 | Arduino, Paket "Seeed nRF52 Boards" (non-mbed, Bluefruit). Von beiden unabhängig vorgeschlagen. FIFO-Betrieb über eigenen I2C-Registertreiber, endgültig bestätigt erst im Bring-up. Zusätzlicher Beleg: IMU-Grundbetrieb im non-mbed Core mit Seeed Arduino LSM6DS3 2.0.4 und Core 1.1.10 [Q1]. Ein FIFO-Beispiel im Forum lief dagegen auf mbed [Q2], der eigene Treiber ist also der richtige Weg. |
| Abtastrate | 208 Hz Standard, 416 Hz wählbar [B] |
| Messbereich | Start ±16 g und ±2000 °/s, Überprüfung nach den ersten Aufnahmen. HW weist darauf hin, dass ±1000 °/s besser wäre, falls die Drehraten klein bleiben. |
| Skalierung | 0,000488 g/LSB und 0,070 dps/LSB, Tabelle aller Bereiche in H2 [B]. Die SW-Annahme (70 mdps) ist bestätigt. |
| Rohdaten | 6 x int16, keine Filterung und keine Kalibrierung in der MCU |
| Rechenort | Rohdaten-Streaming M1 bis M3. HW rechnet mit 10 mA aktiv, 250 mAh ergeben ca. 20 h [A/R]. Passt zum Ziel 8 h, Messung in HW-M3. |
| Status-Werte | `hal_batt_mv`, `hal_batt_charging` (P0.17), `hal_usb_present`, `hal_temp_c` mit 127 = nicht verfügbar. Deckt die Felder und Flags des Status-Pakets. |
| Anschlag und Verlust | Block-Flags Bit 0 (Verlust) und Bit 1 (Anschlag) plus `hal_imu_dropped()` decken GAP und "IMU war am Anschlag". |
| DFU-Bestätigung | Taster an D1 und USB-Erkennung vorhanden |
| Mechanik | IMU starr, TPU nur als äusserer Stossschutz, Klopftest im Testplan |
| Ringpuffer | 64 kB von 256 kB RAM erscheinen machbar, Messung in M1 [A] |

## 3. Drei Rückfragen HW -> SW, Empfehlung der Koordination

Die Bestätigung gibt der SW-Agent. Aus Sicht der Koordination spricht nichts dagegen:

- **(a) Achsdrehung in der HAL** (nur Vertauschen und Vorzeichen): vereinbar mit "unverändert", weil verlustfrei. Bedingung: Die Zuordnung ist pro `hw_rev` fest und dokumentiert, damit Aufnahmen und Kalibrierungen vergleichbar bleiben. Im Protokoll den Begriff "unverändert" entsprechend präzisieren.
- **(b) Block-Callback statt `imu_read`:** passt zum Ringpuffer-Konzept. Hängt aber mit Lücke L1 zusammen.
- **(c) Akku "leer" bei 3,50 V:** als Annahme bis zur Entladekurve in M3 in Ordnung. Prozentwert in der App bis dahin als geschätzt kennzeichnen.

## 4. Lücken zwischen HAL (H4, H5) und BLE-Protokoll v0.1

| Nr | Lücke | Vorschlag | Wer |
|---|---|---|---|
| L1 | **Zeitstempel.** Das Raw-Paket trägt `t_us` des ersten Samples (u32). Die HAL liefert `t_us` des letzten Samples pro Block (u64). Pakete (bis 19 Samples) und Blöcke (4 bzw. 8 Samples) decken sich nicht. Zudem rechnet der Ringpuffer mit 12 Byte pro Sample, also ohne Zeitstempel. Für die Nachlieferung (REPLAY) braucht es sie aber. | Variante 1: Zeitanker pro Block im Puffer, kostet 8 Byte je Block, bei 4 Samples pro Block rund 17 % mehr Speicher [R]. Variante 2: Pakete enden an Blockgrenzen und tragen `t_us` des letzten Samples (Protokolländerung, v0.1 ist noch änderbar). | SW entscheidet, HW gegenlesen |
| L2 | **device_id.** Das Info-Paket braucht die Chip-ID, die HAL-API hat dafür keine Funktion. | `hal_device_id()` ergänzen | HW |
| L3 | **REBOOT (M1) und ENTER_DFU (M5).** Keine HAL-Funktion für Neustart und Einstieg in den Bootloader. | `hal_reboot()`, später Bootloader-Einstieg | HW |
| L4 | **Zähler und Satzgrenzen.** `seq` zählt ab `hal_imu_start()`, `sample_index` ab Satzstart. Offen ist, ob die IMU pro Satz neu gestartet wird oder in PAUSE weiterläuft, und wer nach dem Start die ersten Samples verwirft (Einschwingen von Gyro und Filter, Dauer nicht nachgeschlagen [A]). | Im Zustandsautomaten festlegen | SW, HW liefert Einschwingzeit |
| L5 | **FIFO-Tiefe.** `bom.md` und H4 nennen "4 kByte" und "4096 Werte à 16 Bit". Das passt nicht zusammen, 4096 Werte à 16 Bit wären 8 kByte. Nach meinem Wissen (nicht nachgeschlagen) sind es beim LSM6DS3TR-C 4 kByte, also 2048 Werte. Dann wäre die Reserve 341 Samples = 1,6 s bei 208 Hz und 0,8 s bei 416 Hz statt 682 Samples [R]. Unkritisch für den Betrieb, aber der Wert ist als belegt markiert. | Am Datenblatt klären | HW |
| L6 | **Hauptschalter.** Er trennt den Akku komplett. Kaltstart ist der Normalfall: `t_us` beginnt neu, SET_TIME bei jeder Verbindung, Puffer und Satz-Zustand sind nach Aus/Ein weg, in Stellung AUS wird nicht geladen. Der Sleep-Strom ist unsicher (Forenwerte 2,4 µA bis rund 740 µA), IDLE mit Wake-on-Motion ist erst nach HW-M3 verlässlich. | Im Protokoll und in der App berücksichtigen | SW |
| L7 | **Akku unter dem Board und SWD-Pads.** Die SWD-Pads liegen auf der Board-Unterseite, dort soll auch der Akku sitzen. HW sagt zu, dass die Pads zugänglich bleiben. | Im CAD (M2) prüfen | HW |
| L8 | **Taster.** Ereignisse "kurz" und "lang (ab 2 s)" sind vorgesehen, die Funktion ausser der DFU-Bestätigung ist offen (z. B. Satz starten und stoppen ohne Handy). | Vorschlag machen | SW |

## 5. Offen bei Juan

1. **Bestellung freigeben.** Kritischer Pfad, M1 ist für beide blockiert. Variante minimal ca. CHF 32, empfohlen ca. CHF 78 (`bom.md` Kap. 3). Dazu: PPK2 ja oder nein (erst für M3), welche Kleinteile und welches Werkzeug sind vorhanden.
2. Test-Handy: Android oder iPhone? Bestimmt die Hauptplattform für Web Bluetooth.
3. Git-Repo anlegen und anbinden. Bis dahin liegt Code nur als Text in den Dokumenten.

## 6. Nächste Schritte

**Software-Agent (als nächster dran)**
1. Hardware-Teil von `schnittstellen.md` und `docs/01_hardware/bom.md` lesen.
2. Rückfragen (a), (b), (c) beantworten und die HW-Übergaben auf erledigt setzen.
3. L1, L4, L6, L8 im Protokoll lösen, Änderungen in `entscheidungen.md` eintragen.
4. Im Protokoll die Vermerke "aus dem Gedächtnis" zur Skalierung entfernen.

**Hardware-Agent**
1. L2, L3, L5 erledigen, L7 im Gehäuse-Entwurf berücksichtigen.
2. Wie geplant `firmware-hal.md` (inklusive Filtereinstellung, Punkt 7), `verdrahtung.md`, `strombudget.md`.
3. Noch offen aus der Übergabe: Taktquelle (Punkt 3), freier RAM (Punkt 10), beides erst am Board.

## Quellen
- [Q1] Seeed-Forum, IMU mit non-mbed Core (Library 2.0.4, Core 1.1.10): https://forum.seeedstudio.com/t/imu-rate-is-too-low/284545
- [Q2] Seeed-Forum, FIFO auf dem XIAO BLE Sense: https://forum.seeedstudio.com/t/implementing-fifo-using-xiao-ble-sense/268952
- Alle übrigen Angaben stammen aus `docs/shared/schnittstellen.md`, `docs/shared/uebergaben.md`, `docs/01_hardware/bom.md`, `docs/01_hardware/status.md`, `docs/02_software/ble-protokoll.md` und `docs/02_software/architektur.md`.
