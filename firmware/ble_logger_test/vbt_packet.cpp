// VBT Tracker: Paketbau, siehe vbt_packet.h

#include "vbt_packet.h"

#include <string.h>

void vbt_put_u16(uint8_t *p, uint16_t v) {
  p[0] = (uint8_t)(v & 0xFF);
  p[1] = (uint8_t)(v >> 8);
}

void vbt_put_u32(uint8_t *p, uint32_t v) {
  p[0] = (uint8_t)(v & 0xFF);
  p[1] = (uint8_t)((v >> 8) & 0xFF);
  p[2] = (uint8_t)((v >> 16) & 0xFF);
  p[3] = (uint8_t)(v >> 24);
}

uint16_t vbt_get_u16(const uint8_t *p) {
  return (uint16_t)(p[0] | ((uint16_t)p[1] << 8));
}

uint32_t vbt_get_u32(const uint8_t *p) {
  return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

// float32 nach IEEE 754. Gilt auf dem nRF52 und auf jedem ueblichen Rechner.
static void put_f32(uint8_t *p, float v) {
  uint32_t bits;
  memcpy(&bits, &v, sizeof(bits));
  vbt_put_u32(p, bits);
}

size_t vbt_build_info(const vbt_info_t *info, uint8_t out[VBT_INFO_LEN]) {
  out[0] = info->proto_major;
  out[1] = info->proto_minor;
  out[2] = info->fw_major;
  out[3] = info->fw_minor;
  out[4] = info->fw_patch;
  out[5] = info->hw_rev;
  vbt_put_u16(out + 6, info->odr_hz);
  put_f32(out + 8, info->acc_g_per_lsb);
  put_f32(out + 12, info->gyro_dps_per_lsb);
  vbt_put_u32(out + 16, info->caps);
  vbt_put_u32(out + 20, info->device_id);
  vbt_put_u16(out + 24, info->buf_samples);
  vbt_put_u16(out + 26, info->att_mtu);
  vbt_put_u16(out + 28, info->boot_count);
  return VBT_INFO_LEN;
}

size_t vbt_build_status(const vbt_status_t *st, uint8_t out[VBT_STATUS_LEN]) {
  out[0] = st->state;
  out[1] = st->flags;
  vbt_put_u16(out + 2, st->set_id);
  vbt_put_u32(out + 4, st->idx_head);
  vbt_put_u32(out + 8, st->idx_tail);
  vbt_put_u16(out + 12, st->batt_mv);
  out[14] = (uint8_t)st->temp_c;
  out[15] = st->error;
  return VBT_STATUS_LEN;
}

size_t vbt_build_response(uint8_t opcode, uint8_t seq, uint8_t status, const uint8_t *payload,
                          size_t payload_len, uint8_t *out, size_t cap) {
  if (cap < 3 + payload_len) return 0;
  out[0] = opcode;
  out[1] = seq;
  out[2] = status;
  if (payload_len > 0) memmove(out + 3, payload, payload_len);
  return 3 + payload_len;
}

int vbt_parse_request(const uint8_t *data, size_t len, vbt_request_t *req) {
  memset(req, 0, sizeof(*req));
  if (len < 2) return VBT_REQ_TOO_SHORT;
  req->opcode = data[0];
  req->seq = data[1];
  req->payload = data + 2;
  req->payload_len = len - 2;
  const uint8_t *p = req->payload;
  const size_t n = req->payload_len;

  switch (req->opcode) {
    case VBT_OP_SET_TIME:
      if (n < 4) return VBT_REQ_BAD_PARAMS;
      req->unix_s = vbt_get_u32(p);
      break;
    case VBT_OP_START_SET:         // u16 set_id, u16 last_dag, u8 exercise_id, u8 reserviert
      if (n < 6) return VBT_REQ_BAD_PARAMS;
      req->set_id = vbt_get_u16(p);
      req->last_dag = vbt_get_u16(p + 2);
      req->exercise_id = p[4];
      break;
    case VBT_OP_SET_LOAD:
      if (n < 2) return VBT_REQ_BAD_PARAMS;
      req->last_dag = vbt_get_u16(p);
      break;
    case VBT_OP_STREAM_START:
      if (n < 4) return VBT_REQ_BAD_PARAMS;
      req->ab_index = vbt_get_u32(p);
      break;
    case VBT_OP_IMU_CONFIG:        // u16 odr_hz, u8 acc_range_g, u8 reserviert, u16 gyro_range_dps
      if (n < 6) return VBT_REQ_BAD_PARAMS;
      req->odr_hz = vbt_get_u16(p);
      req->acc_range_g = p[2];
      req->gyro_range_dps = vbt_get_u16(p + 4);
      break;
    case VBT_OP_REP_REPLAY:
      if (n < 2) return VBT_REQ_BAD_PARAMS;
      req->set_id = vbt_get_u16(p);
      break;
    default:                       // ohne Nutzdaten, PING mit beliebigen, oder unbekannt
      break;
  }
  return VBT_REQ_OK;
}

uint8_t vbt_samples_per_packet(uint16_t att_mtu) {
  const uint16_t head = VBT_ATT_OVERHEAD + VBT_RAW_HEADER_LEN;
  if (att_mtu < head + VBT_RAW_SAMPLE_LEN) return 0;
  if (att_mtu > VBT_MTU_MAX) att_mtu = VBT_MTU_MAX;   // Kap. 3: der Sensor geht nicht ueber 247
  return (uint8_t)((att_mtu - head) / VBT_RAW_SAMPLE_LEN);
}

size_t vbt_raw_len(uint8_t n) {
  return VBT_RAW_HEADER_LEN + (size_t)n * VBT_RAW_SAMPLE_LEN;
}

void vbt_put_raw_header(uint8_t *out, uint8_t flags, uint16_t set_id, uint32_t sample_index,
                        uint32_t t_us, uint8_t t_off, uint8_t n) {
  out[0] = VBT_RAW_TYPE_IMU6;
  out[1] = flags;
  vbt_put_u16(out + 2, set_id);
  vbt_put_u32(out + 4, sample_index);
  vbt_put_u32(out + 8, t_us);
  out[12] = t_off;
  out[13] = n;
  out[14] = 0;
  out[15] = 0;
}

void vbt_put_raw_sample(uint8_t *out, uint8_t pos, const int16_t v[6]) {
  uint8_t *p = out + VBT_RAW_HEADER_LEN + (size_t)pos * VBT_RAW_SAMPLE_LEN;
  for (uint8_t i = 0; i < 6; i++) vbt_put_u16(p + 2 * i, (uint16_t)v[i]);
}

bool vbt_sample_saturated(const int16_t v[6]) {
  for (uint8_t i = 0; i < 6; i++) {
    const int32_t x = v[i];        // in 32 Bit, weil -32768 kein positives Gegenstueck hat
    if (x >= VBT_SAT_THRESHOLD || x <= -VBT_SAT_THRESHOLD) return true;
  }
  return false;
}
