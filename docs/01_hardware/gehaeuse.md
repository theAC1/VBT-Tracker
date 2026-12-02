# Gehäuse-Entwurf v0.7

Stand 02.12.2026, Hardware-Agent. Status: Entwurf im CAD. Nichts gedruckt, nichts gemessen. Board und Vergleichs-IMUs sind geliefert, Akkus und Magnete noch nicht.

Legende: [B] belegt, [A] Annahme, [O] offen, [R] gerechnet (aus dem CAD-Modell).

- Drehbare 3D-Ansicht: https://claude.ai/artifact/UzR13NsSNYMbxKd7ib8v8k
- CAD-Quelle (parametrisch, Python/CadQuery): `docs/01_hardware/cad/vbt_gehaeuse.py`
- Exporte im Repository: `docs/01_hardware/cad/out/` (STEP der Baugruppe, STEP pro Druckteil, STL in Drucklage, Prüfbericht)
- Board-Frage: `docs/01_hardware/board-bewertung.md`
- Verdrahtung: `docs/01_hardware/verdrahtung.md`

## 1. Versionen

| Version | Wesentliche Änderung |
|---|---|
| v0.1 | Erster Entwurf, Bauteile geschätzt |
| v0.2 | Board nach KiCad-Datei von Seeed, Gehäuse 1 mm schmaler, Adapter halb so schwer, Magnete und Litzen weg von der Antenne, Reset-Loch, Klettband-Führung |
| v0.3 | Taster von oben, Band über der Deckelfuge, Fasen, Kalibrierhalter als neues Teil |
| v0.4 | Magnete nach Bestellung von Juan: Ø 8 x 4 mm statt Ø 12 x 3 mm, je 3 in Gehäuse und Adapter. Gehäuse und Adapter je 1 mm höher |
| v0.5 | Magnete neu verteilt: 3 auf der Mittellinie, 1 am Board-Ende, je 4 in Gehäuse und Adapter. Litzenschacht breiter. Litzen und Teile-Infos in der 3D-Ansicht |
| v0.6 | Vorgabe Juan: 4 Magnete in den Schrägen des Adapters zur Stange. Gehäuse und Adapter mit 3 Magnetpaaren im Dreieck an den Seiten. Kalibrierhalter ohne Magnete |
| v0.7 | Rückmeldung Juan: TPU-Band rutscht nach unten weg. Band liegt jetzt in einer Nut 0,4 mm tief, unten hält der Fuss des Unterteils, oben die Deckelkante |

### Was v0.3 ändert

| Thema | v0.2 | v0.3 | Warum |
|---|---|---|---|
| Taster | seitlich, gedrückt durch das TPU-Band | liegt unter dem Deckel, gedrückt von oben über eine Federzunge im Deckel | Seitlicher Druck schiebt den Sensor quer von der Stange. Druck von oben presst ihn auf die Stange. Zudem leichtgängiger |
| Tastertyp | 6 x 6 mm, Bauhöhe 5 mm | 6 x 6 mm, Bauhöhe 4,3 mm | Standardtyp, am leichtesten zu beschaffen |
| Seitenwand | Schlitz für den Tasterstössel | geschlossen | stabiler, dichter |
| TPU-Band | endet unter der Deckelfuge | reicht 0,8 mm über die Fuge | Staub- und Kreideschutz |
| Kanten | scharf | Fase 0,4 mm am Boden, 0,6 mm am Deckel | sauberer Sitz im Adapter trotz erster Druckschicht, angenehmer in der Hand |
| Kalibrierung | keine Vorrichtung | Kalibrierhalter mit 6 ebenen Aussenflächen | Das Gehäuse selbst hat wegen Band, Hebel und Stecker keine 6 sauberen Flächen |

### Was v0.4 bis v0.6 ändern

Juan hat RS PRO Neodym-Scheiben Ø 8 x 4 mm bestellt (10 Stück, Haftkraft 1,49 kg laut Händler). Das Gehäuse übernimmt diese Magnete.

