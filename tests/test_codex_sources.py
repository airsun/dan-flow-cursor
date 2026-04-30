"""Tests for Codex source discovery and MemoryStore integration."""

import asyncio
import json
from pathlib import Path

from agent.danflow_sync import discover_files, read_codex_session_meta
from danflow.store.memory import MemoryStore


def codex_line(record_type: str, payload: dict, timestamp: str = "2026-04-29T04:04:26.161Z") -> str:
    return json.dumps({"type": record_type, "timestamp": timestamp, "payload": payload})


def write_codex_session(path: Path, *, cwd: Path, git_remote: str | None = None):
    path.parent.mkdir(parents=True, exist_ok=True)
    meta_payload = {
        "id": "019dd768-9eda-7961-a5c4-58a32013d5b4",
        "cwd": str(cwd),
        "originator": "Codex Desktop",
        "source": "vscode",
    }
    if git_remote:
        meta_payload["git"] = {"repository_url": git_remote}
    path.write_text(
        "\n".join([
            codex_line("session_meta", meta_payload),
            codex_line("event_msg", {"type": "user_message", "message": "show codex"}),
            codex_line("event_msg", {"type": "agent_message", "message": "codex visible", "phase": "final_answer"}),
            codex_line("event_msg", {
                "type": "exec_command_end",
                "command": "pytest -q",
                "exit_code": 0,
                "stdout": "do not ingest full output",
            }),
            "",
        ]),
        encoding="utf-8",
    )


def test_sync_agent_discovers_codex_sessions_with_metadata(tmp_path):
    cwd = tmp_path / "work" / "dan-flow-cursor"
    session_file = tmp_path / "codex" / "sessions" / "2026" / "04" / "29" / "rollout.jsonl"
    write_codex_session(session_file, cwd=cwd, git_remote="git@github.com:airsun/dan-flow-cursor.git")

    files = discover_files([{"type": "codex", "path": str(tmp_path / "codex" / "sessions")}])

    assert files == [{
        "path": str(session_file),
        "source": "codex",
        "size": session_file.stat().st_size,
        "project_dir": str(cwd),
        "parent_path": None,
        "git_remote": "git@github.com:airsun/dan-flow-cursor.git",
        "project_hint": "dan-flow-cursor",
    }]


def test_read_codex_session_meta_cwd_fallback(tmp_path):
    cwd = tmp_path / "work" / "no-git-project"
    session_file = tmp_path / "archived_sessions" / "rollout.jsonl"
    write_codex_session(session_file, cwd=cwd)

    meta = read_codex_session_meta(session_file)

    assert meta["cwd"] == str(cwd)
    assert meta["git_remote"] is None


def test_memory_store_discovers_and_parses_codex_session(tmp_path):
    cwd = tmp_path / "work" / "dan-flow-cursor"
    session_file = tmp_path / "codex" / "sessions" / "2026" / "04" / "29" / "rollout.jsonl"
    write_codex_session(session_file, cwd=cwd, git_remote="git@github.com:airsun/dan-flow-cursor.git")

    store = MemoryStore([{"type": "codex", "path": str(tmp_path / "codex" / "sessions")}])
    store._poll_once()

    sessions = asyncio.run(store.get_sessions())
    detail = asyncio.run(store.get_session_detail("019dd768-9eda-7961-a5c4-58a32013d5b4"))

    assert len(sessions) == 1
    assert sessions[0]["source"] == "codex"
    assert sessions[0]["project"] == "dan-flow-cursor"
    assert sessions[0]["gitRemote"] == "git@github.com:airsun/dan-flow-cursor.git"
    assert detail["messages"][0]["role"] == "user"
    assert detail["messages"][1]["role"] == "assistant"
    assert detail["messages"][2]["role"] == "progress"
    assert "do not ingest full output" not in detail["messages"][2]["text"]
