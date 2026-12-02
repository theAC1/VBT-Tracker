# Board-Bewertung: Reicht das XIAO nRF52840 Sense?

Stand 30.11.2026, Hardware-Agent. Anlass: Fragen von Juan. Status: Einschätzung auf Datenblatt- und Herstellerangaben, nichts gemessen.

Legende: [B] belegt mit Quelle, [A] Annahme oder eigene Einschätzung, [O] offen.

## 1. Kurzantwort

Ja, für den Prototyp reicht es, und ein Wechsel auf ein anderes fertiges Board bringt für die Messung nichts. Begründung in drei Sätzen:

1. Die naheliegenden Alternativen im gleichen Format (XIAO nRF54L15 Sense, XIAO MG24 Sense) haben **dieselbe IMU** LSM6DS3TR-C. [B] Die Messqualität wäre also identisch.
2. Der Fehler eines IMU-Trackers kommt vor allem aus Offset, Lagefehler und Algorithmus, nicht aus dem Rauschen der IMU. [A, Rechnung in `schnittstellen.md` H2 und `bom.md` Kap. 4]
3. Ein Wechsel würde die bereits abgestimmte Firmware-Plattform (Arduino mit Bluefruit) kippen. [B für nRF54L15: kein Arduino]

Der Entscheidpunkt ist nach M2. Dafür werden zwei externe IMUs parallel zur Onboard-IMU aufgezeichnet (Kap. 4, von Juan am 29.11.2026 freigegeben).

## 2. Alternativen im Vergleich

| Board | IMU | Firmware | Format | Preis | Bewertung |
|---|---|---|---|---|---|
| **XIAO nRF52840 Sense** (gewählt) | LSM6DS3TR-C | Arduino (Bluefruit), Zephyr, CircuitPython | 21 x 17,8 mm | CHF 18.90 (Bastelgarage) | Passt. Grosse Nutzerbasis, Fallen sind bekannt |
| XIAO nRF54L15 Sense | LSM6DS3TR-C | nRF Connect SDK, Zephyr, PlatformIO. **Kein Arduino** | 21 x 17,8 mm | USD 15.99 beim Hersteller, auf Galaxus nicht gefunden | Sparsamerer Chip (Hersteller nennt 600 nA im System-OFF), Bluetooth 6. Gleiche IMU. Kandidat für später, wenn die Firmware ohnehin auf Zephyr wechselt |
| XIAO MG24 Sense | LSM6DS3TR-C | Arduino (Silicon-Labs-Core), anderer BLE-Stack | 21 x 17,8 mm | USD 10.90 beim Hersteller, auf Galaxus nicht gefunden | Günstiger, gleiche IMU, aber neuer BLE-Stack und kleinere Nutzerbasis. Kein Vorteil für uns |
| XIAO nRF52840 Sense Plus | LSM6DS3TR-C | wie gewählt | 21 x 17,8 mm | nicht geprüft | Elektrisch gleich, 9 zusätzliche Pads. Brauchen wir nicht |
| Arduino Nano 33 BLE Rev2 | BMI270 plus Magnetometer | Arduino (mbed) | deutlich grösser [A] | CHF 39.90 (Galaxus, 28.11.2026) | Andere IMU, aber doppelter Preis, grösser, kein Akkulader an Bord [A]. Magnetometer ist neben unseren Magneten nutzlos |

Alle drei XIAO-Sense-Varianten haben denselben Umriss. Das Gehäuse bliebe bei einem späteren Wechsel im Grundsatz gleich, die Lage von USB, Pads und Antenne müsste neu geprüft werden. [A]

## 3. Die IMU ist der eigentliche Hebel

