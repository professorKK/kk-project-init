---
name: kk-project-init
description: 初始化个人工作区、命令速查和本地项目记忆，仅限显式调用 /kk-project-init
disable-model-invocation: true
license: MIT
compatibility: Requires Python 3 and git. Designed for Claude Code.
---

# 项目初始化（通用）

## 调用方式

仅通过用户显式输入 `/kk-project-init` 启动。用户用自然语言说“初始化项目”“配置我的名字”“把 CLAUDE.md 翻译成中文”“setup project”等，都不算调用，不执行本流程。

## 这个 skill 做什么

把一份刚克隆/安装的项目仓库配置成“某个用户自己的”工作区。每一步都按项目实际情况执行：能做的做，不存在或不适用就跳过，并在最终报告中说明。

1. 确认根目录有 `CLAUDE.md` 或 `AGENTS.md`。两者都没有时，提醒用户先用 Claude Code 的 `/init` 生成 `CLAUDE.md`。
2. 读取项目根的可选配置 `.claude/project-init.json`；没有就按仓库实际情况推断。
3. **询问用户的英文名称（必须步骤）；用户不输入、直接回车或输入为空时，回退到当前系统用户名。**
4. 询问是否使用 AI 记忆功能。启用时新建、沿用或重命名个人目录，并准备 `<name>/memory.md` 和 Git 排除规则。新建时附带命令速查模板。
5. 将根目录的 `CLAUDE.md` 迁移为 `AGENTS.md`，按配置翻译英文项目说明，并保留已有 `AGENTS.md` 的内容。
6. 在 `AGENTS.md` 中保留或合并全局项目规则。缺少规则时默认加入「项目强制规则」。启用记忆功能时，把功能细节迁入个人目录的主题文档，在根文件接入主题索引与按需读取规则。
7. 按配置创建项目所需目录（默认不创建）。
8. 验证改动。
9. 按项目约定提交（有提交脚本就用，否则用标准 git；不 push）。

## 前置条件

- 当前目录位于一个项目内。用 `git rev-parse --show-toplevel` 定位根目录；不是 git 仓库时以当前目录或用户明确指定的目录为根。
- 根目录至少存在 `CLAUDE.md` 或 `AGENTS.md`。仅有 `AGENTS.md` 时，沿用它继续初始化。**两者都不存在时停止本 skill**，并告知用户：

> 请先在 Claude Code 中运行 `/init` 生成 `CLAUDE.md`，完成后再回来运行本 skill。不要用本 skill 代替 `/init`。

不要自己编造或生成 `CLAUDE.md` 来绕过 `/init`；`/init` 会扫描整个代码库，生成的内容是后续翻译和规则合并的基础。

- 项目配置（可选）：根目录 `.claude/project-init.json`。所有字段都可省略：

```json
{
  "personal_dir": "your-name",
  "rules_source": "AGENTS.md",
  "data_dirs": ["data/collecting", "data/model_ckpts"],
  "commit_script": "./git-update.sh",
  "translate_claude_md": true
}
```

- `personal_dir`：个人工作目录名；不填则自动检测（见第 1 步）。
- `rules_source`：合并进 `AGENTS.md` 的规则来源；不填时沿用 `AGENTS.md` 中已有的项目规则。
- `data_dirs`：需要创建的目录列表；不填则不创建任何目录。
- `commit_script`：项目约定的提交脚本；不填时自动检测根目录的 `./git-update.sh`。
- `translate_claude_md`：迁移时是否翻译 `CLAUDE.md`；默认 `true`。

## 工作流程

### 提问编号

在 Claude Code 中，名称、AI 记忆和执行确认均使用官方 `AskUserQuestion` 单选菜单。把进度编号放在工具的 `question` 字段中，选项交给工具渲染。其他客户端使用其原生交互组件（如果可用）。

每道问题的标题用 `i/n` 开头。常规流程共三题，依次是 `1/3` 名称、`2/3` AI 记忆、`3/3` 执行计划。用户事先明确说「直接做、不用确认」时，跳过执行计划确认，前两题使用 `1/2` 和 `2/2`。需要补输或处理冲突时，沿用所属问题的编号。
### 1. 定位仓库、个人目录和配置

先看项目根目录（`ROOT`），并可用脚本一次性输出检测结果：

```bash
ROOT=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
cd "$ROOT"
test -f CLAUDE.md || test -f AGENTS.md || echo "MISSING CLAUDE.md and AGENTS.md"
test -f .claude/project-init.json && cat .claude/project-init.json
python3 "${CLAUDE_SKILL_DIR}/scripts/rename_personal_dir.py" --detect
ls -d */COMMANDS.md 2>/dev/null
```

个人目录按以下顺序确定：

