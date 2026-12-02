# Verdrahtung

Stand 02.12.2026, Hardware-Agent. Status: Plan. Board und Vergleichs-IMUs sind geliefert, nichts gelötet.

Legende: [B] belegt, [A] Annahme, [O] offen.

- Schaltbild und Litzen im 3D-Modell: https://claude.ai/artifact/UzR13NsSNYMbxKd7ib8v8k (Reiter «Verkabelung», im Modell die Gruppe «Litzen» und «Gehäuse durchsichtig»)
- Lage der Pads und Bauteile: `gehaeuse.md` Kap. 5

## 1. Schaltung im Gehäuse

```
 Akku +  ──rot──►  Schalter (aussen)
                   Schalter (Mitte)  ──rot──►  BAT+   ┐
 Akku −  ──────────schwarz──────────────────►  BAT−   │ Board
 Taster Pin 1  ────gelb─────────────────────►  D1     │ XIAO nRF52840 Sense
 Taster Pin 2 (diagonal)  ──schwarz─────────►  BAT−   ┘
```

Fünf Litzen, drei Lötstellen am Board (BAT+, BAT−, D1). Der Schalter unterbricht nur die Plusleitung. Steht er auf AUS, ist der Akku ganz vom Board getrennt und wird auch nicht geladen.

## 2. Die fünf Litzen

| # | Farbe | Von | Nach | Weg im Gehäuse |
|---|---|---|---|---|
| 1 | rot | Akku Plus | Schalter, äusserer Pin | Im Litzenschacht hoch, über die Akku-Oberseite zum Schalter |
| 2 | rot | Schalter, mittlerer Pin | Board, Pad BAT+ (Unterseite) | Zurück über den Akku, im Schacht hinunter, unter das Board |
| 3 | schwarz | Akku Minus | Board, Pad BAT− / GND (Unterseite) | Waagrecht durch den Schacht unter das Board |
| 4 | gelb | Taster, Pin 1 | Board, Randpad D1 (P0.03) | Seitlich am Akku hoch, über den Akku, von oben ans Randpad |
| 5 | schwarz | Taster, diagonaler Pin | Board, Pad BAT− / GND | Wie 4, dann im Schacht hinunter. Teilt sich das Pad mit Litze 3 |

Litze: Silikon, AWG 28, Aussendurchmesser rund 1 bis 1,2 mm. [A]

Führung im Gehäuse [A, Vorschlag aus dem CAD, nicht gebaut]:
- **Litzenschacht:** der Spalt zwischen Akku-Ende und Board, 1,4 mm tief und 6,3 mm breit (in v0.5 von 3,9 mm verbreitert). Drei Litzen laufen dort senkrecht (1, 2, 5), Litze 3 geht darunter waagrecht durch. Das ist eng.
- **Über dem Akku:** 1,6 mm Platz bis zum Deckel für die Litzen zum Bedienstreifen und ein dünnes Schaumstoffpolster.
- **Unter dem Board:** 1,6 mm Platz für die Litzen zu den Pads BAT+ und BAT−.
- Keine Litze läuft an der Antenne vorbei.

Befund aus der Prüfung des Litzenwegs: Zu den Pads auf der Unterseite des Boards führt nur der Litzenschacht. Zwischen Trennsteg und Boardkante sind 0,25 mm Luft, zwischen Akku und Trennsteg 0,35 mm, dort passt keine Litze durch. [B, CAD]

## 3. Bauteile und Pins

| Bauteil | Pins | Anschluss | Beleg |
|---|---|---|---|
| Akku LP502030 | 2 Litzen, Stecker wird abgeschnitten | rot an Schalter, schwarz an BAT− | [B] Bauform, [O] Lage der Litzen am Akku |
| Schiebeschalter SS-12D00-G3 | 3 Pins in einer Reihe | Mitte und ein äusserer Pin, der dritte bleibt frei | [A] übliche Belegung, mit Multimeter prüfen |
| Taster 6 x 6 mm | 4 Pins, je zwei intern verbunden | zwei diagonal gegenüberliegende Pins, dann stimmt es immer | [A] übliche Bauform, mit Multimeter prüfen |
| Board, BAT+ und BAT− | Pads auf der Unterseite, 4,4 mm vom akkuseitigen Rand | Akku über Schalter | [B] KiCad-Datei Seeed |
| Board, D1 (P0.03) | Randpad auf der Akkuseite | Taster gegen GND, Pull-up im Mikrocontroller | [B] Lage, [A] Pull-up per Firmware |

