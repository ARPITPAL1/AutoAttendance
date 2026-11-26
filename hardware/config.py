# ==========================================
# IoT FINGERPRINT ATTENDANCE SYSTEM
# Raspberry Pi Pico W - Configuration
# ==========================================

# Fingerprint Sensor (R307S)
FP_UART_ID = 1
FP_TX_PIN = 4
FP_RX_PIN = 5
FP_BAUDRATE = 57600

# Buzzer (Active LOW)
BUZZER_PIN = 15

# RTC (DS3231)
RTC_I2C_ID = 0
RTC_SDA_PIN = 0
RTC_SCL_PIN = 1
RTC_ADDRESS = 0x68

# Mode Selection Buttons
ATTENDANCE_BUTTON_PIN = 14
REGISTRATION_BUTTON_PIN = 13

# Attendance Settings
SCAN_DELAY = 0.3
FINGER_REMOVE_DELAY = 2

# Fingerprint Settings
FP_BUFFER_ID = 1
FP_SEARCH_START_ID = 0
FP_SEARCH_END_ID = 1000

# Backend API Configuration
SERVER_URL = "http://10.17.193.52:8000"
DEVICE_IDENTIFIER = "RPi-001"
FALLBACK_API_KEY = "demo-api-key-change-in-production-rpi001"
HEARTBEAT_INTERVAL_SEC = 25
ENROLL_POLL_INTERVAL_SEC = 5