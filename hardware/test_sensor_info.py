from machine import UART, Pin
import time

uart = UART(
    1,
    baudrate=57600,
    tx=Pin(4),
    rx=Pin(5)
)

ADDRESS = b'\xff\xff\xff\xff'
HEADER = b'\xef\x01'

def checksum(data):
    return sum(data) & 0xFFFF

def make_packet(command, params=b''):
    data = command + params
    length = len(data) + 2

    packet = (
        HEADER + ADDRESS + b'\x01' +
        length.to_bytes(2, 'big') + data
    )

    packet += checksum(packet[6:]).to_bytes(2, 'big')
    return packet

def read_response(timeout_ms=3000):
    response = bytearray()
    start = time.ticks_ms()

    while time.ticks_diff(time.ticks_ms(), start) < timeout_ms:
        if uart.any():
            response.extend(uart.read())

            if len(response) >= 9:
                packet_length = int.from_bytes(response[7:9], 'big')
                expected_length = 9 + packet_length

                if len(response) >= expected_length:
                    return bytes(response[:expected_length])

        time.sleep_ms(10)

    return bytes(response)

def send_command(command, params=b''):
    uart.read()
    uart.write(make_packet(command, params))
    return read_response()

print("Fingerprint sensor information test")

# Read system parameters
response = send_command(b'\x0f')

print("Raw response:", response)
print("Response length:", len(response))

if len(response) >= 12:
    print("Status code:", hex(response[9]))
    if response[9] == 0:
        print("System parameters read successfully!")
        print("Parameter data:", response[10:-2])
    else:
        print("Sensor returned an error.")
else:
    print("No valid response from sensor.")