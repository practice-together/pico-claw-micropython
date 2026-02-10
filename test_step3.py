"""
test_step3.py — Verify framework/telegram.py on Pico W.

Tests:
  1. tg_get_me     — validates bot token, prints bot username
  2. tg_send_message — sends a test message to you
  3. tg_get_updates  — polls once (short timeout) to show any pending messages

Before running:
  - Get a bot token from @BotFather on Telegram
  - Get your user ID from @userinfobot on Telegram
  - Fill in TELEGRAM_TOKEN and AUTHORIZED_USERS in config.py
  - Send /start to your bot first (so it can message you)
"""

import network
import gc
import time

from config import WIFI_SSID, WIFI_PASS, TELEGRAM_TOKEN, AUTHORIZED_USERS
from framework.telegram import tg_get_me, tg_send_message, tg_get_updates


def connect_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if wlan.isconnected():
        print(f"[wifi] already connected: {wlan.ifconfig()[0]}")
        return
    print(f"[wifi] connecting to {WIFI_SSID}...")
    wlan.connect(WIFI_SSID, WIFI_PASS)
    t0 = time.ticks_ms()
    while not wlan.isconnected():
        if time.ticks_diff(time.ticks_ms(), t0) > 15000:
            raise OSError("WiFi timeout")
        time.sleep(0.5)
    print(f"[wifi] connected: {wlan.ifconfig()[0]}")


def test_get_me():
    print("\n--- TEST 1: tg_get_me ---")
    gc.collect()

    t0 = time.ticks_ms()
    bot = tg_get_me(TELEGRAM_TOKEN)
    elapsed = time.ticks_diff(time.ticks_ms(), t0)

    print(f"[pass] getMe in {elapsed}ms")
    print(f"  bot id:       {bot['id']}")
    print(f"  bot username: @{bot.get('username', '?')}")
    print(f"  bot name:     {bot.get('first_name', '?')}")
    return bot


def test_send_message():
    print("\n--- TEST 2: tg_send_message ---")
    gc.collect()

    if not AUTHORIZED_USERS:
        print("[skip] AUTHORIZED_USERS is empty in config.py")
        print("  Add your Telegram user ID to test sending.")
        return None

    chat_id = AUTHORIZED_USERS[0]

    t0 = time.ticks_ms()
    msg = tg_send_message(
        TELEGRAM_TOKEN,
        chat_id,
        "🤖 PicoBot test — framework/telegram.py is working!\n"
        f"Free RAM: {gc.mem_free()} bytes"
    )
    elapsed = time.ticks_diff(time.ticks_ms(), t0)

    print(f"[pass] sendMessage in {elapsed}ms")
    print(f"  message_id: {msg['message_id']}")
    return msg


def test_get_updates():
    print("\n--- TEST 3: tg_get_updates (5s short poll) ---")
    gc.collect()
    print(f"[mem] before: {gc.mem_free()} bytes")

    # Short timeout — just check for any pending messages, don't wait long
    t0 = time.ticks_ms()
    updates = tg_get_updates(TELEGRAM_TOKEN, offset=None, timeout=5)
    elapsed = time.ticks_diff(time.ticks_ms(), t0)

    print(f"[pass] getUpdates in {elapsed}ms — {len(updates)} pending updates")

    for u in updates[:3]:  # show max 3
        msg = u.get("message", {})
        user = msg.get("from", {})
        text = msg.get("text", "(no text)")
        print(f"  [{u['update_id']}] {user.get('first_name','?')} (id={user.get('id','?')}): {text}")

    if len(updates) > 3:
        print(f"  ... and {len(updates) - 3} more")

    gc.collect()
    print(f"[mem] after: {gc.mem_free()} bytes")
    return updates


def main():
    gc.collect()
    print(f"\n{'='*46}")
    print("pico-agent step 3 — framework/telegram.py tests")
    print(f"Free RAM: {gc.mem_free()} bytes")
    print(f"{'='*46}")

    # Validate config
    if not TELEGRAM_TOKEN:
        print("\n[ERROR] TELEGRAM_TOKEN is empty in config.py!")
        print("  Get one from @BotFather on Telegram.")
        return

    connect_wifi()

    passed = 0
    failed = 0

    for test_fn in [test_get_me, test_send_message, test_get_updates]:
        try:
            test_fn()
            passed += 1
        except Exception as e:
            print(f"[FAIL] {type(e).__name__}: {e}")
            failed += 1
        gc.collect()

    print(f"\n{'='*46}")
    print(f"Results: {passed} passed, {failed} failed")
    print(f"Free RAM: {gc.mem_free()} bytes")
    print(f"{'='*46}")


main()