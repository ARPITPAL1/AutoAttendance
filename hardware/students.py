
import os
from fingerprint_db import get_next_id

STUDENT_FILE = "students.csv"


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
# INITIALIZE STUDENT CSV
# ==========================================

def initialize_students_file():
    if not file_exists(STUDENT_FILE):
        with open(STUDENT_FILE, "w") as file:
            file.write("Fingerprint_ID,Name,Roll_Number\n")
            file.flush()


# ==========================================
# READ STUDENT DATABASE
# ==========================================

def read_students():
    initialize_students_file()
    students = []

    with open(STUDENT_FILE, "r") as file:
        next(file, None)

        for line in file:
            parts = line.strip().split(",")

            if len(parts) >= 3:
                fingerprint_id = parts[0].strip()
                name = parts[1].strip()
                roll_number = parts[2].strip()

                if fingerprint_id.isdigit():
                    students.append(
                        (int(fingerprint_id), name, roll_number)
                    )

    return students


# ==========================================
# CHECK FINGERPRINT ID
# ==========================================

def is_student_registered(fingerprint_id):
    for student in read_students():
        if student[0] == int(fingerprint_id):
            return True
    return False


# ==========================================
# CHECK ROLL NUMBER
# ==========================================

def is_roll_registered(roll_number):
    roll_number = str(roll_number).strip()

    for student in read_students():
        if student[2] == roll_number:
            return True

    return False


# ==========================================
# VALIDATE STUDENT INPUT
# ==========================================

def get_valid_student_details():
    while True:
        name = input("Enter student name: ").strip()
        roll_number = input("Enter roll number: ").strip()

        if not name or not roll_number:
            print("Error: Both fields are required.")
            continue

        if "," in name or "," in roll_number:
            print("Error: Commas are not allowed.")
            continue

        return name, roll_number


# ==========================================
# ADD STUDENT TO CSV + VERIFY
# ==========================================

def add_student(fingerprint_id, name, roll_number):
    initialize_students_file()

    fingerprint_id = int(fingerprint_id)
    name = name.strip()
    roll_number = roll_number.strip()

    if not name or not roll_number:
        print("Error: Name and roll number are required!")
        return False

    if "," in name or "," in roll_number:
        print("Error: Commas are not allowed!")
        return False

    if is_student_registered(fingerprint_id):
        print("Error: Fingerprint ID already registered!")
        return False

    if is_roll_registered(roll_number):
        print("Error: Roll number already registered!")
        return False

    # Write record
    try:
        with open(STUDENT_FILE, "a") as file:
            file.write("{},{},{}\n".format(
                fingerprint_id,
                name,
                roll_number
            ))
            file.flush()

    except Exception as e:
        print("CSV write error:", e)
        return False

    # Verify the record was actually saved
    saved_student = get_student(fingerprint_id)

    if saved_student == (name, roll_number):
        print("Student saved and verified successfully!")
        return True

    print("ERROR: Student record verification failed!")
    return False


# ==========================================
# GET STUDENT DETAILS BY FINGERPRINT ID
# ==========================================

def get_student(fingerprint_id):
    fingerprint_id = int(fingerprint_id)

    for student in read_students():
        if student[0] == fingerprint_id:
            return student[1], student[2]

    return None


# ==========================================
# GET ALL STUDENTS
# ==========================================

def get_all_students():
    initialize_students_file()

    with open(STUDENT_FILE, "r") as file:
        return file.read()


# ==========================================
# GET NEXT FINGERPRINT ID
# ==========================================

def get_next_student_id():
    return get_next_id()
