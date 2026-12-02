// VBT Tracker: Zugriff auf die Hardware hinter HAL-Namen
//
// Die echte Hardware-Schicht (HAL) baut der Hardware-Agent. Diese Datei ist nur
// die Naht: Der Rest der Test-Firmware ruft ausschliesslich diese Funktionen,
// damit sich die Umsetzung (hal_xiao_test.cpp) spaeter ersetzen laesst.
//
// Namen, Typen und Signaturen folgen docs/shared/schnittstellen.md, Teil Hardware
// v0.1: Rohdatenformat H4, HAL-API H5. Die HAL ist dort in C gehalten, darum
// extern "C". Was davon abweicht, ist unten markiert:
//   ANNAHME        in H4 und H5 nicht festgelegt, hier naheliegend gewaehlt
//   VORSCHLAG      aus docs/01_hardware/firmware-hal.md Kap. 5, noch nicht in H5
//   NUR TEST-HAL   gibt es in der echten HAL nicht, faellt mit dieser Datei weg
//
// Aus H5 hier NICHT umgesetzt, weil die Test-Firmware sie nicht braucht oder der
// Auftrag sie der HAL ueberlaesst: hal_batt_mv, hal_batt_charging, hal_temp_c,
// hal_led_set, hal_button_set_cb, hal_may_sleep, hal_wake_reason.

#ifndef VBT_HAL_H
#define VBT_HAL_H

#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

// H4: ein Sample, 12 Byte, Sensor-LSB. H4 verlangt Gehaeuse-Achsen, diese Test-HAL
// liefert Chip-Achsen, weil die Zuordnung in H3 noch offen ist (hw_rev 0).
typedef struct __attribute__((packed)) {
  int16_t ax, ay, az;   // Beschleunigung
  int16_t gx, gy, gz;   // Drehrate
} hal_imu_sample_t;

#define HAL_IMU_BLOCK_MAX 32

// ANNAHME: H4 nennt die Bits von flags, aber keine Namen dafuer.
#define HAL_IMU_FLAG_LOST 0x01   // Bit0: vor diesem Block gingen Samples verloren
#define HAL_IMU_FLAG_SAT  0x02   // Bit1: Anschlag im Block. Diese Test-HAL setzt es nie,
                                 // den Anschlag prueft die Anwendungsschicht (vbt_core)

// H4: ein Block. Diese Test-HAL liefert immer count = 1.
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
int      hal_init(void);                 // P0.14 LOW, IMU-Speisung, Wire1, WHO_AM_I, RTC2. -1: IMU antwortet nicht mit 0x6A
int      hal_imu_start(uint16_t odr_hz, uint8_t acc_range_g,
                       uint16_t gyro_range_dps, hal_imu_block_cb_t cb);   // Test-HAL: nur 208 oder 416 Hz, 16 g, 2000 dps
int      hal_imu_stop(void);
int      hal_imu_get_scale(float *acc_g_per_lsb, float *gyro_dps_per_lsb);
uint32_t hal_imu_dropped(void);          // verlorene Samples seit hal_imu_start(). Test-HAL: aus der Zeit geschaetzt
uint64_t hal_time_us(void);              // us seit Boot, Raster 30,5 us

bool     hal_usb_present(void);          // Spannung am USB-Anschluss, erst nach dem Start von Bluetooth gueltig

// ANNAHME: H5 legt die Schluessel nicht fest. Datei je Schluessel im internen Flash.
int      hal_kv_read(uint16_t key, void *buf, uint16_t len);          // -1: nicht vorhanden oder andere Laenge
int      hal_kv_write(uint16_t key, const void *buf, uint16_t len);

// ---------- VORSCHLAG aus firmware-hal.md Kap. 5 ----------
uint64_t hal_device_id(void);            // FICR DEVICEID, 64 Bit. Ins Info-Paket gehen die unteren 32 Bit

// ---------- NUR TEST-HAL ----------
uint8_t  hal_imu_who_am_i(void);         // 0x6A beim LSM6DS3TR-C, fuer die Zeile #H
void     hal_imu_poll(void);             // fragt die IMU ab, aus loop() aufrufen (Polling statt Sensor-FIFO)
uint32_t hal_imu_held(void);             // Samples, die nach einer Pause der Abfrage gelesen wurden
uint32_t hal_imu_bus_errors(void);

#ifdef __cplusplus
}
#endif

#endif
