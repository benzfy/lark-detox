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

- **关闭不用的 skill**：只把不在白名单里的 `lark-*` 目录移到 `~/.agents/skills-disabled/`，不碰其他任何非飞书 skill。同时对 Antigravity、Claude Code、Codex 等软链到 `~/.agents/skills/` 的所有 Agent 自动生效。
- **给 `lark-doc` 去毒**：先把官方原版备份到 `~/.config/lark-detox/backups/lark-doc.SKILL.md.orig`，再替换成精简版——跳过 8 步公文流程、默认直接 `docs +create --doc-format markdown` 写大白话，完整保留读文档、编辑、插图、画板等全部能力。
- **压缩保留 skill 的简介**：把白名单里 `lark-*` 的冗长 `description` 压成一句话（原版同样自动备份），飞书提示词噪音可减少 **90%+**。
- **防覆盖兜底规则**：在 `~/.gemini/GEMINI.md` 写入带 `<!-- lark-detox:start/end -->` 边界标记的两行规则；执行 `lark-detox restore` 时会自动干净清理，不破坏原有内容。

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
