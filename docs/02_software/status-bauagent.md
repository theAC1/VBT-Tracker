# Status Bau-Agent

Stand 02.12.2026, nach Sitzung 3. Grundlage: `docs/02_software/auftrag-bauagent.md`. Repository: https://github.com/theAC1/VBT-Tracker (seit 02.12.2026 gemeinsam für Hardware und Software, vorher VBT-Tracker-Software).

## Erledigt

**AP1 Protokoll-Referenz und Testvektoren** (`protocol/`), Branch `bau/protokoll`, Pull Request gegen `main`.

- `protocol/vbtproto.py`: kodiert und dekodiert Info, Status, Control (Anfrage, Antwort, Ereignis) und Raw. Nur Standardbibliothek.
- `protocol/testvectors/*.json`: 92 gültige Vektoren (Info 6, Status 8, Control 53, Raw 25), 15 ungültige Pakete, dazu die UUIDs.
- `protocol/tests/`: 385 Tests, alle grün (Python 3.14.3, pytest 9.2.0, Windows).
- Abgedeckt nach Auftrag: jedes Kommando der Tabelle mit Anfrage und Antwort, jeder Statuswert 0 bis 7, Raw mit 13 und 19 Samples, die Flags REPLAY, GAP, LAST, SAT, `t_off = 0xFF`, negative Rohwerte, 32767 und -32768.
- Beschreibung von Format und Regeln: `protocol/README.md`.

### Was wie geprüft ist

| Aussage | Stand |
|---|---|
| Codec kodiert und dekodiert alle Vektoren | automatisch getestet (`test_vectors.py`) |
| Vektoren stimmen mit den Offset-Tabellen des Protokolls | automatisch getestet mit einer zweiten Lesart ohne den Codec (`test_layout.py`), dazu 13 von Hand hergeleitete Pakete |
| Regeln der Raw-Vektoren und Rechnungen in den Beschreibungen | automatisch getestet |
| Gegenrechnung durch andere Modelle | zwei Wegwerf-Dekodierer, nur nach dem Protokoll geschrieben, über alle Vektoren gelaufen. Nicht im Repo, nicht Teil der Tests |
| Firmware in C++, Web-App in TypeScript | bauen auf denselben Vektoren auf, siehe AP2 und AP3 unten |
| Hardware | **nichts lief auf Hardware.** Alle Daten sind synthetisch |

Nur unter Windows gelaufen. Linux und ältere Python-Versionen sind nicht ausprobiert, der Code verwendet nichts, was Python 3.10 nicht kennt.

### Unabhängige Prüfung in dieser Sitzung

Auf Wunsch von Juan liefen drei weitere Modelle mit, jedes ohne meinen Code als Vorlage:

- Claude Sonnet schrieb `tests/test_layout.py` nur aus dem Protokoll und den JSON-Dateien. Keine Abweichung.
- Claude Opus prüfte Code und Vektoren mit einem eigenen Dekodierer. Bytes ohne Abweichung. Gefunden und behoben: vier Raw-Vektoren mit `t_us` zum falschen Sample, ein Status-Vektor ohne das Flag "Puffer überschrieben", ein Rechenfehler in `status_max_values`, zwei kleine Fehler im Codec (falsche Fehlerart bei zu grossem float, Absturz der Kommandozeile bei kaputtem Hex).
- Gemini 4 Neon rechnete alle Vektoren mit einem eigenen Dekodierer nach: 1541 Feldvergleiche über 92 Vektoren. Abweichung nur bei drei Paketen, deren Behandlung das Protokoll offen lässt (F10, F13). Dazu ungenaue Beschreibungstexte und fehlende Annahme-Marken, behoben.

Die Fragenliste unten enthält, was die drei zusätzlich gefunden haben.

**AP2 Funk-Test-Firmware** (`firmware/ble_logger_test/`), Branch `bau/firmware-ble`, Pull Request gegen `main`. Der Branch baut auf `bau/protokoll` auf, weil die Tests die Vektoren und den Codec aus AP1 brauchen.