| Kennwert | LSM6DS3TR-C (an Bord) | LSM6DSV16X | BMI270 |
|---|---|---|---|
| Rauschdichte Beschleunigung | 90 µg/√Hz (130 bei ±16 g) | 60 µg/√Hz | 160 µg/√Hz |
| Rauschdichte Drehrate | 5 mdps/√Hz | 2,8 mdps/√Hz | 7 bis 8 mdps/√Hz |
| Zero-g-Offset | ±40 mg | nicht nachgeschlagen | ±20 mg |
| Nullrate Gyro | ±3 °/s | nicht nachgeschlagen | ±0,5 °/s |
| Temperaturdrift Offset | ±0,5 mg/°C | nicht nachgeschlagen | ±0,25 mg/K |
| Strom (Accel + Gyro, Hochleistung) | 0,90 mA | 0,65 mA | 0,685 mA |
| FIFO | siehe offener Punkt L5 | 4,5 kByte | 2 kByte |
| Max. Drehrate | ±2000 °/s | ±4000 °/s | ±2000 °/s |

Einordnung [A]:
- Der LSM6DSV16X ist die neuere Generation: rund ein Drittel weniger Rauschen bei Beschleunigung, knapp halb so viel beim Gyro, weniger Strom.
- Der BMI270 rauscht bei der Beschleunigung stärker, hat aber deutlich kleinere Offsets ab Werk. Nach einer 6-Lagen-Kalibrierung schrumpft dieser Vorteil.
- Das Rauschen der Onboard-IMU ergibt nach 1 s Integration grob 1 mm/s Fehler. Ein unkorrigierter Offset von 40 mg ergibt 0,39 m/s. Die Kalibrierung und die Nullgeschwindigkeits-Korrektur bringen also weit mehr als ein IMU-Tausch.
- Literatur: Eine Übersichtsarbeit stuft 7 von 8 untersuchten IMU-Geräten als valide ein, andere Studien finden IMUs schlechter als Seilzugsensoren. Das spricht dafür, dass Algorithmus und Montage entscheiden, nicht nur der Chip.

## 4. IMU-Markt über Galaxus hinaus

Anlass: In Kap. 3 kam nur der Preis von Galaxus, die Auswahl der Chips war zu eng. Hier die breitere Suche. Alle Werte aus Hersteller- oder Händlerangaben, nichts gemessen.

| IMU | Rauschen Accel / Gyro | Messbereich | Besonderes | Als fertiges Board | Bewertung für uns [A] |
|---|---|---|---|---|---|
| **TDK ICM-45686** | 70 µg/√Hz / 3,8 mdps/√Hz | ±32 g, ±4000 °/s | Temperaturdrift ±0,15 mg/°C, 0,42 mA, FIFO 8 kByte | kein gängiges Breakout gefunden [O] | Auf dem Papier das rundeste Paket (Bereich, Drift, Strom). Eher für eine eigene Platine |
| **ST LSM6DSV320X** | 60 µg/√Hz (bis ±16 g), 1000 µg/√Hz (bis ±320 g) / 3,8 mdps/√Hz | ±16 g und getrennt ±320 g, ±4000 °/s | Zwei Beschleunigungssensoren im selben Chip, FIFO 4,5 kByte | Adapter STEVAL-MKI251A (DIL24), CHF 13.39 ohne MwSt. bei DigiKey Schweiz | Einziger Chip, der Schläge beim Ablegen ohne Anschlag misst. Ob das für die Geschwindigkeit etwas bringt, ist offen |
| **ST ISM330DHCX** | nicht nachgeschlagen | ±16 g, ±4000 °/s | Industrieausführung, Kompensation über Temperatur, bis 105 °C | Adafruit 4502. DigiKey Schweiz CHF 16.52. BerryBase Schweiz CHF 18.10, am 29.11.2026 nicht lieferbar. SparkFun Micro 19 x 7,6 mm | Günstigster Test einer temperaturstabileren IMU. Gleiche Treiberfamilie wie die Onboard-IMU |
| ST LSM6DSV16X | 60 µg/√Hz / 2,8 mdps/√Hz | ±16 g, ±4000 °/s | siehe Kap. 3 | SparkFun direkt USD 24.54 (Galaxus CHF 35.90) | Solide, aber gegenüber dem 320X ohne den zweiten Sensor |
| TDK ICM-42688-P | 65 bis 70 µg/√Hz / 2,8 mdps/√Hz | ±16 g, ±2000 °/s | 0,88 mA | Lieferengpass, ein Breakout kostet deshalb USD 88 | Bestes Gyro, sonst kein Vorteil. Zurzeit schlecht erhältlich |
| Bosch BMI088 | 230 µg/√Hz bei ±24 g | ±24 g, ±2000 °/s | Für Vibration ausgelegt (Drohnen), Drift 0,2 mg/K | nicht gesucht | Robuster, aber lauter. Kein Gewinn für uns |

