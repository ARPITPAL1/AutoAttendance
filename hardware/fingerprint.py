
import time
from machine import UART, Pin

from config import (
    FP_UART_ID,
    FP_TX_PIN,
    FP_RX_PIN,
    FP_BAUDRATE
)


# ==================================================
# CONSTANTS
# ==================================================

DUPLICATE_FINGERPRINT = "DUPLICATE_FINGERPRINT"

NOT_REGISTERED = "NOT_REGISTERED"

NO_MATCH_STATUS = 0x09
NO_FINGER_STATUS = 0x02

HEADER = b'\xef\x01'
ADDRESS = b'\xff\xff\xff\xff'

ACK_PACKET = 0x07


# ==================================================
# UART SETUP
# ==================================================

uart = UART(
    FP_UART_ID,
    baudrate=FP_BAUDRATE,
    tx=Pin(FP_TX_PIN),
    rx=Pin(FP_RX_PIN)
)


# ==================================================
# PACKET CHECKSUM
# ==================================================

def checksum(data):
    return sum(data) & 0xFFFF


# ==================================================
# BUILD COMMAND PACKET
# ==================================================

def make_packet(command, params=b''):

    data = command + params
    length = len(data) + 2

    packet = (
        HEADER
        + ADDRESS
        + b'\x01'
        + length.to_bytes(2, 'big')
        + data
    )

    packet_checksum = checksum(packet[6:])

    packet += packet_checksum.to_bytes(2, 'big')

    return packet


# ==================================================
# VALIDATE PACKET
# ==================================================

def validate_packet(packet):

    if len(packet) < 12:
        return False

    if packet[0:2] != HEADER:
        return False

    if packet[2:6] != ADDRESS:
        return False

    packet_length = int.from_bytes(packet[7:9], 'big')

    if len(packet) != 9 + packet_length:
        return False

    received_checksum = int.from_bytes(packet[-2:], 'big')
    calculated_checksum = checksum(packet[6:-2])

    if received_checksum != calculated_checksum:
        return False

    return True


# ==================================================
# READ COMPLETE UART RESPONSE
# ==================================================

def read_response(timeout_ms=1000):

    response = bytearray()
    start = time.ticks_ms()

    while time.ticks_diff(
        time.ticks_ms(), start
    ) < timeout_ms:

        if uart.any():

            incoming = uart.read()

            if incoming:
                response.extend(incoming)

            # Synchronize packet header
            while len(response) >= 2 and response[0:2] != HEADER:
                response.pop(0)

            # Wait for complete packet header
            if len(response) >= 9:

                packet_length = int.from_bytes(
                    response[7:9], 'big'
                )

                # Reject unreasonable packet sizes
                if packet_length < 2 or packet_length > 512:
                    response.clear()
                    continue

                expected_length = 9 + packet_length

                # Complete packet received
                if len(response) >= expected_length:

                    packet = bytes(response[:expected_length])

                    if validate_packet(packet):
                        return packet

                    print("Invalid fingerprint packet checksum/header.")

                    response.clear()

        time.sleep_ms(5)

    if response:
        print("Incomplete fingerprint response:", response.hex())

    return b''


# ==================================================
# SEND COMMAND
# ==================================================

def send_command(command, params=b'', timeout_ms=1000):

    # Clear old/stale UART data
    while uart.any():
        uart.read()

    packet = make_packet(command, params)

    uart.write(packet)

    return read_response(timeout_ms)


# ==================================================
# GET SENSOR STATUS
# ==================================================

def get_status(response):

    if not validate_packet(response):
        return None

    if response[6] != ACK_PACKET:
        return None

    if len(response) < 12:
        return None

    return response[9]


# ==================================================
# SENSOR BACKLIGHT LED CONTROL
# ==================================================

