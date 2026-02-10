"""
skills/sensors.py — Sensor reading skills.

Hardware:
  Internal temp: ADC4 (always available on Pico W)
  BTN1: GP15 (active low with pull-up)
  BTN2: GP14 (active low with pull-up)
"""

from machine import ADC, Pin

from framework.skill_registry import skill
from config import BOARD_PINS

# Initialize hardware once
_temp_adc = ADC(4)
_btn1 = Pin(BOARD_PINS["BTN1"], Pin.IN, Pin.PULL_UP)
_btn2 = Pin(BOARD_PINS["BTN2"], Pin.IN, Pin.PULL_UP)


@skill(
    skill_id="read_cpu_temp",
    desc="Read the Pico W's internal CPU temperature in Celsius",
    params={}
)
def read_cpu_temp():
    raw = _temp_adc.read_u16()
    voltage = raw * 3.3 / 65535
    temp_c = 27 - (voltage - 0.706) / 0.001721
    return f"{temp_c:.1f} C"


@skill(
    skill_id="read_buttons",
    desc="Read the current state of both buttons on the board",
    params={}
)
def read_buttons():
    # Buttons are active low (pressed = 0)
    b1 = "pressed" if _btn1.value() == 0 else "released"
    b2 = "pressed" if _btn2.value() == 0 else "released"
    return f"BTN1: {b1}, BTN2: {b2}"