# Funk-Test-Firmware (AP2)

Wegwerf-Sketch für das Seeed XIAO nRF52840 Sense nach `docs/02_software/auftrag-bauagent.md`. Er prüft die Funkstrecke nach `docs/02_software/ble-protokoll.md` v0.2 und gibt der Web-App (`web/`) ein echtes Gegenüber. Kein Produktcode und nicht die Hardware-Schicht (HAL). Die HAL baut der Hardware-Agent.

## Was geprüft ist und was nicht

| Punkt | Stand |
|---|---|
| Paketbau, Zustände, Kommandos, Ringpuffer, Nachliefern, Lücken, Warteschlange der Anfragen | **automatisch getestet** auf dem Rechner: dieselben C++-Dateien wie auf dem Board, gegen die Vektoren und den Codec aus AP1 (`tests/`, zusammen 497 Tests) |
| Erkennung verlorener Samples beim Polling | **automatisch getestet** gegen ein simuliertes Board. Die Laufzeiten im Modell sind Annahmen, siehe unten |
| Vergleichswerkzeug `tools/compare_logs.py` | **automatisch getestet** mit erzeugten Dateien |
| Sketch, Bluetooth-Teil, USB-Kommandos, HAL für das Board | **nur übersetzt** mit `arduino-cli` 1.6.0 und dem Paket Seeeduino:nrf52 1.1.13, ohne Warnungen im eigenen Code (`--warnings all`). 129700 Byte Flash (15 %), 87736 Byte RAM (36 %). Der Bluetooth-Teil wurde dreimal gegen den Quelltext von Bluefruit und SoftDevice gegengelesen, das ersetzt keinen Lauf am Board |
| Alles am Board: Funk, MTU, Verbindungsparameter, LEDs, USB-Ausgabe, Flash-Zähler, Zeitverhalten | **lief nie auf Hardware.** Der Bau-Agent hat kein Board |
| Abfolge der Befehle unten | nicht ausgeführt, ausser Übersetzen und Tests unter Windows |

## Aufbau

| Datei | Inhalt | Arduino nötig |
|---|---|---|
| `vbt_packet.h/.cpp` | Pakete bauen und Anfragen lesen: Info, Status, Control, Raw | nein |
| `vbt_core.h/.cpp` | Zustände, Kommandos, Ringpuffer, Raw-Pakete aus dem Puffer, Fälligkeit des Status | nein |
| `vbt_cadence.h/.cpp` | erkennt beim Polling verlorene Samples an der Zeit | nein |
| `vbt_reqq.h/.cpp` | Warteschlange der Anfragen zwischen Bluetooth und `loop()` | nein |
| `hal.h` | Naht zur Hardware mit den Namen aus `docs/shared/schnittstellen.md` (H4, H5): `hal_init`, `hal_imu_start`, `hal_time_us` usw. | nein |
| `hal_xiao_test.cpp` | Test-Umsetzung der Naht: IMU über I2C wie im USB-Logger, Zeit über RTC2 | ja |
| `ble_logger_test.ino` | Bluetooth (Bluefruit), USB-Ausgabe, LEDs, Ablauf in `loop()` | ja |
| `tests/` | Prüfprogramm `vbt_host.cpp` und pytest | nein |
| `tools/compare_logs.py` | vergleicht eine USB-Aufnahme mit dem Export der Web-App | nein |

### Die Naht zur HAL

`hal.h` folgt `docs/shared/schnittstellen.md`, Teil Hardware v0.1: Sample und Block wie in H4, Funktionen wie in H5. Die echte HAL des Hardware-Agenten soll `hal_xiao_test.cpp` ersetzen können, ohne dass der Sketch sich ändert. Ganz geht das noch nicht:

