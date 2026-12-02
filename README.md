# VBT Tracker

Open-Source-Sensor für Velocity-Based Training (VBT): ein kleines Gerät mit Beschleunigungs- und Drehratensensor, das magnetisch an der Hantel sitzt und Rohdaten per Bluetooth an eine App schickt. Hardware, Firmware, Signalverarbeitung und App in einem Repository.

**Stand 02.12.2026: Prototyp.** Ein Board lief über USB, Abtastrate, Rauschen und eine erste Kalibrierung sind gemessen, der Weg eines Hubs stimmt auf rund 1 % im Mittel (`docs/02_software/messung-2026-12-02.md`). Funk-Firmware und Web-App sind gebaut, aber noch nie auf Hardware gelaufen. Keine Validierung der Geschwindigkeit an der Hantel.

## Aufbau

| Pfad | Inhalt | Pflegt |
|---|---|---|
| `docs/shared/` | Schnittstelle, Übergaben, Entscheide, Abstimmung | beide Agenten |
| `docs/01_hardware/` | Stückliste, Gehäuse und CAD, Verdrahtung, HAL, Testplan, Status | Hardware-Agent |
| `docs/02_software/` | BLE-Protokoll, Architektur, Signalpipeline, Messberichte, Aufträge, Status | Software-Agent |
| `docs/00_recherche/` | Ausgangslage gpath Pin | |
| `docs/agent-prompts/` | Aufträge der Agenten | Juan |
| `protocol/` | Protokoll-Referenz in Python und Testvektoren | Bau-Agent |
| `firmware/usb_logger_test/` | Test-Logger über USB, lief am Board | Software-Agent |
| `firmware/ble_logger_test/` | Funk-Test-Firmware, nur übersetzt | Bau-Agent |
| `web/` | Web-App (Vite, TypeScript, Web Bluetooth) | Bau-Agent |
| `analysis/` | Signalpipeline in Python, Simulator, Aufnahmen, Auswerteskripte | Software-Agent |

Einstieg: `docs/01_hardware/status.md` und `docs/02_software/status.md`.

## Regeln für die Ablage

- **Git ist massgebend** (Entscheid Juan, 02.12.2026). Das Claude-Projekt "VBT Tracker" ist eine Lesekopie für die Chats. Wer eine Datei ändert, ändert sie zuerst hier und legt sie danach unverändert ins Projekt.
- Jeder Agent schreibt nur in seinem Bereich (Tabelle oben). In `docs/shared/` wird angehängt, nicht ersetzt. Fremde Einträge bleiben unverändert.
- Der Bau-Agent arbeitet auf Branches mit Pull Request, siehe `docs/02_software/auftrag-bauagent.md`.
- Vorgeschichte: Bis 02.12.2026 gab es die Repositories VBT-Tracker-Software (jetzt dieses) und VBT-Tracker-Hardware. Dessen Verlauf ist hier eingezogen, es wird archiviert.

## Meilensteine

- M0: BLE-Protokoll-Entwurf, Architektur, BOM (erledigt)
- M1: Rohdaten per BLE in der Web-App live sichtbar und speicherbar (gebaut, Abnahme am Board offen)
- M2: Offline-Algorithmus liefert plausible Geschwindigkeit und Wiederholungen, Gehäuse v1 gedruckt
- M3: Live-Auswertung in der Web-App, erste Validierung gegen Video, Strombudget gemessen
- M4: App mit Speicherung, Load-Velocity-Profil, e1RM
- M5: Sync, OTA (optional)

## Lizenz

Noch nicht festgelegt.
