"""
test_lcd.py — Verify the ST7796 display driver on GeeekPi Pico board.

No WiFi needed. Tests:
  1. Screen clear (black)
  2. Colored rectangles
  3. Text at multiple scales
  4. Lines
  5. Full color cycle

Run this FIRST to confirm SPI wiring and init sequence work.
If the screen stays blank, try toggling INVON/INVOFF or rotation.
"""

import time
import gc

from framework.st7796 import (
    ST7796, BLACK, WHITE, RED, GREEN, BLUE,
    YELLOW, CYAN, MAGENTA, ORANGE, GRAY
)

print(f"Free RAM: {gc.mem_free()}")
print("Initializing ST7796 (SPI0, landscape)...")

lcd = ST7796(rotation=1)  # 480x320 landscape
gc.collect()
print(f"Display: {lcd.width}x{lcd.height}")
print(f"RAM after init: {gc.mem_free()}")

# --- Test 1: Clear screen ---
print("\n[1] Clearing screen (black)...")
lcd.fill(BLACK)
time.sleep(1)

# --- Test 2: Colored rectangles ---
print("[2] Drawing colored rectangles...")
colors = [RED, GREEN, BLUE, YELLOW, CYAN, MAGENTA, ORANGE]
bar_w = lcd.width // len(colors)
for i, c in enumerate(colors):
    lcd.fill_rect(i * bar_w, 0, bar_w, 80, c)
time.sleep(1)

# --- Test 3: Text at different scales ---
print("[3] Drawing text...")
lcd.fill_rect(0, 90, lcd.width, 220, BLACK)  # clear text area

lcd.text("Scale 1 (8px)", 10, 100, fg=WHITE, scale=1)
lcd.text("Scale 2 (16px)", 10, 120, fg=GREEN, scale=2)
lcd.text("Scale 3 (24px)", 10, 150, fg=YELLOW, scale=3)
lcd.text("PicoBot!", 10, 190, fg=CYAN, scale=4)
time.sleep(2)

# --- Test 4: Lines ---
print("[4] Drawing lines...")
lcd.hline(10, 260, 460, WHITE)
lcd.vline(240, 260, 50, RED)
lcd.rect(300, 260, 80, 50, GREEN)
time.sleep(1)

# --- Test 5: Full screen color cycle ---
print("[5] Color cycle...")
for c in [RED, GREEN, BLUE, WHITE, BLACK]:
    lcd.fill(c)
    time.sleep(0.5)

# --- Final: status screen ---
gc.collect()
lcd.fill(BLACK)
lcd.text("PicoBot v1", 10, 10, fg=CYAN, scale=3)
lcd.text("LCD: OK", 10, 50, fg=GREEN, scale=2)
lcd.text(f"RAM: {gc.mem_free()}B", 10, 80, fg=WHITE, scale=2)
lcd.text(f"Screen: {lcd.width}x{lcd.height}", 10, 110, fg=GRAY, scale=2)
lcd.text("Ready for agent!", 10, 160, fg=YELLOW, scale=2)

print("\n[done] All LCD tests complete!")
print(f"Final RAM: {gc.mem_free()}")