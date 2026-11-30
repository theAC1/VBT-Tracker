# Architektur Software, M0

Stand 28.11.2026, Software-Agent. Kennzeichnung: **[Q]** belegt, **[A]** Annahme.

## 1. Rechenort

**Entscheid für M1 bis M3: Der Sensor sendet Rohdaten, die gesamte Auswertung läuft in der App.**

Begründung:
- Der Algorithmus ist noch nicht entwickelt. In der App lässt er sich ändern, ohne den Sensor neu zu flashen.
- Die Validierung braucht Rohdaten. Nur so lässt sich die bekannte Überschätzung bei leichten, schnellen Lasten untersuchen.
- Die Funkstrecke reicht mit Reserve: 2,6 kB/s bei 208 Hz (Rechnung in `ble-protokoll.md`, Kap. 7).

Nachteile, ehrlich: höherer Stromverbrauch durch Dauer-Streaming (Grösse unbekannt, misst der Hardware-Agent in seinem M3), und ohne Verbindung gibt es keine Auswertung, nur Nachlieferung aus dem Puffer.

**Neubewertung nach M2/M3.** Rep-Erkennung auf dem Sensor lohnt sich, wenn eines davon zutrifft: Laufzeit unter 8 h wegen Streaming, häufige Verbindungsabbrüche im Gym, oder der Wunsch nach Betrieb ohne Handy. Das Protokoll hat dafür die Rep-Charakteristik schon reserviert.

## 2. Datenfluss

```
IMU -> HAL (Hardware-Agent) -> Ringpuffer -> BLE Raw-Notify
   -> App: Dekodieren -> Lücken prüfen -> Kalibrierung -> Orientierung
   -> Schwerkraftabzug -> Integration mit ZUPT -> Rep-Segmentierung -> Kennzahlen -> Anzeige, Speicher
```

Die Stufen ab "Kalibrierung" folgen der Pipeline von gym-imu (MIT-Lizenz). [Q1] Dort vorhanden: affine Kalibrierung des Accelerometers, gleitender Mittelwert, Mahony-Filter mit Gyro-Bias, Schwerkraftabzug, Integration mit ZUPT und Stillstandserkennung. Eine Rep-Segmentierung ist dort nicht beschrieben, die entwickeln wir selbst. gym-imu nutzt einen MPU6050 und Übungen wie Klimmzüge und Dips, die Übertragbarkeit auf die Langhantel ist offen. [A]

## 3. Wo welcher Code lebt

| Teil | Sprache | Zweck |
|---|---|---|
| `/analysis` | Python (numpy, Jupyter) | Referenz-Implementierung der Pipeline, Entwicklung auf echten Rohdaten (M2) |
| `/web` | TypeScript | Web-Bluetooth-App, ab M3 mit Portierung der Pipeline |
| `/firmware/app` | C/C++ | BLE, Zustandsautomat, Ringpuffer. Baut auf `/firmware/hal` auf |
| `/protocol/testvectors` | JSON | Gleiche Testdaten für Firmware, Python und Web |

Die Python-Version ist die Referenz. Die TypeScript-Version muss auf denselben Eingabedateien dieselben Kennzahlen innerhalb einer festgelegten Toleranz liefern (Golden-Test). So gibt es keine zwei Wahrheiten.

Falls in M4 Rep-Erkennung auf den Sensor kommt, wäre ein gemeinsamer C-Kern für Sensor und App denkbar. Das ist heute kein Entscheid, nur eine Option.

## 4. App-Framework

**Phase 1 (Entscheid): Statische Web-App mit Vite und TypeScript, Web Bluetooth, kein Backend.** Speicherung als CSV-Download, später IndexedDB.

Randbedingungen von Web Bluetooth:
- Nur über HTTPS oder localhost. [Q2]
- Chrome auf Android, ChromeOS, macOS und Windows: ohne Flag verfügbar. [Q3]
- **Chrome auf Linux: nur teilweise umgesetzt und nicht offiziell unterstützt, braucht das Flag `chrome://flags/#enable-experimental-web-platform-features`.** [Q3] Betrifft Juans Linux-Rechner direkt. Folge: Hauptplattform für Tests ist ein Android-Handy, Linux-Desktop nur als Zusatz.
- iOS: Safari unterstützt Web Bluetooth nicht. [Q4] Ausweg ist der Browser Bluefy (gratis im App Store). [Q5] Wie zuverlässig Bluefy bei 11 bis 30 Notifications pro Sekunde ist, ist nicht belegt und muss getestet werden. [A]

Hosting: HTTPS ist Pflicht. Möglich sind Vercel, GitHub Pages oder Self-Hosting. Für die Entwicklung genügt localhost, auf dem Android-Handy per USB-Portweiterleitung. Vor dem ersten Deployment frage ich Juan, wohin.

**Phase 2 (Tendenz, Entscheid Ende M3 durch Juan):**

| Option | Dafür | Dagegen |
|---|---|---|
| Capacitor + `@capacitor-community/bluetooth-le` | API ist an Web Bluetooth angelehnt, unterstützt Web, Android und iOS. [Q6] Der TypeScript-Code aus Phase 1 inklusive Pipeline bleibt. Passt zu Juans Web-Stack | WebView statt nativer Oberfläche. Verhalten im Hintergrund und bei hoher Paketrate nicht belegt [A] |
| Flutter + `flutter_blue_plus` | Verbreitet, native Oberfläche | Pipeline müsste nach Dart portiert werden (dritte Implementierung). Lizenz seit Version 2: frei für private Nutzung, kommerzielle Nutzung braucht eine Kauflizenz, dazu ein Lizenz-Ping beim Build. [Q7] |

