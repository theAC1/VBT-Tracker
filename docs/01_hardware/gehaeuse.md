# Gehäuse-Entwurf v0.3

Stand 29.11.2026, Hardware-Agent. Status: Entwurf im CAD. Nichts gedruckt, nichts gemessen, keine Hardware vorhanden.

Legende: [B] belegt, [A] Annahme, [O] offen, [R] gerechnet (aus dem CAD-Modell).

- Drehbare 3D-Ansicht: https://claude.ai/artifact/UzR13NsSNYMbxKd7ib8v8k
- CAD-Quelle (parametrisch, Python/CadQuery): `docs/01_hardware/cad/vbt_gehaeuse.py`
- Exporte im Repository: `docs/01_hardware/cad/out/` (STEP der Baugruppe, STEP pro Druckteil, STL in Drucklage, Prüfbericht)
- Board-Frage: `docs/01_hardware/board-bewertung.md`

## 1. Versionen

| Version | Wesentliche Änderung |
|---|---|
| v0.1 | Erster Entwurf, Bauteile geschätzt |
| v0.2 | Board nach KiCad-Datei von Seeed, Gehäuse 1 mm schmaler, Adapter halb so schwer, Magnete und Litzen weg von der Antenne, Reset-Loch, Klettband-Führung |
| v0.3 | Taster von oben, Band über der Deckelfuge, Fasen, Kalibrierhalter als neues Teil |

### Was v0.3 ändert

| Thema | v0.2 | v0.3 | Warum |
|---|---|---|---|
| Taster | seitlich, gedrückt durch das TPU-Band | liegt unter dem Deckel, gedrückt von oben über eine Federzunge im Deckel | Seitlicher Druck schiebt den Sensor quer von der Stange. Druck von oben presst ihn auf die Stange. Zudem leichtgängiger |
| Tastertyp | 6 x 6 mm, Bauhöhe 5 mm | 6 x 6 mm, Bauhöhe 4,3 mm | Standardtyp, am leichtesten zu beschaffen |
| Seitenwand | Schlitz für den Tasterstössel | geschlossen | stabiler, dichter |
| TPU-Band | endet unter der Deckelfuge | reicht 0,8 mm über die Fuge | Staub- und Kreideschutz |
| Kanten | scharf | Fase 0,4 mm am Boden, 0,6 mm am Deckel | sauberer Sitz im Adapter trotz erster Druckschicht, angenehmer in der Hand |
| Kalibrierung | keine Vorrichtung | Kalibrierhalter mit 6 ebenen Aussenflächen | Das Gehäuse selbst hat wegen Band, Hebel und Stecker keine 6 sauberen Flächen |

## 2. Masse

| | Ziel | Entwurf v0.3 | gpath Pin |
|---|---|---|---|
| Gehäuse (L x B x H) | ca. 50 x 28 x 15 mm | 53 x 30 x 12,2 mm | 57 x 30 x 17 mm |
| mit TPU-Band | | 55,4 x 32,4 x 12,2 mm | |
| Hantel-Adapter | | 55,8 x 32,8 x 13,2 mm | |
| Kalibrierhalter | | 60 x 37 x 17 mm | |
| Höhe über der Stange (Ø 29, mit Adapter) | | 16,8 mm [R] | |

## 3. Teile

| Teil | Material | Zweck |
|---|---|---|
| Unterteil | PETG | Wanne mit 2 Magnettaschen, Akkufach, Board-Auflage, Bedienstreifen, 2 Schraubdome |
| Deckel | PETG | Platte 1,2 mm mit Rand, Federzunge für den Taster, 2 Schrauben M2, Rastnasen, LED-Fenster, Reset-Loch |
| TPU-Band | TPU | Stossschutz rundum und Abdeckung der Deckelfuge. Nur aussen, nicht im Kraftfluss |
| Hantel-Adapter | PETG | 90-Grad-Prisma für Ø 28 bis 29 mm, 2 Magnete, Rand, Klettband-Führung |
| Kalibrierhalter | PETG | Offene Schale, Sensor sitzt wie auf dem Adapter (Rand und 2 Magnete). 6 Aussenflächen zum Ablegen |
| Bauteile (Platzhalter) | | XIAO nRF52840 Sense, Akku LP502030, 6 Magnete Ø 12 x 3, Schiebeschalter, Taster, 2 Schrauben M2 x 6 |

