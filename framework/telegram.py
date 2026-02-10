"""
framework/telegram.py — Telegram Bot API client for Pico W.

Three functions, all synchronous:
  - tg_get_me(token)         → bot info dict (validates token)
  - tg_get_updates(token, offset, timeout) → list of update dicts
  - tg_send_message(token, chat_id, text)  → sent message dict

Uses framework/http.py underneath. Long-polling with configurable timeout.
"""

from framework.http import https_get_json, https_post_json

TG_HOST = "api.telegram.org"


def _api_path(token, method):
    return f"/bot{token}/{method}"


def tg_get_me(token):
    """
    Call getMe — validates the bot token and returns bot info.
    Returns: {"id": 123, "is_bot": true, "first_name": "...", "username": "..."}
    """
    path = _api_path(token, "getMe")
    result = https_get_json(TG_HOST, path)
    if not result.get("ok"):
        raise ValueError(f"getMe failed: {result.get('description', result)}")
    return result["result"]


def tg_get_updates(token, offset=None, timeout=30):
    """
    Long-poll for new messages.

    Args:
        token:   bot token string
        offset:  update_id to start from (None = all pending)
        timeout: long-poll timeout in seconds (server holds connection open)

    Returns: list of update dicts, may be empty.

    Each update looks like:
    {
        "update_id": 123456,
        "message": {
            "message_id": 1,
            "from": {"id": 789, "first_name": "Arjun", ...},
            "chat": {"id": 789, ...},
            "text": "Hello bot"
        }
    }
    """
    params = f"timeout={timeout}"
    if offset is not None:
        params += f"&offset={offset}"

    path = _api_path(token, f"getUpdates?{params}")

    # Use the long-poll timeout + 10s buffer for our socket timeout
    # The Telegram server will hold the connection for `timeout` seconds
    # before returning an empty result if no updates arrive.
    #
    # We use https_get_json which has a 60s socket timeout — fine for
    # timeout<=30. For longer polls, increase socket timeout in http.py.
    result = https_get_json(TG_HOST, path)

    if not result.get("ok"):
        raise ValueError(f"getUpdates failed: {result.get('description', result)}")

    return result.get("result", [])


def tg_send_message(token, chat_id, text, parse_mode=None):
    """
    Send a text message to a chat.

    Args:
        token:      bot token
        chat_id:    integer chat/user ID
        text:       message text (max 4096 chars, truncated here)
        parse_mode: optional "Markdown" or "HTML"

    Returns: the sent message dict
    """
    # Telegram max message length is 4096
    if len(text) > 4000:
        text = text[:4000] + "\n...(truncated)"

    body = {
        "chat_id": chat_id,
        "text": text,
    }
    if parse_mode:
        body["parse_mode"] = parse_mode

    path = _api_path(token, "sendMessage")
    result = https_post_json(TG_HOST, path, {}, body)

    if not isinstance(result, dict) or not result.get("ok"):
        desc = result.get("description", str(result)) if isinstance(result, dict) else str(result)
        raise ValueError(f"sendMessage failed: {desc}")

    return result["result"]