---
name: kk-project-init
description: 项目初始化工作流，仅限显式调用 /kk-project-init
disable-model-invocation: true
---

# 项目初始化（通用）

## 调用方式

仅通过用户显式输入 `/kk-project-init` 启动。用户用自然语言说“初始化项目”“配置我的名字”“把 CLAUDE.md 翻译成中文”“setup project”等，都不算调用，不执行本流程。

## 这个 skill 做什么

把一份刚克隆/安装的项目仓库配置成“某个用户自己的”工作区。每一步都按项目实际情况执行：能做的做，不存在或不适用就跳过，并在最终报告中说明。

1. 确认根目录 `CLAUDE.md` 已由 Claude Code 的 `/init` 生成（没有就停下来提醒用户）。
2. 读取项目根的可选配置 `.claude/project-init.json`；没有就按仓库实际情况推断。
3. **询问用户的英文名称（必须步骤）；用户不输入、直接回车或输入为空时，回退到当前系统用户名。**
4. 按用户选择新建或重命名个人目录；新建时创建 `<name>/` 和 `<name>/COMMANDS.md`（含命令记录规则），重命名时更新文档中的路径引用。
5. 把英文 `CLAUDE.md` 翻译成简体中文（可配置关闭）。
6. 合并项目规则：优先使用目标仓库的 `AGENTS.md`；没有时询问是否追加通用规则模板。
7. 按配置创建项目所需目录（默认不创建）。
8. 验证改动。
9. 按项目约定提交（有提交脚本就用，否则用标准 git；不 push）。

## 前置条件

- 当前目录位于一个项目内。用 `git rev-parse --show-toplevel` 定位根目录；不是 git 仓库时以当前目录或用户明确指定的目录为根。
- 根目录存在 `CLAUDE.md`。**不存在时停止本 skill**，并告知用户：

> 请先在 Claude Code 中运行 `/init` 生成 `CLAUDE.md`，完成后再回来运行本 skill。不要用本 skill 代替 `/init`。

不要自己编造或生成 `CLAUDE.md` 来绕过 `/init`；`/init` 会扫描整个代码库，生成的内容是后续翻译和规则合并的基础。

- 项目配置（可选）：根目录 `.claude/project-init.json`。所有字段都可省略：

```json
{
  "personal_dir": "kk",
  "rules_source": "AGENTS.md",
  "data_dirs": ["data/collecting", "data/model_ckpts"],
  "commit_script": "./git-update.sh",
  "translate_claude_md": true
}
```

- `personal_dir`：个人工作目录名；不填则自动检测（见第 1 步）。
- `rules_source`：合并进 `CLAUDE.md` 的规则来源；不填时用根目录 `AGENTS.md`（存在时）。
- `data_dirs`：需要创建的目录列表；不填则不创建任何目录。
- `commit_script`：项目约定的提交脚本；不填时自动检测根目录的 `./git-update.sh`。
- `translate_claude_md`：是否默认翻译 `CLAUDE.md`；默认 `true`。

## 工作流程

### 1. 定位仓库、个人目录和配置

先看项目根目录（`ROOT`），并可用脚本一次性输出检测结果：

```bash
ROOT=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
cd "$ROOT"
test -f CLAUDE.md || echo "MISSING CLAUDE.md"
test -f .claude/project-init.json && cat .claude/project-init.json
python3 <skill-dir>/scripts/rename_personal_dir.py --detect
ls -d */COMMANDS.md 2>/dev/null
```

个人目录按以下顺序确定：

1. 配置里的 `personal_dir`；
2. 根目录下已存在的 `kk/`（历史兼容）；
3. 根目录下唯一一个包含 `COMMANDS.md` 的一级目录；
4. 都没有时记录“没有个人目录”，在第 2 步询问名称后，按第 3 步询问新建还是跳过。

有多个候选目录时停下来询问用户，不要猜测。如果 `CLAUDE.md` 不存在，按“前置条件”停止。

### 2. 询问用户名称（必须）

**无论是否检测到个人目录，都必须先询问用户的英文名称。** 只有用户不回答、直接回车或输入为空时，才回退到当前系统用户名；不要主动使用其他默认名。

