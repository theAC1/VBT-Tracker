// VBT Tracker: verlorene Samples beim Polling erkennen
//
// Die Test-Firmware fragt die IMU per Polling ab. Kommt die Abfrage zu spaet,
// hat die IMU das vorige Sample schon ueberschrieben. Der Sensor meldet das
// nicht, erkennbar ist es nur an der Zeit. Diese Datei fuehrt dazu ein
// Zeitraster im Takt der IMU mit und zaehlt, wie viele Rasterstellen zwischen
// zwei gelesenen Samples liegen.
//
// Voraussetzung: Die IMU wird in der Regel oefter abgefragt, als sie Samples
// liefert. Nur dann laesst sich ihr Takt mitfuehren.
//
// Zu jedem gelesenen Sample kennt die HAL zwei Zeiten: die Lesezeit t und die
// Zeit der letzten Abfrage, bei der die IMU noch nichts Neues hatte. Der
// Abtastzeitpunkt liegt dazwischen. Ist dieses Fenster kuerzer als eine
// Periode, liegt genau eine Rasterstelle darin und das Sample ist eindeutig.
//
// Nach einer laengeren Pause ist das Fenster zu lang. Endet die Pause nahe an
// einem Abtastzeitpunkt, ist offen, ob das Sample davor oder danach gelesen
// wurde. Darum wird ein solches Sample zurueckgehalten, bis das naechste
// gelesen ist: Liegt dieses eindeutig im Raster, liegt das zurueckgehaltene
// genau eine Stelle davor. Die Luecke wird so an der richtigen Stelle und in
// der richtigen Groesse gemeldet, das Sample kommt eine Periode spaeter an.
//
// Grenzen (siehe tests/test_cadence.py):
//   - folgen zwei Pausen direkt aufeinander, bleibt nur die Faustregel
//     "gelesen wurde das neueste Sample", die Zahl kann um 1 danebenliegen
//   - ueber sehr lange Pausen waechst der Fehler der geschaetzten Periode
//   - fragt die Schleife seltener ab, als die IMU liefert, ist jede Lesung
//     eine Pause und die Zaehlung unbrauchbar
//
// Reines C++ ohne Arduino, auf dem Rechner mit simulierten Zeiten getestet.

#ifndef VBT_CADENCE_H
#define VBT_CADENCE_H

#include <stdint.h>

struct vbt_cadence_t {
  bool have;              // erstes Sample gesehen
  bool pending;           // ein Sample ist zurueckgehalten
  uint64_t pending_t_q8;  // dessen Lesezeit, us * 256
  uint64_t grid_q8;       // geschaetzter Abtastzeitpunkt des letzten eingeordneten Samples, us * 256
  uint32_t period_q8;     // geschaetzte Abtastperiode, us * 256
  uint32_t period_min_q8;
  uint32_t period_max_q8;
  int64_t adj_q8;         // Summe der Korrekturen am Raster seit der letzten Anpassung der Periode
  uint32_t adj_steps;
  uint32_t steps_total;   // normale Schritte seit dem Start, zaehlt nur bis zum Ende der Startphase
};

// odr_hz ist die Nennrate. Die echte Rate darf bis 10 % abweichen.
void vbt_cadence_reset(vbt_cadence_t *c, uint16_t odr_hz);

// Fuer jedes gelesene Sample aufrufen. t_us ist die Lesezeit, window_us die Zeit
// seit der letzten Abfrage ohne neues Sample (oder seit dem vorigen Sample, wenn
// dazwischen keine Abfrage lag).
//
// Ergebnis: wie viele Samples jetzt eingeordnet sind, 0 bis 2. lost[k] nennt, wie
// viele Samples vor dem k-ten davon verloren gingen. Die Reihenfolge ist die der
// Lesungen: zuerst ein zurueckgehaltenes Sample, dann das aktuelle.
//   0  das aktuelle Sample zurueckhalten
//   1  ohne zurueckgehaltenes Sample: das aktuelle weitergeben
//      mit zurueckgehaltenem Sample: dieses weitergeben, das aktuelle zurueckhalten
//   2  das zurueckgehaltene und das aktuelle weitergeben
uint8_t vbt_cadence_step(vbt_cadence_t *c, uint64_t t_us, uint64_t window_us, uint32_t lost[2]);

#endif
