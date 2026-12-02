// VBT Tracker: Funk-Test-Firmware fuer Seeed XIAO nRF52840 Sense
//
// KEIN Produktcode. Wegwerf-Sketch nach docs/02_software/auftrag-bauagent.md (AP2):
// prueft die Funkstrecke nach docs/02_software/ble-protokoll.md v0.2 und laesst
// eine Web-App gegen echte Hardware laufen. Die Hardware-Schicht (HAL) baut der
// Hardware-Agent, sie ersetzt spaeter hal_xiao_test.cpp.
//
// Aufbau
//   vbt_packet   Paketbau, reines C++, laeuft auch auf dem Rechner (tests/)
//   vbt_core     Zustaende, Kommandos, Ringpuffer, Raw-Pakete, reines C++
//   vbt_cadence  erkennt verlorene Samples beim Polling, reines C++
//   hal.h        Naht zur Hardware, hier umgesetzt in hal_xiao_test.cpp
//   diese Datei  Bluetooth (Bluefruit), USB-Ausgabe, LEDs
//
// Alles ausser den Bluetooth-Callbacks laeuft in loop(). Die Callbacks legen nur
// Bytes und Zahlen ab, jeweils in einem kurzen kritischen Abschnitt. Die Logik
// selbst braucht darum keine Sperren.
//
// Board-Paket: "Seeed nRF52 Boards" (nicht mbed), Board "Seeed XIAO nRF52840 Sense",
// FQBN Seeeduino:nrf52:xiaonRF52840Sense. Uebersetzt mit Version 1.1.13.
//
// USB (115200 Baud, Textformat des USB-Loggers, lesbar mit analysis/vbt/logio.py):
//   #H,...   Lebenszeichen alle 2 s, auch im Satz (der USB-Logger schwieg dort). So findet
//            usb_record.py das Board auch, wenn die App den Satz gestartet hat.
//   #I,...   Kopf, beim Start der IMU und nach dem Kommando S
//   #B,0,<sample_index>,<t_us>,1,0 und eine Zeile ax,ay,az,gx,gy,gz je Sample im Satz
//   #D,...   Diagnose (Verbindung, MTU, Anfang und Ende eines Satzes), #E,... Fehler
// Kommandos ueber USB, damit die vorhandenen Aufzeichnungsskripte laufen:
//   S416     startet einen lokalen Satz (set_id 0), wenn keiner laeuft. Laeuft einer,
//            kommt nur #I und die Aufnahme haengt sich an.
//   X        stoppt einen ueber USB gestarteten Satz (STOP_SET, der Sensor bleibt in
//            PAUSE). Einen Satz der App laesst X laufen. In beiden Faellen schweigen
//            die #B-Zeilen danach bis zum naechsten S oder Satzbeginn.

#include <Arduino.h>
#include <bluefruit.h>

#include "hal.h"
#include "vbt_core.h"
#include "vbt_packet.h"
#include "vbt_reqq.h"

#define FW_NAME "vbt-ble-test"
#define FW_MAJOR 0
#define FW_MINOR 1
#define FW_PATCH 0
#define HW_REV 0                        // H1 nennt 1 fuer den Prototyp. 0, bis die Achsen ausgemessen sind (Auftrag, W5)

#define ODR_HZ 416                      // Nennrate. Gemessen am Board: rund 428 Hz.
#define ACC_RANGE_G 16
#define GYRO_RANGE_DPS 2000
// Empfindlichkeit fuer diese Bereiche (schnittstellen.md H2). Ins Info-Paket geht der Wert
// aus hal_imu_get_scale, die Zeile #I muss dazu passen.
#define ACC_G_PER_LSB 0.000488f
#define GYRO_DPS_PER_LSB 0.070f
#define USB_INFO_LINE "#I,0,LSM6DS3TR-C onboard Chip-Achsen,416,0.000488,0.070000\n"
#define IMU_WHO_AM_I 0x6A

#define KV_BOOT_COUNT 0x0001            // Schluessel fuer hal_kv, Annahme: H5 legt keine fest
#define USB_SET_ID 0                    // set_id eines ueber USB gestarteten Satzes

// Verbindungsparameter, die der Sensor anfragt (Protokoll Kap. 3)
#define CONN_INTERVAL_MIN 12            // 15 ms in Schritten von 1,25 ms
#define CONN_INTERVAL_MAX 24            // 30 ms
#define CONN_SUP_TIMEOUT 600            // 6 s in Schritten von 10 ms
#define CONN_PARAM_DELAY_US 2000000ULL  // erst nach der Diensterkennung der App anfragen
#define MTU_ASK_DELAY_US 1000000ULL     // so lange darf die Gegenseite die MTU selbst aushandeln
#define NOTIFY_GRACE_US 20000ULL        // so lange wird eine abgelehnte Notification wiederholt
#define DLE_OCTETS_DEFAULT 27           // Paketlaenge der Funkschicht ohne Aushandeln