> 你的名称是什么？最好用英文（例如 `alice`）；不输入则使用当前系统用户名。

名称用于：新建或重命名个人目录、写入 `.claude/project-init.json`、提交说明和最终报告。如果用户选择跳过个人目录相关步骤，仍然记录名称，用于提交说明或后续配置；不要擅自创建目录。

系统用户名取 `id -un` / `whoami`。如果它包含规则外字符，做最小净化：非 `A-Za-z0-9_-` 替换为 `-`，去掉开头 `-`；净化后为空则请用户重新输入。

校验规则：

- 只允许 ASCII 字母、数字、`-`、`_`；不能包含 `/`、`\`、空格、`.`。
- 不能以 `-` 开头。
- 目标目录不能已存在；新建时若已存在，不要覆盖，询问用户改用重命名或换一个名字。
- 中文名先建议改英文；用户坚持时确认文件系统支持并提醒跨平台/命令行不便，得到明确同意后再用。
- 输入就是当前个人目录名时，说明无需重命名，跳过重命名步骤。

### 3. 展示计划并确认

改动前用简短列表说明将要做的事，并等待用户确认。如果没有个人目录，先问用户新建还是跳过。只列出实际会执行的步骤，例如：

1. 新建 `<name>/` 和 `<name>/COMMANDS.md`（含命令记录规则）；或把 `kk/` 重命名为 `<name>/`（按实际分支）。
2. 更新 `AGENTS.md`、`CLAUDE.md`、`README.md` 和 `docs/**/*.md` 中的旧路径引用（仅重命名分支）。
3. 把 `CLAUDE.md` 翻译成简体中文。
4. 合并项目规则（来源：`AGENTS.md`）。
5. 创建 `.claude/project-init.json` 中列出的目录（如果有）。
6. 按项目约定提交。

用户已明确说“直接做、不用确认”时可以跳过等待。

### 4. 新建或重命名个人目录

**新建分支**（项目没有个人目录，用户选择新建）：

```bash
python3 <skill-dir>/scripts/rename_personal_dir.py --create --name <name> --dry-run
python3 <skill-dir>/scripts/rename_personal_dir.py --create --name <name>
```

用户没有提供名称时，可以省略 `--name`，脚本会自动使用当前系统用户名：

```bash
python3 <skill-dir>/scripts/rename_personal_dir.py --create --dry-run
python3 <skill-dir>/scripts/rename_personal_dir.py --create
```

脚本会创建 `<name>/`，并把 `<skill-dir>/references/COMMANDS.template.md` 复制为 `<name>/COMMANDS.md`。模板包含“功能 → 命令”的记录规则；不要预先写入未使用过的命令。

建议询问用户是否写入项目配置，便于后续识别：

```bash
mkdir -p .claude
printf '{"personal_dir":"<name>"}\n' > .claude/project-init.json
```

**重命名分支**（项目已有个人目录）：

优先运行本 skill 自带的脚本（`<skill-dir>` 是 SKILL.md 所在目录）：

```bash
python3 <skill-dir>/scripts/rename_personal_dir.py --name <name>
```

脚本行为：

- 自动定位 git 仓库根目录和个人目录；个人目录可用 `--old` 指定；
- 优先用 `git mv` 重命名，失败时回退到普通 `mv`；
- 只修改 `AGENTS.md`、`CLAUDE.md`、`README.md` 和 `docs/**/*.md` 中的旧目录引用；
- 不会误改 `/home/<user>/...` 这类主目录绝对路径；
- 找不到个人目录时说明并跳过，不报错；
- 打印每个文件的替换数量。

没有个人目录时不要运行脚本，直接进入下一步。脚本不可用时，手动 `mv` 后用 `rg` 查找引用并逐条更新。

### 5. 翻译 CLAUDE.md

读取根目录的 `CLAUDE.md`：

- 如果正文大部分已经是中文，或配置 `translate_claude_md: false`，跳过翻译。
- 否则分段翻译成简体中文，原地写回（不要新建 `CLAUDE.zh.md` 之类的副本）。
- 保留 Markdown 标题层级、代码块、行内代码、命令、文件路径、变量名、URL、配置内容，以及专有名词。
- 只翻译自然语言；不要增删技术事实，不要改动命令参数。
- 代码块内的注释如果本身就是英文且不影响执行，可以保留；解释性注释可翻译。
- 翻译后通读一遍，确认没有漏译的大段英文，也没有把路径/命令翻译掉。

### 6. 合并项目规则

1. 确定规则来源：配置 `rules_source`，否则根目录 `AGENTS.md`（存在时）。
2. 如果来源文件包含 `## 项目强制规则` 章节（或类似标题），把该章节合并进 `CLAUDE.md`：
   - 已有同名章节：用来源内容替换（从该标题到下一个同级标题之前），避免重复。
   - 没有：追加到 `CLAUDE.md` 末尾。
