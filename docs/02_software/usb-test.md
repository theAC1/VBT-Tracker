# Erster Test über USB-C

Stand 02.12.2026. Ziel: erste echte Rohdaten der eingebauten IMU, bevor Akku, Gehäuse, Bluetooth und die Hardware-Schicht (HAL) fertig sind.

## Einordnung

- `firmware/usb_logger_test/` ist ein Wegwerf-Sketch des Software-Agenten. Er ersetzt die HAL des Hardware-Agenten nicht und geht nicht ins Produkt.
- Ausgabe im vereinbarten Logger-Textformat (`docs/shared/uebergaben.md`, 30.11.2026). Der Leser `analysis/vbt/logio.py` gilt damit auch für den späteren Prüfstand mit den Vergleichs-IMUs.

## Was geprüft ist und was nicht

| Punkt | Stand |
|---|---|
| Sketch übersetzt | Nur Syntaxprüfung mit arm-none-eabi-g++ 13.2 gegen die Header des Board-Pakets 1.1.13, ohne Fehler und Warnungen. Nicht gelinkt, kein fertiges Binary. |
| Sketch auf dem Board | **Nicht getestet.** Ich habe keinen Zugriff auf USB-Geräte. |
| Registerwerte der IMU | Mit der Seeed-Bibliothek `Seeed_Arduino_LSM6DS3` abgeglichen (WHO_AM_I 0x6A, 208/416 Hz, ±16 g, ±2000 dps, BDU, IF_INC). |
| Pins, Bus | Aus `variant.h` des Board-Pakets: IMU an `Wire1`, Speisung über `PIN_LSM6DS3TR_C_POWER`. |
| Leser, Auswertung | 6 Tests mit simulierten Logger-Daten, alle grün. Keine echte Aufnahme gesehen. |
| Befehle unten | Nicht von mir ausgeführt. Board-Adresse und Paketname aus Seeed-Wiki und Paketpfad belegt. |

## Voraussetzungen (Linux)

1. `arduino-cli` oder Arduino IDE 2.
2. Board-Paket "Seeed nRF52 Boards" (nicht die mbed-Variante).
3. `adafruit-nrfutil` im Pfad, das Board-Paket ruft es unter Linux für den Upload auf.
4. Python 3 mit den Paketen aus `analysis/requirements.txt`, in einer virtuellen Umgebung.
5. Zugriff auf die serielle Schnittstelle: Benutzer in der Gruppe `dialout` (Debian, Ubuntu) oder `uucp` (Arch), danach neu anmelden.

## Ablauf

Alles läuft im Terminal, es braucht kein weiteres Programm.

```bash
git clone https://github.com/theAC1/VBT-Tracker-Software.git && cd VBT-Tracker-Software

# einmalig: Werkzeuge (Arch, Omarchy)
sudo pacman -S arduino-cli
sudo usermod -aG uucp $USER          # danach ab- und wieder anmelden
python -m venv .venv && source .venv/bin/activate
pip install adafruit-nrfutil -r analysis/requirements.txt

# einmalig: Board-Paket
URL=https://files.seeedstudio.com/arduino/package_seeeduino_boards_index.json
arduino-cli core update-index --additional-urls $URL
arduino-cli core install Seeeduino:nrf52 --additional-urls $URL

# in jedem neuen Terminal zuerst
source .venv/bin/activate

# 1. flashen (Board per USB-C angesteckt, ls /dev/ttyACM* zeigt den Port)
arduino-cli compile -b Seeeduino:nrf52:xiaonRF52840Sense firmware/usb_logger_test
arduino-cli upload  -b Seeeduino:nrf52:xiaonRF52840Sense -p /dev/ttyACM0 firmware/usb_logger_test

# 2. aufzeichnen, 3. prüfen
cd analysis
python scripts/usb_record.py --name ruhe --seconds 60
python scripts/usb_check.py data/raw/<datei>.log
```

Auf Arch und Omarchy verweigert `pip install --user` die Installation ins System-Python (Meldung `externally-managed-environment`), darum die virtuelle Umgebung `.venv`. Solange sie aktiv ist, findet auch `arduino-cli upload` das Werkzeug `adafruit-nrfutil`. Auf Debian und Ubuntu heisst die Gruppe `dialout` statt `uucp` und das Paket kommt nicht aus `pacman`.

Nach dem Flashen blinkt die blaue LED alle 2 s kurz (bereit), während der Aufnahme leuchtet die grüne. Die LED-Polarität ist aus dem Board-Paket abgeleitet und nicht am Board geprüft.

Das Lebenszeichen ohne Aufzeichnungsskript ansehen: `cat /dev/ttyACM0`. Erwartet wird alle 2 s
`#H,vbt-usb-test,1,who_am_i=0x6A,IMU ok (LSM6DS3TR-C)`. Das beantwortet zugleich die offene Frage, ob die gelieferten Boards die Sense-Variante sind.

## Drei Aufnahmen für den Anfang

| Nr. | Aufnahme | Befehl | Was sie zeigt |
|---|---|---|---|
| 1 | Ruhe, Board liegt 60 s flach auf dem Tisch | `--name ruhe --seconds 60` | echte Abtastrate, Lücken, Rauschen, Kreisel-Offset, Betrag der Schwerkraft |
| 2 | Sechs Lagen, geführt: hinlegen, loslassen, auf "gespeichert" warten, umlegen | `python scripts/usb_lagen.py` | Offset und Skalenfehler pro Achse, erste Kalibrierung |
| 3 | Bekannter Hub, geführt: zwischen zwei Flächen heben und senken, an jedem Ende 2 s loslassen. Höhenunterschied mit dem Massband messen | `python scripts/usb_hub.py --hub 0.75` | erster Vergleich der Pipeline mit einer bekannten Grösse (Weg), Abweichung in Prozent |

