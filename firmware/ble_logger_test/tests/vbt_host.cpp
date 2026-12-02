// VBT Tracker: Pruefprogramm fuer den Rechner
//
// Bindet den Paketbau und die Anwendungsschicht der Firmware ein, genau die
// Dateien, die auch auf dem Board laufen. Liest Kommandos zeilenweise von der
// Standardeingabe und schreibt pro Kommando eine Zeile. Gesteuert wird es von
// den pytest-Dateien in diesem Ordner. Liegt bewusst nicht im Sketch-Ordner,
// damit arduino-cli es nicht uebersetzt.

#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "../vbt_cadence.h"
#include "../vbt_core.h"
#include "../vbt_packet.h"
#include "../vbt_reqq.h"

static VbtCore core;
static vbt_cadence_t cadence;
static vbt_reqq_t reqq;

static std::string to_hex(const uint8_t *p, size_t n) {
  if (n == 0) return "-";
  static const char *digits = "0123456789abcdef";
  std::string s;
  for (size_t i = 0; i < n; i++) {
    s += digits[p[i] >> 4];
    s += digits[p[i] & 15];
  }
  return s;
}

static std::vector<uint8_t> from_hex(const std::string &s) {
  std::vector<uint8_t> out;
  if (s == "-") return out;
  for (size_t i = 0; i + 1 < s.size(); i += 2) {
    out.push_back((uint8_t)strtoul(s.substr(i, 2).c_str(), NULL, 16));
  }
  return out;
}

// Regel der erzeugten Samples, in tests/simhost.py gespiegelt. Bleibt unter dem Anschlag.
static void rule_sample(uint32_t seq, int16_t v[6]) {
  v[0] = (int16_t)(seq % 1000);
  v[1] = (int16_t)(-(int32_t)(seq % 1000));
  v[2] = 2049;
  v[3] = (int16_t)((seq / 1000) % 1000);
  v[4] = (int16_t)(-(int32_t)(seq % 7));
  v[5] = 7;
}

static long long num(std::istringstream &in) {
  std::string tok;
  in >> tok;
  return strtoll(tok.c_str(), NULL, 0);
}

static unsigned long long unum(std::istringstream &in) {
  std::string tok;
  in >> tok;
  return strtoull(tok.c_str(), NULL, 0);
}

