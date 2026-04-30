## Why

当前 Dan Flow 有两套独立实现：`session-hub.py`（零依赖、内存、读本机 JSONL）和 `server/app`（FastAPI + Postgres、接收 sync push）。它们共享前端 HTML 但代码完全分离——parser、state engine、API 各维护一份，已出现漂移。概念上 Hub 就是一个东西，差异只是部署形态和数据范围，不应该是两套代码。

统一为一套 Hub 实现：无 DB 时读本机 JSONL，有 DB 时读 DB 并接收 sync push。"server" 不是软件模式，是诉求驱动的部署选择——有管理 identity 和汇聚多设备分析的需求时，部署 Hub + DB + Sync，这就是 "server"。

## What Changes

- **BREAKING** 废弃 `session-hub.py` 独立文件，Hub 统一为单一 Python 应用
- Hub 支持两种数据源：本机 JSONL 直读（无 DB）和 DB 读取（有 DB），由配置决定
- Hub 接收 sync push 时负责解析和入库，Sync 只做 HTTP 搬运
- identity 在 Hub 层面自治：本地 Hub 有自身 identity（名字、callSign），不依赖管理 Hub
- 管理能力（identity CRUD、token 签发）在有 DB 时可用
- Sync agent 保持完全独立：不含 Hub 逻辑，不被 Hub 依赖，离线时功耗最低
- 前端去掉 `mode` 概念，纯粹基于字段有无做 progressive enhancement
- Hub 追求极简灵活部署：CLI 按需启动、pip install 即用

## Capabilities

### New Capabilities

- `hub-core`: 统一 Hub 应用核心——数据源抽象（JSONL / DB）、共享 parser、共享 state engine、配置驱动的能力启停、CLI 入口
- `hub-identity`: Hub 层面的 identity 能力——自身 identity 自治运作、有 DB 时扩展为 identity 管理（CRUD、token、callSign）
- `hub-sync-ingestion`: Hub 接收 sync push 的数据摄入能力——接收、解析、入库，不含同步调度逻辑

### Modified Capabilities

- `sync-agent`: Sync agent 离线策略重构——ONLINE/OFFLINE 状态机、离线时功耗最低（长间隔 health check）、唤醒加速
- `session-hub-web`: 前端去掉 mode 切换，改为纯字段驱动的 progressive enhancement

## Impact

- **代码结构**：`session-hub.py` 被替代，`server/app` 演化为统一 Hub。目录结构重组
- **依赖**：本地使用不再零依赖，需要 pip install（FastAPI 或更轻量框架）
- **部署**：本地从 `python3 session-hub.py` 变为 `pip install danflow && danflow`（或类似）
- **Docker**：docker-compose.yml 调整，Hub 镜像统一
- **API**：`/api/capabilities` 响应结构变化——去掉 `mode` 字段，改为能力描述
- **前端**：`session-hub.html` 中所有 `mode === 'server'` / `mode === 'local'` 分支改为字段检测
- **Sync agent**：重试逻辑重写，但 API 契约（/sync/handshake、/sync/push）不变
