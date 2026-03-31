## Context

Dan Flow 当前有两套独立实现：`session-hub.py`（stdlib HTTPServer、内存状态、读本机 JSONL）和 `server/app`（FastAPI + PostgreSQL、接收 sync push）。两者共享前端 `session-hub.html`，但 parser、state engine、API 各维护一份。随着功能演进，两套代码的行为已开始漂移。

概念上 Hub 就是一个东西：读数据、展示数据。差异来自部署形态（有无 DB）和数据范围（有无远端 sync），不应该对应两套代码。

Sync agent 是独立的数据搬运程序，Hub 的运行逻辑不依赖它。Hub 通过"有没有人调我的数据摄入 API"自然获得多设备数据，不需要模式开关。

## Goals / Non-Goals

**Goals:**
- 统一为一套 Hub 代码，通过配置（有无 DB 连接）决定能力范围
- Parser、state engine、API 只有一份实现
- Hub 极简灵活部署：`pip install` + CLI 按需启动
- Identity 在 Hub 层面自治运作，不依赖管理 Hub
- Sync agent 离线时功耗最低
- 前端去掉 mode 概念，纯字段驱动

**Non-Goals:**
- 本地 Hub 显示远端设备的会话（要看全局去管理 Hub）
- Hub 内部实现 sync 调度逻辑
- 零依赖运行（不再是目标）
- WebSocket/SSE 实时推送（继续用轮询）
- 本地 SQLite 持久化（架构兼容但本次不实现）

## Decisions

### D1: FastAPI 作为统一 HTTP 框架

废弃 `session-hub.py` 的 stdlib `ThreadingHTTPServer`，统一使用 FastAPI。

**Why**: Parser 和 state engine 要复用，HTTP 层也应该只有一套。FastAPI 已是 server 的选择，生态成熟，async 支持好。stdlib HTTPServer 的优势是零依赖，但零依赖不再是目标。

**Entry point**: `danflow` CLI 命令（通过 `pip install` 安装），或 `python -m danflow`。

### D2: 数据源抽象——MemoryStore vs DBStore

Hub 内部通过 Store 接口统一数据访问。两种实现：

```
Store (protocol)
  ├── get_sessions(filters) → list[SessionSummary]
  ├── get_session_detail(session_id) → SessionDetail
  ├── get_projects() → list[ProjectSummary]
  └── dismiss_session(session_key) → None

MemoryStore (无 DB)
  └── 内部维护一个 polling thread
      读本机 JSONL → parser → 内存中的 sessions dict
      与当前 session-hub.py 的核心逻辑一致

DBStore (有 DB)
  └── 直接查询 DB tables
      数据由 sync push API 写入
```

**启动时判断**：有 `DATABASE_URL` 或 `DB_HOST` 等数据库配置 → DBStore。否则 → MemoryStore。

**Why not always DB**: 本地使用不想装 PostgreSQL。MemoryStore 是纯 Python 内存操作，重启丢失状态是可接受的（当前就是如此）。

**SQLite 扩展点**: 未来如需本地持久化，增加 SQLiteStore 即可，实现同一 Store protocol。本次不做。

### D3: 共享 Parser 模块

从 `session-hub.py` 和 `server/app/services/parser.py` 合并为统一的 parser 模块。

**职责**:
- 解析 Cursor / Claude Code JSONL 行为统一的 Message 结构
- 工具使用提取
- Hard input 检测 + 问题文本提取
- Thinking content 识别

**调用时机不同但逻辑相同**:
- MemoryStore: Hub 自己的 polling thread 中调用，解析本机 JSONL
- DBStore: sync push API handler 中调用，解析推送来的 JSONL 数据

### D4: 共享 State Engine

从两处实现（`session-hub.py` 的 `_session_state` 和 `server/app/services/state_engine.py`）合并为统一的 state engine。

**输入**: 一组 Message（最近几条即可）+ last_modified 时间
**输出**: SessionState (executing / waiting_input / idle) + InputType (hard / soft / none)

无状态纯函数，MemoryStore 和 DBStore 都调用。

### D5: Identity 分层

Identity 在 Hub 层面有两层能力：

**自身 identity（任何 Hub 都有）**：
- 来源：Hub 本地配置文件 `~/.dan-flow/config.yaml` 中的 `identity` 段
- 内容：name、callSign
- 用途：前端展示、会话归属标识
- 无 DB 也能工作

**管理 identity（有 DB 时可用）**：
- Token 签发、SHA-256 hash 存储
- Identity CRUD（创建、启停）
- Admin 权限控制
- Call sign LLM 生成
- 首次访问 setup flow

**Auth 策略**：
- 有 DB + identities 表有记录 → 启用 token auth（当前 server 行为）
- 有 DB + identities 表为空 → 首次 setup flow
- 无 DB → 无 auth，匿名访问（当前 session-hub.py 行为）

### D6: Sync Push 作为数据摄入 API

Hub 暴露 `/sync/handshake` 和 `/sync/push` 端点。这些端点仅在有 DB 时可用（无 DB 无处存数据）。