Meine Tendenz ist Capacitor, weil nur eine Codebasis für die Auswertung bleibt. Flutter wäre die Wahl, wenn sich in M3 zeigt, dass die WebView bei BLE oder im Hintergrund nicht reicht. Der Vorschlag im Auftrag war Flutter, deshalb ist das hier ausdrücklich als Abweichung markiert.

Kosten, vor denen ich frage: Eine native iOS-App braucht ein Apple-Entwicklerkonto (kostenpflichtig, Betrag nicht geprüft). Android geht ohne Store per APK.

## 5. Firmware-Framework (Vorschlag an den Hardware-Agenten)

Die Wahl betrifft beide Agenten und ist noch nicht entschieden.
- Vorschlag: M1 mit Arduino und dem Paket "Seeed nRF52 Boards" (Bluefruit-Stack). Laut Seeed-Wiki ist dieses Paket für Bluetooth und Stromsparen gedacht, das mbed-Paket für IMU- und Mikrofon-Funktionen. [Q8] Hier steckt ein möglicher Konflikt: Der Hardware-Agent muss prüfen, ob der IMU-Treiber mit FIFO im Bluefruit-Paket sauber läuft.
- Später Zephyr / nRF Connect SDK für OTA mit MCUboot und für das Stromsparen.
- Damit der Umstieg wenig kostet: Zustandsautomat, Ringpuffer und Paketbau in reinem C ohne Abhängigkeit vom BLE-Stack, der Stack nur als dünne Schicht darunter.

## 6. Arbeiten ohne Hardware
- Ein Schein-Sensor in der Web-App: Er liest eine CSV-Datei und erzeugt daraus Raw-Pakete exakt nach Protokoll. Damit entsteht die M1-Seite, bevor das Board da ist.
- Simulierte IMU-Daten (bekannte Bahn, daraus a und ω, plus Rauschen und Bias) für die Pipeline. Vorteil: Die wahre Geschwindigkeit ist bekannt. Alles Simulierte liegt unter `/analysis/data/sim` und heisst im Dateinamen `sim_`.
- Öffentliche Aufnahmen aus gym-imu, falls die CSV-Dateien im Repo liegen. Das ist noch nicht geprüft. [A]

## 7. Repo-Struktur (Vorschlag)

```
vbt-tracker/
  docs/                  Kopie der Projekt-Dokumente
  hardware/              CAD, STL (Hardware-Agent)
  firmware/
    hal/                 Hardware-Schicht (Hardware-Agent)
    app/                 BLE, Zustandsautomat, Ringpuffer (Software-Agent)
  protocol/
    testvectors/         Hex-Dumps und erwartete Dekodierung
  analysis/
    vbt/                 Python-Paket: io, calib, orientation, velocity, reps, metrics
    notebooks/
    data/raw/            echte Aufnahmen
    data/sim/            Simulation, klar getrennt
    tests/
  web/
    src/ble/             Protokoll, Verbindung, Schein-Sensor
    src/dsp/             Pipeline (ab M3)
    src/ui/
  app/                   Phase 2
```

Repo seit 30.11.2026: https://github.com/theAC1/VBT-Tracker-Software (öffentlich). Bisher liegen dort nur die Software-Dokumente, die Ordner entstehen mit dem ersten Code. Geteilte Dokumente (`docs/shared/`) und Hardware-Dokumente bleiben im Claude-Projekt als einzige Quelle.

## 8. Messgenauigkeit in der App
- Jede Kennzahl bekommt eine Unsicherheit aus der Validierung (M3), vorher wird sie als "nicht validiert" angezeigt.
- Geschwindigkeit mit zwei Nachkommastellen in m/s, nicht mehr. Die Referenzstudie zum Original zeigt Abweichungen von 0,09 bis 0,25 m/s, mehr Stellen wären Scheingenauigkeit (Quelle in `docs/00_recherche/gpath-pin-recherche.md`).
- Reps mit Datenlücke oder Sensor am Anschlag werden markiert und nicht gezählt.

## Quellen
- [Q1] gym-imu, README und Lizenz: https://github.com/FedericoPacheco/gym-imu
- [Q2] Chrome-Doku Web Bluetooth: https://developer.chrome.com/docs/capabilities/bluetooth
- [Q3] Web Bluetooth Implementation Status: https://raw.githubusercontent.com/whatwg/bluetooth/main/implementation-status.md
- [Q4] caniuse, Web Bluetooth: https://caniuse.com/web-bluetooth
- [Q5] Bluefy im App Store: https://apps.apple.com/app/id1492822055
- [Q6] Capacitor Bluetooth LE Plugin: https://github.com/capacitor-community/bluetooth-le
- [Q7] flutter_blue_plus Lizenz: https://pub.dev/packages/flutter_blue_plus/license
- [Q8] Seeed-Wiki XIAO nRF52840 (Aussage über eine Kopie des Wikis gelesen, am Original zu bestätigen): https://wiki.seeedstudio.com/XIAO_BLE/
