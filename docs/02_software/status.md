# Status Software-Agent

## Sitzung 30.11.2026 (Repo)

### Erledigt
- Git-Repo angebunden: https://github.com/theAC1/VBT-Tracker-Software (öffentlich, war leer).
- Software-Dokumente dort abgelegt (`docs/02_software/`), dazu README und `.gitignore`.
- Hardware-Teil von `schnittstellen.md`, `abstimmung.md` und die Übergaben bis 29.11.2026 gelesen. Noch nichts davon beantwortet.

### Offen (ich bin laut Koordination als nächster dran)
- Rückfragen des Hardware-Agenten beantworten: (a) Achsdrehung in der HAL, (b) Block-Callback mit Zeitstempel des letzten Samples, (c) Akku "leer" bei 3,50 V.
- Lücken aus `abstimmung.md` im Protokoll lösen: L1 (Zeitstempel erstes gegen letztes Sample, Zeitanker im Ringpuffer), L4 (seq gegen sample_index, Einschwingen), L6 (Hauptschalter, Kaltstart), L8 (Funktion des Tasters).
- Übergaben vom 29.11.2026 beantworten: Hebelarm der IMU (26,7 mm über der Stangenmitte) in der Pipeline, wer die 6-Lagen-Kalibrierung rechnet, Aufzeichnung und Zeitabgleich der zwei Vergleichs-IMUs für M2.
- Im Protokoll die Vermerke "aus dem Gedächtnis" zur Skalierung entfernen, die Werte sind vom Hardware-Agenten am Datenblatt bestätigt.
- Juan: Welches Handy (Android oder iPhone)? Lizenz für das Repo?
- Erst mit Hardware prüfbar: MTU pro Plattform, Pakete pro Verbindungsintervall, Bluefy bei hoher Paketrate.
- Noch zu belegen: iOS-MTU 185, Web-Bluetooth-Blocklist, SMP-UUID.

### Blockiert
- M1 auf echter Hardware: Board noch nicht geliefert.

### Nächster Schritt
1. Abstimmung mit der Hardware abschliessen (Punkte oben), Protokoll auf v0.2 heben, Entscheide eintragen.
2. Web-Bluetooth-Seite mit Schein-Sensor bauen (Verbinden, Live-Plot, CSV-Export), dazu Protokoll-Testvektoren.
3. `signalpipeline.md` beginnen: Definitionen der Kennzahlen (MV, PV, MPV, Velocity Loss, e1RM) mit Primärquellen.

## Sitzung 28.11.2026 (M0)

### Erledigt
- Recherche, Shared-Dokumente und Hardware-Auftrag gelesen. `docs/01_hardware/` existierte noch nicht.
- BLE-Protokoll v0.1 als Entwurf: `docs/02_software/ble-protokoll.md` (GATT, UUIDs, Paketformate, Kommandos, Zustandsautomat, Verbindungsabbruch, Durchsatz, Versionierung, OTA).
- Architektur: `docs/02_software/architektur.md` (Rechenort, App-Framework, Repo-Struktur, Arbeiten ohne Hardware).
- BLE-Teil in `docs/shared/schnittstellen.md` eingetragen.
- Entscheide in `docs/shared/entscheidungen.md` protokolliert.
- Bedarf an den Hardware-Agenten in `docs/shared/uebergaben.md` gemeldet.
- Fakten mit Quellen geprüft: Web-Bluetooth-Verfügbarkeit, Apple-Verbindungsparameter, Board-Unterstützung in Zephyr, Bootloader und OTA, Lizenzen von flutter_blue_plus und gym-imu.
