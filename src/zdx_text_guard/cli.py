"""CLI for zdx-text-guard: install, uninstall, enable, disable, scan."""

import argparse
import json
import os
import stat
import sys

from .detectors import scan_text

_HOOKS_DIR = os.path.expanduser("~/.claude/hooks")
_SETTINGS_FILE = os.path.expanduser("~/.claude/settings.json")
_ENABLED_FILE = os.path.join(_HOOKS_DIR, "text_guard.enabled")
_SHELL_SHIM = os.path.join(_HOOKS_DIR, "text_guard.sh")

_SHIM_CONTENT = """\
#!/usr/bin/env bash
set -euo pipefail
exec python3 -m zdx_text_guard.hook
"""

_HOOK_ENTRY = {
    "matcher": "",
    "hooks": [
        {"type": "command", "command": "~/.claude/hooks/text_guard.sh"}
    ],
}


def _read_settings():
    if os.path.exists(_SETTINGS_FILE):
        with open(_SETTINGS_FILE) as f:
            return json.load(f)
    return {}


def _write_settings(settings):
    os.makedirs(os.path.dirname(_SETTINGS_FILE), exist_ok=True)
    with open(_SETTINGS_FILE, "w") as f:
        json.dump(settings, f, indent=2, ensure_ascii=False)
        f.write("\n")


def _hook_matches(entry):
    """Check if a hook entry matches our text_guard hook."""
    hooks = entry.get("hooks", [])
    return any("text_guard.sh" in h.get("command", "") for h in hooks)


def cmd_install(args):
    # 1. Create hooks dir
    os.makedirs(_HOOKS_DIR, exist_ok=True)

    # 2. Write shell shim
    with open(_SHELL_SHIM, "w") as f:
        f.write(_SHIM_CONTENT)
    os.chmod(_SHELL_SHIM, os.stat(_SHELL_SHIM).st_mode | stat.S_IEXEC)

    # 3. Merge hook entry into settings.json
    settings = _read_settings()
    hooks = settings.setdefault("hooks", {})
    pre_tool = hooks.setdefault("PreToolUse", [])

    if not any(_hook_matches(e) for e in pre_tool):
        pre_tool.append(_HOOK_ENTRY)
        _write_settings(settings)
        print("Added text_guard hook to settings.json")
    else:
        print("Hook entry already exists in settings.json")

    # 4. Enable
    open(_ENABLED_FILE, "a").close()

    print("Installed. Hook is enabled.")


def cmd_uninstall(args):
    # Remove hook entry from settings.json
    if os.path.exists(_SETTINGS_FILE):
        settings = _read_settings()
        pre_tool = settings.get("hooks", {}).get("PreToolUse", [])
        filtered = [e for e in pre_tool if not _hook_matches(e)]
        if len(filtered) != len(pre_tool):
            settings["hooks"]["PreToolUse"] = filtered
            if not filtered:
                del settings["hooks"]["PreToolUse"]
            if not settings["hooks"]:
                del settings["hooks"]
            _write_settings(settings)
            print("Removed hook entry from settings.json")

    # Remove generated files
    for path in (_SHELL_SHIM, _ENABLED_FILE):
        if os.path.exists(path):
            os.remove(path)
            print(f"Removed {path}")

    print("Uninstalled.")


def cmd_enable(args):
    os.makedirs(_HOOKS_DIR, exist_ok=True)
    open(_ENABLED_FILE, "a").close()
    print("Text guard enabled.")


def cmd_disable(args):
    if os.path.exists(_ENABLED_FILE):
        os.remove(_ENABLED_FILE)
    print("Text guard disabled.")


def cmd_scan(args):
    if args.text == "-":
        text = sys.stdin.read()
    else:
        text = args.text

    result = scan_text(text)
    print(json.dumps(result, indent=2, ensure_ascii=False))

    if result["decision"] == "deny":
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        prog="zdx-text-guard",
        description="Unicode and delimiter injection detection for Claude Code",
    )
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("install", help="Install Claude Code hooks")
    sub.add_parser("uninstall", help="Remove Claude Code hooks")
    sub.add_parser("enable", help="Enable text guard")
    sub.add_parser("disable", help="Disable text guard")

    scan_p = sub.add_parser("scan", help="Scan text for issues")
    scan_p.add_argument("text", help='Text to scan (use "-" for stdin)')

    args = parser.parse_args()

    commands = {
        "install": cmd_install,
        "uninstall": cmd_uninstall,
        "enable": cmd_enable,
        "disable": cmd_disable,
        "scan": cmd_scan,
    }

    if args.command in commands:
        commands[args.command](args)
    else:
        parser.print_help()
        sys.exit(1)