#define RAW_PACKETS_PER_PASS 4          // danach wieder die IMU abfragen
#define IDENTIFY_US 3000000ULL
#define REBOOT_DELAY_US 500000ULL       // V5: die Antwort geht vor dem Neustart hinaus
#define REBOOT_DISCONNECT_US 200000ULL  // danach die Verbindung sauber trennen, dann neu starten

static const uint8_t UUID_SERVICE[16] = VBT_UUID128_LE(VBT_UUID_SERVICE);
static const uint8_t UUID_INFO[16] = VBT_UUID128_LE(VBT_UUID_INFO);
static const uint8_t UUID_CONTROL[16] = VBT_UUID128_LE(VBT_UUID_CONTROL);
static const uint8_t UUID_STATUS[16] = VBT_UUID128_LE(VBT_UUID_STATUS);
static const uint8_t UUID_RAW[16] = VBT_UUID128_LE(VBT_UUID_RAW);

static BLEService svc(UUID_SERVICE);
static BLECharacteristic chr_info(UUID_INFO);
static BLECharacteristic chr_control(UUID_CONTROL);
static BLECharacteristic chr_status(UUID_STATUS);
static BLECharacteristic chr_raw(UUID_RAW);

static VbtCore core;                    // enthaelt den Ringpuffer, rund 68 kB

// ---------- Uebergabe aus den Bluetooth-Tasks an loop() ----------
// Die Callbacks laufen in Tasks mit hoeherer Prioritaet und unterbrechen loop() an
// jeder Stelle. Jeder Zugriff auf diese Variablen, der mehr als ein Wort liest oder
// schreibt, liegt darum in einem kritischen Abschnitt. Der haelt nur die anderen
// Tasks kurz an, nicht den Funk, und darin steht nie ein Aufruf des SoftDevice.
static vbt_reqq_t reqq;                 // Anfragen auf Control, mit der Nummer ihrer Verbindung
static volatile uint16_t cb_conn = BLE_CONN_HANDLE_INVALID;
static volatile uint32_t cb_conn_count = 0;
static volatile uint16_t cb_mtu = VBT_MTU_DEFAULT;
static volatile bool cb_dle = false;    // Paketlaenge der Funkschicht ist ausgehandelt
static volatile bool cb_mtu_pending = false;   // die eigene MTU-Anfrage ist noch nicht beantwortet

static void on_connect(uint16_t conn_hdl) {
  taskENTER_CRITICAL();
  cb_conn = conn_hdl;
  cb_conn_count++;
  taskEXIT_CRITICAL();
}

static void on_disconnect(uint16_t conn_hdl, uint8_t reason) {
  (void)conn_hdl;
  (void)reason;
  cb_conn = BLE_CONN_HANDLE_INVALID;
}

static void on_control_write(uint16_t conn_hdl, BLECharacteristic *chr, uint8_t *data, uint16_t len) {
  (void)conn_hdl;
  (void)chr;
  taskENTER_CRITICAL();
  vbt_reqq_push(&reqq, cb_conn_count, data, len);
  taskEXIT_CRITICAL();
}

// Jedes Ereignis des SoftDevice, in der Bluetooth-Task, nachdem Bluefruit es behandelt
// hat. Die MTU wird hier mitgeschrieben: Das Verbindungsobjekt von Bluefruit darf loop()
// nicht anfassen, die Bluetooth-Task loescht es beim Abbruch ohne Vorwarnung.
static void on_ble_event(ble_evt_t *evt) {
  uint16_t mtu = 0;
  switch (evt->header.evt_id) {
    case BLE_GAP_EVT_CONNECTED:
      cb_mtu = VBT_MTU_DEFAULT;
      cb_dle = false;
      cb_mtu_pending = false;
      break;
    case BLE_GAP_EVT_DISCONNECTED:
      cb_mtu_pending = false;
      break;
    case BLE_GATTS_EVT_EXCHANGE_MTU_REQUEST:    // die Gegenseite fragt, Bluefruit hat geantwortet
      // Bluefruit antwortet mit dem kleineren der beiden Werte. Hat der Sensor schon selbst
      // mit 247 gefragt, verlangt der SoftDevice hier genau 247 und lehnt alles andere ab.
      // Die Gegenseite bekaeme dann nie eine Antwort. Darum noch einmal mit 247 antworten:
      // Ist die Antwort von Bluefruit schon draussen, lehnt der SoftDevice diese hier ab,
      // und nichts geschieht. Die MTU ist in beiden Faellen der kleinere Wert.
      sd_ble_gatts_exchange_mtu_reply(evt->evt.gatts_evt.conn_handle, VBT_MTU_MAX);
      mtu = evt->evt.gatts_evt.params.exchange_mtu_request.client_rx_mtu;
      if (mtu < VBT_MTU_DEFAULT) mtu = VBT_MTU_DEFAULT;
      break;
    case BLE_GATTC_EVT_EXCHANGE_MTU_RSP:        // Antwort auf die eigene Anfrage
      cb_mtu_pending = false;
      // Bei einer Absage sind die Felder ungueltig, die MTU bleibt, wie sie ist
      if (evt->evt.gattc_evt.gatt_status == BLE_GATT_STATUS_SUCCESS) {
        mtu = evt->evt.gattc_evt.params.exchange_mtu_rsp.server_rx_mtu;
        if (mtu < VBT_MTU_DEFAULT) mtu = VBT_MTU_DEFAULT;
      }
      break;
    case BLE_GATTC_EVT_TIMEOUT:
      // Die Gegenseite hat 30 s nicht geantwortet. Danach nimmt der SoftDevice auf dieser
      // Verbindung nichts mehr an, auch keine Notification. Trennen, damit neu verbunden wird.
      cb_mtu_pending = false;
      sd_ble_gap_disconnect(evt->evt.gattc_evt.conn_handle, BLE_HCI_REMOTE_USER_TERMINATED_CONNECTION);
      break;
    case BLE_GAP_EVT_DATA_LENGTH_UPDATE:        // kommt auch nach einem Wechsel des PHY, dann mit 27
      if (evt->evt.gap_evt.params.data_length_update.effective_params.max_tx_octets > DLE_OCTETS_DEFAULT) {
        cb_dle = true;
      }
      break;
    default:
      break;
  }
  if (mtu) {
    if (mtu > VBT_MTU_MAX) mtu = VBT_MTU_MAX;   // mehr ist im SoftDevice nicht eingerichtet
    cb_mtu = mtu;
  }
}

