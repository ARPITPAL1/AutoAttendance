"""
================================================================================
SMART FINGERPRINT ATTENDANCE SYSTEM — PICO W STANDALONE FIRMWARE
================================================================================
Hardware Pinout:
  R307S TX          -> GP5 (UART1 RX)
  R307S RX          -> GP4 (UART1 TX)
  UART Baudrate     -> 57600
  DS3231 RTC SDA    -> GP0 (I2C0)
  DS3231 RTC SCL    -> GP1 (I2C0), Address 0x68
  Attendance Btn    -> GP12 (Active LOW with internal PULL_UP)
  Registration Btn  -> GP13 (Active LOW with internal PULL_UP)
  Buzzer (GP15)     -> NOT USED
  OLED Display      -> NOT USED
================================================================================
"""

import time
import utime
import ujson
import urequests
import network
from machine import UART, Pin, I2C
import gc
import os

# ==============================================================================
# CONFIGURATION
# ==============================================================================
WIFI_SSID            = "k"
WIFI_PASSWORD        = "Arpit##11"
SERVER_URL           = "http://10.17.193.52:8000"
DEVICE_IDENTIFIER    = "RPi-001"
FALLBACK_API_KEY     = "demo-api-key-change-in-production-rpi001"

FP_UART_ID           = 1
FP_TX_PIN            = 4      # GP4 (UART1 TX) -> R307S RX
FP_RX_PIN            = 5      # GP5 (UART1 RX) -> R307S TX
FP_BAUDRATE          = 57600

ATTENDANCE_PIN       = 12     # GP12 — Attendance Trigger Button
REGISTRATION_PIN     = 13     # GP13 — Registration Request Button

RTC_I2C_ID           = 0
RTC_SDA_PIN          = 0
RTC_SCL_PIN          = 1
RTC_ADDRESS          = 0x68

HEARTBEAT_INTERVAL   = 20     # seconds
ENROLL_POLL_INTERVAL = 3      # seconds
MAX_FINGERPRINTS     = 1000

STUDENTS_FILE           = "students.csv"
ATTENDANCE_FILE         = "attendance.csv"
OFFLINE_ATTENDANCE_FILE = "offline_attendance.csv"
KEY_FILE                = "device_key.txt"

# ==============================================================================
# GLOBAL STATE
# ==============================================================================
_api_key             = FALLBACK_API_KEY
_last_heartbeat_time = 0
_last_enroll_poll    = 0
_sensor_ready        = False
_template_count      = 0
_students_cache      = {}     # {fp_id: (student_id, student_name, roll_number, department, created_at)}

# ==============================================================================
# HARDWARE INITIALIZATION (No Buzzer, No OLED)
# ==============================================================================
attendance_button   = Pin(ATTENDANCE_PIN, Pin.IN, Pin.PULL_UP)
registration_button = Pin(REGISTRATION_PIN, Pin.IN, Pin.PULL_UP)

uart = UART(
    FP_UART_ID,
    baudrate=FP_BAUDRATE,
    tx=Pin(FP_TX_PIN),
    rx=Pin(FP_RX_PIN)
)

try:
    rtc_i2c = I2C(RTC_I2C_ID, sda=Pin(RTC_SDA_PIN), scl=Pin(RTC_SCL_PIN), freq=100000)
except Exception:
    rtc_i2c = None

wlan = network.WLAN(network.STA_IF)
wlan.active(True)

# ==============================================================================
# DS3231 RTC TIMESTAMP
# ==============================================================================
def _bcd_to_dec(b):
    return ((b >> 4) * 10) + (b & 0x0F)

