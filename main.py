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
)
from framework.telegram import tg_get_me, tg_get_updates, tg_send_message
from framework.skill_registry import SkillRegistry
from framework.agent_loop import agent_turn
from framework.heartbeat import Heartbeat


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
            f"Hi {first_name}! I'm PicoBot on a Raspberry Pi Pico W.\n\n"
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
            f"PicoBot Status\n"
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
    print("  pico-agent v1")
    print(f"  Free RAM: {gc.mem_free()} bytes")
    print(f"{'='*40}\n")

    if not TELEGRAM_TOKEN:
        print("[ERROR] Set TELEGRAM_TOKEN in config.py")
        return

    if not ensure_wifi():
        print("[ERROR] WiFi failed")
        return

    # Init skill registry
    print("[init] loading skills...")
    registry = build_registry()
    system_prompt = build_system_prompt(registry)
    print(f"[init] {registry.skill_count()} skills loaded")
    gc.collect()

    # Init heartbeat
    admin_id = AUTHORIZED_USERS[0] if AUTHORIZED_USERS else None

    def send_alert(text):
        if admin_id:
            tg_send_message(TELEGRAM_TOKEN, admin_id, text)

    hb = Heartbeat(send_alert)
    for name, interval, fn in make_heartbeat_checks():
        hb.register(name, interval, fn)
    print(f"[init] {hb.check_count()} heartbeat checks registered")
    gc.collect()

    # Validate bot
    bot = tg_get_me(TELEGRAM_TOKEN)
    bot_name = bot.get("username", "?")
    print(f"[bot] @{bot_name} online")

    # Notify admin
    if admin_id:
        gc.collect()
        tg_send_message(
            TELEGRAM_TOKEN, admin_id,
            f"PicoBot online\n"
            f"Skills: {registry.skill_count()} | "
            f"RAM: {gc.mem_free()}B | "
            f"Heartbeat: {hb.check_count()} checks"
        )

    gc.collect()
    print(f"[mem] ready: {gc.mem_free()} bytes free")
    print(f"[bot] listening...\n")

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