// ---------- Zustand von loop() ----------
static uint16_t conn = BLE_CONN_HANDLE_INVALID;
static uint32_t conn_count_seen = 0;
static uint64_t conn_since_us = 0;
static bool conn_params_asked = false;
static bool mtu_asked = false;
static uint64_t rsp_invalid_since_us = 0;      // seit dann lehnt der SoftDevice die Antwort ab
static uint64_t status_invalid_since_us = 0;   // dasselbe fuer den Status

static vbt_reqq_item_t req_item;        // die Anfrage, die gerade bearbeitet wird
static uint8_t rsp[VBT_NOTIFY_MAX];     // Antwort, die noch nicht gesendet werden konnte
static size_t rsp_len = 0;
static uint8_t raw_pkt[VBT_NOTIFY_MAX];

static bool imu_on = false;
static uint8_t who = 0;
static uint32_t device_id = 0;          // Kennung des Chips, steht im Info-Paket und in #H
static uint8_t last_state = VBT_STATE_IDLE;
static uint64_t identify_until_us = 0;
static uint64_t reboot_at_us = 0;
static bool reboot_disconnected = false;

static bool usb_open = false;           // ein Programm am Rechner hat den Port geoeffnet
static bool usb_owns_set = false;       // der laufende Satz wurde ueber USB gestartet
static bool usb_mute = false;           // nach X: keine #B-Zeilen bis zum naechsten S oder Satzbeginn
static bool usb_info_pending = false;
static uint32_t usb_dropped = 0;        // Zeilen, die nicht in den USB-Puffer passten
static bool usb_set_open = false;       // #D,start ist geschrieben, #D,stop noch nicht
static uint32_t samples_in_set = 0;
static uint32_t set_lost0 = 0;          // Zaehlerstaende beim ersten Sample des Satzes
static uint32_t set_held0 = 0;
static uint32_t set_bus_errors0 = 0;
static uint32_t set_usb_dropped0 = 0;
static uint64_t t_last_hello = 0;
static uint64_t t_last_usb_check = 0;

static void led(uint8_t pin, bool on) {
  digitalWrite(pin, on ? LOW : HIGH);   // LEDs sind low-aktiv
}

// ---------- USB ----------
// Serial.write wartet ohne Ende, wenn der Rechner nicht liest. Darum wird nur
// geschrieben, was sofort in den Puffer passt. Der Rest wird gezaehlt.
static bool usb_write(const char *text, size_t len) {
  if (!usb_open) return false;
  if ((size_t)Serial.availableForWrite() < len) {
    usb_dropped++;
    return false;
  }
  Serial.write((const uint8_t *)text, len);
  return true;
}

static void usb_printf(const char *fmt, ...) __attribute__((format(printf, 1, 2)));
static void usb_printf(const char *fmt, ...) {
  char line[120];
  va_list ap;
  va_start(ap, fmt);
  const int len = vsnprintf(line, sizeof(line), fmt, ap);
  va_end(ap);
  if (len > 0) usb_write(line, (size_t)len < sizeof(line) ? (size_t)len : sizeof(line) - 1);
}

