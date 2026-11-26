#!/usr/bin/env python3
"""
SOA Smart Attendance - Raspberry Pi Zero 2 W Client
----------------------------------------------------
Hardware: Raspberry Pi Zero 2 W + R307 Fingerprint Sensor + 2 Push Buttons
Wiring:
  - Fingerprint sensor TX -> Pi GPIO RX (GPIO 15)
  - Fingerprint sensor RX -> Pi GPIO TX (GPIO 14)
  - Registration button   -> GPIO 17 (with 10kΩ pull-up to 3.3V)
  - Attendance button     -> GPIO 27 (with 10kΩ pull-up to 3.3V)
"""

import time
import uuid
import json
import logging
import threading
import requests
from datetime import datetime
from queue import Queue, Empty

# ── Try importing hardware-specific libraries ──────────────────────────────
try:
    import RPi.GPIO as GPIO
    import serial
    from pyfingerprint.pyfingerprint import PyFingerprint
    HARDWARE_AVAILABLE = True
except ImportError:
    HARDWARE_AVAILABLE = False
    print("⚠  Hardware libraries not available — running in SIMULATION mode")

# ══════════════════════════════════════════════════════════════════════════
# CONFIG  (edit these)
# ══════════════════════════════════════════════════════════════════════════
BACKEND_URL   = "http://192.168.1.100:8000"   # Your Django server IP
API_KEY       = "demo-api-key-change-in-production-rpi001"
DEVICE_ID     = "RPi-001"
DEVICE_NAME   = "Main Entrance Scanner"

GPIO_REG_BTN  = 17   # Registration button pin
GPIO_ATT_BTN  = 27   # Attendance button pin

FP_PORT       = "/dev/ttyAMA0"
FP_BAUD       = 57600

HEARTBEAT_INTERVAL = 30   # seconds
RETRY_INTERVAL     = 10   # seconds for failed requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("SOA-Pi")
# ══════════════════════════════════════════════════════════════════════════


class OfflineQueue:
    """Persist undelivered events to disk and replay on reconnect."""
    PATH = "/tmp/soa_pending_events.json"

    def __init__(self):
        self._lock = threading.Lock()

    def push(self, event: dict):
        with self._lock:
            events = self._load()
            events.append(event)
            self._save(events)

    def flush(self) -> list:
        with self._lock:
            events = self._load()
            self._save([])
            return events

    def _load(self):
        try:
            with open(self.PATH) as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def _save(self, data):
        with open(self.PATH, "w") as f:
            json.dump(data, f)


class APIClient:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "X-Device-API-Key": API_KEY,
            "Content-Type": "application/json",
        })
        self.offline_queue = OfflineQueue()

    def _post(self, path, data, store_on_fail=False):
        url = f"{BACKEND_URL}/api/hardware{path}"
        try:
            resp = self.session.post(url, json=data, timeout=10)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            log.error(f"API error at {path}: {e}")
            if store_on_fail:
                data["_path"] = path
                self.offline_queue.push(data)
                log.info("Event saved to offline queue")
            return None

    def register_device(self):
        url = f"{BACKEND_URL}/api/hardware/device/register/"
        try:
            resp = requests.post(url, json={
                "device_identifier": DEVICE_ID,
                "device_name": DEVICE_NAME,
            }, timeout=10)
            resp.raise_for_status()
            log.info("Device registered successfully")
            return resp.json()
        except Exception as e:
            log.error(f"Device registration failed: {e}")
            return None

    def heartbeat(self, sensor_status="ok", wifi_signal=None):
        return self._post("/device/heartbeat/", {
            "sensor_status": sensor_status,
            "wifi_signal": wifi_signal,
        })

    def registration_request(self, request_id):
        return self._post("/registration-request/", {"request_id": request_id})

    def attendance_scan(self, fingerprint_id, event_id, timestamp):
        return self._post("/attendance-scan/", {
            "fingerprint_id": fingerprint_id,
            "event_id": event_id,
            "timestamp": timestamp,
        }, store_on_fail=True)

    def replay_offline(self):
        events = self.offline_queue.flush()
        if not events:
            return
        log.info(f"Replaying {len(events)} offline events...")
        for ev in events:
            path = ev.pop("_path", "/attendance-scan/")
            result = self._post(path, ev, store_on_fail=True)
            if not result:
                break
        log.info("Offline replay complete")