def set_sensor_led(on=True):
    """Turn the optical sensor backlight LED on or off."""
    try:
        if on:
            # Aura LED: mode=3 (ON), speed=0, color=2 (blue), count=0
            send_command(b'\x35', bytes([0x03, 0x00, 0x02, 0x00]), timeout_ms=200)
            send_command(b'\x12', timeout_ms=200)
        else:
            send_command(b'\x35', bytes([0x04, 0x00, 0x02, 0x00]), timeout_ms=200)
            send_command(b'\x13', timeout_ms=200)
    except Exception:
        pass


# ==================================================
# CAPTURE FINGER IMAGE
# ==================================================

def capture_image():

    response = send_command(
        b'\x01',
        timeout_ms=1000
    )

    return get_status(response)


def capture_fingerprint():

    return capture_image() == 0


# ==================================================
# CONVERT IMAGE TO TEMPLATE
# ==================================================

def convert_fingerprint(buffer_id=1):

    response = send_command(
        b'\x02',
        bytes([buffer_id]),
        timeout_ms=1500
    )

    return get_status(response) == 0


# ==================================================
# SEARCH FINGERPRINT
# ==================================================

def search_fingerprint(buffer_id=1):

    params = (
        bytes([buffer_id])
        + b'\x00\x00\x03\xe8'
    )

    response = send_command(
        b'\x04',
        params,
        timeout_ms=2000
    )

    status = get_status(response)

    # Successful search
    if status == 0 and len(response) >= 16:

        fingerprint_id = int.from_bytes(
            response[10:12], 'big'
        )

        score = int.from_bytes(
            response[12:14], 'big'
        )

        return fingerprint_id, score

    # Fingerprint not registered
    if status == NO_MATCH_STATUS:

        print("Fingerprint is not registered.")

        return NOT_REGISTERED

    # Sensor or communication error
    print("Fingerprint search error.")
    print("Sensor status:", status)

    return None


# ==================================================
# SINGLE ATTENDANCE SCAN
# ==================================================

def scan_once():

    # Capture image
    if not capture_fingerprint():
        return None

    # Convert image to template
    if not convert_fingerprint(1):
        return None

    # Search database
    return search_fingerprint(1)


def scan_and_match():

    return scan_once()


# ==================================================
# REGISTRATION BUTTON GP13
# ==================================================

registration_button = Pin(
    13,
    Pin.IN,
    Pin.PULL_UP
)


def check_cancel():

    if registration_button.value() == 0:

        time.sleep_ms(50)

        if registration_button.value() == 0:

            print("Registration cancelled.")

            while registration_button.value() == 0:
                time.sleep_ms(20)

            return True

    return False


# ==================================================
# WAIT FOR FINGER
# ==================================================

def wait_for_finger(timeout_seconds=30):

    print("Place your finger on the sensor...")
    set_sensor_led(True)

    start = time.ticks_ms()

    try:
        while time.ticks_diff(
            time.ticks_ms(), start
        ) < timeout_seconds * 1000:

            if check_cancel():
                return False

            status = capture_image()

            if status == 0:
                print("Finger detected.")
                return True

            if status == NO_FINGER_STATUS:
                pass

            time.sleep_ms(150)

        print("Timeout: No finger detected.")
        return False
    finally:
        set_sensor_led(False)


# ==================================================
# WAIT FOR FINGER REMOVAL
# ==================================================

def wait_for_finger_removed(timeout_seconds=15):

    print("Remove your finger...")
    set_sensor_led(False)

    start = time.ticks_ms()

    while time.ticks_diff(
        time.ticks_ms(), start
    ) < timeout_seconds * 1000:

        if check_cancel():
            return False

        status = capture_image()

        if status == NO_FINGER_STATUS:

            print("Finger removed.")

            return True

        time.sleep_ms(200)

    print("Timeout waiting for finger removal.")

    return False


# ==================================================
# DUPLICATE FINGERPRINT CHECK
# ==================================================