static const char *u64_text(uint64_t v, char buf[21]) {   // printf kann hier kein uint64_t
  uint8_t i = 20;
  buf[i] = 0;
  do {
    buf[--i] = (char)('0' + (v % 10));
    v /= 10;
  } while (v);
  return &buf[i];
}

static void usb_hello(void) {
  // device_id in derselben Schreibweise wie im Export der Web-App (#M,device_id,0x...)
  usb_printf("#H," FW_NAME ",%d.%d.%d,who_am_i=0x%02X,%s,device_id=0x%08lx\n", FW_MAJOR, FW_MINOR, FW_PATCH,
             who, who == IMU_WHO_AM_I ? "IMU ok (LSM6DS3TR-C)" : "IMU NICHT gefunden",
             (unsigned long)device_id);
}

// Ein Kommando der App ohne Funk ausfuehren. Ergebnis: Status der Antwort.
static uint8_t local_request(uint64_t now, const uint8_t *data, size_t len) {
  uint8_t out[8];
  uint8_t actions = 0;
  const size_t n = core.on_request(now, data, len, out, sizeof(out), &actions);
  return n >= 3 ? out[2] : 0xFF;
}

static void usb_command(uint64_t now, const char *cmd) {
  if (cmd[0] == 'S') {
    if (atoi(&cmd[1]) != ODR_HZ) {
      usb_printf("#E,odr_not_supported,%d\n", ODR_HZ);
      return;
    }
    usb_mute = false;
    const uint8_t state = core.reported_state();
    const bool running = state == VBT_STATE_SET || (state == VBT_STATE_IDLE && core.imu_wanted());
    if (!running) {
      // Kein Satz laeuft (IDLE oder PAUSE): einen eigenen starten. START_SET traegt
      // set_id, last_dag, exercise_id und ein reserviertes Byte.
      const uint8_t start[8] = {VBT_OP_START_SET, 0, USB_SET_ID & 0xFF, USB_SET_ID >> 8, 0, 0, 0, 0};
      const uint8_t status = local_request(now, start, sizeof(start));
      if (status == VBT_RSP_OK) usb_owns_set = true;
      else if (status == VBT_RSP_BUSY) usb_printf("#E,busy\n");   // V19: die App holt noch den alten Satz
      else usb_printf("#E,imu_start\n");
    }
    usb_info_pending = true;
  } else if (cmd[0] == 'X') {
    if (usb_owns_set) {
      // Nur STOP_SET: Der Sensor bleibt in PAUSE, damit eine verbundene App den Rest
      // des Satzes samt LAST noch bekommt.
      const uint8_t stop[2] = {VBT_OP_STOP_SET, 0};
      local_request(now, stop, sizeof(stop));
      usb_owns_set = false;
    }
    usb_mute = true;                    // Ruhe auf der Leitung, daran erkennt usb_record.py das Ende
  }
}

static void handle_usb(uint64_t now) {
  static char cmd[8];
  static uint8_t n = 0;
  usb_open = (bool)Serial;
  if (!usb_open) return;
  while (Serial.available()) {
    const char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      cmd[n] = 0;
      if (n > 0) usb_command(now, cmd);
      n = 0;
    } else if (n < sizeof(cmd) - 1) {
      cmd[n++] = c;
    }
  }
  if (usb_info_pending && usb_write(USB_INFO_LINE, sizeof(USB_INFO_LINE) - 1)) usb_info_pending = false;
  if (now - t_last_hello > 2000000ULL) {
    t_last_hello = now;
    usb_hello();
  }
}

// Schlusszeile eines Satzes. Alle Zahlen gelten fuer diesen Satz. held: Samples, die nach
// einer Pause der Schleife gelesen wurden. Ist das ein grosser Teil, laeuft loop() zu
// langsam fuer die Zaehlung.
static void usb_set_end(void) {
  if (!usb_set_open) return;            // der Satz hatte noch kein Sample
  usb_set_open = false;
  usb_printf("#D,stop,samples=%lu,lost=%lu,held=%lu,i2c_errors=%lu,usb_dropped=%lu\n",
             (unsigned long)samples_in_set, (unsigned long)(hal_imu_dropped() - set_lost0),
             (unsigned long)(hal_imu_held() - set_held0),
             (unsigned long)(hal_imu_bus_errors() - set_bus_errors0),
             (unsigned long)(usb_dropped - set_usb_dropped0));
}