Einordnung [A]:
- Alle Kandidaten liegen bei 60 bis 70 µg/√Hz gegenüber 90 bis 130 an Bord. Das ist messbar, aber kein Klassensprung und nach heutigem Stand nicht der Engpass.
- Relevanter als das Rauschen wären für uns ein grösserer Messbereich (±32 g oder der zweite Sensor mit ±320 g) und eine kleinere Temperaturdrift des Offsets.
- Sensoren oberhalb dieser Klasse (Industrie- und Taktik-Module) wurden nicht geprüft. [O]
- Versehentlich mitbestellt und damit vorhanden: Adafruit 4554 mit ICM-20948. TDK nennt 230 µg/√Hz und 15 mdps/√Hz, Offset ±50 mg, Drift ±0,8 mg/°C. Das ist in allen Punkten schwächer als die Onboard-IMU. Kein Upgrade-Kandidat, höchstens ein vierter Datenpunkt. [B] Quelle: https://invensense.tdk.com/?p=475
- Ein DIL24-Adapter oder ein Breakout passt nicht ins Gehäuse v0.3. Für einen Vergleich auf dem Prüfstand reicht es.

**Entscheid Juan, 29.11.2026:** Beide Vergleichs-IMUs werden beschafft (LSM6DSV320X-Adapter und ISM330DHCX-Breakout) und in M2 parallel zur Onboard-IMU an derselben Stange aufgezeichnet. Dann entscheiden Messdaten statt Datenblätter. Artikel und Bestellweg: `bom.md` Kap. 2b.

## 5. Upgrade-Pfade, falls die Daten es verlangen

| Pfad | Aufwand | Folgen |
|---|---|---|
| A. Externe IMU als Breakout am I2C (Kandidaten in Kap. 4) | 4 Litzen, Treiber anpassen | Gehäuse wird grösser, die IMU muss eigens starr montiert werden. Onboard-IMU bleibt als Vergleich |
| B. Wechsel auf XIAO nRF54L15 Sense | Firmware auf Zephyr | Mehr Laufzeit, gleiche Messqualität |
| C. Eigene Platine mit nRF-Modul und ICM-45686 oder LSM6DSV320X | hoch | Kleinstes Gehäuse, beste IMU. Erst sinnvoll, wenn der Prototyp funktioniert (Arbeitsregel: kein eigenes PCB, solange nicht nötig) |

Kriterien für einen Wechsel, zu prüfen nach M2 [A]:
- Bias der IMU driftet innerhalb eines Satzes so stark, dass die Nullgeschwindigkeits-Korrektur ihn nicht auffängt.
- Abweichung zur Referenz bleibt über dem Ziel (CV unter 10 %), obwohl Kalibrierung und Algorithmus ausgereizt sind.
- Die Histogramme aus M2 zeigen Anschläge bei ±16 g oder Drehraten über ±2000 °/s.

## 6. Was am gewählten Board Grenzen setzt

- Kein Hardware-Ausschalter: gelöst mit dem Schiebeschalter.
- Fallen bei Ladestrom und Akku-Messung: gelöst, siehe `bom.md` Kap. 6.
- Antenne nahe an Akku, Magneten und Stahlstange: im Gehäuse berücksichtigt, Reichweite muss getestet werden. [O]
- Sleep-Strom laut Forum uneinheitlich: Messung in M3. [O]