def get_timestamp():
    """
    Returns (timestamp_str 'YYYY-MM-DD HH:MM:SS', source_str).
    Uses DS3231 on I2C0 (0x68) with validity checks; falls back to utime.
    """
    try:
        if rtc_i2c:
            devs = rtc_i2c.scan()
            if RTC_ADDRESS in devs:
                data = rtc_i2c.readfrom_mem(RTC_ADDRESS, 0x00, 7)
                sec  = _bcd_to_dec(data[0] & 0x7F)
                mn   = _bcd_to_dec(data[1] & 0x7F)
                hr   = _bcd_to_dec(data[2] & 0x3F)
                day  = _bcd_to_dec(data[4] & 0x3F)
                mon  = _bcd_to_dec(data[5] & 0x1F)
                yr   = _bcd_to_dec(data[6]) + 2000
                if 2024 <= yr <= 2099 and 1 <= mon <= 12 and 1 <= day <= 31 and hr <= 23 and mn <= 59 and sec <= 59:
                    return "{:04d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}".format(
                        yr, mon, day, hr, mn, sec
                    ), "DS3231"
    except Exception:
        pass
    t = utime.localtime()
    return "{:04d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}".format(
        t[0], t[1], t[2], t[3], t[4], t[5]
    ), "RTC_FALLBACK"

# ==============================================================================
# R307S FINGERPRINT PROTOCOL
# ==============================================================================
_HEADER     = b'\xef\x01'
_ADDRESS    = b'\xff\xff\xff\xff'
_PID_CMD    = b'\x01'
_PID_ACK    = 0x07

_CODE_OK        = 0x00
_CODE_NO_FINGER = 0x02
_CODE_NO_MATCH  = 0x09

def _fp_checksum(data):
    return sum(data) & 0xFFFF

def _make_packet(command, params=b''):
    data   = command + params
    length = len(data) + 2
    pkt    = _HEADER + _ADDRESS + _PID_CMD + length.to_bytes(2, 'big') + data
    cs     = _fp_checksum(pkt[6:])
    return pkt + cs.to_bytes(2, 'big')

def _validate_packet(packet):
    if not packet or len(packet) < 12:
        return False
    if packet[0:2] != _HEADER or packet[2:6] != _ADDRESS:
        return False
    pkt_len = int.from_bytes(packet[7:9], 'big')
    if len(packet) != 9 + pkt_len:
        return False
    rcv_cs = int.from_bytes(packet[-2:], 'big')
    return rcv_cs == _fp_checksum(packet[6:-2])

def _flush_uart():
    while uart.any():
        uart.read()

def _read_response(timeout_ms=1000):
    response = bytearray()
    start    = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), start) < timeout_ms:
        if uart.any():
            incoming = uart.read()
            if incoming:
                response.extend(incoming)
            while len(response) >= 2 and response[0:2] != _HEADER:
                response.pop(0)
            if len(response) >= 9:
                pkt_len = int.from_bytes(response[7:9], 'big')
                if pkt_len < 2 or pkt_len > 512:
                    response.clear()
                    continue
                expected = 9 + pkt_len
                if len(response) >= expected:
                    pkt = bytes(response[:expected])
                    if _validate_packet(pkt):
                        return pkt
                    response.clear()
        time.sleep_ms(5)
    return b''

def fp_send(command, params=b'', timeout_ms=1000):
    _flush_uart()
    uart.write(_make_packet(command, params))
    return _read_response(timeout_ms)

def _get_status(response):
    if not _validate_packet(response):
        return None
    if response[6] != _PID_ACK:
        return None
    if len(response) < 12:
        return None
    return response[9]

# ==============================================================================
# R307S SENSOR OPERATIONS
# ==============================================================================
def fp_verify_password(pwd=b'\x00\x00\x00\x00'):
    resp = fp_send(b'\x13', pwd, timeout_ms=1000)
    return _get_status(resp) == _CODE_OK

def fp_get_template_count():
    resp = fp_send(b'\x1d', timeout_ms=1000)
    st   = _get_status(resp)
    if st == _CODE_OK and len(resp) >= 14:
        return int.from_bytes(resp[10:12], 'big')
    return -1

