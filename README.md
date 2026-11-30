# VBT Tracker, Hardware

Hardware für einen selbst gebauten Sensor für Velocity-Based Training (VBT): ein kleines Gerät mit Beschleunigungs- und Drehratensensor, das magnetisch an der Hantel oder am Gewichtsstapel sitzt und Rohdaten per Bluetooth an eine App schickt.

**Stand 30.11.2026: Entwurf.** Die Bauteile sind bestellt, es ist nichts gedruckt und nichts gemessen. Alle Angaben stammen aus Datenblättern, Herstellerdateien und dem CAD-Modell. Annahmen sind in den Dokumenten mit [A] markiert, Offenes mit [O].

## Inhalt

| Pfad | Inhalt |
|---|---|
| `docs/01_hardware/status.md` | Stand, offene Punkte, nächste Schritte |
| `docs/01_hardware/bom.md` | Stückliste, Bezugsquellen, Bestellliste, Board-Fallen |
| `docs/01_hardware/gehaeuse.md` | Gehäuse-Entwurf v0.6: Aufbau, Masse, Druckhinweise, Risiken |
| `docs/01_hardware/board-bewertung.md` | Warum das XIAO nRF52840 Sense, IMU-Vergleich |
| `docs/01_hardware/verdrahtung.md` | Schaltung, Litzenführung, Prüfstand, Reihenfolge beim Löten |
| `docs/01_hardware/cad/vbt_gehaeuse.py` | Parametrisches CAD-Modell (Python, CadQuery) |
| `docs/01_hardware/cad/out/` | Exporte: STEP der Baugruppe und der Druckteile, STL in Drucklage, Prüfbericht |

## Eckdaten des Entwurfs

- Board: Seeed XIAO nRF52840 Sense (nRF52840, IMU LSM6DS3TR-C, Akkulader an Bord)
- Akku: LiPo 250 mAh, 30 x 20 x 5 mm
- Gehäuse: 53 x 30 x 13,2 mm, PETG, mit TPU-Band aussen, rund 33 g
- Befestigung: 3 Magnete Ø 8 x 4 mm im Boden, separater Adapter mit 90-Grad-Prisma für Stangen Ø 28 bis 29 mm und 4 Magneten in den Schrägen
- 3D-Ansicht mit Explosion, Teile-Infos und Schaltbild: https://claude.ai/artifact/UzR13NsSNYMbxKd7ib8v8k

## CAD neu erzeugen

```
pip install cadquery
python3 docs/01_hardware/cad/vbt_gehaeuse.py
```

Das Skript schreibt nach `docs/01_hardware/cad/out/` und gibt einen Prüfbericht aus (Kollisionen, Masse, Gewichte). Erstellt mit CadQuery 2.8.0. Die Datei `model.json` (Netz für die 3D-Ansicht) wird ebenfalls erzeugt, liegt aber nicht im Repository.

## Hinweise

- Die Dokumente verweisen an einigen Stellen auf `docs/shared/...` und `docs/02_software/...`. Diese Dateien (Schnittstelle zur Software, Übergaben, BLE-Protokoll) liegen nicht in diesem Repository.
- Masse und Bauteillagen des Boards stammen aus der KiCad-Datei von Seeed (Repository Seeed-Studio/OPL_Kicad_Library, CC BY-SA 4.0). Übernommen wurden nur Zahlenwerte, keine Dateien.
- LiPo-Akkus nur mit Schutzschaltung verwenden und nicht unbeaufsichtigt laden.
- Lizenz: noch nicht festgelegt.
