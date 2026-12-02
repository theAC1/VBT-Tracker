# Status Software-Agent

## Sitzung 02.12.2026 (erste echte Aufnahme über USB)

### Erledigt
- **Arbeitsteilung neu (Entscheid Juan, 02.12.2026):** Gebaut wird von einem Bau-Agenten mit Zugriff auf GitHub (Funk-Test-Firmware und Web-App). Der Software-Agent führt fachlich: Protokoll, Auswertung, Aufträge, Abnahme der Pull Requests. Auftrag: `docs/02_software/auftrag-bauagent.md`, Rückmeldung in `docs/02_software/status-bauagent.md`.
- Test-Logger läuft auf dem Board (Juan, Omarchy). Übersetzen, Flashen, Aufzeichnen und Auswerten funktionieren. Anleitung auf Arch angepasst (pacman, uucp, venv).
- **Sense-Variante bestätigt:** WHO_AM_I = 0x6A an `Wire1`.
- Erste Aufnahme `20261202T132027Z_ruhe.log`, 59.7 s, 25564 Samples, Nennrate 416 Hz. Messwerte dieser einen Aufnahme, ein Board, rund 25 Grad:

| Grösse | Messung | Einordnung |
|---|---|---|
| Echte Abtastrate | rund 428 Hz, also etwa +2.9 % (25563 Abstände in 59.7 s, Dauer auf 0.1 s gerundet) | Board-Uhr und Laptop-Uhr stimmen auf etwa 0.2 % überein, die Abweichung liegt also am Sensor. Ohne Zeitstempel wäre die Geschwindigkeit um denselben Betrag falsch. |
| Lücken | 0, grösster Abstand 2.4 ms | Polling über USB reicht bei 416 Hz für diesen Test |
| Streuung der Abstände | 67 µs | Polling plus 30.5 µs Raster |
| Betrag der Schwerkraft | 1.0218 g | unkalibriert, +2.2 %. Passt zur Offset-Angabe ±40 mg aus H2, Ursache (Offset oder Skala) erst mit der Lagen-Aufnahme trennbar |
| Rauschen Beschleunigung | 1.32, 1.39, 1.58 mg | Simulation rechnet mit rund 1.9 mg (130 µg/√Hz, Bandbreite ODR/2 angenommen). Gleiche Grössenordnung, Simulation eher pessimistisch |
| Kreisel-Offset | -0.77, -2.25, +0.13 dps | innerhalb ±3 dps aus H2. Offset aus der Ruhe vor jedem Satz ist nötig, die Pipeline macht das |
| Rauschen Kreisel | 0.137, 0.052, 0.058 dps | Y und Z wie Simulation (rund 0.07). X 2.4 mal höher, Ursache offen (Bewegung am Kabel oder Achse). 1 LSB = 0.07 dps, das Rauschen liegt also bei 1 LSB |

