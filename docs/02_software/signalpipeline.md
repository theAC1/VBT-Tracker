# Signalpipeline: bekannte Schwächen und Gegenmassnahmen

Stand 30.11.2026, Software-Agent. Status: Recherche und Konzept. Ein Teil der Massnahmen ist seit dem 30.11.2026 in Python umgesetzt und in der Simulation geprüft (`simulation.md`), gemessen ist nichts. Welche Massnahme wirklich hilft, entscheidet sich in M2 an echten Rohdaten.

Kennzeichnung: **[Q]** = Quelle gelesen (Liste am Ende, teils nur Abstract), **[R]** = selbst gerechnet, **[A]** = Annahme oder eigene Überlegung, noch zu prüfen.

## 0. Korrektur einer früheren Aussage

Ich habe am 30.11.2026 gesagt: 1 Grad Lagefehler ergibt 0,17 m/s² Fehler und damit 0,17 m/s nach einer Sekunde. Das stimmt nur für waagrechte Bewegungen. Für die senkrechte Geschwindigkeit, also für alle Langhantelübungen, ist der Fehler viel kleiner. [R]

| Bahn der Bewegung | Fehler bei 1 Grad Lagefehler | bei 2 Grad |
|---|---|---|
| senkrecht (Langhantel, Gewichtsstapel) | 0,001 m/s² | 0,006 m/s² |
| 45 Grad (Beinpresse) | 0,12 m/s² | 0,25 m/s² |
| waagrecht | 0,17 m/s² | 0,34 m/s² |

Grund: Senkrecht wirkt der Lagefehler nur über 1 minus Kosinus des Winkels, quer dazu über den Sinus. Folge für das Projekt: Die Langhantel ist der gutmütige Fall, schräge Geräte sind der schwierige. Dazu passt eine Validierungsstudie zum Enode an der Langhantel: senkrechte Grössen stimmten, waagrechte nicht. [Q9]

## 1. Fehlerbudget [R]

| Fehlerquelle | Wirkung | Bemerkung |
|---|---|---|
| Offset des Accelerometers in Bewegungsrichtung | 40 mg ergeben 0,39 m/s nach 1 s, 5 mg noch 0,05 m/s | 40 mg ist der Datenblattwert ohne Kalibrierung (H2). Grösster Einzelfehler |
| Skalierungsfehler des Accelerometers | 1 % ergibt 1 % Geschwindigkeitsfehler | systematisch, durch Kalibrierung behebbar |
| Fehler der Abtastrate | geht 1:1 in die Geschwindigkeit | gelöst über Zeitstempel im Protokoll |
| Gyro-Bias | 0,5 °/s ergeben nach 30 s ohne Korrektur 15 Grad Lagefehler | Datenblatt nennt bis ±3 °/s (H2). Muss in Ruhe geschätzt werden |
| Lagefehler | siehe Kap. 0 | senkrecht klein, schräg gross |
| Hebelarm der IMU | 50 °/s Stangendrehung ergeben 0,025 m/s | über das Gyro korrigierbar |

Reihenfolge der Wichtigkeit für die Langhantel: Offset, Drift ohne Stillstand, Skalierung, Rep-Grenzen. Für schräge Geräte kommt die Lage an erste Stelle.

## 2. Schwäche: Lage des Sensors (Orientierung)

**Massnahmen**
1. **Besserer Lagefilter als Kandidat: VQF statt Mahony.** VQF filtert die Beschleunigung in einem fast ruhenden Bezugssystem und gleicht so kurze Beschleunigungen aus. Laut den Autoren schlägt es drei verbreitete Filter klar. [Q1] Es kommt ohne Magnetometer aus (6D), erkennt Ruhe und schätzt den Gyro-Bias in Ruhe und in Bewegung. [Q2] Es gibt eine Offline-Variante, die rückwirkend rechnet und genauer ist. [Q2] Lizenz MIT, Umsetzungen in C++, Python und Matlab, dazu eine inoffizielle C-Portierung. [Q2] Genauigkeitszahlen habe ich nicht gelesen, der Vergleich mit Mahony folgt in M2 auf unseren Daten.
2. **Gyro-Bias in jeder Ruhephase neu schätzen.** Vor dem Satz und zwischen den Sätzen liegt die Hantel still, das reicht dafür.
3. **Restfehler in Ruhe abziehen.** In Ruhe muss die Beschleunigung nach Abzug der Schwerkraft null sein. Was übrig bleibt, ist der Offset in der aktuellen Lage und wird abgezogen. Das macht auch gym-imu so. [Q14] Bei der Langhantel ändert sich die Lage im Satz kaum, damit ist der grösste Einzelfehler aus Kap. 1 weitgehend weg. [A]
4. **Nachträglich rechnen.** Die Kennzahlen einer Wiederholung braucht die App erst nach deren Ende. Sie kann also Daten vor und nach der Wiederholung nutzen (Offline-Variante, Glättung), statt nur vorwärts zu rechnen.

