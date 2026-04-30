# Tasks: hub-enrollment-scoped-tokens

> 依赖：数据模型（单表 credentials vs 扩展 Identity）定稿后再开工。Bootstrap：**A + 向导**（见 `design.md`）；**不**做未初始化仅 `127.0.0.1` 绑定。

## 1. 规格与对齐

- [x] 评审 `specs/hub-enrollment/spec.md` 与 `docs/security-invariants.md` I1/I2/I3（Codex：`reviews/codex-tech-review-2026-03-31.md`，**有条件通过**；遗留 token 与目标态 I2 已在 `design.md`「迁移与兼容」写明过渡策略）
- [x] 迁移策略（遗留 token 兼容）写入 `design.md` 并评审（同上）

## 2. 数据层

- [ ] Alembic migration：注册码表 + 凭据表（或选定模型）
- [ ] 模型与 repository：hash 仅存库、mint/enroll 原子扣次

## 3. Hub 首启与向导

- [x] `session-hub`：**setup 向导**（无 curl 依赖的默认路径）；成功页提示 **保存 token**（仅显示一次）
- [x] `POST /api/setup` 行为与向导一致，供自动化；仍须仅在未初始化时可调

## 4. Hub API（注册码 / enroll）

- [ ] `POST` mint 注册码（admin only）
- [ ] `POST` enroll（匿名 + 限流），返回 sync-scoped 子 token 一次
- [ ] 鉴权：按 scope 拆分依赖，`sync` 不可打 mint / 吊销他人
- [ ] 列凭据 / 吊销（admin），响应无完整 secret

## 5. 现有路由收紧

- [ ] 将 `POST /identities`、注册码 mint、吊销等从「任意有效 token」改为 **admin**
- [ ] sync 路由仅接受 **sync-scoped**（或兼容期 legacy）

## 6. Sync Agent

- [ ] 支持可选 `enrollment_code` 首次握手写配置
- [ ] README / 安全文档：与 `docs/security-invariants.md` 交叉引用更新

## 7. 验证

- [ ] 集成测试：TTL 过期、max_uses=1、吊销后立即 401
- [ ] 回归：无 DB Hub、旧 token 兼容路径（若保留）

## 8. 文档与 OpenSpec

- [ ] 实现完成后：`openspec-verify-change` 或人工对照 spec
- [ ] 归档 change 前同步主 spec（若项目要求）
