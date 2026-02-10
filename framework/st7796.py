"""
framework/st7796.py — Minimal ST7796S SPI display driver for Pico W.

Writes directly to the display's internal GRAM (no framebuffer).
320x480 resolution, RGB565 color, SPI0.

GeeekPi Pico Breadboard Kit pinout:
  CLK  = GP2
  DIN  = GP3 (MOSI)
  CS   = GP5
  DC   = GP6
  RST  = GP7
"""

from machine import Pin, SPI
import time

# MIPI DCS commands (ST7796 is standard MIPI DCS compliant)
_SWRESET = 0x01
_SLPOUT  = 0x11
_NORON   = 0x13
_INVON   = 0x21
_DISPON  = 0x29
_CASET   = 0x2A
_RASET   = 0x2B
_RAMWR   = 0x2C
_MADCTL  = 0x36
_COLMOD  = 0x3A

# MADCTL flags
_MADCTL_MX  = 0x40
_MADCTL_MY  = 0x80
_MADCTL_MV  = 0x20
_MADCTL_BGR = 0x08


def rgb565(r, g, b):
    """Convert 8-bit RGB to 16-bit RGB565, big-endian bytes."""
    c = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
    return bytes([c >> 8, c & 0xFF])


# Precomputed common colors (RGB565 big-endian)
BLACK   = b'\x00\x00'
WHITE   = b'\xFF\xFF'
RED     = rgb565(255, 0, 0)
GREEN   = rgb565(0, 255, 0)
BLUE    = rgb565(0, 0, 255)
YELLOW  = rgb565(255, 255, 0)
CYAN    = rgb565(0, 255, 255)
MAGENTA = rgb565(255, 0, 255)
ORANGE  = rgb565(255, 165, 0)
GRAY    = rgb565(128, 128, 128)


