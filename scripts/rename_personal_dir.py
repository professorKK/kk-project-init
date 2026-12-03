#!/usr/bin/env python3
"""Rename a project's personal directory and update documentation references.

A project may keep the current user's personal files in a top-level directory.
This script maintains that directory's command and
memory files, project documentation references, and memory ignore rule.

Usage:
    python3 rename_personal_dir.py --name alice
    python3 rename_personal_dir.py --create --name alice
    python3 rename_personal_dir.py --name alice --old alice
    python3 rename_personal_dir.py --name alice --old previous-name --root /path/to/project
    python3 rename_personal_dir.py --name alice --dry-run
    python3 rename_personal_dir.py --detect
"""

from __future__ import annotations

import argparse
import getpass
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from project_memory import (
    MEMORY_FILE,
    create_memory,
    ensure_memory_ignored,
    git_path_is_ignored,
    remove_memory_ignore,
)

NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
DOC_FILES = ("AGENTS.md", "CLAUDE.md", "README.md")
DOC_GLOBS = ("docs/**/*.md",)
CONFIG_REL = Path(".claude/project-init.json")


def git_root(start: Path) -> Path | None:
    """Return the enclosing git work tree, or None if start is not in one."""
    try:
        result = subprocess.run(
            ["git", "-C", str(start), "rev-parse", "--show-toplevel"],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    value = result.stdout.strip()
    return Path(value) if value else None


def read_config(root: Path) -> dict:
    """Read the optional project config; return {} when absent or invalid."""
    path = root / CONFIG_REL
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def find_personal_dir(root: Path, preferred: str | None = None) -> Path | None:
    """Find the personal directory.

    Order: explicit ``preferred`` name, ``personal_dir`` from project config,
    then a unique top-level directory containing
    ``COMMANDS.md``.  Returns None when nothing is found; raises SystemExit
    when several candidates make the choice ambiguous.
    """
    if preferred:
        candidate = root / preferred
        return candidate if candidate.is_dir() else None

    configured = read_config(root).get("personal_dir")
    if isinstance(configured, str) and configured:
        candidate = root / configured
        return candidate if candidate.is_dir() else None

    candidates = [
        path
        for path in root.iterdir()
        if path.is_dir() and (path / "COMMANDS.md").is_file()
    ]
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        names = ", ".join(sorted(p.name for p in candidates))
        raise SystemExit(f"找到多个候选个人目录（{names}），请用 --old 指定其中一个。")
    return None


def rename_dir(root: Path, old: Path, new: Path, *, in_git: bool) -> None:
    if new.exists():
        raise SystemExit(f"目标目录已存在：{new}")
    if in_git:
        try:
            subprocess.run(
                ["git", "-C", str(root), "mv", str(old), str(new)],
                check=True,
                capture_output=True,
                text=True,
            )
            return
        except (OSError, subprocess.CalledProcessError):
            # git mv can fail when the directory contains untracked files;
            # fall back to a plain filesystem move.  git still detects the
            # rename when the result is committed.
            pass
    shutil.move(str(old), str(new))


def create_personal_dir(root: Path, name: str, *, in_git: bool, dry_run: bool = False) -> None:
    """Create command and local memory files from the bundled templates."""
    dest = root / name
    if dest.exists() or dest.is_symlink():
        raise SystemExit(f"目标目录已存在：{dest}")
    template = Path(__file__).resolve().parent.parent / "references" / "COMMANDS.template.md"
    if not template.is_file():
        raise SystemExit(f"找不到命令记录模板：{template}")
    if dry_run:
        print(f"dry-run：将创建 {dest}/COMMANDS.md 和 {dest}/{MEMORY_FILE}，并写入记忆排除规则。")
        return
    ensure_memory_ignored(root, dest, in_git=in_git)
    dest.mkdir(parents=True)
    shutil.copyfile(template, dest / "COMMANDS.md")
    create_memory(dest)
    print(f"已创建个人目录：{dest}/")
    print(f"已创建命令记录：{dest / 'COMMANDS.md'}")


def replace_references(
    root: Path, old_name: str, new_name: str, personal_docs: list[Path]
) -> list[tuple[Path, int]]:
    """Update folder-name references in documentation files."""
    files: list[Path] = []
    for name in DOC_FILES:
        path = root / name
        if path.is_file():
            files.append(path)
    for pattern in DOC_GLOBS:
        files.extend(root.glob(pattern))
    files.extend(personal_docs)

    seen: set[Path] = set()
    patterns = [
        # Absolute paths into this project, excluding unrelated home paths.
        (
            re.compile(re.escape(str(root / old_name)) + r"/"),
            f"{root / new_name}/",
        ),
        # Root-relative references and Markdown links to the personal directory.
        (re.compile(rf"(?<![/\w.-])((?:\.\.?/)*){re.escape(old_name)}/"), rf"\g<1>{new_name}/"),
        # Inline code containing only the old directory name.
        (re.compile(rf"`{re.escape(old_name)}`"), f"`{new_name}`"),
    ]
    changed: list[tuple[Path, int]] = []
    for path in files:
        if path in seen:
            continue
        seen.add(path)
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        new_text = text
        count = 0
        for pattern, replacement in patterns:
            new_text, replacements = pattern.subn(replacement, new_text)
            count += replacements
        if count:
            path.write_text(new_text, encoding="utf-8")
            changed.append((path, count))
    return changed


def rename_configured_personal_dir(root: Path, old_name: str, new_name: str) -> None:
    config = read_config(root)
    if config.get("personal_dir") == old_name:
        config["personal_dir"] = new_name
        (root / CONFIG_REL).write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"已更新项目配置：{CONFIG_REL}")


