# protocol

Referenz und Testvektoren für das BLE-Protokoll v0.2 (`docs/02_software/ble-protokoll.md`). Firmware, Python und Web-App prüfen sich gegen dieselben Vektoren, damit keine Seite das Protokoll für sich auslegt.

**Alle Daten hier sind synthetisch. Nichts davon ist gemessen, nichts lief auf Hardware.**

```
pip install pytest
cd protocol
python -m pytest -q                      # 385 Tests
python tools/make_vectors.py             # Vektoren neu erzeugen
python tools/make_vectors.py --check     # nur prüfen, ob die Dateien aktuell sind
python vbtproto.py raw 01-04-02-00-...   # ein Paket dekodieren, z. B. aus nRF Connect
```

| Datei | Inhalt |
|---|---|
| `vbtproto.py` | Kodierer und Dekodierer für Info, Status, Control (Anfrage, Antwort, Ereignis) und Raw. Nur Standardbibliothek |
| `tools/make_vectors.py` | Erzeugt die Vektoren. Die Fälle stehen dort als dekodierte Felder mit Beschreibung |
| `testvectors/*.json` | Die Vektoren. Erzeugt, nicht von Hand ändern |
| `tests/test_vectors.py` | Kodieren und Dekodieren gegen die Vektoren, Abdeckung, Regeln der Erzeugung, Rechnungen in den Beschreibungen |
| `tests/test_layout.py` | Zweite, unabhängige Lesart: liest die Bytes Feld für Feld nach den Offset-Tabellen des Protokolls, ohne `vbtproto`. Dazu 13 von Hand hergeleitete Pakete |

Das Rep-Paket (Kap. 4.5, Entwurf für M4) ist nicht umgesetzt.

## Format der Vektoren

Jede Datei hat oben `protocol`, `source`, `note` und darunter die Liste `vectors`.

| Schlüssel | Bedeutung |
|---|---|
| `name` | eindeutig über alle Dateien |
| `kind` | `info`, `status`, `request` (App an Sensor), `response` oder `event` (Notify auf Control), `raw` |
| `description` | was der Fall zeigt und wie die Zahlen entstehen |
| `hex` | die Bytes des Pakets, klein geschrieben, ohne Trenner |
| `fields` | die dekodierten Felder mit den Namen aus dem Protokoll. Reservierte Felder fehlen |
| `symbols` | Namen zu den Zahlen: gesetzte Bits, Zustand, Opcode, Status. Unbekannte Bits fehlen, unbekannte Einzelwerte sind `null` |
| `anchor` | nur `raw`: Index und `t_us` des Samples, zu dem die Zeit gehört (`sample_index + t_off`), oder `null`, wenn das Paket keine Zeit trägt |
| `assumptions` | Nummern der Annahmen, auf denen der Vektor beruht. Die Liste steht in `docs/02_software/status-bauagent.md` |
| `answers` | bei Antworten: Name der Anfrage, zu der sie gehört |
| `decode_only` | `true`: Der Empfänger muss die Bytes lesen und auf `fields` kommen, aus `fields` entstehen aber nicht wieder dieselben Bytes (zusätzliche Bytes am Ende, reservierte Felder ungleich 0) |

Einzelheiten:

- Control: `fields` enthält `opcode`, `seq`, bei Antworten `status`, dazu `payload_hex` (die rohen Nutzdaten) und `params` (die benannten Felder daraus, leer, wenn es keine gibt).
- Raw: `samples` ist eine Liste von `[ax, ay, az, gx, gy, gz]`, `n` steht zusätzlich als Zahl da.
- Die zwei float32-Felder im Info-Paket stehen als der exakte float32-Wert, ausgeschrieben als double (`0.0004879999905824661` statt `0.000488`). So ergibt der Vergleich in jeder Sprache Gleichheit ohne Toleranz.
- `invalid.json` hat statt `fields` den Schlüssel `error`: `too_short`, `bad_params` (Paket ablehnen) oder `unknown_type` (Paket übergehen, kein Fehler).
- `gatt.json` enthält die UUIDs aus Kap. 2, auch in der Byte-Reihenfolge der Funkstrecke.
- Die Namen in `symbols` (zum Beispiel `BUFFER_OVERWRITTEN`) sind Bezeichner dieser Referenz. Das Protokoll beschreibt die Bits nur in Worten.

## Regeln der Raw-Vektoren

Damit jede Zahl nachrechenbar ist, folgen die Raw-Vektoren festen Regeln. Ausnahmen stehen in der Beschreibung des Vektors.

- Sample mit Index i: `ax = i, ay = -i, az = 2049, gx = 3 i, gy = -3 i, gz = 7`
- Zeit von Sample i: `5000000 + i * 2404` µs (2404 = 1 000 000 / 416, gerundet)
- Live-Pakete tragen die Zeit des letzten Samples.
- Nachgelieferte Pakete tragen die Zeit des letzten Zeitankers im Paket. Anker sind in den Vektoren die Samples mit `i mod 8 = 7`. Das ist nur die Regel dieser Testdaten: Ein Empfänger darf kein festes Raster erwarten, er verlässt sich allein auf `t_off`.

## Wie die Vektoren geprüft sind

Der Generator baut die Bytes mit `vbtproto.py`. Ein Test desselben Codecs gegen diese Bytes wäre ein Zirkel. Deshalb gibt es drei Gegenproben:

1. `tests/test_layout.py` liest jedes Feld direkt am Offset aus den Tabellen des Protokolls und vergleicht 13 Pakete mit Bytes, die von Hand hergeleitet sind.
2. `tests/test_vectors.py` rechnet die Regeln oben und die Rechnungen in den Beschreibungen nach.
3. Zwei weitere Dekodierer, von anderen Modellen nur nach dem Protokoll geschrieben, kamen auf dieselben Felder. Abweichungen gab es nur bei drei Paketen, deren Behandlung das Protokoll nicht festlegt (Fragen F10 und F13). Die Skripte liegen nicht im Repo, Einzelheiten stehen im Statusbericht.

## Für Firmware und Web-App

- C (AP2): Der Paketbau wird auf dem Rechner gegen `raw.json`, `status.json`, `info.json` und `control.json` geprüft.
- TypeScript (AP3): `vitest` liest die JSON-Dateien direkt. `symbols` prüft die eigenen Bit-Konstanten, `anchor` die Zuordnung der Zeit, `decode_only` die Toleranz nach Kap. 8.