- `vbt_packet`, `vbt_core`, `vbt_cadence`, `vbt_reqq`: Paketbau, Zustände, Kommandos, Ringpuffer mit Nachliefern, Erkennung verlorener Samples, Warteschlange der Anfragen. Reines C++ ohne Arduino.
- `hal.h` und `hal_xiao_test.cpp`: Naht zur Hardware und ihre Test-Umsetzung (IMU über I2C und Zeit über RTC2 wie im USB-Logger).
- `ble_logger_test.ino`: Bluetooth mit Bluefruit, USB-Ausgabe im Logger-Textformat, LEDs.
- `tests/`: 497 Tests auf dem Rechner. `tools/compare_logs.py` vergleicht eine USB-Aufnahme mit dem Export der Web-App.
- Beschreibung, Abnahme am Board und Grenzen: `firmware/ble_logger_test/README.md`.

| Aussage | Stand |
|---|---|
| Paketbau in C++ erzeugt die Bytes der Vektoren aus AP1 | automatisch getestet (`test_packet.py`) |
| Zustände, jedes Kommando in jedem Zustand, Nachliefern, Lücken, MTU, Überlauf der Zeit, 60 s bei 428 Hz | automatisch getestet (`test_core.py`), dekodiert mit dem Codec aus AP1 |
| Warteschlange der Anfragen: Reihenfolge, Grenze für "beschäftigt", Zuordnung zur Verbindung | automatisch getestet (`test_reqq.py`). Dass sich die Tasks auf dem Board dabei nicht stören, sichern kritische Abschnitte im Sketch, das ist nicht testbar |
| Erkennung verlorener Samples beim Polling | automatisch getestet gegen ein simuliertes Board (`test_cadence.py`). Die Laufzeiten im Modell sind Annahmen |
| Sketch mit Bluetooth, USB und HAL | nur übersetzt: `arduino-cli` 1.6.0, Seeeduino:nrf52 1.1.13, `--warnings all`, keine Warnung im eigenen Code. 129332 Byte Flash (15 %), 87328 Byte RAM (36 %) |
| Funk, MTU, Verbindungsparameter, USB-Ausgabe, LEDs, Zähler im Flash, Zeitverhalten von `loop()` | **lief nie auf Hardware** |

### Unabhängige Prüfung von AP2

Drei Modelle haben die Firmware gelesen, jedes mit einem eigenen Schwerpunkt. Keines hatte ein Board.

- Gemini 4 Neon las den Sketch gegen den Quelltext von Bluefruit und die Kopfdateien des SoftDevice. Gefunden und behoben: Das USB-Kommando `S` schlug immer fehl (Nutzdaten ein Byte zu kurz). Die MTU kam aus einem Objekt, das Bluefruit beim Abbruch in einem anderen Task löscht. Der Sensor wartete nur auf die MTU-Anfrage der Gegenseite, jetzt fragt er nach 1 s selbst. Anfragen von Control wurden ohne Schutz zwischen zwei Tasks geteilt. Der Status kam nach dem letzten Raw-Paket statt davor. REBOOT trennte die Verbindung nicht sauber. Nur beschrieben, nicht geändert: Kopplung über das Betriebssystem (README).
- Claude Opus prüfte Kern und Zustandsmaschine gegen das Protokoll. Gefunden und behoben: START_SET aus PAUSE verwarf den noch nicht gesendeten Rest des gestoppten Satzes ohne Meldung (jetzt V19). Ein STREAM_START hinter dem Satzende bekam kein LAST (V13). Bei mehreren Samples auf einmal trug ein Paket eine gerechnete statt einer gemessenen Zeit (V10). Die Warteschlange der Anfragen konnte eine Anfrage der nächsten Verbindung verwerfen (V18).
- Claude Sonnet prüfte USB-Ausgabe, Erkennung verlorener Samples und die Tests. Gefunden und behoben: `X` beendete die Session und nahm der App den Rest des Satzes. Zähler in `#D,stop` liefen über mehrere Sätze. Ein Stempel nach einer Unterbrechung der Abfrage erfand Verluste. Das Vergleichswerkzeug verschwieg Samples ausserhalb des gemeinsamen Bereichs. Bewusst gelassen und im README beschrieben: USB-Ausgabe ohne `#T` und mit LF, ein zurückgehaltenes Sample am Satzende fällt weg, Grenzen bei langen Unterbrechungen.
- Gemini 4 Neon las den korrigierten Bluetooth-Teil ein zweites Mal und fand acht weitere Punkte, alle in den neuen Stellen. Behoben: Die eigene MTU-Anfrage konnte die Antwort an eine Gegenseite mit kleinerer MTU verhindern, die Verbindung wäre 30 s gehangen. Eine Absage auf die eigene Anfrage wurde als MTU gelesen. Anfragen einer Verbindung, die `loop()` nie gesehen hat, blieben liegen. Das Warten auf die MTU-Antwort lief nach der Uhr statt nach dem Ereignis. Eine Meldung zur Paketlänge nach einem Wechsel des PHY galt als ausgehandelt. Ein Zeitablauf der Gegenseite liess die Verbindung tot stehen. Nach dem Start der IMU (50 ms) wurde mit einem alten Stand der Verbindung gesendet. `#D,stop` konnte fehlen oder alte Zahlen tragen. Als richtig bestätigt: Ereignis-Callback und Feldnamen, kritische Abschnitte, Reihenfolge der Callbacks, REBOOT, USB-Kommandos, UUIDs.
- Gemini 4 Neon las auch diese Korrekturen gegen (dritter Durchgang): alle acht bestätigt, kein Hindernis für die Abnahme gefunden, zwei kleinere Punkte behoben (die Wiederholfrist für abgelehnte Notifications galt für Antwort und Status gemeinsam, `#D,stop` fehlte, wenn ein Satz im selben Durchlauf von `loop()` begann und endete). Diese zwei letzten Änderungen und der Nachtrag zum Auftrag (`device_id` in `#H`, Reihenfolge beim Start) sind nur übersetzt.
- Vor dem Zusammenführen prüfte Claude Opus AP1 und AP2 gegen den Auftrag: Umfang, jede Muss-Zeile, Tests selbst ausgeführt (385 und 497), Sketch selbst übersetzt, Aussagen in README und Statusbericht gegen den Code. Kein Hindernis. Sieben ungenaue Stellen in README und Statusbericht, behoben.

