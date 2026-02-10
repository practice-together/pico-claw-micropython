"""
framework/http.py — Minimal HTTPS client for MicroPython on Pico W.

No dependency on urequests. Uses raw sockets + ussl for full control
over TLS, write buffering, and response parsing.

Designed for two consumers:
  - LLM client (POST JSON, large responses)
  - Telegram Bot API (GET + POST JSON, moderate responses)
"""

import socket
import ssl
import json
import gc
import time


def https_request(method, host, path, headers=None, body=None):
    """
    Low-level HTTPS request. Returns (status_code, parsed_json).

    Args:
        method:  "GET" or "POST"
        host:    e.g. "api.moonshot.ai"
        path:    e.g. "/v1/chat/completions"
        headers: dict of extra headers (Authorization, etc.)
        body:    bytes or str — raw body to send (None for GET)

    Returns:
        (status_code: int, data: dict|list)

    Raises:
        OSError on network/TLS failures
        ValueError on malformed responses
    """
    if headers is None:
        headers = {}

    # Encode body if string
    if isinstance(body, str):
        body = body.encode("utf-8")

    # Resolve DNS + connect
    ai = socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)
    addr = ai[0][-1]

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(60)  # generous timeout for LLM calls

    ssock = None
    try:
        sock.connect(addr)

        # TLS wrap
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.verify_mode = ssl.CERT_NONE  # Pico W has no CA store
        ssock = ctx.wrap_socket(sock, server_hostname=host)

        # -- Build request as single bytes object --
        content_length = len(body) if body else 0

        req_lines = [
            f"{method} {path} HTTP/1.1",
            f"Host: {host}",
        ]

        if body:
            req_lines.append(f"Content-Type: application/json")
            req_lines.append(f"Content-Length: {content_length}")

        for k, v in headers.items():
            req_lines.append(f"{k}: {v}")

        req_lines.append("Connection: close")
        req_lines.append("")  # blank line before body
        req_lines.append("")  # triggers the \r\n\r\n

        header_bytes = "\r\n".join(req_lines).encode("utf-8")

        if body:
            payload = header_bytes + body
        else:
            payload = header_bytes

        # Write in chunks — ussl has small internal buffers
        mv = memoryview(payload)
        sent = 0
        while sent < len(payload):
            n = ssock.write(mv[sent:sent + 2048])
            if n is None:
                time.sleep(0.05)
                continue
            sent += n

        payload = None  # free
        gc.collect()

        # -- Read response --
        chunks = []
        while True:
            try:
                chunk = ssock.read(1024)
                if not chunk:
                    break
                chunks.append(chunk)
            except OSError:
                break

        raw = b"".join(chunks)
        chunks = None
        gc.collect()

        # Split headers from body
        sep = raw.find(b"\r\n\r\n")
        if sep == -1:
            raise ValueError("Malformed HTTP response — no header/body separator")

        resp_header_str = raw[:sep].decode()
        resp_body = raw[sep + 4:]
        raw = None
        gc.collect()

        # Parse status code
        status_line = resp_header_str.split("\r\n")[0]
        status_code = int(status_line.split(" ")[1])

        # Handle chunked transfer encoding
        if "transfer-encoding: chunked" in resp_header_str.lower():
            resp_body = _decode_chunked(resp_body)

        # Parse JSON
        data = json.loads(resp_body)
        resp_body = None
        gc.collect()

        return status_code, data

    finally:
        if ssock:
            try:
                ssock.close()
            except:
                pass
        try:
            sock.close()
        except:
            pass


def _decode_chunked(data):
    """Decode HTTP chunked transfer encoding."""
    decoded = bytearray()
    i = 0
    while i < len(data):
        line_end = data.find(b"\r\n", i)
        if line_end == -1:
            break
        chunk_size = int(data[i:line_end], 16)
        if chunk_size == 0:
            break
        start = line_end + 2
        decoded.extend(data[start:start + chunk_size])
        i = start + chunk_size + 2
    return bytes(decoded)


# ---------------------------------------------------------------------------
# Convenience wrappers
# ---------------------------------------------------------------------------

def https_post_json(host, path, headers, body_dict):
    """
    POST JSON, return parsed response dict.
    Raises ValueError on HTTP 4xx/5xx with error message.
    """
    body = json.dumps(body_dict)
    status, data = https_request("POST", host, path, headers, body)

    if status >= 400:
        # Try to extract API error message
        if isinstance(data, dict):
            err = data.get("error", {})
            if isinstance(err, dict):
                msg = err.get("message", str(data))
            else:
                msg = str(err)
        else:
            msg = str(data)
        raise ValueError(f"HTTP {status}: {msg}")

    return data


def https_get_json(host, path, headers=None):
    """
    GET request, return parsed response dict.
    Raises ValueError on HTTP 4xx/5xx.
    """
    status, data = https_request("GET", host, path, headers)

    if status >= 400:
        if isinstance(data, dict):
            msg = data.get("description", str(data))
        else:
            msg = str(data)
        raise ValueError(f"HTTP {status}: {msg}")

    return data