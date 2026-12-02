// VBT Tracker: Zugriff auf die Hardware hinter HAL-Namen
//
// Die echte Hardware-Schicht (HAL) baut der Hardware-Agent. Diese Datei ist nur
// die Naht: IMU, Zeit, Geraetenummer, USB-Spannung und Speicher erreicht der Sketch
// nur ueber diese Funktionen, damit sich die Umsetzung (hal_xiao_test.cpp) spaeter
// ersetzen laesst. P0.14, LEDs, Serial und den Systemreset bedient der Sketch selbst.
//
// Namen, Typen und Signaturen folgen docs/shared/schnittstellen.md, Teil Hardware
// v0.1: Rohdatenformat H4, HAL-API H5. Die HAL ist dort in C gehalten, darum
// extern "C". Was davon abweicht, ist unten markiert:
//   ANNAHME        in H4 und H5 nicht festgelegt, hier naheliegend gewaehlt
//   VORSCHLAG      aus docs/01_hardware/firmware-hal.md Kap. 5, noch nicht in H5
//   NUR TEST-HAL   gibt es in der echten HAL nicht, faellt mit dieser Datei weg
//   ABWEICHUNG     die Test-HAL tut hier weniger oder anderes, als H4 und H5 verlangen
//
// Aus H5 hier NICHT umgesetzt, weil die Test-Firmware sie nicht braucht oder der
// Auftrag sie der HAL ueberlaesst: hal_batt_mv, hal_batt_charging, hal_temp_c,
// hal_led_set, hal_button_set_cb, hal_may_sleep, hal_wake_reason, samt ihren Typen
// hal_led_pattern_t, hal_button_cb_t und hal_wake_reason_t. Ebenfalls nicht umgesetzt:
// hal_reboot (VORSCHLAG, der Typ von mode ist nicht festgelegt).

#ifndef VBT_HAL_H
#define VBT_HAL_H

#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

// H4: ein Sample, 12 Byte, Sensor-LSB.
// ABWEICHUNG: H4 verlangt Gehaeuse-Achsen, diese Test-HAL liefert Chip-Achsen, weil die
// Zuordnung in H3 noch offen ist (hw_rev 0).
typedef struct __attribute__((packed)) {
  int16_t ax, ay, az;   // Beschleunigung
  int16_t gx, gy, gz;   // Drehrate
} hal_imu_sample_t;

#define HAL_IMU_BLOCK_MAX 32

// ANNAHME: H4 nennt die Bits von flags, aber keine Namen dafuer.
#define HAL_IMU_FLAG_LOST 0x01   // Bit0: vor diesem Block gingen Samples verloren
#define HAL_IMU_FLAG_SAT  0x02   // Bit1: Anschlag im Block. ABWEICHUNG: Diese Test-HAL setzt es
                                 // nie, den Anschlag prueft die Anwendungsschicht (vbt_core)

// H4: ein Block je Auslesen des Sensor-FIFO, 4 oder 8 Samples.
// ABWEICHUNG: Diese Test-HAL fragt die IMU ab (Polling) und liefert immer count = 1. t_us
// entsteht darum beim Auslesen des Samples und nicht beim Interrupt des FIFO.
typedef struct {
  uint32_t seq;         // Index des ersten Samples seit hal_imu_start(), springt um verlorene Samples
  uint64_t t_us;        // MCU-Zeit des LETZTEN Samples im Block, us seit Boot
  uint8_t  count;       // Anzahl gueltiger Samples
  uint8_t  flags;       // HAL_IMU_FLAG_*
  hal_imu_sample_t s[HAL_IMU_BLOCK_MAX];
} hal_imu_block_t;

// ANNAHME: H5 nennt den Typ hal_imu_block_cb_t, aber nicht seine Signatur.
// Aufruf im Task-Kontext (hier aus hal_imu_poll), nicht im Interrupt. Der Block
// gilt nur waehrend des Aufrufs.
typedef void (*hal_imu_block_cb_t)(const hal_imu_block_t *block);

// ---------- H5. Rueckgabe int: 0 = ok, negativ = Fehler ----------
// P0.14 LOW, IMU-Speisung, Wire1, WHO_AM_I, RTC2. -1: IMU antwortet nicht mit 0x6A.
// ABWEICHUNG: H5 nennt fuer hal_init auch den IMU-Reset. Die Test-HAL setzt die IMU erst in
// hal_imu_start zurueck, wie der USB-Logger.
int      hal_init(void);
// ABWEICHUNG: nur 208 oder 416 Hz, 16 g und 2000 dps, sonst -1. -2: Fehler am I2C-Bus.
int      hal_imu_start(uint16_t odr_hz, uint8_t acc_range_g,
                       uint16_t gyro_range_dps, hal_imu_block_cb_t cb);
int      hal_imu_stop(void);
// ANNAHME: H5 sagt nicht, ob der Aufruf schon vor hal_imu_start gilt. Hier ja, mit den
// Werten fuer 16 g und 2000 dps.
int      hal_imu_get_scale(float *acc_g_per_lsb, float *gyro_dps_per_lsb);
// Verlorene Samples seit hal_imu_start(). ABWEICHUNG: Beim Polling meldet die IMU keine
// Verluste, die Zahl ist aus der Zeit geschaetzt (vbt_cadence).
uint32_t hal_imu_dropped(void);
uint64_t hal_time_us(void);              // us seit Boot, Raster 30,5 us

// Spannung am USB-Anschluss. ABWEICHUNG: erst nach dem Start von Bluetooth gueltig, weil
// der Wert ueber den SoftDevice gelesen wird.
bool     hal_usb_present(void);

// ANNAHME: H5 legt weder die Schluessel fest noch, was bei einer anderen Laenge gilt.
// Hier: eine Datei je Schluessel im internen Flash. Lesen mit einer anderen Laenge, als
// geschrieben wurde, ergibt -1, ebenso ein Schluessel, den es nicht gibt.
int      hal_kv_read(uint16_t key, void *buf, uint16_t len);
int      hal_kv_write(uint16_t key, const void *buf, uint16_t len);

// ---------- VORSCHLAG aus firmware-hal.md Kap. 5 ----------
uint64_t hal_device_id(void);            // FICR DEVICEID, 64 Bit. Ins Info-Paket gehen die unteren 32 Bit

// ---------- NUR TEST-HAL ----------
uint8_t  hal_imu_who_am_i(void);         // was hal_init gelesen hat: 0x6A beim LSM6DS3TR-C, fuer die Zeile #H
void     hal_imu_poll(void);             // fragt die IMU ab, aus loop() aufrufen (Polling statt Sensor-FIFO)
uint32_t hal_imu_held(void);             // Samples, die nach einer Pause der Abfrage gelesen wurden
uint32_t hal_imu_bus_errors(void);

#ifdef __cplusplus
}
#endif

#endif
