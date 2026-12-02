// VBT Tracker: USB-Test-Logger (Software-Agent)
//
// KEIN Produktcode und NICHT die Hardware-Schicht (HAL). Zweck: erste echte
// Rohdaten der eingebauten IMU ueber USB, bevor die HAL des Hardware-Agenten steht.
//
// Board:  Seeed XIAO nRF52840 Sense, Paket "Seeed nRF52 Boards" (non-mbed)
// Format: Logger-Textformat aus docs/shared/uebergaben.md (Eintrag 30.11.2026)
//   #I,<imu>,<name>,<odr_hz>,<acc_g_per_lsb>,<gyro_dps_per_lsb>
//   #B,<imu>,<seq>,<t_us>,<count>,<flags>     danach <count> Zeilen ax,ay,az,gx,gy,gz
//   #T,<imu>,<t_us>,<temp_raw>                Temperatur, 25 Grad + raw/256
//   #H / #D / #E                              Lebenszeichen, Diagnose, Fehler
// Kommandos ueber die serielle Schnittstelle:  S208 oder S416 = Start,  X = Stopp
//
// Einschraenkungen dieses Tests (die HAL loest sie spaeter):
//   - Abfrage per Polling statt Sensor-FIFO. Blockiert USB, koennen Samples fehlen.
//     Erkennbar an Luecken in t_us.
//   - Achsen sind Chip-Achsen, nicht Gehaeuse-Achsen.

#include <Arduino.h>
#include <Wire.h>

#define FW_NAME        "vbt-usb-test"
#define FW_VERSION     1

#define IMU_ADDR       0x6A
#define REG_WHO_AM_I   0x0F
#define REG_CTRL1_XL   0x10
#define REG_CTRL2_G    0x11
#define REG_CTRL3_C    0x12
#define REG_STATUS     0x1E
#define REG_OUT_TEMP_L 0x20
#define REG_OUTX_L_G   0x22   // gx, gy, gz, ax, ay, az je 2 Byte

// Werte nach Datenblatt LSM6DS3TR-C, gegen die Seeed-Bibliothek geprueft
#define FS_XL_16G      0x04
#define FS_G_2000DPS   0x0C
#define ODR_208        0x50
#define ODR_416        0x60
#define CTRL3_BDU_INC  0x44   // Block Data Update + automatisches Hochzaehlen
#define CTRL3_RESET    0x01

static const float ACC_G_PER_LSB    = 0.000488f;  // +-16 g
static const float GYRO_DPS_PER_LSB = 0.070f;     // +-2000 dps

static bool     streaming = false;
static uint16_t odr_hz = 416;
static uint32_t seq = 0;
static uint32_t i2c_errors = 0;
static uint8_t  who = 0;
static uint64_t t_last_temp = 0;
static uint64_t t_last_hello = 0;

// ---------- Zeitbasis: RTC2 am 32,768-kHz-Quarz, Aufloesung 30,5 us ----------
// micros() hat in diesem Board-Paket nur rund 1 ms Aufloesung (FreeRTOS-Tick).
static uint32_t rtc_last = 0;
static uint64_t rtc_high = 0;

static void time_init() {
  NRF_RTC2->TASKS_STOP = 1;
  NRF_RTC2->PRESCALER = 0;
  NRF_RTC2->TASKS_CLEAR = 1;
  NRF_RTC2->TASKS_START = 1;
}