- **Erste Kalibrierung am echten Board** (geführte Aufnahme `20261202T133303Z_lagen.log`, 6 Lagen, ein Durchgang): Offset +4.4 / +4.8 / +17.6 mg, Skala 0.9885 / 0.9989 / 0.9948, Kreisel-Offset -0.98 / -2.22 / +0.25 dps. Betrag der Schwerkraft über die 6 Lagen vorher 0.987 bis 1.023 g (Fehler 13.6 mg RMS). Mit 6 Lagen ist das System gerade bestimmt, der Restfehler null ist keine Kontrolle.
- **Unabhängige Gegenprobe:** Die Kalibrierung auf den Mittelwert der ersten Aufnahme angewendet (schräge Lage, nicht Teil der Anpassung): Betrag 1.0218 g wird 1.0010 g. Ein einzelner Prüfpunkt, aus gerundeten Werten gerechnet.
- **Auswertung aller vier Aufnahmen:** `docs/02_software/messung-2026-12-02.md`. Kurz: Abtastrate 428.05 bis 428.08 Hz in allen Aufnahmen, Rauschen wie in der Simulation angenommen, Kalibrierung an 7 unabhängigen Ruhephasen geprüft (20.4 mg wird 0.99 mg RMS), erhöhtes Rauschen der X-Achse des Kreisels kam sehr wahrscheinlich vom steifen Kabel, Kreisel-Offset schwankt je nach Lage um bis zu 0.5 dps. Zweiter eigener Fehler behoben: Rauschen wurde auf interpolierten Daten gerechnet.
- **Erste unabhängige Prüfung des Stoss-Modells (Tuch-Aufnahme, an der Entwicklung nicht beteiligt):** Mittel -1.0 %, grösste Einzelabweichung 4.9 %, praktisch gleich wie das alte Modell auf weicher Unterlage. Harte und weiche Aufnahme liegen damit auf demselben Niveau. 10 Bewegungen, ein Aufbau. Offen: Weg nach oben ist durchgehend rund 13 bis 17 mm kleiner als nach unten.
- **Gegenprobe mit Tuch auf beiden Flächen:** altes Driftmodell, gleicher Ort: Mittel -1.2 %, grösste Abweichung 4.7 % (hart: 82 %). Unabhängiger Beleg, dass der Stoss die Ursache war.
- **Anforderung Juan:** Der Sensor muss Schläge vertragen (mechanisch) und trotz harter Anschläge richtig messen. An den Hardware-Agenten gemeldet.
- **Zweiter Hub-Test (0.455 m, Sitzbank) und Stoss-Modell:** Beim Aufsetzen geht regelmässig Geschwindigkeit verloren (bis 0.82 m/s, immer nach unten), vermutlich weil der Stoss den Messbereich im Sensor überschreitet. Neu: Stoss-Erkennung und Driftmodell mit Sprung am Stoss. Sitzbank danach Mittel -0.7 %, Median 0.9 %, grösste Abweichung 6.1 %. Schwellen an denselben zwei Aufnahmen entwickelt, also noch keine unabhängige Bestätigung.
- **Erster Hub-Test (1.23 m, Boden auf Stehtisch):** zuerst unbrauchbar. Ursachen: Board drehte pro Bewegung um 180 bis 540 Grad, einmal Kreisel am Anschlag, und die Pipeline richtete die Lage nur am Anfang aus. Neu: Neuausrichtung der Neigung an jeder Ruhephase (`ori.realign_tilt`), Anschlag wird markiert. Danach 7 von 9 Bewegungen +2.5 bis +8.6 %, zwei Ausreisser. Keine Bestätigung der Genauigkeit, Details im Messbericht.
- **Pipeline erstmals auf echten Daten:** strenge Prüfung der Ruhephasen war für längere Aufnahmen zu streng und ist jetzt örtlich (von Ruhephase zu Ruhephase). Simulation unverändert. Härtetest mit Umlegen um 90 bis 180 Grad: Scheinweg bei 2 bis 5 s ohne Kalibrierung 43 cm, mit 5 cm. Details im Messbericht.
- **Geführter Hub-Test** `usb_hub.py` mit `vbt/hubtest.py` (senkrechter Weg zwischen Ruhephasen, mit und ohne Kalibrierung). 23 Tests grün, Ablauf gegen ein Schein-Board geprüft, noch nicht am echten Board.
- Das geführte Skript lief am echten Board auf Anhieb durch, die Ruhe-Schwellen passen für dieses Board.
- Geführte Lagen-Aufnahme `usb_lagen.py` mit Live-Rückmeldung, dazu Mehrlagen-Kalibrierung `vbt/calib.py` (Offset und Skala, 6 Parameter). 21 Tests grün, Ablauf gegen ein Schein-Board am Pseudo-Terminal geprüft, noch nicht am echten Board.
- Fehler im eigenen Werkzeug gefunden und behoben: `usb_check.py` rechnete die Rate aus dem Median der Abstände und zeigte 420.17 Hz. Der Median springt wegen des 30.5-µs-Rasters in Stufen von gut 1 %. Neu: Samples durch Dauer. Test dazu ergänzt, 17 Tests grün.

