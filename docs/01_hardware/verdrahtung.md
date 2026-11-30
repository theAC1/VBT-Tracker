# Verdrahtung

Stand 30.11.2026, Hardware-Agent. Status: Plan. Nichts gelötet, keine Hardware vorhanden.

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
| 3V3 | VIN | VDD und VDDIO | VIN |
| GND | GND | GND | GND |
| D4 (SDA) | SDA | SDA | SDA |
| D5 (SCL) | SCL | SCL | SCL |
| Adresse | 0x6A ab Werk, 0x6B mit Brücke DO an 3,3 V [B] | über Pin SDO, CS an VDDIO für I2C [A] | nicht nachgeschlagen [O] |

Offen:
- Pin-Nummern am DIL24-Adapter. Im Text des Datenblatts sind sie nicht eindeutig, das Schaltplanbild oder das gelieferte Board ansehen. [O]
- Zwei Sensoren am selben Bus brauchen verschiedene Adressen. Eine der beiden ST-IMUs muss auf 0x6B.
- Für den Vergleich müssen alle IMUs starr auf demselben Träger sitzen. Ein Steckbrett ist dafür zu weich, für die Messung an der Stange braucht es einen gedruckten Halter. [O]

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
3. Pinbelegung von Schalter, Taster und DIL24-Adapter am Teil prüfen.
4. Schaltplan des Prüfstands zeichnen, sobald die Pin-Nummern des DIL24-Adapters belegt sind.

## Quellen

- Seeed-Wiki XIAO nRF52840 (Pins, Bootloader): https://wiki.seeedstudio.com/XIAO_BLE/
- Seeed-Forum, interner und externer I2C-Bus: https://forum.seeedstudio.com/t/how-to-run-imu-in-spi-mode/267414
- Adafruit-Anleitung ISM330DHCX (Adresse): https://learn.adafruit.com/lsm6dsox-and-ism330dhc-6-dof-imu?view=all
- ST Data Brief STEVAL-MKI251A: https://www.st.com/resource/en/data_brief/steval-mki251a.pdf
- KiCad-Datei Seeed (Pad-Lagen): Repository Seeed-Studio/OPL_Kicad_Library