**Hub 的职责**：接收数据、解析、写 DB。
**Hub 不做的**：调度何时同步、处理离线重试、管理 file discovery——这些全是 sync agent 的事。

无 DB 时，这些端点返回 503 Service Unavailable。

### D7: Capabilities API 去掉 mode

`GET /api/capabilities` 不再返回 `mode: "local"` / `mode: "server"`。改为返回实际能力描述：

```json
{
  "identity": {"name": "gunegg-mbp", "callSign": "🥚 Egg Cannon"} | null,
  "identityManagement": true | false,
  "syncEnabled": true | false,
  "devices": ["MBP-office", "Mac-home"] | []
}
```

- `identity`: 自身 identity（从配置或 DB），null 表示未配置
- `identityManagement`: 有 DB + 有 identities → true
- `syncEnabled`: 有 DB → true（端点可用）
- `devices`: 从 DB 中去重的设备列表

前端根据字段有无做 progressive enhancement，不做 mode 判断。

### D8: Sync Agent ONLINE/OFFLINE 状态机

重构 sync agent 的重试逻辑，从"无限重试单个请求"改为"上层状态机控制"。

```
┌──────────┐  连续 3 次请求失败  ┌──────────────┐
│  ONLINE  │ ──────────────────▶ │   OFFLINE    │
│          │                     │              │
│ 正常轮询  │  ◀────────────────── │ 低频探测     │
│ 5s 间隔   │   health check 200  │              │
└──────────┘                     └──────────────┘
```

**ONLINE**: 正常 file discovery + push。request() 失败立即返回 None（不阻塞），连续失败 3 次 → 切 OFFLINE。

**OFFLINE**: 不扫描文件。只做 `GET /health` 探测。间隔：30s → 60s → 2min → 5min（上限）。health 200 → 切回 ONLINE + re-handshake。

**唤醒加速**: 检测到时间跳变（sleep/wake）→ 立即试一次 health check。

### D9: 项目目录结构

```
dan-flow-cursor/
├── session-hub.html            # 前端（不变，仍是单文件）
├── session-hub-watcher.py      # 终端监控（独立工具，不变）
├── danflow/                    # 统一 Hub 应用
│   ├── __init__.py
│   ├── __main__.py             # python -m danflow 入口
│   ├── cli.py                  # CLI 入口 (danflow serve, etc.)
│   ├── config.py               # 配置（DB_*, identity, paths）
│   ├── app.py                  # FastAPI app 创建
│   ├── parser.py               # 共享 JSONL 解析器
│   ├── state_engine.py         # 共享状态推断
│   ├── store/
│   │   ├── protocol.py         # Store protocol 定义
│   │   ├── memory.py           # MemoryStore (JSONL → 内存)
│   │   └── db.py               # DBStore (SQLAlchemy)
│   ├── routers/
│   │   ├── sessions.py         # /api/sessions, /api/session/{id}
│   │   ├── capabilities.py     # /api/capabilities
│   │   ├── identities.py       # /api/identities, /api/setup
│   │   ├── sync.py             # /sync/handshake, /sync/push
│   │   └── health.py           # /health
│   ├── models.py               # SQLAlchemy ORM
│   ├── auth.py                 # Token auth (有 DB 时启用)
│   └── migrations/             # Alembic
├── agent/                      # Sync agent（独立，不变位置）
│   └── danflow_sync.py
├── server/                     # Docker 部署配置
│   ├── Dockerfile
│   └── docker-compose.yml
└── pyproject.toml              # 包定义 + CLI entry point
```

**Why `danflow/` at root**: 可作为 pip 包安装，`session-hub.py` 退役。`server/` 目录保留 Docker 相关配置。

### D10: 迁移路径

1. 创建 `danflow/` 包，从 `session-hub.py` 和 `server/app/` 中提取共享逻辑
2. 实现 Store protocol + MemoryStore + DBStore
3. 统一 routers，有 DB 时注册 sync/identity 路由
4. 前端去 mode 分支，改为字段检测
5. Sync agent 重构离线策略
6. 验证：`danflow serve`（无 DB）行为等价于当前 `session-hub.py`
7. 验证：`danflow serve`（有 DB）+ Docker 行为等价于当前 `server/app`
8. 废弃 `session-hub.py`，更新 `server/Dockerfile` 指向 `danflow` 包

## Risks / Trade-offs

**[本地使用需要 pip install]** → 不再是 `python3 session-hub.py` 一行启动。接受这个代价——零依赖不是目标。可以提供 `pipx install danflow` 一行安装。

**[Store 抽象增加间接层]** → MemoryStore 和 DBStore 的接口必须对齐。但接口很小（4-5 个方法），复杂度可控。好处是 parser 和 state engine 只有一份。

**[迁移期两套代码共存]** → 迁移过程中 `session-hub.py` 和 `danflow/` 会短暂共存。通过功能等价验证后立即废弃旧文件。

**[MemoryStore 无持久化]** → 重启丢失 dismissed 状态等。当前已是如此，不是新问题。后续可加 SQLite 解决。

**[Sync push 端点无 DB 时返回 503]** → Sync agent 会收到 503，需要优雅处理。纳入 sync agent 的 OFFLINE 策略。
