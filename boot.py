"""
boot.py — Runs automatically on Pico W power-on, before main.py.

Only does WiFi connection. Everything else is in main.py.
"""

import network
import time

from config import WIFI_SSID, WIFI_PASS


def connect():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)

    if wlan.isconnected():
        print(f"[boot] WiFi already connected: {wlan.ifconfig()[0]}")
        return

    print(f"[boot] connecting to {WIFI_SSID}...")
    wlan.connect(WIFI_SSID, WIFI_PASS)

    for _ in range(30):  # 15 second timeout
        if wlan.isconnected():
            print(f"[boot] WiFi connected: {wlan.ifconfig()[0]}")
            return
        time.sleep(0.5)

    print("[boot] WiFi connection failed — main.py will retry")


connect()