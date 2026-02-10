"""
pico-agent v1 — Telegram AI agent on Raspberry Pi Pico W.

Architecture:
  boot.py        -> WiFi auto-connect
  main.py        -> this file: init, poll loop, heartbeat
  framework/     -> http, telegram, llm, agent_loop, skill_registry, heartbeat
  skills/        -> system, led, sensors, buzzer
  config.py      -> credentials, board pins, soul

Main loop:
  ┌─ getUpdates (30s long-poll)
  ├─ handle each message (auth -> command or agent_turn)
  ├─ heartbeat.tick() (temp monitor, memory watchdog)
  └─ gc.collect()
"""

import gc
import time
import network

from config import (
    WIFI_SSID, WIFI_PASS,
    SYSTEM_PROMPT,
    TELEGRAM_TOKEN, AUTHORIZED_USERS,
    LLM_MODEL,
    BOARD_PINS,
)
from framework.telegram import tg_get_me, tg_get_updates, tg_send_message
from framework.skill_registry import SkillRegistry
from framework.agent_loop import agent_turn
from framework.heartbeat import Heartbeat


# ---------------------------------------------------------------------------
# Boot display — shows progress on the TFT LCD during startup
# ---------------------------------------------------------------------------

_VERSION = "v1.0"

def _init_boot_display():
    """Initialize the LCD and RGB LED for the boot sequence."""
    from framework.st7796 import ST7796, BLACK, WHITE, CYAN, GRAY, GREEN, rgb565
    from machine import Pin
    import neopixel

    lcd = ST7796(rotation=1)  # 480x320 landscape
    np = neopixel.NeoPixel(Pin(BOARD_PINS["RGB_LED"]), 1)

    # Dim blue pulse while booting
    np[0] = (0, 0, 20)
    np.write()

    lcd.fill(BLACK)

    # ── Title: "PICO CLAW" ──
    title = "PICO CLAW"
    title_scale = 4  # big — 32px tall
    title_w = len(title) * 8 * title_scale
    title_x = (lcd.width - title_w) // 2
    title_y = 40
    lcd.text(title, title_x, title_y, fg=CYAN, bg=BLACK, scale=title_scale)

    # ── Subtitle ──
    sub = "Agentic AI on Raspberry Pi Pico W"
    sub_scale = 1
    sub_w = len(sub) * 8 * sub_scale
    sub_x = (lcd.width - sub_w) // 2
    sub_y = title_y + (8 * title_scale) + 12
    lcd.text(sub, sub_x, sub_y, fg=GRAY, bg=BLACK, scale=sub_scale)

    # ── Version tag ──
    ver = _VERSION
    ver_scale = 1
    ver_w = len(ver) * 8 * ver_scale
    ver_x = (lcd.width - ver_w) // 2
    ver_y = sub_y + 16
    lcd.text(ver, ver_x, ver_y, fg=GRAY, bg=BLACK, scale=ver_scale)

    # ── Divider line ──
    div_y = ver_y + 24
    lcd.hline(40, div_y, lcd.width - 80, GRAY)

    # Status area starts below divider
    status_y = div_y + 16

    return lcd, np, status_y


def _boot_status(lcd, text, y_offset, color=None):
    """Draw a status line during boot. Returns the next y offset."""
    from framework.st7796 import WHITE, GREEN, GRAY, BLACK
    c = color if color else WHITE
    scale = 2  # 16px tall
    lcd.text(text, 40, y_offset, fg=c, bg=BLACK, scale=scale)
    return y_offset + (8 * scale) + 6  # line height + padding


def _boot_ready(lcd, np, y_offset):
    """Show the final 'ready' state on LCD and set RGB to green."""
    from framework.st7796 import BLACK, GREEN

    # ── "READY" banner ──
    y = y_offset + 8
    lcd.fill_rect(40, y, lcd.width - 80, 36, GREEN)
    ready_text = "READY"
    ready_scale = 3
    ready_w = len(ready_text) * 8 * ready_scale
    ready_x = (lcd.width - ready_w) // 2
    ready_y = y + 6
    lcd.text(ready_text, ready_x, ready_y, fg=BLACK, bg=GREEN, scale=ready_scale)

    # ── Set RGB LED to steady green ──
    np[0] = (0, 30, 0)
    np.write()


# ---------------------------------------------------------------------------
# Skill registry
# ---------------------------------------------------------------------------