| Punkt | Stand in der Test-Firmware |
|---|---|
| `hal_init`, `hal_imu_start`, `hal_imu_stop`, `hal_imu_get_scale`, `hal_imu_dropped`, `hal_time_us`, `hal_usb_present`, `hal_kv_read`, `hal_kv_write` | Namen und Signaturen aus H5 |
| Block-Callback | H5 nennt den Typ `hal_imu_block_cb_t`, aber nicht seine Signatur. Annahme: `void (*)(const hal_imu_block_t *)` |
| Bits in `flags` des Blocks | H4 nennt die Bits, keine Namen. Annahme: `HAL_IMU_FLAG_LOST` (Bit 0), `HAL_IMU_FLAG_SAT` (Bit 1). Die Test-HAL setzt Bit 1 nie, den Anschlag prüft `vbt_core` selbst an jedem Sample |
| Schlüssel für `hal_kv` | H5 legt keine fest. Annahme: 0x0001 für `boot_count`, als uint16 |
| `hal_device_id` | steht noch nicht in H5, nur als Vorschlag in `docs/01_hardware/firmware-hal.md` Kap. 5 (64 Bit aus FICR DEVICEID). So umgesetzt, ins Info-Paket gehen die unteren 32 Bit |
| `hal_reboot` | ebenfalls nur Vorschlag, der Typ von `mode` ist nicht festgelegt. Nicht umgesetzt, REBOOT ruft im Sketch den Systemreset direkt |
| `hal_imu_poll`, `hal_imu_who_am_i`, `hal_imu_held`, `hal_imu_bus_errors` | gibt es nur in der Test-HAL. Mit der echten HAL (Sensor-FIFO) fallen sie weg, der Sketch muss dann an diesen Stellen angepasst werden |
| Abweichungen der Test-HAL | ein Sample je Block (Polling statt Sensor-FIFO), Zeitstempel beim Auslesen, nur 208 oder 416 Hz bei 16 g und 2000 dps, `hal_imu_dropped` aus der Zeit geschätzt, `hal_usb_present` erst nach dem Start von Bluetooth gültig |
| `hal_batt_mv`, `hal_batt_charging`, `hal_temp_c`, `hal_led_set`, `hal_button_set_cb`, `hal_may_sleep`, `hal_wake_reason` | aus H5, hier nicht umgesetzt. Akku und Laden überlässt der Auftrag der HAL, die LEDs schaltet der Sketch direkt, einen Taster hat das blosse Board nicht |
| Achsen | H4 verlangt Gehäuse-Achsen. Die Zuordnung in H3 ist noch offen, die Test-HAL liefert Chip-Achsen |
| Reihenfolge beim Start | `hal_init` folgt `firmware-hal.md` Kap. 1, Schritte 1 bis 4: P0.14 LOW, P1.08 HIGH mit hoher Treiberstärke, `Wire1` mit 400 kHz und WHO_AM_I, RTC2. Der Sketch setzt P0.14 zusätzlich als erste Anweisung in `setup()` |
| IMU-Reset | H5 nennt ihn für `hal_init`. Die Test-HAL setzt die IMU erst in `hal_imu_start` zurück, wie der USB-Logger |
| `hal_imu_get_scale` vor dem Start | H5 sagt nicht, ob das gilt. Der Sketch ruft es in `setup()` und fällt bei einem Fehler auf die Werte aus H2 zurück |
| Zähler der Neustarts im Flash | liegt seit dieser Umstellung in der Datei `/vbt_0001`. War vorher schon eine Fassung dieser Firmware auf dem Board, beginnt `boot_count` einmal wieder bei 1, die alte Datei `/vbt_boot` bleibt ungenutzt liegen |

Die Logik läuft ganz in `loop()`. Die Bluetooth-Callbacks legen nur Bytes und Zahlen ab, jeweils in einem kurzen kritischen Abschnitt, weil sie `loop()` an jeder Stelle unterbrechen können. Notifications gehen direkt über den SoftDevice-Aufruf `sd_ble_gatts_hvx`, weil `BLECharacteristic::notify` bei voller Warteschlange bis 100 ms wartet und in dieser Zeit Samples verloren gingen. Die MTU liest der Sketch aus den Ereignissen des SoftDevice mit und nicht aus dem Verbindungsobjekt von Bluefruit, das beim Abbruch ohne Vorwarnung gelöscht wird.