- Die Magnete sind 1 mm höher als geplant. Deshalb ist der Boden 5,4 statt 4,4 mm dick und das Gehäuse 13,2 statt 12,2 mm hoch. Der Innenraum ist unverändert. Der Adapter ist ebenfalls 1 mm höher, damit die Flanken des Prismas gleich lang bleiben. (v0.4)
- **Lage in v0.6 (Vorgabe Juan):**
  - **Adapter zur Stange:** 4 Magnete in den beiden Schrägen des Prismas, je 2 pro Flanke bei X 16 und 30 mm, senkrecht zur Flanke. Die Stange berührt die Flanken genau dort. Zwischen Magnet und Stange liegen 0,5 mm Kunststoff und in der Magnetmitte 0,14 mm Luft (Ø 29) bzw. 0,08 mm (Ø 28). [R] Die Magnete ziehen von beiden Seiten und zentrieren den Adapter auf der Stange.
  - **Einbau der Flankenmagnete:** Schlitze, die nach oben offen sind, mit einem Sitz unter 45 Grad. Die Magnete werden nach dem Druck von oben eingelegt und geklebt. Die Stange zieht sie gegen den Sitz, sie können nicht herausgezogen werden. Keine Druckpause, später austauschbar.
  - **Gehäuse zum Adapter:** 3 Magnetpaare im Dreieck an den Seiten statt in einer Reihe: zwei Ecken am Akku-Ende (X 6 / Y 5,5 und 24,5) und die Ecke bei USB-C (X 39,6 / Y 23,8). Drei Punkte weit auseinander halten das Gehäuse eben und richten es aus.
- **Warum am Board-Ende nur ein Magnet:** Unter dem Board liegen zwei Sperrzonen für die Gehäusemagnete. Die Chip-Antenne (Metall in der Nähe verstimmt sie) und die Spule des Spannungswandlers (ein starker Magnet direkt darunter kann sie sättigen, auf der Achse wären es über 100 mT [A, Rechnung]). Die Ecke bei USB-C ist die einzige Stelle am Board-Ende mit Abstand zu beiden. Die Flankenmagnete im Adapter liegen rund 15 mm tiefer und sind davon nicht betroffen. [A]
- **Warum die Flankenmagnete in der Mitte und nicht an den Enden:** An den Enden sitzen die oberen Magnete für das Gehäuse. Das Prisma selbst ist 55,8 mm lang und richtet den Adapter an der Stange aus, die Magnete müssen nur ziehen.
- Rechnerisch 3 x 1,49 = 4,5 kg auf flachem Stahl (Gewichtsstapel). An der Stange ziehen 4 Magnete schräg unter 45 Grad. [B Händlerwerte direkt auf Stahl, Summen sind Näherungen]
- Der Kalibrierhalter hat keine Magnete mehr, weil alle 10 verplant sind (3 + 3 + 4). Er hält den Sensor über einen engen Sitz am TPU-Band.
- Litzenschacht zwischen Akku und Board von 3,9 auf 6,3 mm verbreitert.
- 3D-Ansicht: Explosion bis 300 %, jedes Teil anklickbar mit Massen und Anschlüssen, Einzelansicht, Litzen eingezeichnet, Gehäuse durchsichtig schaltbar, Reiter «Verkabelung».

## 2. Masse

| | Ziel | Entwurf v0.7 | gpath Pin |
|---|---|---|---|
| Gehäuse (L x B x H) | ca. 50 x 28 x 15 mm | 53 x 30 x 13,2 mm | 57 x 30 x 17 mm |
| mit TPU-Band | | 54,6 x 31,6 x 13,2 mm | |
| Hantel-Adapter | | 55,8 x 32,8 x 14,2 mm | |
| Kalibrierhalter | | 59,7 x 36,7 x 15,8 mm | |
| Höhe über der Stange (Ø 29, mit Adapter) | | 18,8 mm [R] | |

## 3. Teile