def build_registry():
    from skills.system import get_uptime, get_free_memory
    from skills.led import set_led, set_rgb, blink_led
    from skills.sensors import read_cpu_temp, read_buttons
    from skills.buzzer import play_tone, play_melody
    from skills.lcd import lcd_clear, lcd_text, lcd_text_centered, lcd_rect, lcd_line

    reg = SkillRegistry()
    for fn in [
        get_uptime, get_free_memory,
        set_led, set_rgb, blink_led,
        read_cpu_temp, read_buttons,
        play_tone, play_melody,
        lcd_clear, lcd_text, lcd_text_centered, lcd_rect, lcd_line,
    ]:
        reg.register(fn)
    return reg


# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

def build_system_prompt(registry):
    return (
        SYSTEM_PROMPT + "\n\n"
        "You are connected to a GeeekPi Pico Breadboard Kit with these peripherals:\n"
        "- 3.5\" TFT LCD (ST7796S, 480x320 landscape, SPI)\n"
        "- 2 LEDs: D1 (red, GP16) and D2 (green, GP17)\n"
        "- 1 RGB NeoPixel LED (GP12)\n"
        "- 1 Passive buzzer (GP13)\n"
        "- 2 Buttons: BTN1 (GP15) and BTN2 (GP14)\n"
        "- Internal CPU temperature sensor\n\n"
        "Available tools:\n" + registry.summary() + "\n\n"
        "Use tools when the user asks about hardware, sensors, or LEDs. "
        "For general questions, answer directly without tools."
    )


# ---------------------------------------------------------------------------
# Heartbeat checks
# ---------------------------------------------------------------------------

def make_heartbeat_checks():
    """Returns list of (name, interval_s, check_fn) tuples."""
    from machine import ADC
    temp_adc = ADC(4)

    def check_temp():
        raw = temp_adc.read_u16()
        voltage = raw * 3.3 / 65535
        temp_c = 27 - (voltage - 0.706) / 0.001721
        if temp_c > 60:
            return f"Warning: CPU temperature is {temp_c:.1f}C"
        return None  # all good, stay silent

    def check_memory():
        gc.collect()
        free = gc.mem_free()
        if free < 30000:
            return f"Warning: Low memory — {free} bytes free"
        return None

    return [
        ("temp_monitor", 120, check_temp),      # every 2 min
        ("memory_watch", 300, check_memory),     # every 5 min
    ]


# ---------------------------------------------------------------------------
# WiFi
# ---------------------------------------------------------------------------

def ensure_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if wlan.isconnected():
        return True
    print(f"[wifi] reconnecting...")
    wlan.connect(WIFI_SSID, WIFI_PASS)
    t0 = time.ticks_ms()
    while not wlan.isconnected():
        if time.ticks_diff(time.ticks_ms(), t0) > 15000:
            return False
        time.sleep(0.5)
    print(f"[wifi] connected: {wlan.ifconfig()[0]}")
    return True


# ---------------------------------------------------------------------------
# Message handler
# ---------------------------------------------------------------------------