1. 配置里的 `personal_dir`；
2. 根目录下唯一一个包含 `COMMANDS.md` 的一级目录；
3. 都没有时记录「没有个人目录」。

有多个候选目录时，记录候选项，等用户选择使用记忆功能后，在该题下请用户指定。如果 `CLAUDE.md` 和 `AGENTS.md` 都不存在，按前置条件停止。

### 2. 询问用户名称（必须）

先取得并显示当前系统用户名，再提问。常规流程使用以下文案：

> **1/3 你的英文名称是什么？**
>
> 1. 使用系统用户名 `<系统用户名>`（默认）
> 2. 自定义名字。进入名字输入界面，例如可输入 `alice`。

在 Claude Code 中使用 `AskUserQuestion` 展示这两项。第 2 项选中后，立即打开另一道编号相同的原生问题「1/3 请输入自定义名字」，用客户端自带的「Type something」接收名称。该界面的两个固定选项为「使用默认系统名」和「返回名称选择」。用户也可以在第一屏直接使用客户端自带的输入项。选择默认或提交空白名称时使用系统用户名。取消交互时停止并等待，输入无效时沿用原题号重新询问。

名称用于：新建或重命名个人目录、写入 `.claude/project-init.json`、提交说明和最终报告。如果用户选择跳过个人目录相关步骤，仍然记录名称，用于提交说明或后续配置；不要擅自创建目录。

系统用户名取 `id -un` / `whoami`。如果它包含规则外字符，做最小净化：非 `A-Za-z0-9_-` 替换为 `-`，去掉开头 `-`；净化后为空则请用户重新输入。

校验规则：

- 只允许 ASCII 字母、数字、`-`、`_`；不能包含 `/`、`\`、空格、`.`。
- 不能以 `-` 开头。
- 用户选择使用记忆功能后，才检查目标目录是否已被其他目录占用。发生冲突时在第 2 题下请用户换名或指定可以沿用的目录。
- 中文名先建议改英文；用户坚持时确认文件系统支持并提醒跨平台/命令行不便，得到明确同意后再用。
- 输入就是当前个人目录名时，说明无需重命名，跳过重命名步骤。

### 3. 选择 AI 记忆功能并确认计划

常规流程使用以下文案：

> **2/3 是否使用 AI 记忆功能？记忆文件默认被 Git 忽略，不随项目提交。请注意保密 🔒**
>
> 1. 新建记忆载体。为这个项目创建本地记忆文件，供 AI 在后续工作中使用。
> 2. 不使用记忆功能（跳过）。

检测到现有个人目录时，第 1 项改为「使用现有记忆载体」，并显示目录名。名称不同时说明将改名，已有记忆随目录迁移。第 2 项跳过本次记忆设置，保留已有文件和规则。新建目录时，可以把是否写入 `personal_dir` 合并到执行计划，由用户在同一题中要求调整。

改动前展示计划，标题为「3/3 确认执行以下计划吗？」并提供「确认执行」和「调整计划或取消」。只列出实际会执行的步骤，例如：

1. 新建、沿用或重命名个人目录（按实际分支），准备 `<name>/memory.md`、`.gitignore` 排除规则及记忆使用说明。新建时同时创建 `<name>/COMMANDS.md`。
2. 更新文档和项目配置中的旧目录引用（仅重命名分支）。
3. 将 `CLAUDE.md` 重命名为 `AGENTS.md`，按需翻译。如已有 `AGENTS.md`，先合并两份内容，再移除旧文件。
4. 在 `AGENTS.md` 中保留或合并全局项目规则，缺少「项目强制规则」时默认加入。启用记忆功能时，列出拟拆分的实际主题及文件路径，并说明会更新旧记忆读取规则。
5. 创建 `.claude/project-init.json` 中列出的目录（如果有）。
6. 按项目约定提交。需要标准 Git 提交时，把提交列入计划，由用户一起确认。

用户已明确说“直接做、不用确认”时可以跳过等待。

### 4. 新建或重命名个人目录

**新建分支**（项目没有个人目录，用户选择新建）：

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/rename_personal_dir.py" --create --name <name> --dry-run
python3 "${CLAUDE_SKILL_DIR}/scripts/rename_personal_dir.py" --create --name <name>
```

用户没有提供名称时，可以省略 `--name`，脚本会自动使用当前系统用户名：

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/rename_personal_dir.py" --create --dry-run
python3 "${CLAUDE_SKILL_DIR}/scripts/rename_personal_dir.py" --create
```

脚本会从 [命令模板](references/COMMANDS.template.md) 和 [记忆模板](references/MEMORY.template.md) 创建 `<name>/COMMANDS.md` 与 `<name>/memory.md`，并将 `/<name>/memory.md` 加入根目录 `.gitignore`。两个记录区从空白开始。

计划包含保存 `personal_dir` 时，将该字段写入项目配置，便于后续识别。已有配置时合并该字段。没有配置文件时可用：

```bash
mkdir -p .claude
printf '{"personal_dir":"<name>"}\n' > .claude/project-init.json
```

**沿用分支**（个人目录已存在且名称不变）：

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/rename_personal_dir.py" --old <name> --name <name>
```