| Teil | Material | Zweck |
|---|---|---|
| Unterteil | PETG | Wanne mit 3 Magnettaschen, Akkufach, Board-Auflage, Bedienstreifen, 2 Schraubdome |
| Deckel | PETG | Platte 1,2 mm mit Rand, Federzunge für den Taster, 2 Schrauben M2, Rastnasen, LED-Fenster, Reset-Loch |
| TPU-Band | TPU | Stossschutz rundum und Abdeckung der Deckelfuge. Liegt in einer Nut 0,4 mm tief zwischen Fuss des Unterteils (z 0 bis 1,5 mm) und Deckelkante (ab z 12,6 mm), kann weder nach unten noch nach oben abrutschen. Montage: Band von oben auf das Unterteil schieben, dann Deckel schliessen. Nicht im Kraftfluss |
| Hantel-Adapter | PETG | 90-Grad-Prisma für Ø 28 bis 29 mm, 7 Magnete (4 in den Schrägen zur Stange, 3 oben für das Gehäuse), Rand, Klettband-Führung |
| Kalibrierhalter | PETG | Offene Schale, Sensor sitzt eng über das TPU-Band, ohne Magnete. 6 Aussenflächen zum Ablegen |
| Bauteile (Platzhalter) | | XIAO nRF52840 Sense, Akku LP502030, 10 Magnete Ø 8 x 4, Schiebeschalter, Taster, 2 Schrauben M2 x 6 |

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
| 0,6 bis 4,8 | Magnettaschen (Magnet 4,0 mm) |
| 4,8 bis 5,4 | Deckschicht über den Magneten |
| 5,4 bis 10,4 | Akku, darüber 1,6 mm für Schaumstoff und die Litzen zum Schalter |
| 6,9 bis 11,2 | Taster auf zwei Auflagen, Pins und Litzen darunter. 0,1 mm Luft zum Druckstück der Federzunge |
| 7,0 bis 8,2 | Leiterplatte auf einem Rahmen, darunter 1,6 mm für Lötstellen |
| bis 11,5 | USB-C-Buchse, 0,5 mm Luft zum Deckel |
| 12,0 bis 13,2 | Deckelplatte |

Federzunge: 4,4 mm breit, 1,2 mm dick, 11 mm von der Wurzel bis zum Druckstück, durch drei Schlitze von 0,5 mm freigestellt. Rechnerische Steifigkeit rund 3 N/mm, bei 0,3 mm Weg also unter 1 N zusätzlich zur Kraft des Tasters. [A, Balkenformel mit E = 2000 MPa]

## 5. Board-Fakten aus der Hersteller-Datei [B]

Quelle: KiCad-Projekt "Seeed Studio XIAO nRF52840 v1.3" im Repository Seeed-Studio/OPL_Kicad_Library (Lizenz CC BY-SA 4.0), Stand 23.06.2026. Übernommen sind nur Masse und Lagen. Die Datei enthält IMU und Mikrofon, gilt also auch für die Sense-Variante.

| Punkt | Wert | Bedeutung |
|---|---|---|
| Umriss | 20,955 x 17,78 mm | |
| Antenne | Chip-Antenne am Ende gegenüber USB-C | zeigt im Gehäuse zum Bedienstreifen |
| IMU LSM6DS3TR-C | 4,3 mm vom akkuseitigen Rand, 12,1 mm vom Antennen-Ende | im Gehäuse bei X 37,7 / Y 19,3 / Z 8,6 mm, 28,7 mm über der Stangenmitte (Ø 29, mit Adapter) [R] |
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
| Magnettaschen | 3 Scheibenmagnete Ø 8 x 4 im Boden, als Dreieck an den Seiten, 0,6 mm Haut, Druckpause |
| Gewichtsstapel | Gehäuse direkt mit dem flachen Boden auf die Stahlplatte |
| Langhantel Ø 28 bis 29 | Adapter mit 90-Grad-Prisma, zwei Linien Kontakt, 4 Magnete in den Schrägen direkt an den Kontaktlinien. Luft zur Mittelfläche 0,35 mm (Ø 29) bzw. 0,14 mm (Ø 28) [R] |
| Nicht magnetische Stangen | Klettband 20 mm um Stange, Adapter und Gehäuse, Aussparungen am Adapter halten es |
| TPU-Dämpfung | Band aussen, Auflageflächen bleiben hartes PETG |
| USB-C-Zugang | Schlitz in der Längswand, aussen 0,8 mm Senke für den Steckergriff |
| SWD-Pads | Akku liegt neben dem Board. Zugang: Band ab, Deckel ab, Board ausheben |
| Reset und Bootloader | Loch im Deckel, Doppeltipp mit einer Büroklammer |
| Taster | von oben über die Federzunge, Kraft geht auf die Stange |
| Hauptschalter | liegt im Bedienstreifen, Hebel durch ein Fenster im Band |
| 6-Lagen-Kalibrierung | Sensor in den Kalibrierhalter setzen, Halter nacheinander auf alle 6 Flächen legen. Die Auswertung braucht nur Ruhe in 6 verschiedenen Lagen, keine exakten Winkel [A] |
| Funk | Antenne zeigt zur Aussenwand, darunter und davor keine Litzen und kein Kunststoff. Abstand zu Magnet 10,7 mm, zu Akku 6,9 mm, zur Schraube 9,2 mm [R] |

