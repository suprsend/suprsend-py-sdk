#!/usr/bin/env python3
"""PreToolUse hook to block agent access to restricted folders."""

import json
import os
import re
import sys
from pathlib import Path

BLOCKED_DIRS = ("main_internal",)
PATH_ARG_KEYS = ("Path", "path", "AbsolutePath", "TargetFile", "DirectoryPath", "SearchPath")


def path_targets_blocked_dir(raw_path: str, cwd: str) -> bool:
    if not raw_path:
        return False

    candidates = [Path(raw_path)]
    try:
        base = Path(cwd) if cwd else Path.cwd()
        resolved = Path(os.path.realpath(raw_path if os.path.isabs(raw_path) else base / raw_path))
        candidates.append(resolved)
    except OSError:
        pass

    for candidate in candidates:
        if any(part in BLOCKED_DIRS for part in candidate.parts):
            return True
    return False


def command_targets_blocked_dir(command: str) -> bool:
    if not command:
        return False
    return any(re.search(rf"\b{re.escape(name)}\b", command) for name in BLOCKED_DIRS)


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        print(json.dumps({"decision": "allow"}))
        return
    cwd = str(payload.get("cwd") or "")
    tool_call = payload.get("toolCall") or {}
    tool_name = str(tool_call.get("name") or "")
    args = tool_call.get("args") or {}

    if tool_name == "run_command":
        command = str(args.get("CommandLine") or args.get("command") or "")
        if path_targets_blocked_dir(cwd, cwd) or command_targets_blocked_dir(command):
            print(
                json.dumps(
                    {
                        "decision": "deny",
                        "reason": "Access to main_internal is blocked by .agents/hooks.json.",
                    }
                )
            )
            return
    else:
        for key in PATH_ARG_KEYS:
            value = args.get(key)
            if isinstance(value, str) and path_targets_blocked_dir(value, cwd):
                print(
                    json.dumps(
                        {
                            "decision": "deny",
                            "reason": f"Access to protected folder is blocked: {value}",
                        }
                    )
                )
                return

    print(json.dumps({"decision": "allow"}))


if __name__ == "__main__":
    main()
