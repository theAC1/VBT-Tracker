# Auftrag an den Bau-Agenten: Funk-Test-Firmware und Web-App

Stand 02.12.2026. Auftraggeber: Juan. Fachliche Führung und Abnahme: Software-Agent (Claude-Projekt "VBT Tracker"). Dieser Auftrag ist die einzige Arbeitsgrundlage. Wo er dem Protokoll widerspricht, gilt das Protokoll und der Widerspruch wird gemeldet.

## 1. Ziel

Der Sensor soll ohne Kabel Rohdaten liefern, damit ab dem ersten Akkubetrieb an einer echten Hantel getestet werden kann. Dafür braucht es zwei Dinge, die es noch nicht gibt:

1. eine Test-Firmware, die die Rohdaten der eingebauten IMU über Bluetooth Low Energy sendet,
2. eine Web-App, die verbindet, einen Satz startet und stoppt, die Rohdaten live zeigt und speichert.

Gerechnet (Geschwindigkeit, Wiederholungen) wird weiterhin in Python unter `analysis/`. **Die App wertet nichts aus.** Die Auswertung ändert sich noch laufend und wird erst portiert, wenn sie an der Hantel stabil ist.

## 2. Pflichtlektüre, in dieser Reihenfolge

| Datei | Wozu |
|---|---|
| `docs/02_software/ble-protokoll.md` | **Die Spezifikation** (v0.2). UUIDs, Pakete, Kommandos, Zustände. Nichts davon wird hier wiederholt |
| `docs/02_software/architektur.md` | Entscheide: Rohdaten-Streaming, Web Bluetooth in Phase 1, Vite und TypeScript |
| `firmware/usb_logger_test/usb_logger_test.ino` | Läuft auf dem echten Board. IMU-Start, Register, Zeitbasis, Pin-Regel. Ausgangspunkt für die Funk-Firmware |
| `docs/02_software/usb-test.md` | Werkzeuge, Flashen, Logger-Textformat, bekannte Grenzen |
| `analysis/vbt/logio.py` | Leser für das Logger-Textformat. Die App exportiert genau dieses Format |
| `docs/02_software/messung-2026-12-02.md` | Was am echten Board gemessen ist (Abtastrate, Anschlag, Stösse) |
| `docs/shared/schnittstellen.md` | HAL-Namen (H5), Rohdatenformat (H4), Achsen (H3). Seit 02.12.2026 im Repository |
| `docs/01_hardware/firmware-hal.md` | Plan der HAL vom Hardware-Agenten: Reihenfolge beim Start (Kap. 1), Bewertung P0.14 (Kap. 2), Zeitbasis (Kap. 3). Seit 02.12.2026 im Repository |

Hinweis zu H3: Die Zuordnung der Chip-Achsen zu den Gehäuse-Achsen ist dort noch offen [O] und wird erst am Board ausgemessen. Bis dahin bleibt die Lesart W5 aus `status-bauagent.md` richtig: Chip-Achsen, `hw_rev` 0.

## 3. Regeln

- **Branch und Pull Request.** Nie direkt auf `main`. Ein Branch pro Arbeitspaket (`bau/protokoll`, `bau/firmware-ble`, `bau/web`), Pull Request gegen `main`. Der Software-Agent prüft, Juan gibt frei.
- **Arbeitsbereich.** Nur `protocol/`, `firmware/ble_logger_test/`, `web/` und `docs/02_software/status-bauagent.md`. Nicht anfassen: `analysis/vbt/` (Pipeline), `firmware/usb_logger_test/`, alle anderen Dateien unter `docs/` (seit 02.12.2026 liegen dort auch die Dokumente von Hardware-Agent und beiden Agenten gemeinsam, nur lesen).
- **Repository** seit 02.12.2026: https://github.com/theAC1/VBT-Tracker (vorher VBT-Tracker-Software, GitHub leitet um). Lokal: `git remote set-url origin https://github.com/theAC1/VBT-Tracker.git`.
- **Das Protokoll wird nicht eigenmächtig geändert.** Lücken, Widersprüche und Dinge, die sich nicht umsetzen lassen, kommen als Liste in `docs/02_software/status-bauagent.md` unter "Fragen zum Protokoll". Bis zur Antwort die naheliegende Lesart umsetzen und als Annahme markieren.
- **Keine Kosten, nichts Unumkehrbares** ohne Rückfrage bei Juan (Cloud, Abos, Konten, Einstellungen am Repository).
- **Ehrlich berichten.** In jedem Pull Request steht getrennt: was automatisch getestet ist, was nur übersetzt, was nie auf Hardware lief. Keine erfundenen Messwerte. Der Bau-Agent hat kein Board, alles auf Hardware testet Juan.
- **Fremder Code** nur mit verträglicher Lizenz, Name und Lizenz in `status-bauagent.md` notieren. Vom Original (gpath) wird nichts übernommen.
- **Einfach vor clever.** Kein Framework über Vite und TypeScript hinaus, keine Zustandsbibliothek, kein Backend.
- Deutsch in Doku und Oberfläche, Schweizer Schreibweise (ss statt ß), keine Gedankenstriche. Code und Bezeichner englisch.

