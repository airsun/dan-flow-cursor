# CLI 环境配置指南

Codex CLI 和 Gemini CLI 的安装、认证和验证。

---

## 1. 前置条件

| 依赖 | 最低版本 | 检查命令 |
|------|---------|---------|
| Node.js | >= 20 | `node --version` |
| npm | >= 9 | `npm --version` |

---

## 2. 安装

```bash
npm install -g @openai/codex
npm install -g @google/gemini-cli
```

验证：

```bash
codex --version
gemini --version
```

---

## 3. 认证

### Codex CLI

**方式 A — 账号登录（推荐）：**

```bash
codex login
```

**方式 B — API Key：**

```bash
export OPENAI_API_KEY="sk-..."
echo 'export OPENAI_API_KEY="sk-..."' >> ~/.zshrc
```

**方式 C — 自定义端点（代理/中转）：**

编辑 `~/.codex/config.toml`：

```toml
model_provider = "custom"
model = "gpt-5.3-codex"

[model_providers.custom]
name = "custom"
wire_api = "responses"
requires_openai_auth = true
base_url = "http://127.0.0.1:15721/v1"
```

### Gemini CLI

**方式 A — Google 账号登录（推荐）：**

```bash
gemini
# 首次运行会打开浏览器完成 OAuth
```

**方式 B — API Key：**

```bash
export GEMINI_API_KEY="..."
echo 'export GEMINI_API_KEY="..."' >> ~/.zshrc
```

---

## 4. 冒烟测试

```bash
# Codex 基础调用
codex exec --full-auto "echo hello from codex"

# Codex 管道输入
echo "Explain in one sentence: hello world" | codex exec --full-auto -

# Gemini 基础调用
gemini -p "Say hello in one sentence" -y

# Gemini 指定模型
gemini -p "What is 2+2?" -y -m gemini-3-pro
```

---

## 5. 在 dan-ultra-workflow 中的调用方式

所有 CLI 调用必须使用非交互模式：

```bash
# Codex — 后端任务执行
codex exec -m gpt-5 --full-auto --sandbox workspace-write "<prompt>"

# Codex — 代码评审（只读）
codex exec -m gpt-5 --full-auto --sandbox workspace-read "<prompt>"

# Gemini — 非交互
gemini -p "<prompt>" -y -m gemini-3-pro
```

要点：
- `-m` 显式指定模型，避免默认模型变更
- `--sandbox workspace-write` / `workspace-read` 控制写入权限
- Gemini 必须加 `-y` 自动审批

---

## 6. 常见问题

| 现象 | 解决 |
|------|------|
| `codex: command not found` | `npm i -g @openai/codex`，确认 `npm bin -g` 在 PATH 中 |
| `gemini: command not found` | `npm i -g @google/gemini-cli`，确认 PATH |
| Codex 报 401/403 | `codex login` 重新认证 |
| Gemini 报认证错误 | 运行 `gemini` 重新登录 |
| Codex 挂起无响应 | 加 `timeout 120` 前缀限时 |
| Gemini `-p` 仍弹交互 | 命令末尾加 `-y` |
