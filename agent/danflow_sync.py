#!/usr/bin/env python3
"""Dan Flow Sync Agent — pushes local JSONL sessions to remote server.

Zero external dependencies for the hot path (stdlib only; optional PyYAML if you use config.yaml).

约定基线 **3.12.12**（与仓库 ``.python-version``、Hub 开发环境一致）：「统一」指默认使用该版本，**不是**仅支持这一补丁版。
实现仍兼容 **3.10+** stdlib，便于仅有系统旧 ``python3`` 的环境直接运行。

Config: ~/.dan-flow/config.json or config.yaml
State:  ~/.dan-flow/sync-state.json
"""

from __future__ import annotations

import hashlib
import http.client
import json
import logging
import os
import signal
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

# ── Config ──────────────────────────────────────────────────────

CONFIG_DIR = Path.home() / ".dan-flow"
CONFIG_YAML = CONFIG_DIR / "config.yaml"
CONFIG_JSON = CONFIG_DIR / "config.json"
STATE_FILE = CONFIG_DIR / "sync-state.json"

DEFAULT_SOURCES = [
    {"type": "cursor", "path": str(Path.home() / ".cursor" / "projects")},
    {"type": "claude", "path": str(Path.home() / ".claude" / "projects")},
    {"type": "codex", "path": str(Path.home() / ".codex" / "sessions")},
    {"type": "codex", "path": str(Path.home() / ".codex" / "archived_sessions")},
]

log = logging.getLogger("danflow-sync")


def _load_yaml(path: Path) -> dict:
    try:
        import yaml
        with open(path) as f:
            return yaml.safe_load(f) or {}
    except ImportError:
        log.error("config.yaml found but PyYAML not installed. Install it or use config.json.")
        sys.exit(1)


def load_config() -> dict:
    if CONFIG_YAML.exists():
        cfg = _load_yaml(CONFIG_YAML)
    elif CONFIG_JSON.exists():
        with open(CONFIG_JSON) as f:
            cfg = json.load(f)
    else:
        log.error("Config not found. Create one of:")
        log.error("  %s (YAML, preferred)", CONFIG_YAML)
        log.error("  %s (JSON)", CONFIG_JSON)
        log.error('Example: {"server_url": "https://...", "token": "df_..."}')
        sys.exit(1)
    cfg.setdefault("poll_interval", 5)
    cfg.setdefault("batch_size", 65536)
    cfg.setdefault("device_name", os.uname().nodename)
    cfg.setdefault("sources", DEFAULT_SOURCES)
    return cfg


# ── State persistence ───────────────────────────────────────────

def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            with open(STATE_FILE) as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            log.warning("Corrupt state file, starting fresh")
    return {"offsets": {}}


def save_state(state: dict):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(".tmp")
    with open(tmp, "w") as f:
        json.dump(state, f)
    tmp.replace(STATE_FILE)


# ── File discovery ──────────────────────────────────────────────

def discover_files(sources: list[dict]) -> list[dict]:
    found = []
    for src in sources:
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
                        found.append(_file_entry(main_file, "cursor", proj_dir, None))
                    for sub in sess_dir.glob("subagents/*.jsonl"):
                        parent = str(main_file) if main_file.exists() else None
                        found.append(_file_entry(sub, "cursor-sub", proj_dir, parent))

        elif stype == "claude":
            for proj_dir in base.iterdir():
                if not proj_dir.is_dir():
                    continue
                for p in proj_dir.glob("*.jsonl"):
                    found.append(_file_entry(p, "claude", proj_dir, None))
                for p in proj_dir.glob("*/subagents/agent-*.jsonl"):
                    parent_name = p.parent.parent.name
                    parent_file = proj_dir / (parent_name + ".jsonl")
                    parent = str(parent_file) if parent_file.exists() else None
                    found.append(_file_entry(p, "claude-sub", proj_dir, parent))

        elif stype == "codex":
            for p in base.rglob("*.jsonl"):
                if not p.is_file():
                    continue
                meta = read_codex_session_meta(p)
                cwd = meta.get("cwd")
                proj_dir = Path(cwd).expanduser() if cwd else p.parent
                found.append(_file_entry(
                    p,
                    "codex",
                    proj_dir,
                    None,
                    git_remote=meta.get("git_remote"),
                    project_hint=Path(cwd).name if cwd else None,
                ))

    return found


def _file_entry(
    path: Path,
    source: str,
    proj_dir: Path,
    parent_path: str | None,
    *,
    git_remote: str | None = None,
    project_hint: str | None = None,
) -> dict:
    return {
        "path": str(path),
        "source": source,
        "size": path.stat().st_size,
        "project_dir": str(proj_dir),
        "parent_path": parent_path,
        "git_remote": git_remote,
        "project_hint": project_hint,
    }


