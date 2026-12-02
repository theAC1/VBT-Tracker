// VBT Tracker: Warteschlange fuer Anfragen auf Control, siehe vbt_reqq.h

#include "vbt_reqq.h"

#include <string.h>

void vbt_reqq_init(vbt_reqq_t *q) {
  q->first = 0;
  q->count = 0;
}

uint8_t vbt_reqq_push(vbt_reqq_t *q, uint32_t tag, const uint8_t *data, size_t len) {
  if (q->count >= VBT_REQQ_SLOTS) return VBT_REQQ_DROPPED;
  const bool busy = q->count >= VBT_REQQ_FULL;
  if (busy && len < 2) return VBT_REQQ_DROPPED;   // ohne seq laesst sich nicht antworten
  if (len > VBT_NOTIFY_MAX) len = VBT_NOTIFY_MAX;
  if (busy) len = 2;

  vbt_reqq_item_t *it = &q->item[(q->first + q->count) % VBT_REQQ_SLOTS];
  it->tag = tag;
  it->len = (uint16_t)len;
  it->busy = busy;
  if (len > 0) memcpy(it->data, data, len);
  q->count++;
  return busy ? VBT_REQQ_BUSY : VBT_REQQ_STORED;
}

static void drop_first(vbt_reqq_t *q) {
  q->first = (uint8_t)((q->first + 1) % VBT_REQQ_SLOTS);
  q->count--;
}

void vbt_reqq_drop_through(vbt_reqq_t *q, uint32_t tag) {
  while (q->count > 0 && q->item[q->first].tag <= tag) drop_first(q);
}

bool vbt_reqq_pop(vbt_reqq_t *q, uint32_t tag, vbt_reqq_item_t *out) {
  while (q->count > 0 && q->item[q->first].tag < tag) drop_first(q);
  if (q->count == 0) return false;
  const vbt_reqq_item_t *it = &q->item[q->first];
  if (it->tag != tag) return false;     // gehoert zu einer Verbindung, die loop() noch nicht kennt
  out->tag = it->tag;
  out->len = it->len;
  out->busy = it->busy;
  if (it->len > 0) memcpy(out->data, it->data, it->len);
  drop_first(q);
  return true;
}
