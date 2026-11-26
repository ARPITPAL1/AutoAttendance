
# SH1106 OLED Driver for Raspberry Pi Pico W
# 1.3 inch, 128x64, I2C

from micropython import const
import framebuf

_SET_CONTRAST = const(0x81)
_SET_NORM_INV = const(0xA6)
_SET_DISP = const(0xAE)
_SET_PAGE = const(0xB0)
_SET_COL_LOW = const(0x00)
_SET_COL_HIGH = const(0x10)
_SET_START_LINE = const(0x40)
_SET_SEG_REMAP = const(0xA1)
_SET_COM_SCAN = const(0xC8)
_SET_MUX_RATIO = const(0xA8)
_SET_DISPLAY_OFFSET = const(0xD3)
_SET_COM_PINS = const(0xDA)
_SET_CLOCK = const(0xD5)
_SET_PRECHARGE = const(0xD9)
_SET_VCOM = const(0xDB)
_SET_CHARGE_PUMP = const(0x8D)


class SH1106_I2C:

    def __init__(self, width, height, i2c, addr=0x3C):
        self.width = width
        self.height = height
        self.i2c = i2c
        self.addr = addr

        self.pages = height // 8
        self.buffer = bytearray(width * self.pages)

        self.framebuf = framebuf.FrameBuffer(
            self.buffer,
            width,
            height,
            framebuf.MONO_VLSB
        )

        self.init_display()

    def write_cmd(self, cmd):
        self.i2c.writeto(
            self.addr,
            bytes([0x80, cmd])
        )

    def write_data(self, data):
        for i in range(0, len(data), 16):
            chunk = data[i:i + 16]
            self.i2c.writeto(
                self.addr,
                b'\x40' + chunk
            )

    def init_display(self):

        commands = (
            _SET_DISP | 0x00,
            _SET_CLOCK, 0x80,
            _SET_MUX_RATIO, self.height - 1,
            _SET_DISPLAY_OFFSET, 0x00,
            _SET_START_LINE | 0x00,
            _SET_CHARGE_PUMP, 0x14,
            _SET_SEG_REMAP,
            _SET_COM_SCAN,
            _SET_COM_PINS, 0x12,
            _SET_CONTRAST, 0xCF,
            _SET_PRECHARGE, 0xF1,
            _SET_VCOM, 0x40,
            _SET_NORM_INV,
            _SET_DISP | 0x01
        )

        for cmd in commands:
            self.write_cmd(cmd)

        self.fill(0)
        self.show()

    def show(self):

        for page in range(self.pages):

            self.write_cmd(_SET_PAGE | page)

            # SH1106 has 132 columns; 128 visible columns
            # usually begin at column offset 2.
            self.write_cmd(_SET_COL_LOW | 2)
            self.write_cmd(_SET_COL_HIGH | 0)

            start = page * self.width
            end = start + self.width

            self.write_data(self.buffer[start:end])

    def fill(self, color):
        self.framebuf.fill(color)

    def pixel(self, x, y, color):
        self.framebuf.pixel(x, y, color)

    def text(self, string, x, y, color=1):
        self.framebuf.text(string, x, y, color)

    def invert(self, value):
        self.write_cmd(
            0xA7 if value else _SET_NORM_INV
        )

    def contrast(self, value):
        self.write_cmd(_SET_CONTRAST)
        self.write_cmd(value)

    def poweroff(self):
        self.write_cmd(_SET_DISP)

    def poweron(self):
        self.write_cmd(_SET_DISP | 0x01)
