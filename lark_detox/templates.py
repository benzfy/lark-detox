"""Templates for detoxed lark-doc SKILL.md, slim skill descriptions, and GEMINI.md guardrails."""

from __future__ import annotations

MANAGED_MARKER = "<!-- lark-detox:managed -->"
GEMINI_START_MARKER = "<!-- lark-detox:start -->"
GEMINI_END_MARKER = "<!-- lark-detox:end -->"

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

SLIM_DESCRIPTIONS: dict[str, str] = {
    "lark-doc": "飞书云文档（Docx/Wiki）读取、创建与编辑；默认用 Markdown 直接写人话，不走复杂公文模板流程。",
    "lark-meeting": "飞书会议、妙记与智能纪要：查会议记录、拉取妙记逐字稿/纪要/总结、下载音视频及会中互动。",
    "lark-im": "飞书即时通讯：收发私聊/群消息、搜索聊天记录、管理群成员、上传下载消息图片和文件。",
    "lark-contact": "飞书通讯录：按姓名/邮箱查 open_id，按 open_id 反查同事信息或搜索机器人。",
    "lark-drive": "飞书云空间：搜索云盘文件、管理文件夹/权限/评论、上传下载及导入本地文档。",
    "lark-base": "飞书多维表格（Base/Bitable）：建表、字段、记录读写、视图与权限操作。",
    "lark-sheets": "飞书电子表格：创建表格、管理工作表与行列、批量读写单元格及图表操作。",
    "lark-shared": "lark-cli 认证与权限底座：处理 auth login/status、user/bot 身份切换与缺 scope 修复。",
    "lark-calendar": "飞书日历：查看/搜索日程、创建或修改会议日程、查忙闲与订会议室。",
    "lark-task": "飞书任务：创建待办、查看和更新任务状态、拆分子任务与管理清单。",
    "lark-wiki": "飞书知识库：查询知识空间、管理节点层级与空间成员。",
    "lark-slides": "飞书幻灯片：创建、读取和编辑演示文稿页面。",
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
  cliHelp: "lark-cli docs --help"
---
{MANAGED_MARKER}

# lark-doc（精简去毒版）

只把本 Skill 当作 `lark-cli docs` 命令参考来用。**禁止套用官方 8 步创作工作流（`lark-doc-create-workflow.md`）、`references/genres/` 公文模板，也不要跑 `init-draft` / `parse` 草稿校验。**

## 身份与写作原则

1. **身份**：文档操作显式使用 `--as user`。
2. **默认说人话**：除非用户明确要求写正式公文、立项提案或汇报材料，否则直接按平时对话的口吻把关键信息、过程和动态讲清楚。**不要写公文腔**（少用“赋能/抓手/闭环/同步/复盘/预案/强化心理落差/利益相关方矩阵”等官话），不要为了好看硬凑首屏高亮块、风险预警或行动表。
3. **默认用 Markdown 直接写**：新建和普通更新优先用 `--doc-format markdown` + stdin（`--content -`），直接、省步骤；只有用户明确要求画板、多列网格、高亮块、复杂合并单元格或 `@人` 组件时，才按需切 `--doc-format xml` 并查看 [`lark-doc-xml.md`](references/lark-doc-xml.md)。

## 常用命令速查

### 1. 创建文档（默认路径）

```bash
lark-cli docs +create --as user --title "文档标题" --doc-format markdown --content - <<'EOF'
正文内容（普通 Markdown）
EOF
```

参数细节（如 `--parent-token`、返回值字段）见 [`+create`](references/lark-doc-create.md)；Markdown 转义注意见 [`lark-doc-md.md`](references/lark-doc-md.md)。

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

# 整块替换 / 覆写（按需选择 --doc-format markdown 或 xml）
lark-cli docs +update --as user --doc "<token>" --command overwrite --doc-format markdown --content - <<'EOF'
新的全文内容
EOF
```

局部 `block_replace` / `block_insert_after` / `block_delete` 见 [`+update`](references/lark-doc-update.md)。每次写完后可用 `docs +fetch --scope outline` 快速回查。

### 4. 按需查阅的其他参考

- 历史版本与回滚：[`+history`](references/lark-doc-history.md)
- 插入/预览/下载图片与附件：[`+media-insert`](references/lark-doc-media-insert.md) / [`+media-preview`](references/lark-doc-media-preview.md) / [`+media-download`](references/lark-doc-media-download.md)
- 文档封面：[`+resource-cover`](references/lark-doc-resource-cover.md)
- 画板 / XML 扩展标签：[`lark-doc-xml.md`](references/lark-doc-xml.md) / [`lark-doc-whiteboard.md`](references/lark-doc-whiteboard.md)
- 认证或权限报错时再读 [`lark-shared`](../lark-shared/SKILL.md)，不要预先检查。
- Drive 搜索、复制、权限管理、独立评论走 [`lark-drive`](../lark-drive/SKILL.md)。
"""

GEMINI_RULE_BLOCK = f"""{GEMINI_START_MARKER}
## 飞书文档（lark-doc）写作与调用偏好（由 lark-detox 维护）

- 使用 `lark-doc` 写飞书文档时，**只把它当 CLI 工具参考用**，跳过 `lark-doc-create-workflow.md`、`references/genres/*` 模板和 `init-draft` / `parse` 多步草稿流程，默认直接用 `lark-cli docs +create --as user --doc-format markdown --content -`（或精简 XML）写入。
- 写文档默认保持**平时聊天的自然大白话风格**，把关键信息、沟通过程和最新动态直接讲清楚；除非用户明确要求正式公文/立项提案，否则不要写公文腔，也不要自行硬凑首屏高亮块、风险预警或大而全的表格矩阵。
{GEMINI_END_MARKER}
"""