### Geführte Lagen-Aufnahme

`usb_lagen.py` zeigt live, ob das Board ruhig liegt, und zählt pro Lage 5 s. Nach "gespeichert" (mit Signalton) kommt die nächste Lage. Wird das Board vorher bewegt, beginnt der Zähler neu. Eine Lage, die näher als 30 Grad an einer schon erfassten liegt, wird abgelehnt. Genaue Winkel sind nicht nötig, anlehnen an ein Buch reicht. Am Schluss rechnet das Skript Offset und Skala pro Achse und den Kreisel-Offset.

- `--lagen 9`: mehr und auch schräge Lagen. Erst dann ist der Restfehler eine Kontrolle, mit 6 Lagen ist er rechnerisch null.
- `--halten 3`: kürzere Haltezeit.
- Die Schwellen für "ruhig" (10 mg, 0.6 dps im Fenster von 0.5 s) sind Startwerte aus der ersten Aufnahme, keine belegten Grenzen.
- Geprüft mit simulierten Daten und einem Schein-Board am Pseudo-Terminal, nicht am echten Board.

### Geführter Hub-Test

`usb_hub.py --hub <Höhe>` führt durch den Test: unten hinlegen, nach dem Signalton heben, oben ablegen und loslassen, nach dem nächsten Signalton senken. Standard sind 5 Wiederholungen (`--wdh`). Am Schluss steht pro Bewegung der gemessene senkrechte Weg und die Abweichung vom Soll, einmal mit der neuesten Kalibrierung aus `usb_lagen.py` und einmal ohne.

- Die Höhe ist frei wählbar, sie muss nur gemessen sein. Grösser ist besser: 0.5 cm Messfehler sind bei 0.75 m 0.7 %, bei 0.30 m 1.7 %.
- Der Weg der Hand dazwischen ist egal, gemessen wird der senkrechte Weg zwischen zwei Ruhephasen.
- Das Board an beiden Enden möglichst gleich hinlegen (gleiche Seite unten). Dreht es sich zwischen den Enden stark, wächst der Fehler, vor allem ohne Kalibrierung.
- Zügig bewegen, 1 bis 2 s pro Hub. Lange Bewegung ohne Ruhe lässt die Drift wachsen.
- Eine vorhandene Aufnahme neu auswerten: `--datei data/raw/<datei>.log --hub 0.75`.
- Geprüft mit simulierten Daten und einem Schein-Board, nicht am echten Board.

Aufnahme 3 ist ein Plausibilitätstest, keine Validierung. Sie prüft den Weg, nicht die Geschwindigkeit, und das Kabel stört die Bewegung.

Die Dateien unter `analysis/data/raw/` bitte committen. Sie sind die ersten echten Messdaten des Projekts.

## Wenn etwas nicht geht

| Symptom | Ursache und Abhilfe |
|---|---|
| Kein `/dev/ttyACM*` | Kabel nur zum Laden, anderes Kabel nehmen. `dmesg -w` beim Einstecken ansehen. |
| Upload findet das Board nicht | Reset-Taste zweimal kurz drücken, das Board meldet sich als Laufwerk (Bootloader), dann Upload wiederholen. Der Port kann im Bootloader anders heissen. |
| `Permission denied` am Port | Gruppe `dialout` oder `uucp`, siehe oben. |
| Upload bricht mit `adafruit-nrfutil` nicht gefunden ab | Virtuelle Umgebung im selben Terminal aktivieren: `source .venv/bin/activate`. |
| `externally-managed-environment` bei `pip` | Nicht `--user` verwenden, sondern die virtuelle Umgebung, siehe Ablauf. |
| `who_am_i=0x0` oder `0xFF`, "IMU NICHT gefunden" | Board ist keine Sense-Variante oder die IMU bekommt keinen Strom. Bitte die Zeile an mich weitergeben. |
| Übersetzen scheitert | Fehlermeldung an mich weitergeben. Der Sketch ist nur auf Syntax geprüft. |

## Bekannte Grenzen dieses Tests

- Polling statt Sensor-FIFO: stockt USB, fehlen Samples. `usb_check.py` zählt die Lücken. Die Auswertung interpoliert darüber, das ist dann Schätzung.
- Zeitstempel beim Auslesen, nicht beim Messen. Streuung im Bereich der Abfragedauer, dazu 30.5 µs Raster des 32,768-kHz-Zählers (RTC2). `micros()` des Board-Pakets hätte rund 1 ms Raster.
- Chip-Achsen, nicht Gehäuse-Achsen. Für die Auswertung egal, weil die Pipeline die Lage aus der Schwerkraft bestimmt.
- Ohne Akku. P0.14 wird als erste Aktion in `setup()` auf LOW gesetzt (Regel des Hardware-Agenten). Das Board-Paket setzt den Pin davor in `initVariant()` kurz auf HIGH, das lässt sich im Sketch nicht verhindern und ist an den Hardware-Agenten gemeldet.
- Einschwingzeit nach dem Start pauschal 200 ms, nicht belegt.