### Offen
- **Bau-Agent fertig mit AP1 bis AP3** (`docs/02_software/status-bauagent.md`, drei Pull Requests am 02.12.2026 zusammengeführt). Nichts lief auf Hardware. Offen bei mir: 13 Fragen zum Protokoll (F2 bis F14), 19 umgesetzte Lesarten (V1 bis V19), 6 Widersprüche (W1 bis W6) beantworten und ins Protokoll v0.3 übernehmen.
- **Ein Repository (Entscheid Juan, 02.12.2026):** https://github.com/theAC1/VBT-Tracker. Hardware-Repo mit Verlauf eingezogen, `docs/shared/`, `docs/agent-prompts/`, `docs/00_recherche/` aus dem Projekt übernommen. Git ist massgebend, das Projekt Lesekopie. Offen: Hardware-Agent zieht nach und bestätigt, danach archiviert Juan VBT-Tracker-Hardware.
- Neuer Eintrag des Hardware-Agenten in `uebergaben.md` (02.12.2026, 11 Punkte, unter anderem Hebelarm-Tabelle, Testplan zum Gegenlesen, Magnet-Haltekraft nur 100 bis 135 g). Noch nicht bearbeitet.
- **Alle Messungen vom 02.12.2026 stammen von einem Board** (Juan markiert es als Board 1). Kalibrierung und Abtastrate gelten nur für dieses Exemplar. Der USB-Logger gibt keine Board-Kennung aus, `usb_hub.py` nimmt einfach die neueste Kalibrierung. Beim Wechsel auf Board 2 zuerst neu kalibrieren, Kennung im Auftrag an den Bau-Agenten ergänzt.
- Hardware-Agent hat reagiert: neu `docs/01_hardware/firmware-hal.md` (gelesen: P0.14 bewertet, Akkubetrieb zulässig, HAL ist noch Plan ohne Code, Filter und Einschwingzeit weiter offen, Schockfestigkeit der IMU 10 000 g für 0,2 ms laut Datenblatt) und `docs/01_hardware/testplan.md` (noch nicht gelesen). Nächste Sitzung: Testplan gegen meine Bitte zum Stossversuch prüfen, Übergaben auf neue Einträge lesen.
- Das Board lag nicht flach (Neigung rund 34 Grad) und wurde bewegt (5 Ruhephasen, längste 34.9 s). Die Ruhewerte stammen aus der längsten Phase.
- ODR-Toleranz des LSM6DS3TR-C nicht am Datenblatt belegt. ST nennt für verwandte Chips Abweichungen im Prozentbereich (Forenantworten von ST zu LSM6DSO und IIS3DWB).
- Messbereich des Kreisels: Bei ±2000 dps liegt das Rauschen bei 1 LSB. Ob ein kleinerer Bereich die Lage verbessert, mit Daten aus echten Sätzen prüfen.
- LED-Verhalten am Board von Juan noch nicht bestätigt.
- Die örtliche Prüfung der Ruhephasen ist an echten Hebebewegungen noch nicht geprüft (Sticking Point, langsame Wiederholungen). Der Hub-Test umgeht sie, weil die Führung die Ruhephasen sicherstellt.
- Aufnahme 3 (bekannter Hub) fehlt. Kalibrierung mit 9 oder mehr Lagen wiederholen, damit der Restfehler etwas aussagt. Wiederholbarkeit und Temperaturgang der Kalibrierung unbekannt.

### Blockiert
- Nichts.

### Nächster Schritt
0. Pull Requests des Bau-Agenten prüfen, Fragen zum Protokoll beantworten.
1. `simulation.md` nachführen (Neuausrichtung, Driftmodell mit Stoss), Simulator um Stösse und die gemessenen Werte erweitern.
1a. Ursache des Versatzes zwischen hoch und runter suchen.
1b. Nächste Stufe der Prüfung: Sensor an einer echten Hantel, Geschwindigkeit gegen Video.
2. Simulator-Parameter an die Messung anpassen (Rate, Rauschen, Kreisel-Offset mit Schwankung).
3. Kalibrierung mit 9 bis 12 Lagen und am zweiten Board wiederholen.
4. Befunde an den Hardware-Agenten melden (stabile Rate, Kabel-Schwingung, lageabhängiger Kreisel-Offset, **Stossverlust bei ±16 g als Frage an den Prüfstand mit dem ±320-g-Sensor**).

## Sitzung 02.12.2026 (erster Test über USB-C vorbereitet)

### Erledigt
- `firmware/usb_logger_test/`: Wegwerf-Sketch für die eingebaute IMU (208 oder 416 Hz, ±16 g, ±2000 dps), Ausgabe im vereinbarten Logger-Textformat über USB. Nicht die HAL, kein Produktcode.
- `analysis/vbt/logio.py`: Leser für das Logger-Format, echte Abtastrate, Lücken, Interpolation auf ein gleichmässiges Raster. Gilt auch für den späteren Prüfstand.
- `analysis/scripts/usb_record.py` und `usb_check.py`: Aufzeichnung und erste Auswertung (Zeitbasis, Ruhewerte, optional Wiederholungen).
- 6 neue Tests mit simulierten Logger-Daten, insgesamt 16, alle grün.
- `docs/02_software/usb-test.md`: Anleitung, drei erste Aufnahmen, Fehlersuche, Grenzen.
- Aus dem Quelltext des Board-Pakets 1.1.13 belegt: IMU an `Wire1`, Speisung über P1.08, LFXO aktiv, `micros()` mit rund 1 ms Raster, `initVariant()` setzt P0.14 auf HIGH.

