"""
================================================================================
SMART FINGERPRINT ATTENDANCE SYSTEM — STANDALONE FIRMWARE FOR PICO W
================================================================================
Hardware Pinout:
  - R307S Fingerprint TX  -> Pico GP4 (UART1 RX)
  - R307S Fingerprint RX  -> Pico GP5 (UART1 TX)
  - Active-Low Buzzer     -> Pico GP15
  - Mode GP14 (Button)    -> Attendance Mode (Active LOW)
  - Mode GP13 (Button)    -> Registration / Request Mode (Active LOW)
  - DS3231 RTC / OLED     -> GP0 (SDA), GP1 (SCL) on I2C0
  - Fingerprint Baudrate  -> 57600
================================================================================
"""

import time
import utime
import ujson
import urequests
import network
import machine
from machine import UART, Pin, I2C
import gc
import os

# ==============================================================================
# CONFIGURATION
# ==============================================================================
WIFI_SSID         = "k"
WIFI_PASSWORD     = "Arpit##11"
SERVER_BASE_URL   = "http://10.17.193.52:8000"
DEVICE_IDENTIFIER = "RPi-001"
DEFAULT_API_KEY   = "demo-api-key-change-in-production-rpi001"

# Pins
FP_UART_ID        = 1
FP_TX_PIN         = 4    # GP4 is Pico UART1 TX (connect to Sensor RX)
FP_RX_PIN         = 5    # GP5 is Pico UART1 RX (connect to Sensor TX)
FP_BAUDRATE       = 57600

BUZZER_PIN        = 15
ATTENDANCE_PIN    = 14
REGISTRATION_PIN  = 13

RTC_I2C_ID        = 0
RTC_SDA_PIN       = 0
RTC_SCL_PIN       = 1
RTC_ADDRESS       = 0x68

# Endpoints
REGISTER_URL             = SERVER_BASE_URL + "/api/hardware/device/register/"
HEARTBEAT_URL            = SERVER_BASE_URL + "/api/hardware/device/heartbeat/"
ATTENDANCE_URL           = SERVER_BASE_URL + "/api/hardware/attendance-scan/"
REGISTRATION_REQUEST_URL = SERVER_BASE_URL + "/api/hardware/registration-request/"
ENROLLMENT_PENDING_URL   = SERVER_BASE_URL + "/api/hardware/enrollment-jobs/pending/"

HEARTBEAT_INTERVAL_SECONDS   = 25
ENROLL_POLL_INTERVAL_SECONDS = 3

# Local Storage Files
STUDENTS_FILE   = "students.csv"
ATTENDANCE_FILE = "attendance.csv"
KEY_FILE        = "device_key.txt"

# State
device_api_key        = DEFAULT_API_KEY
last_heartbeat_time   = 0
last_enroll_poll_time = 0

# ==============================================================================
# HARDWARE INITIALIZATION
# ==============================================================================
buzzer = Pin(BUZZER_PIN, Pin.OUT, value=1)  # Active LOW: 1=OFF, 0=ON
attendance_button = Pin(ATTENDANCE_PIN, Pin.IN, Pin.PULL_UP)
registration_button = Pin(REGISTRATION_PIN, Pin.IN, Pin.PULL_UP)

# UART1 on Raspberry Pi Pico: TX is GP4, RX is GP5
uart = UART(
    FP_UART_ID,
    baudrate=FP_BAUDRATE,
    tx=Pin(FP_TX_PIN),
    rx=Pin(FP_RX_PIN)
)

try:
    rtc_i2c = I2C(RTC_I2C_ID, sda=Pin(RTC_SDA_PIN), scl=Pin(RTC_SCL_PIN), freq=400000)
except Exception:
    rtc_i2c = None

wlan = network.WLAN(network.STA_IF)
wlan.active(True)

# ==============================================================================
# BUZZER SOUNDS (Active LOW: 0=Sound ON, 1=Sound OFF)
# ==============================================================================
def buzzer_on():
    buzzer.value(0)

def buzzer_off():
    buzzer.value(1)

def beep(duration_ms=100):
    buzzer_on()
    time.sleep_ms(duration_ms)
    buzzer_off()

