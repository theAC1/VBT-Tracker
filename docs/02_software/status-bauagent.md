# Status Bau-Agent

Stand 02.12.2026, nach Sitzung 1. Grundlage: `docs/02_software/auftrag-bauagent.md`.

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
| Firmware in C, Web-App in TypeScript | gibt es noch nicht |
| Hardware | **nichts lief auf Hardware.** Alle Daten sind synthetisch |

Nur unter Windows gelaufen. Linux und ältere Python-Versionen sind nicht ausprobiert, der Code verwendet nichts, was Python 3.10 nicht kennt.

### Unabhängige Prüfung in dieser Sitzung

Auf Wunsch von Juan liefen drei weitere Modelle mit, jedes ohne meinen Code als Vorlage:

- Claude Sonnet schrieb `tests/test_layout.py` nur aus dem Protokoll und den JSON-Dateien. Keine Abweichung.
- Claude Opus prüfte Code und Vektoren mit einem eigenen Dekodierer. Bytes ohne Abweichung. Gefunden und behoben: vier Raw-Vektoren mit `t_us` zum falschen Sample, ein Status-Vektor ohne das Flag "Puffer überschrieben", ein Rechenfehler in `status_max_values`, zwei kleine Fehler im Codec (falsche Fehlerart bei zu grossem float, Absturz der Kommandozeile bei kaputtem Hex).
- Gemini 4 Neon rechnete alle Vektoren mit einem eigenen Dekodierer nach: 1541 Feldvergleiche über 92 Vektoren. Abweichung nur bei drei Paketen, deren Behandlung das Protokoll offen lässt (F10, F13). Dazu ungenaue Beschreibungstexte und fehlende Annahme-Marken, behoben.

Die Fragenliste unten enthält, was die drei zusätzlich gefunden haben.

## Offen

- AP2 Funk-Test-Firmware: nicht begonnen.
- AP3 Web-App: nicht begonnen.

## Blockiert

- **AP2 braucht `docs/shared/schnittstellen.md`.** Der Auftrag verlangt die HAL-Namen daraus (`hal_imu_start`, `hal_time_us` usw.), das Protokoll verweist auf die Teile H2, H3 und H4. Die Datei liegt nicht im Repo. Ohne sie kann ich die Namen nur raten. Dasselbe gilt für `docs/shared/uebergaben.md` (Punkt P0.14).
- Kein Board: Alles auf Hardware testet Juan.

## Nächster Schritt

1. Software-Agent prüft den Pull Request zu AP1 und beantwortet die Fragen unten. Juan gibt frei.
2. Danach AP2 und AP3 parallel, je auf eigenem Branch. AP3 kann sofort beginnen. AP2 beginnt mit dem Paketbau in C gegen die Vektoren, für die HAL-Namen brauche ich die Datei oben.

## Widersprüche zwischen Auftrag und Protokoll

Nach der Regel im Auftrag gilt das Protokoll.

| Nr. | Auftrag | Protokoll | Umgesetzt |
|---|---|---|---|
| W1 | AP1: Vektoren unter `protocol/vectors/` | Kap. 8 und `architektur.md` Kap. 3: `/protocol/testvectors` | `protocol/testvectors/` |
| W2 | AP3: nachfordern "ab dem letzten erhaltenen `sample_index`" | Kap. 6: STREAM_START "mit dem nächsten erwarteten Index" | für AP3 vorgesehen: letzter erhaltener Index plus 1 |
| W3 | AP2: "Alle anderen antworten mit Status 5" | Kap. 4.3 trennt 1 (unbekannter Opcode) und 5 (nicht unterstützt) | Opcodes aus der Tabelle, die die Test-Firmware nicht kann: 5. Opcodes, die nicht in der Tabelle stehen: 1 |
| W4 | AP2 nennt IMU_CONFIG und EVT_BUTTON nicht | beide sind im Protokoll Phase M1 | für AP2 vorgesehen: IMU_CONFIG antwortet 5, die Firmware läuft fest mit 416 Hz. Keine Tasten-Ereignisse, das blosse Board hat keinen Taster |