Alle Befunde stammen aus dem Lesen von Quelltext und aus Modellrechnungen. Ob der Bluetooth-Teil am Board so läuft, zeigt erst die Abnahme.

**AP3 Web-App** (`web/`), Branch `bau/web`, Pull Request gegen `main`. Gebaut von Claude Opus als Unterauftrag, von mir geprüft und an das Verhalten der Firmware angeglichen.

- Verbinden über Web Bluetooth, Info und Status, Satz starten und stoppen, Session beenden, IDENTIFY, Live-Anzeige, Verbindungsgüte, Wiederverbinden mit Nachfordern, Export im Logger-Textformat, Schein-Sensor mit vier Szenarien.
- Beschreibung und Grenzen: `web/README.md`.

| Aussage | Stand |
|---|---|
| Dekodierer in TypeScript gegen die Vektoren aus AP1 | automatisch getestet (vitest) |
| Wiederaufnahme nach Abbruch, Lücken, Nachliefern gegen den Schein-Sensor | automatisch getestet (vitest) |
| Export wird von `analysis/vbt/logio.py` gelesen | automatisch getestet, wenn Python mit numpy da ist (`VBT_PYTHON`) |
| Verbindungsaufbau: Abbruch in jeder Phase, Trennen während eines Versuchs, Reihenfolge der GATT-Zugriffe | automatisch getestet gegen eine nachgebildete Verbindung (`connection.test.ts`), nicht gegen einen Browser |
| `npm run build`, `npm test` | grün: 243 Tests (Windows) |
| Bedienung gegen den Schein-Sensor | von Hand im Browser am Rechner durchgespielt, Stand vor den Korrekturen aus der Prüfung. Wake Lock, Warnung beim Schliessen und Rückfrage vor "Session beenden" sind danach nicht mehr im Browser geöffnet worden |
| Web Bluetooth gegen ein echtes Gerät, Chrome auf Android | **lief nie auf Hardware** |

### Unabhängige Prüfung von AP3

Vor dem Zusammenführen prüfte Claude Sonnet die App gegen Auftrag, Protokoll und Firmware. Umfang, Abhängigkeiten, Tests und Bau waren in Ordnung. Ein Hindernis: Wurde STREAM_START nach dem Wiederverbinden einmal abgelehnt (zum Beispiel, weil die MTU noch 23 war), versuchte die App es nie wieder, zeigte "Verbunden" und bekam keine Daten mehr. Ein neuer Satz hätte dann den Rest im Sensor verworfen. Die Tests fanden das nicht, weil der Schein-Sensor eine feste MTU hatte.

