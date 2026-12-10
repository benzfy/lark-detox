# lark-detox

一个给官方 [`lark-cli`](https://github.com/larksuite/cli) AI Skills 瘦身、去毒的轻量 CLI 工具（零第三方依赖，Python 3.10+）。

## 为什么做这个工具

装完官方 `lark-cli` 后，默认会往 `~/.agents/skills/` 里装 **29 个 `lark-*` skills**，用起来有三个很烦的点：

1. **每轮对话白吃上下文**：虽然 skill 正文是按需读的，但 29 个 skill 的名称和冗长简介（合计 **5,500+ 字**）每轮都会注入系统提示词，其中包括考勤、审批、OKR、妙搭以及 4 个纯转发旧名的空壳（`lark-minutes` / `lark-note` / `lark-vc` / `lark-vc-agent`）。
2. **`lark-doc` 强塞公文流导致写作变味**：官方 `lark-doc` 强制要求走 8 步创作工作流 + 30 个 `genres/` 职场模板 + `init-draft` / `parse` 草稿校验，不仅白白多出 4～5 轮工具调用，还会把正常的整理文档写得充满公文腔、硬凑高亮块和风险表。
3. **`lark-cli update` 会覆盖本地修改**：官方升级会同时把所有 `lark-*` skills 覆盖回原版。

## 快速开始（一行命令）

### 方式 1：用 `uv`（推荐，不用 clone）

```bash
# 安装到全局，直接用 lark-detox 命令
uv tool install git+https://github.com/benzfy/lark-detox.git

# 或者不安装，直接试用查看当前噪音情况
uvx --from git+https://github.com/benzfy/lark-detox.git lark-detox status
```

### 方式 2：用 `pipx` 或 `pip`

```bash
# pipx
pipx install git+https://github.com/benzfy/lark-detox.git

# 或 pip
pip install git+https://github.com/benzfy/lark-detox.git
```

### 方式 3：本地克隆

```bash
git clone https://github.com/benzfy/lark-detox.git
cd lark-detox
pip install -e .
```

## 怎么用

```bash
# 1. 先看看现在装了哪些 lark-* skill，以及省下多少字符
lark-detox status

# 2. 预览要改什么（不修改任何文件）
lark-detox apply --dry-run

# 3. 一键瘦身 + 给 lark-doc 去毒（默认保留 8 个高频 skill）
lark-detox apply

# 4. 随时单开或单关任意 skill（支持省略 lark- 前缀）
lark-detox enable wiki calendar
lark-detox disable sheets

# 5. 以后升级 lark-cli 时用这一条，升完自动重新去毒
lark-detox update

# 6. 后悔药：一键 100% 还原所有官方原版文件与配置
lark-detox restore
```

## 它具体动了哪些文件（全部可逆，绝不硬删）

- **关闭不用的 skill**：只把不在白名单里的 `lark-*` 目录移到 `~/.agents/skills-disabled/`，不碰其他任何非飞书 skill，也不会误伤 `lark-cli --skills-layout suite` 的 `lark-suite` 合包。同时对 Antigravity、Claude Code、Codex、OpenClaw 等软链到 `~/.agents/skills/` 的 Agent 自动生效（保留原软链以便随时 `enable` / `restore` 无损恢复）。
- **给 `lark-doc` 彻底去毒**：同时备份并替换 `lark-doc/SKILL.md` 和 `lark-doc/references/lark-doc-create-workflow.md`——跳过多步创作工作流、`Presentation Decision`、`init-draft` / `parse` 草稿校验，并明确禁止按 `--help` 的 `Related skills` 提示调用 `lark-cli skills read lark-doc*` 绕回 CLI 内嵌原版；默认用 `docs +create` / `+update` 配合 `--doc-format markdown --content -` 写大白话，完整保留读文档、编辑、插图、画板与思维笔记参考。
- **压缩保留 skill 的简介**：把白名单里 `lark-*` 的冗长 `description` 压成一句话（保留 `/docx/`、`/wiki/`、`/sheets/`、`/base/`、`/app/` 含 `doubao.com` 的路径路由与 `/page/` 妙搭区分，原版同样自动备份），飞书提示词噪音可减少 **90%+**。
- **多 Agent 兜底规则**：自动为本机已存在目录的 `~/.gemini/GEMINI.md`、`~/.claude/CLAUDE.md`、`~/.codex/AGENTS.md`（以及环境变量 `GEMINI_HOME`、`CLAUDE_CONFIG_DIR`、`CODEX_HOME` 对应的路径）写入带 `<!-- lark-detox:start/end -->` 边界标记的 3 行规则（不重复写入 `config/GEMINI.md`，从旧版升级时会自动清理；也可在 `config.json` 用 `rule_files` 自定义）；执行 `lark-detox restore` 时自动干净清理（若文件原本仅含该规则块则直接删除，不留空文件）。

## 默认保留的 8 个 skill

配置文件位于 `~/.config/lark-detox/config.json`（运行 `lark-detox config` 查看），默认保留：

- `lark-doc`（去毒精简版）
- `lark-meeting`（统一负责会议 / 妙记 / 智能纪要）
- `lark-im`
- `lark-contact`
- `lark-drive`
- `lark-base`
- `lark-sheets`
- `lark-shared`

## License

MIT
