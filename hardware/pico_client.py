"""
SOA Smart Attendance System — Raspberry Pi Pico W MicroPython Client
=====================================================================
File: pico_client.py  (upload as main.py on the Pico W for auto-start)
Run via Thonny: Tools → Interpreter → MicroPython (Raspberry Pi Pico)

Wiring:
  - R307 Fingerprint TX → Pico GP1 (UART0 RX)
  - R307 Fingerprint RX → Pico GP0 (UART0 TX)
  - R307 VCC → 3.3V or 5V
  - R307 GND → GND
  - Registration Button → GP14 + GND (internal pull-up, Active LOW)
  - Attendance Button   → GP15 + GND (internal pull-up, Active LOW)
  - Green LED (opt)     → GP16
  - Red LED (opt)       → GP17
  - Buzzer (opt)        → GP18

What this file does:
  1. Connects to Wi-Fi, registers with Django, runs heartbeat every 30 s.
  2. Attendance Button → fingerprint scan → POST to /api/hardware/attendance-scan/
  3. Registration Button → POST to /api/hardware/registration-request/
  4. Every 5 s polls /api/hardware/enrollment-jobs/pending/ for teacher-submitted enrollment.
  5. On pending job → 2-scan fingerprint enrollment → reports live progress to website.
  6. Heartbeat fires inside ALL long-running operations so device never shows OFFLINE.
"""

import network
import urequests
import ujson
import machine
import time
import utime
import gc

# ═══════════════════════════════════════════════════════════════════
#  CONFIGURATION  ← Edit these before uploading
# ═══════════════════════════════════════════════════════════════════
WIFI_SSID          = "k"
WIFI_PASSWORD      = "Arpit##11"
SERVER_URL         = "http://10.17.193.52:8000"   # Django PC IP:port

DEVICE_IDENTIFIER  = "RPi-001"
# The API key below is used ONLY for the very first heartbeat before registration.
# After register_device() succeeds, the key returned by the server is used.
_FALLBACK_API_KEY  = "demo-api-key-change-in-production-rpi001"

PIN_ATT_BTN        = 14   # GP14: Attendance Mode
PIN_REG_BTN        = 13   # GP13: Registration Mode
PIN_ATT_BTN_ALT    = 15   # GP15 (Optional alternate pin)
PIN_LED_GREEN      = 16
PIN_LED_RED        = 17
PIN_BUZZER         = 18

FINGERPRINT_BAUD   = 57600
HEARTBEAT_MS       = 30000   # 30 seconds
ENROLL_POLL_MS     = 5000    # check for web-enrollment jobs every 5 s
# ═══════════════════════════════════════════════════════════════════

# ── Runtime state ──────────────────────────────────────────────────
_device_api_key   = _FALLBACK_API_KEY   # updated after registration
last_hb_ticks     = 0
last_poll_ticks   = 0

# ── Hardware init ──────────────────────────────────────────────────
reg_btn     = machine.Pin(PIN_REG_BTN, machine.Pin.IN, machine.Pin.PULL_UP)
att_btn     = machine.Pin(PIN_ATT_BTN, machine.Pin.IN, machine.Pin.PULL_UP)
try:
    att_btn_alt = machine.Pin(PIN_ATT_BTN_ALT, machine.Pin.IN, machine.Pin.PULL_UP)
except Exception:
    att_btn_alt = None

try:
    led_green = machine.Pin(PIN_LED_GREEN, machine.Pin.OUT)
    led_red   = machine.Pin(PIN_LED_RED,   machine.Pin.OUT)
    HAS_LEDS  = True
except Exception:
    HAS_LEDS  = False

try:
    buzzer = machine.Pin(PIN_BUZZER, machine.Pin.OUT)
    HAS_BUZ = True
except Exception:
    HAS_BUZ = False

fp_uart = machine.UART(0, baudrate=FINGERPRINT_BAUD,
                       tx=machine.Pin(0), rx=machine.Pin(1))


