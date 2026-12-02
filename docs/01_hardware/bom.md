# BOM und Bestellliste

Stand 02.12.2026, Hardware-Agent. Status: Board und Vergleichs-IMUs sind geliefert (02.12.2026), Akkus und Magnete noch nicht gemeldet (Stand der Bestellungen in Kap. 3). Offen: Taster, Qwiic-Kabel, Schalter.

Legende: [B] = belegt mit Quelle, [A] = Annahme oder Schätzung, [O] = offen, nicht verifiziert.

Lagerangaben sind Momentaufnahmen aus Suchtreffern und können veraltet sein. Vor dem Bestellen auf der Produktseite prüfen.

## 1. Entscheide in Kürze (Vorschlag)

| Thema | Vorschlag | Status |
|---|---|---|
| Board | Seeed XIAO nRF52840 Sense, 2 Stück (1 Einbau, 1 Entwicklung/Reserve) | geliefert 02.12.2026 |
| IMU | Onboard LSM6DS3TR-C für v1 | fix für v1 |
| Vergleichs-IMUs | LSM6DSV320X und ISM330DHCX, je 1 Stück, parallel aufzeichnen in M2 | freigegeben am 29.11.2026, geliefert 02.12.2026 |
| Akku | LiPo 3,7 V 250 mAh mit Schutzschaltung (Akyga LP502030, 5 x 20 x 30 mm) | bestellt (3 Stück) |
| Ladestrom | 50 mA (P0.13 hochohmig lassen) = Standardladung 0,2C der Zelle | Freigabe offen |
| Hauptschalter | Schiebeschalter in der Akku-Plusleitung, bis Sleep-Strom in M3 gemessen ist | Freigabe offen |
| Taster | 1 Taster an D1 (P0.03) gegen GND | Abstimmung SW offen |
| Magnete | RS PRO Neodym-Scheibe Ø 8 x 4 mm (Entscheid Juan, 30.11.2026). Gehäuse v0.6 ist darauf ausgelegt | bestellt |
| Eigenes PCB | Nein | fix (Arbeitsregel) |

## 2. BOM Prototyp v1

Preise inkl. MwSt., ohne Versand, Stand 28.11.2026, wo nicht anders vermerkt.

| # | Teil | Menge | Bezugsquelle | Preis/Stk CHF | Summe CHF | Beleg |
|---|---|---|---|---|---|---|
| 1 | Seeed Studio XIAO nRF52840 Sense (Hersteller-SKU 102010469) | 2 | Bastelgarage, Art. 422541 | 18.90 | 37.80 | [B] |
| 1a | Alternative zu 1 | (2) | Chipdepot | 17.50 | (35.00) | [B] |
| 2 | LiPo Akyga LP502030, 3,7 V 250 mAh, PCM, 5 x 20 x 30 mm, Kabel 150 mm | 2 | Galaxus, Art. 55702793 | 8.60 | 17.20 | [B] Preis, [O] PCM bei dieser Variante |
| 3 | RS PRO Neodym-Magnet, Scheibe Ø 8 x 4 mm, 10 Stück, Haftkraft 1,49 kg. Bedarf laut Gehäuse v0.6: 10 Stück (3 Gehäuse, 3 Adapter oben, 4 Adapter in den Schrägen), keine Reserve | 1 Pack | Galaxus (Versand RS Components), Art. 17536602 | 2.99 | 29.88 | [B] |
| 4 | entfällt (vorher S-12-03-N und S-10-03-N von supermagnete.ch). Zusätzlich vorhanden: Folia Mini-Magnete, 20 Stück, Masse unbekannt | | | | | |
| 5 | Schiebeschalter 1-polig, Typ SS-12D00-G3 (Hebel 3 mm) | 2 | keine Schweizer Quelle gefunden, nur eBay und Amazon. DigiKey nicht geprüft | unter 1.00 | ca. 2.00 | [O] |
| 6 | Kurzhubtaster 6 x 6 mm, Bauhöhe 4,3 mm, Durchsteckmontage (Gehäuse v0.3) | 2 bis 5 | BerryBase, Art. KHT66PV43 (in der Schweizer Kategorie gelistet). Alternativ RS (Schurter 1301.9306) oder DigiKey | DE: EUR 0.08, CHF-Preis nicht gesehen | unter 1.00 | [B] Artikel und Masse, [O] CHF-Preis |
| 7 | Kleinteile: Silikonlitze AWG 28, Schrumpfschlauch, Kaptonband, Schaumklebeband, Kleber für Magnete, 2 Schrauben M2 x 6, Klettband 20 mm | 1 Satz | vorhanden? | | ca. 10.00 | [A] |
| 8 | TPU-Filament für Dämpfung (z. B. Bambu TPU 95A HF, 1 kg), erst für M2 nötig | 1 | Galaxus, Art. 47122196 | 34.50 | 34.50 | [B] |
| 9 | Optional Messgerät: Nordic Power Profiler Kit II (nRF-PPK2), für M3 | 1 | RS 211-9949 / Distrelec 304-11-820 | ca. 100 bis 120 | | [B] EUR 99.89 exkl. MwSt. bei RS DE, [O] CHF |

