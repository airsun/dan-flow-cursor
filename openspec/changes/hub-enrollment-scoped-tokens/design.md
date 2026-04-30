# Design: hub-enrollment & scoped tokens

## 规范依据（验收不变量）

本设计与实现 **必须** 符合仓库 **[docs/security-invariants.md](../../../docs/security-invariants.md)**：

- **[I1](../../../docs/security-invariants.md#inv-i1)** — Bootstrap / 管理员凭据仅一次暴露、非日志渠道
- **[I2](../../../docs/security-invariants.md#inv-i2)** — Admin scope 与 Sync scope 分离
- **[I3](../../../docs/security-invariants.md#inv-i3)** — 注册码 TTL、max_uses、hash 存储、审计、限流

文内导航：[Bootstrap 形态](../../../docs/security-invariants.md#bootstrap-forms) · [I1](../../../docs/security-invariants.md#inv-i1) · [I2](../../../docs/security-invariants.md#inv-i2) · [I3](../../../docs/security-invariants.md#inv-i3)

（注：若 GitHub 未解析相对链，请从仓库根打开 `docs/security-invariants.md`。）

---

## Bootstrap 形态选型（已锁定）

| 选项 | 含义 | 选用 |
|------|------|------|
| **A** | 冷启动 Setup（未初始化时单次下发 admin 凭据） | **☑ 采用** |
| **B** | 部署期 `BOOTSTRAP_SECRET` | ☐ 本 change 不采用 |
| **C** | 纯注册码链、无匿名 setup | ☐ 本 change 不采用 |
| **D** | Break-glass | **☑ 文档化**（运维手册，非日常路径） |

### A 的落地约定（产品 / 安全）

1. **向导，不要 curl**
   - 首启且库中 **0 个 Identity** 时，**session-hub Web** 进入 **setup 向导**（输入名称 → 展示 token **一次** → 可选 call sign 流程）。
   - **不**把「复制 curl 完成 setup」作为唯一路径；`POST /api/setup` 仍可存在供自动化，但 **面向人的默认路径是浏览器向导**。

2. **监听地址**
   - **不设**「未初始化必须 `127.0.0.1`」特例；HTTP **始终**按用户配置的 `--host` / 默认绑定（如 `0.0.0.0`）。网络暴露面由部署（防火墙、仅内网 DNS、TLS 等）负责。

3. **与 I1 一致**
   - Token **仅**在向导成功响应（及可选的受控 API 响应）中出现 **一次**；**不**写入应用 INFO 日志。

### 后续设备（不变）

仍走 **I3 注册码** → `enroll` → **sync-scoped 子 token**（与 [I2](../../../docs/security-invariants.md#inv-i2) 一致）；管理员日常使用 **admin-scoped** 凭据，不从日志取密钥。

---

## 数据模型（草案，实现时可调整）

### EnrollmentCode（注册码）

- `id`, `code_hash`, `expires_at`, `max_uses`, `uses_count`, `created_by`（admin credential / identity id）, `created_at`, `label`（可选）, `revoked_at`（可选）
- 明文码 **仅 mint 响应一次**

### Credential（子 token，或扩展现有 Identity）

二选一（实现前定稿）：

1. **新表 `credentials`**：`identity_id`（可选，设备归属）、`token_hash`, `scope` (`sync` | `admin`), `expires_at`, `revoked_at`, `device_label`, `created_via` (`setup` | `enroll` | `rotate`)
2. **扩展 Identity**：多列多 token — 复杂度高，不推荐与 I2 混同一 hash

**I2 要求**：sync 与 admin **不得**共用同一 `token_hash` 行声称不同 scope。

### 与现有 `Identity` 关系

- 选项 A：每个 **设备** enroll 仍创建或使用一个 `Identity`（名称 = device），其下挂 **一条 sync credential**
- 选项 B：`Identity` 仅表示「人/组织」，Device 独立 — 迁移面更大

---

## API 草案（REST 形状，路径以实现为准）

| 操作 | 方法 | 鉴权 | 说明 |
|------|------|------|------|
| Mint 注册码 | `POST /api/enrollment-codes` | admin-scoped | body: `ttl_sec`, `max_uses`, `label?`；返回明文码一次 |
| Enroll | `POST /api/enrollment-codes/consume` 或 `/api/enroll` | 无 Bearer；body 含 **code** + `device_name?` | 返回 **sync-scoped** 子 token 一次 |
| 列设备/凭据 | `GET /api/credentials` 或扩展现有 identities | admin | 无完整 secret，仅掩码与前缀 |
| 吊销凭据 | `POST /api/credentials/{id}/revoke` | admin | 立即或下一校验点失效（spec 写清） |

**限流**：`enroll` 按 IP / 全局（I3）。

---

## 鉴权中间件

- 解析 Bearer → 查 `credentials`（或等价）→ 附加 `scope` 与 `principal` 到 request context
- 路由表或依赖项声明 `require_admin` / `require_sync` / `require_any_authenticated`

---

## Sync Agent

- 配置扩展：`enrollment_code`（可选，仅首次）；成功后写入 `token`，清除 code
- 与现有「仅 token」配置 **向后兼容** 的策略在 tasks 中实现并文档化

---

## 迁移与兼容（已定稿策略）

**目标态（I2）**：admin 与 sync **密钥材料分离**，不得在同一 `token_hash` 行上同时承担两种 scope。

**兼容期（当前代码形态）**：仅存在 `Identity.token_hash` 的凭据在语义上是 **遗留「全功能」token**（可同时用于 sync 与管理 API）。这与 **目标态 I2** 不一致，但可接受为 **限时过渡**，须同时满足：

1. **截止条件**：scoped `credentials` 表与路由收紧（tasks §5）落地后，**新发**凭据必须分 scope；遗留行须迁移、轮换或显式标记并在文档中公示下线时间。
2. **收紧路径**：兼容期内若保留 legacy，应对 **mint 注册码、吊销、批量治理** 等高危面按 spec 逐步改为仅 admin-scoped 或独立 admin 凭据；不得无限期依赖「一把 token 打全部」。
3. **不写入日志**：仍遵守 I1 — 明文 token 不在 INFO 日志中再现。

Codex 技术评审见 [reviews/codex-tech-review-2026-03-31.md](reviews/codex-tech-review-2026-03-31.md)，结论为 **有条件通过**：主要风险在 legacy 与 I2 的表述需如上显式化；实现前可再跑一轮评审确认。

---

## 风险与待决

- 前端 setup 流程与「仅 API enroll」并行时的重复叙事
- `enroll` 匿名面的 DDoS（内网亦需限流）
- 与 `unified-hub-architecture` 已合并代码的冲突面：以本 change 的 spec 为准迭代