def fp_init_sensor():
    """Initialise R307S once at startup using verified commands (0x1D template count / 0x01 ping)."""
    global _sensor_ready, _template_count
    time.sleep_ms(300)  # Allow R307S module power-on settle time
    _flush_uart()

    cnt = -1
    for _ in range(3):
        cnt = fp_get_template_count()
        if cnt >= 0:
            break
        time.sleep_ms(150)

    if cnt < 0:
        # Fallback communication check with GenImg (0x01): 0x00 or 0x02 proves sensor is alive
        st = fp_capture_image()
        if st not in (_CODE_OK, _CODE_NO_FINGER):
            _sensor_ready = False
            return False
        cnt = 0

    _template_count = cnt

    # Try R307S LED ON once at startup and consume ACK cleanly
    for cmd, params in ((b'\x52', b''), (b'\x12', b''), (b'\x35', bytes([0x03, 0x00, 0x02, 0x00]))):
        resp = fp_send(cmd, params, timeout_ms=250)
        if _get_status(resp) == _CODE_OK:
            break
    _flush_uart()

    _sensor_ready = True
    return True

def fp_capture_image():
    resp = fp_send(b'\x01', timeout_ms=1000)
    return _get_status(resp)

def fp_convert(buffer_id=1):
    resp = fp_send(b'\x02', bytes([buffer_id]), timeout_ms=1500)
    return _get_status(resp) == _CODE_OK

def fp_search(buffer_id=1):
    """
    Search internal R307S flash for template in buffer_id.
    Returns:
      ("MATCH", fp_id, score)
      ("NOT_FOUND", None, 0)
      ("ERROR", None, status)
    """
    params = bytes([buffer_id]) + b'\x00\x00\x03\xe8'
    resp   = fp_send(b'\x04', params, timeout_ms=2000)
    st     = _get_status(resp)
    if st == _CODE_OK and len(resp) >= 16:
        fp_id = int.from_bytes(resp[10:12], 'big')
        score = int.from_bytes(resp[12:14], 'big')
        return "MATCH", fp_id, score
    if st == _CODE_NO_MATCH:
        return "NOT_FOUND", None, 0
    if st == _CODE_OK:
        return "ERROR", None, "0 (len={}, hex={})".format(len(resp), resp.hex())
    return "ERROR", None, st

def fp_create_model():
    resp = fp_send(b'\x05', timeout_ms=3000)
    return _get_status(resp) == _CODE_OK

def fp_store(fp_id, buffer_id=1):
    params = bytes([buffer_id]) + fp_id.to_bytes(2, 'big')
    resp   = fp_send(b'\x06', params, timeout_ms=3000)
    return _get_status(resp) == _CODE_OK

def fp_load_template(fp_id, buffer_id=1):
    params = bytes([buffer_id]) + fp_id.to_bytes(2, 'big')
    resp   = fp_send(b'\x07', params, timeout_ms=1500)
    return _get_status(resp) == _CODE_OK

def fp_delete_template(fp_id, count=1):
    params = fp_id.to_bytes(2, 'big') + count.to_bytes(2, 'big')
    resp   = fp_send(b'\x0c', params, timeout_ms=1500)
    return _get_status(resp) == _CODE_OK

def fp_read_index_page(page):
    if not (0 <= page <= 3):
        return None
    resp = fp_send(b'\x1f', bytes([page]), timeout_ms=2000)
    if _get_status(resp) == _CODE_OK and len(resp) == 44:
        return resp[10:42]
    return None

def fp_get_next_id(extra_used=None):
    used = set()
    if extra_used:
        for u in extra_used:
            try:
                used.add(int(u))
            except Exception:
                pass
    for page in range(4):
        bitmap = fp_read_index_page(page)
        if bitmap is None:
            used.update(_students_cache.keys())
            break
        for byte_idx, byte_val in enumerate(bitmap):
            for bit_idx in range(8):
                if byte_val & (1 << bit_idx):
                    slot = page * 256 + byte_idx * 8 + bit_idx
                    if 1 <= slot < MAX_FINGERPRINTS:
                        used.add(slot)
    used.update(_students_cache.keys())
    for slot in range(1, MAX_FINGERPRINTS):
        if slot not in used:
            return slot
    return None

