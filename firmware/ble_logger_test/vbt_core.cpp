// VBT Tracker: Anwendungsschicht der Funk-Test-Firmware, siehe vbt_core.h

#include "vbt_core.h"

#include <string.h>

#define VBT_BUF_MASK (VBT_BUF_SAMPLES - 1u)

static uint16_t clamp_mtu(uint16_t mtu) {
  if (mtu < VBT_MTU_DEFAULT) return VBT_MTU_DEFAULT;
  if (mtu > VBT_MTU_MAX) return VBT_MTU_MAX;
  return mtu;
}

void VbtCore::begin(const VbtCoreConfig &cfg) {
  cfg_ = cfg;
  state_ = ST_IDLE;
  error_ = VBT_ERR_NONE;
  connected_ = false;
  mtu_ = VBT_MTU_DEFAULT;
  usb_present_ = false;
  time_set_ = false;
  unix_s_ = 0;
  unix_at_us_ = 0;
  set_id_ = 0;
  last_dag_ = 0;
  exercise_id_ = 0;
  saturated_ = false;
  imu_started_us_ = 0;
  seq0_pending_ = false;
  seq0_ = 0;
  pause_since_us_ = 0;
  head_next_ = 0;
  tail_ = 0;
  stream_active_ = false;
  cursor_ = 0;
  replay_end_ = 0;
  gap_pending_ = false;
  last_pending_ = false;
  pk_valid_ = false;
  pk_cursor_ = 0;
  pk_last_ = false;
  status_sig_sent_ = 0;
  status_ever_sent_ = false;
  status_sent_us_ = 0;
}

// ---------- Verbindung ----------

void VbtCore::on_connect(uint16_t att_mtu) {
  connected_ = true;
  mtu_ = clamp_mtu(att_mtu);
}

void VbtCore::on_mtu(uint16_t att_mtu) {
  mtu_ = clamp_mtu(att_mtu);
}

void VbtCore::on_disconnect() {
  // V4: Der Stream endet mit der Verbindung, die App sendet STREAM_START neu.
  // Der Satz laeuft weiter, die Samples bleiben im Ringpuffer (Kap. 5 und 6).
  connected_ = false;
  mtu_ = VBT_MTU_DEFAULT;
  stream_active_ = false;
  last_pending_ = false;
  pk_valid_ = false;
}

// ---------- Hardware ----------

void VbtCore::set_usb_present(bool present) {
  usb_present_ = present;
}

void VbtCore::set_error(uint8_t code) {
  error_ = code;
  state_ = ST_ERROR;
  pk_valid_ = false;
}

bool VbtCore::imu_wanted() const {
  // Kap. 5.1: Die IMU laeuft vom ersten START_SET bis zurueck nach IDLE durch.
  return state_ == ST_SETTLING || state_ == ST_SET || state_ == ST_PAUSE;
}

void VbtCore::on_imu_started(uint64_t t_us) {
  imu_started_us_ = t_us;
}

bool VbtCore::on_sample(uint32_t seq, uint64_t t_us, const int16_t v[6], uint32_t *index,
                        bool t_measured) {
  if (state_ == ST_SETTLING) {
    // Kap. 5.1: Samples der Einschwingzeit verwerfen, erst danach beginnt Index 0
    if (t_us - imu_started_us_ < cfg_.settle_us) return false;
    state_ = ST_SET;
    seq0_pending_ = true;
  }
  if (state_ != ST_SET) return false;   // PAUSE: IMU laeuft, neue Samples werden verworfen

  if (seq0_pending_) {                  // sample_index = seq - seq0
    seq0_ = seq;
    seq0_pending_ = false;
  }
  const uint32_t idx = seq - seq0_;
  if (idx < head_next_) return false;   // Zaehler der HAL lief rueckwaerts, darf nicht vorkommen
  store(idx, t_us, v, t_measured);
  if (index) *index = idx;
  return true;
}

void VbtCore::store(uint32_t index, uint64_t t_us, const int16_t v[6], bool t_measured) {
  // Verlorene Samples: Der Index springt, die Stellen dazwischen bleiben leer (Kap. 4.4)
  uint32_t missing = index - head_next_;
  if (missing > VBT_BUF_SAMPLES) missing = VBT_BUF_SAMPLES;
  for (uint32_t i = index - missing; i != index; i++) valid_[i & VBT_BUF_MASK] = 0;

  const uint32_t slot = index & VBT_BUF_MASK;
  memcpy(data_[slot], v, sizeof(data_[slot]));
  time_[slot] = (uint32_t)t_us;         // untere 32 Bit, wie im Paket
  valid_[slot] = t_measured ? 2 : 1;
  head_next_ = index + 1;
  if (head_next_ - tail_ > VBT_BUF_SAMPLES) tail_ = head_next_ - VBT_BUF_SAMPLES;
  if (vbt_sample_saturated(v)) saturated_ = true;
}

