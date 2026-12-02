# Status Hardware

Letzte Aktualisierung: 02.12.2026 (Sitzung 16, Übergaben SW vom 02.12.2026, Testplan, HAL, Schläge)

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

- Sitzung 10: Juan hat bestellt (Belege als Screenshots gesehen, 29./30.11.2026). Abgleich mit der BOM:

| Shop | Bestellt | Passt zum Plan? |
|---|---|---|
| Bastelgarage | 2x XIAO nRF52840 Sense, CHF 44.70 mit Versand | Ja. Auftragsstatus im Beleg: "Warten auf Zahlung" |
| Galaxus (Conrad) | 3x Akku Akyga LP502030 | Ja (1 Stück mehr als geplant) |
| DigiKey | STEVAL-MKI251A (LSM6DSV320X), CHF 15.58 | Ja |
| DigiKey | Adafruit **4554** (ICM-20948, 1528-4554-ND), CHF 16.52 | **Nein.** Geplant war Adafruit 4502 (ISM330DHCX, 1528-4502-ND). Der ICM-20948 rauscht laut TDK stärker als die Onboard-IMU (230 µg/√Hz, 15 mdps/√Hz) und taugt nicht als Upgrade-Kandidat. Mein Preis CHF 16.52 stammte von der Produktseite des 4554, das hat die Verwechslung begünstigt |
| Galaxus (RS) | RS PRO Neodym Ø 8 x 4 mm, 10 Stück, Haftkraft 1,49 kg | **Nein.** Das Gehäuse v0.3 ist für Ø 12 x 3 mm ausgelegt (Tasche 12,3 x 3,2 mm). Entweder S-12-03-N nachbestellen oder CAD anpassen |
| Galaxus | Folia Mini-Magnete, 20 Stück | Nicht geplant, Masse unbekannt |
| gpath | 1x Gpath Pin (Original), EUR 109 | Nicht in der BOM, aber nützlich als Referenzgerät für M2 |

- Sitzung 11:
  - Juan hat den richtigen Adafruit 4502 (ISM330DHCX) bei DigiKey nachbestellt.
  - Entscheid Juan: Die bestellten Magnete Ø 8 x 4 mm werden übernommen. **Gehäuse v0.4**: je 3 Magnete in Gehäuse und Adapter, 2 im Kalibrierhalter, Gehäuse 13,2 mm hoch. Kollisionen neu gerechnet, keine. CAD, Exporte, `gehaeuse.md`, `bom.md` und 3D-Ansicht nachgeführt.
  - Entscheid Juan: Der Gpath Pin dient als Vergleich. Später wird geprüft, wie er sich an eine eigene Software anbinden lässt (Übergabe an den Software-Agenten).
  - Qwiic-Kabel in der Schweiz gesucht: Galaxus hat keines mit Dupont-Enden, BerryBase Schweiz listet SparkFun-Adapterkabel.

- Sitzung 12 (Rückmeldung Juan: Magnete schlecht platziert, Adapter-Magnete nicht erkennbar, Explosion zu klein, Teile nicht einzeln abfragbar, Verkabelung fehlt):
  - **Gehäuse v0.5:** Magnete neu verteilt (3 auf der Mittellinie, 1 am Board-Ende, je 4 in Gehäuse und Adapter, 2 im Kalibrierhalter). Litzenschacht verbreitert. Kollisionen neu gerechnet, keine.
  - **3D-Ansicht neu:** Explosion bis 300 %, Teile anklickbar mit Hüllmass, Gewicht, Funktion und Anschlüssen, Einzelansicht, Litzen im Modell, Gehäuse durchsichtig schaltbar, Adapter-Magnete eigene Farbe, Reiter «Verkabelung» mit Schaltbild.
  - **Neu `verdrahtung.md`:** Schaltung, Litzenführung, Bauteil-Pins, Prüfstand, Reihenfolge beim Löten.
  - Befund: Zu den Pads unter dem Board führt nur der Litzenschacht (1,4 x 6,3 mm), das ist eng.

- Sitzung 13 (Vorgabe Juan mit Skizzen: Magnete in die Schrägen zur Stange, nicht drei nebeneinander, an den Seiten ist Platz):
  - **Gehäuse v0.6:** Adapter mit 4 Magneten in den Schrägen (Schlitze von oben, nach dem Druck einkleben). Gehäuse und Adapter mit 3 Magnetpaaren im Dreieck an den Seiten. Kalibrierhalter ohne Magnete. Kollisionen neu gerechnet, keine.
  - 3D-Ansicht, CAD, Exporte und Doku nachgeführt.

- Sitzung 14 (02.12.2026, Fotos von Juan):
  - Geliefert: 2x XIAO nRF52840, STEVAL-MKI251A, Adafruit 4502, Adafruit 4554. Akkus und Magnete nicht gemeldet.
  - Auf dem Etikett des XIAO steht nur «XIAO-nRF52840» (Funkmodul, gilt für beide Varianten). Ob es die Sense-Variante ist, zeigt erst der erste Test (IMU am Bus `Wire1` auf 0x6A). Das Bauteil unten rechts mit Schallöffnung spricht für das Mikrofon der Sense [A].
  - Pinbelegung STEVAL-MKI251A vom Foto abgelesen, Prüfstand-Verdrahtung mit Adressen festgelegt (`verdrahtung.md` Kap. 5): LSM6DSV320X auf 0x6B, ISM330DHCX 0x6A, ICM-20948 0x69.

- Sitzung 15 (Rückmeldung Juan: das TPU-Band wird nicht gehalten und rutscht nach unten):
  - **Gehäuse v0.7:** Band liegt in einer Nut 0,4 mm tief in Unterteil und Deckel. Unten hält der Fuss, oben die Deckelkante. Gegenprobe gerechnet, Kollisionen keine. Aussenmass mit Band neu 54,6 x 31,6 mm.

