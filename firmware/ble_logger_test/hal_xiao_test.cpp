// VBT Tracker: Test-Umsetzung der HAL-Naht fuer das Seeed XIAO nRF52840 Sense
//
// KEIN Produktcode und NICHT die HAL des Hardware-Agenten. IMU-Start, Register
// und Zeitbasis sind aus firmware/usb_logger_test/usb_logger_test.ino uebernommen,
// das auf dem echten Board lief. Namen und Signaturen nach docs/shared/schnittstellen.md
// H4 und H5, siehe hal.h. Unterschiede zum USB-Logger:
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
#define WHO_AM_I_VALUE 0x6A

// Empfindlichkeit fuer +-16 g und +-2000 dps (schnittstellen.md H2)
#define ACC_G_PER_LSB    0.000488f
#define GYRO_DPS_PER_LSB 0.070f

// Das Statusregister zu lesen dauert rund 100 us. Dauert es klar laenger, wurde loop()
// dabei unterbrochen.
#define IDLE_STAMP_MAX_US 250u

static hal_imu_block_cb_t imu_cb = NULL;
static bool imu_running = false;
static uint32_t imu_seq = 0;
static uint32_t imu_dropped = 0;
static uint32_t imu_held = 0;
static uint32_t bus_errors = 0;
static uint64_t imu_t_idle = 0;          // letzte Abfrage, bei der die IMU nichts Neues hatte
static vbt_cadence_t cadence;
static hal_imu_sample_t held;            // nach einer Pause gelesen, wartet auf seine Einordnung
static uint64_t held_t = 0;
static bool have_held = false;
static hal_imu_block_t block;            // der eine Block, den der Callback sieht
static uint8_t who_am_i = 0;             // in hal_init gelesen

// ---------- Zeitbasis: RTC2 am 32,768-kHz-Quarz, Aufloesung 30,5 us ----------
// micros() hat in diesem Board-Paket nur rund 1 ms Aufloesung (FreeRTOS-Tick).
// RTC0 gehoert dem SoftDevice, RTC1 dem FreeRTOS, RTC2 ist frei.
static uint32_t rtc_last = 0;
static uint64_t rtc_high = 0;

uint64_t hal_time_us(void) {            // nur aus dem Task von setup() und loop() rufen, oefter als alle 512 s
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

// Reihenfolge nach docs/01_hardware/firmware-hal.md Kap. 1, Schritte 1 bis 4. Schritt 5
// (IMU einstellen) geschieht in hal_imu_start, Schritt 6 (Taster) gibt es hier nicht.
int hal_init(void) {
  // P0.14 (VBAT_ENABLE) LOW. Der Sketch setzt den Pin schon als erste Anweisung in
  // setup(), hier noch einmal, damit hal_init fuer sich allein der Tabelle folgt.
  pinMode(VBAT_ENABLE, OUTPUT);
  digitalWrite(VBAT_ENABLE, LOW);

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
  who_am_i = 0;
  rd(REG_WHO_AM_I, &who_am_i, 1);

  NRF_RTC2->TASKS_STOP = 1;
  NRF_RTC2->PRESCALER = 0;
  NRF_RTC2->TASKS_CLEAR = 1;
  NRF_RTC2->TASKS_START = 1;

  return who_am_i == WHO_AM_I_VALUE ? 0 : -1;
}

uint64_t hal_device_id(void) {
  return ((uint64_t)NRF_FICR->DEVICEID[1] << 32) | NRF_FICR->DEVICEID[0];
}

// ---------- IMU ----------
// Der Wert aus hal_init, nicht neu gelesen: So stuetzen sich die Zeile #H und der
// Fehlerstand auf denselben Lesevorgang.
uint8_t hal_imu_who_am_i(void) {
  return who_am_i;
}

int hal_imu_start(uint16_t odr_hz, uint8_t acc_range_g, uint16_t gyro_range_dps,
                  hal_imu_block_cb_t cb) {
  uint8_t o;
  if (odr_hz == 416) o = ODR_416;
  else if (odr_hz == 208) o = ODR_208;
  else return -1;
  if (acc_range_g != 16 || gyro_range_dps != 2000) return -1;   // andere Bereiche kann die Test-HAL nicht

  if (!wr(REG_CTRL3_C, CTRL3_RESET)) return -2;
  delay(50);
  if (!wr(REG_CTRL3_C, CTRL3_BDU_INC)) return -2;
  if (!wr(REG_CTRL1_XL, o | FS_XL_16G)) return -2;
  if (!wr(REG_CTRL2_G, o | FS_G_2000DPS)) return -2;

  imu_cb = cb;
  imu_seq = 0;
  imu_dropped = 0;
  imu_held = 0;
  imu_t_idle = hal_time_us();
  have_held = false;
  vbt_cadence_reset(&cadence, odr_hz);
  imu_running = true;
  return 0;
}

int hal_imu_stop(void) {
  imu_running = false;
  have_held = false;                     // ein zurueckgehaltenes Sample verfaellt
  const bool ok_xl = wr(REG_CTRL1_XL, 0x00);
  const bool ok_g = wr(REG_CTRL2_G, 0x00);
  return (ok_xl && ok_g) ? 0 : -2;
}

int hal_imu_get_scale(float *acc_g_per_lsb, float *gyro_dps_per_lsb) {
  if (!acc_g_per_lsb || !gyro_dps_per_lsb) return -1;
  *acc_g_per_lsb = ACC_G_PER_LSB;        // die Test-HAL kennt nur +-16 g und +-2000 dps
  *gyro_dps_per_lsb = GYRO_DPS_PER_LSB;
  return 0;
}

static void deliver(const hal_imu_sample_t *s, uint64_t t, uint32_t lost) {
  // Der Zaehler springt um die verlorenen Samples, damit die Luecke gemeldet wird (H4, Protokoll Kap. 4.4)
  imu_dropped += lost;
  imu_seq += lost;
  block.seq = imu_seq;
  block.t_us = t;
  block.count = 1;
  block.flags = lost ? HAL_IMU_FLAG_LOST : 0;
  block.s[0] = *s;
  if (imu_cb) imu_cb(&block);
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

uint32_t hal_imu_dropped(void) {
  return imu_dropped;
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
// Eine Datei je Schluessel. Die Bytes liegen so im Flash, wie sie uebergeben werden.
static void kv_path(uint16_t key, char *path, size_t cap) {
  snprintf(path, cap, "/vbt_%04x", (unsigned)key);
}

int hal_kv_read(uint16_t key, void *buf, uint16_t len) {
  char path[16];
  kv_path(key, path, sizeof(path));
  if (!buf || !InternalFS.begin()) return -1;
  File f(InternalFS);
  if (!f.open(path, FILE_O_READ)) return -1;
  const bool same_len = (f.size() == len);
  const int n = same_len ? f.read((uint8_t *)buf, len) : -1;
  f.close();
  return n == (int)len ? 0 : -1;
}

int hal_kv_write(uint16_t key, const void *buf, uint16_t len) {
  char path[16];
  kv_path(key, path, sizeof(path));
  if (!buf || !InternalFS.begin()) return -1;
  InternalFS.remove(path);               // FILE_O_WRITE haengt an, darum zuerst loeschen
  File f(InternalFS);
  if (!f.open(path, FILE_O_WRITE)) return -1;
  const size_t n = f.write((const uint8_t *)buf, len);
  // Erst close() schreibt wirklich ins Flash, und close() meldet keinen Fehler. Ein Fehler
  // dort bleibt also unbemerkt: Der naechste hal_kv_read liefert dann -1.
  f.close();
  return n == len ? 0 : -1;
}