Hinweise zur Tabelle:
- Pos. 1: Auf Galaxus ist nur ein Artikel "XIAO nRF52840" (Art. 25165350, CHF 29.90) gelistet. Die SKU deutet auf die Sense-Variante, die Beschreibung nennt aber weder IMU noch Mikrofon. Deshalb nicht empfohlen. [O]
- Pos. 2: Akyga führt unter LP502030 mehrere Varianten. Die Variante mit JST 2.54 und 150 mm Kabel (AKY0106) hat laut Akyga PCM. Ob der Galaxus-Artikel genau diese ist, steht nicht explizit. Bei Lieferung prüfen (Schutzplatine am Zellkopf). [O]
- Pos. 2: Der Stecker wird abgeschnitten und an die BAT-Pads des XIAO gelötet. Löten am Akku ist irreversibel, deshalb vorher Freigabe Juan.
- Pos. 8: Der X2D druckt TPU nur über die Hauptdüse, nicht über das AMS 2 Pro (Notebookcheck-Test). [B]

## 2b. Vergleichs-IMUs für M2 (freigegeben)

Zweck: In M2 an derselben Stange parallel zur Onboard-IMU aufzeichnen und mit Messdaten entscheiden, ob sich eine bessere IMU lohnt. Begründung und Kennwerte: `board-bewertung.md` Kap. 4. Nur für den Prüfstand, passt nicht ins Gehäuse v0.3.

| # | Teil | Menge | Bezugsquelle | Preis/Stk CHF | Beleg |
|---|---|---|---|---|---|
| 10 | ST STEVAL-MKI251A, Adapterplatine DIL24 mit LSM6DSV320X (±16 g und ±320 g) | 1 | DigiKey Schweiz, 497-STEVAL-MKI251A-ND | 13.39 ohne MwSt., 14.47 mit | [B] |
| 11 | Adafruit 4502, Breakout ISM330DHCX mit STEMMA QT / Qwiic | 1 | **DigiKey Schweiz, 1528-4502-ND**, geliefert 02.12.2026 | 16.52 | [B] |
| 11b | Adafruit 4554, Breakout ICM-20948 (versehentlich bestellt). Rauscht stärker als die Onboard-IMU, kein Upgrade-Kandidat. Allenfalls vierter Datenpunkt im Vergleich | 1 | DigiKey Schweiz, 1528-4554-ND, geliefert 02.12.2026 | 16.52 | [B] |
| 11a | Wie 11, andere Quelle | (1) | BerryBase Schweiz, ADA4502. **Am 29.11.2026 nicht lieferbar** (Screenshot von Juan). Weitere Adafruit-Händler: Mouser, Pimoroni (nicht geprüft) | 18.10 mit MwSt. | [B] |
| 12 | Kabel STEMMA QT / Qwiic (JST-SH 4-polig) auf Dupont-Enden, ca. 15 cm, z. B. Adafruit 4397 (Buchsen) | 1 bis 2 | DigiKey: 1528-4209-ND (Stecker), Buchsen-Variante 4397. Schweiz: BerryBase führt SparkFun-Adapterkabel Qwiic auf Dupont Male und Female, 150 mm (Lagerbestand auf der Seite prüfen). Galaxus hat nur JST-SH auf JST-SH (HutoPi, CHF 5.15), das hilft am XIAO nicht | [O] | [B] Artikel, [O] Preis und Bestand CH |
| 13 | Für Pos. 10: Dupont-Buchsenkabel direkt auf die Stifte des DIL24-Adapters. Sockel nur, falls der Adapter auf Lochraster soll | 1 Satz | vorhanden? | | [A], Pinbelegung in `verdrahtung.md` Kap. 5 |

