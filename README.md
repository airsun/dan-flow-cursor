# Dan Flow

Cursor / Claude Code 会话看板。实时监控所有 AI 编码会话，一眼看清哪些在跑、哪些等你输入。

**统一 Hub 架构** — 同一套代码，本地无 DB 直接运行，配了 DB 就获得多设备同步和身份管理能力。

---

## 架构概览

Dan Flow 由三端协作：

| 端 | 说明 | 进程 |
|----|------|------|
| **本地 Hub** | 每台开发机上的轻量看板，直接扫描本机 JSONL 转录文件，无需数据库 | `danflow serve`（不设 `DB_HOST`） |
| **管理 Hub** | 中心化看板 + API，配了 PostgreSQL，汇聚所有设备的会话，提供身份管理 | `danflow serve`（设了 `DB_HOST`）或 Docker 容器 |
| **Sync Agent** | 守护进程，把本机会话推送到管理 Hub | `python3 agent/danflow_sync.py` |

> **同一套 `danflow` 代码**，有无 `DB_HOST` 决定本地 Hub 还是管理 Hub。

```
开发机 A                          服务器 / 管理机
┌────────────┐                   ┌──────────────────┐
│ 本地 Hub   │  (只看自己)        │  管理 Hub        │
│ :7890      │                   │  :8000           │
└────────────┘                   │  ┌────────────┐  │
┌────────────┐   ── push ──────► │  │ PostgreSQL │  │
│ Sync Agent │                   │  └────────────┘  │
└────────────┘                   └──────────────────┘
                                        ▲
开发机 B                                │
┌────────────┐                          │
│ Sync Agent │   ── push ───────────────┘
└────────────┘
```

---

## 运行模式

| 模式 | 本地 Hub | 管理 Hub | Sync Agent | 适用场景 |
|------|----------|----------|------------|----------|
| **A — 只看板** | 本机跑 | — | — | 最快体验，只看本机会话 |
| **B — 管理 Hub 部署** | 各开发机按需 | 服务器上（Docker 或裸跑） | 各开发机上 | 多设备/多人协作 |
| **C — 全本地联调** | 本机跑（`:7890`） | 本机跑（`:8000`） | 本机跑 | 开发调试三端代码 |

### 环境变量约定