def _wait_for_finger_removal(timeout_sec=15):
    """Silently wait until finger is lifted off the sensor."""
    start = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), start) < timeout_sec * 1000:
        _check_keepalive()
        st = fp_capture_image()
        if st == _CODE_NO_FINGER:
            return True
        time.sleep_ms(120)
    return False

# ==============================================================================
# SAFE CSV PARSING & LOCAL DATABASE (students.csv)
# ==============================================================================
def _csv_escape(val):
    s = str(val if val is not None else "")
    if "," in s or '"' in s or "\n" in s or "\r" in s:
        return '"' + s.replace('"', '""') + '"'
    return s

def _csv_parse_line(line):
    fields = []
    cur    = []
    in_q   = False
    i      = 0
    n      = len(line)
    while i < n:
        ch = line[i]
        if in_q:
            if ch == '"':
                if i + 1 < n and line[i + 1] == '"':
                    cur.append('"')
                    i += 1
                else:
                    in_q = False
            else:
                cur.append(ch)
        else:
            if ch == '"':
                in_q = True
            elif ch == ',':
                fields.append("".join(cur).strip())
                cur = []
            else:
                cur.append(ch)
        i += 1
    fields.append("".join(cur).strip())
    return fields

def _students_init():
    try:
        os.stat(STUDENTS_FILE)
    except OSError:
        with open(STUDENTS_FILE, "w") as f:
            f.write("fingerprint_id,student_id,student_name,roll_number,department,created_at\n")
            f.flush()

def load_students_csv():
    global _students_cache
    _students_init()
    cache = {}
    try:
        with open(STUDENTS_FILE, "r") as f:
            header = next(f, None)
            for line in f:
                raw = line.rstrip("\r\n")
                if not raw:
                    continue
                parts = _csv_parse_line(raw)
                if len(parts) >= 6 and parts[0].isdigit():
                    fp_id = int(parts[0])
                    cache[fp_id] = (parts[1], parts[2], parts[3], parts[4], parts[5])
                elif len(parts) >= 3 and parts[0].isdigit():
                    fp_id = int(parts[0])
                    cache[fp_id] = ("STU{:03d}".format(fp_id), parts[1], parts[2], "", "")
    except Exception as e:
        print("[DB] Error loading students.csv:", e)
    _students_cache = cache

def get_student_by_fp_id(fp_id):
    return _students_cache.get(int(fp_id))

def add_student_csv(fp_id, student_id, student_name, roll_number, department, created_at):
    _students_init()
    fp_id = int(fp_id)
    if fp_id in _students_cache:
        return False
    for existing in _students_cache.values():
        if existing[0] == student_id or existing[2] == roll_number:
            return False

    row = ",".join([
        _csv_escape(fp_id),
        _csv_escape(student_id),
        _csv_escape(student_name),
        _csv_escape(roll_number),
        _csv_escape(department),
        _csv_escape(created_at),
    ]) + "\n"

    try:
        with open(STUDENTS_FILE, "a") as f:
            f.write(row)
            f.flush()
    except Exception as e:
        print("[DB] CSV write error:", e)
        return False

    load_students_csv()
    return fp_id in _students_cache

# ==============================================================================
# LOCAL ATTENDANCE & OFFLINE QUEUE
# ==============================================================================
def _attendance_init():
    try:
        os.stat(ATTENDANCE_FILE)
    except OSError:
        with open(ATTENDANCE_FILE, "w") as f:
            f.write("fingerprint_id,student_id,student_name,roll_number,department,date,time,event_id,timestamp_source\n")
            f.flush()

def _already_marked_today(fp_id, today_str):
    _attendance_init()
    try:
        with open(ATTENDANCE_FILE, "r") as f:
            next(f, None)
            for line in f:
                parts = _csv_parse_line(line.rstrip("\r\n"))
                if len(parts) >= 6 and parts[0] == str(fp_id) and parts[5] == today_str:
                    return True
    except Exception:
        pass
    return False

