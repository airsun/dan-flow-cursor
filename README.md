# Dan Flow

Cursor / Claude Code / Codex 会话看板：实时看哪些会话在跑、哪些在等你输入。
**一套 `danflow` 程序**：不设数据库 = 本机轻量看板；接上 PostgreSQL = 管理 Hub + 多设备同步。

---

## 按目标阅读（先选路径，再下钻）

读文档和写代码一样：**先想清楚「我要达成什么」**，再进细节，比从上往下线性扫更高效。

| 我想… | 请先读 | 关键动作 |
|--------|--------|----------|
| **只用本机看板**（不要库、不要同步） | [模式 A](#模式-a本机看板) | `pip install -e .` → `danflow serve` → 打开 `7890` |
| **部署带库的中心 Hub**（团队 / 服务器） | [模式 B](#模式-b管理-hub-部署) + [身份与 Token](#身份与-token) | 配 `DB_*` 或 Docker → `serve` → **先做 setup 拿 token** |
| **本机把三端都跑起来调试** | [模式 C](#模式-c全本地联调) | PG → 管理 Hub → 本地 Hub → **Token → Agent** |
| **让本机会话推到管理 Hub** | **[身份与 Token](#身份与-token)** → [Sync Agent](#sync-agent) | `curl` 拿 `df_…` → 写 `~/.dan-flow/config.yaml` |
| **库连不上 / migrate 报错** | [PostgreSQL 排错](#postgresql-排错) | `danflow db-check` 与 `serve` 同环境变量 |

> **易混点（刻意放在最前）**  
> - **`DB_PASSWORD`**：给 Hub 进程用（含 `docker run -e`）。  
> - **`DANFLOW_DB_PASSWORD`**：只在本仓库 **`docker compose`** 里用，用来填进容器的 `DB_PASSWORD`。  
> - 环境里若有 **`DATABASE_URL`**，会**盖过**所有 `DB_USER` / `DB_PASSWORD` / `DB_NAME`。

---

## 目录

- [身份与 Token](#身份与-token) — **多设备 / Agent 前必做**
- [模式 A：本机看板](#模式-a本机看板)
- [模式 B：管理 Hub 部署](#模式-b管理-hub-部署)
- [模式 C：全本地联调](#模式-c全本地联调)
- [Sync Agent](#sync-agent)
- [架构说明](#架构说明)
- [LLM 配置](#llm-配置)
- [看板功能](#看板功能)
- [附录](#附录)

---

<a id="身份与-token"></a>

## 身份与 Token

**只有「管理 Hub」（配置了 PostgreSQL）才有身份与 Token。** 本地无 DB 的 Hub 没有这一步。

下面命令里的 **`http://localhost:8000`** 请改成**你实际的管理 Hub 地址（含端口）**，例如 `http://localhost:8480`。

**浏览器向导（推荐）**：若 Hub 尚未初始化，在浏览器打开 Hub 根路径（如 `http://localhost:8480/`）会弹出**首次设置**向导，填写名称即可拿到管理员 token，无需先跑 curl。完成向导后刷新即可进入 Hub 主界面。

### 1）第一次：创建管理员（仅一次）

也可用 curl（适合脚本或自动化）：

```bash
curl -sS -X POST http://localhost:8000/api/setup \
  -H 'Content-Type: application/json' \
  -d '{"name": "yourname"}'
```

响应 JSON 里的 **`token`**（`df_` 开头）**只返回这一次**，请复制保存。

### 2）以后：给新设备发 Token（管理员操作）

```bash
curl -sS -X POST http://localhost:8000/api/identities \
  -H 'Authorization: Bearer df_你的管理员token' \
  -H 'Content-Type: application/json' \
  -d '{"name": "another-device"}'
```

同样从响应里取新设备的 **`token`**。

### 3）给 Sync Agent 用：写入配置文件

路径固定：**`~/.dan-flow/config.yaml`**（或 `config.json`）。**`server_url` 必须与浏览器打开的管理 Hub 完全一致（含端口）。**

```yaml
server_url: http://localhost:8000
token: df_粘贴上面的token
```

> **Agent 报 `401`？** 优先检查：`server_url` 端口是否和 Hub 一致、token 是否整段复制无空格、是否换过库导致旧 token 失效。

---

<a id="模式-a本机看板"></a>

## 模式 A：本机看板

```bash
pip install -e .
danflow serve
```

浏览器打开 **http://localhost:7890**。自动轮询本机 `~/.cursor/projects/`、`~/.claude/projects/`、`~/.codex/sessions/`、`~/.codex/archived_sessions/` 下的 `.jsonl`。

### `danflow serve` 常用参数

| 参数 | 说明 | 默认 |
|------|------|------|
| `--host` | 监听地址 | `0.0.0.0` |
| `--port` | 端口 | 无 DB：`7890`；有 DB：`8000` |
| `--reload` | 改代码自动重启 | 关 |

---

<a id="模式-b管理-hub-部署"></a>

## 模式 B：管理 Hub 部署

需要 PostgreSQL；启动时会自动跑 Alembic migration。

### 裸跑

```bash
pip install -e .

DB_HOST=192.168.1.100 \
DB_USER=danflow \
DB_PASSWORD='your-password' \
DB_NAME=danflow \
danflow serve --port 8000
```

浏览器访问你设的端口。然后按 **[身份与 Token](#身份与-token)** 完成 setup。

<a id="postgresql-排错"></a>

### PostgreSQL 排错

与 `serve` **同一套环境变量**执行：

```bash
DB_HOST=192.168.x.x DB_USER=dan DB_PASSWORD='…' DB_NAME=dan-flow danflow db-check
```

可看到配置来自 **`DATABASE_URL` 还是 `DB_*`**，并用与迁移相同的 `psycopg` 做 `SELECT 1`。

若 **`db-check` 成功但 `serve` 在 Migration 阶段仍报密码错误**：请确认已使用包含 `migrations/env.py` 修复的代码版本（曾用 `str(URL)` 导致密码变成字面量 `***`）。

### Docker

构建：`docker build -t dan-flow-hub:latest .`

**`docker run` 使用 `DB_PASSWORD`（不要用 `DANFLOW_DB_PASSWORD`）。** 密码含 `@` 时建议：`-e 'DB_PASSWORD=…'`。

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

挂载本地 `session-hub.html`：

```bash
docker run -d --name danflow-hub \
  -p 8000:8000 \
  -e DB_HOST=pg -e DB_PASSWORD=changeme \
  -v $(pwd)/session-hub.html:/app/static/index.html:ro \
  dan-flow-hub:latest
```

使用 `DATABASE_URL` 时与 `DB_*` 二选一；URL 里密码中的 `@` 需写成 `%40`。

### docker compose

**场景 1 — 自带 PostgreSQL**

```bash
DANFLOW_DB_PASSWORD=changeme docker compose --profile local-db up -d
```

**场景 2 — 只起 Hub，连外部库**

```bash
DB_HOST=your-db-host DANFLOW_DB_PASSWORD=changeme docker compose up -d
```

自定义用户/库名示例：

```bash
DB_HOST=192.168.x.x DB_USER=dan DB_NAME=dan-flow \
  DANFLOW_DB_PASSWORD=secret docker compose up -d
```

<details>
<summary><strong>附录：容器 / compose 环境变量表（点击展开）</strong></summary>

**Hub 容器（`docker run` 或 compose 内）**

| 变量 | 作用 | 默认 | 备注 |
|------|------|------|------|
| `DB_HOST` | PostgreSQL 主机 | — | 设了即 DB 模式 |
| `DB_PORT` | 端口 | `5432` | |
| `DB_USER` | 用户 | `danflow` | |
| `DB_PASSWORD` | 密码 | `danflow` | **`docker run` 用此名** |
| `DB_NAME` | 库名 | `danflow` | |
| `DATABASE_URL` | 完整 URL | — | 优先于 `DB_*` |
| `DANFLOW_LLM_API_KEY` | OpenAI 兼容密钥 | — | 不设则 call sign 走本地词表 |
| `DANFLOW_LLM_BASE_URL` | 根 URL（含 `/v1`） | 见代码默认 | |
| `DANFLOW_LLM_MODEL` | 模型 ID | `gpt-4o-mini` | |
| `DANFLOW_LLM_TIMEOUT` | 超时秒数 | `15` | |
| `DANFLOW_CLAUDE_API_KEY` | 已弃用 | — | 仅作 LLM key 回退 |
| `DANFLOW_IDENTITY_*` | Hub 展示用身份 | — | 无 DB 时前端展示 |
| `STATIC_HTML_PATH` | 前端 HTML | 容器内默认 | |
| `DANFLOW_SOURCES` | JSONL 源 JSON | 默认 Cursor+Claude+Codex | 仅无 DB 模式 |

**仅 compose 宿主侧**

| 变量 | 作用 |
|------|------|
| `DANFLOW_DB_PASSWORD` | 写入容器内 `DB_PASSWORD`；`local-db` 时也是 Postgres 密码 |
| `DANFLOW_PORT` | 映射到 Hub `8000` 的宿主机端口 |

</details>

---

<a id="模式-c全本地联调"></a>

## 模式 C：全本地联调

顺序建议：**数据库 → 管理 Hub →（可选）本地 Hub → 身份 Token → Agent**。

### 1. 数据库

```bash
docker run -d --name danflow-pg \
  -p 5432:5432 \
  -e POSTGRES_DB=danflow \
  -e POSTGRES_USER=danflow \
  -e POSTGRES_PASSWORD=devpass \
  postgres:17-alpine
```

若用 compose 只起 `db`，需给 `db` 加 `ports: ["5432:5432"]` 才能让宿主机上的 `danflow` 连上。

### 2. 管理 Hub（示例端口 8000）

```bash
pip install -e .

DB_HOST=127.0.0.1 \
DB_PASSWORD=devpass \
danflow serve --port 8000 --reload
```

### 3. 本地 Hub（示例端口 7890，新终端）

```bash
danflow serve --port 7890
```

不设 `DB_HOST`。

### 4. Token + Agent

按 **[身份与 Token](#身份与-token)** 对 `http://127.0.0.1:8000`（或你的端口）做 setup，再配 `~/.dan-flow/config.yaml`，最后：

```bash
python3 agent/danflow_sync.py
```

### 联调自检

| 检查 | 命令 / 现象 |
|------|-------------|
| 管理 Hub | `curl http://127.0.0.1:8000/health` |
| 本地 Hub | `curl http://127.0.0.1:7890/health` |
| Agent | 日志无报错；管理 Hub 看板出现会话 |

---

<a id="sync-agent"></a>

## Sync Agent

**配置前提**：已完成 **[身份与 Token](#身份与-token)**，并把 **`df_…` token** 写入 **`~/.dan-flow/config.yaml`** 或 **`config.json`**。

```yaml
server_url: https://your-server.example.com
token: df_...
```

```bash
python3 agent/danflow_sync.py
```

零第三方依赖（标准库；若用 `config.yaml` 需本机已装 **PyYAML**），默认 5s 轮询；断网会进入 OFFLINE 退避，恢复后自动重连。

**Python**：仓库**约定基线 3.12.12**（见 `.python-version`），与 Hub 开发环境一致；**不等于** Agent 仅支持该补丁版——脚本仍兼容 **3.10+**，仅在旧系统上可继续用系统 `python3`。

| 配置项 | 默认 | 说明 |
|--------|------|------|
| `server_url` | — | 管理 Hub 根地址（必填） |
| `token` | — | `df_` token（必填） |
| `poll_interval` | `5` | 秒 |
| `batch_size` | `65536` | 单次推送字节上限 |
| `device_name` | 主机名 | 设备展示名 |
| `sources` | Cursor+Claude+Codex 路径 | 自定义 JSONL 根目录 |

默认 source 等价于：

```yaml
sources:
  - type: cursor
    path: ~/.cursor/projects
  - type: claude
    path: ~/.claude/projects
  - type: codex
    path: ~/.codex/sessions
  - type: codex
    path: ~/.codex/archived_sessions
```

Codex source 会读取 `session_meta.cwd` / `session_meta.git.repository_url` 来归属项目；对话主线来自 `event_msg.user_message` 与 `event_msg.agent_message`，工具输出只做简短进度摘要。

---

<a id="架构说明"></a>

## 架构说明

| 端 | 作用 | 怎么跑 |
|----|------|--------|
| **本地 Hub** | 只看本机 JSONL | `danflow serve` 且**不设** `DB_HOST` |
| **管理 Hub** | 中心看板 + API + 身份 | `danflow serve` **且设** `DB_HOST`（或 Docker） |
| **Sync Agent** | 把本机会话推到管理 Hub | `python3 agent/danflow_sync.py` |

```
开发机 A                         服务器 / 本机管理端
┌────────────┐                  ┌──────────────────┐
│ 本地 Hub   │                  │  管理 Hub        │
│ :7890      │                  │  :8000 / 自定义   │
└────────────┘                  │  ┌────────────┐  │
┌────────────┐  ── push ──────► │  │ PostgreSQL │  │
│ Sync Agent │                  │  └────────────┘  │
└────────────┘                  └──────────────────┘
```

---

<a id="llm-配置"></a>

## LLM 配置

管理 Hub 可接 OpenAI 兼容网关生成 call sign；不配则本地词表 fallback。

```bash
docker run -d --name danflow-hub \
  -p 8000:8000 \
  -e DB_HOST=pg -e DB_PASSWORD=changeme \
  -e DANFLOW_LLM_API_KEY=sk-... \
  -e DANFLOW_LLM_BASE_URL=https://api.openai.com/v1 \
  -e DANFLOW_LLM_MODEL=gpt-4o-mini \
  dan-flow-hub:latest
```

自建网关时改 `DANFLOW_LLM_BASE_URL` / `DANFLOW_LLM_MODEL` 即可。

---

<a id="看板功能"></a>

## 看板功能

- **Workbench** — 卡片网格，按全部 / 活跃 / Cursor / Claude / Codex 筛选
- **Needs Input 置顶** — 等待输入高亮（BLOCKED / IDLE?）  
- **状态点** — 执行中 / 等待输入 / 空闲  
- **子代理** — 主卡片点阵，可展开  
- **对话详情** — Markdown + 代码高亮  
- **多身份** — 有 DB 时每人/每设备独立 call sign  
- **Capabilities** — 前端随 `/api/capabilities` 自适应  
- **连接态** — 左下角以 **HTTP 结果**为准：`LOCAL`（本机 Hub 且 `/api/sessions` 成功）、`CONNECTED`（管理 Hub 且会话 API 成功）、`HUB`（管理 Hub 已可达但未登录）、`OFFLINE`（失败或非预期状态码）；不再仅凭 `fetch` 完成即显示已连接。

### 会话与时间（API）

看板用 **ISO 8601 UTC**（后缀 `Z`）做「绝对时间」真相源；**`ageSec`** 仍为相对时长（秒），与同一轮响应一起下发，便于列表排序与「几分钟前」文案。

**`GET /api/sessions`** — 每条会话（及 `children[]` 子会话）在原有字段之外包含：

| 字段 | 说明 |
|------|------|
| `lastUpdatedIso` | Hub 视角下该会话最后更新时间（DB 为 `sessions.last_updated`；本机 Memory 为 JSONL 文件 `mtime`）。 |
| `firstSeenIso` | 仅 **DBStore** 返回（`sessions.first_seen`）。MemoryStore 列表**无此字段**。 |
| `children[].lastUpdatedIso` | 子会话同上，与顶层语义一致。 |

**`GET /api/session/{id}`** — 在 `messages` 之外增加会话级时间；每条消息增加规范化时间：

| 字段 | 说明 |
|------|------|
| `lastUpdatedIso` / `firstSeenIso` | 会话级；`firstSeenIso` 仅 **DBStore**。 |
| `messages[].ts` | 同步/解析入库的原始时间字符串（可能为空或格式因端而异）。 |
| `messages[].tsIso` | 由 `ts` **尽力解析**得到的 UTC ISO；无法解析时为 JSON **`null`**。消息顺序仍以服务端 **`seq`** 为准，不依赖 `tsIso`。 |

---

<a id="附录"></a>

## 附录

### 设计与安全不变量（注册码 / 子 token）

若参与 **enrollment、scoped token、Bootstrap** 相关实现或评审，见 **[docs/security-invariants.md](docs/security-invariants.md)**（含 I1/I2/I3、Bootstrap 形态 A–D、OpenSpec 引用模板）。变更草案目录：**[openspec/changes/hub-enrollment-scoped-tokens/](openspec/changes/hub-enrollment-scoped-tokens/)**（`proposal.md` / `design.md` / `tasks.md` / `specs/hub-enrollment/spec.md`）。

### 技术栈

> **Python：「统一到 3.12.12」指约定基线，不是「只允许这一版」。**
> 仓库用 `.python-version`、Docker 基础镜像等把**默认/协作环境**钉在 **3.12.12**，与 pyenv global 对齐；**兼容范围**仍按各组件声明（例如 Hub 为 **3.12 整段** `>=3.12,<3.13`，Agent 脚本仍可在 **3.10+** 运行）。二者不矛盾。

| 组件 | 技术 |
|------|------|
| Python（Hub / CLI） | 约定 **3.12.12**；`pyproject.toml` 要求 **3.12 系列** `>=3.12,<3.13`（非「仅补丁 .12」） |
| Hub | FastAPI + Uvicorn，`danflow` 包 |
| 数据库 | PostgreSQL + SQLAlchemy + Alembic（可选） |
| Agent | 与仓库**同一约定基线 3.12.12**；实现上仍兼容 **3.10+** 标准库（可选 PyYAML）——统一是默认环境，不是收窄兼容声明 |
| 前端 | 单 HTML + CDN（marked / highlight.js / DOMPurify） |

### 文档结构说明（为何这样排）

- **文首「按目标阅读」**：减少「从头读到尾才找到 Token」的挫败感，符合**任务驱动**阅读习惯。  
- **身份与 Token 独立成章、在模式 B 之前**：同步与 Agent 的**硬前置**集中呈现，避免散落在后文。  
- **大表收入 `<details>`**：需要查参考时再展开，降低首屏**认知负荷**。  
- **重复信息只在一处写全**：其它章节用链接指回，避免多处改写不同步。