## 4. Was man mit welchem Anschluss machen kann

| Anschluss | Wofür |
|---|---|
| USB-C | Akku laden (50 mA, volle Ladung rund 5 bis 6 Stunden [A]), Firmware aufspielen, Messwerte seriell am Computer mitlesen |
| Schiebeschalter | Gerät hart ausschalten. Nötig, bis der Ruhestrom gemessen ist. Zum Laden muss er auf EIN stehen |
| Taster | Frei belegbar in der Firmware. Funktion noch offen (L8 in `abstimmung.md`) |
| Loch im Deckel über Reset | Mit einer Büroklammer zweimal kurz drücken: Das Board erscheint als Laufwerk und nimmt neue Firmware an [B, Seeed-Wiki] |
| LED-Fenster | Lade-LED und Status-LED scheinen durch den Deckel |
| D4 (SDA, P0.04), D5 (SCL, P0.05), 3V3, GND | Externe Sensoren am I2C-Bus `Wire`. Im Gehäuse unbenutzt, auf dem Prüfstand für die Vergleichs-IMUs [B] |
| Übrige Pins D0, D2, D3, D6 bis D10, 5V | frei |
| SWD-Pads (Unterseite) | Notzugang mit einem Programmer, falls das Board über USB nicht mehr reagiert. Deckel ab, Board ausheben |

## 5. Prüfstand mit den Vergleichs-IMUs (M2)

Das zweite XIAO sitzt mit angelöteten Stiftleisten auf einem Steckbrett. Die externen Sensoren teilen sich den Bus `Wire`. Die eingebaute IMU hängt am internen Bus `Wire1` und stört nicht. [B]

| XIAO | Adafruit 4502 (ISM330DHCX) | ST STEVAL-MKI251A (LSM6DSV320X) | optional Adafruit 4554 (ICM-20948) |
|---|---|---|---|
| 3V3 | VIN | VDD (Pin 1) und VDDIO (Pin 2) | VIN |
| GND | GND | GND (Pin 13) | GND |
| D4 (SDA) | SDA | SDA (Pin 21) | SDA |
| D5 (SCL) | SCL | SCL (Pin 20) | SCL |
| 3V3 | | CS (Pin 19): hoch heisst I2C | |
| 3V3 | | SDO/SA0 (Pin 22): hoch heisst Adresse 0x6B | |
| Adresse | 0x6A ab Werk [B] | **0x6B** mit SDO an 3V3 [B, Familie LSM6DSV] | 0x69 ab Werk [A] |
| WHO_AM_I | | 0x73 [B, ST-Forum] | |

So hat jeder Sensor am Bus `Wire` eine eigene Adresse. Die eingebaute LSM6DS3TR-C hat zwar ebenfalls 0x6A, sitzt aber am internen Bus `Wire1`.

### Pinbelegung STEVAL-MKI251A (vom gelieferten Board abgelesen, 02.12.2026)

Beschriftung laut Foto des Boards [B]. Die Pin-Nummern sind gezählt (Pin 1 = eckiges Pad oben links, im Gegenuhrzeigersinn) [A]. Vor dem Verdrahten GND und VDD mit dem Multimeter gegenprüfen.

| Links, oben nach unten | Rechts, unten nach oben |
|---|---|
| 1 VDD | 13 GND |
| 2 VDDIO | 14 INT1 |
| 3 OCS | 15 INT2 |
| 4 SC | 16 bis 18 ohne Beschriftung |
| 5 SDX | 19 CS |
| 6 OSDO | 20 SCL |
| 7 bis 12 ohne Beschriftung | 21 SDA |
| | 22 SDO |
| | 23, 24 ohne Beschriftung |