def _save_attendance_local(fp_id, student_id, name, roll, dept, date_str, time_str, event_id, src):
    _attendance_init()
    row = ",".join([
        _csv_escape(fp_id),
        _csv_escape(student_id),
        _csv_escape(name),
        _csv_escape(roll),
        _csv_escape(dept),
        _csv_escape(date_str),
        _csv_escape(time_str),
        _csv_escape(event_id),
        _csv_escape(src),
    ]) + "\n"
    try:
        with open(ATTENDANCE_FILE, "a") as f:
            f.write(row)
            f.flush()
        return True
    except Exception as e:
        print("[Attendance] Local save error:", e)
        return False

def _queue_offline(fp_id, date_str, time_str, event_id):
    try:
        with open(OFFLINE_ATTENDANCE_FILE, "a") as f:
            f.write("{},{},{},{}\n".format(fp_id, date_str, time_str, event_id))
            f.flush()
    except Exception as e:
        print("[Offline] Queue error:", e)

# ==============================================================================
# WI-FI & DJANGO API
# ==============================================================================
def connect_wifi(timeout=15):
    if wlan.isconnected():
        return True
    wlan.connect(WIFI_SSID, WIFI_PASSWORD)
    start = time.ticks_ms()
    while not wlan.isconnected():
        if time.ticks_diff(time.ticks_ms(), start) >= timeout * 1000:
            return False
        time.sleep_ms(250)
    return True

def _load_key():
    global _api_key
    try:
        with open(KEY_FILE, "r") as f:
            k = f.read().strip()
            if k and len(k) >= 16:
                _api_key = k
    except Exception:
        pass

def _save_key(k):
    global _api_key
    _api_key = k
    try:
        with open(KEY_FILE, "w") as f:
            f.write(k)
    except Exception:
        pass

def _headers():
    return {
        "Content-Type": "application/json",
        "X-Device-API-Key": _api_key,
    }

def register_device():
    if not wlan.isconnected():
        return False
    url = SERVER_URL.rstrip("/") + "/api/hardware/device/register/"
    payload = {
        "device_identifier": DEVICE_IDENTIFIER,
        "device_name": "Pico-W Attendance Terminal",
        "location": "Main Entrance",
    }
    resp = None
    try:
        gc.collect()
        resp = urequests.post(url, data=ujson.dumps(payload), headers={"Content-Type": "application/json"})
        if resp.status_code in (200, 201):
            data = resp.json()
            key  = data.get("api_key")
            if key and key != "***hidden***":
                _save_key(key)
            return True
        return False
    except Exception as e:
        print("[Cloud] Register error:", e)
        return False
    finally:
        if resp:
            try: resp.close()
            except Exception: pass
        gc.collect()

def send_heartbeat():
    global _last_heartbeat_time
    if not wlan.isconnected():
        return False
    url = SERVER_URL.rstrip("/") + "/api/hardware/device/heartbeat/"
    payload = {
        "sensor_status": "ok" if _sensor_ready else "error",
        "firmware": "micropython-2.0",
        "template_count": _template_count,
        "wifi_signal": wlan.status("rssi") if hasattr(wlan, "status") else -50,
    }
    resp = None
    try:
        gc.collect()
        resp = urequests.post(url, data=ujson.dumps(payload), headers=_headers())
        if resp.status_code == 200:
            _last_heartbeat_time = time.time()
            return True
        elif resp.status_code == 401:
            register_device()
        return False
    except Exception:
        return False
    finally:
        if resp:
            try: resp.close()
            except Exception: pass
        gc.collect()

def _check_keepalive():
    global _last_heartbeat_time
    now = time.time()
    if now - _last_heartbeat_time >= HEARTBEAT_INTERVAL:
        _last_heartbeat_time = now
        if wlan.isconnected():
            send_heartbeat()

def send_attendance_cloud(fp_id, date_str, time_str, event_id):
    if not wlan.isconnected():
        return False
    url = SERVER_URL.rstrip("/") + "/api/hardware/attendance-scan/"
    payload = {
        "fingerprint_id": int(fp_id),
        "event_id": event_id,
        "date": date_str,
        "time": time_str,
        "timestamp": "{}T{}".format(date_str, time_str),
    }
    resp = None
    try:
        gc.collect()
        resp = urequests.post(url, data=ujson.dumps(payload), headers=_headers())
        return 200 <= resp.status_code < 300
    except Exception:
        return False
    finally:
        if resp:
            try: resp.close()
            except Exception: pass
        gc.collect()