// ---------- Kommandos ----------

void VbtCore::begin_set(const vbt_request_t &rq) {
  set_id_ = rq.set_id;
  last_dag_ = rq.last_dag;
  exercise_id_ = rq.exercise_id;
  saturated_ = false;                   // V8
  // V1: Ein neuer Satz verwirft den Puffer des alten, der Index beginnt bei 0.
  head_next_ = 0;
  tail_ = 0;
  cursor_ = 0;
  replay_end_ = 0;
  gap_pending_ = false;
  last_pending_ = false;
  pk_valid_ = false;
}

void VbtCore::go_idle() {
  state_ = ST_IDLE;
  seq0_pending_ = false;
  head_next_ = 0;                       // Puffer freigeben
  tail_ = 0;
  cursor_ = 0;
  replay_end_ = 0;
  gap_pending_ = false;
  last_pending_ = false;
  pk_valid_ = false;
}

static bool not_supported(uint8_t opcode) {
  // W3, W4: Opcodes aus der Tabelle des Protokolls, die diese Test-Firmware nicht umsetzt
  switch (opcode) {
    case VBT_OP_SET_LOAD:
    case VBT_OP_IMU_CONFIG:
    case VBT_OP_CAL_WRITE:
    case VBT_OP_CAL_READ:
    case VBT_OP_ENTER_DFU:
    case VBT_OP_REP_REPLAY:
      return true;
    default:
      return false;
  }
}

size_t VbtCore::on_request(uint64_t now_us, const uint8_t *data, size_t len, uint8_t *rsp,
                           size_t cap, uint8_t *actions) {
  *actions = 0;
  vbt_request_t rq;
  const int parsed = vbt_parse_request(data, len, &rq);
  if (parsed == VBT_REQ_TOO_SHORT) return 0;   // ohne seq laesst sich nicht antworten
  // F3: Ein Notify mit Opcode ab 0x80 ist ein Ereignis. Eine Antwort darauf saehe
  // fuer die App wie ein Ereignis aus, darum bleibt eine solche Anfrage ohne Antwort.
  if (rq.opcode >= VBT_OP_EVENT_FIRST) return 0;

  uint8_t status = VBT_RSP_OK;
  const uint8_t *payload = NULL;
  size_t payload_len = 0;

  if (not_supported(rq.opcode)) {
    status = VBT_RSP_NOT_SUPPORTED;
  } else if (parsed == VBT_REQ_BAD_PARAMS) {
    status = VBT_RSP_BAD_PARAM;                // F4
  } else {
    switch (rq.opcode) {
      case VBT_OP_PING:
        payload = rq.payload;
        payload_len = rq.payload_len;
        break;

      case VBT_OP_SET_TIME:
        unix_s_ = rq.unix_s;
        unix_at_us_ = now_us;
        time_set_ = true;
        break;

      case VBT_OP_START_SET:
        if (state_ == ST_ERROR) {
          status = VBT_RSP_HW_ERROR;
        } else if (state_ == ST_IDLE) {
          begin_set(rq);
          state_ = ST_SETTLING;                // V7: Status meldet IDLE, bis Index 0 laeuft
        } else if (state_ == ST_PAUSE && last_pending_) {
          // V19: Der Rest des gestoppten Satzes ist noch unterwegs. Ein neuer Satz wuerde
          // ihn verwerfen, ohne dass die App es merkt. Die App wiederholt START_SET.
          status = VBT_RSP_BUSY;
        } else if (state_ == ST_PAUSE) {
          begin_set(rq);
          state_ = ST_SET;                     // Kap. 5.1: aus PAUSE ohne Wartezeit
          seq0_pending_ = true;
        } else {
          status = VBT_RSP_NOT_ALLOWED;
        }
        break;

      case VBT_OP_STOP_SET:
        if (state_ == ST_SET) {
          state_ = ST_PAUSE;
          pause_since_us_ = now_us;
          last_pending_ = stream_active_;
        } else if (state_ == ST_SETTLING) {
          go_idle();                           // V7: Start abgebrochen, bevor Index 0 lief
        } else {
          status = VBT_RSP_NOT_ALLOWED;
        }
        break;

      case VBT_OP_END_SESSION:
        if (state_ == ST_SET) {
          status = VBT_RSP_NOT_ALLOWED;        // V12: zuerst STOP_SET, Kap. 5 kennt nur PAUSE nach IDLE
        } else if (state_ != ST_ERROR) {
          go_idle();
        }
        break;

      case VBT_OP_STREAM_START:
        if (vbt_samples_per_packet(mtu_) == 0) {
          status = VBT_RSP_MTU_TOO_SMALL;      // Kap. 4.4
        } else {
          // V2: in jedem Zustand erlaubt, ein zweites STREAM_START setzt neu auf
          stream_active_ = true;
          gap_pending_ = false;
          pk_valid_ = false;
          replay_end_ = head_next_;            // V3: was jetzt im Puffer liegt, ist Nachlieferung
          if (rq.ab_index == VBT_AB_INDEX_LIVE || rq.ab_index > head_next_) {
            cursor_ = head_next_;              // nur live
          } else {
            cursor_ = rq.ab_index;
            if (cursor_ < tail_) {             // Kap. 6, Punkt 3
              cursor_ = tail_;
              gap_pending_ = true;
            }
          }
          // V13: Nennt die App im beendeten Satz einen Index, erfaehrt sie das Satzende
          // (noch einmal), auch wenn der Index hinter dem letzten Sample liegt. Nur "live"
          // bekommt nichts.
          last_pending_ = (state_ == ST_PAUSE) && rq.ab_index != VBT_AB_INDEX_LIVE;
        }
        break;

      case VBT_OP_STREAM_STOP:
        stream_active_ = false;
        last_pending_ = false;
        pk_valid_ = false;
        break;

      case VBT_OP_IDENTIFY:
        *actions |= VBT_ACT_IDENTIFY;
        break;

      case VBT_OP_REBOOT:
        *actions |= VBT_ACT_REBOOT;            // V5: zuerst antworten, dann neu starten
        break;

      default:
        status = VBT_RSP_UNKNOWN_OPCODE;       // W3: steht nicht in der Tabelle
        break;
    }
  }

  size_t n = vbt_build_response(rq.opcode, rq.seq, status, payload, payload_len, rsp, cap);
  if (n == 0 && payload_len > 0) {
    // F5: Das Echo von PING passt nicht in eine Notification
    n = vbt_build_response(rq.opcode, rq.seq, VBT_RSP_BAD_PARAM, NULL, 0, rsp, cap);
  }
  return n;
}

