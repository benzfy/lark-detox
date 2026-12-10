# lark-detox

一个给官方 `lark-cli` AI Skills 瘦身、去毒的本地小工具（零第三方依赖，Python 3.10+）。

## 解决什么问题

装完 `lark-cli` 后，默认会往 `~/.agents/skills/` 里塞 **29 个 `lark-*` skills**，带来两个烦人的问题：

1. **每轮对话白吃大量上下文**：虽然 skill 正文是按需加载的，但 29 个 skill 的名称和冗长中文简介（合计 5,600+ 字）每次对话都会塞进系统提示词，其中还包括考勤、审批、OKR、妙搭，以及 4 个纯转发旧名称的空壳（`lark-minutes` / `lark-note` / `lark-vc` / `lark-vc-agent`）。
2. **`lark-doc` 强制公文流导致写作劣化**：官方 `lark-doc` 强制要求走 8 步创作工作流 + 30 个 `genres/` 职场模板 + `init-draft` / `parse` 草稿校验，不仅多出 4～5 轮工具调用，还会把正常的整理文档写得充满公文腔、硬凑高亮块和风险表。
3. **`lark-cli update` 会覆盖本地修改**：官方升级会同时覆盖所有 `lark-*` skills。

## 核心能力

- **一键开关飞书 skills**：将不在白名单里的 `lark-*` 移到 `~/.agents/skills-disabled/`（不硬删、随时可还原，且同时对 Antigravity / Claude Code / Codex 等软链到 `~/.agents/skills/` 的所有 Agent 生效）。
- **给 `lark-doc` 去毒**：自动备份原版 `SKILL.md`，替换为精简版——跳过 8 步公文工作流，默认直接 `docs +create --doc-format markdown`，要求平时按正常大白话写作，同时完整保留读取、更新、插图、画板等全部工具能力。
- **精简保留 skill 的超长简介**：把保留的几个 `lark-*` 的简介压成 1 句话，总体削减 **90%+** 的飞书提示词噪音。
- **对抗升级覆盖**：提供 `lark-detox update`（先跑 `lark-cli update`，再自动重新去毒），同时在 `~/.gemini/GEMINI.md` 写入受控兜底规则块（`restore` 时自动清理）。

## 安装

```bash
git clone git@github.com:benzfy/lark-detox.git
cd lark-detox
pip install -e .
# 或者直接把仓库内的启动脚本软链到 ~/.local/bin/lark-detox
```

## 常用命令

```bash
# 查看当前所有 lark-* skill 的启用/停用状态、lark-doc 去毒状态与省下的字符数
lark-detox status

# 预览将要执行的变更（不改任何文件）
lark-detox apply --dry-run

# 一键瘦身 + 去毒（默认保留 8 个高频 skill）
lark-detox apply

# 随时单独开启或关闭某个 skill（支持省略 lark- 前缀）
lark-detox enable wiki calendar
lark-detox disable sheets

# 以后升级 lark-cli 时用这一条命令，升级完自动重新去毒
lark-detox update

# 一键 100% 还原所有被关闭的 skill、原版 SKILL.md 和 GEMINI.md
lark-detox restore

# 查看或重置配置文件（~/.config/lark-detox/config.json）
lark-detox config
```

## 默认白名单（可在 `~/.config/lark-detox/config.json` 自定义）

- `lark-doc`（去毒精简版）
- `lark-meeting`（统一覆盖会议 / 妙记 / 智能纪要）
- `lark-im`
- `lark-contact`
- `lark-drive`
- `lark-base`
- `lark-sheets`
- `lark-shared`