## Übersetzen und Flashen

Voraussetzungen wie in `docs/02_software/usb-test.md` (arduino-cli, Board-Paket "Seeed nRF52 Boards", `adafruit-nrfutil`).

```bash
arduino-cli compile -b Seeeduino:nrf52:xiaonRF52840Sense --warnings all firmware/ble_logger_test
arduino-cli upload  -b Seeeduino:nrf52:xiaonRF52840Sense -p /dev/ttyACM0 firmware/ble_logger_test
```

Unter Windows (nicht am Board ausprobiert, dort liefen nur Übersetzen und Tests): Der Port heisst `COM<n>`, `arduino-cli board list` zeigt ihn. `adafruit-nrfutil` muss nicht installiert werden, das Board-Paket bringt es für Windows mit. Statt `cat /dev/ttyACM0` zeigt `arduino-cli monitor -p COM<n> --config 115200` die Ausgabe. Den Monitor vor `usb_record.py` schliessen, den Port kann nur ein Programm öffnen. `usb_record.py` findet den Port selbst oder nimmt `--port COM<n>`.

## Tests auf dem Rechner

```bash
pip install pytest
python -m pytest firmware/ble_logger_test/tests
```

Braucht einen C++-Compiler. Gesucht wird in dieser Reihenfolge: Umgebungsvariable `CXX`, `g++`, `clang++`, `c++`, `zig`. Die Tests bauen `tests/vbt_host.cpp` zusammen mit `vbt_packet.cpp`, `vbt_core.cpp`, `vbt_cadence.cpp` und `vbt_reqq.cpp` und steuern das Programm zeilenweise. Was die Firmware baut, dekodiert der Codec `protocol/vbtproto.py` aus AP1.

## Was die Firmware kann

- Dienst mit Info, Control, Status und Raw nach Protokoll Kap. 4. Name `VBT-XXXX` (letzte vier Hex-Stellen der Gerätenummer), ohne Pairing.
- Kommandos PING, SET_TIME, START_SET, STOP_SET, END_SESSION, STREAM_START, STREAM_STOP, IDENTIFY, REBOOT. Die übrigen Kommandos der Tabelle antworten mit Status 5, unbekannte Opcodes mit Status 1.
- Zustände IDLE, SET, PAUSE und ERROR. Nach START_SET aus IDLE werden 200 ms verworfen, dann beginnt `sample_index` bei 0. Aus PAUSE läuft die IMU schon, der neue Satz beginnt sofort bei 0.
- Raw-Pakete mit so vielen Samples, wie die ausgehandelte MTU trägt (19 bei MTU 247). Unter MTU 31 passt kein Sample, STREAM_START antwortet dann mit Status 6.
- Die MTU handelt in der Regel das Telefon oder der Rechner aus. Bleibt sie 1 s nach dem Verbinden bei 23, fragt der Sensor selbst nach 247 und nach längeren Paketen der Funkschicht. Antwortet die Gegenseite darauf 30 s lang nicht, trennt der Sensor die Verbindung.
- START_SET aus PAUSE antwortet mit Status 4 (beschäftigt), solange ein Stream läuft und das Paket mit LAST des gestoppten Satzes noch nicht gesendet ist. Sonst ginge der Rest ohne Meldung verloren. Ohne Zuhörer (kein Stream, STREAM_STOP, Abbruch) wartet der Sensor nicht. Die App meldet den Status, man startet noch einmal.
- Bis vier Anfragen warten in der Reihenfolge ihres Eingangs. Die nächsten vier werden mit Status 4 beantwortet, weitere bleiben ohne Antwort.
- Ringpuffer für 4096 Samples, rund 9,6 s. Nachliefern ab `ab_index`. Was nicht mehr im Puffer liegt oder beim Auslesen der IMU verloren ging, meldet das nächste Paket mit GAP. `sample_index` zählt über die Lücke weiter.
- `batt_mv` ist 0 (nicht gemessen), `caps` nennt nur Rohdaten-Stream und Nachliefern.