// ---------- IMU ----------
// Block-Callback der HAL (schnittstellen.md H4). Den Sprung von seq nach einem Verlust
// wertet vbt_core aus, den Anschlag prueft es selbst: Die Bits in block->flags braucht es nicht.
static void on_imu_block(const hal_imu_block_t *block) {
  // Mehr als HAL_IMU_BLOCK_MAX Samples hat ein Block nicht. Meldet eine HAL mehr, wird
  // nicht ueber das Feld hinaus gelesen.
  const uint8_t count = block->count <= HAL_IMU_BLOCK_MAX ? block->count : HAL_IMU_BLOCK_MAX;
  const uint32_t seq_first = block->seq;
  const uint64_t t_us_last = block->t_us;
  for (uint8_t i = 0; i < count; i++) {
    const int16_t v[6] = {block->s[i].ax, block->s[i].ay, block->s[i].az,
                          block->s[i].gx, block->s[i].gy, block->s[i].gz};
    // Nur das letzte Sample eines Blocks hat eine gemessene Zeit. Die davor bekommen fuer
    // die USB-Ausgabe eine gerechnete im Nennabstand, in ein Raw-Paket kommt sie nicht.
    const bool measured = (i == count - 1);
    const uint64_t t = t_us_last - (uint64_t)(count - 1 - i) * (1000000u / ODR_HZ);
    uint32_t index = 0;
    if (!core.on_sample(seq_first + i, t, v, &index, measured)) continue;
    if (index == 0) {                   // ein neuer Satz beginnt: Zaehler des Satzes auf null
      usb_set_end();                    // STOP_SET und START_SET im selben Durchlauf von loop()
      usb_set_open = true;
      samples_in_set = 0;
      set_lost0 = hal_imu_dropped();
      set_held0 = hal_imu_held();
      set_bus_errors0 = hal_imu_bus_errors();
      set_usb_dropped0 = usb_dropped;
      usb_mute = false;
      usb_printf("#D,start,set_id=%u\n", core.set_id());
    }
    samples_in_set++;
    if (usb_open && !usb_mute) {
      char line[96];
      char ts[21];
      const int len = snprintf(line, sizeof(line), "#B,0,%lu,%s,1,0\n%d,%d,%d,%d,%d,%d\n",
                               (unsigned long)index, u64_text(t, ts), v[0], v[1], v[2], v[3], v[4], v[5]);
      usb_write(line, (size_t)len);
    }
  }
}

static void manage_imu(void) {
  const bool want = core.imu_wanted();
  if (want && !imu_on) {
    if (hal_imu_start(ODR_HZ, ACC_RANGE_G, GYRO_RANGE_DPS, on_imu_block) == 0) {
      imu_on = true;
      core.on_imu_started(hal_time_us());
      usb_info_pending = true;
    } else {
      core.set_error(VBT_ERR_IMU_START);
      usb_printf("#E,imu_start\n");
    }
  } else if (!want && imu_on) {
    hal_imu_stop();
    imu_on = false;
  }
}

// ---------- Bluetooth ----------
// Notification ohne Warten. BLECharacteristic::notify blockiert bis zu 100 ms,
// wenn die Sendewarteschlange voll ist. In dieser Zeit gingen IMU-Samples verloren.
// Darum direkt ueber den SoftDevice-Aufruf: NRF_ERROR_RESOURCES heisst "voll,
// spaeter noch einmal", jeder andere Fehler "so nicht zustellbar".
static uint32_t notify_try(BLECharacteristic &chr, const uint8_t *data, size_t len) {
  if (conn == BLE_CONN_HANDLE_INVALID) return NRF_ERROR_INVALID_STATE;
  uint16_t n = (uint16_t)len;
  ble_gatts_hvx_params_t hvx;
  memset(&hvx, 0, sizeof(hvx));
  hvx.handle = chr.handles().value_handle;
  hvx.type = BLE_GATT_HVX_NOTIFICATION;
  hvx.p_len = &n;
  hvx.p_data = data;
  return sd_ble_gatts_hvx(conn, &hvx);
}

static void update_info(void) {
  uint8_t b[VBT_INFO_LEN];
  core.build_info(b);
  chr_info.write(b, VBT_INFO_LEN);
}

static void write_status_value(void) {  // Wert fuer Read
  uint8_t b[VBT_STATUS_LEN];
  core.build_status(b);
  chr_status.write(b, VBT_STATUS_LEN);
}

