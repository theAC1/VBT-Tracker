# Testplan Hardware (M1 und M2)

Stand 02.12.2026, Hardware-Agent. Status: Plan, noch kein Versuch nach diesem Plan gelaufen.

Legende: [B] belegt, [A] Annahme, [O] offen, [R] gerechnet.

Herkunft der Versuche: Wünsche des Software-Agenten in `docs/shared/uebergaben.md` (28.11., 30.11. und 02.12.2026), Anforderung von Juan zu Schlägen (02.12.2026), eigene Risiken aus `gehaeuse.md` Kap. 10 und 14.

## 0. Regeln für jede Aufnahme

- Boards beschriften: **A** und **B** (Stift auf die USB-Buchse oder ein Klebepunkt). Die erste Messung vom 02.12.2026 lief an einem der beiden, welches ist nicht notiert.
- Notieren: Datum, Board, Aufbau, Temperatur (Raum), Unterlage, Fallhöhe.
- Vor und nach jeder Aufnahme dreimal auf den Träger klopfen. Damit gleicht die Software die Zeit der IMUs ab (Wunsch SW, 30.11.2026).
- Board fest montieren, Kabel mit Zugentlastung. Ein loses Board schwingt am steifen USB-Kabel (Befund SW, 02.12.2026).
- Format: dasselbe Zeilenformat wie der Test-Logger des Software-Agenten (`#I`, `#B`, Datenzeilen, `#T`, `#H`, `#D`, `#E`), dann laufen Aufzeichnung und Auswertung unverändert.

## 1. M1, Inbetriebnahme

| # | Versuch | Ergebnis bisher |
|---|---|---|
| T1 | Upload, LED, WHO_AM_I 0x6A an `Wire1` | Ein Board erledigt (02.12.2026). Das zweite fehlt |
| T2 | Echte Abtastrate pro Board (60 s, ruhig) | Ein Board: 428,05 bis 428,08 Hz. Das zweite fehlt |
| T3 | Einschwingzeit: Aufnahme ab dem Start der IMU, Zeit bis Mittelwert und Rauschen stabil | offen |
| T4 | Höchster FIFO-Füllstand und freier RAM | offen |
| T5 | Spannung an P0.31 nach dem Start mit Multimeter, Akkumessung gegen Multimeter | wartet auf Akku und Freigabe zum Löten |
| T6 | Bauteile messen: Boarddicke, USB-C-Überstand, Akku, Schalter, Taster. Dann CAD anpassen | Board und IMUs sind da, Akkus fehlen |

## 2. Prüfstand (M2)

**Halter:** gedruckte Platte, auf der Board B, STEVAL-MKI251A und Adafruit 4502 starr und achsparallel sitzen, verschraubt oder geklebt, mit Zugentlastung für das USB-Kabel. Unten Aufnahme wie das Gehäuse, damit der Halter in den Hantel-Adapter passt. Noch zu konstruieren [O].

**Verdrahtung und Adressen:** `verdrahtung.md` Kap. 5.

**Bus:** Der I2C-Master des nRF52840 kann 100, 250 und 400 kbit/s, mehr nicht. Beide externen IMUs teilen sich `Wire`, die Onboard-IMU hat ihren eigenen Bus `Wire1`.

| Betriebsart | Onboard | ISM330DHCX | LSM6DSV320X | Buslast `Wire` |
|---|---|---|---|---|
| Normalaufnahme | 416 Hz | 416 Hz [A] | Low-g und Kreisel nahe 416 Hz (480 Hz [A]), High-g 480 Hz | unter 150 kbit/s (SW-Schätzung) |
| Stossversuch | 416 Hz | aus | Low-g und Kreisel 960 Hz, High-g 1920 Hz | 242 kbit/s [R] |
| Stossversuch, falls der Stoss kürzer als rund 2 ms ist | 416 Hz | aus | High-g 7680 Hz über SPI statt I2C | über I2C nicht machbar (605 kbit/s [R]) |

Gerechnet mit 7 Byte pro FIFO-Wort (Kennung plus 6 Byte Daten) und 9 Bit pro Byte auf dem Bus [A]. Der High-g-Kanal bietet 480, 960, 1920, 3840 und 7680 Hz. Für hohe Raten bleibt SPI: Der SPI-Master SPIM3 des nRF52840 schafft bis 32 Mbit/s.

**USB:** Beim Stossversuch sind es weit mehr Zeilen, als der Test-Logger bisher übertragen hat (21 kB/s ohne Verlust belegt). Vorschlag: Rohdaten in einem RAM-Puffer sammeln und erst nach dem Stoss ausgeben. 2 s um den Stoss brauchen rund 56 kB [R].

## 3. Versuche

### V1 Klopftest (Wunsch SW, 28.11.2026, Punkt 9)
Sensor im Gehäuse, im Adapter, an der Stange. Mit einem Stift an fünf Stellen klopfen (Deckel, beide Längsseiten, Adapter, Stange daneben). Auswertung: Spektrum nach dem Klopfen. Gesucht sind ausgeprägte Eigenfrequenzen, also federnde Lagerung von Board, Gehäuse oder Adapter. Kriterium: keine Linie, die länger als 50 ms nachschwingt [A, Vorschlag]. Gleicher Versuch mit dem Prüfstand-Halter als Vergleich.

