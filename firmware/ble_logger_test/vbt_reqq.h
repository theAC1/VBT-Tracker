// VBT Tracker: Warteschlange fuer Anfragen auf Control
//
// Bluetooth liefert Anfragen in einer eigenen Task, beantwortet werden sie in
// loop(). Dazwischen liegt diese Warteschlange. Jeder Eintrag traegt die Nummer
// seiner Verbindung, damit nach einem Abbruch nur die Anfragen der alten
// Verbindung verworfen werden und keine der neuen.
//
// Warten schon VBT_REQQ_FULL Eintraege, wird von einer weiteren Anfrage nur
// Opcode und seq vermerkt. Sie wird mit Status 4 (beschaeftigt) beantwortet.
// Ist auch dafuer kein Platz mehr, bleibt die Anfrage ohne Antwort.
//
// Reines C++ ohne Arduino. Die Funktionen sperren nichts: Wer sie aus zwei
// Tasks ruft, schuetzt jeden Aufruf selbst (im Sketch mit taskENTER_CRITICAL).

#ifndef VBT_REQQ_H
#define VBT_REQQ_H

#include <stddef.h>
#include <stdint.h>

#include "vbt_packet.h"

#define VBT_REQQ_SLOTS 8u   // Plaetze insgesamt
#define VBT_REQQ_FULL 4u    // ab so vielen wartenden Eintraegen nur noch "beschaeftigt"

#define VBT_REQQ_STORED 0
#define VBT_REQQ_BUSY 1
#define VBT_REQQ_DROPPED 2

struct vbt_reqq_item_t {
  uint32_t tag;                   // Nummer der Verbindung
  uint16_t len;
  bool busy;                      // nur Opcode und seq, Antwort ist Status 4
  uint8_t data[VBT_NOTIFY_MAX];
};

struct vbt_reqq_t {
  uint8_t first;                  // aeltester Eintrag
  uint8_t count;
  vbt_reqq_item_t item[VBT_REQQ_SLOTS];
};

void vbt_reqq_init(vbt_reqq_t *q);

// Anfrage der Verbindung tag ablegen. Ergebnis: VBT_REQQ_STORED, _BUSY oder _DROPPED.
uint8_t vbt_reqq_push(vbt_reqq_t *q, uint32_t tag, const uint8_t *data, size_t len);

// Aelteste Anfrage der Verbindung tag holen. Eintraege aelterer Verbindungen werden
// dabei verworfen, Eintraege neuerer bleiben liegen. Ergebnis false: nichts da.
bool vbt_reqq_pop(vbt_reqq_t *q, uint32_t tag, vbt_reqq_item_t *out);

// Alle Eintraege bis und mit Verbindung tag verwerfen (nach einem Abbruch).
void vbt_reqq_drop_through(vbt_reqq_t *q, uint32_t tag);

#endif