**Nachtrag aus der Simulation (30.11.2026, `simulation.md`):** Auf schräger Bahn lagen die Filter mit Accelerometer-Korrektur schlechter als die reine Kreisel-Integration nach einer Ausrichtung in Ruhe (Mahony 8,4 %, VQF 3,6 %, Kreisel 0,4 % Fehler). Die Bewegung selbst täuscht den Filter. Vorläufige Wahl für kurze Sätze ist deshalb: Lage aus der Ruhe, danach nur Kreisel. VQF bleibt Kandidat für lange Sätze. Das ist ein Ergebnis des Modells und wird in M2 geprüft.

## 3. Schwäche: Drift, vor allem bei schnellen Wiederholungen ohne Pause

Das Problem ist aus der Fussgänger-Navigation mit Sensor am Schuh bekannt. Dort steht der Fuss bei jedem Schritt kurz still, das nutzt man als Nullpunkt (ZUPT). Die Übersichtsarbeit dazu nennt Fallen, die sich direkt übertragen lassen. [Q3]

| Erkenntnis aus der Fussgänger-Navigation [Q3] | Übertragung auf die Hantel |
|---|---|
| Der Fuss steht selten wirklich still. Nullpunkte bei Restgeschwindigkeit erzeugen systematische Fehler | Umkehrpunkte ohne Pause sind keine Nullpunkte. Am Sticking Point einer schweren Wiederholung ist die Hantel fast still, ein falscher Nullpunkt dort würde die Wiederholung zerschneiden |
| Zu wenige Nullpunkte lassen den Fehler wachsen, zu viele falsche schaden ebenfalls | Nullpunkte nur bei sicherer Ruhe setzen, mit strengem Kriterium und Mindestdauer |
| Eine feste Schwelle passt nicht für Gehen und Rennen. Angepasste Schwellen halbierten im Beispiel den Fehler | Schwelle abhängig von Übung und Tempo, nicht ein Wert für alles |
| Zu früh oder zu spät gesetzte Nullpunkte schneiden Teile der Bewegung ab | Gleiches gilt für Anfang und Ende einer Wiederholung, siehe Kap. 6 |
| Glättung korrigiert rückwirkend den ganzen Schritt, mit höchstens einem Schritt Verzögerung [Q3][Q4] | Rückwirkende Korrektur pro Wiederholung |
| Unterschiedliche Filter für Gyro und Accelerometer erzeugen einen Zeitversatz | Filtereinstellung im Sensor muss bekannt sein (Frage an die Hardware, offen) |
| Stösse beim Aufsetzen verfälschen die Messung | Ablegen und klirrende Scheiben: Bereich um den Stoss nicht für Nullpunkte verwenden |

**Massnahmen**
1. **Ruhe-Erkennung nach dem SHOE-Prinzip:** Gyro und Accelerometer gemeinsam über ein kurzes Fenster prüfen. Das Gyro trägt dabei die meiste Information. [Q3]
2. **Driftmodell stückweise linear zwischen sicheren Ruhephasen.** Die Geschwindigkeit wird so korrigiert, dass sie an jeder Ruhephase null ist. Das ist in der Ganganalyse üblich, zum Beispiel in der Bibliothek gaitmap. [Q5] Deren Code steht unter AGPL und wird nicht übernommen, das Verfahren selbst ist einfach. Gibt es weniger als zwei Ruhephasen, hilft ein Polynom als Driftmodell. [Q6]
3. **Nebenbedingung Weg statt Stillstand.** Nach jeder Wiederholung ist die Hantel wieder auf der Ausgangshöhe. Der Weg über eine ganze Wiederholung ist also null, auch ohne Pause. Dieselbe Idee nutzt gaitmap als Höhenannahme [Q5] und ein Patent zur Bewegungserfassung im Training. [Q7] Sie ersetzt den fehlenden Stillstand bei schnellen Wiederholungen. [A]
4. **Jeder Satz hat zwei sichere Nullpunkte:** vor dem Ausheben und nach dem Ablegen. Damit lässt sich der ganze Satz rückwirkend korrigieren, selbst wenn dazwischen keine Pause war. Die Kennzahlen pro Wiederholung kommen sofort, eine verbesserte Fassung nach Satzende. [A]
5. **Vergleichsmassstab:** Ein 2024 veröffentlichtes Verfahren kombiniert Integration mit Hochpassfilter und erreichte gegen einen Seilzug 13 bis 17 % Variationskoeffizient, bei nur 5 Probanden. [Q8] Das ist die Latte, die wir unterbieten müssen (Ziel im Auftrag: unter 10 %).
6. **Ehrliche Anzeige:** Hatte ein Satz keine sichere Ruhephase am Anfang, zeigt die App das an und markiert die Werte als unsicher.