class FingerprintController:
    def __init__(self):
        self.sensor = None
        if HARDWARE_AVAILABLE:
            try:
                self.sensor = PyFingerprint(FP_PORT, FP_BAUD, 0xFFFFFFFF, 0x00000000)
                if not self.sensor.verifyPassword():
                    raise ValueError("Fingerprint sensor password mismatch")
                log.info(f"Fingerprint sensor ready. Stored templates: {self.sensor.getTemplateCount()}")
            except Exception as e:
                log.error(f"Fingerprint sensor init failed: {e}")
                self.sensor = None

    def is_ready(self):
        return self.sensor is not None

    def identify(self, timeout=10):
        """
        Wait for a finger, identify it.
        Returns fingerprint_id (int) on match, -1 if not found, None on timeout/error.
        """
        if not self.sensor:
            # Simulation: return a fake fingerprint_id
            log.info("[SIM] Simulating fingerprint scan — returning ID 1")
            time.sleep(1)
            return 1

        log.info("Place finger on sensor...")
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                if self.sensor.readImage():
                    self.sensor.convertImage(0x01)
                    result = self.sensor.searchTemplate()
                    position_number = result[0]
                    accuracy_score  = result[1]
                    if position_number == -1:
                        log.warning("Fingerprint not recognised")
                        return -1
                    log.info(f"Fingerprint matched: slot={position_number}, score={accuracy_score}")
                    return position_number
            except Exception as e:
                log.error(f"Fingerprint read error: {e}")
                return None
            time.sleep(0.1)
        log.warning("Fingerprint scan timed out")
        return None

    def enroll(self, slot=None):
        """
        Enroll a new fingerprint. Returns the slot number on success, None on failure.
        Only called during teacher-guided registration flow.
        """
        if not self.sensor:
            import random
            fake_slot = random.randint(50, 200)
            log.info(f"[SIM] Simulated enrollment in slot {fake_slot}")
            return fake_slot

        try:
            if slot is None:
                slot = self.sensor.getTemplateCount() + 1

            log.info("Enrollment step 1/2 — place finger")
            while not self.sensor.readImage():
                pass
            self.sensor.convertImage(0x01)

            log.info("Remove finger")
            time.sleep(2)

            log.info("Enrollment step 2/2 — place same finger again")
            while not self.sensor.readImage():
                pass
            self.sensor.convertImage(0x02)

            self.sensor.createTemplate()
            self.sensor.storeTemplate(slot)
            log.info(f"Fingerprint enrolled in slot {slot}")
            return slot
        except Exception as e:
            log.error(f"Enrollment failed: {e}")
            return None