## Fragen zum Protokoll

Jede Zeile ist eine Lücke oder Mehrdeutigkeit in `ble-protokoll.md` v0.2. Bis zur Antwort gilt die Lesart in der letzten Spalte. Sie steht im Code und in den Vektoren als Annahme mit derselben Nummer (`assumptions`, auch W und V).

### Paketaufbau (betrifft Codec und Vektoren)

| Nr. | Stelle | Frage | Annahme bis zur Antwort |
|---|---|---|---|
| F2 | 4.3 | Nutzdaten der Antworten sind nur für PING und IMU_CONFIG beschrieben. Wie ist die Antwort auf IMU_CONFIG aufgebaut? Tragen Fehlerantworten Nutzdaten? | Antwort auf IMU_CONFIG wie die Anfrage (u16, u8, reserviert, u16). Alle anderen Antworten und alle Fehlerantworten ohne Nutzdaten |
| F3 | 4.3 | Antwort und Ereignis kommen über dasselbe Notify. Sendet die App eine Anfrage mit Opcode ab 0x80, sieht die Antwort mit Status 1 wie ein Ereignis aus (`high_opcode_rsp`) | Ein Notify mit Opcode ab 0x80 ist immer ein Ereignis. Die App sendet nie Opcodes ab 0x80. Vorschlag: im Protokoll festhalten, dass der Sensor solche Anfragen nicht beantwortet |
| F4 | 4.3, 8 | Was gilt bei Nutzdaten mit falscher Länge? | Zu kurz: Status 2. Zu lang: überzählige Bytes werden ignoriert (Kap. 8) |
| F5 | 4.3 | PING: Die Antwort ist ein Byte länger als die Anfrage. Bei Nutzdaten über MTU minus 6 passt das Echo nicht in eine Notification | Noch nicht umgesetzt (betrifft AP2). Vorgesehen: Status 2, wenn das Echo nicht passt |
| F6 | 4.3 | Nutzdaten von CAL_WRITE und CAL_READ sind nicht festgelegt. Bei IDENTIFY und ENTER_DFU fehlt die Angabe "keine" | Vektoren ohne Nutzdaten |
| F7 | 4.4 | Was steht in `t_us`, wenn `t_off = 0xFF`? | Sender schreibt 0, Empfänger ignoriert den Wert |
| F8 | 4.4 | Wie meldet der Sensor LAST, wenn beim STOP_SET schon alle Samples gesendet sind? Ist `n = 0` zulässig? | Leeres Paket mit LAST: `n = 0`, `t_off = 0xFF`, `sample_index` = Anzahl Samples des Satzes |
| F9 | 4.4 | Ab welchem Wert gilt ein Sample als am Anschlag (SAT)? Im Protokoll steht keine Zahl, nur im Auftrag (Betrag ab 32700). Gilt das auch für die Beschleunigung? | Betrag ab 32700 auf jeder der sechs Achsen. Dazu unten eine Beobachtung |
| F10 | 4.4 | `t_off` zwischen `n` und 0xFE ist nicht definiert | Die Samples gelten, das Paket trägt keine Zeit. Ein Sender erzeugt das nie. Gegenmeinung aus der Prüfung: ganzes Paket verwerfen |
| F11 | 4.2 | `idx_head` und `idx_tail`: Ist "neuestes Sample" einschliesslich gemeint? Was steht bei leerem Puffer? Was genau heisst Bit 5 "Puffer überschrieben"? | Beide einschliesslich, Anzahl = head minus tail plus 1. Leerer Puffer: beide 0, von "ein Sample" nur über den Zustand zu unterscheiden. Bit 5 ist gesetzt, sobald `idx_tail` grösser als 0 ist |
| F12 | 4.2 | Die Werte von `error` ausser 0 sind nicht festgelegt | Der Codec reicht die Zahl durch |
| F13 | 4.4, 8 | Ein Raw-Paket mit unbekanntem Typ und weniger als 16 Byte: übergehen oder als Fehler zählen? | Übergehen. Der Typ wird vor der Länge geprüft |
| F14 | 4.3 | `last_dag`: Der Name sagt Dekagramm (10 g), der Text sagt "Last in 0,1 kg" (100 g) | Es gilt der Text: 100,0 kg ist 1000. Der Name bleibt wie im Protokoll |