Hinweis zu [Q6] und [Q7]: Das sind Patentschriften. Für den Eigengebrauch ist das unkritisch, vor einer kommerziellen Nutzung müsste Juan das prüfen lassen. Ich bin kein Jurist.

## 4. Schwäche: Sensor verrutscht

1. **Drehung um die Stange:** Das Gyro sieht die Drehung, der Lagefilter folgt. Verfälscht wird nur der Moment des Rutschens. Danach stimmt die Lage wieder. [A]
2. **Erkennung:** In jeder Ruhephase wird die gemessene Schwerkraftrichtung mit der erwarteten verglichen. Ein Sprung bedeutet, dass der Sensor bewegt wurde. Die betroffene Wiederholung wird markiert und nicht gezählt. [A]
3. **Hebelarm:** Nach dem Rutschen sitzt die IMU anders zur Stangenachse. Bei 28,7 mm Hebelarm ist das für die senkrechte Geschwindigkeit nachrangig. [A]
4. **Mechanik:** Haltekraft und Verdrehsicherung sind Sache der Hardware. Für M2 schlage ich einen Test vor, bei dem der Sensor im Satz absichtlich verdreht wird.

## 5. Schwäche: Geräte mit Hebelarm (Bogenbahn)

Hier hilft ein Wechsel der Messgrösse. Auf einem drehenden Hebel misst das Gyro die Winkelgeschwindigkeit direkt, ohne Integration und damit ohne Drift. [A]

1. **Geschwindigkeit = Winkelgeschwindigkeit mal Radius.** Beispiel: 120 °/s bei 0,5 m ergeben 1,05 m/s. Ein Fehler von 1 cm im Radius macht 0,02 m/s aus. [R]
2. **Radius:** Entweder gibt ihn der Nutzer einmal pro Gerät ein, oder die App schätzt ihn aus den Daten (Beschleunigung zur Drehachse = Winkelgeschwindigkeit im Quadrat mal Radius). Ob die Schätzung genau genug ist, ist offen. [A]
3. **Oder ganz ohne Radius:** Für Geschwindigkeitsverlust und Load-Velocity-Profil genügt die Winkelgeschwindigkeit selbst, solange man beim selben Gerät bleibt. Winkelgeschwindigkeit als Messgrösse wurde für das Schwungrad-Training validiert [Q10] und für die Kniebeuge mit Sensor am Oberschenkel untersucht (Ergebnis nicht gelesen). [Q11]
4. **Automatische Wahl der Betriebsart:** Dreht sich der Sensor im Satz deutlich um eine feste Achse, ist es ein Hebelgerät. Bleibt die Lage gleich, ist es eine gerade Bahn. [A]

Daraus ergeben sich drei Betriebsarten: senkrecht (Langhantel, Gewichtsstapel), gerade Bahn in beliebiger Richtung (Beinpresse, Multipresse schräg), Drehung (Hebelgeräte).

## 6. Schwäche: Überschätzung bei leichten, schnellen Lasten