# ── Indicators ─────────────────────────────────────────────────────
def set_leds(green=False, red=False):
    if HAS_LEDS:
        led_green.value(1 if green else 0)
        led_red.value(1 if red else 0)

def flash_led(green=False, red=False, duration_s=0.5):
    set_leds(green, red)
    time.sleep(duration_s)
    set_leds(False, False)

def beep(times=1, duration_ms=80):
    if not HAS_BUZ:
        return
    for _ in range(times):
        buzzer.value(1)
        time.sleep_ms(duration_ms)
        buzzer.value(0)
        time.sleep_ms(60)


# ── Wi-Fi ───────────────────────────────────────────────────────────
wlan = network.WLAN(network.STA_IF)

def connect_wifi():
    wlan.active(True)
    if wlan.isconnected():
        return True
    print("[WiFi] Connecting to '{}'...".format(WIFI_SSID))
    wlan.connect(WIFI_SSID, WIFI_PASSWORD)
    for _ in range(30):
        if wlan.isconnected():
            ip = wlan.ifconfig()[0]
            print("[WiFi] Connected! Pico IP:", ip)
            flash_led(green=True, duration_s=1)
            return True
        time.sleep(1)
        print(".", end="")
    print("\n[WiFi] Failed. Will retry next cycle.")
    flash_led(red=True, duration_s=1)
    return False

def ensure_wifi():
    if not wlan.isconnected():
        print("[WiFi] Dropped — reconnecting...")
        connect_wifi()

def get_rssi():
    try:
        return wlan.status('rssi')
    except Exception:
        return None


# ── HTTP helpers ────────────────────────────────────────────────────
def _headers():
    return {
        "Content-Type": "application/json",
        "X-Device-API-Key": _device_api_key,
    }

def http_post(endpoint, data):
    ensure_wifi()
    gc.collect()
    resp = None
    try:
        resp = urequests.post(
            SERVER_URL + endpoint,
            data=ujson.dumps(data),
            headers=_headers(),
            timeout=10,
        )
        sc = resp.status_code
        try:
            body = resp.json()
        except Exception:
            body = {}
        return sc in (200, 201), body, sc
    except Exception as e:
        print("[POST] {}: {}".format(endpoint, e))
        return False, None, 0
    finally:
        if resp:
            try: resp.close()
            except Exception: pass

def http_get(endpoint):
    ensure_wifi()
    gc.collect()
    resp = None
    try:
        resp = urequests.get(
            SERVER_URL + endpoint,
            headers=_headers(),
            timeout=10,
        )
        sc = resp.status_code
        try:
            body = resp.json()
        except Exception:
            body = None
        return sc, body
    except Exception as e:
        print("[GET] {}: {}".format(endpoint, e))
        return 0, None
    finally:
        if resp:
            try: resp.close()
            except Exception: pass

def http_patch(endpoint, data):
    ensure_wifi()
    gc.collect()
    resp = None
    try:
        resp = urequests.request(
            "PATCH",
            SERVER_URL + endpoint,
            data=ujson.dumps(data),
            headers=_headers(),
            timeout=10,
        )
        sc = resp.status_code
        try:
            body = resp.json()
        except Exception:
            body = {}
        return sc in (200, 201), body
    except Exception as e:
        print("[PATCH] {}: {}".format(endpoint, e))
        return False, None
    finally:
        if resp:
            try: resp.close()
            except Exception: pass


# ── Device registration & heartbeat ────────────────────────────────
def register_device():
    """Register (or reconnect) this device. Always saves the returned api_key."""
    global _device_api_key
    ok, body, sc = http_post("/api/hardware/device/register/", {
        "device_identifier": DEVICE_IDENTIFIER,
        "device_name": "Pico-W Attendance Terminal",
        "location": "Main Entrance",
    })
    if ok and body:
        # Server always returns api_key (fixed in views.py)
        returned_key = body.get("api_key", "")
        if returned_key and returned_key != "***hidden***":
            _device_api_key = returned_key
        print("[Device] {} | API key saved.".format(body.get("message", "OK")))
    else:
        print("[Device] Registration response {} — using fallback key.".format(sc))

