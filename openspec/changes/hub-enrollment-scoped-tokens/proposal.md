## Why

当前管理 Hub 与 Sync Agent 共用 **同一类 Identity token**（`df_…`），权限未按「仅同步」与「治理」拆分；新设备准入依赖管理员 `curl` 或等价 API，缺少 **短时、限量、可审计** 的注册窗口。内网零信任场景下，需要：

- **注册码**：管理员在明确时间窗口内向待接入环境发放票据，过期/限次作废；
- **子 token**：握手后签发 **有效期可控** 的凭据，**sync-scoped** 与 **admin-scoped** 分离；
- **Bootstrap**：首把管理钥匙的形态可配置（冷启动 setup / 部署密钥 / 纯注册码链等），且满足 [docs/security-invariants.md](../../../docs/security-invariants.md) 中的 **I1 / I2 / I3**。

## What Changes

- **新增能力 `hub-enrollment`**：注册码 mint（admin）、消费（enroll）、审计字段；与现有 identity 模型衔接或演进为「凭据多行 / scope」。
- **认证与授权**：区分 **sync** 与 **admin** scope；Sync Agent 默认仅持 sync-scoped 子 token；治理 API 仅 admin-scoped（或等价强认证）。
- **吊销**：按 **设备 / credential** 粒度撤销，列表不返回完整明文 token（掩码 + id）。
- **Bootstrap**：已锁定为 **形态 A**（见 `design.md`）：**Web 向导**完成首启 setup，**禁止**把 curl 作为唯一面向用户的路径；**不**强制未初始化阶段仅监听 `127.0.0.1`（监听与现有一致，由部署层控暴露面）。**禁止**「每次进程启动在日志里吐管理员 token」。
- **Sync Agent（可选阶段）**：支持「仅 `server_url` + 注册码」首次 enroll，持久化子 token 至 `~/.dan-flow`。
- **BREAKING 风险**：若从「单 token Identity」迁移到「多凭据 + scope」，需迁移策略与兼容期（在 design 中定稿）。

## Non-goals（本 change 首版可不包含）

- 公网多租户 SaaS 级 IdP / OAuth 完整替代。
- 客户端 mTLS（可作为后续 hardening）。
- 管理 Hub Web UI 全量重做（可先 API + 最小向导）。

## Capabilities

| 能力 | 说明 |
|------|------|
| `hub-enrollment`（新） | 注册码生命周期、enroll、scoped 子 token 签发与吊销、审计 |
| `hub-identity`（改） | 与 enrollment / scope 对齐的数据模型与鉴权依赖 |
| `sync-agent`（改） | 可选 enroll 流程与配置形态 |

## Impact

- **数据库**：新表或 `Identity` 扩展（凭据、scope、`expires_at`、注册码 hash 等）。
- **API**：新端点（mint / enroll / revoke credential）；现有 protected 路由按 scope 收紧。
- **运维文档**：README / 安全不变量已部分覆盖；实现后更新操作手册与威胁模型一句段。
- **兼容性**：现有仅 `token` 的 Agent 配置需明确过渡期（design）。
