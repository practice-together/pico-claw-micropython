"""
skills/buzzer.py — Buzzer control skill.

Hardware:
  Passive buzzer on GP13.
  Uses PWM for tone generation.
"""

from machine import Pin, PWM
import time

from framework.skill_registry import skill
from config import BOARD_PINS

_buzzer_pin = BOARD_PINS["BUZZER"]


@skill(
    skill_id="play_tone",
    desc="Play a tone on the buzzer. Frequency in Hz (200-5000), duration in milliseconds (50-3000).",
    params={
        "frequency": {"type": "integer", "description": "Frequency in Hz, e.g. 440 for A4, 262 for C4"},
        "duration_ms": {"type": "integer", "description": "Duration in milliseconds"},
    }
)
def play_tone(frequency, duration_ms):
    frequency = max(200, min(5000, int(frequency)))
    duration_ms = max(50, min(3000, int(duration_ms)))

    buzzer = PWM(Pin(_buzzer_pin))
    buzzer.freq(frequency)
    buzzer.duty_u16(32768)  # 50% duty cycle
    time.sleep_ms(duration_ms)
    buzzer.duty_u16(0)
    buzzer.deinit()
    return f"Played {frequency}Hz for {duration_ms}ms"


@skill(
    skill_id="play_melody",
    desc="Play a short predefined melody. Available: 'success' (happy beeps), 'error' (sad beeps), 'alert' (attention grabber)",
    params={
        "melody": {"type": "string", "description": "Melody name", "enum": ["success", "error", "alert"]},
    }
)
def play_melody(melody):
    # (frequency_hz, duration_ms, pause_ms)
    melodies = {
        "success": [(523, 100, 50), (659, 100, 50), (784, 200, 0)],
        "error":   [(400, 200, 100), (300, 300, 0)],
        "alert":   [(1000, 100, 50), (1000, 100, 50), (1000, 100, 0)],
    }

    notes = melodies.get(melody)
    if not notes:
        return f"Unknown melody: {melody}"

    buzzer = PWM(Pin(_buzzer_pin))
    for freq, dur, pause in notes:
        buzzer.freq(freq)
        buzzer.duty_u16(32768)
        time.sleep_ms(dur)
        buzzer.duty_u16(0)
        if pause > 0:
            time.sleep_ms(pause)
    buzzer.deinit()
    return f"Played '{melody}' melody"