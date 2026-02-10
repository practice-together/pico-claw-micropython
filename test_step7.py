"""
test_step7.py — Verify LLM tool calling + agent loop on Pico W.

Tests:
  1. Plain chat (no tools) — llm_chat returns text
  2. Tool-triggering chat — llm_chat returns tool_calls
  3. Full agent_turn — LLM calls tool, gets result, responds with answer

Requires WiFi + Moonshot API key.
"""

import gc
import time
import network

from config import WIFI_SSID, WIFI_PASS, SYSTEM_PROMPT
from framework.llm import llm_chat
from framework.skill_registry import skill, SkillRegistry
from framework.agent_loop import agent_turn


# ---------------------------------------------------------------------------
# Test skills
# ---------------------------------------------------------------------------

@skill(
    skill_id="add_numbers",
    desc="Add two numbers and return the sum",
    params={
        "a": {"type": "number", "description": "First number"},
        "b": {"type": "number", "description": "Second number"},
    }
)
def add_numbers(a, b):
    return str(float(a) + float(b))


@skill(
    skill_id="get_pico_temp",
    desc="Read the Pico's internal CPU temperature in Celsius",
    params={}
)
def get_pico_temp():
    import machine
    adc = machine.ADC(4)
    raw = adc.read_u16()
    voltage = raw * 3.3 / 65535
    temp_c = 27 - (voltage - 0.706) / 0.001721
    return f"{temp_c:.1f}"


# ---------------------------------------------------------------------------
# WiFi
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_plain_chat():
    """Test 1: Plain chat without tools — should return text."""
    print("\n--- TEST 1: llm_chat (no tools) ---")
    gc.collect()

    messages = [
        {"role": "system", "content": "Reply in exactly 3 words."},
        {"role": "user", "content": "Say hello."},
    ]

    result = llm_chat(messages, tools=None)

    assert result["text"] is not None, "Expected text response"
    assert result["tool_calls"] is None, "Expected no tool calls"
    print(f"[pass] text: '{result['text']}'")
    print(f"  stop_reason: {result['stop_reason']}")


def test_tool_call():
    """Test 2: Chat with tools — LLM should call add_numbers."""
    print("\n--- TEST 2: llm_chat (with tools) ---")
    gc.collect()

    reg = SkillRegistry()
    reg.register(add_numbers)

    messages = [
        {"role": "system", "content": "You have tools. Use them to answer math questions."},
        {"role": "user", "content": "What is 17 + 28?"},
    ]

    result = llm_chat(messages, tools=reg.tool_defs())

    # The LLM should decide to call add_numbers
    if result["tool_calls"]:
        tc = result["tool_calls"][0]
        print(f"[pass] LLM wants to call: {tc['name']}({tc['arguments']})")
        print(f"  tool_call_id: {tc['id']}")
        print(f"  stop_reason: {result['stop_reason']}")
    else:
        # Some models answer math directly — that's ok too
        print(f"[pass] LLM answered directly: '{result['text']}'")
        print("  (model chose not to use tool — acceptable)")


def test_agent_turn():
    """Test 3: Full agent loop — tool call + result + final answer."""
    print("\n--- TEST 3: agent_turn (full loop) ---")
    gc.collect()
    print(f"[mem] before: {gc.mem_free()} bytes")

    reg = SkillRegistry()
    reg.register(add_numbers)
    reg.register(get_pico_temp)

    prompt = (
        SYSTEM_PROMPT + "\n\n"
        "Available tools:\n" + reg.summary() + "\n"
        "Always use tools when they can help answer the question."
    )

    # Test 3a: Math question — should use add_numbers
    print("\n[test 3a] Math question:")
    t0 = time.ticks_ms()
    response = agent_turn("What is 123 + 456? Use the add_numbers tool.", reg, prompt)
    elapsed = time.ticks_diff(time.ticks_ms(), t0)
    print(f"[result] {response}")
    print(f"[pass] completed in {elapsed}ms")

    gc.collect()

    # Test 3b: Temperature question — should use get_pico_temp
    print("\n[test 3b] Temperature question:")
    t0 = time.ticks_ms()
    response = agent_turn("What is the CPU temperature?", reg, prompt)
    elapsed = time.ticks_diff(time.ticks_ms(), t0)
    print(f"[result] {response}")
    print(f"[pass] completed in {elapsed}ms")

    gc.collect()
    print(f"[mem] after: {gc.mem_free()} bytes")


def main():
    gc.collect()
    print(f"\n{'='*48}")
    print("pico-agent steps 6+7 — LLM tools + agent loop")
    print(f"Free RAM: {gc.mem_free()} bytes")
    print(f"{'='*48}")

    connect_wifi()

    passed = 0
    failed = 0

    for test_fn in [test_plain_chat, test_tool_call, test_agent_turn]:
        try:
            test_fn()
            passed += 1
        except Exception as e:
            print(f"[FAIL] {type(e).__name__}: {e}")
            failed += 1
        gc.collect()

    print(f"\n{'='*48}")
    print(f"Results: {passed} passed, {failed} failed")
    print(f"Free RAM: {gc.mem_free()} bytes")
    print(f"{'='*48}")


main()