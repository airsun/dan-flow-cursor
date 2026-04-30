# Codex 技术评审 — hub-enrollment-scoped-tokens

- **工具**：`codex exec -s read-only -m gpt-5 --full-auto`（CLI 0.117；若日志显示 `workspace-write` 为 Codex 内部策略，以本文件为准）
- **日期**：2026-03-31
- **输入**：`design.md`、`specs/hub-enrollment/spec.md`、`tasks.md`、`docs/security-invariants.md` 全文

**后续**：评审后已在 `design.md`「迁移与兼容」补充遗留 token 与 I2 目标态的对照，供实现与 §5 路由收紧引用。

---

**架构合理性** — ⚠️ 关注
- 模块边界与依赖
  - 优点：将 `EnrollmentCode` 与 `Credential` 分离，鉴权中间件用 `require_admin` / `require_sync` 明确依赖方向，利于扩展与测试。参考：`openspec/changes/hub-enrollment-scoped-tokens/design.md`「数据模型」「鉴权中间件」。
  - 风险：若选择“扩展 Identity”而非新表，极易在同一行混用 scope，弱化 I2。建议强制选项“新表 credentials”，并在 schema 层加唯一性与外键约束。参考：`openspec/changes/hub-enrollment-scoped-tokens/design.md`「数据模型」。
- 可扩展性与演进
  - 缺失“旋转 rotate”与“设备更名/标签”流程接口，后续不可避免。建议补充 `POST /api/credentials/{id}/rotate` 与 `PATCH /api/credentials/{id}`。参考：`openspec/changes/hub-enrollment-scoped-tokens/design.md`「API 草案」。
  - 首次 setup 的“多实例竞态”未落地。建议在 DB 侧引入“初始化哨兵行 + advisory lock”，确保仅一节点完成初始化。参考：`openspec/changes/hub-enrollment-scoped-tokens/design.md`「Bootstrap 形态选型」。
- 数据一致性
  - 注册码消费与计数需要原子性与幂等防抖。建议使用 `UPDATE ... WHERE id=? AND uses_count < max_uses AND now() < expires_at RETURNING *` 或 `SELECT ... FOR UPDATE`，并支持 `Idempotency-Key`。参考：`openspec/changes/hub-enrollment-scoped-tokens/design.md`「Enrollment consume」。
- 建议
  - 采用 `credentials` 独立表；为 `code_hash`、`token_hash`、`expires_at` 建索引；为 `revoked_at IS NULL` 建部分索引；所有 token/码比较走常量时间比较。参考：`openspec/changes/hub-enrollment-scoped-tokens/design.md`「数据模型」。

**安全风险** — ❌ 需修改
- Setup 向导暴露面
  - 设计明确“不强制 127.0.0.1”，但缺少运行期护栏。建议：当“未初始化且绑定非回环”时，需显式 `--allow-remote-setup` 或环境变量门闩，并在 UI/日志给出高危警告；强制 TLS，或在无 TLS 时禁止远程来源访问。参考：`openspec/changes/hub-enrollment-scoped-tokens/design.md`「监听地址」。
  - 向导与 `POST /api/setup` 需 CSRF 防护与一次性 nonce；并加“完成后立即禁用端点”与“页面不可回显密钥”。参考：`session-hub` 实现与 `openspec/changes/hub-enrollment-scoped-tokens/design.md`「A 的落地约定」。
- Secret 存储与抗脱库
  - 仅“hash(码/令牌)”不足以抵抗短码离线爆破。建议：使用 `Argon2id`（高成本）+ 每条随机 salt + 全局 pepper（KMS），并规范化 token/注册码前缀（如 `hub_sync_...`/`hub_admin_...`）以便掩码与检测。参考：`docs/security-invariants.md`「I3 存储」与 `openspec/changes/hub-enrollment-scoped-tokens/design.md`「Scoped credentials」。
- 认证授权边界
  - 迁移期“legacy_full”若可打 admin 与 sync，将直接违反最小权限。至少应禁止其 mint 注册码与吊销操作，并设置限时熔断。参考：`openspec/changes/hub-enrollment-scoped-tokens/design.md`「迁移与兼容」。
- 输入与输出
  - `enroll` 错误回包应避免区分“不存在 vs 过期”造成枚举，建议统一错误码并在审计中区分；日志彻底脱敏（仅前缀）。参考：`openspec/changes/hub-enrollment-scoped-tokens/design.md`「Requirement: Enrollment consume」。
- 限流与滥用
  - 需明确算法与配额：每源 IP 令牌桶、全局速率、失败惩罚、告警阈值与度量指标。建议落到配置与中间件并加入集成测试。参考：`openspec/changes/hub-enrollment-scoped-tokens/design.md`「Rate limiting on enroll」。
- 其他
  - Host header 校验、防开放重定向、统一 CORS 策略（`enroll` 默认非浏览器调用，应拒绝跨域）。参考：`openspec/changes/hub-enrollment-scoped-tokens/design.md`「Hub API」。

**性能隐患** — ⚠️ 关注
- 热点鉴权路径
  - 每次请求查库验证 `token_hash` 可能成瓶颈。建议：小 TTL LRU 缓存（含撤销版本号）+ 变更驱动失效；文档化 revoke SLA 为“立即”（推荐）或“≤N 秒”。参考：`openspec/changes/hub-enrollment-scoped-tokens/design.md`「Revoke SLA」。
- 注册码消费竞争
  - 高频 enroll 需用行级锁或原子更新防止 `uses_count` 竞争；为 `expires_at` 增加过期清理任务，避免表膨胀。参考：`openspec/changes/hub-enrollment-scoped-tokens/design.md`「Enrollment consume」。