Hinweis zu Pos. 12: Das Kabel ist nicht zwingend. Dem Adafruit-Board liegt eine Stiftleiste bei. Wird sie angelötet, steckt das Board direkt im Steckbrett. [B, DigiKey: Header liegen bei, nicht montiert]

Summe Pos. 10 und 11: rund CHF 30 ohne Versand.

Versand [B]: DigiKey liefert in die Schweiz ab CHF 54 Bestellwert kostenlos, darunter kostet der Versand CHF 20.

Empfohlener Bestellweg: **ein Warenkorb bei DigiKey** mit Pos. 10, 11, 12 und nach Möglichkeit Taster (Pos. 6) und Schalter (Pos. 5). Unter CHF 54 kommen CHF 20 Versand dazu. Falls das PPK2 (Pos. 9) gewünscht ist und DigiKey es führt [O], wäre die Schwelle erreicht.

Technische Hinweise:
- Die Onboard-IMU hängt am internen I2C-Bus (`Wire1`, P0.07 / P0.27). Externe Sensoren kommen an den äusseren Bus `Wire` auf D4 (SDA, P0.04) und D5 (SCL, P0.05). Es gibt also keinen Adresskonflikt mit der Onboard-IMU. [B, Seeed-Wiki und Seeed-Forum]
- Das Adafruit-Board hat ab Werk die Adresse 0x6A, mit einer Brücke von DO nach 3,3 V wird es 0x6B. [B] Die Adresse des LSM6DSV320X hängt vom Pin SA0 ab: an GND 0x6A, an 3,3 V 0x6B. [B, ST-Forum zur LSM6DSV-Familie] Festgelegt: LSM6DSV320X auf 0x6B (`verdrahtung.md` Kap. 5).
- Pinbelegung des DIL24-Adapters vom gelieferten Board abgelesen, siehe `verdrahtung.md` Kap. 5. Versorgung 3,3 V vom XIAO.
- Treiber: Für den ISM330DHCX gibt es die Arduino-Bibliothek "Adafruit LSM6DS". [B] Für den LSM6DSV320X ist ein Arduino-Treiber noch nicht gesucht. [O]
- Für den Vergleich müssen alle drei IMUs starr auf demselben Träger sitzen. Ein Prüfstand-Halter (Druckteil) ist noch zu konstruieren.

## 3. Bestellvarianten

| Variante | Inhalt | Kosten ca. CHF (ohne Versand) |
|---|---|---|
| Minimal | 1 Board, 1 Akku, Magnete Ø 12 | 32.40 plus Kleinteile |
| Empfohlen | Pos. 1 bis 7 (2 Boards, 2 Akkus, beide Magnetgrössen) | ca. 78 |
| Vergleichs-IMUs (freigegeben) | Pos. 10 bis 13 | ca. 30 plus Kabel |
| Später | TPU (M2), PPK2 (M3) | 34.50 bzw. ca. 100 bis 120 |

Begründung für 2 Boards: eines bleibt offen auf dem Tisch für Firmware und Messungen, eines wird eingebaut. Ein Lötfehler stoppt das Projekt nicht. Das offene Board trägt in M2 auch die Vergleichs-IMUs.

### Stand der Bestellungen (30.11.2026, nach Belegen von Juan)

| Shop | Bestellt | Betrag |
|---|---|---|
| Bastelgarage | 2x XIAO nRF52840 Sense | CHF 44.70 mit Versand. **Geliefert 02.12.2026** |
| Galaxus | 3x Akku LP502030, RS PRO Magnete Ø 8 x 4 mm (10 Stück), Folia Mini-Magnete (20 Stück) | CHF 63.12 |
| DigiKey | STEVAL-MKI251A (CHF 15.58), Adafruit 4554 (CHF 16.52, falscher Artikel) | **Geliefert 02.12.2026** |
| DigiKey, zweite Bestellung | Adafruit 4502 (CHF 16.52) | **Geliefert 02.12.2026** |
| gpath | 1x Gpath Pin als Referenzgerät | EUR 109 |

Noch nicht bestellt: Taster (Pos. 6), Qwiic-Kabel (Pos. 12), Schalter (Pos. 5), TPU (Pos. 8), PPK2 (Pos. 9).

## 4. IMU-Entscheid

Vorschlag: v1 mit der Onboard-IMU LSM6DS3TR-C. Vergleich mit zwei externen IMUs in M2 (Kap. 2b).

