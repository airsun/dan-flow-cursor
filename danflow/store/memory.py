"""MemoryStore — reads local JSONL files, holds state in memory.

Ported from session-hub.py's watcher_loop / get_sessions_api / etc.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from pathlib import Path

from ..parser import extract_codex_session_meta, parse_line
from ..state_engine import ACTIVE_THRESHOLD, compute_session_state, clean_snippet
from ..timefmt import iso_from_unix, normalize_message_ts


class MemoryStore:
    def __init__(self, sources: list[dict], poll_interval: float = 2.0):
        self._sources = sources
        self._poll_interval = poll_interval
        self._lock = threading.Lock()
        self._sessions: dict[str, dict] = {}
        self._codex_meta_cache: dict[str, dict] = {}
        self._dismissed: set[str] = set()
        self._thread: threading.Thread | None = None
        self._running = False

    # ── Store protocol ──────────────────────────────────────────

    async def startup(self) -> None:
        self._running = True
        self._thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._thread.start()

    async def shutdown(self) -> None:
        self._running = False

    async def get_sessions(self, *, identity_filter: str | None = None) -> list[dict]:
        now = time.time()
        result = []
        with self._lock:
            for key, s in self._sessions.items():
                if not s["messages"] or s.get("parentKey"):
                    continue
                entry = self._build_entry(key, s, now)
                children = []
                for ck in s.get("children", []):
                    cs = self._sessions.get(ck)
                    if cs and cs["messages"]:
                        children.append(self._build_entry(ck, cs, now))
                children.sort(key=lambda x: -x["lastModified"])
                entry["children"] = children
                entry["subCount"] = len(children)
                result.append(entry)
        result.sort(key=lambda x: (not x["active"], -x["lastModified"]))
        return result

    async def get_session_detail(self, session_id: str) -> dict | None:
        with self._lock:
            s = self._sessions.get(session_id)
            if not s:
                for k, v in self._sessions.items():
                    if v["id"] == session_id:
                        s = v
                        break
            if not s:
                return None
            out_msgs = []
            for m in s["messages"]:
                row = dict(m)
                row["tsIso"] = normalize_message_ts(row.get("ts"))
                out_msgs.append(row)
            return {
                "id": s["id"],
                "source": s["source"],
                "project": s["project"],
                "gitRemote": s.get("gitRemote"),
                "cwd": s.get("cwd"),
                "lastUpdatedIso": iso_from_unix(s["last_modified"]),
                "messages": out_msgs,
            }

    async def get_projects(self) -> list[dict]:
        now = time.time()
        projects: dict[str, dict] = {}
        with self._lock:
            for key, s in self._sessions.items():
                if not s["messages"] or s.get("parentKey"):
                    continue
                name = s["project"]
                if name not in projects:
                    projects[name] = {
                        "name": name,
                        "sessionCount": 0,
                        "activeCount": 0,
                        "lastActivity": 0.0,
                    }
                p = projects[name]
                p["sessionCount"] += 1
                if (now - s["last_modified"]) < ACTIVE_THRESHOLD:
                    p["activeCount"] += 1
                if s["last_modified"] > p["lastActivity"]:
                    p["lastActivity"] = s["last_modified"]
        return sorted(projects.values(), key=lambda x: -x["lastActivity"])

    async def dismiss_session(self, session_key: str) -> None:
        self._dismissed.add(session_key)

    # ── Internal: polling ────────────────────────────────────────

    def _poll_loop(self):
        while self._running:
            try:
                self._poll_once()
            except Exception:
                pass
            time.sleep(self._poll_interval)

    def _poll_once(self):
        found = self._discover_files()
        with self._lock:
            for source, path, parent_key in found:
                key = str(path)
                if key not in self._sessions:
                    meta = self._source_metadata(path, source)
                    self._sessions[key] = {
                        "id": self._session_id(path, source, meta),
                        "source": source,
                        "project": self._project_name(path, source, meta),
                        "gitRemote": meta.get("git_remote"),
                        "cwd": meta.get("cwd"),
                        "messages": [],
                        "file_pos": 0,
                        "last_modified": 0,
                        "path": str(path),
                        "parentKey": parent_key,
                        "children": [],
                    }
                s = self._sessions[key]
                if parent_key and s["parentKey"] != parent_key:
                    s["parentKey"] = parent_key
                self._update_session(s, path, source)

            for s in self._sessions.values():
                s["children"] = []
            for key, s in self._sessions.items():
                pk = s.get("parentKey")
                if pk and pk in self._sessions:
                    self._sessions[pk]["children"].append(key)

    def _discover_files(self) -> list[tuple[str, Path, str | None]]:
        found: list[tuple[str, Path, str | None]] = []
        for src in self._sources:
            base = Path(src["path"]).expanduser()
            stype = src["type"]
            if not base.exists():
                continue

            if stype == "cursor":
                for proj_dir in base.iterdir():
                    if not proj_dir.is_dir():
                        continue
                    at_dir = proj_dir / "agent-transcripts"
                    if not at_dir.exists():
                        continue
                    for sess_dir in at_dir.iterdir():
                        if not sess_dir.is_dir():
                            continue
                        main_file = sess_dir / (sess_dir.name + ".jsonl")
                        if main_file.exists():
                            found.append(("cursor", main_file, None))
                        for sub in sess_dir.glob("subagents/*.jsonl"):
                            parent_key = str(main_file) if main_file.exists() else None
                            found.append(("cursor-sub", sub, parent_key))

            elif stype == "claude":
                for proj_dir in base.iterdir():
                    if not proj_dir.is_dir():
                        continue
                    for p in proj_dir.glob("*.jsonl"):
                        found.append(("claude", p, None))
                    for p in proj_dir.glob("*/subagents/agent-*.jsonl"):
                        parent_name = p.parent.parent.name
                        parent_file = proj_dir / (parent_name + ".jsonl")
                        parent_key = str(parent_file) if parent_file.exists() else None
                        found.append(("claude-sub", p, parent_key))
            elif stype == "codex":
                for p in base.rglob("*.jsonl"):
                    if p.is_file():
                        found.append(("codex", p, None))
        return found

    def _update_session(self, sess: dict, path: Path, source: str):
        try:
            mtime = os.path.getmtime(path)
            size = os.path.getsize(path)
            if size <= sess["file_pos"] and mtime <= sess["last_modified"]:
                return
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                f.seek(sess["file_pos"])
                new_data = f.read()
                sess["file_pos"] = f.tell()
            sess["last_modified"] = mtime
            new_count = 0
            parse_src = source if not source.endswith("-sub") else source
            for line in new_data.split("\n"):
                line = line.strip()
                if not line:
                    continue
                try:
                    parsed = parse_line(line, parse_src)
                    if parsed:
                        sess["messages"].append(parsed)
                        new_count += 1
                except (json.JSONDecodeError, KeyError):
                    pass
            if new_count > 0:
                self._dismissed.discard(str(path))
        except Exception:
            pass

    # ── Helpers ──────────────────────────────────────────────────

    def _build_entry(self, key: str, s: dict, now: float) -> dict:
        messages_for_state = [
            {"role": m["role"], "text": m.get("text", ""),
             "has_hard_input": m.get("has_hard_input", m.get("hard_input", False))}
            for m in s["messages"]
        ]
        state_info = compute_session_state(messages_for_state, s["last_modified"])

        if state_info["state"] == "waiting_input" and key in self._dismissed:
            state_info["state"] = "idle"
            state_info["inputType"] = None

        age_sec = int(now - s["last_modified"])
        return {
            "id": s["id"],
            "key": key,
            "source": s["source"],
            "project": s["project"],
            "gitRemote": s.get("gitRemote"),
            "cwd": s.get("cwd"),
            "turns": sum(1 for m in s["messages"] if m["role"] == "user"),
            "msgCount": len(s["messages"]),
            "active": age_sec < ACTIVE_THRESHOLD,
            "lastModified": s["last_modified"],
            "ageSec": age_sec,
            "lastUpdatedIso": iso_from_unix(s["last_modified"]),
            "state": state_info["state"],
            "snippet": state_info["snippet"],
            "phase": state_info["phase"],
            "inputType": state_info["inputType"],
        }

    def _source_metadata(self, path: Path, source: str) -> dict:
        if source != "codex":
            return {}
        return self._codex_session_meta(path)

    def _codex_session_meta(self, path: Path) -> dict:
        key = str(path)
        if key in self._codex_meta_cache:
            return self._codex_meta_cache[key]
        meta: dict = {}
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                for _ in range(50):
                    line = f.readline()
                    if not line:
                        break
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        parsed = extract_codex_session_meta(line)
                    except json.JSONDecodeError:
                        continue
                    if parsed:
                        meta = parsed
                        break
        except OSError:
            meta = {}
        self._codex_meta_cache[key] = meta
        return meta

    @staticmethod
    def _session_id(path: Path, source: str, meta: dict | None = None) -> str:
        if source == "codex":
            return str((meta or {}).get("id") or path.stem)
        if source in ("cursor", "cursor-sub"):
            return path.stem
        if source == "claude-sub":
            return f"{path.parent.parent.name[:8]}>{path.stem[:12]}"
        return path.stem

    @staticmethod
    def _project_name(path: Path, source: str, meta: dict | None = None) -> str:
        if source == "codex":
            cwd = (meta or {}).get("cwd")
            return Path(cwd).name if cwd else path.stem
        if source == "cursor":
            raw = path.parent.parent.parent.name
        elif source == "cursor-sub":
            raw = path.parent.parent.parent.parent.name
        else:
            raw = path.parent.name
        for prefix in ("Users-gunegg-Works-", "Users-gunegg-", "-Users-gunegg-Works-", "-Users-gunegg-"):
            if raw.startswith(prefix):
                raw = raw[len(prefix):]
                break
        return raw.replace("-", "/", 2).replace("-", " ") if "/" not in raw else raw
