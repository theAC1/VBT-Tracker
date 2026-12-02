# VBT Rohdaten, Web-App

Test-App für den Funk-Logger (BLE-Protokoll v0.2, `protocol/`). Sie verbindet sich mit dem
Sensor, nimmt Sätze lückenlos auf, zeigt die Rohdaten an und exportiert sie im Textformat
des USB-Loggers. Sie wertet nichts aus: keine Geschwindigkeit, keine Wiederholungen.

Ein Schein-Sensor (Simulation) ist eingebaut. Damit lässt sich die ganze Bedienung ohne
Hardware durchspielen. Alles, was aus dem Schein-Sensor stammt, ist als Simulation
gekennzeichnet: Banner in der Oberfläche, Markierung in der Aufnahmeliste und im Export
(`#M,simulation,ja`, Dateiname beginnt mit `sim_`).

## Im Browser öffnen, ohne etwas zu installieren

Die App wird auf GitHub Pages ausgeliefert: https://theac1.github.io/VBT-Tracker/

Die Adresse ist HTTPS. Damit ist die Voraussetzung für Web Bluetooth auf dem Telefon (Chrome
auf Android) und auf dem Windows-Laptop (Chrome oder Edge) erfüllt. Gegen echte Hardware lief
es noch nie. Die Seite ist öffentlich, sie enthält nur die App. Aufnahmen werden nirgends
hochgeladen. Sie liegen nur im Speicher der Seite: vor dem Neuladen oder Schliessen
exportieren.

Ausgeliefert wird der Stand von `main`, durch `.github/workflows/pages.yml`. Der Workflow
läuft bei jeder Änderung auf `main` unter `web/`, an den Testvektoren oder an der
Workflow-Datei, und von Hand (Reiter "Actions", "Run workflow"). Zuerst laufen `npm test`
und `npm run build`, erst danach wird die neue Fassung ausgeliefert. In einem Pull Request
laufen nur Tests und Bau. Welcher Stand online ist, zeigt im Repository die Liste
"Deployments" unter `github-pages`. Der Test des Exports gegen `logio.py` läuft im Workflow
nicht mit (kein Python mit numpy eingerichtet), er läuft lokal mit `VBT_PYTHON`.

## Lokal starten

Voraussetzung: Node.js 20.19 oder ab 22.12 (Vorgabe von Vite 8).

```
cd web
npm install
npm run dev
```

Vite zeigt die Adresse an (Standard `http://localhost:5173`). Web Bluetooth läuft nur in einem
sicheren Kontext, also über `https://` oder `http://localhost`. Für den Test eines lokalen
Stands auf dem Telefon leitet man den Port per `chrome://inspect` (Port-Weiterleitung) vom
Rechner auf das Telefon um, dann gilt sie dort als `localhost`. Ohne lokalen Stand nimmt man
die Adresse auf GitHub Pages oben.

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

Vier Testdateien:

- `test/codec.test.ts` liest alle Testvektoren aus `protocol/testvectors/*.json` von der
  Platte und prüft Dekodieren, Kodieren und die ungültigen Fälle.
- `test/resume.test.ts` prüft gegen den Schein-Sensor: Abbruch und Wiederaufnahme ab
  `zuletzt empfangener Index + 1` (W2), Abbruch länger als der Puffer (GAP), Neustart des
  Sensors, Lücken in der HAL, kleine MTU, Befehle und Fehlercodes.
- `test/connection.test.ts` prüft, was beim Verbinden scheitern kann: STREAM_START nach dem
  Wiederverbinden abgelehnt, weil die MTU noch 23 ist (Schein-Sensor mit `mtuDelayMs`),
  Trennen während eines Verbindungsversuchs, Fehler nach dem GATT-Verbinden (mit Attrappen
  von Verbindung und Browser), GATT-Zugriffe nacheinander, Export-Stand eines Satzes.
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
python scripts/usb_hub.py --datei ../web/test/fixtures/sim_20261202T150000Z_beispiel.log --hub 0.5 --ohne-kal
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
gemessenen Board 428.06 Hz statt nominal 416 Hz, und der Zeitgeber tickt mit 32768 Hz.

Die MCU-Zeit des Schein-Sensors beginnt bei 4 290 000 000 us. `t_us` läuft deshalb rund 5 s
nach dem Erzeugen des Schein-Sensors (Klick auf "Schein-Sensor verbinden") über 2^32. Nur ein
Satz, der in diesem Moment läuft, sieht den Überlauf (so das Export-Beispiel). Ein später
gestarteter Satz erreicht den nächsten Überlauf erst nach weiteren 2^32 us, rund 71.6 Minuten.