- Hub 进程只认 **`DB_HOST`、`DB_USER`、`DB_PASSWORD`、`DB_NAME`、`DATABASE_URL`** 等（完整清单见 [容器环境变量](#容器环境变量清单)）。
- `docker-compose.yml` 用宿主变量 **`DANFLOW_DB_PASSWORD`** 注入容器内的 **`DB_PASSWORD`**（二者名字不同，注意区分）。
- **`docker run -e` 请直接写 `DB_PASSWORD`**，不要用 `DANFLOW_DB_PASSWORD`。

---

## 模式 A — 本地 Hub（无数据库）

```bash
pip install -e .
danflow serve
```

打开 **http://localhost:7890**

自动扫描 `~/.cursor/projects/` 和 `~/.claude/projects/` 下的 `.jsonl` 转录文件，2 秒轮询。

### CLI 参数

```
danflow serve [OPTIONS]
```

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--host` | 监听地址 | `0.0.0.0` |
| `--port` | 监听端口 | `7890`（无 DB）/ `8000`（有 DB） |
| `--reload` | 代码变更自动重载（开发用） | off |

---

## 模式 B — 管理 Hub 部署

管理 Hub 需要 PostgreSQL。支持裸跑、`docker run`、`docker compose` 三种方式。

### 裸跑（直接进程）

确保 PostgreSQL 已创建好库和用户，然后：

```bash
pip install -e .

DB_HOST=192.168.1.100 \
DB_USER=danflow \
DB_PASSWORD='your-password' \
DB_NAME=danflow \
danflow serve --port 8000
```

浏览器访问 **http://localhost:8000**。首次需 [初始化管理员与 Token](#初始化--token)。

Hub 启动时自动执行 Alembic migration，无需手动建表。

#### PostgreSQL 连接排错

与 `serve` **同一套环境变量**下运行（与 Alembic 子进程相同，用 `psycopg` 同步连接）：

```bash
DB_HOST=192.168.x.x DB_USER=dan DB_PASSWORD='…' DB_NAME=dan-flow danflow db-check
```

输出会标明配置来自 **`DATABASE_URL` 还是 `DB_*`**（若环境里误留了 `DATABASE_URL`，会覆盖分项变量）、并做 `SELECT 1`。再对照库上用 `psql` / DBeaver 能连上的那一组参数是否一致。

### Docker 部署

#### 构建镜像

```bash
docker build -t dan-flow-hub:latest .
```

#### docker run（外置 PostgreSQL）

直连已有 PostgreSQL（**用 `DB_PASSWORD`，不是 `DANFLOW_DB_PASSWORD`**）：

```bash
docker run -d \
  --name danflow-hub \
  -p 8000:8000 \
  -e DB_HOST=192.168.1.100 \
  -e DB_PORT=5432 \
  -e DB_USER=danflow \
  -e DB_PASSWORD='P@ssw0rd' \
  -e DB_NAME=danflow \
  dan-flow-hub:latest
```

密码含 `@` 等特殊字符时，建议整体加单引号：`-e 'DB_PASSWORD=P@ssw0rding'`。

最简形式（DB 在同一 Docker 网络内，用户名/库名均为默认 `danflow`）：

```bash
docker run -d --name danflow-hub \
  --network my-net \
  -p 8000:8000 \
  -e DB_HOST=pg \
  -e DB_PASSWORD=changeme \
  dan-flow-hub:latest
```

挂载本地前端 HTML（改 `session-hub.html` 即时生效）：

```bash
docker run -d --name danflow-hub \
  -p 8000:8000 \
  -e DB_HOST=pg -e DB_PASSWORD=changeme \
  -v $(pwd)/session-hub.html:/app/static/index.html:ro \
  dan-flow-hub:latest
```

使用完整 `DATABASE_URL`（与 `DB_*` 二选一；URL 中密码特殊字符需编码，如 `@` → `%40`）：

```bash
docker run -d --name danflow-hub \
  -p 8000:8000 \
  -e DATABASE_URL='postgresql+asyncpg://user:pass%40word@dbhost:5432/danflow' \
  dan-flow-hub:latest
```

#### docker compose

项目根目录提供了 `docker-compose.yml`，支持两种场景：

**场景 1 — 自带 PostgreSQL（单机 / 开发）**

```bash
DANFLOW_DB_PASSWORD=changeme docker compose --profile local-db up -d
```

启动 Hub + PostgreSQL；密码通过 `DANFLOW_DB_PASSWORD` 同时注入两个服务。

**场景 2 — 仅 Hub，连接外部数据库**

```bash
DB_HOST=your-db-host DANFLOW_DB_PASSWORD=changeme docker compose up -d
```

仅启动 Hub。若外部库用户/库名不是默认值：

```bash
DB_HOST=192.168.x.x DB_USER=dan DB_NAME=dan-flow \
  DANFLOW_DB_PASSWORD=secret docker compose up -d
```

#### 容器环境变量清单

| 变量 | 作用 | 默认值 | 备注 |
|------|------|--------|------|
| `DB_HOST` | PostgreSQL 主机 | — | **设了就启用 DB 模式** |
| `DB_PORT` | PostgreSQL 端口 | `5432` | |
| `DB_USER` | PostgreSQL 用户 | `danflow` | |
| `DB_PASSWORD` | PostgreSQL 密码 | `danflow` | **`docker run` 必须用此名** |
| `DB_NAME` | PostgreSQL 库名 | `danflow` | |
| `DATABASE_URL` | 完整连接串 | — | 设了则优先于分项 `DB_*` |
| `DANFLOW_LLM_API_KEY` | OpenAI 兼容 API 密钥 | — | 不设则用本地词表 fallback |
| `DANFLOW_LLM_BASE_URL` | API 根路径（含 `/v1`） | `https://api.openai.com/v1` | 仅 `DANFLOW_LLM_API_KEY` 存在时生效 |
| `DANFLOW_LLM_MODEL` | 模型名 | `gpt-4o-mini` | 须与网关支持的模型 ID 一致 |
| `DANFLOW_LLM_TIMEOUT` | 请求超时（秒） | `15` | |
| `DANFLOW_CLAUDE_API_KEY` | （已弃用） | — | 仅作 `DANFLOW_LLM_API_KEY` 的回退 |
| `DANFLOW_IDENTITY_NAME` | Hub 自身身份名 | — | 无 DB 时显示在前端 |
| `DANFLOW_IDENTITY_CALLSIGN` | Hub 自身 call sign | — | 搭配上一项 |
| `STATIC_HTML_PATH` | 前端 HTML 路径 | `/app/static/index.html` | 容器内已内置 |
| `DANFLOW_SOURCES` | JSONL 源配置（JSON） | Cursor + Claude 默认路径 | 仅无 DB 模式有效 |

#### compose 环境变量

| 变量 | 作用 | 默认值 |
|------|------|--------|
| `DANFLOW_DB_PASSWORD` | 注入容器内 `DB_PASSWORD`；`local-db` 时亦为 PG 密码 | 场景 1 必填 |
| `DB_HOST` | Hub 连库地址 | `db`（指向 compose 内库） |
| `DB_PORT` | 端口 | `5432` |
| `DB_USER` / `DB_NAME` | 见 compose `hub.environment` | `danflow` |
| `DANFLOW_PORT` | 宿主机映射到 Hub 8000 的端口 | `8000` |
| `DANFLOW_LLM_*` | 同上表 | — |

---

## 模式 C — 全本地联调（三端同机）

开发时在一台机器上同时跑本地 Hub、管理 Hub、Sync Agent，便于调试全链路。

### 1. 数据库

本机安装 PostgreSQL，或用 Docker 只跑 PG：

```bash
docker run -d --name danflow-pg \
  -p 5432:5432 \
  -e POSTGRES_DB=danflow \
  -e POSTGRES_USER=danflow \
  -e POSTGRES_PASSWORD=devpass \
  postgres:17-alpine
```

也可用 compose 的 `local-db` profile（但需自行给 `db` 服务加 `ports: ["5432:5432"]` 以便宿主机进程连接）。

### 2. 管理 Hub（端口 8000）

```bash
pip install -e .

DB_HOST=127.0.0.1 \
DB_PASSWORD=devpass \
danflow serve --port 8000 --reload
```

`--reload` 改 `danflow/` 或 `session-hub.html` 自动重启。前端文件默认从仓库根目录的 `session-hub.html` 加载（`pip install -e .` 时的项目路径）。

### 3. 本地 Hub（端口 7890）

新开一个终端：

```bash
danflow serve --port 7890
```

不设 `DB_HOST`，纯本地 JSONL 模式。

### 4. Sync Agent

先到管理 Hub [初始化并拿到 Token](#初始化--token)，创建 `~/.dan-flow/config.yaml`：

```yaml
server_url: http://127.0.0.1:8000
token: df_your_token_here
```

新开一个终端：

```bash
python3 agent/danflow_sync.py
```

Agent 会把本机的 Cursor / Claude 会话推送到管理 Hub（`:8000`），同时本地 Hub（`:7890`）也在直接扫描 JSONL 展示相同会话。

### 联调验证

| 检查项 | 方法 |
|--------|------|
| 管理 Hub 健康 | `curl http://127.0.0.1:8000/health` |
| 本地 Hub 健康 | `curl http://127.0.0.1:7890/health` |
| Agent 推送成功 | Agent 日志无报错；管理 Hub 看板出现会话 |
| 前端改动生效 | 改 `session-hub.html` → 刷新浏览器（`--reload` 时自动重启） |

---

## 初始化 & Token

首次使用管理 Hub（有 DB）需创建管理员身份：

```bash
curl -X POST http://localhost:8000/api/setup \
  -H 'Content-Type: application/json' \
  -d '{"name": "yourname"}'
```

返回中包含 `token`（`df_` 开头），**仅显示一次，请妥善保存**。

管理员可创建更多身份：

```bash
curl -X POST http://localhost:8000/api/identities \
  -H 'Authorization: Bearer df_yourtoken' \
  -H 'Content-Type: application/json' \
  -d '{"name": "another-device"}'
```

---

## Sync Agent

在每台需要同步的设备上创建 `~/.dan-flow/config.yaml`（或 `config.json`）：

```yaml
server_url: https://your-server.example.com
token: df_...
```

启动 Agent：

```bash
python3 agent/danflow_sync.py
```

Agent 零外部依赖（纯标准库），5 秒轮询，自动发现会话文件。网络断开自动进入 OFFLINE 低功耗模式（30s→5min 递增探测），恢复后自动重连。

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `server_url` | — | 管理 Hub 地址（必填） |
| `token` | — | 身份 token（必填） |
| `poll_interval` | `5` | 轮询间隔（秒） |
| `batch_size` | `65536` | 单次推送上限（字节） |
| `device_name` | 主机名 | 设备标识 |
| `sources` | Cursor + Claude 默认路径 | 自定义扫描路径 |

---

## LLM 配置（可选）

管理 Hub 可接入 OpenAI 兼容 API 自动生成 call sign：

```bash
docker run -d --name danflow-hub \
  -p 8000:8000 \
  -e DB_HOST=pg -e DB_PASSWORD=changeme \
  -e DANFLOW_LLM_API_KEY=sk-... \
  -e DANFLOW_LLM_BASE_URL=https://api.openai.com/v1 \
  -e DANFLOW_LLM_MODEL=gpt-4o-mini \
  dan-flow-hub:latest
```

自建网关（GPUStack 等）：

```bash
  -e DANFLOW_LLM_BASE_URL=http://gpustack.example.com/v1 \
  -e DANFLOW_LLM_API_KEY=your-key \
  -e DANFLOW_LLM_MODEL=your-model-id
```

不配 LLM 变量时，call sign 使用本地词表确定性 fallback，不影响核心功能。

---

## 看板功能

- **Workbench 首页** — 卡片网格展示所有会话，按 全部 / 活跃 / Cursor / Claude 筛选
- **Needs Input 置顶** — 等待输入的会话琥珀色高亮，区分 BLOCKED（hard）和 IDLE?（soft）
- **状态感知** — 三色状态点：🟢 执行中 / 🟠 等待输入 / ⚪ 空闲
- **子代理聚合** — 主会话卡片上用点阵展示子代理状态，点击展开详情
- **对话详情** — 点击卡片查看完整对话，Markdown 渲染 + 代码高亮
- **多身份** — 有 DB 时支持多设备/多人协作，每个身份有独立 call sign
- **Capabilities-driven** — 前端根据 `/api/capabilities` 返回的字段自适应 UI

## 技术栈

| 组件 | 技术 |
|------|------|
| Hub | FastAPI + Uvicorn（统一 `danflow` 包） |
| 数据库 | PostgreSQL 17 + SQLAlchemy + Alembic（可选） |
| Agent | Python 3.10+ 标准库，零依赖 |
| 前端 | 单 HTML，CDN 加载 marked / highlight.js / DOMPurify |
