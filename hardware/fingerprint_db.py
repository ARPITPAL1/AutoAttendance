from fingerprint import send_command, get_status

# ==========================================
# CONFIGURATION
# ==========================================

MAX_FINGERPRINTS = 1000
DB_FILE = "students.csv"

PAGE_SIZE = 256
BITMAP_SIZE = 32
TOTAL_PAGES = 4


# ==========================================
# READ SENSOR MEMORY PAGE
# ==========================================

def read_sensor_page(page):

    if not isinstance(page, int) or page < 0 or page >= TOTAL_PAGES:
        print("Invalid fingerprint memory page:", page)
        return None

    try:

        response = send_command(
            b'\x1f',
            bytes([page]),
            timeout_ms=2000
        )

    except Exception as e:

        print("Sensor communication exception:", e)
        return None

    # Check for empty response
    if not response:

        print("No response from fingerprint sensor.")
        print("Page:", page)
        return None

    # Validate packet and extract status
    status = get_status(response)

    if status is None:

        print("Invalid sensor response packet.")
        print("Page:", page)
        print("Response length:", len(response))
        print("Raw response:", response.hex())

        return None

    if status != 0:

        print("Sensor page read failed.")
        print("Page:", page)
        print("Sensor status:", status)

        return None

    # Expected:
    # Header       6 bytes
    # Packet type  1 byte
    # Length       2 bytes
    # Status       1 byte
    # Bitmap      32 bytes
    # Checksum    2 bytes
    #
    # Total = 44 bytes

    expected_length = 44

    if len(response) != expected_length:

        print("Unexpected sensor page response length.")
        print("Expected:", expected_length)
        print("Received:", len(response))
        print("Raw response:", response.hex())

        return None

    # Extract the 32-byte fingerprint bitmap
    bitmap = response[10:42]

    if len(bitmap) != BITMAP_SIZE:

        print("Invalid fingerprint bitmap.")
        print("Page:", page)

        return None

    return bitmap


# ==========================================
# READ ALL USED FINGERPRINT IDS FROM SENSOR
# ==========================================

def get_sensor_used_ids():

    used_ids = []

    print("Reading fingerprint sensor memory...")

    for page in range(TOTAL_PAGES):

        bitmap = read_sensor_page(page)

        if bitmap is None:

            print("Sensor database could not be read!")
            return None

        for byte_index, value in enumerate(bitmap):

            for bit_index in range(8):

                if value & (1 << bit_index):

                    fingerprint_id = (
                        page * PAGE_SIZE
                        + byte_index * 8
                        + bit_index
                    )

                    # ID 0 is reserved.
                    # IDs 1 to 999 are allowed.
                    if 1 <= fingerprint_id < MAX_FINGERPRINTS:

                        used_ids.append(fingerprint_id)

    print("Sensor memory read successfully.")
    print("Registered IDs found:", len(used_ids))

    return sorted(set(used_ids))


# ==========================================
# READ IDS FROM STUDENTS CSV
# ==========================================

def get_csv_used_ids():

    used_ids = []

    try:

        with open(DB_FILE, "r") as file:

            next(file, None)

            for line in file:

                parts = line.strip().split(",")

                if len(parts) >= 3:

                    value = parts[0].strip()

                    if value.isdigit():

                        fingerprint_id = int(value)

                        if 1 <= fingerprint_id < MAX_FINGERPRINTS:

                            used_ids.append(fingerprint_id)

        return sorted(set(used_ids))

    except OSError as e:

        print("Student CSV read error:", e)

        # File may not exist yet
        return []


# ==========================================
# COMBINE SENSOR AND CSV IDS
# ==========================================

def get_used_ids():

    sensor_ids = get_sensor_used_ids()

    # Critical safety check
    if sensor_ids is None:

        print("Unable to read sensor database.")
        print("Fingerprint allocation aborted.")

        return None

    csv_ids = get_csv_used_ids()

    combined_ids = set(sensor_ids)
    combined_ids.update(csv_ids)

    return sorted(combined_ids)


# ==========================================
# GET NEXT AVAILABLE ID
# ==========================================

def get_next_id():

    used_ids = get_used_ids()

    if used_ids is None:
        return None

    used_set = set(used_ids)

    for fingerprint_id in range(1, MAX_FINGERPRINTS):

        if fingerprint_id not in used_set:

            print("Next available Fingerprint ID:", fingerprint_id)

            return fingerprint_id

    print("No fingerprint IDs available.")

    return None


# ==========================================
# CHECK IF ID IS ALREADY USED
# ==========================================

def is_id_used(fingerprint_id):

    fingerprint_id = int(fingerprint_id)

    used_ids = get_used_ids()

    # Fail-safe behavior
    if used_ids is None:

        print("Unable to verify ID usage.")
        return True

    return fingerprint_id in used_ids