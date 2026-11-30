# Simulation: erste Ergebnisse der Pipeline

Stand 30.11.2026, Software-Agent. **Alles hier ist Simulation.** Es gibt noch keine echten Aufnahmen. Die Zahlen zeigen, wie sich die Verfahren im Modell verhalten, nicht wie genau der Sensor später misst.

Code: `analysis/` im Repo (Python). Volle Tabellen: `analysis/results/sim_eval.md`, erzeugt mit `python scripts/sim_eval.py 20`. Tests: `python -m pytest -q`, 10 Tests, alle grün.

## 1. Was simuliert wird

- Bewegung der Stange entlang einer Geraden mit bekannter Geschwindigkeit, 416 Hz, 4 bis 12 Wiederholungen, Ruhe vor und nach dem Satz.
- Sensor in zufälliger Lage rund um die Stange, 28,7 mm neben der Stangenachse, Stange dreht sich pro Wiederholung um 3 Grad (in einzelnen Szenarien 10 oder 15 Grad).
- Sensorfehler nach Datenblatt des LSM6DS3TR-C (H2): Rauschen, Auflösung, Offset, Gyro-Nullrate. Zwei Stufen: "unkalibriert" (Offset bis 40 mg, Nullrate bis 3 °/s, Skalierung bis 2 %) und "kalibriert" (Restfehler 3 mg, 0,2 %). Die Skalierungswerte und die Restfehler sind Annahmen.
- 20 Läufe pro Szenario, Lage und Fehler jedes Mal neu gewürfelt.

**Was das Modell nicht enthält:** Stösse beim Ablegen, Durchbiegen und Nachschwingen der Stange, Temperatur, Fehler der Abtastrate, Querempfindlichkeit, unruhiges Halten am Satzanfang. Das Modell ist damit deutlich gutmütiger als die Wirklichkeit.

## 2. Ergebnisse

Fehler der mittleren konzentrischen Geschwindigkeit (MV). Das Grundverfahren ist: Lage aus der Ruhe vor dem Satz, danach nur Kreisel, Drift linear zwischen Satzanfang und Satzende.

| Szenario | wahre MV | Grundverfahren | mit Weg-Bedingung | Hochpass (Vergleich) |
|---|---|---|---|---|
| A Pause, kalibriert | 0,60 m/s | 0,2 % | 0,2 % | 4,6 % |
| B Pause, unkalibriert | 0,60 m/s | 0,8 % | 0,8 % | 4,8 % |
| C ohne Pause, kalibriert | 0,57 m/s | 0,3 % | 0,2 % | 3,3 % |
| D ohne Pause, unkalibriert | 0,57 m/s | 0,7 % | 0,7 % | 3,3 % |
| E ohne Pause, schnell und leicht | 1,43 m/s | 0,5 % | 0,7 % | 1,6 % |
| F ohne Pause, langsam und schwer | 0,21 m/s | 0,5 % | 0,3 % | 23,5 % |
| G ohne Pause, 12 Wiederholungen | 0,57 m/s | 0,3 % | 0,3 % | 2,4 % |
| H Beinpresse 45 Grad | 0,51 m/s | 0,4 % | 0,2 % | 3,3 % |
| I Stange dreht 15 Grad | 0,57 m/s | 0,6 % | 0,6 % (0,2 % mit Hebelarm) | 3,2 % |
| K Sticking Point | 0,17 m/s | 0,6 % | 0,2 % | Wiederholung zerfällt |
| L Stress (unkalibriert, Drehung, Schwingung, Zeitversatz) | 0,57 m/s | 1,1 % | 1,2 % | 3,3 % |

Die Prozentwerte sind der mittlere Betrag des Fehlers über alle Wiederholungen und Läufe.

## 3. Was daraus folgt

