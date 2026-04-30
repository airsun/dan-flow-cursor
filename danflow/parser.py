"""Shared JSONL parser — handles Cursor, Claude Code, and Codex formats.

Produces a unified Message dict from raw JSONL lines.
Stateless: no side effects, safe to call from any context.
"""

from __future__ import annotations

import json
import re

HARD_INPUT_TOOLS = {"AskUserQuestion", "AskQuestion"}

_THINKING_STARTS = [
    "The user", "Let me", "I need", "I'll", "I can", "I should",
    "Now I", "Looking at", "This is", "OK,", "Alright", "Good",
    "Excellent", "Wait", "Actually", "Hmm", "Interesting", "From",
    "I have", "I see", "I want", "I realize", "Now let", "Great",
    "Perfect", "So the", "Based on", "Given", "I already",
    "The watcher", "The key", "Both", "For the", "Now the",
    "Key insight", "This means", "Since", "My plan",
]


def is_thinking_content(text: str) -> bool:
    t = text.strip()
    if not t or len(t) < 15:
        return False
    if re.search(r"^#{1,3}\s", t, re.MULTILINE):
        return False
    if re.match(r"^[\u4e00-\u9fff]", t):
        return False
    if t.startswith("```") or t.startswith("|"):
        return False
    return any(t.startswith(s) for s in _THINKING_STARTS)


def parse_cursor_line(raw: str) -> dict | None:
    obj = json.loads(raw)
    role = obj.get("role", "")
    parts = obj.get("message", {}).get("content", [])
    text = ""
    for p in parts:
        if isinstance(p, dict) and p.get("type") == "text":
            text = p["text"]
            break
    if not text:
        return None
    if role == "assistant":
        role = "thinking" if is_thinking_content(text) else "assistant"
    return {
        "role": role, "text": text, "ts": None,
        "tool_name": None, "tool_input_summary": None,
        "has_hard_input": False, "hard_question": None,
    }


def parse_claude_line(raw: str) -> dict | None:
    obj = json.loads(raw)
    t = obj.get("type", "")
    ts = obj.get("timestamp", "")

    if t in ("user", "assistant"):
        msg = obj.get("message", {})
        content = msg.get("content", "")
        hard_input = False
        hard_question = ""
        tool_name = None
        tool_input_summary = None

        if isinstance(content, list):
            text = " ".join(
                c.get("text", "") for c in content
                if isinstance(c, dict) and c.get("type") == "text"
            )
            if t == "assistant":
                for c in content:
                    if isinstance(c, dict) and c.get("type") == "tool_use":
                        tname = c.get("name", "")
                        if not tool_name:
                            tool_name = tname
                            inp = c.get("input", {})
                            tool_input_summary = str(inp)[:200]
                        if tname in HARD_INPUT_TOOLS:
                            hard_input = True
                            inp = c.get("input", {})
                            qs = inp.get("questions", inp.get("question", ""))
                            if isinstance(qs, list) and qs:
                                hard_question = qs[0].get("question", "")
                            elif isinstance(qs, str):
                                hard_question = qs
                            break
        else:
            text = str(content)

        if not text and not hard_input:
            return None

        role = t
        if role == "assistant":
            role = "thinking" if is_thinking_content(text) else "assistant"

        return {
            "role": role, "text": text or hard_question, "ts": ts,
            "tool_name": tool_name, "tool_input_summary": tool_input_summary,
            "has_hard_input": hard_input, "hard_question": hard_question or None,
        }

    elif t == "progress":
        data = obj.get("data", {})
        desc = data.get("hookName", data.get("type", t))
        return {
            "role": "progress", "text": f"[{desc}]", "ts": ts,
            "tool_name": None, "tool_input_summary": None,
            "has_hard_input": False, "hard_question": None,
        }

    return None


