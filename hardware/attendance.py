
import os

from rtc import get_timestamp
from students import get_student

ATTENDANCE_FILE = "attendance.csv"

# Return statuses
SUCCESS = "SUCCESS"
ALREADY_MARKED = "ALREADY_MARKED"
ERROR = "ERROR"


# ==========================================
# FILE CHECK
# ==========================================

def file_exists(filename):
    try:
        os.stat(filename)
        return True
    except OSError:
        return False


# ==========================================
# INITIALIZE ATTENDANCE DATABASE
# ==========================================

def initialize_file():

    if not file_exists(ATTENDANCE_FILE):

        with open(ATTENDANCE_FILE, "w") as file:
            file.write("Fingerprint_ID,Name,Roll_Number,Date,Time\n")
            file.flush()


# ==========================================
# CHECK DUPLICATE ATTENDANCE
# ==========================================

def already_marked(fingerprint_id, today):

    initialize_file()

    with open(ATTENDANCE_FILE, "r") as file:

        next(file, None)

        for line in file:

            parts = line.strip().split(",")

            if len(parts) >= 5:

                stored_id = parts[0].strip()
                stored_date = parts[3].strip()

                if (
                    stored_id == str(fingerprint_id)
                    and stored_date == today
                ):
                    return True

    return False


# ==========================================
# VERIFY SAVED ATTENDANCE
# ==========================================

def verify_attendance(fingerprint_id, date, time_value):

    initialize_file()

    with open(ATTENDANCE_FILE, "r") as file:

        next(file, None)

        for line in file:

            parts = line.strip().split(",")

            if len(parts) >= 5:

                if (
                    parts[0].strip() == str(fingerprint_id)
                    and parts[3].strip() == date
                    and parts[4].strip() == time_value
                ):
                    return True

    return False


# ==========================================
# MARK ATTENDANCE
# ==========================================

def mark_attendance(fingerprint_id):

    initialize_file()

    # Get student details

    student = get_student(fingerprint_id)

    if student is None:

        print("ERROR: Student details not found!")
        return ERROR, None, None

    name, roll_number = student

    # Get RTC timestamp

    try:

        timestamp = get_timestamp()
        date_part, time_part = timestamp.split(" ", 1)

    except Exception as e:

        print("RTC error:", e)
        return ERROR, name, roll_number

    # Check duplicate attendance

    try:

        if already_marked(fingerprint_id, date_part):

            print("Attendance already recorded today.")
            print("Student:", name)
            print("Roll Number:", roll_number)

            return ALREADY_MARKED, name, roll_number

    except Exception as e:

        print("Attendance database read error:", e)
        return ERROR, name, roll_number

    # Save attendance record

    try:

        with open(ATTENDANCE_FILE, "a") as file:

            file.write("{},{},{},{},{}\n".format(
                fingerprint_id,
                name,
                roll_number,
                date_part,
                time_part
            ))

            file.flush()

    except Exception as e:

        print("Attendance file write error:", e)
        return ERROR, name, roll_number

    # Verify saved record

    try:

        verified = verify_attendance(
            fingerprint_id,
            date_part,
            time_part
        )

    except Exception as e:

        print("Attendance verification read error:", e)
        return ERROR, name, roll_number

    if not verified:

        print("ERROR: Attendance verification failed!")
        return ERROR, name, roll_number

    # Successful attendance

    print("\nAttendance recorded successfully!")
    print("------------------------------")
    print("Student:", name)
    print("Roll Number:", roll_number)
    print("Fingerprint ID:", fingerprint_id)
    print("Date:", date_part)
    print("Time:", time_part)
    print("------------------------------")

    # Sync with Django Website Backend
    try:
        from api import send_attendance
        send_attendance(fingerprint_id, date_part, time_part, name, roll_number)
    except Exception as e:
        print("[Sync] Cloud sync skipped:", e)

    return SUCCESS, name, roll_number


# ==========================================
# GET ALL ATTENDANCE RECORDS
# ==========================================

def get_attendance_records():

    initialize_file()

    with open(ATTENDANCE_FILE, "r") as file:
        return file.read()