## 4. Arbeitspakete

Reihenfolge: zuerst AP1, danach AP2 und AP3 parallel. AP1 ist die gemeinsame Wahrheit für beide Seiten.

### AP1 Protokoll-Referenz und Testvektoren (`protocol/`)

Zweck: Firmware und App dürfen das Protokoll nicht je für sich auslegen.

Muss:
- Python-Modul, das alle Pakete aus `ble-protokoll.md` kodiert und dekodiert: Info, Status, Control (Anfrage, Antwort, Ereignis), Raw.
- Testvektoren als JSON (`protocol/vectors/*.json`): pro Fall die Bytes als Hex und die dekodierten Felder. Abgedeckt sein müssen: jedes Kommando mit Antwort, Raw-Pakete mit 13 und 19 Samples, die Flags REPLAY, GAP, LAST, SAT, der Fall `t_off = 0xFF`, negative Rohwerte, der grösste und kleinste int16.
- `pytest`, das Kodieren und Dekodieren gegen die Vektoren prüft.

Abnahme: Tests grün. Jede Zahl in den Vektoren ist aus dem Protokoll herleitbar. Unklarheiten des Protokolls sind gemeldet.

### AP2 Funk-Test-Firmware (`firmware/ble_logger_test/`)

Wie der USB-Logger ein Wegwerf-Sketch für Tests, kein Produktcode und **nicht** die Hardware-Schicht (HAL). Die HAL baut der Hardware-Agent. Der Zugriff auf die IMU liegt deshalb in einer eigenen Datei hinter Funktionen mit den HAL-Namen aus `docs/shared/schnittstellen.md` (`hal_imu_start`, `hal_time_us` usw.), damit er später ersetzt werden kann.

Plattform: Arduino, Paket "Seeed nRF52 Boards" (nicht mbed), Bluefruit, FQBN `Seeeduino:nrf52:xiaonRF52840Sense`.

Muss:
- Dienst und Characteristics nach Protokoll: Info, Control, Status, Raw.
- Kommandos PING, SET_TIME, START_SET, STOP_SET, END_SESSION, STREAM_START, STREAM_STOP, IDENTIFY, REBOOT. Alle anderen antworten mit Status 5 (nicht unterstützt) laut Protokoll Kap. 4.
- Zustände IDLE, SET, PAUSE wie im Protokoll, `sample_index` lückenlos, Einschwing-Samples verworfen.
- Raw-Pakete mit Kopf nach Protokoll, Paketgrösse aus der ausgehandelten MTU.
- Ringpuffer mit Nachliefern ab `ab_index` (STREAM_START) nach Protokoll. Verlorene Samples werden mit GAP gemeldet, nie verschwiegen.
- Zeitbasis über RTC2 wie im USB-Logger. `micros()` hat in diesem Paket rund 1 ms Raster und ist ungeeignet.
- Erste Aktion in `setup()`: `VBAT_ENABLE` als Ausgang auf LOW (Regel des Hardware-Agenten).
- `device_id` im Info-Paket aus der eindeutigen Kennung des Chips (FICR DEVICEID), dieselbe Kennung in der Zeile `#H` der USB-Ausgabe.
- Solange USB angeschlossen ist, läuft die Ausgabe im Logger-Textformat parallel weiter. So lässt sich derselbe Satz über Funk und über Kabel vergleichen.

Bekannte Tatsachen vom echten Board, die einzuhalten sind:
- Die echte Abtastrate liegt bei 428 Hz statt 416 Hz. Im Info-Paket steht die Nennrate, die Zeitstempel müssen stimmen.
- Der Kreisel klemmt bei Rohwert 32764. Als Anschlag (Flag SAT) gilt jeder Betrag ab 32700.
- Abfrage per Polling ist für diese Test-Firmware zulässig. Wer den Sensor-FIFO nutzt, darf, muss aber nicht.

