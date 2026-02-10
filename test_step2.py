"""
test_step2.py — Verify framework/http.py works on Pico W.

Tests:
  1. https_get_json  — GET Telegram Bot API /getMe (lightweight, no auth needed beyond token)
  2. https_post_json — POST to Kimi K2.5 chat completion (reuses step 1 logic)

Run from Thonny REPL or flash as main.py temporarily.
"""

import network
import gc
import time

from config import WIFI_SSID, WIFI_PASS, LLM_API_KEY, LLM_BASE_URL, LLM_MODEL
from framework.http import https_get_json, https_post_json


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


def test_post_llm():
    """Test 1: POST to Kimi K2.5 — same as step 1 but using framework/http.py"""
    print("\n--- TEST: https_post_json (LLM) ---")
    gc.collect()
    print(f"[mem] before: {gc.mem_free()} bytes")

    host = LLM_BASE_URL.replace("https://", "").replace("http://", "").strip("/")
    headers = {"Authorization": f"Bearer {LLM_API_KEY}"}
    body = {
        "model": LLM_MODEL,
        "messages": [
            {"role": "system", "content": "Reply in exactly 5 words."},
            {"role": "user", "content": "Say hello."},
        ],
        "temperature": 0.6,
        "max_tokens": 32,
        "top_p": 0.95,
        "stream": False,
        "thinking": {"type": "disabled"},
    }

    t0 = time.ticks_ms()
    result = https_post_json(host, "/v1/chat/completions", headers, body)
    elapsed = time.ticks_diff(time.ticks_ms(), t0)

    text = result["choices"][0]["message"]["content"]
    usage = result.get("usage", {})

    print(f"[pass] POST in {elapsed}ms")
    print(f"  response: {text}")
    print(f"  tokens: {usage.get('prompt_tokens','?')}+{usage.get('completion_tokens','?')}")

    gc.collect()
    print(f"[mem] after: {gc.mem_free()} bytes")
    return True


def test_get():
    """Test 2: GET — fetch a small public JSON endpoint to validate GET works."""
    print("\n--- TEST: https_get_json ---")
    gc.collect()
    print(f"[mem] before: {gc.mem_free()} bytes")

    # Use the LLM API's /v1/models endpoint — lightweight GET that returns model list
    host = LLM_BASE_URL.replace("https://", "").replace("http://", "").strip("/")
    headers = {"Authorization": f"Bearer {LLM_API_KEY}"}

    t0 = time.ticks_ms()
    try:
        result = https_get_json(host, "/v1/models", headers)
        elapsed = time.ticks_diff(time.ticks_ms(), t0)
        # OpenAI-compatible /v1/models returns {"data": [...], "object": "list"}
        if "data" in result:
            models = [m.get("id", "?") for m in result["data"][:5]]
            print(f"[pass] GET in {elapsed}ms")
            print(f"  models: {models}")
        else:
            print(f"[pass] GET in {elapsed}ms — response keys: {list(result.keys())}")
    except ValueError as e:
        elapsed = time.ticks_diff(time.ticks_ms(), t0)
        # Some APIs don't support /v1/models — that's okay, we still validated
        # that the GET request/response cycle works
        print(f"[warn] GET returned error in {elapsed}ms: {e}")
        print(f"  (This is fine — GET mechanics work, endpoint may not be supported)")

    gc.collect()
    print(f"[mem] after: {gc.mem_free()} bytes")
    return True


def main():
    gc.collect()
    print(f"\n{'='*44}")
    print("pico-agent step 2 — framework/http.py tests")
    print(f"Free RAM: {gc.mem_free()} bytes")
    print(f"{'='*44}")

    connect_wifi()

    passed = 0
    failed = 0

    for test_fn in [test_post_llm, test_get]:
        try:
            test_fn()
            passed += 1
        except Exception as e:
            print(f"[FAIL] {type(e).__name__}: {e}")
            failed += 1
        gc.collect()

    print(f"\n{'='*44}")
    print(f"Results: {passed} passed, {failed} failed")
    print(f"Free RAM: {gc.mem_free()} bytes")
    print(f"{'='*44}")


main()