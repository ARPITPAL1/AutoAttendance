from machine import I2C, Pin

from config import (
    RTC_I2C_ID,
    RTC_SDA_PIN,
    RTC_SCL_PIN,
    RTC_ADDRESS
)

# ==========================================
# INITIALIZE DS3231 RTC
# ==========================================

i2c = I2C(
    RTC_I2C_ID,
    scl=Pin(RTC_SCL_PIN),
    sda=Pin(RTC_SDA_PIN),
    freq=100000
)


# ==========================================
# BCD TO DECIMAL
# ==========================================

def bcd_to_dec(value):
    return (value >> 4) * 10 + (value & 0x0F)


# ==========================================
# READ DATE AND TIME
# ==========================================

def read_datetime():

    data = i2c.readfrom_mem(
        RTC_ADDRESS,
        0x00,
        7
    )

    second = bcd_to_dec(data[0] & 0x7F)
    minute = bcd_to_dec(data[1] & 0x7F)
    hour = bcd_to_dec(data[2] & 0x3F)

    day = bcd_to_dec(data[4] & 0x3F)
    month = bcd_to_dec(data[5] & 0x1F)
    year = 2000 + bcd_to_dec(data[6])

    return year, month, day, hour, minute, second


# ==========================================
# GET DATE
# ==========================================

def get_date():

    year, month, day, _, _, _ = read_datetime()

    return "{:04d}-{:02d}-{:02d}".format(
        year,
        month,
        day
    )


# ==========================================
# GET TIME
# ==========================================

def get_time():

    _, _, _, hour, minute, second = read_datetime()

    return "{:02d}:{:02d}:{:02d}".format(
        hour,
        minute,
        second
    )


# ==========================================
# GET COMPLETE TIMESTAMP
# ==========================================

def get_timestamp():

    year, month, day, hour, minute, second = read_datetime()

    date_value = "{:04d}-{:02d}-{:02d}".format(
        year,
        month,
        day
    )

    time_value = "{:02d}:{:02d}:{:02d}".format(
        hour,
        minute,
        second
    )

    return date_value + " " + time_value