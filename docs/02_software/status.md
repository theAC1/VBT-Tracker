# Status Software-Agent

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