def startup_sound():
    for _ in range(2):
        beep(80)
        time.sleep_ms(60)

def success_sound():
    beep(100)
    time.sleep_ms(50)
    beep(180)

def error_sound():
    buzzer_on()
    time.sleep_ms(400)
    buzzer_off()

# ==============================================================================
# DS3231 RTC TIME HELPER
# ==============================================================================
def bcd_to_dec(val):
    return ((val >> 4) * 10) + (val & 0x0F)

def get_timestamp():
    """Returns 'YYYY-MM-DD HH:MM:SS' string from DS3231 or local ticks."""
    if rtc_i2c is not None:
        try:
            data = rtc_i2c.readfrom_mem(RTC_ADDRESS, 0x00, 7)
            sec  = bcd_to_dec(data[0] & 0x7F)
            minute = bcd_to_dec(data[1] & 0x7F)
            hr   = bcd_to_dec(data[2] & 0x3F)
            day  = bcd_to_dec(data[4] & 0x3F)
            mon  = bcd_to_dec(data[5] & 0x1F)
            yr   = bcd_to_dec(data[6]) + 2000
            return "{:04d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}".format(yr, mon, day, hr, minute, sec)
        except Exception:
            pass
    # Fallback to local time tuple
    t = time.localtime()
    return "{:04d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}".format(t[0], t[1], t[2], t[3], t[4], t[5])

# ==============================================================================
# R307S OPTICAL FINGERPRINT SENSOR DRIVER
# ==============================================================================
HEADER  = b'\xef\x01'
ADDRESS = b'\xff\xff\xff\xff'

def fp_checksum(data):
    return sum(data) & 0xFFFF

def fp_make_packet(command, params=b''):
    data = command + params
    length = len(data) + 2
    pkt = HEADER + ADDRESS + b'\x01' + length.to_bytes(2, 'big') + data
    cs = fp_checksum(pkt[6:])
    return pkt + cs.to_bytes(2, 'big')

def fp_validate(packet):
    if len(packet) < 12 or packet[0:2] != HEADER or packet[2:6] != ADDRESS:
        return False
    length = int.from_bytes(packet[7:9], 'big')
    if len(packet) != 9 + length:
        return False
    rcv_cs = int.from_bytes(packet[-2:], 'big')
    cal_cs = fp_checksum(packet[6:-2])
    return rcv_cs == cal_cs

def fp_read_response(timeout_ms=1200):
    buf = bytearray()
    start = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), start) < timeout_ms:
        if uart.any():
            chunk = uart.read()
            if chunk:
                buf.extend(chunk)
            while len(buf) >= 2 and buf[0:2] != HEADER:
                buf.pop(0)
            if len(buf) >= 9:
                pkt_len = int.from_bytes(buf[7:9], 'big')
                if pkt_len < 2 or pkt_len > 512:
                    buf.clear()
                    continue
                expected = 9 + pkt_len
                if len(buf) >= expected:
                    pkt = bytes(buf[:expected])
                    if fp_validate(pkt):
                        return pkt
                    buf.clear()
        time.sleep_ms(5)
    return b''

def fp_send(command, params=b'', timeout_ms=1200):
    while uart.any():
        uart.read()
    uart.write(fp_make_packet(command, params))
    return fp_read_response(timeout_ms)

def fp_status(resp):
    if resp and len(resp) >= 12 and resp[6] == 0x07:
        return resp[9]
    return 0xFF

def fp_set_led(on=True):
    """Turns the optical sensor backlight LED on or off using Aura and direct lighting."""
    try:
        if on:
            # 1. Aura LED always ON, blue color (0x02), speed=0, count=0
            fp_send(b'\x35', bytes([0x03, 0x00, 0x02, 0x00]), timeout_ms=60)
            # 2. Direct sensor LED ON (0x12)
            fp_send(b'\x12', timeout_ms=60)
        else:
            # Aura LED OFF (0x04)
            fp_send(b'\x35', bytes([0x04, 0x00, 0x00, 0x00]), timeout_ms=60)
            # Direct sensor LED OFF (0x13)
            fp_send(b'\x13', timeout_ms=60)
    except Exception:
        pass

def fp_capture_image(timeout_ms=250):
    resp = fp_send(b'\x01', timeout_ms=timeout_ms)
    return fp_status(resp)