void VbtCore::tick(uint64_t now_us) {
  if (state_ == ST_PAUSE && now_us - pause_since_us_ >= cfg_.pause_timeout_us) go_idle();
}

// ---------- Raw-Pakete ----------

size_t VbtCore::raw_peek(uint8_t *out, size_t cap) {
  pk_valid_ = false;
  if (!stream_active_ || cap < VBT_RAW_HEADER_LEN) return 0;
  uint32_t per = vbt_samples_per_packet(mtu_);
  const uint32_t fit = (uint32_t)((cap - VBT_RAW_HEADER_LEN) / VBT_RAW_SAMPLE_LEN);
  if (per > fit) per = fit;
  if (per == 0) return 0;

  uint32_t c = cursor_;
  bool gap = gap_pending_;
  if (c < tail_) {                      // inzwischen ueberschrieben (Kap. 6, Punkt 3)
    c = tail_;
    gap = true;
  }
  while (c < head_next_ && !valid_[c & VBT_BUF_MASK]) {   // in der HAL verloren (Kap. 4.4)
    c++;
    gap = true;
  }

  const bool ended = (state_ == ST_PAUSE);    // Satz beendet, der Puffer steht
  const bool replay = c < replay_end_;
  // V3: Die Nachlieferung endet an ihrer Grenze, danach geht es live weiter
  uint32_t n = (replay ? replay_end_ : head_next_) - c;
  bool partial_ok = replay || ended;
  if (n > per) n = per;
  for (uint32_t k = 1; k < n; k++) {
    if (!valid_[(c + k) & VBT_BUF_MASK]) {    // vor einer Luecke endet das Paket
      n = k;
      partial_ok = true;
      break;
    }
  }

  if (n == 0) {
    if (!(ended && last_pending_)) return 0;
    // F8: Alle Samples sind schon gesendet. Leeres Paket mit LAST, es traegt keine Zeit (F7).
    const uint8_t flags = (uint8_t)(VBT_RAW_LAST | (gap ? VBT_RAW_GAP : 0));
    vbt_put_raw_header(out, flags, set_id_, c, 0, VBT_T_OFF_NONE, 0);
    pk_valid_ = true;
    pk_cursor_ = c;
    pk_last_ = true;
    return VBT_RAW_HEADER_LEN;
  }
  // Live wird ein Paket so weit gefuellt, wie die MTU erlaubt (Kap. 4.4)
  if (n < per && !partial_ok) return 0;

  const bool last = ended && (c + n == head_next_);
  uint8_t flags = 0;
  if (replay) flags |= VBT_RAW_REPLAY;
  if (gap) flags |= VBT_RAW_GAP;
  if (last) flags |= VBT_RAW_LAST;
  for (uint32_t k = 0; k < n; k++) {
    const int16_t *v = data_[(c + k) & VBT_BUF_MASK];
    vbt_put_raw_sample(out, (uint8_t)k, v);
    if (vbt_sample_saturated(v)) flags |= VBT_RAW_SAT;
  }
  // Kap. 4.4: Das Paket traegt die Zeit des letzten Samples, dessen Zeit gemessen ist
  // (Ende eines Blocks der HAL). V10: Beim Polling ist das jedes Sample, also das letzte.
  uint32_t t_us = 0;
  uint8_t t_off = VBT_T_OFF_NONE;
  for (uint32_t k = n; k-- > 0;) {
    if (valid_[(c + k) & VBT_BUF_MASK] == 2) {
      t_us = time_[(c + k) & VBT_BUF_MASK];
      t_off = (uint8_t)k;
      break;
    }
  }
  vbt_put_raw_header(out, flags, set_id_, c, t_us, t_off, (uint8_t)n);
  pk_valid_ = true;
  pk_cursor_ = c + n;
  pk_last_ = last;
  return vbt_raw_len((uint8_t)n);
}

