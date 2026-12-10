"""Templates for detoxed lark-doc files, slim skill descriptions, and agent rule guardrails."""

from __future__ import annotations

MANAGED_MARKER = "<!-- lark-detox:managed -->"
GEMINI_START_MARKER = "<!-- lark-detox:start -->"
GEMINI_END_MARKER = "<!-- lark-detox:end -->"
RULE_START_MARKER = GEMINI_START_MARKER
RULE_END_MARKER = GEMINI_END_MARKER

LARK_DOC_WORKFLOW_RELPATH = "lark-doc/references/lark-doc-create-workflow.md"
SUITE_SKILL_NAME = "lark-suite"

DEFAULT_KEEP_SKILLS: list[str] = [
    "lark-doc",
    "lark-meeting",
    "lark-im",
    "lark-contact",
    "lark-drive",
    "lark-base",
    "lark-sheets",
    "lark-shared",
]

DEFAULT_RULE_FILES: list[str] = [
    "~/.gemini/GEMINI.md",
    "~/.claude/CLAUDE.md",
    "~/.codex/AGENTS.md",
]

LEGACY_RULE_FILES: list[str] = [
    "~/.gemini/config/GEMINI.md",
]

DEFAULT_AGENT_SKILL_DIRS: list[str] = [
    "~/.gemini/config/skills",
    "~/.claude/skills",
    "~/.codex/skills",
    "~/.openclaw/skills",
]

SLIM_DESCRIPTIONS: dict[str, str] = {
    "lark-doc": "飞书云文档（Docx/Wiki）读取、创建、编辑、插图与思维笔记；按 /docx/、/wiki/ 路径路由（不限域名，含 doubao.com；不含妙搭 /page/）。默认用 Markdown 写人话，不走公文创作流程。",
    "lark-meeting": "飞书会议、妙记与智能纪要：查会议记录、拉取妙记逐字稿/纪要/总结、下载音视频及会中互动。",
    "lark-im": "飞书即时通讯：收发私聊/群消息、搜索聊天记录、管理群成员、上传下载消息图片/文件及交互卡片。",
    "lark-contact": "飞书通讯录：按姓名/邮箱查 open_id，按 open_id 反查同事信息或搜索机器人。",
    "lark-drive": "飞书云空间：搜索文件、识别链接真实类型/token（drive +inspect）、管理文件夹/权限/评论及上传下载导入（含 doubao.com 路径）。",
    "lark-base": "飞书多维表格（Base/Bitable 及 BaseApp/AppMode，按 /base/、/app/ 路由，不走 lark-apps）：建表、字段、记录读写、视图与权限。",
    "lark-sheets": "飞书电子表格：创建表格、管理工作表与行列、批量读写单元格及图表操作（按 /sheets/ 路由，含 doubao.com）。",
    "lark-shared": "lark-cli 认证与权限底座：处理 auth login/status、user/bot 身份切换与缺 scope 修复。",
    "lark-calendar": "飞书日历：查看/搜索日程、创建或修改会议日程、查忙闲与订会议室。",
    "lark-task": "飞书任务：创建待办、查看和更新任务状态、拆分子任务与管理清单。",
    "lark-wiki": "飞书知识库：查询知识空间、管理节点层级与空间成员（按 /wiki/ 路由，含 doubao.com）。",
    "lark-slides": "飞书幻灯片：创建、读取和编辑演示文稿页面（按 /slides/ 路由，含 doubao.com）。",
    "lark-whiteboard": "飞书画板：查看、导出和编辑飞书文档内嵌画板。",
}