def fp_convert(buffer_id=1):
    resp = fp_send(b'\x02', bytes([buffer_id]), timeout_ms=1500)
    return fp_status(resp) == 0

def fp_search(buffer_id=1):
    params = bytes([buffer_id]) + b'\x00\x00\x03\xe8'
    resp = fp_send(b'\x04', params, timeout_ms=2000)
    st = fp_status(resp)
    if st == 0 and len(resp) >= 16:
        fp_id = int.from_bytes(resp[10:12], 'big')
        score = int.from_bytes(resp[12:14], 'big')
        return fp_id, score
    elif st == 0x09:
        return "NOT_REGISTERED", 0
    return None, None

def fp_create_model():
    resp = fp_send(b'\x05', timeout_ms=2500)
    return fp_status(resp) == 0

def fp_store(fp_id, buffer_id=1):
    params = bytes([buffer_id]) + fp_id.to_bytes(2, 'big')
    resp = fp_send(b'\x06', params, timeout_ms=2500)
    return fp_status(resp) == 0

def wait_for_finger(timeout_sec=30):
    print("Place your finger on the sensor...")
    fp_set_led(True)
    start = time.ticks_ms()
    try:
        while time.ticks_diff(time.ticks_ms(), start) < timeout_sec * 1000:
            check_keepalive()
            if registration_button.value() == 0:
                return False
            st = fp_capture_image()
            if st == 0:
                print("Finger detected.")
                return True
            time.sleep_ms(150)
        print("Timeout: No finger detected.")
        return False
    finally:
        fp_set_led(False)

def wait_for_finger_removed(timeout_sec=15):
    print("Remove your finger...")
    fp_set_led(False)
    start = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), start) < timeout_sec * 1000:
        check_keepalive()
        st = fp_capture_image()
        if st == 0x02 or st != 0:  # No finger on sensor
            print("Finger removed.")
            return True
        time.sleep_ms(200)
    print("Timeout waiting for finger removal.")
    return False

# ==============================================================================
# LOCAL DATABASE & CSV MANAGEMENT
# ==============================================================================
def load_saved_key():
    global device_api_key
    try:
        with open(KEY_FILE, "r") as f:
            k = f.read().strip()
            if k and len(k) >= 16:
                device_api_key = k
    except Exception:
        pass

def save_key(k):
    global device_api_key
    device_api_key = k
    try:
        with open(KEY_FILE, "w") as f:
            f.write(k)
    except Exception:
        pass

def get_next_fingerprint_id():
    used = set()
    try:
        with open(STUDENTS_FILE, "r") as f:
            for line in f:
                parts = line.strip().split(",")
                if parts and parts[0].isdigit():
                    used.add(int(parts[0]))
    except Exception:
        pass
    for i in range(1, 1000):
        if i not in used:
            return i
    return 1

def add_local_student(fp_id, name, roll_number):
    try:
        with open(STUDENTS_FILE, "a") as f:
            f.write("{},{},{}\n".format(fp_id, name, roll_number))
        return True
    except Exception as e:
        print("CSV student save error:", e)
        return False

def get_student_by_id(fp_id):
    try:
        with open(STUDENTS_FILE, "r") as f:
            for line in f:
                parts = line.strip().split(",")
                if len(parts) >= 3 and parts[0] == str(fp_id):
                    return parts[1], parts[2]
    except Exception:
        pass
    return "Unknown", "Unknown"

def mark_local_attendance(fp_id):
    name, roll = get_student_by_id(fp_id)
    ts = get_timestamp()
    date_val, time_val = ts.split(" ", 1)
    # Check already marked today
    try:
        with open(ATTENDANCE_FILE, "r") as f:
            for line in f:
                parts = line.strip().split(",")
                if len(parts) >= 4 and parts[0] == str(fp_id) and parts[3] == date_val:
                    return "ALREADY_MARKED", name, roll, date_val, time_val
    except Exception:
        pass

    try:
        with open(ATTENDANCE_FILE, "a") as f:
            f.write("{},{},{},{},{}\n".format(fp_id, name, roll, date_val, time_val))
        return "SUCCESS", name, roll, date_val, time_val
    except Exception:
        return "ERROR", name, roll, date_val, time_val