### V2 Stoss mit dem LSM6DSV320X (Wunsch SW, 02.12.2026, Punkt 3)
Ziel: Wie hoch und wie lang ist ein Stoss wirklich, und fehlt dem ±16-g-Sensor ein Teil des Impulses?
Prüfstand in Betriebsart «Stossversuch», je 5 Wiederholungen:
1. Halter von 10 cm Höhe auf eine harte Fläche aufsetzen (Tisch, dann Bank).
2. Dasselbe mit Tuch auf beiden Flächen.
3. Hantel mit Halter am Adapter in die Ablage legen.
4. Hantel auf den Boden absetzen (Gummiboden), dann aus Kniehöhe fallen lassen.
Auswertung: Spitze und Dauer im High-g-Kanal, Geschwindigkeitsänderung aus High-g gegen Low-g gegen Onboard. Ist die Dauer unter rund 2 ms, wiederholen mit 7680 Hz über SPI.
Entscheid danach gemeinsam mit SW: Messbereich, Dämpfung zwischen Stange und Sensor (`gehaeuse.md` Kap. 14).

### V3 Halt beim Schlag (Anforderung Juan, 02.12.2026)
Sensor im Gehäuse am Adapter an der Stange, in den Lagen oben, vorne und unten. Je 5 mal: in die Ablage legen, auf den Boden absetzen, aus Kniehöhe fallen lassen. Handy-Video in Zeitlupe dazu.
Prüfen: Hebt das Gehäuse vom Adapter ab, rutscht der Adapter auf der Stange, fällt etwas ab? Einmal mit, einmal ohne Klettband.
Erwartung [A]: Oben auf der Stange drückt die Trägheit den Sensor beim Aufprall auf die Stange, unten zieht sie ihn weg. Unten ist also die kritische Lage.

### V4 Fallversuch, mechanisch (Anforderung Juan, 02.12.2026)
Zerstörend möglich, deshalb zuerst mit Dummy statt Akku (Gewicht 6 g, z. B. Unterlegscheiben im Akkufach) und mit dem Reserve-Board, Freigabe Juan vor dem Versuch mit Akku.
- Fallhöhen 0,5 m, 1,0 m, 1,5 m auf Gummiboden, dann auf Holz.
- Je auf Boden, Längsseite, Deckel aufschlagen lassen.
- Danach prüfen: Risse, Deckel und Rastnasen, TPU-Band, Magnete (Abplatzer), Board-Funktion (T1), Sitz von Board und Akku.
- Mit Akku zusätzlich: Akku auf Blähung und Beschädigung prüfen. Beschädigten Akku nicht laden, draussen auf einer nicht brennbaren Fläche 30 Minuten beobachten, dann entsorgen [A, übliche LiPo-Vorsicht].

### V5 Haltekraft statisch
Mit Federwaage oder Kofferwaage: Gehäuse senkrecht vom Adapter abziehen, Adapter senkrecht von der Stange abziehen, Adapter entlang der Stange schieben. Ergebnis in kg, Vergleich mit der Rechnung in `gehaeuse.md` Kap. 14.

### V6 Verdrehversuch (Wunsch SW, 30.11.2026, Punkt 3)
Im Satz den Sensor absichtlich um die Stange verdrehen (5, 20 und 45 Grad). Prüfen, wie leicht er sich verdreht und wie die Auswertung reagiert.

### V7 Montagelagen (Abgleich mit `signalpipeline.md` Kap. 9)
Lagen oben, vorne, unten, aussen und innen an der Stange, mit und ohne Pause, Beinpresse, Hebelgerät. Position an der Stange notieren (möglichst nahe zur Mitte, Wunsch SW, 30.11.2026, Punkt 4). Durchführung und Auswertung liegen bei SW, die Hardware liefert Halter und Lagen.

### V8 Kalibrierung
6 Lagen im Kalibrierhalter, dazu schräge Lagen von Hand (9 bis 12 insgesamt). Wiederholen an einem anderen Tag. Laut Messung vom 02.12.2026 genügt die Kalibrierung von Hand, der Halter dient der Wiederholbarkeit.

### V9 Funk
Reichweite im Gehäuse an der Stahlstange gegen das offene Board, Abstand 1, 3 und 10 m (Risiko 7 in `gehaeuse.md`).

## Quellen

- Nordic, I2C-Master TWIM des nRF52840 (100, 250, 400 kbit/s): https://docs.nordicsemi.com/r/bundle/ps_nrf52840/page/twim.html
- Nordic DevZone, SPIM3 bis 32 Mbit/s: https://devzone.nordicsemi.com/f/nordic-q-a/43600/spim-speed
- Zephyr, Raten des High-g-Kanals LSM6DSV320X: https://docs.zephyrproject.org/latest/doxygen/html/group__lsm6dsv320x__interface.html