Behoben von Claude Opus, Diff von mir gelesen, Tests und Bau von mir ausgeführt: STREAM_START wird rund 10 s lang wiederholt, danach trennt die App und verbindet neu. Solange ein Satz nicht wieder abgeholt wird, startet kein neuer. Dazu behoben: halb aufgebaute Verbindungen blieben offen, "Trennen" während eines Versuchs wirkte nicht, GATT-Zugriffe konnten sich überschneiden, die Warnung beim Schliessen galt nach einem Export mitten im Satz nicht mehr, "Session beenden" verwarf ohne Rückfrage den Rest, der Wake Lock kam nach dem Verdecken der Seite nicht wieder. Der Schein-Sensor kann jetzt mit MTU 23 beginnen. Seine bekannten Unterschiede zur Firmware stehen in `web/README.md`. Diese Korrekturen hat kein drittes Modell mehr gelesen.

Der Schein-Sensor und die Firmware sind zwei getrennte Umsetzungen derselben Lesarten. Dass sie sich gleich verhalten, ist nur dort belegt, wo beide Seiten denselben Fall testen (Antworten nach Zustand, leeres LAST, Warten nach V19, Lücken, MTU). Gegeneinander liefen sie nie.

### Nachtrag zum Auftrag vom 02.12.2026

Der Auftrag auf `main` wurde während der Arbeit ergänzt (Commits `2730e3b`, `71edebf`). Umgesetzt:

- `device_id` im Info-Paket kommt aus FICR DEVICEID (untere 32 Bit), dieselbe Kennung steht jetzt in der Zeile `#H` der USB-Ausgabe. Der Export der App schreibt sie als `#M,device_id,0x...`, ein Test prüft das.
- Reihenfolge beim Start: P0.14 LOW, IMU-Speisung P1.08 HIGH mit hoher Treiberstärke, `Wire1` mit 400 kHz, RTC2. Ich habe nur die Reihenfolge aus dem Auftrag umgesetzt. `docs/01_hardware/firmware-hal.md` liegt nicht im Repo, die Tabelle selbst habe ich nicht gelesen.

### GitHub Pages für die Web-App (Sitzung 3)

Juan hat am 02.12.2026 zugestimmt. Die App wird aus `main` gebaut und unter https://theac1.github.io/VBT-Tracker/ ausgeliefert.

- `.github/workflows/pages.yml`: `npm ci`, `npm test`, `npm run build`, dann Auslieferung von `web/dist`. Läuft auf `main` bei Änderungen unter `web/`, an `protocol/testvectors/` oder an der Workflow-Datei, und von Hand. Ausgeliefert wird nur von `main`. In einem Pull Request laufen nur Tests und Bau.
- Die Datei liegt ausserhalb des Arbeitsbereichs aus dem Auftrag (Kap. 3). GitHub liest Workflows nur aus `.github/workflows/`, anders geht es nicht. Sonst ist nichts ausserhalb des Arbeitsbereichs angefasst.
- Einstellung am Repository: Pages eingeschaltet, Quelle "GitHub Actions". Keine Kosten, das Repository ist öffentlich. Rückgängig: Settings, Pages, "Unpublish site", und die Workflow-Datei löschen.
- Der Test des Exports gegen `logio.py` läuft im Workflow nicht mit (kein Python mit numpy eingerichtet).

| Aussage | Stand |
|---|---|
| Tests und Bau im Workflow | im Pull Request gelaufen, Ergebnis steht dort |
| Auslieferung, Adresse antwortet, die Seite lädt ihre Dateien | beim Schreiben offen: Ausgeliefert wird erst von `main` aus. Das Ergebnis steht im Pull Request und im nächsten Stand dieser Datei |
| Web Bluetooth von dieser Adresse aus, Chrome auf Android und Windows | **lief nie auf Hardware** |

## Offen

- Abnahme am Board durch Juan: AP2 nach `firmware/ble_logger_test/README.md`, AP3 nach `web/README.md`. Juan hat am 02.12.2026 gemeldet, dass er damit beginnt.
- Die Kann-Punkte aus AP3 (geführte Abläufe) sind nicht gebaut.

## Blockiert

- **`docs/shared/schnittstellen.md` fehlt im Repo.** Die Namen in `firmware/ble_logger_test/hal.h` sind darum geraten, bekannt waren nur `hal_imu_start` und `hal_time_us` aus dem Auftrag. Es fehlt auch die Achsentabelle (H3), siehe W5. Dasselbe gilt für `docs/shared/uebergaben.md` (Punkt P0.14).
- Kein Board: Alles auf Hardware testet Juan.