- Sitzung 16 (Auftrag: drei Übergaben des Software-Agenten vom 02.12.2026 und Messbericht `docs/02_software/messung-2026-12-02.md` bearbeiten):
  - **Neu `firmware-hal.md`:** Start-Reihenfolge, Bewertung P0.14 beim Start (keine eigene Variant-Datei), Zeitbasis RTC2 (30,52 µs), IMU-Einstellung, FIFO-Tiefe konservativ (L5), Sättigung bei Vorzeichenumkehr, Vorschlag `hal_device_id()` und `hal_reboot()` (L2, L3).
  - **Neu `testplan.md`:** Inbetriebnahme M1, Prüfstand mit Busbudget, Versuche Klopftest, Stoss mit LSM6DSV320X, Halt beim Schlag, Fallversuch, Haltekraft, Verdrehen, Montagelagen, Kalibrierung, Funk.
  - **`gehaeuse.md` Kap. 14 und 15:** Schläge (Schockfestigkeit IMU, Halt der Magnete beim Schlag, Lage oben statt unten, Klettband beim Ablegen) und Hebelarm-Tabelle für die Software.
  - Die Datenblätter von ST (LSM6DS3TR-C, AN5130) konnte ich nicht lesen, das Abrufen der PDF brauchte eine Freigabe. Filter und Einschwingzeit bleiben deshalb offen.

## Ablage
- Massgebend für geteilte Dateien (`docs/shared/`, `docs/02_software/`) bleibt das Claude-Projekt. Sie liegen nicht im Hardware-Repository.
- `docs/01_hardware/` wird in beiden Ablagen geführt. Nach jeder Sitzung beide nachführen.
- Offen: Lizenz für das Repository (Entscheid Juan).

## Offen
- Juan: Lötausrüstung und Löterfahrung vorhanden? Davon hängt ab, wie Prüfstand und Einbau verdrahtet werden.
- Juan: Rückmeldung zur Magnetlage v0.6 (Parameter `MAG_POS`, `FLANK_X`, `FLANK_S` im Skript).
- Zu testen: Halt an der Stange und dünne Haut über den Flankenmagneten beim Ablegen, Magnet am Board-Ende gegen Spule, Sitz im Kalibrierhalter, Litzenschacht am echten Akku. DIL24-Adapter: Pin-Nummern mit Multimeter bestätigen.
- Erster Test XIAO: an einem Board erledigt (WHO_AM_I 0x6A, 428 Hz, Messung SW 02.12.2026). Welches Board, ist nicht notiert. Boards beschriften und das zweite messen (`testplan.md` T1, T2).
- Noch zu bestellen: Taster 6 x 6 x 4,3 mm, Qwiic-Kabel (Empfehlung: Adafruit 4209 mit Steckern, DigiKey 1528-4209-ND, dazu 4397 mit Buchsen), Schalter SS-12D00-G3, Steckbrett und Stiftleisten falls nicht vorhanden.
- Juan: PPK2 ja/nein, TPU jetzt oder später. Lizenz fürs Repository wählen.
- Vergleichs-IMUs: Arduino-Treiber LSM6DSV320X suchen, Pull-ups am MKI251A klären, Prüfstand-Halter konstruieren (Anforderungen in `testplan.md` Kap. 2). Prüfstand-Logger im Format des SW-Loggers.
- Die neuen Board-Fakten in `schnittstellen.md` (H7, H8) nachführen.
- Aus `abstimmung.md` Kap. 4: L2 und L3 als Vorschlag in `firmware-hal.md`, Quellen noch prüfen. L5 konservativ geplant, Messung in M1. L4 Einschwingzeit offen (Datenblatt, Messung T3).
- Filtereinstellung und Laufzeit Kreisel gegen Beschleunigung (Punkt 7 und SW 30.11.2026 Punkt 2): Datenblatt DocID030071 und AN5130 lesen.
- Eintrag von `firmware-hal.md` Kap. 3 und 5 und der Hebelarm-Tabelle in `schnittstellen.md`.
- Gehäuse: Boarddicke und USB-C-Überstand am echten Board messen. Bezugsquelle für Schalter SS-12D00-G3.
- Achszuordnung der IMU: Ableitung aus dem Datenblatt und Messung in M1 stehen aus.
- Nicht verifiziert: PCM beim Galaxus-Akku, Zertifizierung des XIAO-Moduls, Haltekraft der Magnete Ø 8 x 4 mm mit Abstand (Haltetest nach dem ersten Druck, bei Bedarf Bodenhaut dünner oder mehr Magnete).
- Nicht geprüft: Breakout für ICM-45686, Rauschwerte ISM330DHCX, Sensoren oberhalb der Consumer-Klasse, Versandkosten der Shops ausser DigiKey, ob DigiKey das PPK2 führt.

## Blockiert
- Probedruck mit Passungsprüfung, bis Akkus und Magnete da sind.
- Prüfstand, bis Stiftleisten gelötet sind oder Qwiic-Kabel da sind.

## Nächster Schritt
1. Juan: Boards beschriften, zweites Board mit dem Test-Logger messen (T1, T2).
2. Prüfstand-Halter konstruieren, Prüfstand-Logger schreiben, dann V2 (Stoss mit LSM6DSV320X).
3. Datenblatt und AN5130 lesen: Filter, Einschwingzeit. Danach `schnittstellen.md` nachführen.
4. `strombudget.md`.
5. Nach Lieferung der Akkus: Bauteile messen, CAD anpassen, Probedruck, dann V3 bis V5.