脚本补建缺失的 `memory.md` 和排除规则。多次执行会保留已有记忆内容。

**重命名分支**（项目已有个人目录且需要改名）：

优先运行本 skill 自带的脚本（`${CLAUDE_SKILL_DIR}` 是 SKILL.md 所在目录）：

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/rename_personal_dir.py" --name <name>
```

脚本行为：

- 自动定位 git 仓库根目录和个人目录；个人目录可用 `--old` 指定；
- 优先用 `git mv` 重命名，失败时回退到普通 `mv`；
- 迁移已有 `memory.md` 并更新根目录 `.gitignore` 的精确排除规则，缺少记忆时从空白模板创建；
- 更新 `AGENTS.md`、`CLAUDE.md`、`README.md`、`docs/**/*.md` 和个人目录下可提交的 Markdown 文件中的旧目录引用，以及配置中匹配旧目录名的 `personal_dir`；
- 不会误改 `/home/<user>/...` 这类主目录绝对路径；
- 找不到个人目录时说明并跳过，不报错；
- 打印每个文件的替换数量。

用户选择跳过个人目录时，继续迁移文档和合并项目规则。脚本不可用时，按同样顺序操作，先写好精确排除规则，再新建或移动记忆文件，最后核对路径引用。如果 Git 已跟踪记忆文件，报告给用户并保留现有记忆，单独处理索引后再继续迁移。

重命名后检查项目中针对原目录的其他 Git 排除规则，随目录更新对应路径，使已有本地文件继续被排除。

### 5. 将 CLAUDE.md 迁移为 AGENTS.md

按根目录的文件状态处理：

- 只有 `CLAUDE.md`：将它重命名为 `AGENTS.md`。Git 已跟踪源文件时优先用 `git mv -- CLAUDE.md AGENTS.md`，否则用普通文件重命名。
- 两份文件都存在：先读两份文件，把 `CLAUDE.md` 中的项目说明和独有规则合并进已有的 `AGENTS.md`，保留已有章节和记忆规则。同名章节合并并去重，规则冲突时优先保留项目原有 `AGENTS.md` 的规则，无法判断时在执行计划确认阶段请用户确认冲突内容。写入并核对合并后的 `AGENTS.md` 后，移除旧的 `CLAUDE.md`。
- 只有 `AGENTS.md`：沿用现有文件，继续下一步。

迁移时，如果源文档正文主要是英文且 `translate_claude_md` 未设为 `false`，将源文档的自然语言译成简体中文。两份文件都存在时，在合并前翻译待迁移内容。保留 Markdown 层级、技术事实、代码和命令、命令参数、路径、变量、URL 与配置值。已有中文内容保留。

如文件一级标题仅为 `CLAUDE.md`，改为 `AGENTS.md`。检查项目文档和配置中指向旧文件的引用，更新为新路径。迁移完成后，后续步骤只使用 `AGENTS.md`。

### 6. 合并项目规则并接入按需读取

1. 已配置其他 `rules_source` 文件时，读取其 `## 项目强制规则` 章节（或类似标题），合并到 `AGENTS.md`。规则冲突时以配置的来源为准，并保留原有的其他项目说明。
2. 未配置外部来源、或来源就是 `AGENTS.md` 时，沿用 `AGENTS.md` 中的现有规则。
3. 如果合并后仍没有可识别的规则章节，默认将 [项目强制规则](references/rules.md#项目强制规则) 章节加入 `AGENTS.md`。已有项目规则时沿用，避免重复。无论是否使用 AI 记忆功能，这项操作都随执行计划处理。

启用个人目录后，按下列方式整理 `AGENTS.md` 和主题文档。跳过记忆设置时沿用项目已有布局与读取规则。

- 根 `AGENTS.md` 保留简短的项目方向、全局规则、主题索引和记忆规则。将具体功能的入口、操作、参数、实现细节和已知问题按实际主题归并到 `<name>/*.md`，与记忆文件同级。优先合并到已有的同主题文件；已有指引简短、没有功能细节时，只写索引使用说明，等出现实际内容再增加索引项。
- 用 [主题索引](references/rules.md#主题索引) 的说明和普通 Markdown 链接接入主题文档。每个主题用一行，包含名称、常用别名、能帮助匹配的代码路径或入口，以及文档链接。例如 `- 仿真（MuJoCo，simulation/）→ [仿真说明](alice/simulation.md)`。按当前任务匹配主题；跨主题时补读。替换会在任务开始时自动加载整份主题文档、命令速查或记忆的导入指令（例如 `@路径`）。如果没有 `COMMANDS.md`，先省略速查链接。
- 迁移时保留原有技术事实、命令和适用范围；调整因文件位置变化而失效的相对链接及旧章节引用。先写好并核对目标文档，再从根文件移除已迁出的段落。可共享的主题文档随仓库跟踪；如已有整目录忽略规则，只为需提交的共享文档调整例外。只在当前工作区使用的信息沿用项目的本地存放约定。
- 在根文件按模板合并 [记忆能力](references/rules.md#记忆能力)，把 `<name>` 换成实际目录名。重新初始化时，替换「开始任务先查看记忆」和「每次查询都重读全文」等旧条款，并检查其他章节有无重复要求。保留项目已有的写入、确认、更新、删除和保密约定；补齐确认后本轮更新和同一聊天中重读规则的条件。旧记忆文件及条目原样保留。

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
# 项目指引已迁移
test -f AGENTS.md && test ! -e CLAUDE.md

# 检查规则章节（如果本次合并了规则）
rg -n "项目强制规则" AGENTS.md

# 旧路径没有残留（忽略 /home/<user> 这类绝对路径）
rg -n '(^|[^/[:alnum:]_-])<old>/' --glob '*.md' --glob '!memory.md' AGENTS.md README.md docs <name> 2>/dev/null || true

# 新建的个人目录和命令记录存在（如果执行了新建）
test -d <name> && test -f <name>/COMMANDS.md

# 新个人目录存在，旧目录不存在（如果执行了重命名）
test -d <name> && test ! -d <old>

# 记忆文件及指引存在。Git 项目额外检查排除状态和索引
test -f <name>/memory.md && rg -n 'memory\.md' AGENTS.md
git check-ignore -v -- <name>/memory.md
git ls-files -- <name>/memory.md  # 应无输出

# 配置的目录存在（如果创建了）
ls -d <dir1> <dir2>

# 查看 git 改动
git status --short
```

启用主题索引后，抽查单主题、跨主题和仅涉及全局规则的任务读取范围。核对迁出的内容、索引目标和受影响的相对链接，确认共享主题文档可提交、记忆文件仍为本地排除项，根文件没有自动加载详文或通读记忆的旧规则。

向用户报告：实际执行了哪些步骤、跳过了哪些及原因、创建的目录、路径引用更新情况、`git status` 摘要。

### 9. 提交

- 先看 `git status --short`。
- 在 Git 仓库中执行提交时，提交标题必须使用 `YYMMDD：变化内容`，例如 `261202：更新 Git 提交规则`。日期取提交当天，使用全角冒号，冒号后简述本次实际改动。
- 如果配置了 `commit_script`，或根目录存在可执行的 `./git-update.sh`，按脚本接口传入说明，确保最终标题符合上述格式。脚本已生成所需日期前缀时，只传变化内容。
- 否则，在用户确认包含提交的执行计划或明确授权提交后，使用标准 Git：

```bash
git add <本次改动文件>
git commit -m "$(date +%y%m%d)：初始化项目（<name>）并合并项目规则"
```

- 只暂存本次可提交的文件。`<name>/memory.md` 本地保留，提交前确认它未被 Git 跟踪。
- 不是 git 仓库时跳过提交，并在报告中说明。
- 提交脚本只做 add + commit 时不代表已 push；需要时提醒用户手动 `git push`。

## 常见问题

- **没有项目指引**：仅有 `AGENTS.md` 时直接沿用；两份文件都没有时，先让用户运行 `/init`。
- **没有个人目录**：在 AI 记忆题提供「新建记忆载体」和「不使用记忆功能（跳过）」。新建时创建 `<name>/COMMANDS.md` 与 `<name>/memory.md`。跳过时仍迁移文档并处理项目规则。
- **新建时目标目录已存在**：不要覆盖；询问用户改用重命名或换一个名字。
- **名字含中文**：优先建议英文名；用户坚持时确认后使用，并提醒可能影响命令行/跨平台。
- **用户提交空名称**：使用当前系统用户名。如果净化后为空，再请用户输入一个英文名。
- **不是 git 仓库**：用普通 `mv`，跳过提交，其余相同。
- **CLAUDE.md 已经是中文**：跳过翻译，继续迁移和合并规则。
- **`git mv` 失败**：脚本会回退到 `mv`；完成后用 `git status` 确认重命名被识别。
- **规则来源不是 AGENTS.md**：用配置 `rules_source` 指定；不要硬编码项目名。