Akkubetrieb: Der Hardware-Agent hat den Punkt P0.14 bewertet (`docs/01_hardware/firmware-hal.md` Kap. 2): Risiko klein, keine eigene Variant-Datei, P0.14 bleibt die erste Anweisung in `setup()`. Die Reihenfolge beim Start soll der Tabelle in Kap. 1 jenes Dokuments folgen (P0.14 LOW, IMU-Speisung P1.08 HIGH mit hoher Treiberstärke, `Wire1` mit 400 kHz, RTC2). Akkuspannung und Laden sind HAL-Sache: `batt_mv` im Status meldet 0. In `caps` sind nur die Bits gesetzt, die wirklich umgesetzt sind.

Abnahme durch den Bau-Agenten: übersetzt mit `arduino-cli` ohne Warnungen des eigenen Codes. Der Paketbau ist als reines C oder C++ ohne Arduino-Abhängigkeit geschrieben und läuft auf dem Rechner gegen die Vektoren aus AP1.
Abnahme durch Juan am Board: verbinden, 60 s bei 416 Hz streamen, `sample_index` lückenlos oder Lücken gemeldet, Vergleich mit der USB-Aufzeichnung desselben Satzes ergibt dieselben Rohwerte.

### AP3 Web-App (`web/`)

Statische Seite, Vite und TypeScript, Web Bluetooth. Zielgeräte: Chrome auf Android und Chrome auf dem Desktop (unter Linux mit `chrome://flags/#enable-experimental-web-platform-features`). iPhone geht nur über die App Bluefy und ist vorerst kein Ziel.

Muss:
- Verbinden über den Dienst aus dem Protokoll, Info und Status anzeigen (Firmware, Protokollversion, Zustand, MTU, Fehler).
- Satz starten und stoppen, Session beenden, IDENTIFY.
- Live-Anzeige der Rohdaten: Beschleunigung und Drehrate je drei Achsen, dazu Betrag der Beschleunigung. Anzeige darf ausdünnen, gespeichert wird jedes Sample.
- Verbindungsgüte sichtbar: Samples pro Sekunde, gemeldete Lücken, nachgelieferte Pakete, Anschlag.
- Nach Verbindungsabbruch wieder verbinden und ab dem letzten erhaltenen `sample_index` nachfordern, wie im Protokoll beschrieben.
- Export als Datei im Logger-Textformat (`#M`, `#I`, `#B`, Datenzeilen), damit `analysis/scripts/usb_check.py` und `usb_hub.py --datei` unverändert laufen. Zeitstempel aus den Paketen, nicht aus der Uhr des Handys. Felder für Name und Notiz der Aufnahme. Die `device_id` aus dem Info-Paket steht als `#M,device_id,<wert>` in jeder Datei: Kalibrierung und Abtastrate gelten pro Board, die Auswertung muss Aufnahmen dem richtigen Board zuordnen können.
- Schein-Sensor: ein in der App eingebautes Gerät, das dasselbe Protokoll spricht und Daten erzeugt (ruhig, bewegt, mit Lücke, mit Abbruch). Damit ist alles ohne Hardware testbar. Klar als Simulation gekennzeichnet.
- Tests mit `vitest`: Dekodierer gegen die Vektoren aus AP1, Wiederaufnahme nach Abbruch gegen den Schein-Sensor, Export gegen ein Beispiel, das `logio.py` liest.

Kann, nur wenn das Muss steht: geführte Abläufe wie in `usb_lagen.py` und `usb_hub.py` (Balken, Signalton, Zähler).

Nicht Teil des Auftrags: Auswertung, Konten, Speicherung in der Cloud, native App.

Bereitstellung: Web Bluetooth verlangt HTTPS oder `localhost`. Vorschlag GitHub Pages aus dem Repository (kostenlos, das Repository ist öffentlich). Das ist eine Einstellung am Repository und braucht Juans Zustimmung. Bis dahin läuft die App lokal.

Abnahme durch den Bau-Agenten: `npm run build` und `npm test` grün, Bedienung gegen den Schein-Sensor vollständig möglich.
Abnahme durch Juan: mit dem Handy verbinden, Satz aufnehmen, Datei exportieren, `usb_check.py` liest sie.

## 5. Berichten

`docs/02_software/status-bauagent.md`, nach jeder Sitzung nachführen: erledigt, offen, blockiert, nächster Schritt, Fragen zum Protokoll, fremder Code mit Lizenz. Der Software-Agent liest diese Datei und die Pull Requests.

## 6. Offen bei Juan

- Android oder iPhone als Testgerät?
- GitHub Pages für die Web-App einschalten, ja oder nein?
- Lizenz für das Repository.