def send_heartbeat():
    global last_hb_ticks
    ok, _, sc = http_post("/api/hardware/device/heartbeat/", {
        "wifi_signal": get_rssi(),
        "sensor_status": "ok",
        "firmware": "micropython-1.0",
    })
    last_hb_ticks = utime.ticks_ms()
    if ok:
        if HAS_LEDS:
            led_green.value(1); time.sleep_ms(40); led_green.value(0)
    else:
        print("[Heartbeat] Failed (HTTP {})".format(sc))

def check_keepalive():
    """Call inside any long-running loop to prevent going OFFLINE."""
    if utime.ticks_diff(utime.ticks_ms(), last_hb_ticks) >= HEARTBEAT_MS:
        send_heartbeat()


# ── R307 Fingerprint Sensor Protocol ───────────────────────────────
START_CODE = bytes([0xEF, 0x01])
ADDR_BYTES = bytes([0xFF, 0xFF, 0xFF, 0xFF])
PID_CMD    = 0x01

CMD_GENIMG   = 0x01
CMD_IMG2TZ   = 0x02
CMD_REGMODEL = 0x05
CMD_STORE    = 0x06
CMD_SEARCH   = 0x04
CMD_TEMPLCT  = 0x1D
CMD_LED_ON   = 0x12
CMD_AURA_LED = 0x35

def _calc_checksum(data):
    return sum(data) & 0xFFFF

def _fp_send(cmd, payload=b''):
    # Flush incoming buffer before sending
    while fp_uart.any():
        try: fp_uart.read()
        except Exception: break
    pkt_len = 3 + len(payload)   # 1 byte cmd + len(payload) + 2 bytes chk
    body = bytes([PID_CMD]) + pkt_len.to_bytes(2, 'big') + bytes([cmd]) + payload
    chk  = _calc_checksum(body)
    fp_uart.write(START_CODE + ADDR_BYTES + body + chk.to_bytes(2, 'big'))

def _fp_recv(timeout_ms=1500):
    deadline = utime.ticks_add(utime.ticks_ms(), timeout_ms)
    buf = bytearray()
    while utime.ticks_diff(deadline, utime.ticks_ms()) > 0:
        if fp_uart.any():
            chunk = fp_uart.read(fp_uart.any())
            if chunk:
                buf += chunk
            # Align to 0xEF 0x01 header
            idx = buf.find(b'\xef\x01')
            if idx != -1:
                if idx > 0:
                    buf = buf[idx:]
                if len(buf) >= 9:
                    pkg_len = int.from_bytes(buf[7:9], 'big')
                    total = 9 + pkg_len
                    if len(buf) >= total:
                        return buf[:total]
        time.sleep_ms(25)
    return None

def _fp_confirm(raw):
    return raw[9] if raw and len(raw) >= 10 else 0xFF

def fp_set_led(on=True):
    """Control the R307 optical sensor LED."""
    try:
        # Standard Aura LED (0x35): mode (3=ON, 4=OFF), speed=0, color=2 (blue), count=0
        mode = 0x03 if on else 0x04
        _fp_send(CMD_AURA_LED, bytes([mode, 0x00, 0x02, 0x00]))
        _fp_recv(timeout_ms=100)
    except Exception:
        pass

def fp_capture():
    _fp_send(CMD_GENIMG)
    return _fp_confirm(_fp_recv())

def fp_img2tz(buf_id=1):
    _fp_send(CMD_IMG2TZ, bytes([buf_id]))
    return _fp_confirm(_fp_recv())

def fp_reg_model():
    _fp_send(CMD_REGMODEL)
    return _fp_confirm(_fp_recv())

