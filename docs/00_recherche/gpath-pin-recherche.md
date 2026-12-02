# Recherche gpath Pin (Stand 28.11.2026)

Ausgangslage für beide Agenten. Fakten sind belegt, Vermutungen sind als solche markiert.

## Was der gpath Pin ist
- 6-Achsen-IMU (Accelerometer + Gyroskop) für Velocity Based Training (VBT), magnetisch an Langhantel oder Gewichtsstapel.
- BLE 5.0, USB-C, 57 x 30 x 17 mm, 32 g, Laufzeit "8hrs+". Hersteller Gpath sp. z o.o., Gdańsk.
- Pin braucht das Handy zum Aufzeichnen. App berechnet Mean/Peak/Propulsive Velocity, Power, e1RM, Load-Velocity-Profil, 3D-Bahn.
- Nicht öffentlich: SoC, IMU-Typ, Akku, IP-Klasse.

## Indizien aus Reverse Engineering (GPProbe, github.com/nalkamaa/GPProbe, inoffiziell)
- BLE-Name "GPATH_Sensor", Handshake 0x06 -> 0x86, Rep-Kennzahlen live, danach 80-Hz-Rohdatenburst (Paket 0xA4).
- Skalierung 2048 LSB/g und 16,4 LSB/°/s, also ±16 g und ±2000 °/s.
- Vermutung: Rep-Erkennung auf dem Pin, Detailauswertung in der App.

## Messqualität (MDPI Sports 2026, 14(7), 263, doi 10.3390/sports14070263)
- Bankdrücken, 12 Probanden, Referenz Chronojump-Seilzug.
- Systematische Überschätzung MPV: 0,253 m/s bei 20 % 1RM bis 0,091 m/s bei 80 % 1RM. CV 5,1 bis 6,0 %, CCC 0,877.
- Folgerung: Für Trends brauchbar, absolute Werte bei schnellen, leichten Lasten ungenau. Typisches IMU-Problem.

## DIY-Empfehlung aus der Recherche
- Board: Seeed XIAO nRF52840 Sense (nRF52840, BLE 5, LSM6DS3TR-C onboard, BQ25101-Lader). Alternative IMU: BMI270 oder LSM6DSV16X.
- Board-Fallen laut Seeed-Wiki: P0.13 wählt Ladestrom (hochohmig = 50 mA, LOW = 100 mA). P0.14 beim Akku-Messen LOW halten, beim Laden nie HIGH (sonst Schaden an P0.31).
- Akku LiPo 3,7 V, 150 bis 400 mAh mit Schutzschaltung. Neodym-Magnete. Gehäuse PETG/ASA plus TPU-Dämpfung. Kein Magnetometer verwenden (Magnete).
- Material ca. 30 bis 50 CHF (Schätzung).
- Signalpipeline (nach gym-imu): Kalibrierung (6 Lagen) -> Glättung -> Mahony/Madgwick mit Gyro-Bias -> Schwerkraftabzug -> Integration mit ZUPT an Umkehrpunkten -> Rep-Segmentierung -> MV, PV, MPV, Velocity Loss -> Power P = m(g+a)v -> e1RM aus Load-Velocity-Regression.
- Firmware: Arduino (Seeed nRF52 Core) für Prototyp, später Zephyr/nRF Connect SDK (Stromsparen, OTA via MCUboot/SMP).
- App: Phase 1 Web Bluetooth, Phase 2 Flutter (flutter_blue_plus) mit SQLite, Phase 3 optional Supabase-Sync.

## Open-Source-Vorlagen
- FedericoPacheco/gym-imu: XIAO ESP32-C3 + MPU6050, ESP-IDF, NimBLE, Gehäuse, BOM, Jupyter-Analyse (nächster Bauplan)
- epurola/barbell-tracker: XIAO ESP32-S3 mit Display, LSM6DS3 500 Hz
- joelmiranda323/Barbell-Velocity-Tracker: XIAO ESP32-S3 + LSM6DSV16X
- reposandreps/LFTVBT: M5StickS3, Load-Velocity-Profil
- Macrophage87/BarSpeed: Android-App, WitMotion-IMU, ZUPT
- squatsandsciencelabs/OpenBarbell-V3: Open-Source-Seilzugsensor (Referenz)
- nalkamaa/GPProbe: Web-BLE-Client für Original-Pin
- Jiibben/vbt-studio: Geschwindigkeit aus Video (Vergleichsmessung)
- samuelibsmith/vbt-trainer: Seilzug-Encoder mit 600-PPR-Drehgeber

## Rechtliches (CH)
- Eigengebrauch mit zertifiziertem Funkmodul: geringes Risiko. Bei Weitergabe/Verkauf FAV-Konformität (BAKOM) nötig.
- LiPo mit Schutzschaltung, nicht unbeaufsichtigt laden.
- Daten Dritter oder Cloud/LLM: revDSG/DSGVO beachten.