### Offen
- **Der Sketch ist nicht auf Hardware gelaufen.** Nur Syntaxprüfung gegen die Header des Board-Pakets, nicht gelinkt. Ein fertiges Binary konnte ich in der Cloud nicht bauen (Download von arduino-cli wurde nicht zugelassen).
- Sense-Variante der gelieferten Boards unbestätigt, der erste Start klärt es (WHO_AM_I 0x6A).
- Noch keine echte Aufnahme. Alle Zahlen zur Auswertung bleiben Simulation.
- Aus den früheren Sitzungen: Volltexte Enode und VQF, Hebelgeräte, Mehrlagen-Kalibrierung, MPV-Definition mit Quelle.

### Blockiert
- Erste Messdaten: wartet auf Juan (flashen, drei Aufnahmen).

### Nächster Schritt
1. Aufnahmen 1 bis 3 von Juan auswerten: Zeitbasis, Rauschen gegen Datenblatt, Weg gegen Massstab. Simulator-Parameter an die Messung anpassen.
2. Mehrlagen-Kalibrierung aus Aufnahme 2 bauen.
3. Web-Bluetooth-Seite mit Schein-Sensor nach Protokoll v0.2.

## Sitzung 30.11.2026 (Pipeline in Python, Simulation)

### Erledigt
- `analysis/` im Repo: Simulator mit bekannter Wahrheit, Pipeline (Lage, Ruhe-Erkennung, Driftmodell, Weg-Bedingung, Hauptrichtung, Hebelarm, Kennzahlen), 10 Tests, Vergleichsskript.
- `docs/02_software/simulation.md`: Ergebnisse aus 11 Szenarien mit je 20 Läufen und die vorläufige Wahl der Verfahren.
- `signalpipeline.md` nachgeführt: Zahlen zur Enode-Studie aus Suchtreffern, Nachtrag zum Lagefilter, zwei neue Hypothesen zur Überschätzung.

### Offen
- Alles ist Simulation. Das Modell ist gutmütiger als die Wirklichkeit (keine Stösse, kein Nachschwingen der Stange, keine Temperatur).
- Volltext der Enode-Studie und VQF-Paper: Abruf zweimal an der Freigabe gescheitert.
- Noch nicht gebaut: Hebelgeräte (Drehung), Neuausrichtung der Lage im Satz, Mehrlagen-Kalibrierung, MPV-Definition mit Quelle.

### Nächster Schritt
1. Web-Bluetooth-Seite mit Schein-Sensor nach Protokoll v0.2 (speist dieselben Simulationsdaten ein).
2. Leser für das USB-Logger-Format, damit M2 mit den Vergleichs-IMUs sofort starten kann.
3. Mehrlagen-Kalibrierung und Hebelgeräte in die Simulation aufnehmen.

## Sitzung 30.11.2026 (Recherche zu den Schwächen der Auswertung)

### Erledigt
- `docs/02_software/signalpipeline.md`: Fehlerbudget, Gegenmassnahmen pro Schwäche (Lage, Drift ohne Stillstand, Verrutschen, Hebelgeräte, Überschätzung bei schnellen Lasten), Kalibrierung ohne genaue Winkel, Prüfplan für M2. Mit Quellen.
- Eigene Aussage korrigiert: Lagefehler wirkt senkrecht kaum, schräg stark.
- Übergabe an den Hardware-Agenten (Kalibrierhalter, Filter, Verdrehsicherung, Messort).

### Offen
- Volltext der Enode-Studie und Genauigkeitszahlen zu VQF nicht gelesen.
- Alle Massnahmen sind Konzept. Bewertung erst in M2 an Rohdaten.
- Zwei der Quellen sind Patente (Driftmodell, Weg-Bedingung). Vor kommerzieller Nutzung prüfen lassen.

### Nächster Schritt
Unverändert: Web-Bluetooth-Seite mit Schein-Sensor, Leser für das USB-Logger-Format, dann die Pipeline in Python mit simulierten Daten (bekannte Bahn) aufbauen, damit die Massnahmen aus `signalpipeline.md` vor der Hardware testbar sind.