def fp_store(slot):
    _fp_send(CMD_STORE, bytes([0x01]) + slot.to_bytes(2, 'big'))
    return _fp_confirm(_fp_recv())

def fp_template_count():
    """Returns number of stored templates (= next free slot - 1)."""
    _fp_send(CMD_TEMPLCT)
    raw = _fp_recv()
    if raw and len(raw) >= 12 and raw[9] == 0:
        return int.from_bytes(raw[10:12], 'big')
    return 0

def fp_find_next_slot():
    """Find next available fingerprint storage slot (1-indexed)."""
    count = fp_template_count()
    return count + 1   # slot 1, 2, 3 …

def fp_search():
    """Search CharBuffer1 against all stored templates."""
    payload = bytes([0x01]) + (0).to_bytes(2, 'big') + (1000).to_bytes(2, 'big')
    _fp_send(CMD_SEARCH, payload)
    raw = _fp_recv(timeout_ms=2500)
    confirm = _fp_confirm(raw)
    if confirm == 0x00 and raw and len(raw) >= 14:
        fp_id = int.from_bytes(raw[10:12], 'big')
        score = int.from_bytes(raw[12:14], 'big')
        return 0x00, fp_id, score
    return confirm, None, None

def fp_init_test():
    """Verify sensor connection, testing 57600, 9600, and 115200 baud rates."""
    global fp_uart
    print("[Sensor] Testing connection on GP0 (TX) / GP1 (RX)...")
    for baud in (57600, 9600, 115200):
        try:
            fp_uart = machine.UART(0, baudrate=baud, tx=machine.Pin(0), rx=machine.Pin(1), timeout=200)
            time.sleep_ms(80)
            while fp_uart.any(): fp_uart.read()
            _fp_send(CMD_TEMPLCT)
            raw = _fp_recv(timeout_ms=600)
            if raw and len(raw) >= 12 and raw[9] == 0:
                count = int.from_bytes(raw[10:12], 'big')
                print("[Sensor] OK! Connected at {} baud. Stored fingerprints: {}".format(baud, count))
                fp_set_led(True)
                time.sleep_ms(300)
                fp_set_led(False)
                return True
        except Exception:
            pass
    print("⚠ [Sensor] No response. Verify: VCC -> 5V (VBUS Pin 40), GND -> GND, TX -> GP1, RX -> GP0")
    return False


# ── Attendance scan (Attendance Button) ────────────────────────────
def scan_and_identify():
    """Capture finger image and search stored database. Returns fp_id or None."""
    print("\n[Scan] Place finger on sensor...")
    set_leds(green=True)
    fp_set_led(True)

    # Wait up to ~8 seconds for finger placement
    captured = False
    for _ in range(25):
        check_keepalive()
        code = fp_capture()
        if code == 0x00:
            captured = True
            break
        elif code in (0x02, 0xFF):  # 0x02 = no finger, 0xFF = waiting/sensor initializing
            time.sleep_ms(300)
        else:
            time.sleep_ms(300)

    fp_set_led(False)
    set_leds(False, False)

    if not captured:
        print("[Scan] No finger detected or sensor timed out.")
        flash_led(red=True, duration_s=0.5)
        return None

    if fp_img2tz(1) != 0:
        print("[Scan] Could not extract fingerprint features. Retry with clean finger.")
        flash_led(red=True, duration_s=0.5)
        return None

    confirm, fp_id, score = fp_search()
    if confirm == 0:
        print("[Scan] Match found! Fingerprint ID={} Score={}".format(fp_id, score))
        flash_led(green=True, duration_s=0.5)
        beep(1, 100)
        return fp_id
    elif confirm == 0x09:
        print("[Scan] Fingerprint not registered in database.")
    else:
        print("[Scan] Not recognised (code 0x{:02X})".format(confirm))

    flash_led(red=True, duration_s=1)
    beep(2)
    return None