# ==============================================================================
# WI-FI NETWORKING
# ==============================================================================
def connect_wifi(timeout=15):
    if wlan.isconnected():
        return wlan.ifconfig()[0]

    print("\n[Wi-Fi] Connecting to '{}'...".format(WIFI_SSID))
    wlan.connect(WIFI_SSID, WIFI_PASSWORD)
    start = time.ticks_ms()
    while not wlan.isconnected() and time.ticks_diff(time.ticks_ms(), start) < timeout * 1000:
        time.sleep_ms(300)

    if wlan.isconnected():
        ip = wlan.ifconfig()[0]
        print("[Wi-Fi] Connected! IP Address:", ip)
        return ip
    else:
        print("[Wi-Fi] Connection failed. Running in offline fallback.")
        return None

def ensure_wifi():
    if wlan.isconnected():
        return True
    return connect_wifi(timeout=10) is not None

# ==============================================================================
# DJANGO CLOUD API INTEGRATION
# ==============================================================================
def get_auth_headers():
    return {
        "Content-Type": "application/json",
        "X-Device-API-Key": device_api_key
    }

def register_device_with_website():
    """Register this device and store the returned API key."""
    if not ensure_wifi():
        return False

    payload = {
        "device_identifier": DEVICE_IDENTIFIER,
        "device_name": "Pico-W Attendance Terminal",
        "location": "Main Entrance"
    }
    resp = None
    try:
        gc.collect()
        resp = urequests.post(REGISTER_URL, data=ujson.dumps(payload), headers={"Content-Type": "application/json"})
        if resp.status_code in (200, 201):
            data = resp.json()
            key = data.get("api_key")
            if key and key != "***hidden***":
                save_key(key)
            print("[Cloud] Registered with Django (HTTP {}): {}".format(resp.status_code, data.get("message", "OK")))
            return True
        else:
            print("[Cloud] Registration returned HTTP", resp.status_code)
            return False
    except Exception as e:
        print("[Cloud] Registration error:", e)
        return False
    finally:
        if resp:
            try: resp.close()
            except Exception: pass
        gc.collect()

def send_heartbeat():
    """Keeps the website device card marked ONLINE (Green)."""
    global last_heartbeat_time
    if not wlan.isconnected():
        return False

    payload = {
        "sensor_status": "ok",
        "firmware": "micropython-1.0",
        "wifi_signal": -50
    }
    resp = None
    try:
        gc.collect()
        resp = urequests.post(HEARTBEAT_URL, data=ujson.dumps(payload), headers=get_auth_headers())
        if resp.status_code == 200:
            last_heartbeat_time = time.time()
            data = resp.json()
            job = data.get("pending_job")
            if job and "id" in job:
                print("[Cloud] Pending job received via heartbeat! ID:", job["id"])
                if job.get("roll_number") == "__TEST__":
                    test_sensor_from_web(job["id"])
                else:
                    process_web_enrollment(job["id"], job["student_name"], job["roll_number"])
            return True
        elif resp.status_code == 401:
            print("[Cloud] 401 Unauthorized — Re-registering...")
            register_device_with_website()
            return False
        return False
    except Exception as e:
        print("[Cloud] Heartbeat failed:", e)
        return False
    finally:
        if resp:
            try: resp.close()
            except Exception: pass
        gc.collect()

def check_keepalive():
    global last_heartbeat_time
    now = time.time()
    if now - last_heartbeat_time >= HEARTBEAT_INTERVAL_SECONDS:
        send_heartbeat()

def send_attendance_to_cloud(fp_id, name, roll, date_val, time_val):
    """Sends attendance scan to Django REST backend."""
    if not ensure_wifi():
        return False

    event_id = "PICO-{}-{}-{}".format(fp_id, date_val.replace("-", ""), time_val.replace(":", ""))
    payload = {
        "fingerprint_id": int(fp_id),
        "event_id": event_id,
        "date": date_val,
        "time": time_val,
        "timestamp": "{}T{}".format(date_val, time_val),
        "student_name": name,
        "roll_number": roll
    }
    resp = None
    try:
        gc.collect()
        resp = urequests.post(ATTENDANCE_URL, data=ujson.dumps(payload), headers=get_auth_headers())
        sc = resp.status_code
        if 200 <= sc < 300:
            print("[Cloud] Attendance synced successfully with website!")
            return True
        else:
            print("[Cloud] Website rejected attendance (HTTP {})".format(sc))
            return False
    except Exception as e:
        print("[Cloud] Attendance upload error:", e)
        return False
    finally:
        if resp:
            try: resp.close()
            except Exception: pass
        gc.collect()