Litzenführung: Alle Litzen zum Board gehen durch den Litzenschacht zwischen Akku und Board (1,4 x 6,3 mm). Akku-Minus waagrecht zum GND-Pad. Akku-Plus im Schacht hoch und über die Akku-Oberseite zum Schalter, von dort zurück zum Pad BAT+. Tasterlitzen ebenso zu D1 und GND. Nichts läuft an der Antenne vorbei. Details und Schaltbild: `verdrahtung.md`.

## 7. Druck auf dem X2D (Vorschlag, nicht getestet) [A]

| Teil | Material | Lage | Stützen | Druckpause |
|---|---|---|---|---|
| Unterteil | PETG | Boden auf dem Bett | keine | bei z = 4,8 mm: 3 Magnete einlegen, gleiche Polung, mit Sekundenkleber sichern |
| Deckel | PETG | Aussenseite auf dem Bett (STL ist schon gedreht) | keine | |
| Hantel-Adapter | PETG | Standflächen auf dem Bett, Prisma nach unten | keine | bei z = 12,6 mm: 3 Magnete oben, Polung so, dass sie die Gehäusemagnete anziehen. Die 4 Magnete der Schrägen nach dem Druck von oben in die Schlitze legen und kleben |
| Kalibrierhalter | PETG | Boden auf dem Bett | keine | keine |
| Band | TPU | als Ring stehend, 1,2 mm dick, 11,1 mm hoch | keine | |

- Schichthöhe 0,2 mm. Pausenhöhen und Böden liegen auf diesem Raster.
- Unterteil mit 3 Wandlinien, 4 Deck- und Bodenschichten, 20 % Füllung.
- Deckel: Die Schlitze der Federzunge sind 0,5 mm breit. Falls sie zulaufen, mit einem Cutter nachziehen.
- Band im Modell ohne Untermass. Für festen Sitz 1 bis 2 % kleiner skalieren und ausprobieren. Gegen Rutschen sorgt die Nut, das Untermass nur gegen Klappern.
- TPU nur über die Hauptdüse, nicht über das AMS (siehe `bom.md`).
- Magnete vor dem Weiterdrucken einkleben, Polung mit Stift markieren.

## 8. Gewicht (Schätzung) [R/A]

| Posten | v0.2 | v0.3 | v0.6 |
|---|---|---|---|
| Unterteil, Deckel, Band (voll gefüllt gerechnet) | 15,2 g | 15,4 g | 17,8 g |
| Akku 6, Board ca. 3 [A], Magnete, Kleinteile ca. 2 [A] | 16,1 g | 16,2 g | 15,5 g |
| **Sensor ohne Adapter** | ca. 31 g | ca. 32 g | **ca. 33 g** |
| Adapter mit Magneten | 14,0 g | 14,1 g | 23,1 g |
| Kalibrierhalter (bleibt zu Hause) | | 21,7 g | 11,5 g |