def detect(root: Path, preferred: str | None) -> dict:
    """Return a JSON-serialisable summary for the skill workflow."""
    config = read_config(root)
    error = None
    try:
        personal = find_personal_dir(root, preferred)
    except SystemExit as exc:
        personal = None
        error = str(exc)

    commit_script = config.get("commit_script")
    if not commit_script:
        candidate = root / "git-update.sh"
        if candidate.is_file() and candidate.stat().st_mode & 0o111:
            commit_script = "./git-update.sh"

    return {
        "root": str(root),
        "is_git": git_root(root) is not None,
        "personal_dir": personal.name if personal else None,
        "claude_md": (root / "CLAUDE.md").is_file(),
        "agents_md": (root / "AGENTS.md").is_file(),
        "config": config or None,
        "commit_script": commit_script,
        "error": error,
    }


def sanitize_name(name: str) -> str:
    """Normalise a system username into an allowed directory name."""
    name = name.strip()
    name = re.sub(r"[^A-Za-z0-9_-]", "-", name)
    return name.lstrip("-")


def system_user_name() -> str:
    """Return the current OS username, sanitised for use as a directory name."""
    return sanitize_name(getpass.getuser())


def check_name(name: str | None) -> bool:
    if not name:
        print("需要 --name 才能执行；可用 --detect 只查看检测结果。", file=sys.stderr)
        return False
    if not NAME_RE.match(name):
        print(
            f"名称不合法：{name!r}。只允许字母、数字、-、_，且不能以 - 开头。",
            file=sys.stderr,
        )
        return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--name",
        default=None,
        help="新的个人目录名；不提供或为空时使用当前系统用户名",
    )
    parser.add_argument(
        "--create",
        action="store_true",
        help="新建个人目录、COMMANDS.md 和本地 memory.md",
    )
    parser.add_argument("--old", default=None, help="原个人目录名；默认自动查找")
    parser.add_argument("--root", default=None, help="项目根目录；默认自动定位")
    parser.add_argument("--dry-run", action="store_true", help="只打印计划，不改动")
    parser.add_argument(
        "--detect",
        action="store_true",
        help="输出检测到的项目信息（JSON），不改动",
    )
    args = parser.parse_args()

    start = Path(args.root).resolve() if args.root else Path.cwd()
    repository = git_root(start)
    root = repository or start
    in_git = repository is not None

    if args.detect:
        print(json.dumps(detect(root, args.old), ensure_ascii=False, indent=2))
        return 0

    if not args.name or not args.name.strip():
        fallback = system_user_name()
        if not fallback:
            print("系统用户名净化后为空，请用 --name 指定名称。", file=sys.stderr)
            return 2
        args.name = fallback
        print(f"未提供名称，使用当前系统用户名：{args.name}")

    if args.create:
        if args.old:
            print("--create 不能与 --old 同时使用。", file=sys.stderr)
            return 2
        if not check_name(args.name):
            return 2
        create_personal_dir(root, args.name, in_git=in_git, dry_run=args.dry_run)
        return 0

    if not check_name(args.name):
        return 2

    old = find_personal_dir(root, args.old)
    if old is None:
        if args.old:
            print(f"找不到个人目录：{root / args.old}", file=sys.stderr)
            return 1
        print("未发现个人目录；跳过重命名。可用 --old 指定目录名，或用 --detect 查看检测结果。")
        return 0

    new = root / args.name
    if old.parent != root or old.is_symlink():
        print(f"个人目录必须是项目根目录下的普通一级目录：{old}", file=sys.stderr)
        return 1
    if old == new:
        print(f"个人目录已经是 {args.name}/，无需重命名。")
        if args.dry_run:
            print(f"dry-run：将准备 {args.name}/{MEMORY_FILE} 和记忆排除规则。")
            return 0
        ensure_memory_ignored(root, old, in_git=in_git)
        create_memory(old)
        return 0

    print(f"仓库根目录：{root}")
    print(f"个人目录：{old.name}/ -> {args.name}/")
    if new.exists() or new.is_symlink():
        print(f"目标目录已存在：{new}", file=sys.stderr)
        return 1
    if args.dry_run:
        print("dry-run：未做任何改动。")
        return 0

    ensure_memory_ignored(root, old, in_git=in_git)
    ensure_memory_ignored(root, new, in_git=in_git)
    personal_docs = []
    for path in old.glob("*.md"):
        if path.name == MEMORY_FILE or path.is_symlink() or not path.is_file():
            continue
        if in_git and git_path_is_ignored(root, path.relative_to(root).as_posix()):
            continue
        personal_docs.append(new / path.name)
    rename_dir(root, old, new, in_git=in_git)
    changed = replace_references(root, old.name, args.name, personal_docs)
    rename_configured_personal_dir(root, old.name, args.name)
    remove_memory_ignore(root, old)
    ensure_memory_ignored(root, new, in_git=in_git)
    create_memory(new)
    print("已重命名个人目录。")
    if changed:
        print("已更新路径引用：")
        for path, count in changed:
            print(f"  {path.relative_to(root)}: {count} 处")
    else:
        print("没有发现需要更新的路径引用。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
