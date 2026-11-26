"""
SOA Smart Attendance System - Pico W API Client Module
------------------------------------------------------
Handles all HTTP communication between Pico W and Django REST backend:
  1. Device Registration & API Key Management
  2. Heartbeat (every 25-30s to keep device ONLINE)
  3. Real-time Attendance Synchronization (with offline fallback queue)
  4. Web Enrollment Job Polling and Progress Reporting
"""

import urequests
import ujson
import time
import os
import gc
from config import (
    SERVER_URL,
    DEVICE_IDENTIFIER,
    FALLBACK_API_KEY
)

KEY_FILE = "device_key.txt"
OFFLINE_ATTENDANCE_FILE = "offline_attendance.csv"

_current_api_key = FALLBACK_API_KEY


def _load_saved_key():
    global _current_api_key
    try:
        with open(KEY_FILE, "r") as f:
            k = f.read().strip()
            if k and len(k) >= 16:
                _current_api_key = k
    except Exception:
        pass


def _save_key(k):
    global _current_api_key
    _current_api_key = k
    try:
        with open(KEY_FILE, "w") as f:
            f.write(k)
    except Exception:
        pass


_load_saved_key()


def _get_headers():
    return {
        "Content-Type": "application/json",
        "X-Device-API-Key": _current_api_key
    }


def register_device():
    """Register device with Django. Always retrieves and saves API key."""
    url = SERVER_URL.rstrip('/') + "/api/hardware/device/register/"
    payload = {
        "device_identifier": DEVICE_IDENTIFIER,
        "device_name": "Pico-W Attendance Terminal",
        "location": "Main Entrance"
    }
    resp = None
    try:
        gc.collect()
        resp = urequests.post(url, data=ujson.dumps(payload), headers={"Content-Type": "application/json"})
        sc = resp.status_code
        if sc in (200, 201):
            data = resp.json()
            key = data.get("api_key")
            if key and key != "***hidden***":
                _save_key(key)
            print("[Device] Registered with Django (HTTP {}): {}".format(sc, data.get("message", "OK")))
            return True
        else:
            print("[Device] Registration returned HTTP", sc)
            return False
    except Exception as e:
        print("[Device] Registration error:", e)
        return False
    finally:
        if resp:
            try: resp.close()
            except Exception: pass
        gc.collect()


def send_heartbeat(wifi_rssi=None, sensor_status="ok", firmware="micropython-1.0"):
    """Send heartbeat to Django every 20-30s so the website shows ONLINE."""
    url = SERVER_URL.rstrip('/') + "/api/hardware/device/heartbeat/"
    payload = {
        "sensor_status": sensor_status,
        "firmware": firmware
    }
    if wifi_rssi is not None:
        payload["wifi_signal"] = wifi_rssi

    resp = None
    try:
        gc.collect()
        resp = urequests.post(url, data=ujson.dumps(payload), headers=_get_headers())
        sc = resp.status_code
        if sc == 200:
            return True
        elif sc == 401:
            print("[Heartbeat] 401 Unauthorized — Re-registering...")
            register_device()
            return False
        else:
            print("[Heartbeat] HTTP", sc)
            return False
    except Exception as e:
        print("[Heartbeat] Error:", e)
        return False
    finally:
        if resp:
            try: resp.close()
            except Exception: pass
        gc.collect()


def send_registration_request():
    """
    Notify Django dashboard that GP13 (Registration Button) was pressed.
    Triggers web notification so teachers can enroll a new student.
    """
    url = SERVER_URL.rstrip('/') + "/api/hardware/registration-request/"
    resp = None
    try:
        gc.collect()
        resp = urequests.post(url, data=ujson.dumps({}), headers=_get_headers())
        sc = resp.status_code
        if sc in (200, 201):
            print("[Cloud] Registration request sent to website! (HTTP {})".format(sc))
            return True
        elif sc == 401:
            print("[Cloud] 401 Unauthorized — Re-registering device...")
            register_device()
            return False
        else:
            print("[Cloud] Registration request returned HTTP", sc)
            return False
    except Exception as e:
        print("[Cloud] Registration request error:", e)
        return False
    finally:
        if resp:
            try: resp.close()
            except Exception: pass
        gc.collect()


