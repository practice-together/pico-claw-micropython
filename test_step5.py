"""
test_step5.py — Verify framework/skill_registry.py on Pico W.

Tests:
  1. @skill decorator attaches metadata
  2. Registry generates correct OpenAI tool schemas
  3. execute() dispatches correctly and returns string results
  4. execute() handles errors gracefully (no crash)
  5. summary() produces compact text for system prompt
  6. Truncation works for long results

No network needed — runs entirely offline.
"""

import gc
import json

from framework.skill_registry import skill, SkillRegistry, _skill_meta


# ---------------------------------------------------------------------------
# Test skills
# ---------------------------------------------------------------------------

@skill(
    skill_id="add",
    desc="Add two numbers",
    params={
        "a": {"type": "number", "description": "First number"},
        "b": {"type": "number", "description": "Second number"},
    }
)
def add(a, b):
    return str(a + b)


@skill(
    skill_id="greet",
    desc="Greet someone by name",
    params={
        "name": {"type": "string", "description": "Person's name"},
    }
)
def greet(name):
    return f"Hello, {name}!"


@skill(
    skill_id="explode",
    desc="Always fails (for testing error handling)",
    params={}
)
def explode():
    raise RuntimeError("Boom!")


@skill(
    skill_id="verbose",
    desc="Returns a very long string (for testing truncation)",
    params={}
)
def verbose():
    return "x" * 1000


@skill(
    skill_id="no_params",
    desc="A skill with no parameters",
)
def no_params():
    return "ok"


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_decorator_metadata():
    print("\n--- TEST 1: @skill decorator metadata ---")
    meta = _skill_meta[id(add)]
    assert meta["id"] == "add"
    assert meta["desc"] == "Add two numbers"
    assert "a" in meta["params"]
    assert "b" in meta["params"]
    print("[pass] metadata attached correctly")


def test_tool_defs():
    print("\n--- TEST 2: tool_defs() schema generation ---")
    reg = SkillRegistry()
    reg.register(add)
    reg.register(greet)
    reg.register(no_params)

    defs = reg.tool_defs()
    assert len(defs) == 3

    # Check add schema
    add_def = defs[0]
    assert add_def["type"] == "function"
    assert add_def["function"]["name"] == "add"
    assert add_def["function"]["parameters"]["properties"]["a"]["type"] == "number"
    assert "a" in add_def["function"]["parameters"]["required"]
    assert "b" in add_def["function"]["parameters"]["required"]

    # Check no_params schema
    np_def = defs[2]
    assert np_def["function"]["parameters"]["properties"] == {}
    assert np_def["function"]["parameters"]["required"] == []

    # Verify it's valid JSON
    json_str = json.dumps(defs)
    assert len(json_str) > 0

    print(f"[pass] generated {len(defs)} tool definitions ({len(json_str)} bytes JSON)")

    # Verify caching
    defs2 = reg.tool_defs()
    assert defs is defs2  # same object = cached
    print("[pass] tool_defs() is cached")


def test_execute():
    print("\n--- TEST 3: execute() dispatch ---")
    reg = SkillRegistry()
    reg.register(add)
    reg.register(greet)

    result = reg.execute("add", {"a": 3, "b": 4})
    assert result == "7", f"Expected '7', got '{result}'"
    print(f"[pass] add(3,4) = {result}")

    result = reg.execute("greet", {"name": "Arjun"})
    assert result == "Hello, Arjun!", f"Got: {result}"
    print(f"[pass] greet('Arjun') = {result}")

    result = reg.execute("unknown_skill", {})
    assert "[error]" in result
    print(f"[pass] unknown skill returns error: {result}")


def test_error_handling():
    print("\n--- TEST 4: execute() error handling ---")
    reg = SkillRegistry()
    reg.register(explode)

    result = reg.execute("explode", {})
    assert "[error]" in result
    assert "Boom!" in result
    print(f"[pass] error caught gracefully: {result}")


def test_truncation():
    print("\n--- TEST 5: result truncation ---")
    reg = SkillRegistry()
    reg.register(verbose)

    result = reg.execute("verbose", {})
    assert len(result) <= 520  # 500 + "...(truncated)"
    assert result.endswith("...(truncated)")
    print(f"[pass] truncated to {len(result)} chars")


def test_summary():
    print("\n--- TEST 6: summary() for system prompt ---")
    reg = SkillRegistry()
    reg.register(add)
    reg.register(greet)
    reg.register(no_params)

    s = reg.summary()
    print(f"[pass] summary ({len(s)} chars):")
    for line in s.split("\n"):
        print(f"  {line}")


def main():
    gc.collect()
    print(f"\n{'='*48}")
    print("pico-agent step 5 — skill_registry.py tests")
    print(f"Free RAM: {gc.mem_free()} bytes")
    print(f"{'='*48}")

    passed = 0
    failed = 0

    for test_fn in [
        test_decorator_metadata,
        test_tool_defs,
        test_execute,
        test_error_handling,
        test_truncation,
        test_summary,
    ]:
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