static uint64_t time_us() {              // muss oefter als alle 512 s aufgerufen werden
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

static void imu_power_on() {
  // P1.08 speist die IMU. Hohe Treiberstaerke wie in der Seeed-Bibliothek.
  pinMode(PIN_LSM6DS3TR_C_POWER, OUTPUT);
  NRF_P1->PIN_CNF[8] = ((uint32_t)NRF_GPIO_PIN_DIR_OUTPUT << GPIO_PIN_CNF_DIR_Pos)
                     | ((uint32_t)NRF_GPIO_PIN_INPUT_DISCONNECT << GPIO_PIN_CNF_INPUT_Pos)
                     | ((uint32_t)NRF_GPIO_PIN_NOPULL << GPIO_PIN_CNF_PULL_Pos)
                     | ((uint32_t)NRF_GPIO_PIN_H0H1 << GPIO_PIN_CNF_DRIVE_Pos)
                     | ((uint32_t)NRF_GPIO_PIN_NOSENSE << GPIO_PIN_CNF_SENSE_Pos);
  digitalWrite(PIN_LSM6DS3TR_C_POWER, HIGH);
  delay(50);
}

static bool imu_start(uint16_t odr) {
  uint8_t o = (odr == 208) ? ODR_208 : ODR_416;
  if (!wr(REG_CTRL3_C, CTRL3_RESET)) return false;
  delay(50);
  if (!wr(REG_CTRL3_C, CTRL3_BDU_INC)) return false;
  if (!wr(REG_CTRL1_XL, o | FS_XL_16G)) return false;
  if (!wr(REG_CTRL2_G, o | FS_G_2000DPS)) return false;
  delay(200);                            // Einschwingen, Wert noch nicht belegt
  return true;
}

static void imu_stop() {
  wr(REG_CTRL1_XL, 0x00);
  wr(REG_CTRL2_G, 0x00);
}

static void led(uint8_t pin, bool on) { digitalWrite(pin, on ? LOW : HIGH); }  // LEDs sind low-aktiv

static void print_u64(uint64_t v) {      // Serial.print kann kein uint64_t
  char b[21];
  uint8_t i = 20;
  b[i] = 0;
  do { b[--i] = '0' + (v % 10); v /= 10; } while (v);
  Serial.print(&b[i]);
}

static void start_stream(uint16_t odr) {
  odr_hz = (odr == 208) ? 208 : 416;
  if (!imu_start(odr_hz)) {
    Serial.println("#E,imu_start");
    return;
  }
  seq = 0;
  Serial.print("#I,0,LSM6DS3TR-C onboard Chip-Achsen,");
  Serial.print(odr_hz);
  Serial.print(",");
  Serial.print(ACC_G_PER_LSB, 6);
  Serial.print(",");
  Serial.println(GYRO_DPS_PER_LSB, 6);
  streaming = true;
  led(LED_GREEN, true);
  led(LED_BLUE, false);
}

static void stop_stream() {
  streaming = false;
  imu_stop();
  led(LED_GREEN, false);
  Serial.print("#D,stop,seq=");
  Serial.print(seq);
  Serial.print(",i2c_errors=");
  Serial.println(i2c_errors);
}

static void handle_serial() {
  static char cmd[8];
  static uint8_t n = 0;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      cmd[n] = 0;
      if (cmd[0] == 'S') start_stream((uint16_t)atoi(&cmd[1]));
      else if (cmd[0] == 'X') stop_stream();
      n = 0;
    } else if (n < sizeof(cmd) - 1) {
      cmd[n++] = c;
    }
  }
}

void setup() {
  // Regel des Hardware-Agenten: P0.14 (VBAT_ENABLE) als erste Aktion LOW, danach nie aendern.
  pinMode(VBAT_ENABLE, OUTPUT);
  digitalWrite(VBAT_ENABLE, LOW);

  time_init();
  Serial.begin(115200);
  imu_power_on();
  Wire1.begin();
  Wire1.setClock(400000);
  rd(REG_WHO_AM_I, &who, 1);
  led(LED_BLUE, true);
}

void loop() {
  handle_serial();
  uint64_t now = time_us();

  if (!streaming) {
    if (now - t_last_hello > 2000000ULL) {
      t_last_hello = now;
      rd(REG_WHO_AM_I, &who, 1);
      Serial.print("#H," FW_NAME ",");
      Serial.print(FW_VERSION);
      Serial.print(",who_am_i=0x");
      Serial.print(who, HEX);
      Serial.println(who == 0x6A ? ",IMU ok (LSM6DS3TR-C)" : ",IMU NICHT gefunden");
      led(LED_BLUE, true);
      delay(30);
      led(LED_BLUE, false);
    }
    delay(5);
    return;
  }

  uint8_t st;
  if (!rd(REG_STATUS, &st, 1)) { i2c_errors++; return; }
  if ((st & 0x03) != 0x03) return;       // noch kein neues Sample von beiden Sensoren

  uint64_t t = time_us();
  uint8_t b[12];
  if (!rd(REG_OUTX_L_G, b, 12)) { i2c_errors++; return; }
  int16_t gx = (int16_t)(b[0] | (b[1] << 8));
  int16_t gy = (int16_t)(b[2] | (b[3] << 8));
  int16_t gz = (int16_t)(b[4] | (b[5] << 8));
  int16_t ax = (int16_t)(b[6] | (b[7] << 8));
  int16_t ay = (int16_t)(b[8] | (b[9] << 8));
  int16_t az = (int16_t)(b[10] | (b[11] << 8));

  char line[96];
  char ts[21];
  uint8_t i = 20;
  uint64_t v = t;
  ts[i] = 0;
  do { ts[--i] = '0' + (v % 10); v /= 10; } while (v);
  int len = snprintf(line, sizeof(line), "#B,0,%lu,%s,1,0\n%d,%d,%d,%d,%d,%d\n",
                     (unsigned long)seq, &ts[i], ax, ay, az, gx, gy, gz);
  Serial.write((const uint8_t *)line, len);
  seq++;

  if (t - t_last_temp > 1000000ULL) {
    t_last_temp = t;
    uint8_t tb[2];
    if (rd(REG_OUT_TEMP_L, tb, 2)) {
      Serial.print("#T,0,");
      print_u64(t);
      Serial.print(",");
      Serial.println((int16_t)(tb[0] | (tb[1] << 8)));
    }
  }
}