## Quellen

- Seeed-Wiki XIAO nRF54L15 Sense (IMU, Mikrofon): https://wiki.seeedstudio.com/xiao_nrf54l15_sense_getting_started/
- Seeed-Shop XIAO nRF54L15 Sense (kein Arduino): https://www.seeedstudio.com/XIAO-nRF54L15-Sense-p-6494.html
- Seeed-Blog nRF54L15 (600 nA System-OFF): https://www.seeedstudio.com/blog/2025/07/30/meet-seeed-studio-xiao-nrf54l15-sense-the-ultra-low-power-platform-with-multi-protocol-connectivity/
- Hackster, Preise nRF54L15: https://www.hackster.io/news/seeed-studio-packs-ble-6-0-thread-matter-zigbee-and-more-into-the-new-xiao-nrf54l15-429ae1490e7a
- Mouser, XIAO MG24 Sense (IMU, Arduino): https://www.mouser.in/new/seeed-studio/seeed-studio-xiao-mg24-sense-dev-board/
- CNX Software, XIAO MG24 (Preis): https://www.cnx-software.com/2024/11/02/seeed-studio-xiao-mg24-and-xiao-mg24-sense-boards-target-battery-powered-matter-and-ble-applications/
- LSM6DSV16X, Kennwerte: https://www.futureelectronics.com/ftm/intelligent-sensing/stmicroelectronics-lsm6dsv16x-imu und https://www.st.com/en/mems-and-sensors/lsm6dsv16x.html
- LSM6DSV16X, Preis SparkFun: https://sparkfun.com/products/21325
- BMI270, Kennwerte: https://www.bosch-sensortec.com/products/motion-sensors/imus/bmi270/ und https://cdn.sparkfun.com/assets/9/a/2/9/6/bst-bmi270-ds000.pdf
- LSM6DS3TR-C: https://www.st.com/resource/en/datasheet/lsm6ds3tr-c.pdf
- ICM-45686, Kennwerte: https://invensense.tdk.com/?p=18248 und https://adm.invensense.tdk.com/icm-45686 und https://www.farnell.com/datasheets/4420393.pdf
- ICM-42688-P, Kennwerte: https://adm.invensense.tdk.com/icm-42688-p , Breakout-Preis: https://www.elecrow.com/icm-42688-p-ultra-low-power-imu-breakout.html
- LSM6DSV320X: https://blog.st.com/?p=30332 , https://www.st.com/resource/en/datasheet/lsm6dsv320x.pdf , Rauschwerte: https://www.cnx-software.com/2025/05/28/st-lsm6dsv320x-ai-enabled-imu-with-two-mems-accelerometers-for-activity-and-shock-detection/
- STEVAL-MKI251A bei DigiKey Schweiz: https://www.digikey.ch/en/products/detail/stmicroelectronics/STEVAL-MKI251A/26419489
- ISM330DHCX: https://sparkfun.com/products/19895 , Grösse Micro-Breakout: https://learn.sparkfun.com/tutorials/qwiic-6dof---ism330dhcx-hookup-guide/hardware-overview , DigiKey: https://www.digikey.com/en/products/detail/adafruit-industries-llc/4502/11569134 , BerryBase Schweiz: https://www.berrybase.ch/adafruit-ism330dhcx-6-dof-imu-beschleunigunsmesser-und-gyroskop
- BMI088: https://www.bosch-sensortec.com/media/boschsensortec/downloads/product_flyer/bst-bmi088-fl000.pdf und https://www.arrow.com/en/research-and-events/articles/bosch-bmi088-high-performance-inertial-measurement-unit
- Übersichtsarbeit IMU für Hantelgeschwindigkeit: https://pubmed.ncbi.nlm.nih.gov/33916801/
- Gerätevergleich Kniebeuge und Power Clean: https://pmc.ncbi.nlm.nih.gov/articles/PMC7404723