def check_duplicate_fingerprint(buffer_id=1):

    print("Checking fingerprint against registered users...")

    params = (
        bytes([buffer_id])
        + b'\x00\x00\x03\xe8'
    )

    response = send_command(
        b'\x04',
        params,
        timeout_ms=2000
    )

    status = get_status(response)

    # Fingerprint match found
    if status == 0 and len(response) >= 16:

        fingerprint_id = int.from_bytes(
            response[10:12], 'big'
        )

        score = int.from_bytes(
            response[12:14], 'big'
        )

        print("Duplicate fingerprint detected!")
        print("Existing Fingerprint ID:", fingerprint_id)
        print("Matching score:", score)

        return fingerprint_id

    # No match found
    if status == NO_MATCH_STATUS:

        print("Fingerprint is not registered.")

        return None

    # Sensor or communication error
    print("Fingerprint search error.")
    print("Sensor status:", status)

    if response:
        print("Raw response:", response.hex())

    return False


# ==================================================
# ENROLL FINGERPRINT
# ==================================================

def enroll_fingerprint(fingerprint_id, progress_callback=None):

    MAX_ATTEMPTS = 3

    print("\n================================")
    print("   FINGERPRINT ENROLLMENT")
    print("================================")
    print("Assigned ID:", fingerprint_id)
    print("Maximum attempts:", MAX_ATTEMPTS)
    print("Press GP13 to cancel")
    print("================================")

    for attempt in range(1, MAX_ATTEMPTS + 1):

        print("\nEnrollment attempt", attempt, "of", MAX_ATTEMPTS)

        # FIRST SCAN
        if progress_callback:
            progress_callback("STEP 1/4: Place finger on sensor for first scan...")

        if not wait_for_finger(30):

            print("First scan cancelled or timed out.")

            return False

        if not convert_fingerprint(1):

            print("First fingerprint conversion failed.")

            return False

        print("First scan successful.")

        # CHECK FOR DUPLICATE

        duplicate_result = check_duplicate_fingerprint(1)

        if (
            duplicate_result is not None
            and duplicate_result is not False
        ):

            print("\nRegistration rejected.")
            print(
                "This finger belongs to existing ID:",
                duplicate_result
            )

            return DUPLICATE_FINGERPRINT

        if duplicate_result is False:

            print("\nCould not safely check for duplicates.")
            print("Enrollment stopped.")

            return False

        # REMOVE FIRST FINGER
        if progress_callback:
            progress_callback("STEP 2/4: First scan OK! Remove finger...")

        if not wait_for_finger_removed(15):

            print("Enrollment cancelled.")

            return False

        # SECOND SCAN
        if progress_callback:
            progress_callback("STEP 3/4: Place SAME finger again...")

        if not wait_for_finger(30):

            print("Second scan cancelled or timed out.")

            return False

        if not convert_fingerprint(2):

            print("Second fingerprint conversion failed.")

            return False

        print("Second scan successful.")

        # CREATE FINGERPRINT MODEL
        if progress_callback:
            progress_callback("STEP 4/4: Second scan OK! Creating model...")

        print("Creating fingerprint model...")

        response = send_command(
            b'\x05',
            timeout_ms=3000
        )

        status = get_status(response)

        if status == 0:

            print("Fingerprint model created successfully.")
            print("Enrollment preparation completed.")
            print("Model is ready for permanent storage.")

            return True

        # MODEL CREATION FAILED

        print("Fingerprint model creation failed!")
        print("Sensor status:", status)

        if response:
            print("Raw response:", response.hex())

        if attempt < MAX_ATTEMPTS:

            print("Retrying enrollment...")
            print("Please remove your finger.")

            if not wait_for_finger_removed(15):

                print("Retry cancelled.")

                return False

            time.sleep(1)

            print("Please try again with the same finger.")

        else:

            print("Maximum enrollment attempts reached.")
            print("Enrollment failed.")

            return False

    return False