### Verhalten (betrifft AP2 und AP3, noch nichts davon umgesetzt)

| Nr. | Stelle | Frage | Vorgesehene Lesart |
|---|---|---|---|
| V1 | 5, 4.3 | START_SET aus PAUSE: Der Index beginnt wieder bei 0, STREAM_START hat kein `set_id`. Was geschieht mit dem Puffer des alten Satzes? | START_SET verwirft ihn. STREAM_START meint immer den laufenden oder letzten Satz |
| V2 | 4.3 | STREAM_START in IDLE, mit `ab_index` hinter dem neuesten Sample, oder bei schon laufendem Stream | In jedem Zustand erlaubt. In IDLE gibt es nichts nachzuliefern. Ein Index hinter dem neuesten heisst nur live. Ein zweites STREAM_START setzt neu auf |
| V3 | 4.4, 6 | Für welche Pakete gilt REPLAY, wie geht Nachlieferung in live über, steht LAST auch bei der Nachlieferung? | REPLAY für alle Samples, die beim STREAM_START schon im Puffer lagen. Das letzte solche Paket endet an dieser Grenze, danach live ohne Doppel. LAST steht an dem Paket mit dem letzten Sample, auch nachgeliefert |
| V4 | 6 | Bleibt der Stream über einen Verbindungsabbruch aktiv? | Nein. Die App sendet nach dem Verbinden STREAM_START neu |
| V5 | 4.3 | REBOOT und END_SESSION: zuerst antworten oder zuerst ausführen? | Zuerst antworten |
| V6 | 4.1 | `att_mtu` kann veraltet sein: Info hat kein Notify, die App kann vor dem Aushandeln lesen | Die App liest Info nach dem Verbinden und vor jedem Satz. Zum Dekodieren braucht sie die MTU nicht, `n` steht im Paket |
| V7 | 5.1 | Welchen Zustand meldet der Status während des Einschwingens nach START_SET? | IDLE, bis Index 0 läuft |
| V8 | 4.2 | Wann wird Bit 4 "IMU war am Anschlag" zurückgesetzt? | Bei jedem START_SET |
| V9 | 4.2 | `batt_mv` hat keinen Wert für "nicht gemessen". Die Test-Firmware meldet laut Auftrag 0 | 0 heisst unbekannt, die App zeigt dann keinen Akkustand. Den Battery Service lässt die Test-Firmware weg |
| V10 | 4.4 | Zeit in Live-Paketen beim Polling: Wo liegt das Blockende? | Jedes Sample ist ein eigener Block, die Zeit gehört zum letzten Sample im Paket (`t_off = n - 1`) |
| V11 | 3 | Name `VBT-XXXX`: Gross- oder Kleinbuchstaben? | Grossbuchstaben |

### Beobachtung zu F9

Die Schwelle 32700 gilt in den Vektoren für alle sechs Achsen. Dafür spricht, was in den Aufnahmen vom 02.12.2026 steht: Der grösste Betrag je Spalte ist auch auf Beschleunigungsachsen genau 32764 (`20261202T133303Z_lagen.log` Spalte ay, `20261202T135842Z_hub.log` Spalte ax). Ich habe nur den grössten Betrag je Spalte ausgelesen, sonst nichts ausgewertet.

## Fremder Code

Keiner. `protocol/` verwendet nur die Python-Standardbibliothek. Zum Testen braucht es pytest (MIT), es wird installiert und nicht kopiert.