Belegte Daten (ST-Datenblatt DocID030071 Rev 3, Tabellen 3 und 4):
- Messbereiche ±2/4/8/16 g und ±125 bis ±2000 °/s
- Empfindlichkeit 0,488 mg/LSB bei ±16 g, 70 mdps/LSB bei ±2000 °/s
- Abtastraten u. a. 104, 208, 416, 833 Hz. Exakt 200 oder 400 Hz gibt es nicht.
- Rauschdichte Beschleunigung 90 µg/√Hz (±2/4/8 g) bzw. 130 µg/√Hz (±16 g), Gyro 5 mdps/√Hz
- Zero-g-Offset ±40 mg, Drift ±0,5 mg/°C. Gyro-Nullrate ±3 °/s, Drift ±0,05 °/s/°C
- Strom 0,90 mA (Accel + Gyro, High-Performance), 0,45 mA (Normal, 208 Hz), 9 µA (nur Accel, Low-Power 12,5 Hz)
- FIFO bis 4 kByte laut ST, Zeitstempel im FIFO möglich. Plan konservativ mit 4096 Byte, also rund 341 Samples (0,8 s bei 428 Hz). Höchster Füllstand wird in M1 gemessen (`firmware-hal.md` Kap. 4, L5).
- Schockfestigkeit 10'000 g für 0,2 ms

Bewertung:
- Für den Rohdaten-Logger (M1) reicht das. Kein Zusatzteil, keine Lötarbeit, IMU sitzt starr auf dem Board.
- Der grösste Fehler kommt nicht vom Rauschen, sondern vom Offset: 40 mg unkorrigiert ergeben nach 1 s Integration rund 0,39 m/s Fehler. Die 6-Lagen-Kalibrierung und ZUPT sind also Pflicht. [A, eigene Rechnung]
- Vergleich mit BMI270, LSM6DSV16X, ICM-45686, LSM6DSV320X, ISM330DHCX, ICM-42688-P und BMI088: `board-bewertung.md` Kap. 3 und 4.
- Indiz: Die Skalierung des gpath Pin (2048 LSB/g, 16,4 LSB/°/s) passt bei der Beschleunigung zu 0,488 mg/LSB, beim Gyro aber nicht zu ST (70 mdps/LSB = 14,3 LSB/°/s). Das Original nutzt also vermutlich keine ST-IMU dieser Familie. [A]

## 5. Akkugrösse (Schätzung, Messung folgt in M3)

| Grösse | Wert | Beleg |
|---|---|---|
| IMU, Accel + Gyro High-Performance | 0,90 mA | [B] ST-Datenblatt |
| nRF52840 Funk, Spitzenstrom | 4,8 mA TX bei 0 dBm, 4,6 mA RX (neuere Product Briefs: 6,4 / 6,26 mA) | [B] Nordic |
| XIAO Sense aktiv mit BLE, Forenmessung mit PPK2 | 4 bis 8,4 mA | [B] Seeed-Forum, anderer Code als unserer |
| Planwert aktiv (verbunden + Streaming) | 10 mA | [A] konservativ |
| Bedarf für 8 h | 80 mAh | Rechnung |
| Mit 80 % nutzbarer Kapazität | 100 mAh nötig | [A] |
| Gewählt | 250 mAh, ergibt ca. 20 h beim Planwert | Rechnung |

- 150 mAh (LP402025) würden rechnerisch auch reichen (ca. 12 h), kosten bei Galaxus aber mehr (CHF 12.45) und sparen nur 1 mm Dicke und 5 mm Länge.
- Sleep ist unsicher: Seeed nennt unter 5 µA, im Forum wurden am XIAO 2,4 bis 5,4 µA gemessen, an einem Sense-Board in einem Fall aber rund 740 µA. Bei 740 µA wäre ein 250-mAh-Akku nach etwa 14 Tagen leer. Deshalb der Hauptschalter, bis M3 gemessen ist.
- Passform: Im Gehäuse v0.3 liegt der Akku neben dem Board (53 x 30 x 12,2 mm), im CAD geprüft, nicht gedruckt. Siehe `gehaeuse.md`.

## 6. Board-Fallen und Lösung