# Minimal 8x8 ASCII font (printable chars 0x20-0x7E)
# Each char is 8 bytes, each byte is one row, MSB = leftmost pixel
_FONT = (
    b'\x00\x00\x00\x00\x00\x00\x00\x00'  # 0x20 space
    b'\x18\x3C\x3C\x18\x18\x00\x18\x00'  # 0x21 !
    b'\x6C\x6C\x00\x00\x00\x00\x00\x00'  # 0x22 "
    b'\x6C\xFE\x6C\x6C\xFE\x6C\x00\x00'  # 0x23 #
    b'\x18\x7E\x06\x3C\x60\x3E\x18\x00'  # 0x24 $
    b'\x46\x66\x30\x18\x0C\x66\x62\x00'  # 0x25 %
    b'\x1C\x36\x1C\x6E\x3B\x33\x6E\x00'  # 0x26 &
    b'\x18\x18\x0C\x00\x00\x00\x00\x00'  # 0x27 '
    b'\x30\x18\x0C\x0C\x0C\x18\x30\x00'  # 0x28 (
    b'\x0C\x18\x30\x30\x30\x18\x0C\x00'  # 0x29 )
    b'\x00\x66\x3C\xFF\x3C\x66\x00\x00'  # 0x2A *
    b'\x00\x18\x18\x7E\x18\x18\x00\x00'  # 0x2B +
    b'\x00\x00\x00\x00\x00\x18\x18\x0C'  # 0x2C ,
    b'\x00\x00\x00\x7E\x00\x00\x00\x00'  # 0x2D -
    b'\x00\x00\x00\x00\x00\x18\x18\x00'  # 0x2E .
    b'\x40\x60\x30\x18\x0C\x06\x02\x00'  # 0x2F /
    b'\x3C\x66\x76\x6E\x66\x66\x3C\x00'  # 0x30 0
    b'\x18\x1C\x18\x18\x18\x18\x7E\x00'  # 0x31 1
    b'\x3C\x66\x60\x30\x0C\x06\x7E\x00'  # 0x32 2
    b'\x3C\x66\x60\x38\x60\x66\x3C\x00'  # 0x33 3
    b'\x30\x38\x34\x32\x7E\x30\x30\x00'  # 0x34 4
    b'\x7E\x06\x3E\x60\x60\x66\x3C\x00'  # 0x35 5
    b'\x38\x0C\x06\x3E\x66\x66\x3C\x00'  # 0x36 6
    b'\x7E\x60\x30\x18\x18\x18\x18\x00'  # 0x37 7
    b'\x3C\x66\x66\x3C\x66\x66\x3C\x00'  # 0x38 8
    b'\x3C\x66\x66\x7C\x60\x30\x1C\x00'  # 0x39 9
    b'\x00\x18\x18\x00\x18\x18\x00\x00'  # 0x3A :
    b'\x00\x18\x18\x00\x18\x18\x0C\x00'  # 0x3B ;
    b'\x30\x18\x0C\x06\x0C\x18\x30\x00'  # 0x3C <
    b'\x00\x00\x7E\x00\x7E\x00\x00\x00'  # 0x3D =
    b'\x0C\x18\x30\x60\x30\x18\x0C\x00'  # 0x3E >
    b'\x3C\x66\x30\x18\x18\x00\x18\x00'  # 0x3F ?
    b'\x7C\xC6\xE6\xD6\xE6\x06\x7C\x00'  # 0x40 @
    b'\x18\x3C\x66\x66\x7E\x66\x66\x00'  # 0x41 A
    b'\x3E\x66\x66\x3E\x66\x66\x3E\x00'  # 0x42 B
    b'\x3C\x66\x06\x06\x06\x66\x3C\x00'  # 0x43 C
    b'\x1E\x36\x66\x66\x66\x36\x1E\x00'  # 0x44 D
    b'\x7E\x06\x06\x3E\x06\x06\x7E\x00'  # 0x45 E
    b'\x7E\x06\x06\x3E\x06\x06\x06\x00'  # 0x46 F
    b'\x3C\x66\x06\x76\x66\x66\x3C\x00'  # 0x47 G
    b'\x66\x66\x66\x7E\x66\x66\x66\x00'  # 0x48 H
    b'\x3C\x18\x18\x18\x18\x18\x3C\x00'  # 0x49 I
    b'\x78\x30\x30\x30\x30\x36\x1C\x00'  # 0x4A J
    b'\x66\x36\x1E\x0E\x1E\x36\x66\x00'  # 0x4B K
    b'\x06\x06\x06\x06\x06\x06\x7E\x00'  # 0x4C L
    b'\xC6\xEE\xFE\xD6\xC6\xC6\xC6\x00'  # 0x4D M
    b'\x66\x6E\x7E\x76\x66\x66\x66\x00'  # 0x4E N
    b'\x3C\x66\x66\x66\x66\x66\x3C\x00'  # 0x4F O
    b'\x3E\x66\x66\x3E\x06\x06\x06\x00'  # 0x50 P
    b'\x3C\x66\x66\x66\x76\x3C\x60\x00'  # 0x51 Q
    b'\x3E\x66\x66\x3E\x36\x66\x66\x00'  # 0x52 R
    b'\x3C\x66\x0C\x18\x30\x66\x3C\x00'  # 0x53 S
    b'\x7E\x18\x18\x18\x18\x18\x18\x00'  # 0x54 T
    b'\x66\x66\x66\x66\x66\x66\x3C\x00'  # 0x55 U
    b'\x66\x66\x66\x66\x3C\x18\x18\x00'  # 0x56 V
    b'\xC6\xC6\xC6\xD6\xFE\xEE\xC6\x00'  # 0x57 W
    b'\x66\x66\x3C\x18\x3C\x66\x66\x00'  # 0x58 X
    b'\x66\x66\x66\x3C\x18\x18\x18\x00'  # 0x59 Y
    b'\x7E\x60\x30\x18\x0C\x06\x7E\x00'  # 0x5A Z
    b'\x3C\x0C\x0C\x0C\x0C\x0C\x3C\x00'  # 0x5B [
    b'\x02\x06\x0C\x18\x30\x60\x40\x00'  # 0x5C backslash
    b'\x3C\x30\x30\x30\x30\x30\x3C\x00'  # 0x5D ]
    b'\x18\x3C\x66\x00\x00\x00\x00\x00'  # 0x5E ^
    b'\x00\x00\x00\x00\x00\x00\x7E\x00'  # 0x5F _
    b'\x0C\x18\x30\x00\x00\x00\x00\x00'  # 0x60 `
    b'\x00\x00\x3C\x60\x7C\x66\x7C\x00'  # 0x61 a
    b'\x06\x06\x3E\x66\x66\x66\x3E\x00'  # 0x62 b
    b'\x00\x00\x3C\x66\x06\x66\x3C\x00'  # 0x63 c
    b'\x60\x60\x7C\x66\x66\x66\x7C\x00'  # 0x64 d
    b'\x00\x00\x3C\x66\x7E\x06\x3C\x00'  # 0x65 e
    b'\x38\x0C\x0C\x3E\x0C\x0C\x0C\x00'  # 0x66 f
    b'\x00\x00\x7C\x66\x7C\x60\x3C\x00'  # 0x67 g
    b'\x06\x06\x3E\x66\x66\x66\x66\x00'  # 0x68 h
    b'\x18\x00\x1C\x18\x18\x18\x3C\x00'  # 0x69 i
    b'\x30\x00\x30\x30\x30\x36\x1C\x00'  # 0x6A j
    b'\x06\x06\x36\x1E\x0E\x36\x66\x00'  # 0x6B k
    b'\x1C\x18\x18\x18\x18\x18\x3C\x00'  # 0x6C l
    b'\x00\x00\x66\xFE\xD6\xC6\xC6\x00'  # 0x6D m
    b'\x00\x00\x3E\x66\x66\x66\x66\x00'  # 0x6E n
    b'\x00\x00\x3C\x66\x66\x66\x3C\x00'  # 0x6F o
    b'\x00\x00\x3E\x66\x3E\x06\x06\x00'  # 0x70 p
    b'\x00\x00\x7C\x66\x7C\x60\x60\x00'  # 0x71 q
    b'\x00\x00\x36\x6E\x06\x06\x06\x00'  # 0x72 r
    b'\x00\x00\x7C\x06\x3C\x60\x3E\x00'  # 0x73 s
    b'\x0C\x0C\x3E\x0C\x0C\x0C\x38\x00'  # 0x74 t
    b'\x00\x00\x66\x66\x66\x66\x7C\x00'  # 0x75 u
    b'\x00\x00\x66\x66\x66\x3C\x18\x00'  # 0x76 v
    b'\x00\x00\xC6\xD6\xFE\x6C\x6C\x00'  # 0x77 w
    b'\x00\x00\x66\x3C\x18\x3C\x66\x00'  # 0x78 x
    b'\x00\x00\x66\x66\x7C\x60\x3C\x00'  # 0x79 y
    b'\x00\x00\x7E\x30\x18\x0C\x7E\x00'  # 0x7A z
    b'\x30\x18\x18\x0C\x18\x18\x30\x00'  # 0x7B {
    b'\x18\x18\x18\x18\x18\x18\x18\x00'  # 0x7C |
    b'\x0C\x18\x18\x30\x18\x18\x0C\x00'  # 0x7D }
    b'\x00\x4C\x7E\x32\x00\x00\x00\x00'  # 0x7E ~
)