## Nächster Schritt

1. Die drei Pull Requests sind auf Auftrag von Juan vom Bau-Agenten geprüft und am 02.12.2026 zusammengeführt. Die Fragen unten beantwortet der Software-Agent.
2. Juan flasht die Test-Firmware und meldet, was am Board anders läuft als beschrieben. Ich rechne mit Fehlern im Bluetooth-Teil, der ist nur übersetzt.
3. Mit `schnittstellen.md` passe ich `hal.h` an die echten Namen an.

## Offen bei Juan

- Testgeräte, entschieden am 02.12.2026: vorerst Android und Windows-Laptop, kein iPhone. Dafür ist gebaut (Chrome auf Android, Chrome oder Edge auf Windows).
- GitHub Pages, entschieden am 02.12.2026: ja. Eingeschaltet, siehe oben.
- Lizenz, entschieden am 02.12.2026: vorerst keine offene Lizenz. Das Repository ist öffentlich lesbar. Ohne Lizenz räumt es niemandem das Recht ein, den Inhalt weiterzuverwenden (nicht rechtlich geprüft). Eine Lizenzdatei gibt es darum nicht.

## Widersprüche zwischen Auftrag und Protokoll

Nach der Regel im Auftrag gilt das Protokoll.

| Nr. | Auftrag | Protokoll | Umgesetzt |
|---|---|---|---|
| W1 | AP1: Vektoren unter `protocol/vectors/` | Kap. 8 und `architektur.md` Kap. 3: `/protocol/testvectors` | `protocol/testvectors/` |
| W2 | AP3: nachfordern "ab dem letzten erhaltenen `sample_index`" | Kap. 6: STREAM_START "mit dem nächsten erwarteten Index" | App: letzter erhaltener Index plus 1 |
| W3 | AP2: "Alle anderen antworten mit Status 5" | Kap. 4.3 trennt 1 (unbekannter Opcode) und 5 (nicht unterstützt) | Opcodes aus der Tabelle, die die Test-Firmware nicht kann: 5. Opcodes, die nicht in der Tabelle stehen: 1 |
| W4 | AP2 nennt IMU_CONFIG und EVT_BUTTON nicht | beide sind im Protokoll Phase M1 | IMU_CONFIG antwortet 5, die Firmware läuft fest mit 416 Hz. Keine Tasten-Ereignisse, das blosse Board hat keinen Taster |
| W5 | AP2: IMU wie im USB-Logger, also Achsen des Chips | Kap. 1 und 4.4: Rohdaten in Gehäuse-Achsen nach der Tabelle der HAL (H3) | **Hier gilt nicht das Protokoll:** Die Tabelle fehlt, die Test-Firmware sendet Chip-Achsen und meldet `hw_rev` 0. Der Export der App schreibt bei `hw_rev` 0 "Chip-Achsen" in den Kopf |
| W6 | AP2: Ausgabe im Logger-Textformat läuft über USB parallel weiter | Der USB-Logger zählt in `#B` die Samples seit dem Einschalten | In `#B` steht der `sample_index` des Satzes, sonst liessen sich Funk und Kabel nicht Sample für Sample vergleichen. `#H` kommt auch während eines Satzes |

## Fragen zum Protokoll

Jede Zeile ist eine Lücke oder Mehrdeutigkeit in `ble-protokoll.md` v0.2. Bis zur Antwort gilt die Lesart in der letzten Spalte. Sie steht im Code und in den Vektoren als Annahme mit derselben Nummer (`assumptions`, auch W und V).

### Paketaufbau (betrifft Codec und Vektoren)