static void handle_connection(uint64_t now) {
  taskENTER_CRITICAL();
  const uint16_t h = cb_conn;
  const uint32_t count = cb_conn_count;
  taskEXIT_CRITICAL();
  if (conn != BLE_CONN_HANDLE_INVALID && (h != conn || count != conn_count_seen)) {
    conn = BLE_CONN_HANDLE_INVALID;
    core.on_disconnect();               // der Satz laeuft weiter, der Stream endet (V4)
    rsp_len = 0;                        // Anfragen der alten Verbindung verwirft handle_requests
    update_info();
    usb_printf("#D,disconnect\n");
  }
  // Ohne Verbindung sind alle bisherigen beendet, auch solche, die loop() nie gesehen hat.
  // Ihre Anfragen verwirft handle_requests.
  if (h == BLE_CONN_HANDLE_INVALID) conn_count_seen = count;
  if (conn == BLE_CONN_HANDLE_INVALID && h != BLE_CONN_HANDLE_INVALID) {
    conn = h;
    conn_count_seen = count;
    conn_since_us = now;
    conn_params_asked = false;
    mtu_asked = false;
    rsp_invalid_since_us = 0;
    status_invalid_since_us = 0;
    core.on_connect(VBT_MTU_DEFAULT);
    update_info();
    write_status_value();               // die App liest den Status gleich nach dem Verbinden
    usb_printf("#D,connect\n");
  }
  if (conn == BLE_CONN_HANDLE_INVALID) return;

  const uint16_t mtu = cb_mtu;          // aus on_ble_event
  if (mtu != core.att_mtu()) {
    core.on_mtu(mtu);
    update_info();
    usb_printf("#D,mtu,%u\n", mtu);
  }

  // Bluefruit antwortet nur auf Anfragen der Gegenseite. Handelt die nichts aus, bliebe die
  // MTU bei 23 und kein Sample passte in ein Paket. Darum fragt der Sensor nach einer
  // Wartezeit selbst, auch nach laengeren Paketen der Funkschicht.
  if (!mtu_asked && now - conn_since_us >= MTU_ASK_DELAY_US) {
    mtu_asked = true;
    if (core.att_mtu() == VBT_MTU_DEFAULT) {
      cb_mtu_pending = true;            // vor dem Aufruf, die Antwort kommt in einer anderen Task
      const uint32_t err = sd_ble_gattc_exchange_mtu_request(conn, VBT_MTU_MAX);
      if (err != NRF_SUCCESS) {
        cb_mtu_pending = false;
        usb_printf("#D,mtu_request,err=%lu\n", (unsigned long)err);
      }
    }
    if (!cb_dle) {
      const uint32_t err = sd_ble_gap_data_length_update(conn, NULL, NULL);
      if (err != NRF_SUCCESS) usb_printf("#D,data_length_update,err=%lu\n", (unsigned long)err);
    }
  }

  if (!conn_params_asked && now - conn_since_us >= CONN_PARAM_DELAY_US) {
    conn_params_asked = true;
    ble_gap_conn_params_t p;
    p.min_conn_interval = CONN_INTERVAL_MIN;
    p.max_conn_interval = CONN_INTERVAL_MAX;
    p.slave_latency = 0;
    p.conn_sup_timeout = CONN_SUP_TIMEOUT;
    const uint32_t err = sd_ble_gap_conn_param_update(conn, &p);
    if (err != NRF_SUCCESS) usb_printf("#D,conn_param_update,err=%lu\n", (unsigned long)err);
  }
}

// true: spaeter noch einmal versuchen. Die Sendewarteschlange ist voll, oder der SoftDevice
// lehnt ab. Das tut er, solange eine MTU-Aushandlung offen ist: die eigene bis zur Antwort
// der Gegenseite, die der Gegenseite fuer rund 1 ms, bis Bluefruit geantwortet hat. Er tut
// es auch, wenn die Gegenseite die Notification nicht eingeschaltet hat. Das laesst sich am
// Fehler nicht unterscheiden, darum wird nur kurz wiederholt. since: Beginn der Frist fuer
// diese eine Nachricht, je Characteristic eine eigene, damit jede ihre volle Frist bekommt.
static bool notify_later(uint32_t err, uint64_t now, uint64_t *since) {
  if (conn != BLE_CONN_HANDLE_INVALID && err == NRF_ERROR_INVALID_STATE) {
    if (cb_mtu_pending) return true;
    if (*since == 0) *since = now;
    if (now - *since < NOTIFY_GRACE_US) return true;
  }
  *since = 0;                           // gesendet, verworfen oder Warteschlange voll: Frist beginnt neu
  return conn != BLE_CONN_HANDLE_INVALID && err == NRF_ERROR_RESOURCES;
}

static void send_response(uint64_t now) {
  if (rsp_len == 0) return;
  if (!notify_later(notify_try(chr_control, rsp, rsp_len), now, &rsp_invalid_since_us)) rsp_len = 0;
}

static void handle_requests(uint64_t now) {
  if (conn == BLE_CONN_HANDLE_INVALID) {
    taskENTER_CRITICAL();
    vbt_reqq_drop_through(&reqq, conn_count_seen);   // Anfragen beendeter Verbindungen
    taskEXIT_CRITICAL();
    return;
  }
  send_response(now);
  while (rsp_len == 0) {
    taskENTER_CRITICAL();
    const bool got = vbt_reqq_pop(&reqq, conn_count_seen, &req_item);
    taskEXIT_CRITICAL();
    if (!got) break;
    const size_t cap = (size_t)(core.att_mtu() - VBT_ATT_OVERHEAD);
    if (req_item.busy) {                // V18: die Warteschlange war voll
      if (req_item.data[0] < VBT_OP_EVENT_FIRST) {   // F3
        rsp_len = vbt_build_response(req_item.data[0], req_item.data[1], VBT_RSP_BUSY, NULL, 0, rsp, cap);
      }
    } else {
      uint8_t actions = 0;
      rsp_len = core.on_request(now, req_item.data, req_item.len, rsp, cap, &actions);
      if (actions & VBT_ACT_IDENTIFY) identify_until_us = now + IDENTIFY_US;
      if (actions & VBT_ACT_REBOOT) reboot_at_us = now + REBOOT_DELAY_US;
      // Steuert die App den Satz, gehoert er nicht mehr der USB-Aufnahme. Sonst koennte
      // ein spaeteres X ueber USB einen Satz der App beenden.
      const uint8_t op = req_item.data[0];
      if (rsp_len >= 3 && rsp[2] == VBT_RSP_OK &&
          (op == VBT_OP_START_SET || op == VBT_OP_STOP_SET || op == VBT_OP_END_SESSION)) {
        usb_owns_set = false;
      }
    }
    send_response(now);
  }
}