class ST7796:
    """
    Minimal ST7796S driver. No framebuffer — writes directly to display GRAM.
    """

    def __init__(self, spi=None, cs=5, dc=6, rst=7, width=320, height=480,
                 rotation=0, baudrate=40_000_000):
        self.width = width
        self.height = height

        self.cs  = Pin(cs, Pin.OUT, value=1)
        self.dc  = Pin(dc, Pin.OUT, value=1)
        self.rst = Pin(rst, Pin.OUT, value=1)

        if spi is None:
            self.spi = SPI(0, baudrate=baudrate, polarity=0, phase=0,
                           sck=Pin(2), mosi=Pin(3))
        else:
            self.spi = spi

        self._rotation = rotation
        self._buf1 = bytearray(2)  # reusable 2-byte buffer
        self.init_display()

    def _cmd(self, cmd, data=None):
        """Send command byte, optionally followed by data bytes."""
        self.cs.value(0)
        self.dc.value(0)
        self.spi.write(bytes([cmd]))
        if data is not None:
            self.dc.value(1)
            self.spi.write(data)
        self.cs.value(1)

    def init_display(self):
        """Initialize ST7796S with minimal sequence."""
        # Hardware reset
        self.rst.value(1)
        time.sleep_ms(5)
        self.rst.value(0)
        time.sleep_ms(20)
        self.rst.value(1)
        time.sleep_ms(150)

        self._cmd(_SWRESET)
        time.sleep_ms(150)

        self._cmd(_SLPOUT)
        time.sleep_ms(150)

        # Pixel format: 16-bit RGB565
        self._cmd(_COLMOD, b'\x55')

        # Memory access control (rotation)
        self._set_rotation(self._rotation)

        # Normal display mode
        self._cmd(_NORON)
        time.sleep_ms(10)

        # Display inversion (often needed for correct colors on ST7796)
        self._cmd(_INVON)

        # Display on
        self._cmd(_DISPON)
        time.sleep_ms(100)

    def _set_rotation(self, rotation):
        """Set display rotation (0-3)."""
        rotations = [
            _MADCTL_MX | _MADCTL_BGR,                        # 0: Portrait 320x480
            _MADCTL_MV | _MADCTL_BGR,                        # 1: Landscape 480x320
            _MADCTL_MY | _MADCTL_BGR,                        # 2: Portrait inverted
            _MADCTL_MX | _MADCTL_MY | _MADCTL_MV | _MADCTL_BGR,  # 3: Landscape inverted
        ]
        self._cmd(_MADCTL, bytes([rotations[rotation % 4]]))

        if rotation % 2 == 0:
            self.width, self.height = 320, 480
        else:
            self.width, self.height = 480, 320

    def _set_window(self, x0, y0, x1, y1):
        """Set the drawing window (column and row address)."""
        self.cs.value(0)

        self.dc.value(0)
        self.spi.write(bytes([_CASET]))
        self.dc.value(1)
        self.spi.write(bytes([x0 >> 8, x0 & 0xFF, x1 >> 8, x1 & 0xFF]))

        self.dc.value(0)
        self.spi.write(bytes([_RASET]))
        self.dc.value(1)
        self.spi.write(bytes([y0 >> 8, y0 & 0xFF, y1 >> 8, y1 & 0xFF]))

        self.dc.value(0)
        self.spi.write(bytes([_RAMWR]))
        self.dc.value(1)

        # NOTE: cs stays low — caller must raise it after writing pixels

    def fill(self, color=BLACK):
        """Fill entire screen with a color (2-byte RGB565)."""
        self._set_window(0, 0, self.width - 1, self.height - 1)
        # Write in chunks to avoid huge allocation
        # 320 pixels * 2 bytes = 640 bytes per chunk
        chunk = color * self.width
        for _ in range(self.height):
            self.spi.write(chunk)
        self.cs.value(1)

    def fill_rect(self, x, y, w, h, color=WHITE):
        """Fill a rectangle at (x,y) with width w, height h."""
        x = max(0, min(x, self.width - 1))
        y = max(0, min(y, self.height - 1))
        x1 = min(x + w - 1, self.width - 1)
        y1 = min(y + h - 1, self.height - 1)
        actual_w = x1 - x + 1

        self._set_window(x, y, x1, y1)
        row = color * actual_w
        for _ in range(y1 - y + 1):
            self.spi.write(row)
        self.cs.value(1)

    def pixel(self, x, y, color=WHITE):
        """Draw a single pixel."""
        if 0 <= x < self.width and 0 <= y < self.height:
            self._set_window(x, y, x, y)
            self.spi.write(color)
            self.cs.value(1)

    def hline(self, x, y, length, color=WHITE):
        """Draw a horizontal line."""
        self.fill_rect(x, y, length, 1, color)

    def vline(self, x, y, length, color=WHITE):
        """Draw a vertical line."""
        self.fill_rect(x, y, 1, length, color)

    def rect(self, x, y, w, h, color=WHITE):
        """Draw a rectangle outline."""
        self.hline(x, y, w, color)
        self.hline(x, y + h - 1, w, color)
        self.vline(x, y, h, color)
        self.vline(x + w - 1, y, h, color)

    def _draw_char(self, ch, x, y, fg, bg, scale):
        """Draw a single character at (x,y) with optional scale factor."""
        idx = ord(ch) - 0x20
        if idx < 0 or idx >= 95:
            idx = 0  # default to space

        glyph_offset = idx * 8
        char_w = 8 * scale
        char_h = 8 * scale

        # Clip check
        if x + char_w > self.width or y + char_h > self.height:
            return

        self._set_window(x, y, x + char_w - 1, y + char_h - 1)

        for row_idx in range(8):
            row_byte = _FONT[glyph_offset + row_idx]
            # Build one row of pixels
            row_data = bytearray(char_w * 2)
            for col in range(8):
                c = fg if (row_byte >> col) & 1 else bg
                for s in range(scale):
                    pos = (col * scale + s) * 2
                    row_data[pos] = c[0]
                    row_data[pos + 1] = c[1]
            # Write the row 'scale' times (vertical scaling)
            for _ in range(scale):
                self.spi.write(row_data)

        self.cs.value(1)

    def text(self, string, x, y, fg=WHITE, bg=BLACK, scale=1):
        """
        Draw a string at (x, y).

        Args:
            string: text to display
            x, y:   top-left position
            fg:     foreground color (2-byte RGB565)
            bg:     background color (2-byte RGB565)
            scale:  size multiplier (1=8px, 2=16px, 3=24px)
        """
        for ch in string:
            if ch == '\n':
                y += 8 * scale
                x_start = x  # would need to track, keep simple
                continue
            if x + 8 * scale > self.width:
                break  # don't wrap, just clip
            self._draw_char(ch, x, y, fg, bg, scale)
            x += 8 * scale