## 4. Aufbau

Koordinaten wie in `schnittstellen.md` H3: X entlang der Stange, Z weg von der Stange, z = 0 ist die Auflagefläche.

```
 +Y  +--------------------------------+------------------+
     |                                | Reset  USB-C  LED|
     |          Akku 30 x 20          |  o    =====    * |
     |                              ==>  IMU             |
     |                        Litzen  |   XIAO Sense     |
     +--------------------       -----+     Antenne      |
     | Dom | Schalter |  (Litzen) |Taster|        | Dom  |
 -Y  +---------------------------------------------------+
       -X                                              +X
```

| z in mm | Inhalt |
|---|---|
| 0 bis 0,6 | Bodenhaut unter den Magneten |
| 0,6 bis 3,8 | Magnettaschen (Magnet 3,0 mm) |
| 3,8 bis 4,4 | Deckschicht über den Magneten |
| 4,4 bis 9,4 | Akku, darüber 1,6 mm für Schaumstoff und die Litzen zum Schalter |
| 5,9 bis 10,2 | Taster auf zwei Auflagen, Pins und Litzen darunter. 0,1 mm Luft zum Druckstück der Federzunge |
| 6,0 bis 7,2 | Leiterplatte auf einem Rahmen, darunter 1,6 mm für Lötstellen |
| bis 10,5 | USB-C-Buchse, 0,5 mm Luft zum Deckel |
| 11,0 bis 12,2 | Deckelplatte |

Federzunge: 4,4 mm breit, 1,2 mm dick, 11 mm von der Wurzel bis zum Druckstück, durch drei Schlitze von 0,5 mm freigestellt. Rechnerische Steifigkeit rund 3 N/mm, bei 0,3 mm Weg also unter 1 N zusätzlich zur Kraft des Tasters. [A, Balkenformel mit E = 2000 MPa]

## 5. Board-Fakten aus der Hersteller-Datei [B]

Quelle: KiCad-Projekt "Seeed Studio XIAO nRF52840 v1.3" im Repository Seeed-Studio/OPL_Kicad_Library (Lizenz CC BY-SA 4.0), Stand 23.06.2026. Übernommen sind nur Masse und Lagen. Die Datei enthält IMU und Mikrofon, gilt also auch für die Sense-Variante.

| Punkt | Wert | Bedeutung |
|---|---|---|
| Umriss | 20,955 x 17,78 mm | |
| Antenne | Chip-Antenne am Ende gegenüber USB-C | zeigt im Gehäuse zum Bedienstreifen |
| IMU LSM6DS3TR-C | 4,3 mm vom akkuseitigen Rand, 12,1 mm vom Antennen-Ende | im Gehäuse bei X 37,7 / Y 19,3 / Z 7,6 mm, 26,7 mm über der Stangenmitte (Ø 29, mit Adapter) [R] |
| IMU Pin SA0 | an GND | I2C-Adresse 0x6A bestätigt |
| IMU Ausrichtung | Pads 1 bis 4 zur USB-Seite, Pads 12 bis 14 zur Gehäuseseite +X | Achszuordnung noch nicht abgeleitet, Messung in M1 bleibt [O] |
| Akku-Pads (Unterseite) | VBAT und GND, 4,4 mm vom akkuseitigen Rand | Litzen kommen direkt vom Akku |
| Pin D1 (P0.03) | Randpad auf der Akkuseite, 15,6 mm vom Antennen-Ende | Anschluss Taster |
| SWD (Unterseite) | 4 Pads im Raster 2,54 mm nahe USB-C: SWDIO, SWDCLK, RESET, GND | |
| LEDs | RGB und Lade-LED nebeneinander an der Ecke bei USB-C | Deckelfenster liegt darüber |
| Reset-Taster | neben USB-C | Loch im Deckel |
| Quarz 32,768 kHz | bestückt | Taktquelle hardwareseitig vorhanden. Ob die Firmware ihn nutzt, ist Einstellung [O] |
| Spule 10 µH | bestückt | Spannungswandler des nRF52840 ist nutzbar |
| Spannungsteiler Akku | 1 MΩ / 510 kΩ, je 1 % | Forenangabe bestätigt, Faktor 0,3377 |
| Ladewiderstände | 2 x 2,7 kΩ | passt zu 50 / 100 mA |