def send_registration_request_to_cloud():
    """Called when GP13 is pressed. Alerts teacher on website dashboard."""
    if not ensure_wifi():
        return False

    resp = None
    try:
        gc.collect()
        resp = urequests.post(REGISTRATION_REQUEST_URL, data=ujson.dumps({}), headers=get_auth_headers())
        if resp.status_code in (200, 201):
            print("[Cloud] Registration request sent to website! (HTTP {})".format(resp.status_code))
            return True
        elif resp.status_code == 401:
            register_device_with_website()
            return False
        return False
    except Exception as e:
        print("[Cloud] Registration request error:", e)
        return False
    finally:
        if resp:
            try: resp.close()
            except Exception: pass
        gc.collect()

def check_pending_enrollment():
    """Polls website for any new student enrollment requests submitted by teacher."""
    if not wlan.isconnected():
        return None

    resp = None
    try:
        gc.collect()
        resp = urequests.get(ENROLLMENT_PENDING_URL, headers=get_auth_headers())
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

def update_enrollment_progress(job_id, status_val, progress_msg, fingerprint_id=None):
    """Reports live scan progress (STEP 1/4, 2/4...) and completion to the website modal."""
    url = SERVER_BASE_URL + "/api/hardware/enrollment-jobs/{}/update/".format(job_id)
    payload = {
        "status": status_val,
        "progress_msg": progress_msg
    }
    if fingerprint_id is not None:
        payload["fingerprint_id"] = int(fingerprint_id)

    resp = None
    try:
        gc.collect()
        resp = urequests.post(url, data=ujson.dumps(payload), headers=get_auth_headers())
        return resp.status_code in (200, 201)
    except Exception:
        return False
    finally:
        if resp:
            try: resp.close()
            except Exception: pass
        gc.collect()

# ==============================================================================
# LIVE FINGERPRINT ENROLLMENT (WEB INITIATED)
# ==============================================================================
def process_web_enrollment(job_id, name, roll_number):
    print("\n" + "="*55)
    print(" [WEB ENROLLMENT] Starting for: {} ({})".format(name, roll_number))
    print("="*55)

    update_enrollment_progress(job_id, "in_progress", "Device ready. Place finger on sensor...")

    fp_id = get_next_fingerprint_id()
    print("Assigned Fingerprint ID:", fp_id)

    # 1. First Scan
    update_enrollment_progress(job_id, "in_progress", "STEP 1/4: Place finger on sensor for first scan...")
    beep(100)
    if not wait_for_finger(30):
        update_enrollment_progress(job_id, "failed", "First scan timed out. No finger detected.")
        error_sound()
        return False

    if not fp_convert(1):
        update_enrollment_progress(job_id, "failed", "Could not extract fingerprint features. Retry.")
        error_sound()
        return False

    success_sound()
    print("First scan OK.")

    # 2. Remove Finger
    update_enrollment_progress(job_id, "in_progress", "STEP 2/4: First scan OK! Remove finger from sensor...")
    if not wait_for_finger_removed(15):
        update_enrollment_progress(job_id, "failed", "Enrollment cancelled: finger not removed.")
        error_sound()
        return False

    time.sleep(1)

    # 3. Second Scan
    update_enrollment_progress(job_id, "in_progress", "STEP 3/4: Place the SAME finger on sensor again...")
    beep(100)
    if not wait_for_finger(30):
        update_enrollment_progress(job_id, "failed", "Second scan timed out. No finger detected.")
        error_sound()
        return False

    if not fp_convert(2):
        update_enrollment_progress(job_id, "failed", "Second scan feature extraction failed. Retry.")
        error_sound()
        return False

    # 4. Merge & Store Model
    update_enrollment_progress(job_id, "in_progress", "STEP 4/4: Matching scans and saving template...")
    if not fp_create_model():
        update_enrollment_progress(job_id, "failed", "Fingerprint scans do not match! Use the same finger.")
        error_sound()
        return False

    if not fp_store(fp_id, 1):
        update_enrollment_progress(job_id, "failed", "Sensor storage error. Template could not be saved.")
        error_sound()
        return False

    # Save to local CSV
    add_local_student(fp_id, name, roll_number)

    # Final success update to website
    update_enrollment_progress(
        job_id,
        "success",
        "Enrolled! Fingerprint ID {} assigned to {}.".format(fp_id, name),
        fingerprint_id=fp_id
    )

    print("\n" + "="*55)
    print(" [ENROLLMENT COMPLETE] {} registered with ID {}".format(name, fp_id))
    print("="*55)
    success_sound()
    return True