| Nr. | Stelle | Frage | Annahme bis zur Antwort |
|---|---|---|---|
| F2 | 4.3 | Nutzdaten der Antworten sind nur für PING und IMU_CONFIG beschrieben. Wie ist die Antwort auf IMU_CONFIG aufgebaut? Tragen Fehlerantworten Nutzdaten? | Antwort auf IMU_CONFIG wie die Anfrage (u16, u8, reserviert, u16). Alle anderen Antworten und alle Fehlerantworten ohne Nutzdaten |
| F3 | 4.3 | Antwort und Ereignis kommen über dasselbe Notify. Sendet die App eine Anfrage mit Opcode ab 0x80, sieht die Antwort mit Status 1 wie ein Ereignis aus (`high_opcode_rsp`) | Ein Notify mit Opcode ab 0x80 ist immer ein Ereignis. Die App sendet nie Opcodes ab 0x80. Die Test-Firmware und der Schein-Sensor beantworten solche Anfragen nicht. Vorschlag: so im Protokoll festhalten |
| F4 | 4.3, 8 | Was gilt bei Nutzdaten mit falscher Länge? | Zu kurz: Status 2. Zu lang: überzählige Bytes werden ignoriert (Kap. 8) |
| F5 | 4.3 | PING: Die Antwort ist ein Byte länger als die Anfrage. Bei Nutzdaten über MTU minus 6 passt das Echo nicht in eine Notification | Status 2 ohne Nutzdaten, wenn das Echo nicht passt |
| F6 | 4.3 | Nutzdaten von CAL_WRITE und CAL_READ sind nicht festgelegt. Bei IDENTIFY und ENTER_DFU fehlt die Angabe "keine" | Vektoren ohne Nutzdaten |
| F7 | 4.4 | Was steht in `t_us`, wenn `t_off = 0xFF`? | Sender schreibt 0, Empfänger ignoriert den Wert |
| F8 | 4.4 | Wie meldet der Sensor LAST, wenn beim STOP_SET schon alle Samples gesendet sind? Ist `n = 0` zulässig? | Leeres Paket mit LAST: `n = 0`, `t_off = 0xFF`, `sample_index` = Anzahl Samples des Satzes |
| F9 | 4.4 | Ab welchem Wert gilt ein Sample als am Anschlag (SAT)? Im Protokoll steht keine Zahl, nur im Auftrag (Betrag ab 32700). Gilt das auch für die Beschleunigung? | Betrag ab 32700 auf jeder der sechs Achsen. Dazu unten eine Beobachtung |
| F10 | 4.4 | `t_off` zwischen `n` und 0xFE ist nicht definiert | Die Samples gelten, das Paket trägt keine Zeit. Ein Sender erzeugt das nie. Gegenmeinung aus der Prüfung: ganzes Paket verwerfen |
| F11 | 4.2 | `idx_head` und `idx_tail`: Ist "neuestes Sample" einschliesslich gemeint? Was steht bei leerem Puffer? Was genau heisst Bit 5 "Puffer überschrieben"? | Beide einschliesslich, Anzahl = head minus tail plus 1. Leerer Puffer: beide 0, von "ein Sample" nur über den Zustand zu unterscheiden. Bit 5 ist gesetzt, sobald `idx_tail` grösser als 0 ist |
| F12 | 4.2 | Die Werte von `error` ausser 0 sind nicht festgelegt | Der Codec reicht die Zahl durch. Die Test-Firmware meldet 1 (IMU beim Start nicht gefunden) und 2 (IMU liess sich nicht starten) |
| F13 | 4.4, 8 | Ein Raw-Paket mit unbekanntem Typ und weniger als 16 Byte: übergehen oder als Fehler zählen? | Übergehen. Der Typ wird vor der Länge geprüft |
| F14 | 4.3 | `last_dag`: Der Name sagt Dekagramm (10 g), der Text sagt "Last in 0,1 kg" (100 g) | Es gilt der Text: 100,0 kg ist 1000. Der Name bleibt wie im Protokoll |

### Verhalten (umgesetzt in der Test-Firmware und im Schein-Sensor der App)