Das ist kein Sonderfall des Gpath Pin. Auch der Enode lieferte gegen einen genauen Wegsensor zu hohe Geschwindigkeiten (Kniebeuge und Bankdrücken, 30, 50 und 70 % 1RM, 53 Probanden). [Q12] Aus den Suchtreffern zum Volltext: Die Abweichung war in allen Messungen systematisch, der mittlere Fehler lag bei 0,036 bis 0,198 m/s (4 bis 42 %), bei 70 % 1RM noch rund 8 %, bei 30 % am grössten. [Q19] Der Sensor sass dabei in der Mitte der Stange. [Q20] Der Messort erklärt die Überschätzung dort also nicht. Eine ältere Übersicht stufte dagegen 7 von 8 IMU-Modellen bei geraden Bahnen als valide ein [Q13], eine weitere Studie fand IMUs bei Kniebeuge und Umsetzen schlechter als Seilzug und Video-App. [Q15] Die Lage ist also uneinheitlich. Die Ursachen der Überschätzung habe ich nicht belegt gefunden.

Hypothesen, die wir in M2 gezielt prüfen [A]:
1. **Rep-Grenzen:** Wird der Anfang zu spät erkannt, fehlt der langsame Teil und der Mittelwert steigt.
2. **Messort an der Stange:** Je weiter aussen gemessen wird, desto grösser der gemessene Weg, weil die Stange kippt. Das ist für die Kniebeuge belegt. [Q16] Der Sensor gehört also möglichst nahe zur Mitte, und die Position wird notiert.
3. **Drehung der Stange mit Hebelarm:** siehe Kap. 1.
4. **Abtastrate und Filter:** Der Pin liefert laut Recherche 80 Hz. Wir zeichnen mit 416 Hz auf und rechnen offline herunter, um den Einfluss zu sehen.
5. **Fehler der Abtastrate:** bei uns über Zeitstempel abgefangen.
6. **Schwingungen:** In der Simulation hob eine Schwingung von 15 Hz die Spitzengeschwindigkeit um 0,02 m/s an, die mittlere blieb gleich. Gegenmittel: Tiefpass nur für die Spitze.
7. **Definition der Wiederholung:** Je nach Schwelle für Anfang und Ende ändert sich die mittlere Geschwindigkeit im Modell um mehrere Prozent. Gerät und Referenz müssen gleich rechnen.

Die Simulation zeigt ausserdem: Offset, Rauschen und Gyro-Nullrate allein ergeben nur rund 1 % Fehler (`simulation.md`). Sie erklären die berichtete Überschätzung nicht.

## 7. Sensor-Kalibrierung ohne genaue Winkel

Es gibt ein etabliertes Verfahren, das ohne Messmittel auskommt: Der Sensor wird in mehreren beliebigen Lagen ruhig hingelegt. Aus der Bedingung, dass die Schwerkraft in jeder Lage gleich gross ist, folgen Skalierung, Achsfehler und Offset, für Accelerometer und Gyro. [Q17] Eine Weiterentwicklung nutzt ein Hilfsobjekt zum Ablegen und braucht unter 2 Minuten. [Q18]

Folgen:
- Der Kalibrierhalter muss nicht rechtwinklig sein. Meine Bitte an die Hardware vom 30.11.2026, die Rechtwinkligkeit anzugeben, entfällt.
- Mehr als 6 Lagen sind besser, auch schräge. [A]
- Der Nutzer macht das einmal. Im Training fällt nur die Sekunde Ruhe vor dem Satz an.

## 8. Was das für Hardware und Protokoll heisst

- **Kein zusätzlicher Sensor nötig.** Alle Massnahmen arbeiten mit Accelerometer und Gyro.
- **Protokoll v0.2 bleibt.** Rohdaten und Zeitstempel reichen für alles oben.
- **Offen bei der Hardware:** Filtereinstellung von Gyro und Accelerometer (gleiche Laufzeit oder dokumentierter Versatz), Verdrehsicherung, Kalibrierhalter mit zusätzlichen schrägen Lagen.

## 9. Prüfplan für M2 (damit die Schwächen früh sichtbar werden)

| Test | Zeigt |
|---|---|
| Sensor ruhig in mehreren Lagen, dann 60 s liegen lassen | Kalibrierung, Rauschen, Gyro-Bias |
| Gleiche Übung mit Pause an den Umkehrpunkten und ohne | Drift ohne Stillstand, Nutzen der Weg-Bedingung |
| Sensor oben, vorne, unten an der Stange | Unabhängigkeit von der Montage |
| Sensor im Satz absichtlich verdrehen | Erkennung und Erholung |
| Leichte Last so schnell wie möglich | Überschätzung, Rep-Grenzen |
| Schwere Last mit Sticking Point | falsche Nullpunkte |
| Sensor aussen und innen an der Stange | Einfluss des Messorts |
| Beinpresse und ein Hebelgerät | Betriebsarten gerade Bahn und Drehung |
| Alles mit 416 Hz, offline auf 208 und 104 Hz | nötige Abtastrate |
| Mahony gegen VQF, lineares Driftmodell gegen Hochpass | beste Kombination |

