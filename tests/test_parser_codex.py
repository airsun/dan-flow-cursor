"""Tests for Codex JSONL parsing."""

import json

import pytest

from danflow.parser import extract_codex_session_meta, parse_line


def line(record_type: str, payload: dict, timestamp: str = "2026-04-29T04:04:26.161Z") -> str:
    return json.dumps({"type": record_type, "timestamp": timestamp, "payload": payload})


def test_extract_codex_session_meta():
    raw = line(
        "session_meta",
        {
            "id": "019dd768-9eda",
            "cwd": "/Users/gunegg/Works/vibe-me/dan-flow-cursor",
            "originator": "Codex Desktop",
            "source": "vscode",
            "git": {"repository_url": "git@github.com:airsun/dan-flow-cursor.git"},
        },
    )

    meta = extract_codex_session_meta(raw)

    assert meta == {
        "id": "019dd768-9eda",
        "cwd": "/Users/gunegg/Works/vibe-me/dan-flow-cursor",
        "git_remote": "git@github.com:airsun/dan-flow-cursor.git",
        "originator": "Codex Desktop",
        "source": "vscode",
        "timestamp": "2026-04-29T04:04:26.161Z",
    }


@pytest.mark.parametrize(
    "payload_type,expected_role",
    [
        ("user_message", "user"),
        ("agent_message", "assistant"),
    ],
)
def test_parse_codex_visible_messages(payload_type, expected_role):
    raw = line("event_msg", {"type": payload_type, "message": "hello codex", "phase": "final_answer"})

    parsed = parse_line(raw, "codex")

    assert parsed["role"] == expected_role
    assert parsed["text"] == "hello codex"
    assert parsed["ts"] == "2026-04-29T04:04:26.161Z"
    assert parsed["has_hard_input"] is False


def test_parse_codex_tool_event_is_compact_progress():
    raw = line(
        "event_msg",
        {
            "type": "exec_command_end",
            "command": "pytest -q",
            "exit_code": 0,
            "status": "completed",
            "stdout": "large output that must not be copied into the message",
        },
    )

    parsed = parse_line(raw, "codex")

    assert parsed["role"] == "progress"
    assert parsed["text"] == "[exec_command_end exit=0 status=completed]"
    assert parsed["tool_name"] == "exec_command"
    assert parsed["tool_input_summary"] == "pytest -q"
    assert "large output" not in parsed["text"]


def test_parse_codex_function_call_is_compact_progress():
    raw = line(
        "response_item",
        {"type": "function_call", "name": "exec_command", "arguments": "{\"cmd\":\"pytest -q\"}"},
    )

    parsed = parse_line(raw, "codex")

    assert parsed["role"] == "progress"
    assert parsed["text"] == "[tool call: exec_command]"
    assert parsed["tool_name"] == "exec_command"
    assert parsed["tool_input_summary"] == "{\"cmd\":\"pytest -q\"}"


@pytest.mark.parametrize(
    "record",
    [
        line("session_meta", {"id": "abc"}),
        line("event_msg", {"type": "token_count"}),
        line("response_item", {"type": "reasoning", "encrypted_content": "..."}),
    ],
)
def test_parse_codex_ignored_metadata(record):
    assert parse_line(record, "codex") is None


def test_parse_codex_malformed_line_raises_json_error():
    with pytest.raises(json.JSONDecodeError):
        parse_line("{", "codex")
