"""
skills/lcd.py — LCD display skills for GeeekPi Pico Breadboard Kit.

Uses framework/st7796.py to write directly to the 3.5" TFT display.
No framebuffer — all operations go straight to the display's GRAM.
"""

from framework.st7796 import ST7796, BLACK, WHITE, RED, GREEN, BLUE, YELLOW, CYAN, MAGENTA, ORANGE, GRAY, rgb565
from framework.skill_registry import skill

# Initialize display once at import — landscape mode for more usable text layout
_lcd = ST7796(rotation=1)  # 480x320 landscape


# Color name lookup
_COLORS = {
    "black": BLACK, "white": WHITE, "red": RED, "green": GREEN,
    "blue": BLUE, "yellow": YELLOW, "cyan": CYAN, "magenta": MAGENTA,
    "orange": ORANGE, "gray": GRAY,
}

def _parse_color(name):
    """Resolve a color name to RGB565 bytes. Defaults to white."""
    return _COLORS.get(name.lower().strip(), WHITE)


@skill(
    skill_id="lcd_clear",
    desc="Clear the LCD screen. Optionally fill with a color: black, white, red, green, blue, yellow, cyan, magenta, orange, gray",
    params={
        "color": {"type": "string", "description": "Fill color name (default: black)", "optional": True},
    }
)
def lcd_clear(color="black"):
    _lcd.fill(_parse_color(color))
    return f"Screen cleared ({color})"


@skill(
    skill_id="lcd_text",
    desc="Display text on the LCD at a pixel position. Each character is 8*scale pixels wide. Screen is 480x320. For centered text, use lcd_text_centered instead.",
    params={
        "text": {"type": "string", "description": "Text to display"},
        "x": {"type": "integer", "description": "X pixel position (0=left edge)"},
        "y": {"type": "integer", "description": "Y pixel position (0=top edge)"},
        "color": {"type": "string", "description": "Text color name (default: white)", "optional": True},
        "scale": {"type": "integer", "description": "Size 1-4 (default: 2)", "optional": True},
        "bg": {"type": "string", "description": "Background color name (default: black)", "optional": True},
    }
)
def lcd_text(text, x, y, color="white", scale=2, bg="black"):
    x = int(x)
    y = int(y)
    scale = max(1, min(4, int(scale)))
    _lcd.text(str(text), x, y, fg=_parse_color(color), bg=_parse_color(bg), scale=scale)
    return f"Text drawn at ({x},{y}) scale={scale}"


@skill(
    skill_id="lcd_text_centered",
    desc="Display text horizontally centered on the LCD. Automatically calculates correct x position based on text length and scale. Screen is 480x320.",
    params={
        "text": {"type": "string", "description": "Text to display"},
        "y": {"type": "integer", "description": "Y pixel position (0=top edge)"},
        "color": {"type": "string", "description": "Text color name (default: white)", "optional": True},
        "scale": {"type": "integer", "description": "Size 1-4 (default: 2)", "optional": True},
        "bg": {"type": "string", "description": "Background color name (default: black)", "optional": True},
    }
)
def lcd_text_centered(text, y, color="white", scale=2, bg="black"):
    scale = max(1, min(4, int(scale)))
    text = str(text)
    char_w = 8 * scale
    text_w = len(text) * char_w
    x = max(0, (_lcd.width - text_w) // 2)
    y = int(y)
    _lcd.text(text, x, y, fg=_parse_color(color), bg=_parse_color(bg), scale=scale)
    return f"Text centered at ({x},{y}) scale={scale}"


@skill(
    skill_id="lcd_rect",
    desc="Draw a filled rectangle on the LCD. Screen is 480x320.",
    params={
        "x": {"type": "integer", "description": "X position"},
        "y": {"type": "integer", "description": "Y position"},
        "w": {"type": "integer", "description": "Width in pixels"},
        "h": {"type": "integer", "description": "Height in pixels"},
        "color": {"type": "string", "description": "Fill color name (default: white)", "optional": True},
    }
)
def lcd_rect(x, y, w, h, color="white"):
    _lcd.fill_rect(int(x), int(y), int(w), int(h), _parse_color(color))
    return f"Rectangle drawn at ({x},{y}) {w}x{h} ({color})"


@skill(
    skill_id="lcd_line",
    desc="Draw a horizontal or vertical line on the LCD.",
    params={
        "x": {"type": "integer", "description": "Start X position"},
        "y": {"type": "integer", "description": "Start Y position"},
        "length": {"type": "integer", "description": "Length in pixels"},
        "direction": {"type": "string", "description": "Line direction", "enum": ["horizontal", "vertical"]},
        "color": {"type": "string", "description": "Color name (default: white)", "optional": True},
    }
)
def lcd_line(x, y, length, direction, color="white"):
    c = _parse_color(color)
    if direction == "horizontal":
        _lcd.hline(int(x), int(y), int(length), c)
    else:
        _lcd.vline(int(x), int(y), int(length), c)
    return f"{direction} line at ({x},{y}) length={length}"