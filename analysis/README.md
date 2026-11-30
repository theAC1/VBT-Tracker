# analysis

Referenz-Implementierung der Signalpipeline in Python. **Bisher nur auf simulierten Daten entwickelt.**

```
pip install -r requirements.txt
python -m pytest -q              # Tests
python scripts/sim_eval.py 20    # Vergleich der Verfahren, schreibt results/sim_eval.md
```

| Datei | Inhalt |
|---|---|
| `vbt/sim.py` | Simulator: Bewegung mit bekannter Geschwindigkeit, Sensorfehler nach Datenblatt |
| `vbt/orientation.py` | Lage: Ausrichtung an der Schwerkraft, Kreisel-Integration, Mahony, VQF |
| `vbt/rest.py` | Ruhe-Erkennung |
| `vbt/velocity.py` | Schwerkraftabzug, Integration, lineares Driftmodell, Weg-Bedingung, Hauptrichtung |
| `vbt/reps.py` | Wiederholungen und Kennzahlen (MV, Spitze, MPV, Weg) |
| `vbt/pipeline.py` | Ablauf von Rohdaten bis Kennzahlen |
| `scripts/sim_eval.py` | Szenarien und Vergleich |
| `results/sim_eval.md` | erzeugte Tabellen |

Einordnung der Ergebnisse: `docs/02_software/simulation.md`.

Fremder Code: VQF (MIT) wird als Paket eingebunden, nicht kopiert.
