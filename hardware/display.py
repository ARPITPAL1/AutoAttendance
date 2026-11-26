
from machine import Pin, I2C
from sh1106 import SH1106_I2C


# ==========================================
# OLED INITIALIZATION
# ==========================================

i2c = I2C(
    0,
    scl=Pin(1),
    sda=Pin(0),
    freq=10000
)

oled = SH1106_I2C(
    128,
    64,
    i2c,
    addr=0x3C
)


# ==========================================
# CLEAR DISPLAY
# ==========================================

def clear_display():
    oled.fill(0)
    oled.show()


# ==========================================
# STARTUP SCREEN
# ==========================================

def show_startup():

    oled.fill(0)

    oled.text("FINGERPRINT", 10, 5)
    oled.text("ATTENDANCE", 10, 18)
    oled.text("SYSTEM", 10, 31)
    oled.text("STARTING...", 10, 47)

    oled.show()


# ==========================================
# WIFI STATUS
# ==========================================

def show_wifi(status):

    oled.fill(0)

    oled.text("FINGERPRINT SYS", 5, 5)
    oled.text("----------------", 5, 17)

    if status:
        oled.text("WIFI: CONNECTED", 5, 30)
    else:
        oled.text("WIFI: OFFLINE", 5, 30)

    oled.text("SYSTEM READY", 15, 48)

    oled.show()


# ==========================================
# ATTENDANCE MODE
# ==========================================

def show_attendance_mode():

    oled.fill(0)

    oled.text("ATTENDANCE MODE", 5, 5)
    oled.text("----------------", 5, 17)
    oled.text("Place your finger", 0, 32)
    oled.text("to mark attendance", 0, 45)

    oled.show()


# ==========================================
# REGISTRATION MODE
# ==========================================

def show_registration_mode():

    oled.fill(0)

    oled.text("REGISTRATION", 10, 5)
    oled.text("----------------", 5, 17)
    oled.text("Place your finger", 0, 32)
    oled.text("to enroll", 25, 45)

    oled.show()


# ==========================================
# FINGERPRINT MATCHED
# ==========================================

def show_student(name, fingerprint_id):

    oled.fill(0)

    oled.text("FINGERPRINT MATCH", 0, 5)
    oled.text("----------------", 5, 17)
    oled.text("ID: " + str(fingerprint_id), 5, 30)
    oled.text(str(name)[:16], 5, 44)

    oled.show()


# ==========================================
# ATTENDANCE SUCCESS WITH DETAILS
# ==========================================

def show_attendance_details(name, roll_number, fingerprint_id):

    oled.fill(0)

    oled.text("ATTENDANCE OK!", 5, 3)
    oled.text("----------------", 5, 15)

    oled.text("Name:", 5, 27)
    oled.text(str(name)[:16], 5, 38)

    oled.text("Roll: " + str(roll_number)[:10], 5, 49)
    oled.text("ID:" + str(fingerprint_id), 85, 49)

    oled.show()


# ==========================================
# ATTENDANCE SUCCESS
# ==========================================

def show_attendance_success():

    oled.fill(0)

    oled.text("ATTENDANCE", 15, 8)
    oled.text("SUCCESSFUL!", 15, 25)
    oled.text("Have a nice day", 5, 45)

    oled.show()


# ==========================================
# ALREADY MARKED
# ==========================================

def show_already_marked():

    oled.fill(0)

    oled.text("ATTENDANCE", 15, 8)
    oled.text("ALREADY MARKED", 5, 28)

    oled.show()


# ==========================================
# FINGERPRINT NOT REGISTERED
# ==========================================

def show_not_registered():

    oled.fill(0)

    oled.text("FINGERPRINT", 10, 5)
    oled.text("NOT REGISTERED!", 0, 22)
    oled.text("----------------", 5, 36)
    oled.text("Please register", 5, 49)

    oled.show()


# ==========================================
# GENERAL ERROR
# ==========================================

def show_error():

    oled.fill(0)

    oled.text("SYSTEM ERROR!", 10, 8)
    oled.text("----------------", 5, 22)
    oled.text("Please try again", 5, 40)

    oled.show()