Nur in den Tests einstellbar ist `mtuDelayMs`: Nach jedem Verbinden bleibt die MTU so lange
bei 23 und springt dann auf den eingestellten Wert. Info meldet in dieser Zeit 23, und
STREAM_START antwortet mit Status 6, wie bei der Test-Firmware, solange die MTU unter 31
liegt. Standard ist 0 (sofort der eingestellte Wert).

Bekannte Unterschiede zur Test-Firmware (bewusst so gelassen):

- Ringpuffer 5041 Samples, in der Firmware 4096.
- Nachgelieferte Pakete tragen nur alle 8 Samples einen Zeitanker (Index mod 8 = 7), die
  Firmware hat für (fast) jedes Sample eine Zeit.
- Kein Zeitlimit von 10 Minuten in PAUSE.
- Kein Zustand ERROR.
- Keine Warteschlange für Anfragen, also nie Status 4 wegen voller Warteschlange.
  Status 4 gibt es nur bei START_SET, solange der Rest des gestoppten Satzes unterwegs ist.
- Samples, die im Sensor direkt vor STOP_SET verloren gehen, zählen im Schein-Sensor zum
  Satz und ergeben ein leeres Paket mit LAST und GAP. In der Firmware zählen sie nicht.
- Nicht unterstützte Opcodes der Tabelle (SET_LOAD, IMU_CONFIG, REP_REPLAY und ähnliche)
  antworten wie in der Firmware mit Status 5, unabhängig von der Länge der Nutzlast.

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
| 8 | dieses Sample hat mindestens einen Rohwert mit Betrag ab 32700 (Regel F9, von der App pro Sample geprüft, unabhängig vom Flag SAT des Pakets) |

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
  zeigt das an und wiederholt START_SET nicht von selbst. Noch einmal auf Start drücken genügt.
- Wiederverbinden und Nachfordern: STREAM_START (nach dem Wiederverbinden und beim Start
  eines Satzes) wird bei Status 6, Status 4, fehlender Antwort oder GATT-Fehler etwa alle
  500 ms wiederholt, rund 10 s lang, jedes Mal ab dem dann nächsten erwarteten Index. Klappt
  es nicht, trennt die App und verbindet neu, ohne Ende, bis "Trennen" gedrückt wird. Ein
  "Verbunden" ohne laufenden Stream für einen unvollständigen Satz gibt es nicht. Solange
  der Rest eines Satzes nicht wieder fliesst, lehnt die App "Satz starten" ab, weil START_SET
  den Rest auf dem Sensor verwerfen würde.
- Scheitert das erste Verbinden (auch nach dem GATT-Verbinden, etwa beim Suchen des Dienstes),
  trennt die App und zeigt "Getrennt" mit dem Fehler. Sie verbindet dann nicht von selbst neu.
- Ohne unvollständigen Satz wird STREAM_START nach dem Verbinden nur einmal gesendet (nur
  live). Wird es abgelehnt, steht das im Protokoll. Daten gehen dabei keine verloren, der
  nächste Satz fordert seinen Stream selbst an.
- Alle Lese- und Schreibzugriffe auf GATT laufen nacheinander. Das ist nur gegen Attrappen
  geprüft, nie gegen Chrome mit echtem Sensor.
- Aufnahmen liegen nur im Speicher der Seite. Neu laden oder Schliessen des Tabs verwirft
  alles, was nicht exportiert ist. Die Seite warnt davor, solange ein Satz Samples hat, die in
  keinem Export stecken. Ein Export mitten im Satz deckt nur die Samples bis zu diesem
  Zeitpunkt ab, danach warnt die Seite wieder ("teilweise exportiert" in der Liste).
- "Session beenden" fragt nach, wenn der Rest des aktuellen Satzes noch fehlt: Der Sensor
  gibt seinen Puffer sofort frei, der Rest wäre verloren.
- Läuft der Tab im Hintergrund oder ist der Bildschirm aus, kann Chrome die Seite drosseln.
  Die App hält den Bildschirm wach (Wake Lock), solange der Sensor einen laufenden Satz meldet,
  egal ob der Satz in der App oder am Sensor gestartet wurde, und wenn der Browser das
  erlaubt. Der Browser gibt den Wake Lock frei, sobald die Seite verdeckt ist. Die App fragt
  wieder an, sobald sie sichtbar wird und der Satz noch läuft.
- Sehr lange Sätze belegen entsprechend Speicher (17 Byte pro Sample, beim Wachsen kurzzeitig das Doppelte).
