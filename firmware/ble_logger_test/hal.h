// VBT Tracker: Zugriff auf die Hardware hinter HAL-Namen
//
// Die echte Hardware-Schicht (HAL) baut der Hardware-Agent. Diese Datei ist nur
// die Naht: Der Rest der Test-Firmware ruft ausschliesslich diese Funktionen,
// damit sich die Umsetzung (hal_xiao_test.cpp) spaeter ersetzen laesst.
//
// ANNAHME: docs/shared/schnittstellen.md lag beim Schreiben nicht im Repository.
// Belegt sind nur die Namen hal_imu_start und hal_time_us (Auftrag) sowie
// hal_imu_stop, hal_usb_present und hal_kv (Protokoll). Alle Signaturen und die
// uebrigen Namen sind geraten und an die echte HAL anzupassen.

#ifndef VBT_HAL_H
#define VBT_HAL_H

#include <stdint.h>

struct hal_imu_sample_t {
  int16_t ax, ay, az;   // Beschleunigung, Sensor-LSB
  int16_t gx, gy, gz;   // Drehrate, Sensor-LSB
};

// Ein Block Samples (Protokoll Kap. 12, Block-Callback). seq_first zaehlt seit
// hal_imu_start und springt um die Anzahl verlorener Samples. t_us_last ist die
// Zeit des letzten Samples im Block. Diese Test-HAL liefert immer count = 1.
typedef void (*hal_imu_block_cb_t)(const hal_imu_sample_t *samples, uint16_t count,
                                   uint32_t seq_first, uint64_t t_us_last);

void hal_init(void);                 // Zeitbasis, Bus und Speisung der IMU
uint64_t hal_time_us(void);          // us seit Start, Raster 30,5 us
uint32_t hal_device_id(void);        // untere 32 Bit der Chip-ID

uint8_t hal_imu_who_am_i(void);      // 0x6A beim LSM6DS3TR-C
bool hal_imu_start(uint16_t odr_hz, hal_imu_block_cb_t cb);
void hal_imu_stop(void);
void hal_imu_poll(void);             // nur Test-HAL: fragt die IMU ab, aus loop() aufrufen
uint32_t hal_imu_lost(void);         // erkannte verlorene Samples seit hal_imu_start
uint32_t hal_imu_held(void);         // nur Test-HAL: Samples, die nach einer Pause der Abfrage gelesen wurden
uint32_t hal_imu_bus_errors(void);

bool hal_usb_present(void);          // Spannung am USB-Anschluss, erst nach dem Start von Bluetooth gueltig

bool hal_kv_get_u16(const char *key, uint16_t *value);   // kleiner Speicher im Flash
bool hal_kv_set_u16(const char *key, uint16_t value);

#endif