def send_attendance(fingerprint_id, date, time_value, name=None, roll_number=None):
    """
    Send verified attendance scan to Django.
    If network is unavailable, queues record locally to offline_attendance.csv.
    """
    url = SERVER_URL.rstrip('/') + "/api/hardware/attendance-scan/"
    event_id = "PICO-{}-{}-{}".format(
        fingerprint_id,
        date.replace("-", ""),
        time_value.replace(":", "")
    )
    payload = {
        "fingerprint_id": int(fingerprint_id),
        "event_id": event_id,
        "date": date,
        "time": time_value,
        "timestamp": "{}T{}".format(date, time_value)
    }
    if name:
        payload["student_name"] = name
    if roll_number:
        payload["roll_number"] = roll_number

    resp = None
    try:
        gc.collect()
        resp = urequests.post(url, data=ujson.dumps(payload), headers=_get_headers())
        sc = resp.status_code
        if sc in (200, 201):
            res_data = resp.json()
            print("[API] Attendance synced with website! Status:", res_data.get("status", "ok"))
            return True
        else:
            print("[API] Attendance upload returned HTTP", sc)
            _queue_offline(fingerprint_id, date, time_value, name, roll_number)
            return False
    except Exception as e:
        print("[API] Attendance upload failed (network error):", e)
        _queue_offline(fingerprint_id, date, time_value, name, roll_number)
        return False
    finally:
        if resp:
            try: resp.close()
            except Exception: pass
        gc.collect()


def _queue_offline(fingerprint_id, date, time_value, name, roll_number):
    """Queue attendance to flash file for subsequent upload when server reachable."""
    try:
        with open(OFFLINE_ATTENDANCE_FILE, "a") as f:
            f.write("{},{},{},{},{}\n".format(
                fingerprint_id,
                name or "",
                roll_number or "",
                date,
                time_value
            ))
        print("[Offline] Queued attendance to local disk for retry.")
    except Exception as e:
        print("[Offline] Error saving pending scan:", e)


def flush_offline_attendance():
    """Flush pending attendance records when network is available."""
    try:
        os.stat(OFFLINE_ATTENDANCE_FILE)
    except OSError:
        return

    records = []
    try:
        with open(OFFLINE_ATTENDANCE_FILE, "r") as f:
            for line in f:
                parts = line.strip().split(",")
                if len(parts) >= 5:
                    records.append(parts)
    except Exception:
        return

    if not records:
        return

    print("[Offline] Resyncing {} queued attendance records...".format(len(records)))
    remaining = []
    for r in records:
        fp_id, name, roll, date_val, time_val = r[0], r[1], r[2], r[3], r[4]
        ok = send_attendance(fp_id, date_val, time_val, name, roll)
        if not ok:
            remaining.append(r)
        time.sleep_ms(200)

    try:
        if remaining:
            with open(OFFLINE_ATTENDANCE_FILE, "w") as f:
                for r in remaining:
                    f.write(",".join(r) + "\n")
        else:
            os.remove(OFFLINE_ATTENDANCE_FILE)
            print("[Offline] All queued records successfully synced!")
    except Exception:
        pass


def get_pending_enrollment():
    """Check if teacher submitted a student registration from website."""
    url = SERVER_URL.rstrip('/') + "/api/hardware/enrollment-jobs/pending/"
    resp = None
    try:
        gc.collect()
        resp = urequests.get(url, headers=_get_headers())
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


def update_enrollment_job(job_id, status, message, fingerprint_id=None):
    """Report progress and final status of fingerprint enrollment to website."""
    url = SERVER_URL.rstrip('/') + "/api/hardware/enrollment-jobs/{}/update/".format(job_id)
    payload = {
        "status": status,
        "progress_msg": message
    }
    if fingerprint_id is not None:
        payload["fingerprint_id"] = int(fingerprint_id)

    resp = None
    try:
        gc.collect()
        resp = urequests.post(url, data=ujson.dumps(payload), headers=_get_headers())
        sc = resp.status_code
        return sc in (200, 201)
    except Exception as e:
        print("[API] Enrollment report error:", e)
        return False
    finally:
        if resp:
            try: resp.close()
            except Exception: pass
        gc.collect()