| Nr. | Stelle | Frage | Umgesetzte Lesart |
|---|---|---|---|
| V1 | 5, 4.3 | START_SET aus PAUSE: Der Index beginnt wieder bei 0, STREAM_START hat kein `set_id`. Was geschieht mit dem Puffer des alten Satzes? | START_SET verwirft ihn. STREAM_START meint immer den laufenden oder letzten Satz |
| V2 | 4.3 | STREAM_START in IDLE, mit `ab_index` hinter dem neuesten Sample, oder bei schon laufendem Stream | In jedem Zustand erlaubt. In IDLE gibt es nichts nachzuliefern. Ein Index hinter dem neuesten heisst nur live. Ein zweites STREAM_START setzt neu auf |
| V3 | 4.4, 6 | Für welche Pakete gilt REPLAY, wie geht Nachlieferung in live über, steht LAST auch bei der Nachlieferung? | REPLAY für alle Samples, die beim STREAM_START schon im Puffer lagen. Das letzte solche Paket endet an dieser Grenze, danach live ohne Doppel. LAST steht an dem Paket mit dem letzten Sample, auch nachgeliefert |
| V4 | 6 | Bleibt der Stream über einen Verbindungsabbruch aktiv? | Nein. Die App sendet nach dem Verbinden STREAM_START neu |
| V5 | 4.3 | REBOOT und END_SESSION: zuerst antworten oder zuerst ausführen? | Zuerst antworten |
| V6 | 4.1 | `att_mtu` kann veraltet sein: Info hat kein Notify, die App kann vor dem Aushandeln lesen | Die App liest Info nach dem Verbinden und vor jedem Satz. Zum Dekodieren braucht sie die MTU nicht, `n` steht im Paket |
| V7 | 5.1 | Welchen Zustand meldet der Status während des Einschwingens nach START_SET? Was gilt für Kommandos in dieser Zeit? | IDLE, bis Index 0 läuft. START_SET antwortet in dieser Zeit mit 3. STOP_SET und END_SESSION brechen den Start ab: zurück nach IDLE, kein Satz, kein LAST |
| V8 | 4.2 | Wann wird Bit 4 "IMU war am Anschlag" zurückgesetzt? | Bei jedem START_SET |
| V9 | 4.2 | `batt_mv` hat keinen Wert für "nicht gemessen". Die Test-Firmware meldet laut Auftrag 0 | 0 heisst unbekannt, die App zeigt dann keinen Akkustand. Den Battery Service lässt die Test-Firmware weg |
| V10 | 4.4 | Zeit in Live-Paketen beim Polling: Wo liegt das Blockende? | In der Regel ist jedes Sample ein eigener Block mit gemessener Zeit, die Zeit gehört dann zum letzten Sample im Paket (`t_off = n - 1`). Liefert die HAL mehrere Samples auf einmal, hat nur das letzte eine gemessene Zeit. Das Paket trägt die Zeit des letzten gemessenen Samples, ohne ein solches `t_off = 0xFF` |
| V11 | 3 | Name `VBT-XXXX`: Gross- oder Kleinbuchstaben? | Grossbuchstaben |
| V12 | 5 | END_SESSION im laufenden Satz: Kap. 5 nennt nur den Übergang von PAUSE nach IDLE | Status 3. Der Sensor gäbe sonst den Puffer frei, bevor der Rest des Satzes und LAST gesendet sind. Die App verlangt zuerst STOP_SET |
| V13 | 4.4, 6 | Das leere Paket mit LAST (F8) geht bei einem Abbruch verloren. Wie erfährt die App vom Satzende? | In PAUSE bekommt jedes STREAM_START mit einem Index das LAST noch einmal: am Paket mit dem letzten Sample oder, bei einem Index hinter dem Satzende, als leeres Paket. Nur "nur live" (0xFFFFFFFF) bekommt nichts |
| V14 | 4.4 | Verliert der Sensor Samples beim Auslesen der IMU: Zählt `sample_index` weiter, belegen sie Platz im Puffer? | Der Index zählt weiter, der Platz im Puffer bleibt leer. Das nächste Paket beginnt hinter der Lücke und trägt GAP, auch beim Nachliefern |
| V15 | 4.3, 5 | Kommandos im Zustand ERROR | START_SET antwortet mit 7, STOP_SET mit 3, alles andere wie in IDLE |
| V16 | 6 | Puffer: Das Protokoll rechnet mit einem Zeitanker alle 8 Samples und 5041 Samples in 64 kB | Die Test-Firmware speichert die Zeit zu jedem Sample und hält 4096 Samples (rund 68 kB). Nachgelieferte Pakete tragen darum fast immer eine Zeit (Ausnahme V10). `buf_samples` im Info-Paket nennt die 4096 |
| V17 | 4.4 | Polling: Die IMU meldet überschriebene Samples nicht | Die HAL schätzt die Anzahl aus der Zeit (`vbt_cadence`). Nach einer Pause der Abfrage hält sie das gelesene Sample eine Periode zurück, bis die Grösse der Lücke feststeht. Im Modell selten um 1 daneben. Grenzen im README der Firmware |
| V18 | 4.3 | Mehr Anfragen, als der Sensor zwischenspeichern kann | Vier Anfragen warten ganz. Die nächsten vier bekommen Status 4 (beschäftigt), in der Reihenfolge ihres Eingangs. Was darüber hinaus ankommt, bleibt ohne Antwort. Anfragen einer beendeten Verbindung verfallen |
| V19 | 5, 6 | START_SET aus PAUSE verwirft den Puffer (V1). Was, wenn der Rest des gestoppten Satzes noch nicht bei der App ist? | Status 4 (beschäftigt), solange ein Stream läuft und das Paket mit LAST noch nicht gesendet ist. Ohne Zuhörer (kein Stream, STREAM_STOP, Abbruch) wartet der Sensor nicht. Die App meldet es und der Mensch startet noch einmal. Ein über USB gestarteter Satz sperrt START_SET der App mit Status 3 |