## Sitzung 30.11.2026 (Abstimmung mit der Hardware, Protokoll v0.2)

### Erledigt
- Git-Repo angebunden: https://github.com/theAC1/VBT-Tracker-Software (öffentlich). Software-Dokumente liegen dort unter `docs/02_software/`.
- Hardware-Teil von `schnittstellen.md`, `abstimmung.md`, `bom.md` und alle Übergaben bis 30.11.2026 gelesen.
- Rückfragen des Hardware-Agenten bestätigt: (a) Achsdrehung in der HAL, (b) Block-Callback, (c) Akku leer bei 3,50 V als Annahme.
- BLE-Protokoll auf v0.2: L1 (Zeitstempel über `t_off`, Zeitanker im Ringpuffer), L4 (IMU läuft in SET und PAUSE, `sample_index = seq - seq0`, Einschwingen), L6 (`boot_count`, Ablauf nach Kaltstart), L8 (Taster als Ereignis an die App). Änderungen in `ble-protokoll.md` Kap. 12.
- BLE-Teil von `schnittstellen.md` nachgeführt, 4 Entscheide eingetragen, 3 Antwort-Einträge in `uebergaben.md` (Hebelarm, Kalibrierung, Vergleichs-IMUs, Gpath Pin).
- Zahlen neu gerechnet: Pakete und Durchsatz mit 16-Byte-Kopf, Puffer mit Zeitankern, Grössenordnung Hebelarm.

### Offen
- Vom Hardware-Agenten: Einschwingzeit der IMU, Bestätigung -32768 zu +32767, Hebelarm-Vektor pro Montageart, Lagen des Kalibrierhalters, Filtereinstellung, freier RAM, `hal_device_id()`, `hal_reboot()`.
- Juan: Welches Handy (Android oder iPhone)? Lizenz für das Repo?
- Erst mit Hardware prüfbar: MTU pro Plattform, Pakete pro Verbindungsintervall (416 Hz bei MTU 185 ist knapp), Bluefy bei hoher Paketrate, USB-Logger ohne Verlust.
- Noch zu belegen: iOS-MTU 185, Web-Bluetooth-Blocklist, SMP-UUID, Raten der Vergleichs-IMUs.
- Gpath Pin: Anbindung als getrennter Lese-Adapter, sobald das Gerät da ist. Lizenz von GPProbe prüfen.
- Platzhalter im Protokoll: Einschwingzeit 200 ms, Timeout PAUSE 10 min. Beides Annahmen.

### Blockiert
- M1 auf echter Hardware: Boards sind bestellt, noch nicht geliefert.

### Nächster Schritt
1. Web-Bluetooth-Seite mit Schein-Sensor nach Protokoll v0.2 bauen (Verbinden, Live-Plot, CSV-Export), dazu Protokoll-Testvektoren.
2. Leser für das USB-Logger-Format in Python (`/analysis`), damit M2 mit den Vergleichs-IMUs sofort starten kann.
3. `signalpipeline.md` beginnen: Kennzahlen (MV, PV, MPV, Velocity Loss, e1RM) mit Primärquellen, Hebelarm-Korrektur, 6-Lagen-Kalibrierung.

## Sitzung 28.11.2026 (M0)

### Erledigt
- Recherche, Shared-Dokumente und Hardware-Auftrag gelesen. `docs/01_hardware/` existierte noch nicht.
- BLE-Protokoll v0.1 als Entwurf: `docs/02_software/ble-protokoll.md` (GATT, UUIDs, Paketformate, Kommandos, Zustandsautomat, Verbindungsabbruch, Durchsatz, Versionierung, OTA).
- Architektur: `docs/02_software/architektur.md` (Rechenort, App-Framework, Repo-Struktur, Arbeiten ohne Hardware).
- BLE-Teil in `docs/shared/schnittstellen.md` eingetragen.
- Entscheide in `docs/shared/entscheidungen.md` protokolliert.
- Bedarf an den Hardware-Agenten in `docs/shared/uebergaben.md` gemeldet.
- Fakten mit Quellen geprüft: Web-Bluetooth-Verfügbarkeit, Apple-Verbindungsparameter, Board-Unterstützung in Zephyr, Bootloader und OTA, Lizenzen von flutter_blue_plus und gym-imu.