def extract_codex_session_meta(raw: str) -> dict | None:
    """Extract Codex session metadata from a `session_meta` JSONL line."""
    obj = json.loads(raw)
    if obj.get("type") != "session_meta":
        return None
    payload = obj.get("payload") or {}
    git = payload.get("git") if isinstance(payload.get("git"), dict) else {}
    return {
        "id": payload.get("id"),
        "cwd": payload.get("cwd"),
        "git_remote": git.get("repository_url"),
        "originator": payload.get("originator"),
        "source": payload.get("source"),
        "timestamp": obj.get("timestamp") or payload.get("timestamp"),
    }


def _codex_text_from_payload(payload: dict) -> str:
    message = payload.get("message")
    if isinstance(message, str):
        return message
    if isinstance(message, list):
        return " ".join(str(part) for part in message if part)
    text_elements = payload.get("text_elements")
    if isinstance(text_elements, list):
        return " ".join(
            str(part.get("text", ""))
            for part in text_elements
            if isinstance(part, dict)
        ).strip()
    return ""


def _codex_progress(
    text: str,
    ts: str | None,
    *,
    tool_name: str | None = None,
    tool_input_summary: str | None = None,
) -> dict:
    return {
        "role": "progress", "text": text, "ts": ts,
        "tool_name": tool_name, "tool_input_summary": tool_input_summary,
        "has_hard_input": False, "hard_question": None,
    }


def parse_codex_line(raw: str) -> dict | None:
    """Parse a Codex session JSONL line into a unified Message dict.

    Codex files contain metadata, visible conversation events, and lower-level
    model/tool traces. We keep the conversation spine visible and summarize
    tools without ingesting full command output.
    """
    obj = json.loads(raw)
    ts = obj.get("timestamp")
    record_type = obj.get("type")
    payload = obj.get("payload") or {}
    if not isinstance(payload, dict):
        return None

    if record_type == "event_msg":
        ptype = payload.get("type")
        if ptype == "user_message":
            text = _codex_text_from_payload(payload)
            if not text:
                return None
            return {
                "role": "user", "text": text, "ts": ts,
                "tool_name": None, "tool_input_summary": None,
                "has_hard_input": False, "hard_question": None,
            }
        if ptype == "agent_message":
            text = _codex_text_from_payload(payload)
            if not text:
                return None
            return {
                "role": "assistant", "text": text, "ts": ts,
                "tool_name": None, "tool_input_summary": None,
                "has_hard_input": False, "hard_question": None,
                "phase": payload.get("phase"),
            }
        if ptype == "exec_command_end":
            command = str(payload.get("command") or "").strip()
            status = payload.get("status")
            exit_code = payload.get("exit_code")
            label = f"exec_command_end exit={exit_code}" if exit_code is not None else "exec_command_end"
            if status:
                label = f"{label} status={status}"
            summary = command[:200] if command else None
            return _codex_progress(f"[{label}]", ts, tool_name="exec_command", tool_input_summary=summary)
        if ptype == "patch_apply_end":
            status = payload.get("status")
            label = f"patch_apply_end status={status}" if status else "patch_apply_end"
            return _codex_progress(f"[{label}]", ts, tool_name="apply_patch")
        if ptype in ("task_started", "task_complete"):
            return _codex_progress(f"[{ptype}]", ts)
        return None

    if record_type == "response_item":
        ptype = payload.get("type")
        if ptype in ("function_call", "custom_tool_call"):
            name = payload.get("name") or payload.get("call_id") or ptype
            args = payload.get("arguments", payload.get("input", ""))
            summary = args if isinstance(args, str) else str(args)
            return _codex_progress(
                f"[tool call: {name}]",
                ts,
                tool_name=str(name),
                tool_input_summary=summary[:200] if summary else None,
            )
        return None

    return None


def parse_line(raw: str, source: str) -> dict | None:
    """Parse a single JSONL line. Returns None for unparseable/irrelevant lines."""
    if source.startswith("cursor"):
        return parse_cursor_line(raw)
    if source.startswith("claude"):
        return parse_claude_line(raw)
    if source == "codex":
        return parse_codex_line(raw)
    return None
