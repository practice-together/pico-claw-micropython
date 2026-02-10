# config.py — Flash this to your Pico W
# ⚠️ Never commit real keys to version control

WIFI_SSID = "YOUR_SSID_HERE"
WIFI_PASS = "YOUR_PASSWORD_HERE"

LLM_API_KEY = "YOUR_API_KEY_HERE"
LLM_BASE_URL = "https://api.moonshot.ai"
LLM_MODEL = "kimi-k2.5"

SYSTEM_PROMPT = "You are PicoBot, a tiny assistant running on a Raspberry Pi Pico W. Be very concise — keep responses under 100 words."

AUTHORIZED_USERS = [5374856372]
TELEGRAM_TOKEN = "YOUR_TELEGRAM_TOKEN_HERE"

# ---------------------------------------------------------------------------
# GeeekPi Pico Breadboard Kit — fixed pin assignments
# https://github.com/geeekpi/pico_breadboard_kit
# ---------------------------------------------------------------------------
BOARD_PINS = {
    "RGB_LED": 12,     # WS2812 NeoPixel — GP12
    "BUZZER":  13,     # Passive buzzer  — GP13
    "BTN2":    14,     # Button 2        — GP14
    "BTN1":    15,     # Button 1        — GP15
    "LED_D1":  16,     # Red LED         — GP16
    "LED_D2":  17,     # Green LED       — GP17
    # D3 = 3V3, D4 = 5V — always on, not controllable
}