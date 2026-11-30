# Status Hardware

Letzte Aktualisierung: 30.11.2026 (Sitzung 9, Ablage im GitHub-Repository)

## Erledigt
- Sitzung 1 (M0): `bom.md`, Hardware-Teil von `schnittstellen.md` (H1 bis H8), Übergaben und Entscheide.
- Sitzung 2: Gehäuse-Entwurf v0.1 im CAD.
- Sitzung 3: Gehäuse v0.2. Board-Geometrie aus der KiCad-Datei von Seeed, Adapter leichter, Magnete und Litzen weg von der Antenne.
- Sitzung 4: `board-bewertung.md` (Board reicht für den Prototyp) und Gehäuse v0.3 (Taster von oben über eine Federzunge, TPU-Band über der Deckelfuge, Fasen, Kalibrierhalter). 3D-Ansicht: https://claude.ai/artifact/UzR13NsSNYMbxKd7ib8v8k
- Sitzung 5: `board-bewertung.md` Kap. 4, IMU-Markt über Galaxus hinaus.
- Sitzung 6: Juan hat beide Vergleichs-IMUs freigegeben (LSM6DSV320X-Adapter und ISM330DHCX-Breakout). `bom.md` Kap. 2b, Übergabe an den Software-Agenten.
- Sitzung 7: Warenkörbe füllen war nicht möglich (kein Browser erreichbar). Bestellliste mit Direktlinks pro Shop an Juan gegeben.
- Sitzung 8: Adafruit 4502 ist bei BerryBase Schweiz nicht lieferbar (Screenshot von Juan). Ausweichen auf DigiKey Schweiz, 1528-4502-ND.
- Sitzung 9:
  - Hardware-Doku und CAD liegen neu im Repository https://github.com/theAC1/VBT-Tracker-Hardware (gleiche Pfade wie im Claude-Projekt, dazu `README.md` und die CAD-Exporte unter `docs/01_hardware/cad/out/`).
  - `bom.md` nachgeführt: falsche Lagerangabe BerryBase korrigiert, DigiKey ist Hauptweg für beide Vergleichs-IMUs, Taster KHT66PV43, Preis S-10-03-N, Qwiic-Kabel, Bestellliste nach Shop.
  - `board-bewertung.md`: Entscheid von Juan zu den Vergleichs-IMUs eingetragen.

## Ablage
- Massgebend für geteilte Dateien (`docs/shared/`, `docs/02_software/`) bleibt das Claude-Projekt. Sie liegen nicht im Hardware-Repository.
- `docs/01_hardware/` wird in beiden Ablagen geführt. Nach jeder Sitzung beide nachführen.
- Offen: Lizenz für das Repository (Entscheid Juan).

## Offen
- Juan: Bestellung auslösen. PPK2 ja/nein, TPU jetzt oder später, vorhandenes Werkzeug und Kleinteile (Dupont-Kabel, Lochraster).
- Juan: Lizenz fürs Repository wählen.
- DigiKey: Lagerbestand Adafruit 4502 prüfen, konkrete Artikel für Qwiic-Kabel, Taster und Schalter heraussuchen. Auf Wunsch Warenkorb über den Browser füllen.
- Vergleichs-IMUs: Pinbelegung DIL24-Adapter und Adresse des LSM6DSV320X am Datenblatt prüfen, Arduino-Treiber suchen, Prüfstand-Halter konstruieren.
- Die neuen Board-Fakten in `schnittstellen.md` (H7, H8) nachführen.
- Aus `abstimmung.md` Kap. 4, noch nicht bearbeitet: L2 `hal_device_id()`, L3 `hal_reboot()`, L5 FIFO-Tiefe, L4 Einschwingzeit der IMU.
- Gehäuse: Boarddicke und USB-C-Überstand am echten Board messen. Bezugsquelle für Schalter SS-12D00-G3.
- Achszuordnung der IMU: Ableitung aus dem Datenblatt und Messung in M1 stehen aus.
- Software-Agent: Bestätigung zu Achsdrehung, Block-Callback, Akku-Eckwert 3,50 V, Funktion des Tasters (L8), Aufzeichnung der Vergleichs-IMUs.
- Nicht verifiziert: PCM beim Galaxus-Akku, Zertifizierung des XIAO-Moduls, Haltekraft der Magnete mit Abstand.
- Nicht geprüft: Breakout für ICM-45686, Rauschwerte ISM330DHCX, Sensoren oberhalb der Consumer-Klasse, Versandkosten der Shops ausser DigiKey, ob DigiKey das PPK2 führt.
- Noch zu dokumentieren: Filtereinstellung der IMU (Punkt 7 des Software-Agenten).

## Blockiert
- Probedruck mit Passungsprüfung und alles mit echter Hardware, bis bestellt und geliefert ist.

## Nächster Schritt
1. Bestellung durch Juan.
2. Datenblatt des DIL24-Adapters lesen, `verdrahtung.md` mit Prüfstand (3 IMUs) und Produkt.
3. `schnittstellen.md` nachführen (Board-Fakten, L2, L3, L5, L4).
4. `firmware-hal.md`, `strombudget.md`, `testplan.md` (mit IMU-Vergleich).
5. Nach Lieferung: Bauteile messen, CAD-Parameter anpassen, Probedruck.