3. 如果来源文件不存在，或没有可识别的规则章节，询问用户是否追加本 skill 的通用规则模板 `<skill-dir>/references/rules.md`。**不要默认把规则强加给项目。**
4. 不要删除 `CLAUDE.md` 中原有的项目说明；规则是追加/合并，不是覆盖。
5. 规则与来源冲突时，以来源文件为准；无法确认的行为标记“待验证”，不要凭空编造。

### 7. 创建项目目录

- 只有配置里提供了 `data_dirs`（或其他明确的目录列表）时才创建。
- **默认不创建任何目录**；不要套用某个项目的固定目录结构。
- 创建后按第 8 步验证。

```bash
mkdir -p <dir1> <dir2> ...
```

### 8. 验证

逐项检查（只检查实际执行过的步骤）：

```bash
# CLAUDE.md 存在且包含规则（如果本次合并了规则）
test -f CLAUDE.md && rg -n "项目强制规则" CLAUDE.md

# 旧路径没有残留（忽略 /home/<user> 这类绝对路径）
rg -n '(^|[^/[:alnum:]_-])<old>/' AGENTS.md CLAUDE.md README.md docs 2>/dev/null || true

# 新建的个人目录和命令记录存在（如果执行了新建）
test -d <name> && test -f <name>/COMMANDS.md

# 新个人目录存在，旧目录不存在（如果执行了重命名）
test -d <name> && test ! -d <old>

# 配置的目录存在（如果创建了）
ls -d <dir1> <dir2>

# 查看 git 改动
git status --short
```

向用户报告：实际执行了哪些步骤、跳过了哪些及原因、创建的目录、路径引用更新情况、`git status` 摘要。

### 9. 提交

- 先看 `git status --short`。
- 在 Git 仓库中执行提交时，提交标题必须使用 `YYMMDD：变化内容`，例如 `261202：更新 Git 提交规则`。日期取提交当天，使用全角冒号，冒号后简述本次实际改动。
- 如果配置了 `commit_script`，或根目录存在可执行的 `./git-update.sh`，按脚本接口传入说明，确保最终标题符合上述格式。脚本已生成所需日期前缀时，只传变化内容。
- 否则，只有在用户确认后才用标准 git：

```bash
git add <本次改动文件>
git commit -m "$(date +%y%m%d)：初始化项目（<name>）并合并项目规则"
```

- 不要 `git add .` 把无关改动一起提交。
- 不是 git 仓库时跳过提交，并在报告中说明。
- 提交脚本只做 add + commit 时不代表已 push；需要时提醒用户手动 `git push`。

## 常见问题

- **没有 CLAUDE.md**：先让用户运行 `/init`，不要代替。
- **没有个人目录**：询问用户是新建还是跳过；新建时创建 `<name>/COMMANDS.md`，跳过时继续翻译和规则合并。不要未经询问就创建。
- **新建时目标目录已存在**：不要覆盖；询问用户改用重命名或换一个名字。
- **名字含中文**：优先建议英文名；用户坚持时确认后使用，并提醒可能影响命令行/跨平台。
- **用户不输入名称**：使用当前系统用户名；如果净化后为空，再请用户输入一个英文名。
- **不是 git 仓库**：用普通 `mv`，跳过提交，其余相同。
- **CLAUDE.md 已经是中文**：跳过翻译，只合并规则。
- **`git mv` 失败**：脚本会回退到 `mv`；完成后用 `git status` 确认重命名被识别。
- **规则来源不是 AGENTS.md**：用配置 `rules_source` 指定；不要硬编码项目名。