def handle_attendance_press():
    print("\n>>> Attendance Button <<<")
    beep(1, 40)
    fp_id = scan_and_identify()
    if fp_id is None:
        return

    event_id = "{}-{}".format(DEVICE_IDENTIFIER, utime.ticks_ms())
    ok, res, sc = http_post("/api/hardware/attendance-scan/", {
        "fingerprint_id": fp_id,
        "event_id": event_id,
    })
    if ok:
        t = res.get('type', '')
        name = res.get('student', 'Student')
        at = res.get('time', '')
        print("[Attendance] {} - {} at {}".format(t, name, at))
        flash_led(green=True, duration_s=1.5)
        beep(1, 100)
    else:
        msg = res.get('message', '') if res else ''
        print("[Attendance] Failed ({}): {}".format(sc, msg))
        flash_led(red=True, duration_s=1.5)
        beep(2, 80)


# ── Registration button ─────────────────────────────────────────────
def handle_registration_press():
    print("\n>>> Registration Button <<<")
    beep(1, 40)
    ok, body, sc = http_post("/api/hardware/registration-request/", {
        "request_type": "new_student",
    })
    if ok:
        rid = body.get("request_id", "?")
        print("[Registration] Queued on dashboard (ID: {})".format(str(rid)[:8]))
        flash_led(green=True, duration_s=2)
        beep(1, 120)
    else:
        print("[Registration] Failed ({}): {}".format(sc, body))
        flash_led(red=True, duration_s=1)
        beep(2, 80)


# ── Website-initiated enrollment ────────────────────────────────────
def _report(job_id, status_val, msg, fp_id=None):
    """PATCH enrollment job progress to Django — also pumps heartbeat."""
    payload = {"status": status_val, "progress_msg": msg}
    if fp_id is not None:
        payload["fingerprint_id"] = fp_id
    ok, _ = http_patch(
        "/api/hardware/enrollment-jobs/{}/update/".format(job_id), payload
    )
    check_keepalive()
    return ok


def run_enrollment_process(job_id):
    """
    2-scan fingerprint enrollment triggered by teacher on the website.
    Reports every step as a PATCH so the website shows live progress.
    """
    slot = fp_find_next_slot()
    print("[Enroll] Job {} → Sensor Slot {}".format(job_id, slot))
    set_leds(green=True)

    # ── SCAN 1 ──────────────────────────────────────────────────────
    _report(job_id, "in_progress", "STEP 1/4: Place finger on sensor for first scan...")
    fp_set_led(True)
    captured1 = False
    for _ in range(30):       # ~10 seconds to place finger
        check_keepalive()
        code = fp_capture()
        if code == 0x00:
            captured1 = True
            break
        elif code in (0x02, 0xFF):    # no finger yet or sensor waiting
            time.sleep_ms(300)
        else:
            time.sleep_ms(300)

    fp_set_led(False)
    if not captured1:
        _report(job_id, "failed", "First scan timed out — no finger detected. Try again.")
        set_leds(False, False); flash_led(red=True, duration_s=1)
        return

    if fp_img2tz(1) != 0:
        _report(job_id, "failed", "First scan: could not extract features. Clean sensor and retry.")
        set_leds(False, False); flash_led(red=True, duration_s=1)
        return

    beep(1, 60)
    _report(job_id, "in_progress", "STEP 2/4: Good! Remove finger now...")

    # Wait for removal
    for _ in range(25):
        check_keepalive()
        if fp_capture() in (0x02, 0xFF):   # 0x02 = no finger
            break
        time.sleep_ms(250)

    # ── SCAN 2 ──────────────────────────────────────────────────────
    _report(job_id, "in_progress", "STEP 3/4: Place the SAME finger again for second scan...")
    fp_set_led(True)
    captured2 = False
    for _ in range(30):
        check_keepalive()
        code = fp_capture()
        if code == 0x00:
            captured2 = True
            break
        elif code in (0x02, 0xFF):
            time.sleep_ms(300)
        else:
            time.sleep_ms(300)

    fp_set_led(False)
    if not captured2:
        _report(job_id, "failed", "Second scan timed out. Enrollment aborted.")
        set_leds(False, False); flash_led(red=True, duration_s=1)
        return

    if fp_img2tz(2) != 0:
        _report(job_id, "failed", "Second scan: feature extraction failed.")
        set_leds(False, False); flash_led(red=True, duration_s=1)
        return

    # ── MATCH & STORE ────────────────────────────────────────────────
    _report(job_id, "in_progress", "STEP 4/4: Verifying both scans match...")
    check_keepalive()

    if fp_reg_model() != 0:
        _report(job_id, "failed", "Scans do not match! Use the SAME finger. Please try again.")
        set_leds(False, False); flash_led(red=True, duration_s=1.5); beep(2, 100)
        return

    if fp_store(slot) != 0:
        _report(job_id, "failed", "Sensor storage error (slot {}). Try again.".format(slot))
        set_leds(False, False); flash_led(red=True, duration_s=1.5)
        return

    # ── SUCCESS ─────────────────────────────────────────────────────
    set_leds(False, False)
    flash_led(green=True, duration_s=1.5)
    beep(2, 60)
    _report(job_id, "success",
            "Enrolled! Fingerprint ID {} stored on sensor.".format(slot),
            fp_id=slot)
    print("[Enroll] SUCCESS — Sensor Slot {}".format(slot))


