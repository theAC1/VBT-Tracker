# VBT Tracker, Software

Software für einen selbst gebauten VBT-Sensor (Velocity Based Training): BLE-Übertragung, Firmware-Anwendungsschicht, Signalverarbeitung und App. Der Sensor misst mit einer 6-Achsen-IMU an der Langhantel, die App wertet live aus.

**Stand 02.12.2026: Entwurf. Die Signalpipeline läuft in Python auf simulierten Daten. Erste Rohdaten eines Boards in Ruhe und eine erste Kalibrierung liegen vor (`docs/02_software/messung-2026-12-02.md`). Es gibt noch keine Messung einer Bewegung und keine Validierung der Geschwindigkeit.**

## Inhalt

| Pfad | Inhalt |
|---|---|
| `docs/02_software/ble-protokoll.md` | BLE-Protokoll v0.2: GATT, UUIDs, Paketformate, Kommandos, Verhalten bei Verbindungsabbruch, OTA |
| `docs/02_software/architektur.md` | Rechenort, App-Framework, Repo-Struktur, Arbeiten ohne Hardware |
| `docs/02_software/signalpipeline.md` | Fehlerbudget, bekannte Schwächen der IMU-Auswertung und Gegenmassnahmen, Prüfplan |
| `docs/02_software/simulation.md` | Erste Ergebnisse der Pipeline auf simulierten Daten |
| `docs/02_software/messung-2026-12-02.md` | Erste Messung am echten Board: Abtastrate, Rauschen, Kalibrierung |
| `docs/02_software/auftrag-bauagent.md` | Auftrag an den Bau-Agenten: Funk-Test-Firmware und Web-App |
| `docs/02_software/usb-test.md` | Erster Test über USB-C: flashen, aufzeichnen, prüfen |
| `firmware/usb_logger_test/` | Wegwerf-Sketch für erste Rohdaten über USB (nicht die HAL) |
| `analysis/` | Python: Simulator, Pipeline, Logger-Leser, Tests |
| `docs/02_software/status.md` | Erledigt, offen, blockiert, nächster Schritt |

Die Dokumente verweisen auf `docs/shared/`, `docs/01_hardware/` und `docs/00_recherche/`. Diese liegen nicht in diesem Repo, sondern im Projekt-Arbeitsbereich, wo Hardware und Software abgestimmt werden.

## Geplante Struktur

```
firmware/app/    BLE, Zustandsautomat, Ringpuffer (baut auf der Hardware-Schicht auf)
protocol/        Testvektoren für das BLE-Protokoll
analysis/        Python-Referenz der Signalpipeline, Jupyter-Notebooks, Aufnahmen
web/             Web-Bluetooth-App (Vite, TypeScript)
app/             native App, Phase 2
```

## Meilensteine

- M0: BLE-Protokoll-Entwurf, Architektur, Repo-Struktur (Entwurf liegt vor)
- M1: Rohdaten per BLE in einer Web-Bluetooth-Seite live sichtbar, als CSV speicherbar
- M2: Offline-Algorithmus liefert plausible Geschwindigkeit und Wiederholungen
- M3: Live-Auswertung in der Web-App, erste Validierung gegen Video
- M4: App mit Speicherung, Load-Velocity-Profil, e1RM
- M5: Sync, OTA (optional)

## Lizenz

Noch nicht festgelegt.
