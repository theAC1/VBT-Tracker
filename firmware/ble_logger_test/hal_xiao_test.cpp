// VBT Tracker: Test-Umsetzung der HAL-Naht fuer das Seeed XIAO nRF52840 Sense
//
// KEIN Produktcode und NICHT die HAL des Hardware-Agenten. IMU-Start, Register
// und Zeitbasis sind aus firmware/usb_logger_test/usb_logger_test.ino uebernommen,
// das auf dem echten Board lief. Unterschiede zum USB-Logger:
//   - hal_imu_start wartet die Einschwingzeit nicht ab, das tut die Anwendungsschicht
//   - verlorene Samples werden an der Zeit erkannt und im Zaehler mitgefuehrt
//
// Grenzen wie beim USB-Logger: Polling statt Sensor-FIFO, Zeitstempel beim
// Auslesen statt beim Messen, Chip-Achsen statt Gehaeuse-Achsen.

#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_LittleFS.h>
#include <InternalFileSystem.h>
#include <nrf_soc.h>

#include "hal.h"
#include "vbt_cadence.h"

using namespace Adafruit_LittleFS_Namespace;

#define IMU_ADDR       0x6A
#define REG_WHO_AM_I   0x0F
#define REG_CTRL1_XL   0x10
#define REG_CTRL2_G    0x11
#define REG_CTRL3_C    0x12
#define REG_STATUS     0x1E
#define REG_OUTX_L_G   0x22   // gx, gy, gz, ax, ay, az je 2 Byte

// Werte wie im USB-Logger (Datenblatt LSM6DS3TR-C, gegen die Seeed-Bibliothek geprueft)
#define FS_XL_16G      0x04
#define FS_G_2000DPS   0x0C
#define ODR_208        0x50
#define ODR_416        0x60
#define CTRL3_BDU_INC  0x44   // Block Data Update + automatisches Hochzaehlen
#define CTRL3_RESET    0x01

// Das Statusregister zu lesen dauert rund 100 us. Dauert es klar laenger, wurde loop()
// dabei unterbrochen.
#define IDLE_STAMP_MAX_US 250u

static hal_imu_block_cb_t imu_cb = NULL;
static bool imu_running = false;
static uint32_t imu_seq = 0;
static uint32_t imu_lost = 0;
static uint32_t imu_held = 0;
static uint32_t bus_errors = 0;
static uint64_t imu_t_idle = 0;          // letzte Abfrage, bei der die IMU nichts Neues hatte
static vbt_cadence_t cadence;
static hal_imu_sample_t held;            // nach einer Pause gelesen, wartet auf seine Einordnung
static uint64_t held_t = 0;
static bool have_held = false;

// ---------- Zeitbasis: RTC2 am 32,768-kHz-Quarz, Aufloesung 30,5 us ----------
// micros() hat in diesem Board-Paket nur rund 1 ms Aufloesung (FreeRTOS-Tick).
// RTC0 gehoert dem SoftDevice, RTC1 dem FreeRTOS, RTC2 ist frei.
static uint32_t rtc_last = 0;
static uint64_t rtc_high = 0;

uint64_t hal_time_us(void) {            // nur aus loop() rufen, oefter als alle 512 s
  uint32_t c = NRF_RTC2->COUNTER & 0x00FFFFFF;
  if (c < rtc_last) rtc_high += 0x01000000ULL;
  rtc_last = c;
  return ((rtc_high + c) * 15625ULL) >> 9;   // Ticks * 1e6 / 32768
}

// ---------- I2C am internen Bus Wire1 ----------
static bool rd(uint8_t reg, uint8_t *buf, uint8_t n) {
  Wire1.beginTransmission(IMU_ADDR);
  Wire1.write(reg);
  if (Wire1.endTransmission(false) != 0) return false;
  if (Wire1.requestFrom((uint8_t)IMU_ADDR, n) != n) return false;
  for (uint8_t i = 0; i < n; i++) buf[i] = Wire1.read();
  return true;
}

static bool wr(uint8_t reg, uint8_t val) {
  Wire1.beginTransmission(IMU_ADDR);
  Wire1.write(reg);
  Wire1.write(val);
  return Wire1.endTransmission() == 0;
}

// Reihenfolge nach dem Auftrag (Hardware-Agent): IMU-Speisung, Wire1 mit 400 kHz, RTC2.
// P0.14 setzt der Sketch davor als erste Anweisung in setup().
void hal_init(void) {
  // P1.08 speist die IMU. Hohe Treiberstaerke wie in der Seeed-Bibliothek.
  pinMode(PIN_LSM6DS3TR_C_POWER, OUTPUT);
  NRF_P1->PIN_CNF[8] = ((uint32_t)NRF_GPIO_PIN_DIR_OUTPUT << GPIO_PIN_CNF_DIR_Pos)
                     | ((uint32_t)NRF_GPIO_PIN_INPUT_DISCONNECT << GPIO_PIN_CNF_INPUT_Pos)
                     | ((uint32_t)NRF_GPIO_PIN_NOPULL << GPIO_PIN_CNF_PULL_Pos)
                     | ((uint32_t)NRF_GPIO_PIN_H0H1 << GPIO_PIN_CNF_DRIVE_Pos)
                     | ((uint32_t)NRF_GPIO_PIN_NOSENSE << GPIO_PIN_CNF_SENSE_Pos);
  digitalWrite(PIN_LSM6DS3TR_C_POWER, HIGH);
  delay(50);

  Wire1.begin();
  Wire1.setClock(400000);

  NRF_RTC2->TASKS_STOP = 1;
  NRF_RTC2->PRESCALER = 0;
  NRF_RTC2->TASKS_CLEAR = 1;
  NRF_RTC2->TASKS_START = 1;
}

