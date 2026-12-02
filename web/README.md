# VBT Rohdaten, Web-App

Test-App für den Funk-Logger (BLE-Protokoll v0.2, `protocol/`). Sie verbindet sich mit dem
Sensor, nimmt Sätze lückenlos auf, zeigt die Rohdaten an und exportiert sie im Textformat
des USB-Loggers. Sie wertet nichts aus: keine Geschwindigkeit, keine Wiederholungen.

Ein Schein-Sensor (Simulation) ist eingebaut. Damit lässt sich die ganze Bedienung ohne
Hardware durchspielen. Alles, was aus dem Schein-Sensor stammt, ist als Simulation
gekennzeichnet: Banner in der Oberfläche, Markierung in der Aufnahmeliste und im Export
(`#M,simulation,ja`, Dateiname beginnt mit `sim_`).

## Starten

Voraussetzung: Node.js 20.19 oder ab 22.12 (Vorgabe von Vite 8).

```
cd web
npm install
npm run dev
```

Vite zeigt die Adresse an (Standard `http://localhost:5173`). Web Bluetooth läuft nur in einem
sicheren Kontext, also über `https://` oder `http://localhost`. Für den Test auf dem Telefon
muss die App deshalb über HTTPS ausgeliefert werden, oder man leitet den Port per
`chrome://inspect` (Port-Weiterleitung) vom Rechner auf das Telefon um, dann gilt sie dort
als `localhost`.

Browser: Chrome auf Android oder Chrome/Edge auf dem Desktop. Firefox und Safari kennen
Web Bluetooth nicht; der Schein-Sensor funktioniert dort trotzdem. Unter Linux muss in Chrome
eventuell `chrome://flags/#enable-experimental-web-platform-features` eingeschaltet sein.

## Bauen

```
npm run build      # prüft die Typen (tsc, strict) und baut nach dist/
npm run preview    # liefert dist/ lokal aus
```

`vite.config.ts` setzt `base: './'`. Der Inhalt von `dist/` lässt sich deshalb aus jedem
Unterverzeichnis eines Webservers ausliefern.

## Tests

```
npm test                 # vitest, alle Tests
npm run typecheck        # tsc --noEmit
```

Drei Testdateien:

- `test/codec.test.ts` liest alle Testvektoren aus `protocol/testvectors/*.json` von der
  Platte und prüft Dekodieren, Kodieren und die ungültigen Fälle.
- `test/resume.test.ts` prüft gegen den Schein-Sensor: Abbruch und Wiederaufnahme ab
  `zuletzt empfangener Index + 1` (W2), Abbruch länger als der Puffer (GAP), Neustart des
  Sensors, Lücken in der HAL, kleine MTU, Befehle und Fehlercodes.
- `test/export.test.ts` erzeugt das Beispiel `test/fixtures/sim_20261202T150000Z_beispiel.log`
  und vergleicht es Zeichen für Zeichen mit der Datei im Repo.

Mit dem echten Python-Leser prüfen (liest das Beispiel mit `analysis/vbt/logio.py`):

```
VBT_PYTHON=<pfad zu python mit numpy> npm test
```

Ohne `VBT_PYTHON` wird dieser eine Test übersprungen. Unter PowerShell:
`$env:VBT_PYTHON = '...\.venv\Scripts\python.exe'; npm test`.

Das Beispiel neu schreiben, wenn sich der Export absichtlich ändert:

```
VBT_UPDATE_FIXTURE=1 npx vitest run test/export.test.ts
```

Von Hand mit den Werkzeugen aus `analysis/` (aus dem Ordner `analysis/` heraus):

```
python scripts/usb_check.py ../web/test/fixtures/sim_20261202T150000Z_beispiel.log
python scripts/usb_hub.py --datei ../web/test/fixtures/sim_20261202T150000Z_beispiel.log --ohne-kal
```

Weil der Schein-Sensor keine Ruhephasen kennt, melden beide Werkzeuge beim Beispiel, dass
sie keine Wiederholungen bzw. keinen Hub auswerten können. Gelesen wird die Datei trotzdem
vollständig.

## Aufbau

| Ordner | Inhalt |
| --- | --- |
| `src/protocol/` | Kodieren und Dekodieren aller Nachrichten, gleiche Regeln wie `protocol/vbtproto.py` |
| `src/link/` | Schnittstelle zum Sensor: Web Bluetooth und Schein-Verbindung |
| `src/mock/` | Schein-Sensor mit Ringpuffer, Nachlieferung, GAP, LAST, Szenarien |
| `src/session/` | Aufnahme der Sätze, Wiederverbinden, Zeitbasis |
| `src/export/` | Export im Textformat des USB-Loggers |
| `src/ui/` | Oberfläche (einfaches DOM, Anzeige auf Canvas) |
| `test/` | vitest-Tests und das Export-Beispiel |
| `scripts/check_export.py` | liest eine Exportdatei mit `logio.py` und gibt das Ergebnis als JSON aus |