1. **Die klassischen Sensorfehler sind im Modell nicht das Problem.** Offset, Rauschen, Auflösung und Gyro-Nullrate ergeben rund 1 % Fehler, auch ohne Kalibrierung und bei schnellen Wiederholungen ohne Pause. Voraussetzung: Der Satz beginnt und endet in Ruhe. Ein konstanter Offset wird durch das lineare Driftmodell exakt entfernt, übrig bleibt vor allem der Skalierungsfehler.
2. **Die Überschätzung aus den Studien lässt sich so nicht erklären.** Dort werden 0,04 bis 0,2 m/s Fehler berichtet, hier sind es unter 0,01 m/s. Die Ursache muss also im Verfahren der Geräte liegen oder in Effekten, die das Modell nicht enthält.
3. **Eine einfache Ruhe-Erkennung ist gefährlich.** Bei langsamen Wiederholungen ohne Pause hielt sie die Bewegung für Ruhe und fand 0 von 100 Wiederholungen. Am Sticking Point zerschnitt sie jede Wiederholung in zwei. Die strenge Erkennung in zwei Stufen (Ruhebetrag des Satzes als Massstab, Gegenprobe mit der Geschwindigkeit aus dem ersten Durchgang) behebt beides im Modell.
4. **Lagefilter mit Accelerometer-Korrektur schaden auf schräger Bahn.** An der Beinpresse lag Mahony 8,4 % daneben und VQF 3,6 %, die reine Kreisel-Integration 0,4 %. Grund: Die Bewegung selbst beschleunigt quer zur Schwerkraft und täuscht den Filter. Für kurze Sätze ist "Lage aus der Ruhe, danach nur Kreisel" im Modell die beste Wahl. Das widerspricht meiner Empfehlung für VQF in `signalpipeline.md` und ist dort nachgetragen. VQF bleibt Kandidat für lange Sätze.
5. **Das Hochpass-Verfahren aus der Literatur unterschätzt.** 2 bis 5 % bei normalem Tempo, 23,5 % bei langsamen Wiederholungen, und der Sticking Point zerfällt.
6. **Schwingungen heben die Spitzengeschwindigkeit an.** Eine Schwingung von 15 Hz mit 2 m/s² ergibt +0,02 m/s bei der Spitze, die mittlere Geschwindigkeit bleibt gleich. Ein Tiefpass von 10 Hz nur für die Spitze senkt den Fehler auf +0,005 m/s. Das ist eine mögliche Ursache für überschätzte Spitzenwerte.
7. **Die Definition der Wiederholung verschiebt das Ergebnis.** Im Modell A ergibt Weg durch Zeit 0,56 m/s. Zählt man erst ab 0,02 m/s, sind es 0,60 m/s, also 7,6 % mehr. Die Form der Bewegung im Modell übertreibt den Effekt. Für den Vergleich mit einem Referenzgerät muss die Definition trotzdem dieselbe sein.
8. **Hebelarm-Korrektur wirkt.** Bei 15 Grad Stangendrehung sinkt die Streuung von 0,004 auf 0,001 m/s.
9. **Die Weg-Bedingung bringt im Modell wenig**, weil die Drift hier fast linear ist. Ihr Nutzen zeigt sich erst an echten Daten.

## 4. Vorläufige Wahl für die Pipeline

- Lage: Ausrichtung an der Schwerkraft in der Ruhe vor dem Satz, Gyro-Offset aus derselben Ruhe, danach Kreisel-Integration.
- Drift: linear zwischen sicheren Ruhephasen, strenge Ruhe-Erkennung.
- Bahn: senkrecht für freie Gewichte, Hauptrichtung der Bewegung für schräge Geräte.
- Hebelarm: Korrektur über das Gyro, sobald die Hardware den Vektor liefert.
- Spitzengeschwindigkeit: mit Tiefpass 10 Hz, mittlere Geschwindigkeit ohne.

Das ist eine Wahl aus dem Modell. Sie wird in M2 an echten Aufnahmen überprüft und kann fallen.

## 5. Grenzen und offene Punkte

- Ein Sticking Point langsamer als 0,03 m/s ist von Ruhe nicht unterscheidbar. Das ist eine Grenze der Messung mit Trägheitssensoren, nicht des Verfahrens.
- Die Aufnahme muss in Ruhe beginnen und enden. Sonst bricht die Auswertung mit einer Meldung ab. Die App muss das führen.
- Hebelgeräte (Drehung) sind noch nicht simuliert.
- Neuausrichtung der Lage in Ruhephasen innerhalb des Satzes fehlt noch. Bei langen Sätzen mit viel Drehung wird sie nötig.
- Die MPV-Definition im Code stammt aus dem Gedächtnis und ist noch nicht belegt.
- Schwellen der Ruhe-Erkennung sind am Modell gewählt und müssen an echten Daten neu bestimmt werden.