## LEDs

| LED | Bedeutung |
|---|---|
| Grün | Satz läuft |
| Blau | verbunden. Blinkt 3 s nach IDENTIFY |
| Rot | Zustand ERROR (IMU nicht gefunden oder nicht gestartet) |
| Rot blinkt schnell | Bluetooth liess sich nicht starten, die Firmware bleibt stehen |

Die Polarität (low-aktiv) stammt aus dem Board-Paket und ist nicht am Board geprüft.

## USB

115200 Baud, Textformat des USB-Loggers. Die Firmware schreibt nur, wenn ein Programm den Port geöffnet hat, und wartet nie auf den Rechner: Was nicht sofort in den Puffer passt, wird verworfen und gezählt (`usb_dropped`).

| Zeile | Inhalt |
|---|---|
| `#H,vbt-ble-test,0.1.0,who_am_i=0x6A,IMU ok (LSM6DS3TR-C),device_id=0x1a2b3c4d` | Lebenszeichen alle 2 s, auch während eines Satzes. `device_id` ist die Kennung des Chips (FICR DEVICEID, untere 32 Bit), dieselbe wie im Info-Paket und im Export der App. Der Wert hier ist ein Beispiel |
| `#I,0,LSM6DS3TR-C onboard Chip-Achsen,416,0.000488,0.070000` | Kopf, beim Start der IMU und nach dem Kommando `S` |
| `#B,0,<sample_index>,<t_us>,1,0` und `ax,ay,az,gx,gy,gz` | ein Block je Sample des Satzes. `t_us` ist die Zeit seit dem Start des Boards |
| `#D,connect`, `#D,disconnect`, `#D,mtu,<n>` | Verbindung und ausgehandelte MTU |
| `#D,start,set_id=<n>` | vor dem ersten Sample jedes Satzes |
| `#D,stop,samples=..,lost=..,held=..,i2c_errors=..,usb_dropped=..` | am Ende jedes Satzes, alle Zahlen gelten für diesen Satz. `held` siehe Bekannte Grenzen. Ein Satz ohne ein einziges Sample hat weder `#D,start` noch `#D,stop` |
| `#E,...` | Fehler |

Kommandos, damit `analysis/scripts/usb_record.py` unverändert läuft:

- `S416` startet einen eigenen Satz mit `set_id` 0, wenn gerade keiner läuft (IDLE oder PAUSE). Aus PAUSE verwirft das den Puffer des gestoppten Satzes, wie jedes START_SET. Holt eine App gerade noch den Rest des gestoppten Satzes, kommt stattdessen `#E,busy` und kein Satz beginnt. Läuft schon ein Satz, kommt nur die Zeile `#I` und die Aufnahme hängt sich an.
- `X` stoppt einen über USB gestarteten Satz. Der Sensor bleibt in PAUSE, damit eine verbundene App den Rest samt LAST noch bekommt. Einen Satz der App lässt `X` laufen. In beiden Fällen schweigen die `#B`-Zeilen danach bis zum nächsten `S` oder Satzbeginn. An dieser Ruhe erkennt `usb_record.py` das Ende.
- Steuert die App einen Satz (START_SET, STOP_SET oder END_SESSION angenommen), gehört er nicht mehr der USB-Aufnahme. Ein späteres `X` stoppt ihn nicht.
- Solange ein über USB gestarteter Satz läuft, bekommt die App auf START_SET Status 3. Sie kann mit STREAM_START mithören.

Unterschiede zum USB-Logger:

- Das Feld `seq` in `#B` ist der `sample_index` des Satzes und nicht ein Zähler seit dem Einschalten.
- Zwei Sätze in einer Datei beginnen beide bei Index 0. Die Zeile `#D,start` trennt sie. `logio` und `compare_logs.py` erwarten einen Satz pro Datei.
- Es gibt keine `#T`-Zeilen. `#H`, `#I` und `#D` enden mit LF statt CRLF. `#H` trägt einen anderen Namen und kommt auch während eines Satzes.
- Nur 416 Hz. `usb_record.py --odr 208` bekommt `#E,odr_not_supported` und eine leere Aufnahme.
- Passt eine Zeile nicht in den USB-Puffer (256 Byte, rund 9 ms), fällt sie weg. In der USB-Datei sieht das aus wie ein Sprung im Index, also wie ein Verlust der IMU. Unterscheiden lässt es sich an `usb_dropped` und am Vergleich mit dem Export der App.

## Abnahme am Board

Noch nie ausgeführt. Bitte Abweichungen melden, auch kleine.

1. Flashen. `cat /dev/ttyACM0` (Windows: `arduino-cli monitor -p COM<n> --config 115200`) zeigt alle 2 s das Lebenszeichen mit `who_am_i=0x6A` und `device_id=0x...`.
2. Web-App öffnen (https://theac1.github.io/VBT-Tracker/ oder lokal nach `web/README.md`) und mit `VBT-XXXX` verbinden. Die blaue LED leuchtet, am USB erscheint `#D,connect` und danach `#D,mtu,<n>` (247 oder der Wert, den das Telefon erlaubt). Nicht über die Bluetooth-Einstellungen des Betriebssystems koppeln, nur über die App verbinden. Bleibt die MTU bei 23, kommt kein Stream zustande. Bitte die Zeilen `#D,mtu...` und `#D,data_length...` melden.
3. In der App einen Satz starten. Die grüne LED leuchtet.
4. Im Ordner `analysis`: `python scripts/usb_record.py --name funk_vergleich --seconds 60`. Die Aufnahme hängt sich an den laufenden Satz und endet nach 60 s von selbst, der Satz läuft weiter.
5. Danach in der App den Satz stoppen und die Datei exportieren. Am USB erscheint `#D,stop,...`.
6. Vergleichen:

```bash
python firmware/ble_logger_test/tools/compare_logs.py analysis/data/raw/<usb>.log <export der app>.log
```

Erwartet: Im gemeinsamen Bereich keine verschiedenen Rohwerte. Fehlt auf der USB-Seite etwas, hat der Rechner nicht schnell genug gelesen (`usb_dropped` in der Zeile `#D,stop`). Fehlt auf der Funk-Seite etwas, muss die App dort eine Lücke anzeigen, und zwar eine gemeldete. Die USB-Aufnahme beginnt später und endet früher als der Satz. Das Werkzeug nennt diese Samples getrennt als "ausserhalb des gemeinsamen Bereichs", das ist kein Fehler.

Weitere Proben: Verbindung während des Satzes trennen (Handy weglegen, Bluetooth aus) und wieder verbinden. Die App fordert ab dem nächsten erwarteten Index nach. Dauert der Unterbruch länger als rund 9 s, fehlt der Anfang der Lücke und wird mit GAP gemeldet.

## Bekannte Grenzen

- **Polling statt Sensor-FIFO.** Die IMU sagt nicht, dass ein Sample überschrieben wurde. Die HAL erkennt es an der Zeit (`vbt_cadence`) und lässt den Zähler springen, das nächste Paket trägt GAP. Dazu führt sie ein Zeitraster im Takt der IMU mit. Nach einer Pause der Schleife hält sie das gelesene Sample zurück, bis das nächste gelesen ist. Erst dann steht fest, wie viele fehlen. Das Sample kommt eine Periode später an, die Lücke stimmt in Ort und Grösse.
  - Voraussetzung: `loop()` fragt die IMU klar öfter ab, als sie Samples liefert (alle 2,3 ms). Wie schnell `loop()` auf dem Board wirklich läuft, ist nicht gemessen.
  - Im simulierten Board: keine erfundene Lücke bei Abfragen alle 0,1 bis 0,6 ms und einer echten Rate bis 10 % neben der Nennrate. Nach Aussetzern von 1 ms bis 1 s waren in 60 Läufen mit rund 23000 Lücken 6 um genau 1 falsch gezählt, der Index lief nie mehr als 1 neben dem wahren Zähler.
  - Wird die Abfrage zwischen dem Lesen des Sensors und dem Zeitstempel länger als rund 1,2 ms unterbrochen, entstehen einzelne erfundene Verluste (im Modell bis 5 in 60 s).
  - Fragt die Schleife seltener ab, als die IMU liefert, ist die Zählung unbrauchbar. Erkennbar an `held` in der Zeile `#D,stop`: die Zahl der Samples, die nach einer Pause gelesen wurden. Normal ist ein kleiner Bruchteil von `samples`. Ist es ein grosser Teil, stimmen `lost` und die Lücken nicht.
- **Chip-Achsen statt Gehäuse-Achsen.** Das Protokoll (Kap. 4.4) verlangt Gehäuse-Achsen nach der Tabelle der HAL. Die Zuordnung ist in `schnittstellen.md` H3 noch offen und wird erst am Board ausgemessen, darum bleibt `hw_rev` 0 (H1 nennt für den Prototyp sonst 1). Die Rohwerte sind dieselben wie beim USB-Logger.
- **Zeitstempel beim Auslesen**, nicht beim Messen, im Raster von 30,5 us (RTC2). Die Nennrate im Info-Paket ist 416 Hz, die Zeitstempel folgen der echten Rate.
- **Kein Akkubetrieb.** P0.14 wird als erste Aktion in `setup()` auf LOW gesetzt. Kein Battery Service, kein Laden, kein Schlafen.
- **Nicht koppeln.** Das Protokoll kennt in Phase 1 kein Pairing. Bluefruit nimmt eine Kopplung trotzdem an, wenn man sie in den Bluetooth-Einstellungen des Betriebssystems auslöst, und schreibt dann Schlüssel in den Flash. Das hält den Prozessor rund 85 ms an (Angabe aus dem Quelltext, nicht gemessen), in einem Satz gingen dabei Samples verloren. Die Web-App löst keine Kopplung aus.
- **Sendewarteschlange für drei Notifications.** Mehr richtet das Board-Paket mit `BANDWIDTH_MAX` nicht ein. Bei MTU 247 reicht das rechnerisch gut. Bei kleiner MTU (unter rund 70) ist offen, ob die Funkstrecke 428 Samples pro Sekunde schafft. Der Ringpuffer fängt Rückstand auf, was überläuft, wird mit GAP gemeldet.
- **Antworten ohne eingeschaltete Notification.** Schreibt die Gegenseite ein Kommando, ohne die Notification von Control einzuschalten, versucht der Sensor die Antwort 20 ms lang und verwirft sie dann. Dasselbe gilt für den Status.
- **Der Status für Read** wird bei jeder Änderung und im Satz einmal pro Sekunde erneuert, dazu bei jedem Verbinden. `idx_head` kann beim Lesen also bis 1 s alt sein.
- **Zähler am Satzende.** Zwischen STOP_SET und der Zeile `#D,stop` fragt die Schleife die IMU noch ein- bis zweimal ab. Was dabei verloren geht oder zurückgehalten wird, zählt noch zum beendeten Satz. Das sind höchstens einzelne Zähler.
- **Ende der PAUSE nach 10 min.** Geht der Sensor nach 10 min von PAUSE nach IDLE (Protokoll Kap. 5), verfällt ein LAST, das noch nicht gesendet ist. Die App erfährt das Satzende dann nur über den Status.
- **Kein Speichern über einen Neustart.** Die Uhrzeit aus SET_TIME und der Satz gehen beim Neustart verloren. Nur der Zähler der Neustarts liegt im Flash.
- Lesarten des Protokolls, wo es Lücken hat: `docs/02_software/status-bauagent.md`.