## Schein-Sensor

Szenarien:

- **ruhig**: liegt still, nur Rauschen und Schwerkraft.
- **bewegt**: hebt und senkt sich, ab und zu ein kurzer Schlag bis an den Anschlag (SAT).
- **mit Lücke**: wie bewegt, dazu verliert der Sensor alle 2000 Samples 37 Stück (GAP).
- **mit Abbruch**: wie bewegt, die Verbindung fällt nach 5 s für 3 s und nach 20 s für 15 s
  aus. Der zweite Ausfall ist länger als der Puffer, es entsteht eine gemeldete Lücke.

Einstellbar sind MTU (bestimmt die Samples pro Paket) und Startwert. Gleicher Startwert und
gleiche Bedienung ergeben die gleichen Daten. Die echte Rate des Schein-Sensors ist wie beim
gemessenen Board 428.06 Hz statt nominal 416 Hz, der Zeitgeber tickt mit 32768 Hz, und
`t_us` läuft während eines Satzes über 2^32.

## Export

Eine Datei pro Satz, Name `[sim_]JJJJMMTTTHHMMSSZ_<name>.log` (Startzeit in UTC). Das Format
ist das des USB-Loggers, wie es `analysis/vbt/logio.py` liest:

- `#M,<schlüssel>,<wert>`: Kopfangaben, unter anderem `name`, `note`, `simulation`,
  `device_id`, `firmware`, `boot_count`, `set_id`, `att_mtu`, Zählerstände zu Lücken und
  Nachlieferung, `zeitbasis`.
- `#I,0,<name>,<odr>,<g/LSB>,<dps/LSB>`: ein Datenstrom mit sechs Achsen.
  Die Kopfzeile `#M,achsen` sagt, welche Achsen das sind: bei `hw_rev` 0 (Test-Firmware aus
  AP2, ohne Achsentabelle) die Achsen des Chips wie beim USB-Logger, sonst die
  Gehäuse-Achsen nach Protokoll.
- `#B,0,<seq>,<t_us>,1,<flags>` gefolgt von einer Zeile `ax,ay,az,gx,gy,gz`: ein Block pro
  Sample. `seq` ist der `sample_index` des Sensors, `t_us` die Zeit des Samples.
- `#D,luecke,ab=<index>,anzahl=<n>,gemeldet=ja|nein`: eine Zeile pro Lücke. `logio.py`
  übernimmt sie als Notiz.

Bits in `flags` (Festlegung dieser App, nicht Teil des BLE-Protokolls):

| Bit | Bedeutung |
| --- | --- |
| 1 | Sample kam nachgeliefert (REPLAY) |
| 2 | vor diesem Sample fehlen Samples (Lücke) |
| 8 | Paket hatte das Flag SAT (Anschlag) |

Die Datei ist reines ASCII. Umlaute in Name und Notiz werden umgeschrieben (ä wird ae),
weil `logio.py` die Datei mit der Systemkodierung öffnet.

### Zeitbasis

Die Zeitstempel stammen aus den Paketen, nicht aus der Uhr des Telefons. Jedes Paket mit
Zeit liefert einen Anker (Index, `t_us`). Zwischen zwei Ankern wird linear interpoliert,
vor dem ersten und nach dem letzten Anker mit der Rate aus einer Ausgleichsgeraden über alle
Anker fortgesetzt. Ein Block pro Sample ist nötig, weil `logio.py` innerhalb eines Blocks
mit der nominalen Rate (416 Hz) zurückrechnen würde, die echte Rate aber 428 Hz ist.
`t_us` wird über den Überlauf bei 2^32 hinweg fortgezählt und kann deshalb grösser als
2^32 werden.

Eine USB-Aufnahme desselben Satzes lässt sich mit
`firmware/ble_logger_test/tools/compare_logs.py` Sample für Sample gegen den Export prüfen
(liegt im Branch der Test-Firmware).

## Grenzen

- Web Bluetooth ist gebaut, aber nie gegen echte Hardware gelaufen.
- Ein neuer Satz gleich nach dem Stoppen kann abgelehnt werden: Der Sensor antwortet mit
  Status 4 (beschäftigt), solange der Rest des gestoppten Satzes noch unterwegs ist. Die App
  zeigt das an und wiederholt nicht von selbst. Noch einmal auf Start drücken genügt.
- Aufnahmen liegen nur im Speicher der Seite. Neu laden oder Schliessen des Tabs verwirft
  alles, was nicht exportiert ist. Die Seite warnt davor.
- Läuft der Tab im Hintergrund oder ist der Bildschirm aus, kann Chrome die Seite drosseln.
  Die App hält den Bildschirm wach (Wake Lock), wenn der Browser das erlaubt.
- Sehr lange Sätze belegen entsprechend Speicher (17 Byte pro Sample, beim Wachsen kurzzeitig das Doppelte).