void VbtCore::raw_commit() {
  if (!pk_valid_) return;
  cursor_ = pk_cursor_;
  gap_pending_ = false;
  if (pk_last_) last_pending_ = false;
  pk_valid_ = false;
}

// ---------- Info und Status ----------

uint8_t VbtCore::reported_state() const {
  switch (state_) {
    case ST_SET:
      return VBT_STATE_SET;
    case ST_PAUSE:
      return VBT_STATE_PAUSE;
    case ST_ERROR:
      return VBT_STATE_ERROR;
    default:
      return VBT_STATE_IDLE;            // V7: auch waehrend des Einschwingens
  }
}

uint8_t VbtCore::flags() const {
  uint8_t f = 0;
  if (stream_active_) f |= VBT_ST_STREAM;
  if (stream_active_ && cursor_ < replay_end_) f |= VBT_ST_REPLAY;
  if (usb_present_) f |= VBT_ST_USB;
  if (saturated_) f |= VBT_ST_SATURATED;
  if (tail_ > 0) f |= VBT_ST_OVERWRITTEN;      // F11
  if (time_set_) f |= VBT_ST_TIME_SET;
  return f;
}

size_t VbtCore::build_status(uint8_t out[VBT_STATUS_LEN]) const {
  vbt_status_t st;
  st.state = reported_state();
  st.flags = flags();
  st.set_id = set_id_;
  st.idx_head = head_next_ ? head_next_ - 1 : 0;   // F11: neuestes Sample, leerer Puffer 0
  st.idx_tail = tail_;
  st.batt_mv = 0;                       // V9: nicht gemessen, Akku ist Sache der HAL
  st.temp_c = VBT_TEMP_NONE;
  st.error = error_;
  return vbt_build_status(&st, out);
}

size_t VbtCore::build_info(uint8_t out[VBT_INFO_LEN]) const {
  vbt_info_t info;
  info.proto_major = VBT_PROTO_MAJOR;
  info.proto_minor = VBT_PROTO_MINOR;
  info.fw_major = cfg_.fw_major;
  info.fw_minor = cfg_.fw_minor;
  info.fw_patch = cfg_.fw_patch;
  info.hw_rev = cfg_.hw_rev;
  info.odr_hz = cfg_.odr_hz;
  info.acc_g_per_lsb = cfg_.acc_g_per_lsb;
  info.gyro_dps_per_lsb = cfg_.gyro_dps_per_lsb;
  info.caps = VBT_CAP_RAW_STREAM | VBT_CAP_REPLAY;   // nur was umgesetzt ist
  info.device_id = cfg_.device_id;
  info.buf_samples = (uint16_t)VBT_BUF_SAMPLES;
  info.att_mtu = mtu_;
  info.boot_count = cfg_.boot_count;
  return vbt_build_info(&info, out);
}

uint64_t VbtCore::signature() const {
  return (uint64_t)reported_state() | ((uint64_t)flags() << 8) | ((uint64_t)set_id_ << 16) |
         ((uint64_t)error_ << 32);
}

bool VbtCore::status_due(uint64_t now_us) const {
  if (!status_ever_sent_ || signature() != status_sig_sent_) return true;
  return state_ == ST_SET && now_us - status_sent_us_ >= VBT_STATUS_PERIOD_US;
}

void VbtCore::status_sent(uint64_t now_us) {
  status_ever_sent_ = true;
  status_sig_sent_ = signature();
  status_sent_us_ = now_us;
}
