// VBT Tracker: verlorene Samples beim Polling erkennen, siehe vbt_cadence.h

#include "vbt_cadence.h"

// Die Periode wird alle 64 normalen Samples nachgefuehrt, nach dem Start alle 8,
// damit sie eingeschwungen ist, bevor die Einschwingzeit der IMU um ist.
#define ADJ_WINDOW 64u
#define ADJ_WINDOW_START 8u
#define ADJ_START_STEPS 64u

void vbt_cadence_reset(vbt_cadence_t *c, uint16_t odr_hz) {
  const uint32_t nominal_q8 = (uint32_t)((256000000ULL + odr_hz / 2) / (odr_hz ? odr_hz : 1));
  c->have = false;
  c->pending = false;
  c->pending_t_q8 = 0;
  c->grid_q8 = 0;
  c->period_q8 = nominal_q8;
  c->period_min_q8 = nominal_q8 - nominal_q8 / 10;
  c->period_max_q8 = nominal_q8 + nominal_q8 / 8;   // Rate 10 % tiefer heisst Periode 11 % laenger
  c->adj_q8 = 0;
  c->adj_steps = 0;
  c->steps_total = 0;
}

// Periode nachfuehren. Musste das Raster im Mittel geschoben werden, ist die
// geschaetzte Periode um diesen Betrag pro Schritt falsch.
static void track_period(vbt_cadence_t *c, int64_t adj_q8) {
  c->adj_q8 += adj_q8;
  const uint32_t window = c->steps_total < ADJ_START_STEPS ? ADJ_WINDOW_START : ADJ_WINDOW;
  if (c->steps_total < ADJ_START_STEPS) c->steps_total++;
  if (++c->adj_steps < window) return;
  int64_t p = (int64_t)c->period_q8 + c->adj_q8 / (int64_t)(2 * window);
  if (p < (int64_t)c->period_min_q8) p = c->period_min_q8;
  if (p > (int64_t)c->period_max_q8) p = c->period_max_q8;
  c->period_q8 = (uint32_t)p;
  c->adj_q8 = 0;
  c->adj_steps = 0;
}

uint8_t vbt_cadence_step(vbt_cadence_t *c, uint64_t t_us, uint64_t window_us, uint32_t lost[2]) {
  const uint64_t t = t_us << 8;
  if (!c->have) {
    c->have = true;
    c->grid_q8 = t;
    lost[0] = 0;
    return 1;
  }
  const uint64_t period = c->period_q8;
  uint64_t w = window_us << 8;
  if (w > t) w = t;

  if (w >= period - period / 16) {
    // Laengere Pause vor dieser Lesung: Wo das Sample im Raster liegt, zeigt erst die naechste.
    uint8_t count = 0;
    if (c->pending) {
      // Auch die Lesung davor war unsicher und laesst sich nicht mehr klaeren. Faustregel:
      // gelesen wurde das neueste Sample, also die letzte Rasterstelle vor seiner Lesezeit.
      uint64_t n = c->pending_t_q8 > c->grid_q8 ? (c->pending_t_q8 - c->grid_q8) / period : 0;
      if (n == 0) n = 1;
      c->grid_q8 += n * period;
      if (c->grid_q8 > c->pending_t_q8) c->grid_q8 = c->pending_t_q8;
      lost[count++] = (uint32_t)(n - 1);
    }
    c->pending = true;
    c->pending_t_q8 = t;
    return count;
  }

  // Genau eine Rasterstelle im Fenster (t - w, t]: die naechste zur Fenstermitte
  const uint64_t centre = t - w / 2;
  uint64_t n = centre > c->grid_q8 ? (centre - c->grid_q8 + period / 2) / period : 0;
  const uint64_t n_min = c->pending ? 2 : 1;     // jede Lesung ist ein neues Sample
  const bool forced = n < n_min;                 // das Raster stand zu weit vorn
  if (forced) n = n_min;

  // Raster nachfuehren: Der Abtastzeitpunkt liegt nie nach der Lesezeit und nie vor dem
  // Anfang des Fensters. Die letzte Abfrage ohne Daten ist nach dem Lesen des Sensors
  // gestempelt, der Abtastzeitpunkt kann darum knapp davor liegen: ein Tick der Uhr Spielraum.
  const uint64_t slack = period / 64;
  uint64_t grid = c->grid_q8 + n * period;
  int64_t adj = 0;
  if (grid > t) {
    adj = -(int64_t)(grid - t);
    grid = t;
  } else if (grid + w + slack < t) {
    adj = (int64_t)(t - w - slack - grid);
    grid = t - w - slack;
  }
  c->grid_q8 = grid;

  if (c->pending) {
    // Das wartende Sample liegt genau eine Rasterstelle vor diesem, alles davor fehlt
    c->pending = false;
    lost[0] = (uint32_t)(n - 2);
    lost[1] = 0;
    return 2;
  }
  if (n == 1 && !forced) track_period(c, adj);   // nur aus normalen Schritten
  lost[0] = (uint32_t)(n - 1);
  return 1;
}
