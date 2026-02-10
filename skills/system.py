"""
skills/system.py — System info skills (no hardware required).
"""

import gc
import time

from framework.skill_registry import skill


@skill(
    skill_id="get_uptime",
    desc="Get how long the Pico has been running since last reboot, in seconds",
    params={}
)
def get_uptime():
    secs = time.ticks_ms() // 1000
    mins = secs // 60
    hrs = mins // 60
    if hrs > 0:
        return f"{hrs}h {mins % 60}m {secs % 60}s"
    elif mins > 0:
        return f"{mins}m {secs % 60}s"
    return f"{secs}s"


@skill(
    skill_id="get_free_memory",
    desc="Get available free RAM in bytes",
    params={}
)
def get_free_memory():
    gc.collect()
    return f"{gc.mem_free()} bytes free"