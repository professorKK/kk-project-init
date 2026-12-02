# kk-project-init

一键把刚克隆的项目初始化成个人工作区。Claude Code Skill，只通过 `/kk-project-init` 手动调用，不自动触发。

## 功能

首次配置项目时运行。已有工作区也可以运行来补齐本地项目记忆。会按项目情况执行这些步骤：

- 确认根目录有 `CLAUDE.md` 或 `AGENTS.md`。两者都没有时，提醒用户先运行 `/init`
- 按序号询问英文名、是否使用 AI 记忆功能，并确认执行计划。名称默认使用系统用户名，也可以直接输入自定义名字。启用记忆功能时准备本地 `memory.md`，新建时附带 `COMMANDS.md` 命令速查模板
- 将 `CLAUDE.md` 重命名为 `AGENTS.md`，并按配置翻译英文内容。已有 `AGENTS.md` 时，先合并并保留两份文档中的项目说明和规则，再移除旧文件
- 在 `AGENTS.md` 中维护项目规则。已有规则时沿用，缺少时默认加入「项目强制规则」
- 按 `.claude/project-init.json` 创建项目所需目录（默认不创建）
- 验证改动，并按项目约定提交（不 push），提交标题使用 `YYMMDD：变化内容`

## 安装

```bash
git clone <repo-url> ~/.claude/skills/kk-project-init
```

目录名保持 `kk-project-init`。仓库根目录是 Claude Code 版本，保留 `disable-model-invocation: true`，因此只适用于 Claude Code；跨端分发的便携版本见下节。

## 使用

1. 如果项目根目录没有 `CLAUDE.md` 和 `AGENTS.md`，运行 `/init` 生成 `CLAUDE.md`
2. 输入 `/kk-project-init`

## 合规与分发

Claude Code 扩展字段（例如 `disable-model-invocation`）不属于通用 Agent Skills 规范。Claude.ai、Skills API 和 `.skill` 打包只允许 `name`、`description`、`license`、`compatibility`、`metadata`、`allowed-tools` 六个 frontmatter 字段，直接打包仓库根目录会失败。

需要跨端分发时，生成可移植版本：

```bash
python3 scripts/build_portable.py
python3 /path/to/skill-creator/scripts/quick_validate.py dist/kk-project-init
```

`dist/kk-project-init/` 会：

- 去掉 `disable-model-invocation` 等 Claude Code 专属字段；
- 把 `${CLAUDE_SKILL_DIR}` 改写为相对脚本路径；
- 把 `/init` 等 Claude Code 专属说法改成通用说法；
- 加上“未被显式请求时停止”的正文提示。

不要直接打包仓库根目录。

## 项目记忆

启用个人目录后，记忆规则写在项目根目录的 `AGENTS.md`，记忆保存在 `<name>/memory.md`。如果已初始化过项目，再运行 `/kk-project-init`，输入原目录名并选择「使用现有记忆载体」即可补齐。改名时原有记忆会随目录移动，同时更新文档和 `.gitignore` 中的路径。

记忆用于保存后续会用到的项目背景、设计决定、硬件选型、长期偏好和项目进展。每条写日期和来源，区分已确认状态与待验证事项。同一主题发生变化时更新原条目，最新条目置顶。你可以要求记录、查看来源、纠正或删除条目。具体格式见 [记忆能力规则](references/rules.md#记忆能力) 和 [空白记忆模板](references/MEMORY.template.md)。

根目录 `.gitignore` 使用 `/<name>/memory.md` 精确排除记忆文件。该文件默认随本地工作区使用，能访问工作区的人或工具可能读取它。换到其他聊天或工作区时，需要能访问这份文件才能使用其中的记忆。

## 配置（可选）

项目根目录的 `.claude/project-init.json`：

```json
{
  "personal_dir": "your-name",
  "rules_source": "AGENTS.md",
  "data_dirs": [],
  "commit_script": "./git-update.sh",
  "translate_claude_md": true
}
```

## License

MIT，见 [LICENSE](LICENSE)。
