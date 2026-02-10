"""
framework/heartbeat.py — Timer-driven periodic checks.

Runs lightweight checks between Telegram poll cycles.
Checks can send alerts directly to Telegram if something needs attention.

Usage:
    hb = Heartbeat(send_fn)
    hb.register("temp", 60, check_temp)     # every 60s
    hb.register("memory", 300, check_mem)   # every 5min

    # In main loop:
    while True:
        poll_telegram(...)
        hb.tick()
"""

import time


class Heartbeat:
    """
    Simple timer-based check scheduler.
    No async, no threads — just call tick() regularly from the main loop.
    """

    def __init__(self, send_fn):
        """
        Args:
            send_fn: callable(text) — sends an alert message (e.g. to Telegram)
        """
        self._send = send_fn
        self._checks = []  # list of {name, interval_ms, fn, last_run_ms}

    def register(self, name, interval_s, fn):
        """
        Register a periodic check.

        Args:
            name:       human-readable label (for logging)
            interval_s: how often to run, in seconds
            fn:         callable() -> str or None
                        return a string to send an alert, None to stay silent
        """
        self._checks.append({
            "name": name,
            "interval_ms": interval_s * 1000,
            "fn": fn,
            "last_run_ms": 0,  # run immediately on first tick
        })

    def tick(self):
        """
        Called from the main loop. Runs any checks that are due.
        Returns number of checks that fired.
        """
        now = time.ticks_ms()
        fired = 0

        for check in self._checks:
            elapsed = time.ticks_diff(now, check["last_run_ms"])
            if elapsed >= check["interval_ms"]:
                check["last_run_ms"] = now
                try:
                    result = check["fn"]()
                    if result:
                        # Check returned an alert message — send it
                        print(f"[heartbeat] {check['name']}: {result[:60]}")
                        try:
                            self._send(result)
                        except Exception as e:
                            print(f"[heartbeat] send failed: {e}")
                    fired += 1
                except Exception as e:
                    print(f"[heartbeat] {check['name']} error: {e}")

        return fired

    def check_count(self):
        return len(self._checks)