def flush_offline_queue():
    if not wlan.isconnected():
        return
    try:
        os.stat(OFFLINE_ATTENDANCE_FILE)
    except OSError:
        return
    records = []
    try:
        with open(OFFLINE_ATTENDANCE_FILE, "r") as f:
            for line in f:
                parts = line.strip().split(",")
                if len(parts) >= 4:
                    records.append(parts)
    except Exception:
        return
    if not records:
        return

    remaining = []
    for r in records:
        if not send_attendance_cloud(r[0], r[1], r[2], r[3]):
            remaining.append(r)
        time.sleep_ms(100)
    try:
        if remaining:
            with open(OFFLINE_ATTENDANCE_FILE, "w") as f:
                for r in remaining:
                    f.write(",".join(r) + "\n")
        else:
            os.remove(OFFLINE_ATTENDANCE_FILE)
    except Exception:
        pass

def send_registration_request():
    if not wlan.isconnected():
        return False
    url = SERVER_URL.rstrip("/") + "/api/hardware/registration-request/"
    resp = None
    try:
        gc.collect()
        resp = urequests.post(url, data=ujson.dumps({}), headers=_headers())
        if resp.status_code in (200, 201):
            return True
        if resp.status_code == 401:
            register_device()
        return False
    except Exception:
        return False
    finally:
        if resp:
            try: resp.close()
            except Exception: pass
        gc.collect()

def get_pending_enrollment():
    if not wlan.isconnected():
        return None
    url = SERVER_URL.rstrip("/") + "/api/hardware/enrollment-jobs/pending/"
    resp = None
    try:
        gc.collect()
        resp = urequests.get(url, headers=_headers())
        if resp.status_code == 200:
            data = resp.json()
            if data and "id" in data:
                return data
        return None
    except Exception:
        return None
    finally:
        if resp:
            try: resp.close()
            except Exception: pass
        gc.collect()

def update_enrollment_job(job_id, status_val, message, fingerprint_id=None):
    if not wlan.isconnected():
        return False
    url = SERVER_URL.rstrip("/") + "/api/hardware/enrollment-jobs/{}/update/".format(job_id)
    payload = {"status": status_val, "progress_msg": message}
    if fingerprint_id is not None:
        payload["fingerprint_id"] = int(fingerprint_id)
    resp = None
    try:
        gc.collect()
        resp = urequests.post(url, data=ujson.dumps(payload), headers=_headers())
        return resp.status_code in (200, 201)
    except Exception:
        return False
    finally:
        if resp:
            try: resp.close()
            except Exception: pass
        gc.collect()

# ==============================================================================
# WEB-INITIATED FINGERPRINT ENROLLMENT & TEST
# ==============================================================================
def _wait_for_finger_enroll(timeout_sec=30):
    start = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), start) < timeout_sec * 1000:
        _check_keepalive()
        if registration_button.value() == 0:
            time.sleep_ms(50)
            if registration_button.value() == 0:
                while registration_button.value() == 0:
                    time.sleep_ms(20)
                return False
        if fp_capture_image() == _CODE_OK:
            return True
        time.sleep_ms(120)
    return False

def _run_sensor_test(job_id):
    update_enrollment_job(job_id, "in_progress", "Place any finger on sensor to test...")
    if not _wait_for_finger_enroll(30):
        update_enrollment_job(job_id, "failed", "Test timed out or cancelled.")
        return
    if not fp_convert(1):
        update_enrollment_job(job_id, "failed", "Image captured, but conversion failed.")
        _wait_for_finger_removal(10)
        return
    outcome, fp_id, score = fp_search(1)
    if outcome == "MATCH":
        msg = "Sensor operational! Matched FP ID {} (score {}).".format(fp_id, score)
        update_enrollment_job(job_id, "success", msg)
    elif outcome == "NOT_FOUND":
        update_enrollment_job(job_id, "success", "Sensor operational! Finger captured cleanly (unregistered).")
    else:
        update_enrollment_job(job_id, "failed", "Sensor search error: {}".format(score))
    _wait_for_finger_removal(10)

