#!/usr/bin/env python3
"""Generate the portable Agent Skills variant of kk-project-init.

The repository root is the Claude Code variant. It uses two Claude Code
extensions that the portable Agent Skills specification does not allow:

- ``disable-model-invocation`` in the frontmatter;
- ``${CLAUDE_SKILL_DIR}`` in the body.

The portable variant is written to ``dist/kk-project-init/``. It keeps the
same name, removes the Claude Code-only frontmatter, rewrites script paths to
relative paths, and adds a body guard for clients without invocation control.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist" / "kk-project-init"
PORTABLE_DESCRIPTION = (
    "初始化项目的个人工作区、命令速查和本地项目记忆。"
    "仅在用户明确要求初始化项目、配置个人目录或设置项目记忆时使用；不要主动调用。"
)
PORTABLE_COMPATIBILITY = "Requires Python 3 and git."
PORTABLE_GUARD = (
    "> 便携版本没有 Claude Code 的 `disable-model-invocation` 开关。"
    "如果用户没有明确要求初始化项目，先停止并询问，不要直接修改文件。\n\n"
)
ALLOWED_FIELDS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}

# Claude Code-only wording that does not make sense in a portable build.
PORTABLE_REPLACEMENTS = (
    (
        "仅通过用户显式输入 `/kk-project-init` 启动。用户用自然语言说“初始化项目”“配置我的名字”“把 CLAUDE.md 翻译成中文”“setup project”等，都不算调用，不执行本流程。",
        "仅在用户明确要求初始化项目时执行。用户没有明确请求时，不要执行本流程，也不要把普通对话当成调用。",
    ),
    (
        "1. 确认根目录有 `CLAUDE.md` 或 `AGENTS.md`。两者都没有时，提醒用户先用 Claude Code 的 `/init` 生成 `CLAUDE.md`。",
        "1. 确认根目录有 `CLAUDE.md` 或 `AGENTS.md`。两者都没有时，停下来请用户生成或提供项目指引。",
    ),
    (
        "> 请先在 Claude Code 中运行 `/init` 生成 `CLAUDE.md`，完成后再回来运行本 skill。不要用本 skill 代替 `/init`。",
        "> 请先生成或提供 `CLAUDE.md` 或 `AGENTS.md`，完成后再运行本 skill。不要用本 skill 代替项目扫描。",
    ),
    (
        "不要自己编造或生成 `CLAUDE.md` 来绕过 `/init`；`/init` 会扫描整个代码库，生成的内容是后续翻译和规则合并的基础。",
        "不要自己编造或生成 `CLAUDE.md` 来绕过前置检查；`CLAUDE.md` 应基于整个代码库生成，作为后续翻译和规则合并的基础。",
    ),
    (
        "- **没有项目指引**：仅有 `AGENTS.md` 时直接沿用；两份文件都没有时，先让用户运行 `/init`。",
        "- **没有项目指引**：仅有 `AGENTS.md` 时直接沿用；两份文件都没有时，请用户先生成或提供项目指引。",
    ),
)


def read_frontmatter(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---\n"):
        raise SystemExit("SKILL.md 缺少 YAML frontmatter")
    end = text.find("\n---", 4)
    if end == -1:
        raise SystemExit("SKILL.md frontmatter 未闭合")
    fields: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, separator, value = line.partition(":")
        if not separator:
            raise SystemExit(f"无法解析 frontmatter 行：{line}")
        fields[key.strip()] = value.strip()
    return fields, text[end + 4 :].lstrip("\n")


def yaml_string(value: str) -> str:
    """Return a JSON-style double-quoted string, which is valid YAML."""
    return json.dumps(value, ensure_ascii=False)


def portable_body(body: str) -> str:
    body = body.replace('"${CLAUDE_SKILL_DIR}/scripts/', '"scripts/')
    body = body.replace("${CLAUDE_SKILL_DIR}/scripts/", "scripts/")
    body = body.replace(
        "`${CLAUDE_SKILL_DIR}` 是 SKILL.md 所在目录",
        "脚本路径相对于 skill 目录",
    )
    for old, new in PORTABLE_REPLACEMENTS:
        if old not in body:
            raise SystemExit(f"便携版改写失败，找不到原文：{old[:40]}...")
        body = body.replace(old, new)
    marker = "# 项目初始化（通用）\n\n"
    if marker not in body:
        raise SystemExit("找不到 SKILL.md 标题，无法插入便携版提示")
    return body.replace(marker, marker + PORTABLE_GUARD, 1)


def validate(frontmatter: dict[str, str], body: str) -> None:
    extra = set(frontmatter) - ALLOWED_FIELDS
    if extra:
        raise SystemExit(f"便携版 frontmatter 含不允许的字段：{', '.join(sorted(extra))}")
    missing = {"name", "description"} - set(frontmatter)
    if missing:
        raise SystemExit(f"便携版 frontmatter 缺少字段：{', '.join(sorted(missing))}")
    name = frontmatter["name"]
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) or len(name) > 64:
        raise SystemExit(f"便携版 name 不合规：{name}")
    description = frontmatter["description"]
    if not 1 <= len(description) <= 1024 or "<" in description or ">" in description:
        raise SystemExit("便携版 description 不合规")
    compatibility = frontmatter.get("compatibility", "")
    if compatibility and len(compatibility) > 500:
        raise SystemExit("便携版 compatibility 超过 500 字符")
    if not body.strip():
        raise SystemExit("便携版正文为空")


def main() -> None:
    source = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    source_frontmatter, source_body = read_frontmatter(source)
    name = source_frontmatter.get("name", DIST.name)
    frontmatter = {
        "name": name,
        "description": PORTABLE_DESCRIPTION,
        "license": source_frontmatter.get("license", "MIT"),
        "compatibility": PORTABLE_COMPATIBILITY,
    }
    body = portable_body(source_body)
    validate(frontmatter, body)

    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)

    rendered_frontmatter = "\n".join(
        f"{key}: {yaml_string(value)}" for key, value in frontmatter.items()
    )
    (DIST / "SKILL.md").write_text(
        f"---\n{rendered_frontmatter}\n---\n\n{body}",
        encoding="utf-8",
    )

    for directory in ("references", "scripts"):
        shutil.copytree(
            ROOT / directory,
            DIST / directory,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "build_portable.py"),
        )
    license_file = ROOT / "LICENSE"
    if license_file.exists():
        shutil.copy2(license_file, DIST / "LICENSE")

    print(f"已生成便携版：{DIST}")
    print("frontmatter 字段：" + ", ".join(frontmatter))
    print("下一步：用官方 quick_validate.py 校验该目录。")


if __name__ == "__main__":
    main()