**P0.13 (Ladestrom)**
- Hochohmig (Default nach Reset) = 50 mA, als Ausgang LOW = 100 mA (Seeed-Wiki). [B]
- Im Core "Seeed nRF52 Boards" (non-mbed) ist P0.13 der Arduino-Pin 22. Der Name `P0_13` kompiliert dort nicht, Pin 13 ist ein anderer Pin. HIGH an Pin 22 ergab im Forum 0 mA. [B, Seeed-Forum]
- Die Beispielsketche im Wiki widersprechen dem Wiki-Text (HIGH statt hochohmig). [B]
- Lösung: Pin nicht anfassen, also 50 mA. Das ist die Standardladung der 250-mAh-Zelle (0,2C, max. 1C laut Händlerangaben zu LP502030). Volle Ladung rund 5 bis 6 h. [A] 100 mA (0,4C) bleibt als spätere Option, dann `pinMode(22, OUTPUT); digitalWrite(22, LOW);`.

**P0.14 (Akku-Messung) und P0.31**
- P0.14 LOW schaltet den Spannungsteiler ein, gemessen wird an P0.31 (AIN7). Bei P0.14 HIGH kann P0.31 über sein Limit von 3,6 V kommen, vor allem beim Laden (Seeed-Wiki). [B]
- Lösung: P0.14 wird als erste Aktion in `hal_init()` als Ausgang LOW gesetzt und danach nie mehr geändert. Kein Abschalten zum Stromsparen. Kosten laut Forum ca. 2,3 µA. [B, Forum]
- Teilerverhältnis: 1 MΩ / 510 kΩ, in der KiCad-Datei von Seeed bestätigt (`gehaeuse.md` Kap. 5). [B] Am Board mit Multimeter nachmessen.

**Weitere Punkte**
- Der Hauptschalter trennt den Akku komplett. In Stellung AUS wird nicht geladen.
- Lade-LED: P0.17 LOW = lädt. [B]

## 7. Geprüfte Open-Source-Vorlagen

| Projekt | Hardware | Brauchbar für uns | Lizenz |
|---|---|---|---|
| FedericoPacheco/gym-imu | XIAO ESP32-C3 + MPU6050 | Gehäuse als OpenSCAD (`enclosure.scad`) als Vorlage für M2. BOM-Datei war in dieser Sitzung nicht abrufbar. [O] | MIT [B] |
| epurola/barbell-tracker | XIAO ESP32-S3 Plus + LSM6DS3 | Referenz für IMU-Einstellung: ±8 g, ±2000 °/s, ODR 833 Hz, Abfrage mit 500 Hz | keine angegeben, also kein Code übernehmen [B] |
| joelmiranda323/Barbell-Velocity-Tracker | XIAO ESP32-S3 + LSM6DSV16X (SparkFun Qwiic) | wenig: keine Angaben zu Rate, Gehäuse, Montage | keine angegeben [B] |

Keines der drei nutzt den nRF52840. Die Hardware-Schicht für das XIAO Sense entsteht also neu.

## 8. Sicherheit und Recht (Kurzfassung)

- Nur LiPo mit Schutzschaltung (PCM). Nicht unbeaufsichtigt laden, nicht quetschen, im Gehäuse gegen Stösse polstern.
- Magnete nicht direkt auf die Zelle kleben, mechanisch getrennt halten. [A]
- Funk: Betrieb mit fertigem Modul für den Eigengebrauch. Ob das XIAO nRF52840 Sense selbst CE/FCC-zertifiziert ist, wurde noch nicht geprüft. [O] Bei Weitergabe oder Verkauf FAV-Konformität (BAKOM) nötig.

## 9. Offene Punkte

1. Freigabe der übrigen Bestellung durch Juan (Variante, Stückzahl, PPK2).
2. PCM beim Galaxus-Akku bestätigen.
3. Schalter SS-12D00-G3: Bezugsquelle. Taster und Kabel: konkrete DigiKey-Artikel, falls alles in einen Warenkorb soll.
4. Erledigt über die KiCad-Datei: 32-kHz-Quarz und Spule bestückt, Teilerverhältnis. Offen: Achszuordnung der IMU.
5. Haftung der Magnete an runder Stange und an Edelstahl: nur durch Test klärbar (Testplan M2).
6. Vergleichs-IMUs: Arduino-Treiber LSM6DSV320X, Pull-ups am DIL24-Adapter, Prüfstand-Halter.

## Quellen