Nicht aus der Datei: Dicke der Leiterplatte (dort steht der KiCad-Standardwert 1,6 mm). Verwendet sind 1,2 mm und 4,5 mm Gesamtdicke aus der Messung eines Nutzers an einem XIAO [A].

## 6. Wie die Anforderungen gelöst sind

| Anforderung | Lösung |
|---|---|
| IMU starr montiert | Board liegt auf einem festen Rahmen, die IMU sitzt 4 mm neben der unterstützten Kante. Fixierung mit dünnem Klebeband ohne Schaum oder zwei Tropfen Kleber, Niederhalter im Deckel mit 0,1 mm Luft |
| Magnettaschen | 2 Scheibenmagnete Ø 12 x 3 im Boden, 0,6 mm Haut, Druckpause |
| Gewichtsstapel | Gehäuse direkt mit dem flachen Boden auf die Stahlplatte |
| Langhantel Ø 28 bis 29 | Adapter mit 90-Grad-Prisma, zwei Linien Kontakt. Luft zur Mittelfläche 0,35 mm (Ø 29) bzw. 0,14 mm (Ø 28) [R] |
| Nicht magnetische Stangen | Klettband 20 mm um Stange, Adapter und Gehäuse, Aussparungen am Adapter halten es |
| TPU-Dämpfung | Band aussen, Auflageflächen bleiben hartes PETG |
| USB-C-Zugang | Schlitz in der Längswand, aussen 0,8 mm Senke für den Steckergriff |
| SWD-Pads | Akku liegt neben dem Board. Zugang: Band ab, Deckel ab, Board ausheben |
| Reset und Bootloader | Loch im Deckel, Doppeltipp mit einer Büroklammer |
| Taster | von oben über die Federzunge, Kraft geht auf die Stange |
| Hauptschalter | liegt im Bedienstreifen, Hebel durch ein Fenster im Band |
| 6-Lagen-Kalibrierung | Sensor in den Kalibrierhalter setzen, Halter nacheinander auf alle 6 Flächen legen. Die Auswertung braucht nur Ruhe in 6 verschiedenen Lagen, keine exakten Winkel [A] |
| Funk | Antenne zeigt zur Aussenwand, darunter und davor keine Litzen und kein Kunststoff. Abstand zu Magnet 7,6 mm, zu Akku 6,9 mm, zur Schraube 9,2 mm [R] |

Litzenführung: Akku-Minus direkt durch die Lücke im Trennsteg zum GND-Pad. Akku-Plus über die Akku-Oberseite zum Schalter und von dort zurück zum VBAT-Pad. Tasterlitzen ebenso zu D1 und GND. Nichts läuft an der Antenne vorbei.

## 7. Druck auf dem X2D (Vorschlag, nicht getestet) [A]

