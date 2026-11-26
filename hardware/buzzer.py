import time
from machine import Pin
from config import BUZZER_PIN

# Active-low buzzer initialization
buzzer = Pin(BUZZER_PIN, Pin.OUT, value=1)

def beep(count=1, duration=0.15):
    for _ in range(count):
        buzzer.value(0)  # ON
        time.sleep(duration)
        buzzer.value(1)  # OFF
        time.sleep(duration)

def success_sound():
    beep(1, 0.15)

def error_sound():
    beep(2, 0.12)

def startup_sound():
    beep(2, 0.08)