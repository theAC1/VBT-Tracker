// VBT Tracker: Anwendungsschicht der Funk-Test-Firmware
//
// Zustandsautomat (IDLE, SET, PAUSE), Kommandos, Ringpuffer und Bau der
// Raw-Pakete nach docs/02_software/ble-protokoll.md v0.2.
//
// Reines C++ ohne Arduino und ohne Bluetooth. Der Sketch reicht nur Ereignisse
// herein (Verbindung, Anfrage, Sample, Zeit) und holt fertige Pakete ab.
// Dadurch laeuft dieselbe Logik auf dem Rechner (tests/).
//
// Alle Funktionen werden aus derselben Task aufgerufen, es gibt keine Sperren.
//
// Lesarten offener Punkte des Protokolls sind mit ihrer Nummer aus
// docs/02_software/status-bauagent.md markiert (F.., V.., W..).

#ifndef VBT_CORE_H
#define VBT_CORE_H

#include <stddef.h>
#include <stdint.h>

#include "vbt_packet.h"

// Ringpuffer. Pro Sample 12 Byte Daten, 4 Byte Zeit, 1 Byte Marke: 4096 Samples
// belegen 68 kB. Zweierpotenz, damit der Index ohne Division umbricht.
#define VBT_BUF_SAMPLES 4096u

#define VBT_SETTLE_US 200000u             // Einschwingen nach IMU-Start, Platzhalter (Kap. 5.1)
#define VBT_PAUSE_TIMEOUT_US 600000000ULL // PAUSE nach IDLE, Vorschlag 10 min (Kap. 5)
#define VBT_STATUS_PERIOD_US 1000000u     // Status einmal pro Sekunde waehrend eines Satzes

// Was der Sketch nach einer Anfrage zusaetzlich tun soll
#define VBT_ACT_IDENTIFY 0x01
#define VBT_ACT_REBOOT 0x02

// Feld error im Status. Vom Protokoll nicht festgelegt (F12), Werte dieser Firmware.
#define VBT_ERR_NONE 0
#define VBT_ERR_IMU_MISSING 1   // IMU antwortet beim Start nicht mit der erwarteten Kennung
#define VBT_ERR_IMU_START 2     // IMU liess sich fuer einen Satz nicht starten

struct VbtCoreConfig {
  uint8_t fw_major;
  uint8_t fw_minor;
  uint8_t fw_patch;
  uint8_t hw_rev;
  uint16_t odr_hz;            // Nennrate
  float acc_g_per_lsb;
  float gyro_dps_per_lsb;
  uint32_t device_id;
  uint16_t boot_count;
  uint32_t settle_us;
  uint64_t pause_timeout_us;
};

class VbtCore {
 public:
  void begin(const VbtCoreConfig &cfg);

  // Verbindung
  void on_connect(uint16_t att_mtu);
  void on_mtu(uint16_t att_mtu);
  void on_disconnect();

  // Hardware
  void set_usb_present(bool present);
  void set_error(uint8_t code);         // ab dann Zustand ERROR bis zum Neustart
  bool imu_wanted() const;              // true: IMU soll laufen
  void on_imu_started(uint64_t t_us);   // ab hier zaehlt die Einschwingzeit

  // Ein Sample der HAL. seq zaehlt seit dem IMU-Start und springt um die Anzahl
  // verlorener Samples. Ergebnis true: gespeichert, *index ist sein sample_index.
  // t_measured: t_us ist gemessen (letztes Sample eines Blocks der HAL). Bei false
  // ist die Zeit nur gerechnet und kommt in kein Raw-Paket (Kap. 4.4).
  bool on_sample(uint32_t seq, uint64_t t_us, const int16_t v[6], uint32_t *index,
                 bool t_measured = true);

  // Eine Anfrage auf Control. Schreibt die Antwort nach rsp, Ergebnis ist ihre
  // Laenge (0: keine Antwort). cap ist die groesste sendbare Laenge (MTU - 3).
  size_t on_request(uint64_t now_us, const uint8_t *data, size_t len, uint8_t *rsp, size_t cap,
                    uint8_t *actions);

  void tick(uint64_t now_us);

  // Naechstes Raw-Paket. raw_peek baut es, ohne den Lesezeiger zu bewegen,
  // raw_commit bestaetigt es nach erfolgreichem Senden. So geht nichts verloren,
  // wenn die Sendewarteschlange voll ist (Kap. 6, Punkt 1).
  size_t raw_peek(uint8_t *out, size_t cap);
  void raw_commit();

  // Status: faellig bei jeder Aenderung und einmal pro Sekunde waehrend eines Satzes
  bool status_due(uint64_t now_us) const;
  void status_sent(uint64_t now_us);
  size_t build_status(uint8_t out[VBT_STATUS_LEN]) const;
  size_t build_info(uint8_t out[VBT_INFO_LEN]) const;

  uint8_t reported_state() const;
  uint16_t set_id() const { return set_id_; }
  uint16_t att_mtu() const { return mtu_; }
  bool stream_active() const { return stream_active_; }

 private:
  enum State { ST_IDLE, ST_SETTLING, ST_SET, ST_PAUSE, ST_ERROR };

  void begin_set(const vbt_request_t &rq);
  void go_idle();
  void store(uint32_t index, uint64_t t_us, const int16_t v[6], bool t_measured);
  uint8_t flags() const;
  uint64_t signature() const;

  VbtCoreConfig cfg_;
  State state_;
  uint8_t error_;
  bool connected_;
  uint16_t mtu_;
  bool usb_present_;
  bool time_set_;
  uint32_t unix_s_;             // letzte SET_TIME, in Phase 1 nur gemerkt
  uint64_t unix_at_us_;

  // Satz
  uint16_t set_id_;
  uint16_t last_dag_;           // Etikett, fuer den Sensor ohne Bedeutung
  uint8_t exercise_id_;         // Etikett
  bool saturated_;              // IMU war in diesem Satz am Anschlag (V8)
  uint64_t imu_started_us_;
  bool seq0_pending_;
  uint32_t seq0_;
  uint64_t pause_since_us_;

  // Ringpuffer, adressiert mit sample_index. head_next_ ist der naechste freie
  // Index, tail_ der aelteste noch vorhandene.
  uint32_t head_next_;
  uint32_t tail_;
  int16_t data_[VBT_BUF_SAMPLES][6];
  uint32_t time_[VBT_BUF_SAMPLES];
  uint8_t valid_[VBT_BUF_SAMPLES];   // 0: Sample verloren, 1: vorhanden, 2: vorhanden mit gemessener Zeit

  // Stream
  bool stream_active_;
  uint32_t cursor_;             // naechster zu sendender Index
  uint32_t replay_end_;         // Samples davor lagen beim STREAM_START schon im Puffer (V3)
  bool gap_pending_;            // naechstes Paket traegt GAP
  bool last_pending_;           // LAST ist fuer diesen Stream noch nicht gesendet
  bool pk_valid_;               // raw_peek hat ein Paket gebaut, das noch nicht bestaetigt ist
  uint32_t pk_cursor_;
  bool pk_last_;

  // Status
  uint64_t status_sig_sent_;
  bool status_ever_sent_;
  uint64_t status_sent_us_;
};

#endif
