"""
framework/skill_registry.py — Decorator-based skill registry for Pico W.

Turns decorated Python functions into OpenAI-compatible tool definitions
that the LLM can call. Handles registration, schema generation, and dispatch.

Usage:
    from framework.skill_registry import skill, registry

    @skill(
        id="add_numbers",
        desc="Add two numbers together",
        params={
            "a": {"type": "number", "description": "First number"},
            "b": {"type": "number", "description": "Second number"},
        }
    )
    def add_numbers(a, b):
        return str(a + b)

    registry.register(add_numbers)
    print(registry.tool_defs())
    print(registry.execute("add_numbers", {"a": 3, "b": 4}))
"""

import json

MAX_RESULT_LEN = 500  # truncate tool results to this length

# MicroPython doesn't allow setting attributes on function objects.
# Store metadata here, keyed by function id().
_skill_meta = {}  # id(fn) -> {"id": str, "desc": str, "params": dict}


def skill(skill_id, desc, params=None):
    """
    Decorator that registers tool metadata for a function.

    Args:
        skill_id: unique skill identifier (becomes the function/tool name for LLM)
        desc:     short description (shown to LLM in tool list)
        params:   dict of param_name -> {type, description, enum?, ...}
                  or None if the skill takes no parameters
    """
    def decorator(fn):
        _skill_meta[id(fn)] = {
            "id": skill_id,
            "desc": desc,
            "params": params or {},
        }
        return fn
    return decorator


def _get_meta(fn):
    """Get skill metadata for a decorated function, or None."""
    return _skill_meta.get(id(fn))


class SkillRegistry:
    """
    Collects @skill-decorated functions and provides:
      - tool_defs()  -> OpenAI tools array (built once, cached)
      - execute()    -> dispatch a tool call by name
      - summary()    -> human-readable skill list for system prompt
    """

    def __init__(self):
        self._skills = {}       # skill_id -> (fn, meta)
        self._tool_defs = None  # cached tool definitions

    def register(self, fn):
        """Register a @skill-decorated function."""
        meta = _get_meta(fn)
        if meta is None:
            raise ValueError(f"Function is not decorated with @skill")
        sid = meta["id"]
        if sid in self._skills:
            raise ValueError(f"Duplicate skill id: {sid}")
        self._skills[sid] = (fn, meta)
        self._tool_defs = None  # invalidate cache

    def tool_defs(self):
        """
        Returns list of OpenAI-compatible tool definitions.
        Built once, then cached. Rebuilds if new skills are registered.
        """
        if self._tool_defs is not None:
            return self._tool_defs

        tools = []
        for sid, (fn, meta) in self._skills.items():
            # Build JSON Schema for parameters
            properties = {}
            required = []
            for pname, pinfo in meta["params"].items():
                prop = {"type": pinfo.get("type", "string")}
                if "description" in pinfo:
                    prop["description"] = pinfo["description"]
                if "enum" in pinfo:
                    prop["enum"] = pinfo["enum"]
                properties[pname] = prop
                # All params are required unless marked optional
                if not pinfo.get("optional", False):
                    required.append(pname)

            tools.append({
                "type": "function",
                "function": {
                    "name": sid,
                    "description": meta["desc"],
                    "parameters": {
                        "type": "object",
                        "properties": properties,
                        "required": required,
                    },
                },
            })

        self._tool_defs = tools
        return tools

    def execute(self, name, arguments):
        """
        Dispatch a tool call. Returns result as string.

        Args:
            name:      skill id
            arguments: dict of parameters

        Returns: string result (truncated to MAX_RESULT_LEN)
        Never raises — errors are returned as error strings.
        """
        entry = self._skills.get(name)
        if entry is None:
            return f"[error] Unknown skill: {name}"

        fn, meta = entry
        try:
            result = fn(**arguments)
            # Ensure result is a string
            if not isinstance(result, str):
                result = json.dumps(result)
            # Truncate
            if len(result) > MAX_RESULT_LEN:
                result = result[:MAX_RESULT_LEN] + "...(truncated)"
            return result
        except Exception as e:
            return f"[error] {name} failed: {type(e).__name__}: {e}"

    def summary(self):
        """
        One-line-per-skill summary for system prompt injection.
        Keeps it compact to save tokens.
        """
        lines = []
        for sid, (fn, meta) in self._skills.items():
            params = ", ".join(meta["params"].keys()) if meta["params"] else "none"
            lines.append(f"- {sid}({params}): {meta['desc']}")
        return "\n".join(lines)

    def skill_count(self):
        return len(self._skills)

    def skill_ids(self):
        return list(self._skills.keys())


# Global registry instance — skills register to this by default
registry = SkillRegistry()