def handle_message(msg, registry, system_prompt):
    user = msg.get("from", {})
    user_id = user.get("id")
    chat_id = msg.get("chat", {}).get("id")
    text = msg.get("text", "")
    first_name = user.get("first_name", "?")

    if AUTHORIZED_USERS and user_id not in AUTHORIZED_USERS:
        print(f"[auth] rejected {first_name} (id={user_id})")
        tg_send_message(TELEGRAM_TOKEN, chat_id, "Unauthorized.")
        return None

    if not text:
        return None

    if text == "/start":
        return (
            f"Hi {first_name}! I'm Pico Claw on a Raspberry Pi Pico W.\n\n"
            "I can control LEDs, read sensors, and play sounds.\n"
            "Try:\n"
            "- Turn on the red LED\n"
            "- Set RGB to blue\n"
            "- What's the CPU temp?\n"
            "- Play a success melody\n"
            "- Blink the green LED 3 times\n\n"
            "/status — system info\n"
            "/skills — list available skills"
        )

    if text == "/status":
        gc.collect()
        return (
            f"Pico Claw Status\n"
            f"RAM: {gc.mem_free()} bytes free\n"
            f"Model: {LLM_MODEL}\n"
            f"Skills: {registry.skill_count()}\n"
            f"Uptime: {time.ticks_ms() // 1000}s"
        )

    if text == "/skills":
        return "Registered skills:\n" + registry.summary()

    # Agent turn
    print(f"[chat] {first_name}: {text[:60]}{'...' if len(text)>60 else ''}")
    t0 = time.ticks_ms()
    response = agent_turn(text, registry, system_prompt)
    elapsed = time.ticks_diff(time.ticks_ms(), t0)
    print(f"[done] {elapsed}ms -> {len(response)} chars")
    return response


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    gc.collect()
    print(f"\n{'='*40}")
    print("  Pico Claw " + _VERSION)
    print(f"  Free RAM: {gc.mem_free()} bytes")
    print(f"{'='*40}\n")

    # ── Init boot display ──
    lcd, np, status_y = _init_boot_display()
    gc.collect()

    if not TELEGRAM_TOKEN:
        _boot_status(lcd, "ERR: No Telegram token", status_y, color=b'\xF8\x00')  # red
        print("[ERROR] Set TELEGRAM_TOKEN in config.py")
        return

    # ── WiFi ──
    status_y = _boot_status(lcd, "Connecting WiFi...", status_y)
    if not ensure_wifi():
        from framework.st7796 import RED
        _boot_status(lcd, "ERR: WiFi failed", status_y, color=RED)
        print("[ERROR] WiFi failed")
        return
    wlan = network.WLAN(network.STA_IF)
    ip = wlan.ifconfig()[0]
    from framework.st7796 import GREEN
    status_y = _boot_status(lcd, f"WiFi OK  {ip}", status_y, color=GREEN)
    gc.collect()

    # ── Skills ──
    status_y = _boot_status(lcd, "Loading skills...", status_y)
    print("[init] loading skills...")
    registry = build_registry()
    system_prompt = build_system_prompt(registry)
    n_skills = registry.skill_count()
    print(f"[init] {n_skills} skills loaded")
    status_y = _boot_status(lcd, f"{n_skills} skills loaded", status_y, color=GREEN)
    gc.collect()

    # ── Heartbeat ──
    admin_id = AUTHORIZED_USERS[0] if AUTHORIZED_USERS else None

    def send_alert(text):
        if admin_id:
            tg_send_message(TELEGRAM_TOKEN, admin_id, text)

    hb = Heartbeat(send_alert)
    for name, interval, fn in make_heartbeat_checks():
        hb.register(name, interval, fn)
    print(f"[init] {hb.check_count()} heartbeat checks registered")
    gc.collect()

    # ── Validate bot ──
    status_y = _boot_status(lcd, "Connecting Telegram...", status_y)
    bot = tg_get_me(TELEGRAM_TOKEN)
    bot_name = bot.get("username", "?")
    print(f"[bot] @{bot_name} online")
    status_y = _boot_status(lcd, "Telegram OK", status_y, color=GREEN)

    # ── Notify admin (best-effort — TLS can timeout on fresh WiFi) ──
    if admin_id:
        gc.collect()
        for _attempt in range(2):
            try:
                tg_send_message(
                    TELEGRAM_TOKEN, admin_id,
                    f"Pico Claw online\n"
                    f"Skills: {registry.skill_count()} | "
                    f"RAM: {gc.mem_free()}B | "
                    f"Heartbeat: {hb.check_count()} checks"
                )
                break
            except OSError as e:
                print(f"[boot] admin notify attempt {_attempt+1} failed: {e}")
                time.sleep(2)
            except Exception as e:
                print(f"[boot] admin notify failed: {e}")
                break

    gc.collect()
    print(f"[mem] ready: {gc.mem_free()} bytes free")
    print(f"[bot] listening...\n")

    # ── Boot complete — show READY ──
    _boot_ready(lcd, np, status_y)

    # Poll loop
    update_offset = None
    error_backoff = 1

    while True:
        try:
            if not ensure_wifi():
                time.sleep(5)
                continue

            updates = tg_get_updates(TELEGRAM_TOKEN, offset=update_offset, timeout=30)
            error_backoff = 1

            for update in updates:
                update_offset = update["update_id"] + 1

                msg = update.get("message")
                if not msg:
                    continue

                try:
                    reply = handle_message(msg, registry, system_prompt)
                    if reply:
                        tg_send_message(TELEGRAM_TOKEN, msg["chat"]["id"], reply)
                except Exception as e:
                    print(f"[error] {type(e).__name__}: {e}")
                    try:
                        cid = msg.get("chat", {}).get("id")
                        if cid:
                            tg_send_message(TELEGRAM_TOKEN, cid, f"Error: {e}")
                    except:
                        pass

                gc.collect()

            # Heartbeat — runs after each poll cycle
            hb.tick()
            gc.collect()

        except KeyboardInterrupt:
            print("\n[bot] stopped")
            break

        except Exception as e:
            print(f"[poll] {type(e).__name__}: {e}")
            time.sleep(error_backoff)
            error_backoff = min(error_backoff * 2, 60)
            gc.collect()


main()