"""
framework/agent_loop.py — The agentic tool-calling loop.

receive -> LLM -> tool_call -> execute -> LLM -> respond

This is the Pico equivalent of tia-bot-framework's agent_loop.rs.
Simplified: no sub-agents, no approval gates, no streaming.
"""

import gc
import json

from framework.llm import llm_chat

MAX_ITERATIONS = 5  # prevent runaway tool-call loops


def agent_turn(user_message, registry, system_prompt):
    """
    Run one complete agent turn: user message in, final text out.

    The loop:
      1. Build messages with system prompt + user message
      2. Call LLM with tool definitions
      3. If LLM returns tool_calls, execute them via registry
      4. Append tool results, call LLM again
      5. Repeat until LLM returns text (or max iterations)

    Args:
        user_message:  string from the user
        registry:      SkillRegistry instance with registered skills
        system_prompt: string (soul + skill summary)

    Returns: final assistant text response (string)
    """
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message},
    ]

    tools = registry.tool_defs() if registry.skill_count() > 0 else None

    for i in range(MAX_ITERATIONS):
        gc.collect()
        print(f"[agent] iteration {i+1}/{MAX_ITERATIONS}")

        result = llm_chat(messages, tools)

        # If no tool calls, we're done — return the text
        if not result["tool_calls"]:
            return result["text"] or "(no response)"

        # Build the assistant message with tool_calls for history.
        # OpenAI format: assistant message must include the tool_calls array
        # so the model knows what it asked for when it sees the results.
        assistant_msg = {
            "role": "assistant",
            "content": result["text"],  # may be None, that's ok
            "tool_calls": [],
        }

        for tc in result["tool_calls"]:
            assistant_msg["tool_calls"].append({
                "id": tc["id"],
                "type": "function",
                "function": {
                    "name": tc["name"],
                    "arguments": json.dumps(tc["arguments"]),
                },
            })

        messages.append(assistant_msg)

        # Execute each tool call and append results
        for tc in result["tool_calls"]:
            print(f"[tool] {tc['name']}({tc['arguments']})")
            output = registry.execute(tc["name"], tc["arguments"])
            print(f"[tool] -> {output[:80]}{'...' if len(output)>80 else ''}")

            messages.append({
                "role": "tool",
                "tool_call_id": tc["id"],
                "content": output,
            })

        gc.collect()

    return "I reached the maximum number of tool calls. Please try a simpler request."