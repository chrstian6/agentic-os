#!/usr/bin/env python3
"""Walkie hook entry: `walkie_hook.py <SessionStart|UserPromptSubmit|PreToolUse|PostToolUse|Stop|SessionEnd>`.

Never breaks a session: any error is logged to state/hook-errors.log and the hook exits 0.
"""
import os
import sys

import _boot


def main():
    event = sys.argv[1] if len(sys.argv) > 1 else ""
    root = _boot.load()
    data = _boot.payload()
    sid, cwd = data.get("session_id"), data.get("cwd") or os.getcwd()
    if not sid or data.get("agent_id"):          # subagents get no walkie; their edits show as claims
        return 0
    try:
        from runtime import walkie, walkie_watch
        pid = walkie.find_claude_pid()
        text = ""
        if event == "SessionStart":
            if data.get("source") == "compact":    # same session, same process: nothing to re-register
                walkie.on_tool(cwd, sid, pid)
            else:
                text = walkie.on_session_start(cwd, sid, pid)
        elif event == "UserPromptSubmit":
            text = walkie.on_prompt(cwd, sid, data.get("prompt") or "", pid)
        elif event == "PreToolUse":
            decision, text = walkie_watch.on_pre_tool(cwd, sid, data, pid)
            if decision:                       # a lock held by another live session: deny or ask
                _boot.emit({"hookSpecificOutput": {"hookEventName": event, "permissionDecision": decision,
                                                   "permissionDecisionReason": text}})
                return 0
        elif event == "PostToolUse":
            walkie_watch.on_post_tool(cwd, sid, data, pid)
        elif event == "Stop":
            if not data.get("stop_hook_active"):     # already continuing because of a block: never block twice
                text = walkie.on_stop(cwd, sid)
        elif event == "SessionEnd":
            walkie.on_session_end(cwd, sid)
    except Exception as exc:
        _boot.note_error(root, "walkie." + event, exc)
        return 0
    if text and event == "Stop":
        _boot.emit({"decision": "block", "reason": text})
    elif text:
        _boot.emit({"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}})
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