Referenz jeweils Video oder Seilzug. Der Gpath Pin und die Vergleichs-IMUs laufen parallel mit.

## 10. Nicht gelesen oder nicht belegt

- Volltext der Enode-Studie [Q12] (Abruf zweimal nicht möglich): Die Höhe der Überschätzung kenne ich nur aus Suchtreffern [Q19], die von den Autoren vermuteten Ursachen fehlen weiterhin.
- Genauigkeitszahlen von VQF und der Vergleich mit Mahony.
- Methodenteil von [Q8].
- Alle mit [A] markierten Punkte sind eigene Überlegungen ohne Quelle.

## Quellen
- [Q1] Laidig et al. 2022, VQF, Konferenzbeitrag (Abstract): https://cris.fau.de/publications/281418367
- [Q2] VQF, Dokumentation und Repository: https://vqf.readthedocs.io/ und https://github.com/dlaidig/vqf
- [Q3] Wahlström und Skog 2020, Fifteen Years of Progress at Zero Velocity: https://arxiv.org/pdf/2008.09208v1.pdf
- [Q4] Zhao et al. 2015, geglättete ZUPT mit höchstens einem Schritt Verzögerung (Abstract): https://www.emerald.com/insight/content/doi/10.1108/SR-03-2015-0032/full/html
- [Q5] gaitmap, PieceWiseLinearDedriftedIntegration (AGPL): https://gaitmap.readthedocs.io/en/latest/modules/generated/trajectory_reconstruction/gaitmap.trajectory_reconstruction.PieceWiseLinearDedriftedIntegration.html
- [Q6] US-Patent 9213889, Driftfunktion als Polynom oder stückweise linear: https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/9213889
- [Q7] US-Patent 12508472, Korrektur von Bewegungen, die zum Ausgangspunkt zurückkehren: https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/12508472
- [Q8] IMU-Verfahren mit Integration und Hochpass, 2024 (Abstract): https://link.springer.com/article/10.1007/s11036-024-02293-0
- [Q9] Chavda et al. 2024, Enode beim Reissen: https://www.mdpi.com/2076-3417/14/16/7397/html
- [Q10] IMU-Winkelgeschwindigkeit am Schwungrad: https://www.redalyc.org/journal/2370/237068652001/237068652001.pdf
- [Q11] Winkelgeschwindigkeit bei der Kniebeuge für 1RM und Load-Velocity-Profil: https://www.mdpi.com/1424-8220/25/19/6047
- [Q12] EnodePro, Validität bei Bankdrücken und Kniebeuge, 2025 (Abstract): https://api.crossref.org/works/10.3390/s25020549
- [Q13] Clemente et al. 2021, systematische Übersicht IMU und Hantelgeschwindigkeit: https://pubmed.ncbi.nlm.nih.gov/33916801/
- [Q14] gym-imu: https://github.com/FedericoPacheco/gym-imu
- [Q15] Geräte-Vergleich Kniebeuge und Umsetzen, 2020: https://pmc.ncbi.nlm.nih.gov/articles/PMC7404723
- [Q16] Appleby et al. 2018, Messort an der Stange: https://core.ac.uk/download/210552076.pdf
- [Q17] Tedaldi et al. 2014, IMU-Kalibrierung ohne Hilfsmittel: https://imeko.org/publications/tc4-2014/IMEKO-TC4-2014-429.pdf
- [Q18] Webering et al. 2022, verbesserte Kalibrierung mit Hilfsobjekt: https://arxiv.org/abs/2207.04801v1
- [Q19] EnodePro-Studie, Auszüge aus Suchtreffern zum Volltext: https://pmc.ncbi.nlm.nih.gov/articles/PMC11769546/ und https://www.db-thueringen.de/servlets/MCRFileNodeServlet/dbt_derivate_00066662/sensors-25-00549-v2.pdf
- [Q20] Bildunterschrift zur selben Studie (Sensor in der Stangenmitte): https://www.researchgate.net/figure/The-Micro-Epsilon-WPS-1250-MK46-CR-P10-displacement-sensor-attached-to-the-side-of-the_fig4_388068757