| Teil | Material | Lage | Stützen | Druckpause |
|---|---|---|---|---|
| Unterteil | PETG | Boden auf dem Bett | keine | bei z = 3,8 mm: 2 Magnete einlegen, gleiche Polung, mit Sekundenkleber sichern |
| Deckel | PETG | Aussenseite auf dem Bett (STL ist schon gedreht) | keine | |
| Hantel-Adapter | PETG | Standflächen auf dem Bett, Prisma nach unten | keine | bei z = 11,6 mm: 2 Magnete, Polung so, dass sie die Gehäusemagnete anziehen |
| Kalibrierhalter | PETG | Boden auf dem Bett | keine | bei z = 3,8 mm: 2 Magnete, Polung wie beim Adapter |
| Band | TPU | als Ring stehend | keine | |

- Schichthöhe 0,2 mm. Pausenhöhen und Böden liegen auf diesem Raster.
- Unterteil mit 3 Wandlinien, 4 Deck- und Bodenschichten, 20 % Füllung.
- Deckel: Die Schlitze der Federzunge sind 0,5 mm breit. Falls sie zulaufen, mit einem Cutter nachziehen.
- Band im Modell ohne Untermass. Für festen Sitz 1 bis 2 % kleiner skalieren und ausprobieren.
- TPU nur über die Hauptdüse, nicht über das AMS (siehe `bom.md`).
- Magnete vor dem Weiterdrucken einkleben, Polung mit Stift markieren.

## 8. Gewicht (Schätzung) [R/A]

| Posten | v0.1 | v0.2 | v0.3 |
|---|---|---|---|
| Unterteil, Deckel, Band (voll gefüllt gerechnet) | 15,5 g | 15,2 g | 15,4 g |
| Akku 6, Board ca. 3 [A], 2 Magnete 5,2, Kleinteile ca. 2 [A] | 16,1 g | 16,1 g | 16,2 g |
| **Sensor ohne Adapter** | ca. 32 g | ca. 31 g | **ca. 32 g** |
| Adapter mit 2 Magneten | 22,5 g | 14,0 g | 14,1 g |
| Kalibrierhalter mit 2 Magneten (bleibt zu Hause) | | | 21,7 g |

Mit 20 % Füllung im Boden dürfte der Sensor bei rund 28 g landen [A]. Original: 32 g.

## 9. Prüfung

- Durchdringungen zwischen allen Druckteilen und Bauteilen gerechnet: keine, ausser Schraube im Kernloch (gewollt) [R].
- Sensor mit Band im Kalibrierhalter: keine Durchdringung [R].
- Stange Ø 29 durchdringt den Adapter nicht [R].
- STL-Dateien liegen flach auf z = 0, Grössen stimmen mit dem Modell überein [R].
- Kontrollbilder aus vier Blickwinkeln angesehen (Innenraum mit Taster, Deckel mit Federzunge, Kalibrierhalter).
- Nicht geprüft: alles, was echte Bauteile oder einen Druck braucht.

## 10. Annahmen und Risiken

1. **Boarddicke und USB-C-Überstand** stammen nicht vom Hersteller. Am echten Board messen. [A]
2. **Federzunge.** Steifigkeit und Dauerfestigkeit von PETG sind gerechnet, nicht getestet. Falls sie zu hart ist: Zunge im Skript verlängern (`TNG_X0`) oder dünner drucken. Die Schlitze öffnen das Gehäuse um 0,5 mm, bei Bedarf mit einem Aufkleber abdecken. [O]
3. **Taster** sitzt 0,35 mm in die Wand eingelassen, weil er 6,0 mm breit ist und der Streifen 5,5 mm. Die Wand ist dort oberhalb der Auflage 1,2 mm dick. [A]
4. **Abschirmblech** auf dem Board ist als Platzhalter gezeichnet. [A]
5. **Schalter.** SS-12D00-G3 wird von mehreren Herstellern mit leicht anderen Massen geführt, gezeichnet ist die grösste Hülle. Bezugsquelle in der Schweiz offen. [O]
6. **Haltekraft.** Pro Magnet nennt der Händler 2,4 kg direkt auf Stahl und 490 g Verschiebekraft. An der Stange liegen 0,6 mm Kunststoff plus bis 0,35 mm Luft dazwischen, zwischen Gehäuse- und Adaptermagnet 1,0 mm. Wie viel davon übrig bleibt, habe ich nicht gefunden. Nur der Test zeigt, ob es beim Ablegen hält. [O]
7. **Funk.** Stahlstange, Magnete und Akku liegen in der Nähe der Antenne. Reichweite testen. [O]
8. **Deckelverschluss.** 2 Schrauben M2 in PETG plus Rastnasen, ungetestet. [O]
9. **LED-Sichtbarkeit.** 3,8 mm Luft zwischen LED und Fenster. Helles oder transparentes PETG für den Deckel hilft. [A]
10. **Kalibrierhalter.** Ebenheit und Rechtwinkligkeit hängen vom Druck ab. Für die Kalibrierung genügt das voraussichtlich, als Winkelnormal taugt der Halter nicht. [A]

