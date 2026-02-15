"""Claude Code hook protocol — reads stdin JSON, runs pipeline, writes stdout JSON.

Invoked as: python3 -m zdx_text_guard.hook
"""

import json
import os
import sys

from .detectors import run_pipeline

_ENABLED_FILE = os.path.expanduser("~/.claude/hooks/text_guard.enabled")


def get_text_payload(event):
    """Extract scannable text from a Claude Code tool event."""
    tool = event.get("tool_name", "")
    tool_input = event.get("tool_input", {}) or {}

    if tool == "Bash":
        return tool_input.get("command", "") or "", "command"
    if tool == "Write":
        return tool_input.get("content", "") or "", "content"
    if tool == "Edit":
        parts = []
        for key in ("old_string", "new_string"):
            v = tool_input.get(key, "")
            if v:
                parts.append(v)
        return "\n".join(parts), "old_string+new_string"
    # Fallback: scan all string values
    return json.dumps(tool_input, ensure_ascii=False), "tool_input(json)"


def build_updated_input(event, cleaned_text, field):
    """Reconstruct tool_input with sanitized text where possible."""
    tool = event.get("tool_name", "")
    tool_input = event.get("tool_input", {}) or {}

    if tool == "Bash" and field == "command":
        return {**tool_input, "command": cleaned_text}
    if tool == "Write" and field == "content":
        return {**tool_input, "content": cleaned_text}
    # For Edit and generic, don't attempt partial reconstruction
    return None


def main():
    if not os.path.exists(_ENABLED_FILE):
        sys.exit(0)

    raw = sys.stdin.read()
    if not raw.strip():
        sys.exit(0)

    event = json.loads(raw)
    text, field = get_text_payload(event)
    if not text:
        sys.exit(0)

    decision, reasons, cleaned = run_pipeline(text)

    if not reasons:
        sys.exit(0)

    reason_str = "; ".join(reasons)

    out = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": reason_str,
        }
    }

    if decision == "allow" and cleaned != text:
        updated = build_updated_input(event, cleaned, field)
        if updated is not None:
            out["hookSpecificOutput"]["updatedInput"] = updated

    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