def read_codex_session_meta(path: Path) -> dict:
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
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if obj.get("type") != "session_meta":
                    continue
                payload = obj.get("payload") or {}
                git = payload.get("git") if isinstance(payload.get("git"), dict) else {}
                return {
                    "id": payload.get("id"),
                    "cwd": payload.get("cwd"),
                    "git_remote": git.get("repository_url"),
                }
    except OSError:
        return {}
    return {}


# ── Project metadata ────────────────────────────────────────────

_git_cache: dict[str, str | None] = {}


def get_git_remote(proj_dir: str) -> str | None:
    if proj_dir in _git_cache:
        return _git_cache[proj_dir]
    try:
        result = subprocess.run(
            ["git", "-C", proj_dir, "remote", "get-url", "origin"],
            capture_output=True, text=True, timeout=3,
        )
        remote = result.stdout.strip() if result.returncode == 0 else None
    except Exception:
        remote = None
    _git_cache[proj_dir] = remote
    return remote


def get_project_hint(proj_dir: str) -> str:
    raw = Path(proj_dir).name
    for prefix in ("Users-gunegg-Works-", "Users-gunegg-", "-Users-gunegg-Works-", "-Users-gunegg-"):
        if raw.startswith(prefix):
            raw = raw[len(prefix):]
            break
    return raw.replace("-", "/", 2).replace("-", " ") if "/" not in raw else raw


# ── HTTP client ─────────────────────────────────────────────────

class SyncClient:
    def __init__(self, server_url: str, token: str):
        parsed = urllib.parse.urlparse(server_url)
        self.scheme = parsed.scheme
        self.host = parsed.hostname or "localhost"
        self.port = parsed.port or (443 if self.scheme == "https" else 80)
        self.base_path = parsed.path.rstrip("/")
        self.token = token

    def _conn(self):
        if self.scheme == "https":
            import ssl
            ctx = ssl.create_default_context()
            return http.client.HTTPSConnection(self.host, self.port, context=ctx, timeout=30)
        return http.client.HTTPConnection(self.host, self.port, timeout=30)

    def _headers(self):
        return {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
        }

    def request(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict] | None:
        """Single attempt. Returns (status, data) or None on network failure."""
        url = self.base_path + path
        data = json.dumps(body).encode() if body else None

        try:
            conn = self._conn()
            conn.request(method, url, body=data, headers=self._headers())
            resp = conn.getresponse()
            status = resp.status
            raw = resp.read().decode()
            conn.close()

            if status == 401:
                log.error("Authentication failed (401). Check your token.")
                sys.exit(1)

            try:
                return status, json.loads(raw)
            except json.JSONDecodeError:
                return status, {"raw": raw}

        except (OSError, http.client.HTTPException) as e:
            log.warning("Network error: %s", e)
            return None

    def handshake(self, files: list[dict]) -> dict | None:
        payload = {"files": [{"path": f["path"], "size": f["size"], "source": f["source"]} for f in files]}
        result = self.request("POST", "/sync/handshake", payload)
        if result is None:
            return None
        status, data = result
        if status == 503:
            log.warning("Server returned 503 (no DB configured)")
            return None
        if status != 200:
            log.error("Handshake failed: %d %s", status, data)
            return None
        return data

    def push(self, file_path: str, source: str, project_hint: str | None,
             git_remote: str | None, parent_path: str | None,
             offset: int, data: str) -> dict | None:
        payload = {
            "file_path": file_path,
            "source": source,
            "project_hint": project_hint,
            "git_remote": git_remote,
            "parent_path": parent_path,
            "offset": offset,
            "data": data,
        }
        result = self.request("POST", "/sync/push", payload)
        if result is None:
            return None
        status, resp = result
        if status == 200:
            return resp
        elif status == 409:
            server_offset = resp.get("detail", {}).get("serverOffset", 0)
            log.warning("Offset mismatch for %s, trusting server offset %d", file_path, server_offset)
            return {"ack_offset": server_offset, "conflict": True}
        elif status == 503:
            log.warning("Server returned 503 (no DB) for push")
            return None
        else:
            log.error("Push failed: %d %s", status, resp)
            return None

    def health_check(self) -> bool:
        """GET /health — returns True if server is reachable and responding."""
        result = self.request("GET", "/health")
        if result is None:
            return False
        status, _ = result
        return status == 200


# ── State machine constants ─────────────────────────────────────

ONLINE = "ONLINE"
OFFLINE = "OFFLINE"
FAILURE_THRESHOLD = 3
HEALTH_INTERVAL_MIN = 30
HEALTH_INTERVAL_MAX = 300
SLEEP_WAKE_GAP = 60


# ── Main sync loop ──────────────────────────────────────────────

