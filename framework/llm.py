"""
framework/llm.py — LLM chat completion client with tool calling support.

Single function: llm_chat(messages, tools) -> dict
Does NOT loop — returns whatever the model says (text or tool_calls).
The agent loop in agent_loop.py handles the multi-turn tool dispatch cycle.
"""

import gc
import json
import time

from config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL
from framework.http import https_post_json

# Parse host once at import time
_LLM_HOST = LLM_BASE_URL.replace("https://", "").replace("http://", "").strip("/")


def llm_chat(messages, tools=None):
    """
    Single LLM chat completion call.

    Args:
        messages: list of {"role": ..., "content": ...} dicts
        tools:    list of OpenAI tool definitions (from registry.tool_defs()),
                  or None for plain chat without tools

    Returns dict:
        {
            "text":       str or None  — assistant's text response
            "tool_calls": list or None — [{id, name, arguments}, ...]
            "stop_reason": str         — "stop" | "tool_calls" | ...
        }
    """
    headers = {"Authorization": f"Bearer {LLM_API_KEY}"}

    body = {
        "model": LLM_MODEL,
        "messages": messages,
        "temperature": 0.6,
        "max_tokens": 512,
        "top_p": 0.95,
        "stream": False,
        "thinking": {"type": "disabled"},
    }

    if tools:
        body["tools"] = tools

    t0 = time.ticks_ms()
    result = https_post_json(_LLM_HOST, "/v1/chat/completions", headers, body)
    elapsed = time.ticks_diff(time.ticks_ms(), t0)

    choice = result["choices"][0]
    message = choice["message"]
    stop_reason = choice.get("finish_reason", "unknown")

    # Usage logging
    usage = result.get("usage", {})
    print(f"[llm] {elapsed}ms | {usage.get('prompt_tokens','?')}+{usage.get('completion_tokens','?')} tok | stop={stop_reason}")

    # Extract text
    text = message.get("content")

    # Extract tool calls (OpenAI format)
    raw_tool_calls = message.get("tool_calls")
    tool_calls = None

    if raw_tool_calls:
        tool_calls = []
        for tc in raw_tool_calls:
            fn = tc.get("function", {})
            # arguments comes as a JSON string — parse it
            args_str = fn.get("arguments", "{}")
            try:
                args = json.loads(args_str)
            except:
                args = {}

            tool_calls.append({
                "id": tc.get("id", ""),
                "name": fn.get("name", ""),
                "arguments": args,
            })

    return {
        "text": text,
        "tool_calls": tool_calls,
        "stop_reason": stop_reason,
    }