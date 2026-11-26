from students import (
    get_valid_student_details,
    is_roll_registered,
    add_student
)

from fingerprint import (
    enroll_fingerprint,
    send_command,
    get_status,
    DUPLICATE_FINGERPRINT
)

from fingerprint_db import (
    get_sensor_used_ids,
    get_next_id
)

from buzzer import (
    success_sound,
    error_sound
)


# ==========================================
# STORE FINGERPRINT IN SENSOR
# ==========================================

def store_fingerprint(fingerprint_id, buffer_id=1):

    print("Storing fingerprint permanently...")

    params = (
        bytes([buffer_id])
        + fingerprint_id.to_bytes(2, "big")
    )

    response = send_command(
        b'\x06',
        params,
        timeout_ms=3000
    )

    status = get_status(response)

    if status == 0:

        print("Fingerprint stored successfully.")
        return True

    print("Fingerprint storage failed.")
    print("Sensor status:", status)

    if response:
        print("Response:", response.hex())

    return False


# ==========================================
# REGISTRATION PROCESS
# ==========================================

def registration_preview():
    """
    Triggered when button GP13 is pressed.
    1. Sends online registration alert to website -> top banner pops up on dashboard.
    2. Teacher clicks the banner, fills in student details, and submits form.
    3. Pico W polls the submitted job, illuminates the optical sensor, sounds buzzer, and captures fingerprint.
    4. Can be cancelled anytime by pressing GP13 to return to main menu!
    """
    from buttons import registration_button
    from api import (
        send_registration_request,
        get_pending_enrollment,
        send_heartbeat
    )
    import time

    print("\n[GP13 Pressed] Sending registration request to website...")
    sent = False
    try:
        sent = send_registration_request()
    except Exception as e:
        print("[GP13] Request error:", e)

    if sent:
        print("✅ Alert banner sent to website! Waiting for teacher to submit student form...")
        success_sound()
    else:
        print("⚠️ Warning: Could not reach website. Continuing to poll...")
        error_sound()

    print("Press GP13 anytime to cancel and return to menu.")

    start_wait = time.time()
    while time.time() - start_wait < 120:  # 2 minute timeout
        # Check cancellation button GP13
        if registration_button.value() == 0:
            time.sleep_ms(50)
            if registration_button.value() == 0:
                print("Registration cancelled by user. Returning to menu...")
                while registration_button.value() == 0:
                    time.sleep_ms(20)
                return False

        # Keep device online on website while waiting
        try:
            send_heartbeat()
        except Exception:
            pass

        # Check if teacher submitted student details on website
        job = None
        try:
            job = get_pending_enrollment()
        except Exception:
            pass

        if job and "id" in job:
            job_id = job["id"]
            name = job.get("student_name", "Student")
            roll_number = job.get("roll_number", "")
            print("\n" + "="*50)
            print(" [WEB ENROLLMENT] Form received for: {} ({})".format(name, roll_number))
            print("="*50)
            return register_from_web(job_id, name, roll_number)

        time.sleep_ms(400)

    print("Registration timed out waiting for form submission.")
    return False


# ==========================================
# REGISTRATION FROM WEBSITE (WEB ENROLLMENT)
# ==========================================

def register_from_web(job_id, name, roll_number):
    """
    Handle enrollment initiated by teacher on website.
    Updates website modal live with step progress.
    """
    from api import update_enrollment_job

    print("\n[Web Enrollment] Starting registration for: {} ({})".format(name, roll_number))

    def on_progress(msg):
        print("[Web Progress]", msg)
        update_enrollment_job(job_id, "in_progress", msg)

    on_progress("Device ready. Place finger on sensor...")

    fingerprint_id = get_next_id()
    if fingerprint_id is None:
        update_enrollment_job(job_id, "failed", "No available fingerprint slots on device.")
        error_sound()
        return False

    enrollment_result = enroll_fingerprint(fingerprint_id, progress_callback=on_progress)

    if enrollment_result == DUPLICATE_FINGERPRINT:
        update_enrollment_job(job_id, "failed", "Duplicate fingerprint detected. Already registered.")
        error_sound()
        return False

    if enrollment_result is not True:
        update_enrollment_job(job_id, "failed", "Fingerprint enrollment timed out or failed.")
        error_sound()
        return False

    update_enrollment_job(job_id, "in_progress", "Storing fingerprint in sensor...")
    if not store_fingerprint(fingerprint_id, 1):
        update_enrollment_job(job_id, "failed", "Could not store fingerprint template in sensor.")
        error_sound()
        return False

    try:
        add_student(fingerprint_id, name, roll_number)
    except Exception as e:
        print("Student CSV save error:", e)

    update_enrollment_job(
        job_id,
        "success",
        "Enrolled! Fingerprint ID {} assigned to {}.".format(fingerprint_id, name),
        fingerprint_id=fingerprint_id
    )

    print("\n[Web Enrollment] SUCCESS: {} (ID {})".format(name, fingerprint_id))
    success_sound()
    return True