class SyncAgent:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.client = SyncClient(cfg["server_url"], cfg["token"])
        self.state = load_state()
        self.running = True
        self.last_poll_time = time.time()
        self.net_state = ONLINE
        self.consecutive_failures = 0
        self.health_interval = HEALTH_INTERVAL_MIN

    def run(self):
        log.info("Dan Flow Sync Agent starting")
        log.info("  Device: %s", self.cfg["device_name"])
        log.info("  Server: %s", self.cfg["server_url"])

        files = discover_files(self.cfg["sources"])
        log.info("  Tracking %d files", len(files))

        if not self._do_handshake(files):
            self._transition_offline("initial handshake failed")

        while self.running:
            now = time.time()
            gap = now - self.last_poll_time

            if gap > SLEEP_WAKE_GAP:
                log.info("Detected time gap (%.0fs, sleep/wake?), immediate health check", gap)
                if self.client.health_check():
                    self._transition_online("post-wake health check passed")
                    files = discover_files(self.cfg["sources"])
                    if not self._do_handshake(files):
                        self._transition_offline("post-wake re-handshake failed")
                        continue
                else:
                    self._transition_offline("post-wake health check failed")

            self.last_poll_time = now

            if self.net_state == OFFLINE:
                if self.client.health_check():
                    self._transition_online("health probe succeeded")
                    files = discover_files(self.cfg["sources"])
                    if not self._do_handshake(files):
                        self._transition_offline("re-handshake failed")
                        continue
                else:
                    time.sleep(self.health_interval)
                    self.health_interval = min(self.health_interval * 2, HEALTH_INTERVAL_MAX)
                    continue

            files = discover_files(self.cfg["sources"])
            pushed = 0
            cycle_failed = False

            for f in files:
                if not self.running:
                    break
                local_offset = self.state["offsets"].get(f["path"], 0)
                if f["size"] <= local_offset:
                    continue

                git_remote = f.get("git_remote") or get_git_remote(f["project_dir"])
                project_hint = f.get("project_hint") or get_project_hint(f["project_dir"])

                try:
                    with open(f["path"], "r", encoding="utf-8", errors="replace") as fh:
                        fh.seek(local_offset)
                        remaining = f["size"] - local_offset
                        batch = self.cfg["batch_size"]

                        while remaining > 0 and self.running:
                            chunk = fh.read(min(batch, remaining))
                            if not chunk:
                                break

                            result = self.client.push(
                                f["path"], f["source"], project_hint,
                                git_remote, f.get("parent_path"),
                                local_offset, chunk,
                            )
                            if result and "ack_offset" in result:
                                local_offset = result["ack_offset"]
                                self.state["offsets"][f["path"]] = local_offset
                                remaining = f["size"] - local_offset
                                pushed += 1
                                self._record_success()
                            else:
                                self._record_failure()
                                cycle_failed = True
                                break
                except OSError as e:
                    log.warning("Cannot read %s: %s", f["path"], e)

                if cycle_failed:
                    break

            if pushed > 0:
                save_state(self.state)
                log.debug("Pushed %d chunks", pushed)

            time.sleep(self.cfg["poll_interval"])

    def _do_handshake(self, files: list[dict]) -> bool:
        resp = self.client.handshake(files)
        if resp is None:
            self._record_failure()
            return False
        server_offsets = resp.get("offsets", {})
        for path, server_off in server_offsets.items():
            local_off = self.state["offsets"].get(path, 0)
            if server_off < local_off:
                log.info("Server behind for %s (%d < %d), trusting server", path, server_off, local_off)
            self.state["offsets"][path] = server_off
        save_state(self.state)
        self._record_success()
        return True

    def _record_success(self):
        self.consecutive_failures = 0
        if self.net_state == OFFLINE:
            self._transition_online("request succeeded")

    def _record_failure(self):
        self.consecutive_failures += 1
        if self.consecutive_failures >= FAILURE_THRESHOLD and self.net_state == ONLINE:
            self._transition_offline(f"{self.consecutive_failures} consecutive failures")

    def _transition_online(self, reason: str):
        if self.net_state != ONLINE:
            log.info("OFFLINE → ONLINE: %s", reason)
        self.net_state = ONLINE
        self.consecutive_failures = 0
        self.health_interval = HEALTH_INTERVAL_MIN

    def _transition_offline(self, reason: str):
        if self.net_state != OFFLINE:
            log.warning("ONLINE → OFFLINE: %s", reason)
        self.net_state = OFFLINE
        self.health_interval = HEALTH_INTERVAL_MIN

    def stop(self):
        self.running = False
        save_state(self.state)
        log.info("Agent stopped, state saved")


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
        stream=sys.stderr,
    )

    cfg = load_config()
    agent = SyncAgent(cfg)

    def sig_handler(signum, frame):
        log.info("Signal %d received, shutting down...", signum)
        agent.stop()

    signal.signal(signal.SIGTERM, sig_handler)
    signal.signal(signal.SIGINT, sig_handler)

    try:
        agent.run()
    except KeyboardInterrupt:
        agent.stop()


if __name__ == "__main__":
    main()