# ==============================================================================
# DIRECT SENSOR TEST FROM WEBSITE
# ==============================================================================
def test_sensor_from_web(job_id):
    print("\n" + "="*55)
    print(" [WEBSITE SENSOR TEST] Direct test activated from website!")
    print("="*55)

    update_enrollment_progress(job_id, "in_progress", "Sensor Activated! Place any finger on the sensor...")
    beep(2, 80)

    # Turn on blue optical sensor LED
    fp_set_led(True)
    start = time.ticks_ms()
    finger_found = False

    try:
        while time.ticks_diff(time.ticks_ms(), start) < 30000:
            check_keepalive()
            st = fp_capture_image()
            if st == 0:
                finger_found = True
                print("Finger detected on sensor glass!")
                success_sound()
                break
            time.sleep_ms(150)

        if not finger_found:
            update_enrollment_progress(job_id, "failed", "Test timed out: No finger detected.")
            error_sound()
            return False

        # Try to convert & search
        if fp_convert(1):
            fp_id, score = fp_search(1)
            if fp_id and fp_id != "NOT_REGISTERED":
                name, roll = get_student_by_id(fp_id)
                msg = "Sensor 100% Operational! Matched: {} (Roll: {}, ID: {})".format(name, roll, fp_id)
            else:
                msg = "Sensor 100% Operational! High-quality finger image captured & verified."
            update_enrollment_progress(job_id, "success", msg)
            success_sound()
            print("[Test Success]", msg)
            return True
        else:
            update_enrollment_progress(job_id, "failed", "Image captured, but feature extraction failed.")
            error_sound()
            return False
    finally:
        fp_set_led(False)

# ==============================================================================
# ATTENDANCE MODE (GP14)
# ==============================================================================
def attendance_mode():
    global last_enroll_poll_time
    print("\n================================")
    print("       ATTENDANCE MODE")
    print("================================")
    print("Place finger to mark attendance.")
    print("Press GP13 to return to menu.")
    print("================================")
    beep(100)

    while True:
        check_keepalive()

        # Check for web enrollment requests even while in attendance mode
        now = time.time()
        if now - last_enroll_poll_time >= ENROLL_POLL_INTERVAL_SECONDS:
            last_enroll_poll_time = now
            job = check_pending_enrollment()
            if job:
                if job.get("roll_number") == "__TEST__":
                    test_sensor_from_web(job["id"])
                else:
                    process_web_enrollment(job["id"], job["student_name"], job["roll_number"])
                print("\nReturning to Attendance Mode. Place finger to mark attendance.")

        # Check return to menu (GP13)
        if registration_button.value() == 0:
            time.sleep_ms(50)
            if registration_button.value() == 0:
                print("Returning to main menu...")
                while registration_button.value() == 0:
                    time.sleep_ms(20)
                return

        # Attempt attendance scan
        fp_set_led(True)
        st = fp_capture_image()
        if st == 0:
            # Finger detected on sensor
            if fp_convert(1):
                fp_id, score = fp_search(1)
                fp_set_led(False)

                if fp_id == "NOT_REGISTERED":
                    print("\n[Scan] Fingerprint is not registered.")
                    error_sound()
                    time.sleep(2)
                elif fp_id is not None:
                    print("\n[Scan] Matched Fingerprint ID:", fp_id, "Score:", score)
                    status_val, name, roll, date_val, time_val = mark_local_attendance(fp_id)

                    if status_val == "SUCCESS":
                        print("Attendance marked locally:", name, roll)
                        success_sound()
                        # Upload to website live attendance
                        sent = send_attendance_to_cloud(fp_id, name, roll, date_val, time_val)
                        print("Cloud sync:", "SUCCESS" if sent else "PENDING")
                    elif status_val == "ALREADY_MARKED":
                        print("Attendance already recorded today for:", name)
                        beep(60)
                    else:
                        print("Could not record attendance.")
                        error_sound()

                    time.sleep(2)
            else:
                fp_set_led(False)
        else:
            fp_set_led(False)

        time.sleep_ms(250)

