// VBT Tracker: Paketbau nach docs/02_software/ble-protokoll.md v0.2
//
// Reines C++ ohne Arduino. Laeuft auf dem Board und auf dem Rechner, dort gegen
// die Testvektoren aus protocol/testvectors (siehe tests/).
// Alle Mehrbyte-Werte Little Endian. Reservierte Felder sind 0.

#ifndef VBT_PACKET_H
#define VBT_PACKET_H

#include <stddef.h>
#include <stdint.h>

#define VBT_PROTO_MAJOR 0
#define VBT_PROTO_MINOR 2

// GATT (Kap. 2): 12f8xxxx-742b-44aa-a26b-55083f6dbac5, xxxx ist die Nummer.
// Als 16 Byte mit dem niederwertigsten zuerst, so erwartet sie der Bluefruit-Stack.
#define VBT_UUID_SERVICE 0x0001
#define VBT_UUID_INFO 0x0002
#define VBT_UUID_CONTROL 0x0003
#define VBT_UUID_STATUS 0x0004
#define VBT_UUID_RAW 0x0005
#define VBT_UUID128_LE(n)                                                       \
  {                                                                             \
    0xc5, 0xba, 0x6d, 0x3f, 0x08, 0x55, 0x6b, 0xa2, 0xaa, 0x44, 0x2b, 0x74,     \
        (uint8_t)((n)&0xff), (uint8_t)((n) >> 8), 0xf8, 0x12                    \
  }

#define VBT_INFO_LEN 30
#define VBT_STATUS_LEN 16
#define VBT_RAW_HEADER_LEN 16
#define VBT_RAW_SAMPLE_LEN 12
#define VBT_ATT_OVERHEAD 3      // Opcode und Handle einer Notification
#define VBT_MTU_DEFAULT 23
#define VBT_MTU_MAX 247         // Protokoll Kap. 3
#define VBT_NOTIFY_MAX (VBT_MTU_MAX - VBT_ATT_OVERHEAD)

// Info, Feld caps
#define VBT_CAP_RAW_STREAM 0x01u
#define VBT_CAP_REPLAY 0x02u

// Status, Feld state
#define VBT_STATE_IDLE 0
#define VBT_STATE_SET 1
#define VBT_STATE_PAUSE 2
#define VBT_STATE_ERROR 255

// Status, Feld flags
#define VBT_ST_STREAM 0x01
#define VBT_ST_REPLAY 0x02
#define VBT_ST_CHARGING 0x04
#define VBT_ST_USB 0x08
#define VBT_ST_SATURATED 0x10
#define VBT_ST_OVERWRITTEN 0x20
#define VBT_ST_TIME_SET 0x40

#define VBT_TEMP_NONE 127

// Control, Status der Antwort
#define VBT_RSP_OK 0
#define VBT_RSP_UNKNOWN_OPCODE 1
#define VBT_RSP_BAD_PARAM 2
#define VBT_RSP_NOT_ALLOWED 3
#define VBT_RSP_BUSY 4
#define VBT_RSP_NOT_SUPPORTED 5
#define VBT_RSP_MTU_TOO_SMALL 6
#define VBT_RSP_HW_ERROR 7

// Control, Opcodes
#define VBT_OP_PING 0x01
#define VBT_OP_SET_TIME 0x02
#define VBT_OP_START_SET 0x10
#define VBT_OP_STOP_SET 0x11
#define VBT_OP_END_SESSION 0x12
#define VBT_OP_SET_LOAD 0x13
#define VBT_OP_STREAM_START 0x20
#define VBT_OP_STREAM_STOP 0x21
#define VBT_OP_IMU_CONFIG 0x22
#define VBT_OP_CAL_WRITE 0x30
#define VBT_OP_CAL_READ 0x31
#define VBT_OP_IDENTIFY 0x40
#define VBT_OP_ENTER_DFU 0x50
#define VBT_OP_REBOOT 0x51
#define VBT_OP_REP_REPLAY 0x60
#define VBT_OP_EVENT_FIRST 0x80   // ab hier Ereignisse vom Sensor an die App (Kap. 4.3)