def _run_web_enrollment(job):
    global _template_count
    job_id      = job["id"]
    name        = job.get("student_name", "").strip()
    roll_number = job.get("roll_number", "").strip()
    dept        = job.get("department", "")
    student_id  = job.get("student_id_code", "")
    cloud_used  = job.get("used_fingerprint_ids", [])

    fp_id = fp_get_next_id(extra_used=cloud_used)
    if fp_id is None:
        update_enrollment_job(job_id, "failed", "No free fingerprint slots on sensor.")
        return

    for attempt in range(1, 4):
        update_enrollment_job(job_id, "in_progress", "STEP 1/4: Place finger on sensor (attempt {}/3)...".format(attempt))
        if not _wait_for_finger_enroll(30):
            update_enrollment_job(job_id, "failed", "First scan timed out or cancelled.")
            return

        if not fp_convert(1):
            update_enrollment_job(job_id, "failed", "Poor image quality. Place finger flat.")
            _wait_for_finger_removal(10)
            continue

        outcome, existing_id, _ = fp_search(1)
        if outcome == "MATCH":
            update_enrollment_job(job_id, "failed", "Duplicate fingerprint! Already registered as ID {}.".format(existing_id))
            _wait_for_finger_removal(10)
            return
        if outcome == "ERROR":
            update_enrollment_job(job_id, "failed", "Sensor error during duplicate check.")
            _wait_for_finger_removal(10)
            return

        update_enrollment_job(job_id, "in_progress", "STEP 2/4: Remove finger from sensor...")
        if not _wait_for_finger_removal(15):
            update_enrollment_job(job_id, "failed", "Finger not removed in time.")
            return

        update_enrollment_job(job_id, "in_progress", "STEP 3/4: Place the SAME finger again...")
        if not _wait_for_finger_enroll(30):
            update_enrollment_job(job_id, "failed", "Second scan timed out or cancelled.")
            return

        if not fp_convert(2):
            update_enrollment_job(job_id, "failed", "Second scan poor quality. Retrying...")
            _wait_for_finger_removal(10)
            continue

        update_enrollment_job(job_id, "in_progress", "STEP 4/4: Creating model and storing template...")
        if not fp_create_model():
            if attempt < 3:
                update_enrollment_job(job_id, "in_progress", "Scans did not match. Retrying...")
                _wait_for_finger_removal(10)
                continue
            update_enrollment_job(job_id, "failed", "Fingerprints did not match after 3 attempts.")
            _wait_for_finger_removal(10)
            return

        if not fp_store(fp_id, 1) or not fp_load_template(fp_id, 1):
            update_enrollment_job(job_id, "failed", "Failed to store/verify template in sensor flash.")
            _wait_for_finger_removal(10)
            return

        # Template is verified in sensor flash. Now update Django first; reconcile if DB fails.
        ts, _ = get_timestamp()
        ok = update_enrollment_job(
            job_id, "success",
            "Enrolled! Fingerprint ID {} assigned to {}.".format(fp_id, name),
            fingerprint_id=fp_id
        )
        if not ok:
            # Reconcile sensor flash so no orphan template remains
            fp_delete_template(fp_id)
            print("[Enroll] Backend save failed; rolled back sensor slot", fp_id)
            _wait_for_finger_removal(10)
            return

        if not student_id:
            student_id = "STU{:03d}".format(fp_id)
        add_student_csv(fp_id, student_id, name, roll_number, dept, ts)
        cnt = fp_get_template_count()
        if cnt >= 0:
            _template_count = cnt

        print("[Enroll] Success:", name, roll_number, "-> FP ID", fp_id)
        _wait_for_finger_removal(10)
        return