def check_for_web_enrollment():
    """Poll backend for teacher-submitted enrollment jobs (every 5 s)."""
    sc, job = http_get("/api/hardware/enrollment-jobs/pending/")
    if sc == 204 or not job or "id" not in job:
        return   # 204 = no pending jobs
    if sc == 200:
        job_id   = job["id"]
        name     = job.get("student_name", "Student")
        roll     = job.get("roll_number", "")
        print("\n[Enroll Request] Teacher enrolled: {} ({})".format(name, roll))
        run_enrollment_process(job_id)


# ── Main Loop ───────────────────────────────────────────────────────
def main():
    global last_hb_ticks, last_poll_ticks

    print("=" * 55)
    print("   SOA Smart Attendance — Pico W Terminal v1.2   ")
    print("=" * 55)

    connect_wifi()
    fp_init_test()
    register_device()   # saves api_key returned by server
    send_heartbeat()

    last_hb_ticks   = utime.ticks_ms()
    last_poll_ticks = utime.ticks_ms()

    reg_prev = 1
    att_prev = 1

    print("\n[Ready] Waiting for button press or web enrollment...\n")
    flash_led(green=True, duration_s=0.5)

    while True:
        try:
            now = utime.ticks_ms()

            # 1. Heartbeat
            if utime.ticks_diff(now, last_hb_ticks) >= HEARTBEAT_MS:
                send_heartbeat()

            # 2. Poll web enrollment jobs
            if utime.ticks_diff(now, last_poll_ticks) >= ENROLL_POLL_MS:
                check_for_web_enrollment()
                last_poll_ticks = utime.ticks_ms()

            # 3. Hardware buttons (active-low with internal pull-up)
            reg_val = reg_btn.value()
            att_val = att_btn.value() if att_btn_alt is None else (att_btn.value() and att_btn_alt.value())

            if reg_prev == 1 and reg_val == 0:
                time.sleep_ms(50)   # debounce
                if reg_btn.value() == 0:
                    handle_registration_press()

            if att_prev == 1 and att_val == 0:
                time.sleep_ms(50)   # debounce
                if att_btn.value() == 0:
                    handle_attendance_press()

            reg_prev = reg_val
            att_prev = att_val

            time.sleep_ms(80)

        except Exception as err:
            print("[Loop] Handled:", err)
            time.sleep(1)


if __name__ == "__main__":
    main()