static void send_raw(void) {
  for (uint8_t k = 0; k < RAW_PACKETS_PER_PASS; k++) {
    const size_t n = core.raw_peek(raw_pkt, (size_t)(core.att_mtu() - VBT_ATT_OVERHEAD));
    if (n == 0) return;
    if (notify_try(chr_raw, raw_pkt, n) != NRF_SUCCESS) return;   // bleibt im Puffer, naechster Durchlauf
    core.raw_commit();
    hal_imu_poll();
  }
}

static void send_status(uint64_t now) {
  if (!core.status_due(now)) return;
  uint8_t b[VBT_STATUS_LEN];
  core.build_status(b);
  chr_status.write(b, VBT_STATUS_LEN);  // fuer Read
  if (notify_later(notify_try(chr_status, b, VBT_STATUS_LEN), now, &status_invalid_since_us)) return;
  core.status_sent(now);
}

static void fatal(const char *what) {   // ohne Bluetooth hat die Firmware keinen Zweck
  for (;;) {
    led(LED_RED, true);
    delay(150);
    led(LED_RED, false);
    delay(150);
    if (Serial) {
      Serial.print("#E,");
      Serial.println(what);
    }
  }
}

// ---------- Arduino ----------
void setup() {
  // Regel des Hardware-Agenten: P0.14 (VBAT_ENABLE) als erste Aktion LOW, danach nie aendern.
  pinMode(VBAT_ENABLE, OUTPUT);
  digitalWrite(VBAT_ENABLE, LOW);

  pinMode(LED_RED, OUTPUT);
  pinMode(LED_GREEN, OUTPUT);
  pinMode(LED_BLUE, OUTPUT);
  led(LED_RED, false);
  led(LED_GREEN, false);
  led(LED_BLUE, false);

  Serial.begin(115200);
  const bool imu_found = (hal_init() == 0);   // -1: WHO_AM_I ist nicht 0x6A
  who = hal_imu_who_am_i();                   // derselbe Lesevorgang wie in hal_init

  // MTU bis 247 und eine laengere Sendewarteschlange. Muss vor begin() stehen,
  // sonst bleibt die MTU bei 23 und kein Raw-Paket passt (Protokoll Kap. 4.4).
  Bluefruit.configPrphBandwidth(BANDWIDTH_MAX);
  Bluefruit.autoConnLed(false);         // die LEDs des Boards sind low-aktiv, der Stack nimmt high-aktiv an
  if (!Bluefruit.begin(1, 0)) fatal("ble_begin");

  // Neustarts zaehlen (Protokoll Kap. 5.2). Der Flash ist erst nach Bluefruit.begin() bereit.
  uint16_t boots = 0;
  if (hal_kv_read(KV_BOOT_COUNT, &boots, sizeof(boots)) != 0) boots = 0;
  boots++;
  hal_kv_write(KV_BOOT_COUNT, &boots, sizeof(boots));

  VbtCoreConfig cfg;
  cfg.fw_major = FW_MAJOR;
  cfg.fw_minor = FW_MINOR;
  cfg.fw_patch = FW_PATCH;
  cfg.hw_rev = HW_REV;
  cfg.odr_hz = ODR_HZ;
  // Annahme: hal_imu_get_scale gilt schon vor hal_imu_start. Lehnt eine HAL das ab,
  // gelten die Werte aus H2 fuer die Bereiche, mit denen diese Firmware die IMU startet.
  if (hal_imu_get_scale(&cfg.acc_g_per_lsb, &cfg.gyro_dps_per_lsb) != 0) {
    cfg.acc_g_per_lsb = ACC_G_PER_LSB;
    cfg.gyro_dps_per_lsb = GYRO_DPS_PER_LSB;
  }
  device_id = (uint32_t)hal_device_id();   // Info-Paket und #H tragen die unteren 32 Bit
  cfg.device_id = device_id;
  cfg.boot_count = boots;
  cfg.settle_us = VBT_SETTLE_US;
  cfg.pause_timeout_us = VBT_PAUSE_TIMEOUT_US;
  core.begin(cfg);
  if (!imu_found) core.set_error(VBT_ERR_IMU_MISSING);

  char name[12];
  snprintf(name, sizeof(name), "VBT-%04X", (unsigned)(cfg.device_id & 0xFFFF));   // V11
  Bluefruit.setName(name);
  vbt_reqq_init(&reqq);
  Bluefruit.setEventCallback(on_ble_event);
  Bluefruit.Periph.setConnectCallback(on_connect);
  Bluefruit.Periph.setDisconnectCallback(on_disconnect);
  Bluefruit.Periph.setConnInterval(CONN_INTERVAL_MIN, CONN_INTERVAL_MAX);
  Bluefruit.Periph.setConnSupervisionTimeout(CONN_SUP_TIMEOUT);

  svc.begin();

  chr_info.setProperties(CHR_PROPS_READ);
  chr_info.setPermission(SECMODE_OPEN, SECMODE_NO_ACCESS);
  chr_info.setFixedLen(VBT_INFO_LEN);
  chr_info.begin();

  chr_control.setProperties(CHR_PROPS_WRITE | CHR_PROPS_NOTIFY);
  chr_control.setPermission(SECMODE_OPEN, SECMODE_OPEN);
  chr_control.setMaxLen(VBT_NOTIFY_MAX);
  chr_control.setWriteCallback(on_control_write);
  chr_control.begin();

  chr_status.setProperties(CHR_PROPS_READ | CHR_PROPS_NOTIFY);
  chr_status.setPermission(SECMODE_OPEN, SECMODE_NO_ACCESS);
  chr_status.setFixedLen(VBT_STATUS_LEN);
  chr_status.begin();

  chr_raw.setProperties(CHR_PROPS_NOTIFY);
  chr_raw.setPermission(SECMODE_OPEN, SECMODE_NO_ACCESS);
  chr_raw.setMaxLen(VBT_NOTIFY_MAX);
  chr_raw.begin();

  update_info();
  send_status(hal_time_us());

  // Kap. 3: Service-UUID im Advertising, Name im Scan Response, 30 s schnell, danach langsam
  Bluefruit.Advertising.addFlags(BLE_GAP_ADV_FLAGS_LE_ONLY_GENERAL_DISC_MODE);
  Bluefruit.Advertising.addService(svc);
  Bluefruit.ScanResponse.addName();
  Bluefruit.Advertising.restartOnDisconnect(true);
  Bluefruit.Advertising.setInterval(32, 510);   // 20 ms und 318,75 ms in Schritten von 0,625 ms
  Bluefruit.Advertising.setFastTimeout(30);
  Bluefruit.Advertising.start(0);               // ohne Ende
}

