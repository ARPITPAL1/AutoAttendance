from machine import Pin
import time

from config import ATTENDANCE_BUTTON_PIN, REGISTRATION_BUTTON_PIN

attendance_button = Pin(ATTENDANCE_BUTTON_PIN, Pin.IN, Pin.PULL_UP)
registration_button = Pin(REGISTRATION_BUTTON_PIN, Pin.IN, Pin.PULL_UP)


def wait_for_mode(poll_callback=None):
    from api import send_heartbeat, get_pending_enrollment
    print("\n==============================")
    print(" FINGERPRINT ATTENDANCE SYSTEM")
    print("==============================")
    print("Press GP14: Attendance Mode")
    print("Press GP13: Registration Mode")
    print("Or enroll / test directly from website!")
    print("==============================")

    last_hb = time.time()
    last_poll = time.time()

    while True:
        now = time.time()
        # Keep device online on website
        if now - last_hb >= 25:
            last_hb = now
            try:
                send_heartbeat()
            except Exception:
                pass

        # Check for web enrollment or sensor test jobs
        if now - last_poll >= 3:
            last_poll = now
            try:
                job = get_pending_enrollment()
                if job and "id" in job:
                    return ("web_job", job)
            except Exception:
                pass

        if poll_callback:
            try:
                res = poll_callback()
                if res:
                    return res
            except Exception:
                pass

        if attendance_button.value() == 0:
            time.sleep_ms(50)  # Debounce
            if attendance_button.value() == 0:
                print("Attendance Mode selected")
                while attendance_button.value() == 0:
                    time.sleep_ms(20)
                return "attendance"

        if registration_button.value() == 0:
            time.sleep_ms(50)  # Debounce
            if registration_button.value() == 0:
                print("Registration Mode selected")
                while registration_button.value() == 0:
                    time.sleep_ms(20)
                return "registration"

        time.sleep_ms(30)