int main() {
  std::string line;
  uint8_t buf[512];
  while (std::getline(std::cin, line)) {
    std::istringstream in(line);
    std::string cmd;
    in >> cmd;
    if (cmd.empty() || cmd[0] == '#') continue;
    std::ostringstream out;

    // ---------- Paketbau ----------
    if (cmd == "info") {
      vbt_info_t i;
      i.proto_major = (uint8_t)num(in);
      i.proto_minor = (uint8_t)num(in);
      i.fw_major = (uint8_t)num(in);
      i.fw_minor = (uint8_t)num(in);
      i.fw_patch = (uint8_t)num(in);
      i.hw_rev = (uint8_t)num(in);
      i.odr_hz = (uint16_t)num(in);
      std::string a, g;
      in >> a >> g;
      i.acc_g_per_lsb = (float)strtod(a.c_str(), NULL);
      i.gyro_dps_per_lsb = (float)strtod(g.c_str(), NULL);
      i.caps = (uint32_t)unum(in);
      i.device_id = (uint32_t)unum(in);
      i.buf_samples = (uint16_t)num(in);
      i.att_mtu = (uint16_t)num(in);
      i.boot_count = (uint16_t)num(in);
      out << to_hex(buf, vbt_build_info(&i, buf));
    } else if (cmd == "status") {
      vbt_status_t s;
      s.state = (uint8_t)num(in);
      s.flags = (uint8_t)num(in);
      s.set_id = (uint16_t)num(in);
      s.idx_head = (uint32_t)unum(in);
      s.idx_tail = (uint32_t)unum(in);
      s.batt_mv = (uint16_t)num(in);
      s.temp_c = (int8_t)num(in);
      s.error = (uint8_t)num(in);
      out << to_hex(buf, vbt_build_status(&s, buf));
    } else if (cmd == "rsp") {
      const uint8_t opcode = (uint8_t)num(in);
      const uint8_t seq = (uint8_t)num(in);
      const uint8_t status = (uint8_t)num(in);
      std::string ph;
      in >> ph;
      const size_t cap = (size_t)num(in);
      const std::vector<uint8_t> p = from_hex(ph);
      out << to_hex(buf, vbt_build_response(opcode, seq, status, p.data(), p.size(), buf,
                                            cap < sizeof(buf) ? cap : sizeof(buf)));
    } else if (cmd == "parse") {
      std::string h;
      in >> h;
      const std::vector<uint8_t> d = from_hex(h);
      vbt_request_t r;
      const int res = vbt_parse_request(d.data(), d.size(), &r);
      if (res == VBT_REQ_TOO_SHORT) {
        out << "short";
      } else {
        out << (res == VBT_REQ_OK ? "ok" : "bad") << " " << (int)r.opcode << " " << (int)r.seq << " "
            << r.payload_len << " " << r.unix_s << " " << r.set_id << " " << r.last_dag << " "
            << (int)r.exercise_id << " " << r.ab_index << " " << r.odr_hz << " "
            << (int)r.acc_range_g << " " << r.gyro_range_dps;
      }
    } else if (cmd == "spp") {
      out << (int)vbt_samples_per_packet((uint16_t)num(in));
    } else if (cmd == "rawpkt") {
      const uint8_t flags = (uint8_t)num(in);
      const uint16_t set_id = (uint16_t)num(in);
      const uint32_t idx = (uint32_t)unum(in);
      const uint32_t t_us = (uint32_t)unum(in);
      const uint8_t t_off = (uint8_t)num(in);
      const uint8_t n = (uint8_t)num(in);
      vbt_put_raw_header(buf, flags, set_id, idx, t_us, t_off, n);
      for (uint8_t k = 0; k < n; k++) {
        int16_t v[6];
        for (int a = 0; a < 6; a++) v[a] = (int16_t)num(in);
        vbt_put_raw_sample(buf, k, v);
      }
      out << to_hex(buf, vbt_raw_len(n));
    } else if (cmd == "uuid") {
      const std::string which = [&in]() { std::string s; in >> s; return s; }();
      static const uint8_t service[16] = VBT_UUID128_LE(VBT_UUID_SERVICE);
      static const uint8_t info[16] = VBT_UUID128_LE(VBT_UUID_INFO);
      static const uint8_t control[16] = VBT_UUID128_LE(VBT_UUID_CONTROL);
      static const uint8_t status[16] = VBT_UUID128_LE(VBT_UUID_STATUS);
      static const uint8_t raw[16] = VBT_UUID128_LE(VBT_UUID_RAW);
      const uint8_t *u = which == "service" ? service : which == "info" ? info
                       : which == "control" ? control : which == "status" ? status
                       : which == "raw" ? raw : NULL;
      if (u) out << to_hex(u, 16); else out << "ERR unknown uuid " << which;
    } else if (cmd == "sat") {
      int16_t v[6];
      for (int a = 0; a < 6; a++) v[a] = (int16_t)num(in);
      out << (vbt_sample_saturated(v) ? 1 : 0);

    // ---------- Anwendungsschicht ----------
    } else if (cmd == "begin") {
      VbtCoreConfig c;
      c.fw_major = (uint8_t)num(in);
      c.fw_minor = (uint8_t)num(in);
      c.fw_patch = (uint8_t)num(in);
      c.hw_rev = (uint8_t)num(in);
      c.odr_hz = (uint16_t)num(in);
      c.acc_g_per_lsb = 0.000488f;
      c.gyro_dps_per_lsb = 0.070f;
      c.device_id = (uint32_t)unum(in);
      c.boot_count = (uint16_t)num(in);
      c.settle_us = (uint32_t)unum(in);
      c.pause_timeout_us = unum(in);
      core.begin(c);
      out << "ok";
    } else if (cmd == "connect") {
      core.on_connect((uint16_t)num(in));
      out << "ok";
    } else if (cmd == "mtu") {
      core.on_mtu((uint16_t)num(in));
      out << "ok";
    } else if (cmd == "disconnect") {
      core.on_disconnect();
      out << "ok";
    } else if (cmd == "usb") {
      core.set_usb_present(num(in) != 0);
      out << "ok";
    } else if (cmd == "error") {
      core.set_error((uint8_t)num(in));
      out << "ok";
    } else if (cmd == "imu_wanted") {
      out << (core.imu_wanted() ? 1 : 0);
    } else if (cmd == "imu_started") {
      core.on_imu_started(unum(in));
      out << "ok";
    } else if (cmd == "tick") {
      core.tick(unum(in));
      out << "ok";
    } else if (cmd == "req") {
      const uint64_t now = unum(in);
      std::string h;
      in >> h;
      size_t cap = (size_t)(core.att_mtu() - VBT_ATT_OVERHEAD);
      const std::vector<uint8_t> d = from_hex(h);
      uint8_t actions = 0;
      const size_t n = core.on_request(now, d.data(), d.size(), buf, cap, &actions);
      out << to_hex(buf, n) << " " << (int)actions;
    } else if (cmd == "sample") {
      const uint32_t seq = (uint32_t)unum(in);
      const uint64_t t = unum(in);
      int16_t v[6];
      for (int a = 0; a < 6; a++) v[a] = (int16_t)num(in);
      uint32_t idx = 0;
      if (core.on_sample(seq, t, v, &idx)) {
        out << "stored " << idx;
      } else {
        out << "dropped";
      }
    } else if (cmd == "gen") {
      const uint32_t count = (uint32_t)unum(in);
      const uint32_t seq0 = (uint32_t)unum(in);
      const uint64_t t0 = unum(in);
      const uint64_t period = unum(in);
      uint32_t stored = 0, first = 0, last = 0;
      for (uint32_t i = 0; i < count; i++) {
        int16_t v[6];
        rule_sample(seq0 + i, v);
        uint32_t idx = 0;
        if (core.on_sample(seq0 + i, t0 + (uint64_t)i * period, v, &idx)) {
          if (stored == 0) first = idx;
          last = idx;
          stored++;
        }
      }
      out << "stored " << stored << " " << first << " " << last;
    } else if (cmd == "block") {
      // Ein Block der HAL wie in on_imu_block des Sketches: nur das letzte Sample hat eine
      // gemessene Zeit, die davor eine gerechnete im Abstand period
      const uint32_t count = (uint32_t)unum(in);
      const uint32_t seq0 = (uint32_t)unum(in);
      const uint64_t t_last = unum(in);
      const uint64_t period = unum(in);
      uint32_t stored = 0;
      for (uint32_t i = 0; i < count; i++) {
        int16_t v[6];
        rule_sample(seq0 + i, v);
        const uint64_t t = t_last - (uint64_t)(count - 1 - i) * period;
        if (core.on_sample(seq0 + i, t, v, NULL, i == count - 1)) stored++;
      }
      out << "stored " << stored;
    } else if (cmd == "raw_peek") {
      out << to_hex(buf, core.raw_peek(buf, VBT_NOTIFY_MAX));
    } else if (cmd == "raw_commit") {
      core.raw_commit();
      out << "ok";
    } else if (cmd == "raw") {
      const size_t n = core.raw_peek(buf, VBT_NOTIFY_MAX);
      core.raw_commit();
      out << to_hex(buf, n);
    } else if (cmd == "drain") {
      long long max = num(in);
      bool any = false;
      while (max-- > 0) {
        const size_t n = core.raw_peek(buf, VBT_NOTIFY_MAX);
        if (n == 0) break;
        core.raw_commit();
        out << (any ? " " : "") << to_hex(buf, n);
        any = true;
      }
      if (!any) out << "-";
    } else if (cmd == "status_due") {
      out << (core.status_due(unum(in)) ? 1 : 0);
    } else if (cmd == "status_sent") {
      core.status_sent(unum(in));
      out << "ok";
    } else if (cmd == "get_status") {
      out << to_hex(buf, core.build_status(buf));
    } else if (cmd == "get_info") {
      out << to_hex(buf, core.build_info(buf));

    // ---------- Warteschlange der Anfragen ----------
    } else if (cmd == "q_init") {
      vbt_reqq_init(&reqq);
      out << "ok";
    } else if (cmd == "q_push") {
      const uint32_t tag = (uint32_t)unum(in);
      std::string h;
      in >> h;
      const std::vector<uint8_t> d = from_hex(h);
      const uint8_t res = vbt_reqq_push(&reqq, tag, d.data(), d.size());
      out << (res == VBT_REQQ_STORED ? "stored" : res == VBT_REQQ_BUSY ? "busy" : "dropped");
    } else if (cmd == "q_pop") {
      static vbt_reqq_item_t item;
      if (vbt_reqq_pop(&reqq, (uint32_t)unum(in), &item)) {
        out << (item.busy ? "busy " : "req ") << to_hex(item.data, item.len);
      } else {
        out << "none";
      }
    } else if (cmd == "q_drop") {
      vbt_reqq_drop_through(&reqq, (uint32_t)unum(in));
      out << "ok";
    } else if (cmd == "q_count") {
      out << (int)reqq.count;

    // ---------- Erkennung verlorener Samples ----------
    } else if (cmd == "cad_reset") {
      vbt_cadence_reset(&cadence, (uint16_t)num(in));
      out << "ok";
    } else if (cmd == "cad" || cmd == "cad_run") {
      // Lesungen als Paare aus Lesezeit und Fenster. Ergebnis je Lesung: "-" (zurueckgehalten)
      // oder die verlorenen Samples vor jedem jetzt eingeordneten Sample, mit Komma getrennt
      std::string tok, tok_w;
      bool any = false;
      while (in >> tok >> tok_w) {
        uint32_t lost[2] = {0, 0};
        const uint8_t k = vbt_cadence_step(&cadence, strtoull(tok.c_str(), NULL, 0),
                                           strtoull(tok_w.c_str(), NULL, 0), lost);
        out << (any ? " " : "");
        if (k == 0) out << "-";
        for (uint8_t i = 0; i < k; i++) out << (i ? "," : "") << lost[i];
        any = true;
      }
      if (!any) out << "ERR no reads";
    } else {
      out << "ERR unknown command " << cmd;
    }
    std::cout << out.str() << "\n";
    std::cout.flush();             // die Tests lesen Zeile fuer Zeile mit
  }
  return 0;
}