## 11. Was noch optimiert werden könnte (nicht in v0.3)

| Idee | Gewinn | Warum noch nicht |
|---|---|---|
| Hauptschalter weglassen | Gehäuse rund 8 mm kürzer im Streifen, ein Bauteil weniger, dichter | Erst wenn der Sleep-Strom in M3 gemessen und klein ist |
| Taster weglassen, Tippen auf das Gehäuse über die IMU erkennen | noch ein Bauteil weniger, Deckel ohne Schlitze | Braucht Firmware und Abstimmung mit dem Software-Agenten (L8). Die IMU kann Tap und Doppel-Tap laut Datenblatt erkennen [B] |
| Kleinerer Akku (150 mAh) | 5 mm kürzer, 1 mm flacher | Kostet Laufzeit und war teurer. Entscheid nach dem gemessenen Strombudget |
| Externe IMU | weniger Rauschen, grösserer Messbereich | Erst wenn die Vergleichsmessung in M2 zeigt, dass die Onboard-IMU begrenzt. Siehe `board-bewertung.md` |
| Stärkere oder grössere Magnete im Adapter | mehr Halt beim Ablegen | Erst nach dem Haltetest |
| IMU näher an die Stangenachse | kleinerer Hebelarm bei Drehung der Stange | Bringt wenige Millimeter, der grösste Teil ist der Stangenradius. Rechnerisch korrigierbar |
| Wandstärke 1,2 statt 1,6 mm | 0,8 mm kleiner in Länge und Breite | Erst nach dem Falltest |
| Lichtleiter für die LED | bessere Sichtbarkeit | Erst wenn der Probedruck zeigt, dass das Fenster nicht reicht |
| Eigene Platine | deutlich kleiner | Arbeitsregel: erst wenn der Prototyp funktioniert |

## 12. Auswirkungen auf die BOM

- Magnete: 6 Stück Ø 12 x 3 (2 Gehäuse, 2 Adapter, 2 Kalibrierhalter). Das 10er-Pack reicht.
- Schiebeschalter Typ SS-12D00-G3 (Hebel 3 mm), 2 Stück.
- Taster 6 x 6 mm, Bauhöhe 4,3 mm, 2 Stück.
- Schrauben 2 x M2 x 6, Kopf höchstens Ø 3,8 mm.
- Klettband 20 mm, ca. 20 cm.
- Schaumstoffpolster ca. 2 mm, dünnes doppelseitiges Klebeband.

## 13. Nächste Schritte

1. Nach Lieferung: Board, Akku, Schalter und Taster messen, Parameter anpassen, neu exportieren.
2. Probedruck Unterteil und Deckel in PETG: Passung, Federzunge, Rastnasen.
3. `testplan.md`: Klopftest, Haltekraft an Stange und Gewichtsstapel, Ablegen der Hantel, Funkreichweite, 6-Lagen-Kalibrierung im Halter.
4. Achszuordnung der IMU aus Pad-Lage und Datenblatt ableiten und in M1 durch Messung bestätigen.