- 列表接口
  - `GET /api/credentials` 需分页、筛选与索引，避免 N+1。参考：`openspec/changes/hub-enrollment-scoped-tokens/design.md`「Credential listing」。

**API 设计一致性** — ⚠️ 关注
- 路径与资源命名
  - 建议统一“资源风格”：选择其一并贯穿，如 `POST /api/enrollment-codes/{id}:consume` 或 `POST /api/enroll`，避免双形态共存。参考：`openspec/changes/hub-enrollment-scoped-tokens/design.md`「API 草案」。
- 状态码与错误模型
  - 统一 401/403 语义；为 4xx 提供稳定 `code` 字段（如 `enrollment_expired` / `forbidden_scope`）。参考：`specs/hub-enrollment/spec.md`。
- 命名风格与响应包裹
  - 对齐现有接口的字段风格（`snake_case`/`camelCase`）与 envelope（有无 `data` 包裹）。请在 `specs/hub-enrollment/spec.md` 明确。
- 安全响应
  - 创建/返回子 token 仅一次；列表仅展示掩码前缀且固定长度（例如前 6 后 4）。参考：`openspec/changes/hub-enrollment-scoped-tokens/design.md`「Credential listing and revocation」。

**任务拆分质量** — ⚠️ 关注
- 优点：从 spec 对齐 → 数据层 → 首启 → API → 验证 → 文档，序列合理。参考：`openspec/changes/hub-enrollment-scoped-tokens/tasks.md`。
- 缺口（建议新增复选项）
  - “多实例首启竞态与哨兵/锁”实现与测试。
  - “限流中间件与配置”具体实现与集成测试（含观测指标）。
  - “审计轨迹落库”与查询接口/导出（mint/enroll/revoke）。参考：`openspec/changes/hub-enrollment-scoped-tokens/design.md`「Audit trail」。
  - “令牌旋转 rotate”API 与代理侧无缝轮换。
  - “撤销 SLA 测试”与缓存一致性测试。
  - “迁移策略执行计划”：legacy token 处置、时间表与回滚方案。参考：`openspec/changes/hub-enrollment-scoped-tokens/design.md`「迁移与兼容」。
  - “文档”补充部署警示与 TLS 要求（远程 setup 条件）。参考：`README`/`docs/`。

**规格与安全不变量对照（I1/I2/I3）** — ❌ 需修改
- I1（Bootstrap 仅一次、非日志渠道）— ✅ 通过（附改进建议）
  - 设计已明确“仅一次回显、不写 INFO、重启不再下发”，与 I1 一致。参考：`docs/security-invariants.md#inv-i1`，`openspec/changes/hub-enrollment-scoped-tokens/design.md`「A 的落地约定」。
  - 建议补强：CSRF/nonce、远程 setup 门闩、TLS 强制或危险提示。
- I2（Admin vs Sync 分离）— ❌ 冲突
  - 冲突点：兼容期“legacy_full”若维持一把 token 同时打 admin 和 sync，将违背“不共用同一 token_hash 行却声称不同 scope”。参考：`docs/security-invariants.md#inv-i2` 与 `openspec/changes/hub-enrollment-scoped-tokens/design.md`「迁移与兼容」。
  - 修正建议（择一或组合）：
    - 将 legacy 视为“仅 admin 登录一次即强制旋转”：首次进入管理面即签发新 admin token，并立即吊销 legacy；sync 端需独立 enroll/旋转。
    - 若必须临时保留：标记 `scope=legacy_full` 但禁用敏感治理面（mint/吊销/创建身份），并设定明确截止日期与 feature flag，验收前移除。
- I3（注册码 TTL、max_uses、hash、审计、限流）— ⚠️ 关注
  - 规范基本覆盖，但实现细节需落地：哈希方案（KDF+salt+pepper）、审计字段最小集、统一错误语义、具体限流算法与指标。参考：`docs/security-invariants.md#inv-i3`，`openspec/changes/hub-enrollment-scoped-tokens/design.md`「Rate limiting」「Audit trail」。

**具体修改建议（摘重点）**
- 新增或调整文档与规格
  - 在 `openspec/changes/hub-enrollment-scoped-tokens/design.md` 明确：选择“新表 `credentials`”；定义 revoke SLA=立即；定义 `token`/`code` 前缀与掩码规则；补充多实例首启锁与门闩；补充 rotate API。
  - 在 `specs/hub-enrollment/spec.md` 固化错误模型与状态码、字段命名风格与响应 envelope、一致的分页规范。
  - 在 `docs/security-invariants.md` 增补“推荐哈希/KDF实践”与“远程 setup 的运行期警示”提示段（不改变 I1/I2/I3 主旨）。
- 新增或调整任务
  - 在 `openspec/changes/hub-enrollment-scoped-tokens/tasks.md` 增加：限流实现与测试、审计落库与导出、rotate 与双写过渡、初始化锁、TLS/部署警示文档、legacy 熔断里程碑与回滚。
- Schema/实现要点
  - `enrollment_codes(code_hash, expires_at, max_uses, uses_count, created_by, created_at, label, revoked_at)`：`(code_hash, revoked_at IS NULL)` 唯一索引；消费走原子更新。
  - `credentials(token_hash, scope, revoked_at, expires_at, identity_id, device_label, created_via)`：`(token_hash, revoked_at IS NULL)` 唯一索引；`scope` 枚举不含 `legacy_full`（如需临时值，配合后门禁用治理操作）。
  - 鉴权中间件统一常量时间比较、审计打点（who/when/ip/ua/resource/outcome），日志仅前缀。

**总体结论** — 有条件通过
- 设计方向正确，能满足 I1/I3 且总体可落地。但 I2 在“legacy_full 兼容”上存在明确冲突，且若无远程 setup 护栏会显著放大风险。请按上述修改补齐规格与任务后再进入实现/合并闸。