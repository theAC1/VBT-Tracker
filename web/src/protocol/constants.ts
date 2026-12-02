// Konstanten aus docs/02_software/ble-protokoll.md v0.2.
// Spiegelt protocol/vbtproto.py. Annahmen tragen die Nummer aus
// docs/02_software/status-bauagent.md (F.., V.., W..).

export const PROTO_MAJOR = 0;
export const PROTO_MINOR = 2;

// Kap. 2: GATT
const uuid = (n: number): string => `12f8${n.toString(16).padStart(4, '0')}-742b-44aa-a26b-55083f6dbac5`;
export const UUID_SERVICE = uuid(0x0001);
export const UUID_INFO = uuid(0x0002);
export const UUID_CONTROL = uuid(0x0003);
export const UUID_STATUS = uuid(0x0004);
export const UUID_RAW = uuid(0x0005);
export const UUID_REP = uuid(0x0006); // reserviert bis M4, nicht umgesetzt

// Kap. 4.1: Info
export const INFO_SIZE = 30;
export const CAP_RAW_STREAM = 1 << 0;
export const CAP_REPLAY = 1 << 1;
export const CAP_SENSOR_REPS = 1 << 2;
export const CAP_FLASH_LOG = 1 << 3;
export const CAP_OTA = 1 << 4;
export const CAP_TEMPERATURE = 1 << 5;
export const CAP_NAMES: Record<number, string> = {
  0: 'RAW_STREAM', 1: 'REPLAY', 2: 'SENSOR_REPS', 3: 'FLASH_LOG', 4: 'OTA', 5: 'TEMPERATURE',
};

// Kap. 4.2: Status
export const STATUS_SIZE = 16;
export const STATE_IDLE = 0;
export const STATE_SET = 1;
export const STATE_PAUSE = 2;
export const STATE_DFU_READY = 4;
export const STATE_ERROR = 255;
export const STATE_NAMES: Record<number, string> = {
  0: 'IDLE', 1: 'SET', 2: 'PAUSE', 4: 'DFU_READY', 255: 'ERROR',
};
export const ST_STREAM_ACTIVE = 1 << 0;
export const ST_REPLAY_RUNNING = 1 << 1;
export const ST_CHARGING = 1 << 2;
export const ST_USB_PRESENT = 1 << 3;
export const ST_IMU_SATURATED = 1 << 4;
export const ST_BUFFER_OVERWRITTEN = 1 << 5;
export const ST_TIME_SET = 1 << 6;
export const STATUS_FLAG_NAMES: Record<number, string> = {
  0: 'STREAM_ACTIVE', 1: 'REPLAY_RUNNING', 2: 'CHARGING', 3: 'USB_PRESENT',
  4: 'IMU_SATURATED', 5: 'BUFFER_OVERWRITTEN', 6: 'TIME_SET',
};
export const TEMP_UNAVAILABLE = 127;

// Kap. 4.3: Control
export const RSP_OK = 0;
export const RSP_UNKNOWN_OPCODE = 1;
export const RSP_INVALID_PARAM = 2;
export const RSP_NOT_ALLOWED = 3;
export const RSP_BUSY = 4;
export const RSP_NOT_SUPPORTED = 5;
export const RSP_MTU_TOO_SMALL = 6;
export const RSP_HARDWARE_ERROR = 7;
export const RSP_NAMES: Record<number, string> = {
  0: 'OK', 1: 'UNKNOWN_OPCODE', 2: 'INVALID_PARAM', 3: 'NOT_ALLOWED', 4: 'BUSY',
  5: 'NOT_SUPPORTED', 6: 'MTU_TOO_SMALL', 7: 'HARDWARE_ERROR',
};

export const OP_PING = 0x01;
export const OP_SET_TIME = 0x02;
export const OP_START_SET = 0x10;
export const OP_STOP_SET = 0x11;
export const OP_END_SESSION = 0x12;
export const OP_SET_LOAD = 0x13;
export const OP_STREAM_START = 0x20;
export const OP_STREAM_STOP = 0x21;
export const OP_IMU_CONFIG = 0x22;
export const OP_CAL_WRITE = 0x30;
export const OP_CAL_READ = 0x31;
export const OP_IDENTIFY = 0x40;
export const OP_ENTER_DFU = 0x50;
export const OP_REBOOT = 0x51;
export const OP_REP_REPLAY = 0x60;
export const EVT_BUTTON = 0x80;
export const OPCODE_NAMES: Record<number, string> = {
  0x01: 'PING', 0x02: 'SET_TIME', 0x10: 'START_SET', 0x11: 'STOP_SET', 0x12: 'END_SESSION',
  0x13: 'SET_LOAD', 0x20: 'STREAM_START', 0x21: 'STREAM_STOP', 0x22: 'IMU_CONFIG',
  0x30: 'CAL_WRITE', 0x31: 'CAL_READ', 0x40: 'IDENTIFY', 0x50: 'ENTER_DFU', 0x51: 'REBOOT',
  0x60: 'REP_REPLAY', 0x80: 'EVT_BUTTON',
};
/** F3: Ein Notify auf Control mit Opcode ab hier ist immer ein Ereignis. */
export const EVENT_OPCODE_MIN = 0x80;
/** ab_index von STREAM_START: nur live. */
export const STREAM_LIVE_ONLY = 0xffffffff;
export const BUTTON_SHORT = 1;
export const BUTTON_LONG = 2;

// Kap. 4.4: Raw
export const RAW_TYPE_IMU6 = 0x01;
export const RAW_HEADER_SIZE = 16;
export const SAMPLE_SIZE = 12;
/** Opcode und Handle einer Notification. */
export const ATT_OVERHEAD = 3;
export const RAW_REPLAY = 1 << 0;
export const RAW_GAP = 1 << 1;
export const RAW_LAST = 1 << 2;
export const RAW_SAT = 1 << 3;
export const RAW_FLAG_NAMES: Record<number, string> = { 0: 'REPLAY', 1: 'GAP', 2: 'LAST', 3: 'SAT' };
/** Dieses Paket traegt keine Zeit. */
export const T_OFF_NONE = 0xff;
/** F9: Betrag ab 32700 gilt auf allen sechs Achsen als Anschlag. */
export const SAT_THRESHOLD = 32700;
/** Bis hier sind die Werte von t_us eindeutig, danach Ueberlauf (Kap. 4.4). */
export const T_US_MODULUS = 2 ** 32;