# ==============================================================================
# CONTINUOUS ATTENDANCE HANDLER
# ==============================================================================
def _handle_finger_scan():
    if not fp_convert(1):
        _wait_for_finger_removal(10)
        return

    outcome, fp_id, score = fp_search(1)

    if outcome == "NOT_FOUND":
        # Silent wait for finger removal; do not spam console
        _wait_for_finger_removal(10)
        return

    if outcome == "ERROR":
        print("[Sensor] Search error (status: {})".format(score))
        _wait_for_finger_removal(10)
        return

    # MATCH found
    student = get_student_by_fp_id(fp_id)
    if student is None:
        # Never mark attendance against unknown local mapping
        _wait_for_finger_removal(10)
        return

    student_id, name, roll, dept, _ = student
    ts, src = get_timestamp()
    date_str, time_str = ts.split(" ", 1)

    if _already_marked_today(fp_id, date_str):
        _wait_for_finger_removal(10)
        return

    event_id = "{}-{}-{}-{}".format(DEVICE_IDENTIFIER, fp_id, date_str.replace("-", ""), time_str.replace(":", ""))
    _save_attendance_local(fp_id, student_id, name, roll, dept, date_str, time_str, event_id, src)

    if send_attendance_cloud(fp_id, date_str, time_str, event_id):
        print("[Attendance] {} ({}) marked at {} [{}]".format(name, roll, time_str, src))
    else:
        _queue_offline(fp_id, date_str, time_str, event_id)
        print("[Attendance] {} ({}) queued offline [{}]".format(name, roll, time_str, src))

    _wait_for_finger_removal(15)

# ==============================================================================
# MAIN PROGRAM
# ==============================================================================
def main():
    global _last_enroll_poll

    _load_key()
    load_students_csv()

    print("\n=== SOA Smart Attendance Terminal ({}) ===".format(DEVICE_IDENTIFIER))

    if not fp_init_sensor():
        print("[ERROR] R307S sensor initialization failed. Check UART GP4/GP5 and power.")
    else:
        print("[Sensor] R307S ready. Stored templates:", _template_count)

    if connect_wifi(timeout=15):
        print("[Wi-Fi] Connected:", wlan.ifconfig()[0])
        register_device()
        send_heartbeat()
        flush_offline_queue()
    else:
        print("[Wi-Fi] Offline mode — local attendance active.")

    print("[Ready] Continuous attendance active. Press GP13 for registration request.")

    while True:
        try:
            _check_keepalive()

            # Poll for enrollment jobs every 3s
            now = time.time()
            if now - _last_enroll_poll >= ENROLL_POLL_INTERVAL:
                _last_enroll_poll = now
                flush_offline_queue()
                job = get_pending_enrollment()
                if job and "id" in job:
                    if job.get("roll_number") == "__TEST__":
                        _run_sensor_test(job["id"])
                    else:
                        _run_web_enrollment(job)

            # Continuous attendance detection
            if fp_capture_image() == _CODE_OK:
                _handle_finger_scan()

            # GP12 Attendance Trigger (debounced)
            if attendance_button.value() == 0:
                time.sleep_ms(50)
                if attendance_button.value() == 0:
                    while attendance_button.value() == 0:
                        time.sleep_ms(20)
                    print("[GP12] Place finger to mark attendance...")
                    start_att = time.ticks_ms()
                    while time.ticks_diff(time.ticks_ms(), start_att) < 10000:
                        _check_keepalive()
                        if fp_capture_image() == _CODE_OK:
                            _handle_finger_scan()
                            break
                        time.sleep_ms(80)

            # GP13 Registration Request (debounced)
            if registration_button.value() == 0:
                time.sleep_ms(50)
                if registration_button.value() == 0:
                    while registration_button.value() == 0:
                        time.sleep_ms(20)
                    if send_registration_request():
                        print("[GP13] Registration request sent to website.")
                    else:
                        print("[GP13] Could not send registration request (offline).")

            time.sleep_ms(50)
        except Exception as e:
            print("[Loop Error]", e)
            time.sleep_ms(500)


if __name__ == "__main__":
    main()