void loop() {
  // Der Start der IMU dauert 50 ms. Darum zuerst, vor allem, was den Stand der Verbindung
  // liest: Sonst wuerde danach mit einem Stand gesendet, der 50 ms alt ist.
  manage_imu();
  hal_imu_poll();
  const uint64_t now = hal_time_us();

  handle_connection(now);
  handle_requests(now);
  handle_usb(now);
  core.tick(now);
  hal_imu_poll();
  send_status(now);                     // vor den Rohdaten: die fuellen die Sendewarteschlange ganz
  send_raw();

  if (now - t_last_usb_check > 250000ULL) {
    t_last_usb_check = now;
    core.set_usb_present(hal_usb_present());
  }

  const uint8_t state = core.reported_state();
  if (state != last_state) {
    if (last_state == VBT_STATE_SET) usb_owns_set = false;
    last_state = state;
  }
  // Nicht nur beim Wechsel: Ein Satz kann in einem einzigen Durchlauf beginnen und enden,
  // dann sieht last_state ihn nie. usb_set_end schreibt die Zeile nur einmal.
  if (state != VBT_STATE_SET) usb_set_end();
  if (usb_owns_set && !core.imu_wanted()) usb_owns_set = false;

  // Gruen: Satz laeuft. Blau: verbunden, blinkt bei IDENTIFY. Rot: Fehler.
  led(LED_GREEN, state == VBT_STATE_SET);
  led(LED_RED, state == VBT_STATE_ERROR);
  if (now < identify_until_us) led(LED_BLUE, ((now / 100000ULL) & 1) != 0);
  else led(LED_BLUE, conn != BLE_CONN_HANDLE_INVALID);

  if (reboot_at_us && now >= reboot_at_us) {
    if (conn != BLE_CONN_HANDLE_INVALID && !reboot_disconnected) {
      // Zuerst trennen, sonst merkt die Gegenseite den Neustart erst nach 6 s
      sd_ble_gap_disconnect(conn, BLE_HCI_REMOTE_USER_TERMINATED_CONNECTION);
      reboot_disconnected = true;
      reboot_at_us = now + REBOOT_DISCONNECT_US;
    } else {
      NVIC_SystemReset();
    }
  }
}