class GPIOController:
    def __init__(self):
        self.callbacks = {}
        if HARDWARE_AVAILABLE:
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(GPIO_REG_BTN, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            GPIO.setup(GPIO_ATT_BTN, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            GPIO.add_event_detect(GPIO_REG_BTN, GPIO.FALLING, callback=self._on_reg_btn, bouncetime=2000)
            GPIO.add_event_detect(GPIO_ATT_BTN, GPIO.FALLING, callback=self._on_att_btn, bouncetime=500)
            log.info("GPIO buttons initialised")
        else:
            log.info("[SIM] GPIO not available — start simulation with keyboard input")

    def _on_reg_btn(self, channel):
        cb = self.callbacks.get("registration")
        if cb:
            threading.Thread(target=cb, daemon=True).start()

    def _on_att_btn(self, channel):
        cb = self.callbacks.get("attendance")
        if cb:
            threading.Thread(target=cb, daemon=True).start()

    def on_registration(self, fn):
        self.callbacks["registration"] = fn

    def on_attendance(self, fn):
        self.callbacks["attendance"] = fn

    def cleanup(self):
        if HARDWARE_AVAILABLE:
            GPIO.cleanup()


class AttendanceSystem:
    def __init__(self):
        self.api    = APIClient()
        self.fp     = FingerprintController()
        self.gpio   = GPIOController()
        self._busy  = threading.Lock()

        self.gpio.on_registration(self.handle_registration)
        self.gpio.on_attendance(self.handle_attendance)

    def start(self):
        log.info("╔══════════════════════════════════════╗")
        log.info("║  SOA Smart Attendance — Raspberry Pi ║")
        log.info("╚══════════════════════════════════════╝")

        # Register / reconnect with backend
        self.api.register_device()

        # Replay any queued events from previous offline period
        self.api.replay_offline()

        # Start heartbeat thread
        threading.Thread(target=self._heartbeat_loop, daemon=True).start()

        log.info("Ready. Waiting for button presses...")

        if not HARDWARE_AVAILABLE:
            self._simulation_loop()
        else:
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                log.info("Shutting down...")
            finally:
                self.gpio.cleanup()

    def _heartbeat_loop(self):
        while True:
            try:
                sensor_status = "ok" if self.fp.is_ready() else "error"
                result = self.api.heartbeat(sensor_status=sensor_status)
                if result:
                    self.api.replay_offline()
            except Exception as e:
                log.error(f"Heartbeat error: {e}")
            time.sleep(HEARTBEAT_INTERVAL)

    def handle_registration(self):
        if not self._busy.acquire(blocking=False):
            log.warning("Device busy — ignoring registration button")
            return
        try:
            request_id = str(uuid.uuid4())
            log.info(f"Registration button pressed → request_id={request_id}")
            result = self.api.registration_request(request_id)
            if result:
                log.info("Registration request sent to dashboard. Teacher will complete enrollment via web.")
            else:
                log.error("Failed to send registration request")
        finally:
            self._busy.release()

    def handle_attendance(self):
        if not self._busy.acquire(blocking=False):
            log.warning("Device busy — ignoring attendance button")
            return
        try:
            log.info("Attendance button pressed — scan fingerprint")
            fingerprint_id = self.fp.identify(timeout=10)

            if fingerprint_id is None:
                log.warning("No fingerprint captured")
                return

            if fingerprint_id == -1:
                log.warning("Fingerprint not recognised — sending unrecognized event")
                self.api.attendance_scan(
                    fingerprint_id=-1,
                    event_id=str(uuid.uuid4()),
                    timestamp=datetime.utcnow().isoformat() + "Z",
                )
                return

            event_id  = str(uuid.uuid4())
            timestamp = datetime.utcnow().isoformat() + "Z"
            log.info(f"Sending scan: fp_id={fingerprint_id}, event={event_id}")
            result = self.api.attendance_scan(fingerprint_id, event_id, timestamp)

            if result:
                status = result.get("status", "unknown")
                log.info(f"Scan result: {status} — {result.get('message', result.get('type', ''))}")
            else:
                log.warning("No response from backend — event queued for retry")
        finally:
            self._busy.release()

    # ── Keyboard simulation for development without hardware ─────────────
    def _simulation_loop(self):
        print("\n[SIMULATION MODE]")
        print("  r = Registration button")
        print("  a = Attendance button")
        print("  q = Quit\n")
        while True:
            try:
                key = input("> ").strip().lower()
                if key == 'r':
                    threading.Thread(target=self.handle_registration, daemon=True).start()
                elif key == 'a':
                    threading.Thread(target=self.handle_attendance, daemon=True).start()
                elif key == 'q':
                    break
            except (EOFError, KeyboardInterrupt):
                break
        log.info("Simulation ended")


if __name__ == "__main__":
    system = AttendanceSystem()
    system.start()