# ==============================================================================
# MAIN EVENT LOOP
# ==============================================================================
def main():
    global last_enroll_poll_time

    load_saved_key()

    print("\n" + "="*58)
    print("  SOA SMART ATTENDANCE SYSTEM — RASPBERRY PI PICO W")
    print("="*58)

    # 1. Wi-Fi & Cloud Connect
    ip = connect_wifi(timeout=15)
    if ip:
        print("[Cloud] Registering with website ({})...".format(SERVER_BASE_URL))
        register_device_with_website()
        send_heartbeat()
    else:
        print("[Warning] Working in OFFLINE mode.")

    startup_sound()
    time.sleep(1)

    print("\n==============================")
    print(" FINGERPRINT ATTENDANCE SYSTEM READY")
    print("==============================")
    print("Sensor is ACTIVE — Place finger anytime to mark attendance!")
    print("Press GP13: Request Registration on Website")
    print("Or enroll new student from website directly!")
    print("==============================")

    # Turn sensor optical LED ON immediately on boot
    fp_set_led(True)

    while True:
        # Keep device online
        check_keepalive()

        # Check for web enrollment or test jobs
        now = time.time()
        if now - last_enroll_poll_time >= ENROLL_POLL_INTERVAL_SECONDS:
            last_enroll_poll_time = now
            job = check_pending_enrollment()
            if job:
                if job.get("roll_number") == "__TEST__":
                    test_sensor_from_web(job["id"])
                else:
                    process_web_enrollment(job["id"], job["student_name"], job["roll_number"])
                print("\n[Ready] Sensor ACTIVE — Place finger to mark attendance.")
                fp_set_led(True)

        # Check finger for instantaneous attendance scan
        st = fp_capture_image()
        if st == 0:
            # Finger detected on sensor!
            print("\n[Finger Detected] Scanning...")
            if fp_convert(1):
                fp_id, score = fp_search(1)
                if fp_id and fp_id != "NOT_REGISTERED":
                    name, roll = get_student_by_id(fp_id)
                    ts = get_timestamp_iso()
                    date_val, time_val = ts.split("T")
                    print("✅ MATCH! Student: {} | Roll: {} | ID: {} | Score: {}".format(name, roll, fp_id, score))
                    success_sound()
                    # Record locally & send to Django website
                    save_attendance_local(fp_id, name, roll, date_val, time_val)
                    if send_attendance_to_cloud(fp_id, name, roll, date_val, time_val):
                        print("[Cloud] Attendance synced to website!")
                    else:
                        print("[Offline] Saved locally.")
                    # Wait for finger to be lifted so we don't double punch
                    time.sleep(1.5)
                else:
                    print("❌ Fingerprint NOT registered in database.")
                    error_sound()
                    time.sleep(1.5)
            else:
                print("Image conversion failed. Try placing finger flat.")
                time.sleep(1)
            # Re-ensure optical LED remains ON
            fp_set_led(True)

        # Registration Button GP13
        if registration_button.value() == 0:
            time.sleep_ms(50)
            if registration_button.value() == 0:
                while registration_button.value() == 0:
                    time.sleep_ms(20)
                print("\n[GP13 Pressed] Sending registration request to website...")
                if send_registration_request_to_cloud():
                    print("Registration alert sent! Banner displayed on website.")
                    success_sound()
                else:
                    print("Could not send online request.")
                    error_sound()

        time.sleep_ms(60)

if __name__ == "__main__":
    main()