### Festlegungen der App (nicht Teil des Protokolls)

| Nr. | Thema | Festlegung |
|---|---|---|
| A1 | Export, Feld `flags` in `#B` | Bit 1 nachgeliefert, Bit 2 davor fehlen Samples, Bit 8 dieses Sample liegt am Anschlag. `usb_check.py` wertet das Feld nicht aus |
| A2 | Export, Zeilen `#D,luecke,...` | eine Zeile je Lücke mit Beginn, Anzahl und ob der Sensor sie gemeldet hat |
| A3 | Zeit je Sample | Die Pakete tragen eine Zeit je Paket. Die App interpoliert dazwischen linear nach dem Index |
| A4 | Anschlag | Das Flag SAT gilt je Paket. Die App prüft darum jedes Sample selbst (Betrag ab 32700 auf einer Achse, wie F9) und markiert nur die betroffenen. Die Zahl der Pakete mit SAT zeigt sie getrennt |
| A5 | `set_id` | grösste bekannte Nummer plus 1, nie 0. Die 0 trägt ein über USB gestarteter Satz der Test-Firmware |
| A6 | Uhrzeit | SET_TIME nur, wenn das Flag "Uhrzeit gesetzt" fehlt |

### Beobachtung zu F9

Die Schwelle 32700 gilt in den Vektoren für alle sechs Achsen. Dafür spricht, was in den Aufnahmen vom 02.12.2026 steht: Der grösste Betrag je Spalte ist auch auf Beschleunigungsachsen genau 32764 (`20261202T133303Z_lagen.log` Spalte ay, `20261202T135842Z_hub.log` Spalte ax). Ich habe nur den grössten Betrag je Spalte ausgelesen, sonst nichts ausgewertet.

## Fremder Code

Im Repository liegt kein fremder Code, auch nichts vom Original (gpath). Verwendet und nicht kopiert:

| Was | Wofür | Lizenz |
|---|---|---|
| pytest | Tests in `protocol/` und `firmware/ble_logger_test/tests/` | MIT |
| Board-Paket "Seeed nRF52 Boards" 1.1.13 mit Bluefruit, TinyUSB, LittleFS, FreeRTOS | wird beim Übersetzen des Sketches eingebunden | Kern LGPL-2.1, Bluefruit, TinyUSB und FreeRTOS MIT, LittleFS BSD-3-Clause |
| SoftDevice S140 von Nordic | Bluetooth-Stack, liegt als Binärdatei im Board-Paket | Lizenz von Nordic, nur für Nordic-Chips |
| vite 8.4.1, vitest 4.1.12, @types/web-bluetooth 0.0.22 | Bau und Test der Web-App, nur zur Entwicklung | MIT |
| GitHub Actions: `actions/checkout`, `actions/setup-node`, `actions/upload-pages-artifact`, `actions/deploy-pages` | bauen und liefern die Web-App auf GitHub Pages aus, laufen bei GitHub | MIT |
| typescript 7.0.2 | Bau der Web-App, nur zur Entwicklung | Apache-2.0 |

Die gebaute Web-App enthält nur eigenen Code. Die Lizenzen des Board-Pakets habe ich aus den Dateien im Paket gelesen, nicht rechtlich geprüft. Wer die fertige Firmware weitergibt, gibt Teile des Board-Pakets und den SoftDevice mit weiter.

## Werkzeuge auf dem Rechner des Bau-Agenten

Nur lokal unter `.tools/` und `.venv/`, nicht im Repository: arduino-cli 1.6.0, das Board-Paket, zig 0.13.0 als C++-Compiler für die Tests, Python 3.14 mit pytest und numpy (für `logio.py` im Test des Exports), Node mit den Paketen der Web-App. Keine Kosten, keine Konten. Einstellung am Repository: nur GitHub Pages, mit Zustimmung von Juan (Sitzung 3).