Magnet Ø 8 x 4 mm mit 1,5 g pro Stück gerechnet [A, Dichte 7,5 g/cm³]. Mit 20 % Füllung im Boden dürfte der Sensor bei rund 30 g landen [A]. Original: 32 g.

## 9. Prüfung

- Durchdringungen zwischen allen Druckteilen und Bauteilen gerechnet: keine, ausser Schraube im Kernloch (gewollt) [R].
- Sensor mit Band im Kalibrierhalter: keine Durchdringung [R].
- Band gefangen (v0.7): 0,2 mm nach unten verschoben durchdringt es das Unterteil um 12,8 mm³, nach oben den Deckel um 11,0 mm³. Es schlägt also an beiden Stufen an [R].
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
6. **Haltekraft.** Pro Magnet nennt der Händler 1,49 kg direkt auf Stahl, eine Verschiebekraft ist nicht angegeben. Die kleineren Magnete (Ø 8 statt 12) verlieren mit Abstand vermutlich schneller an Kraft. [A] An der Stange liegen 0,6 mm Kunststoff plus bis 0,35 mm Luft dazwischen, zwischen Gehäuse- und Adaptermagnet 1,0 mm. Wie viel davon übrig bleibt, habe ich nicht gefunden. Nur der Test zeigt, ob es beim Ablegen hält. [O]
7. **Funk.** Stahlstange, Magnete und Akku liegen in der Nähe der Antenne. Reichweite testen. [O]
8. **Deckelverschluss.** 2 Schrauben M2 in PETG plus Rastnasen, ungetestet. [O]
9. **LED-Sichtbarkeit.** 3,8 mm Luft zwischen LED und Fenster. Helles oder transparentes PETG für den Deckel hilft. [A]
10. **Kalibrierhalter.** Ebenheit und Rechtwinkligkeit hängen vom Druck ab. Für die Kalibrierung genügt das voraussichtlich, als Winkelnormal taugt der Halter nicht. [A]
11. **Magnet am Board-Ende.** Er liegt 6,1 mm (Rand bis Mitte) neben der Spule des Spannungswandlers. Am Ort der Spule schätze ich das Feld auf die Grössenordnung 10 mT [A, Dipolnäherung mit angenommener Remanenz 1,2 T]. Ob das den Wandler stört, zeigt nur die Messung. Fällt der Test schlecht aus, entfällt dieser Magnet oder der Wandler wird in der Firmware abgeschaltet. [O]
12. **Litzenschacht.** 1,4 x 6,3 mm für drei senkrechte Litzen ist eng und hängt von der echten Länge des Akkus ab. [O]
13. **Keine Magnet-Reserve.** Alle 10 bestellten Magnete sind verplant. Neodym ist spröde. Bricht einer, muss nachbestellt werden. [A]
14. **Schlitze in den Schrägen.** Neben den Schlitzen bleibt die Aussenwand des Adapters 0,84 mm dick, die Führung für das Klettband ist deshalb nur noch 0,5 mm tief. Die Magnete liegen 0,5 mm unter der Flanke. Ob diese dünne Haut den Schlag beim Ablegen der Hantel aushält, zeigt nur der Test. [O]
15. **Kalibrierhalter ohne Magnete.** Der Sitz über das TPU-Band (0,15 mm Luft) kann je nach Druck zu locker oder zu streng sein. Notfalls Klebeband. [A]
16. **Nut für das Band (v0.7).** Die Gehäusewand ist in der Nut 1,2 mm dick, beim Taster 0,8 mm, bei den Rastnuten 0,9 mm. Die Stufe von 0,4 mm hält das Band gegen Verrutschen. Mit Kraft lässt es sich über den Fuss abziehen, das ist gewollt (Zugang zu den SWD-Pads). [A, nicht gedruckt]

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

- Magnete: 10 Stück Ø 8 x 4 (3 Gehäuse, 3 Adapter oben, 4 Adapter in den Schrägen). Bestellt sind 10 (RS PRO, über Galaxus), es bleibt keine Reserve.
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

## 14. Schläge und Stösse (Anforderung Juan, 02.12.2026)