- Seeed-Wiki XIAO nRF52840: https://wiki.seeedstudio.com/XIAO_BLE/
- Seeed-Wiki Akku-Hinweis: https://wiki.seeedstudio.com/battery_charging_considerations/
- Seeed-Forum Ladestrom Pin 22: https://forum.seeedstudio.com/t/xiao-sense-nrf52840-a-guide-on-how-to-set-battery-charging-current-0ma-vs-50ma-vs-100ma-non-mbed/276351
- Seeed-Forum Spannungsteiler und Sleep-Strom: https://forum.seeedstudio.com/t/xiao-nrf52840-battery-voltage-reading-circuit-increases-sleep-current/273177 und https://forum.seeedstudio.com/t/sleep-current-of-xiao-nrf52840-deep-sleep-vs-light-sleep/271841
- Seeed-Forum interner und externer I2C-Bus: https://forum.seeedstudio.com/t/how-to-run-imu-in-spi-mode/267414
- ST-Datenblatt LSM6DS3TR-C: https://www.st.com/resource/en/datasheet/lsm6ds3tr-c.pdf
- Nordic nRF52840 Key Features: https://docs.nordicsemi.com/r/bundle/ps_nrf52840/page/keyfeatures_html5.html
- Nordic Product Brief v3.0: https://www.mouser.com/datasheet/3/926/1/nrf52840-soc-v3.0.pdf
- Bastelgarage XIAO Sense: https://www.bastelgarage.ch/seeed-studio-xiao-nrf52840-sense
- Chipdepot XIAO Sense: https://chipdepot.ch/shop/seeed-studio-xiao-nrf52840-sense/
- Galaxus Akku LP502030: https://www.galaxus.ch/de/s1/product/akyga-lp502030-akkupack-x-spezial-akku-lipo-37-v-250-mah-1-stk-geraetespezifisch-250-mah-batterien-a-55702793
- Akyga AKY0106: https://www.akyga.com/products/894-lithium-polymer-battery-3-7v-250mah-pcm-connector-socket-2-54-jst-2-pins-l-150mm.html
- Ladeströme LP502030 (Händlerangabe): https://www.electrokit.com/en/product.php/25789
- supermagnete S-12-03-N: https://www.supermagnete.ch/eng/disc-magnets-neodymium/disc-magnet-diameter-12mm-height-3mm-neodymium-n45-nickel-plated_S-12-03-N
- supermagnete S-10-03-N: https://www.supermagnete.ch/scheibenmagnete-neodym/scheibenmagnet-10mm-3mm_S-10-03-N
- Galaxus TPU 95A HF: https://www.galaxus.ch/de/s1/product/bambu-lab-tpu-95a-hf-tpu-1000-g-175-mm-filament-47122196
- X2D und TPU: https://www.notebookcheck.net/Bambu-Lab-X2D-Combo-review-Dual-nozzle-3D-printer-tested.1311491.0.html
- PPK2 bei RS: https://de.rs-online.com/web/p/leistung-entwicklungstools-motor-und-robotics/2119949
- DigiKey Schweiz STEVAL-MKI251A: https://www.digikey.ch/en/products/detail/stmicroelectronics/STEVAL-MKI251A/26419489
- DigiKey Adafruit 4502: https://www.digikey.com/en/products/detail/adafruit-industries-llc/4502/11569134 (CHF-Preis aus einer Produktliste auf digikey.ch)
- DigiKey Schweiz Versand: Hinweis auf digikey.ch, z. B. https://www.digikey.ch/de/maker/profiles/f5af09fdd69f4265bf8e81103a55b502
- BerryBase Schweiz Adafruit 4502: https://www.berrybase.ch/adafruit-ism330dhcx-6-dof-imu-beschleunigunsmesser-und-gyroskop
- BerryBase Taster KHT66PV43: https://www.berrybase.de/bauelemente/schalter-taster/mikroschalter-taster/kurzhubtaster-vertikale-printmontage-6x6mm-h-4-3mm?c=86 und Schweizer Kategorie https://www.berrybase.ch/bauelemente/schalter-taster/mikroschalter-taster/
- BerryBase Schweiz Qwiic-Kabel: https://www.berrybase.ch/sensoren-module/adafruit-stemma-qt-sparkfun-qwiic/kabel/
- Adafruit 4397 (Qwiic-Kabel mit Buchsen): https://www.adafruit.com/product/4397
- Adafruit-Anleitung ISM330DHCX (Adresse, Bibliothek): https://learn.adafruit.com/lsm6dsox-and-ism330dhc-6-dof-imu?view=all
- gym-imu: https://github.com/FedericoPacheco/gym-imu
- barbell-tracker: https://github.com/epurola/barbell-tracker
- Barbell-Velocity-Tracker: https://github.com/joelmiranda323/Barbell-Velocity-Tracker