#define VBT_AB_INDEX_LIVE 0xFFFFFFFFu

// Raw
#define VBT_RAW_TYPE_IMU6 0x01
#define VBT_RAW_REPLAY 0x01
#define VBT_RAW_GAP 0x02
#define VBT_RAW_LAST 0x04
#define VBT_RAW_SAT 0x08
#define VBT_T_OFF_NONE 0xFF
// Anschlag: Betrag ab 32700 auf einer der sechs Achsen (Auftrag, Frage F9)
#define VBT_SAT_THRESHOLD 32700

struct vbt_info_t {
  uint8_t proto_major;
  uint8_t proto_minor;
  uint8_t fw_major;
  uint8_t fw_minor;
  uint8_t fw_patch;
  uint8_t hw_rev;
  uint16_t odr_hz;
  float acc_g_per_lsb;
  float gyro_dps_per_lsb;
  uint32_t caps;
  uint32_t device_id;
  uint16_t buf_samples;
  uint16_t att_mtu;
  uint16_t boot_count;
};

struct vbt_status_t {
  uint8_t state;
  uint8_t flags;
  uint16_t set_id;
  uint32_t idx_head;
  uint32_t idx_tail;
  uint16_t batt_mv;
  int8_t temp_c;
  uint8_t error;
};

// Eine Anfrage der App. payload zeigt in den uebergebenen Puffer.
struct vbt_request_t {
  uint8_t opcode;
  uint8_t seq;
  const uint8_t *payload;
  size_t payload_len;
  // Felder je nach Opcode, sonst 0
  uint32_t unix_s;          // SET_TIME
  uint16_t set_id;          // START_SET, REP_REPLAY
  uint16_t last_dag;        // START_SET, SET_LOAD
  uint8_t exercise_id;      // START_SET
  uint32_t ab_index;        // STREAM_START
  uint16_t odr_hz;          // IMU_CONFIG
  uint8_t acc_range_g;      // IMU_CONFIG
  uint16_t gyro_range_dps;  // IMU_CONFIG
};

#define VBT_REQ_OK 0
#define VBT_REQ_TOO_SHORT 1    // weniger als Opcode und seq, keine Antwort moeglich
#define VBT_REQ_BAD_PARAMS 2   // Nutzdaten zu kurz fuer diesen Opcode (Frage F4)

void vbt_put_u16(uint8_t *p, uint16_t v);
void vbt_put_u32(uint8_t *p, uint32_t v);
uint16_t vbt_get_u16(const uint8_t *p);
uint32_t vbt_get_u32(const uint8_t *p);

size_t vbt_build_info(const vbt_info_t *info, uint8_t out[VBT_INFO_LEN]);
size_t vbt_build_status(const vbt_status_t *st, uint8_t out[VBT_STATUS_LEN]);

// Antwort [opcode][seq][status][Nutzdaten]. Ergebnis 0, wenn sie nicht in cap passt.
size_t vbt_build_response(uint8_t opcode, uint8_t seq, uint8_t status, const uint8_t *payload,
                          size_t payload_len, uint8_t *out, size_t cap);

// Zerlegt eine Anfrage. Ueberzaehlige Bytes werden ignoriert (Protokoll Kap. 8).
int vbt_parse_request(const uint8_t *data, size_t len, vbt_request_t *req);

// Samples pro Raw-Paket: (MTU - 3 - 16) / 12, abgerundet. 0 unter MTU 31, hoechstens 19 (MTU 247).
uint8_t vbt_samples_per_packet(uint16_t att_mtu);

size_t vbt_raw_len(uint8_t n);
void vbt_put_raw_header(uint8_t *out, uint8_t flags, uint16_t set_id, uint32_t sample_index,
                        uint32_t t_us, uint8_t t_off, uint8_t n);
// Sample an Position pos (0 bis n-1), Reihenfolge ax, ay, az, gx, gy, gz
void vbt_put_raw_sample(uint8_t *out, uint8_t pos, const int16_t v[6]);

bool vbt_sample_saturated(const int16_t v[6]);

#endif