uint32_t hal_device_id(void) {
  return NRF_FICR->DEVICEID[0];
}

// ---------- IMU ----------
uint8_t hal_imu_who_am_i(void) {
  uint8_t who = 0;
  rd(REG_WHO_AM_I, &who, 1);
  return who;
}

bool hal_imu_start(uint16_t odr_hz, hal_imu_block_cb_t cb) {
  uint8_t o;
  if (odr_hz == 416) o = ODR_416;
  else if (odr_hz == 208) o = ODR_208;
  else return false;

  if (!wr(REG_CTRL3_C, CTRL3_RESET)) return false;
  delay(50);
  if (!wr(REG_CTRL3_C, CTRL3_BDU_INC)) return false;
  if (!wr(REG_CTRL1_XL, o | FS_XL_16G)) return false;
  if (!wr(REG_CTRL2_G, o | FS_G_2000DPS)) return false;

  imu_cb = cb;
  imu_seq = 0;
  imu_lost = 0;
  imu_held = 0;
  imu_t_idle = hal_time_us();
  have_held = false;
  vbt_cadence_reset(&cadence, odr_hz);
  imu_running = true;
  return true;
}

void hal_imu_stop(void) {
  imu_running = false;
  have_held = false;                     // ein zurueckgehaltenes Sample verfaellt
  wr(REG_CTRL1_XL, 0x00);
  wr(REG_CTRL2_G, 0x00);
}

static void deliver(const hal_imu_sample_t *s, uint64_t t, uint32_t lost) {
  // Der Zaehler springt um die verlorenen Samples, damit die Luecke gemeldet wird (Protokoll Kap. 4.4)
  imu_lost += lost;
  imu_seq += lost;
  if (imu_cb) imu_cb(s, 1, imu_seq, t);
  imu_seq++;
}

void hal_imu_poll(void) {
  if (!imu_running) return;
  const uint64_t t0 = hal_time_us();
  uint8_t st;
  if (!rd(REG_STATUS, &st, 1)) { bus_errors++; return; }
  const uint64_t t = hal_time_us();
  if ((st & 0x03) != 0x03) {             // noch kein neues Sample von beiden Sensoren
    // Bis hierher war nichts Neues da. Wurde loop() nach dem Lesen unterbrochen, stimmt
    // das nur fuer die Zeit vor dem Lesen: sonst zaehlte die Erkennung erfundene Verluste.
    imu_t_idle = (t - t0 > IDLE_STAMP_MAX_US) ? t0 : t;
    return;
  }
  uint8_t b[12];
  if (!rd(REG_OUTX_L_G, b, 12)) { bus_errors++; return; }

  hal_imu_sample_t s;
  s.gx = (int16_t)(b[0] | (b[1] << 8));
  s.gy = (int16_t)(b[2] | (b[3] << 8));
  s.gz = (int16_t)(b[4] | (b[5] << 8));
  s.ax = (int16_t)(b[6] | (b[7] << 8));
  s.ay = (int16_t)(b[8] | (b[9] << 8));
  s.az = (int16_t)(b[10] | (b[11] << 8));

  // Kam die Abfrage zu spaet, hat die IMU Samples ueberschrieben. Wie viele, schaetzt
  // vbt_cadence aus der Zeit: Das Sample entstand zwischen der letzten Abfrage ohne Daten
  // und jetzt. Nach einer Pause haelt es das Sample zurueck, bis das naechste gelesen ist.
  uint32_t lost[2] = {0, 0};
  const uint8_t placed = vbt_cadence_step(&cadence, t, t - imu_t_idle, lost);
  imu_t_idle = t;
  uint8_t used = 0;
  if (have_held && placed > 0) {
    deliver(&held, held_t, lost[used++]);
    have_held = false;
  }
  if (used < placed) {
    deliver(&s, t, lost[used]);
  } else {
    held = s;
    held_t = t;
    have_held = true;
    imu_held++;
  }
}

uint32_t hal_imu_lost(void) {
  return imu_lost;
}

uint32_t hal_imu_held(void) {
  return imu_held;
}

uint32_t hal_imu_bus_errors(void) {
  return bus_errors;
}

// ---------- USB ----------
bool hal_usb_present(void) {
  // NRF_POWER gehoert dem SoftDevice, darum ueber dessen Aufruf
  uint32_t reg = 0;
  if (sd_power_usbregstatus_get(&reg) != NRF_SUCCESS) return false;
  return (reg & POWER_USBREGSTATUS_VBUSDETECT_Msk) != 0;
}

// ---------- kleiner Speicher im internen Flash ----------
static void kv_path(const char *key, char *path, size_t cap) {
  snprintf(path, cap, "/vbt_%s", key);
}

bool hal_kv_get_u16(const char *key, uint16_t *value) {
  char path[32];
  kv_path(key, path, sizeof(path));
  if (!InternalFS.begin()) return false;
  File f(InternalFS);
  if (!f.open(path, FILE_O_READ)) return false;
  uint8_t b[2];
  const int n = f.read(b, 2);
  f.close();
  if (n != 2) return false;
  *value = (uint16_t)(b[0] | (b[1] << 8));
  return true;
}

bool hal_kv_set_u16(const char *key, uint16_t value) {
  char path[32];
  kv_path(key, path, sizeof(path));
  if (!InternalFS.begin()) return false;
  InternalFS.remove(path);               // FILE_O_WRITE haengt an, darum zuerst loeschen
  File f(InternalFS);
  if (!f.open(path, FILE_O_WRITE)) return false;
  const uint8_t b[2] = {(uint8_t)(value & 0xFF), (uint8_t)(value >> 8)};
  const size_t n = f.write(b, 2);
  f.close();
  return n == 2;
}