DETOXED_LARK_DOC_SKILL = f"""---
name: lark-doc
version: 1.0.0-detox
description: "{SLIM_DESCRIPTIONS['lark-doc']}"
metadata:
  requires:
    bins: ["lark-cli"]
    skills: ["lark-shared"]
  cliHelp: "lark-cli docs --help;lark-cli mindnotes --help"
---
{MANAGED_MARKER}

# lark-doc（精简去毒版）

只把本 Skill 当作 `lark-cli docs` 命令参考来用。**禁止套用官方多步创作工作流（`lark-doc-create-workflow.md`、`Presentation Decision`、`references/genres/` 模板），不要跑 `docs +script` 的 `init-draft` / `parse` 草稿校验，也不要按 `--help` 的 `Related skills` 提示去执行 `lark-cli skills read lark-doc` 或 `lark-cli skills read lark-doc/references/lark-doc-create-workflow.md`。**

## 身份与写作原则

1. **身份**：默认显式指定 `--as user`；若用户或已有项目/全局规则指定机器人身份，则使用 `--as bot`。
2. **默认说人话**：除非用户明确要求写正式公文、立项提案或汇报材料，否则直接按平时对话的口吻把关键信息、过程和结论讲清楚。**不要写公文腔**（少用“赋能/抓手/闭环/同步/复盘/预案/强化心理落差/利益相关方矩阵”等官话），不要为了好看硬凑首屏高亮块、风险预警或行动表。
3. **默认用 Markdown 直接写**：新建、覆写或追加普通内容优先用 `--doc-format markdown` + stdin（`--content -`），直接、省步骤；只有用户明确要求画板、多列网格、高亮块、复杂合并单元格或 `@人` 组件时，才按需切 `--doc-format xml` 并查看 [`lark-doc-xml.md`](references/lark-doc-xml.md)。

## 常用命令速查

### 1. 创建文档（默认路径）

```bash
lark-cli docs +create --as user --title "文档标题" --doc-format markdown --content - <<'EOF'
正文内容（普通 Markdown）
EOF
```

参数细节（如 `--parent-token`、`--parent-position`、返回值与 `warnings`）见 [`+create`](references/lark-doc-create.md)（仅作参数参考，忽略其中“语义创作默认使用 XML”的要求）；Markdown 转义注意见 [`lark-doc-md.md`](references/lark-doc-md.md)。

### 2. 读取文档

```bash
# 读取全文（Markdown）
lark-cli docs +fetch --as user --doc "<URL或token>" --doc-format markdown

# 只看目录 / 按关键词定位
lark-cli docs +fetch --as user --doc "<URL或token>" --scope outline --max-depth 3
lark-cli docs +fetch --as user --doc "<URL或token>" --scope keyword --keyword "关键词" --detail with-ids
```

局部切片与内嵌资源分流见 [`+fetch`](references/lark-doc-fetch.md)。

### 3. 更新文档

```bash
# 行内替换
lark-cli docs +update --as user --doc "<token>" --command str_replace --pattern "旧文本" --content "新文本"

# 文末追加或整篇覆写（CLI 默认 xml，写 Markdown 必须显式传 --doc-format markdown）
lark-cli docs +update --as user --doc "<token>" --command append --doc-format markdown --content - <<'EOF'
追加内容
EOF

lark-cli docs +update --as user --doc "<token>" --command overwrite --doc-format markdown --content - <<'EOF'
新的全文内容
EOF
```

局部 `block_replace` / `block_insert_after` / `block_delete` 见 [`+update`](references/lark-doc-update.md)。每次写完后可用 `docs +fetch --scope outline` 快速回查。

### 4. 按需查阅的其他参考

- 历史版本与回滚：[`+history`](references/lark-doc-history.md)
- 插入/预览/下载图片与附件：[`+media-insert`](references/lark-doc-media-insert.md) / [`+media-preview`](references/lark-doc-media-preview.md) / [`+media-download`](references/lark-doc-media-download.md)
- 文档封面：[`+resource-cover`](references/lark-doc-resource-cover.md)
- 画板 / XML 与扩展标签：[`lark-doc-xml.md`](references/lark-doc-xml.md) / [`lark-doc-xml-extended-blocks.md`](references/lark-doc-xml-extended-blocks.md) / [`lark-doc-whiteboard.md`](references/lark-doc-whiteboard.md)（注：`lark-whiteboard` 默认停用；编辑已有画板或复杂图表时可看 `lark-cli whiteboard --help` 或运行 `lark-detox enable whiteboard`）
- 思维笔记：[`lark-doc-mindnote.md`](references/lark-doc-mindnote.md)
- 认证或权限报错时再读 [`lark-shared`](../lark-shared/SKILL.md)，不要预先检查。
- 复制文档用 `lark-cli drive files copy`（不要 `docs +fetch` 后重建正文）；Drive 搜索、权限管理、独立评论及 `/wiki/` 真实类型识别（`drive +inspect`）走 [`lark-drive`](../lark-drive/SKILL.md)。
"""

DETOXED_LARK_DOC_WORKFLOW_STUB = f"""{MANAGED_MARKER}
# lark-doc 创建工作流（已由 lark-detox 停用）

本文件原版为官方多步创作工作流（要求 `Presentation Decision`、`docs +script init-draft/parse` 及默认 XML），已由 `lark-detox` 备份至 `~/.config/lark-detox/backups/` 并替换为当前提示。

- 请直接按 [`SKILL.md`](../SKILL.md) 执行，默认使用 `lark-cli docs +create --doc-format markdown --content -` 写自然大白话。
- **不要**执行 `lark-cli skills read lark-doc/references/lark-doc-create-workflow.md` 绕回 CLI 内嵌版本。
- 仅当用户明确要求正式汇报或复杂富文本排版时，再按需切 `--doc-format xml` 并查阅 [`lark-doc-xml.md`](lark-doc-xml.md)。
"""

RULE_BLOCK = f"""{RULE_START_MARKER}
## 飞书文档（lark-doc）写作与调用偏好（由 lark-detox 维护）

- 写飞书文档时，只把 `lark-doc` 当 CLI 工具参考用：**跳过** `lark-doc-create-workflow.md`、`references/genres/*`、`Presentation Decision` 和 `docs +script` 的 `init-draft` / `parse` 流程，也**不要**按 `--help` 的 `Related skills` 提示去执行 `lark-cli skills read lark-doc` 或 `lark-cli skills read lark-doc/references/lark-doc-create-workflow.md`。
- 新建、追加或覆写普通内容，默认直接用 `lark-cli docs +create` / `+update` 配合 `--doc-format markdown --content -` 写入（身份默认 `--as user`，若用户或已有全局规则指定 bot 则沿用 `--as bot`）。
- 写文档默认保持自然、直接的大白话，把关键信息、过程和结论讲清楚；除非用户明确要求正式公文/立项提案，否则不要写公文腔，也不要自行硬凑首屏高亮块、风险预警或大而全的表格矩阵。
{RULE_END_MARKER}
"""

GEMINI_RULE_BLOCK = RULE_BLOCK