OCS, SC, SDX, OSDO gehören zur Hilfsschnittstelle (OIS) und bleiben frei. Die Lötbrücken JP1 und JP2 auf dem Board: Funktion nicht geklärt [O], vorerst nicht verändern.

Offen:
- Pull-up-Widerstände an SDA und SCL: Ob der MKI251A eigene hat, ist offen [O]. Die Adafruit-Boards bringen welche mit [A]. Läuft der MKI251A allein am Bus, je 4,7 kΩ von SDA und SCL nach 3V3.
- Für den Vergleich müssen alle IMUs starr auf demselben Träger sitzen. Ein Steckbrett ist dafür zu weich, für die Messung an der Stange braucht es einen gedruckten Halter. [O]
- Hinweis aus dem ST-Forum: Über SPI liefert der MKI251A teils ein falsches WHO_AM_I, über I2C funktioniert er. Wir nutzen ohnehin I2C. [B]

## 6. Reihenfolge beim Löten

1. Schalter und Taster mit ihren Litzen vorbereiten, ausserhalb des Gehäuses.
2. Board: Litzen an D1, BAT+ und BAT− löten. Der Akku ist noch nicht dabei.
3. Schalter auf AUS. Erst jetzt die Akkulitzen kürzen, einzeln und nie beide gleichzeitig abschneiden, sonst gibt es einen Kurzschluss.
4. Akku Minus ans Pad BAT−, Akku Plus an den Schalter.
5. Vor dem Einschalten mit dem Multimeter prüfen: Polung an den Pads, kein Durchgang zwischen BAT+ und BAT−.
6. Erst nach dem Funktionstest ins Gehäuse einlegen.

Löten am Akku lässt sich nicht rückgängig machen und ist der heikelste Schritt. Nie am Akku selbst löten, nur an den Litzenenden. Freigabe durch Juan vor diesem Schritt.

## 7. Offene Punkte

1. Lötausrüstung und Löterfahrung bei Juan klären.
2. Litzenschacht am echten Akku und Board prüfen, bei Bedarf verbreitern oder vertiefen.
3. Pinbelegung von Schalter und Taster am Teil prüfen. DIL24-Adapter: Beschriftung abgelesen (Kap. 5), Pin-Nummern noch mit Multimeter bestätigen.
4. Schaltplan des Prüfstands zeichnen.

## Quellen

- Seeed-Wiki XIAO nRF52840 (Pins, Bootloader): https://wiki.seeedstudio.com/XIAO_BLE/
- Seeed-Forum, interner und externer I2C-Bus: https://forum.seeedstudio.com/t/how-to-run-imu-in-spi-mode/267414
- Adafruit-Anleitung ISM330DHCX (Adresse): https://learn.adafruit.com/lsm6dsox-and-ism330dhc-6-dof-imu?view=all
- ST Data Brief STEVAL-MKI251A: https://www.st.com/resource/en/data_brief/steval-mki251a.pdf
- KiCad-Datei Seeed (Pad-Lagen): Repository Seeed-Studio/OPL_Kicad_Library
- Foto des gelieferten STEVAL-MKI251A von Juan, 02.12.2026 (Beschriftung der Pins)
- ST Application Note AN6119 (LSM6DSV320X, CS wählt I2C oder SPI): https://www.st.com/resource/en/application_note/an6119-lsm6dsv320x-6axis-imu-with-ai-highg-accelerometer-and-embedded-sensor-fusion-for-highend-applications-car-crash-detection-stmicroelectronics.pdf
- ST-Forum, Adresse über SA0 bei der LSM6DSV-Familie (0x6A/0x6B): https://community.st.com/mems-sensors-48/lsm6dsv80x-development-1-reading-gyroscope-data-in-polling-mode-167010
- ST-Forum, MKI251A WHO_AM_I 0x73 und SPI-Problem: https://stcommunity.st.com/t5/mems-sensors/lsm6dsv320x-who-am-i/td-p/821125/page/2
