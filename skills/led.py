"""
skills/led.py — LED control skills for GeeekPi Pico Breadboard Kit.

Hardware:
  D1 (red):   GP16 — standard LED, on/off only
  D2 (green): GP17 — standard LED, on/off only
  RGB:        GP12 — WS2812 NeoPixel, full color control
"""

from machine import Pin
import neopixel
import time

from framework.skill_registry import skill
from config import BOARD_PINS

# Initialize hardware once at import
_led_d1 = Pin(BOARD_PINS["LED_D1"], Pin.OUT)
_led_d2 = Pin(BOARD_PINS["LED_D2"], Pin.OUT)
_np = neopixel.NeoPixel(Pin(BOARD_PINS["RGB_LED"]), 1)


@skill(
    skill_id="set_led",
    desc="Turn an LED on or off. Available LEDs: 'd1' (red), 'd2' (green)",
    params={
        "led": {"type": "string", "description": "Which LED: 'd1' or 'd2'", "enum": ["d1", "d2"]},
        "state": {"type": "string", "description": "Turn 'on' or 'off'", "enum": ["on", "off"]},
    }
)
def set_led(led, state):
    pin = _led_d1 if led == "d1" else _led_d2
    val = 1 if state == "on" else 0
    pin.value(val)
    return f"LED {led.upper()} turned {state}"


@skill(
    skill_id="set_rgb",
    desc="Set the RGB NeoPixel LED color. Values 0-255 for each channel. Set all to 0 to turn off.",
    params={
        "r": {"type": "integer", "description": "Red 0-255"},
        "g": {"type": "integer", "description": "Green 0-255"},
        "b": {"type": "integer", "description": "Blue 0-255"},
    }
)
def set_rgb(r, g, b):
    r = max(0, min(255, int(r)))
    g = max(0, min(255, int(g)))
    b = max(0, min(255, int(b)))
    _np[0] = (r, g, b)
    _np.write()
    if r == 0 and g == 0 and b == 0:
        return "RGB LED turned off"
    return f"RGB LED set to ({r}, {g}, {b})"


@skill(
    skill_id="blink_led",
    desc="Blink an LED a number of times. Available LEDs: 'd1' (red), 'd2' (green)",
    params={
        "led": {"type": "string", "description": "Which LED: 'd1' or 'd2'", "enum": ["d1", "d2"]},
        "times": {"type": "integer", "description": "Number of blinks (1-10)"},
    }
)
def blink_led(led, times):
    pin = _led_d1 if led == "d1" else _led_d2
    times = max(1, min(10, int(times)))
    for i in range(times):
        pin.value(1)
        time.sleep(0.3)
        pin.value(0)
        time.sleep(0.3)
    return f"LED {led.upper()} blinked {times} times"