Anforderung: Der Sensor muss Ablegen und Fallenlassen der Hantel überleben, ein Sturz darf ihn nicht zerstören. Die Messung beim Stoss ist Sache der Software (Stoss-Modell, `docs/02_software/messung-2026-12-02.md`), die Mechanik Sache der Hardware.

| Teil | Stand | Beleg |
|---|---|---|
| IMU | übersteht 10 000 g für 0,2 ms | [B] Datenblatt DocID030071 |
| Board | liegt auf einem Rahmen, Niederhalter mit 0,1 mm Luft. Für Schläge besser kleben als nur Klebeband | [A] |
| Akku | im Fach, oben 1,6 mm für Schaumstoff. Rundum polstern, keine scharfen Kanten am Fach | [A] |
| Magnete | liegen hinter 0,5 bis 0,6 mm Kunststoff, schlagen also nicht direkt auf Stahl. Neodym ist spröde | [A] |
| Kanten | TPU-Band rundum (v0.7 in einer Nut gefangen) | [R] |

**Halt beim Schlag:** Ein Teil löst sich, wenn die Beschleunigung grösser ist als Haltekraft durch Masse. Obergrenze mit den Händlerwerten auf flachem Stahl [R]:
- Gehäuse (ca. 33 g) am Adapter: 3 x 1,49 kg / 0,033 kg, rund 135 g.
- Adapter mit Gehäuse (ca. 56 g) an der Stange: 4 x 1,49 kg / 0,056 kg, rund 106 g.

Die echte Haltekraft ist mit 1 mm Abstand und an der runden Stange deutlich kleiner [A], die Schwellen liegen also tiefer. Wie stark der Stoss an der Hantel ist, weiss niemand: Der ±16-g-Sensor stösst laut Software an. Ein Lösen beim Fallenlassen ist deshalb möglich.

Folgerungen:
- Lage: Oben auf der Stange drückt die Trägheit den Sensor beim Aufprall auf die Stange. Unten zieht sie ihn weg [A]. In der Anleitung: oben oder vorne montieren.
- Für Übungen mit Ablegen auf dem Boden: Klettband um Stange, Adapter und Gehäuse (Führung ist vorhanden).
- Keine Änderung am CAD vor den Versuchen V2, V3 und V5 im `testplan.md`. Hebt das Gehäuse ab, folgt eine Rastung zwischen Gehäuse und Adapter.
- Dämpfung zwischen Stange und Sensor: keine Änderung. Sie würde den Stoss verlängern und unter den Messbereich drücken, macht die Kopplung aber weicher (Konflikt mit der Forderung des Software-Agenten nach starrer Kopplung). Entscheid gemeinsam nach V2.

## 15. Hebelarm von der Stangenachse zur IMU

Für die Korrektur ω x r der Software. Gehäuse-Achsen nach H3 (X entlang der Stange, Z weg von der Stange). Gültig ab Gehäuse v0.4 bis v0.7 (Prototyp, `hw_rev` noch nicht vergeben). Mitte der IMU bei X 37,7 / Y 19,3 / Z 8,6 mm im Gehäuse [R].

| Montage | r_y | r_z | Beleg |
|---|---|---|---|
| Adapter auf Stange Ø 29 | +4,3 mm | +28,7 mm | [R] |
| Adapter auf Stange Ø 28 | +4,3 mm | +28,0 mm | [R] |
| Gehäuse direkt auf Stange Ø 29, ohne Adapter | +4,3 mm | +23,1 mm | [R], nicht vorgesehen, Lage in Y kippelt [A] |
| Gewichtsstapel | entfällt | entfällt | keine Drehachse |

- r_x ist null bezogen auf die Stangenachse. Wo der Sensor entlang der Stange sitzt, hängt von der Montage ab und muss notiert werden (`testplan.md` V7).
- +Y zeigt zur Seite mit USB-C. Die IMU sitzt also 4,3 mm aus der Mitte in Richtung USB-C.
- Unsicher ist vor allem Z: Die Dicke der Leiterplatte ist angenommen (1,2 mm [A]). Nach der Messung am echten Board nachführen, Fehler vermutlich unter 0,5 mm [A].
