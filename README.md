# kk-project-init

一键把刚克隆的项目初始化成个人工作区。Claude Code Skill，只通过 `/kk-project-init` 手动调用，不自动触发。

## 功能

每个项目运行一次。会按实际情况执行以下步骤，不适用就跳过并说明：

- 确认根目录 `CLAUDE.md` 已由 `/init` 生成，没有就停止并提醒
- 询问你的英文名，新建或重命名个人目录，附带 `COMMANDS.md` 命令速查模板
- 把英文 `CLAUDE.md` 翻译成简体中文（可配置关闭）
- 合并 `AGENTS.md` 中的「项目强制规则」章节
- 按 `.claude/project-init.json` 创建项目所需目录（默认不创建）
- 验证改动，并按项目约定提交（不 push），提交标题使用 `YYMMDD：变化内容`

## 安装

```bash
git clone <repo-url> ~/.claude/skills/kk-project-init
```

目录名保持 `kk-project-init`。

## 使用

1. 在项目根目录运行 `/init`，生成 `CLAUDE.md`
2. 输入 `/kk-project-init`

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

MIT
