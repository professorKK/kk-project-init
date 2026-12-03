"""Create project-local memory and manage its exact Git ignore rule."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

MEMORY_FILE = "memory.md"
MEMORY_TEMPLATE = Path(__file__).resolve().parents[1] / "references" / "MEMORY.template.md"


def memory_ignore_rule(directory: Path) -> bytes:
    escaped_name = re.sub(r"([\\*?\[])", r"\\\1", directory.name)
    return f"/{escaped_name}/{MEMORY_FILE}".encode("utf-8")


def git_path_is_ignored(root: Path, relative_path: str) -> bool:
    return subprocess.run(
        ["git", "-C", str(root), "check-ignore", "-q", "--", relative_path],
        check=False,
    ).returncode == 0


def ensure_memory_ignored(root: Path, directory: Path, *, in_git: bool) -> None:
    path = directory / MEMORY_FILE
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise SystemExit(f"记忆路径不是普通文件：{path}")
    relative_path = path.relative_to(root).as_posix()
    if in_git:
        tracked = subprocess.check_output(
            ["git", "-C", str(root), "--literal-pathspecs", "ls-files", "--", relative_path]
        )
        if tracked:
            raise SystemExit(f"Git 已跟踪 {relative_path}，请先处理索引中的记忆文件。")

    ignore_file = root / ".gitignore"
    contents = ignore_file.read_bytes() if ignore_file.exists() else b""
    rule = memory_ignore_rule(directory)
    if rule not in contents.splitlines():
        separator = b"\n" if contents and not contents.endswith(b"\n") else b""
        with ignore_file.open("ab") as file:
            file.write(separator + rule + b"\n")

    if in_git and not git_path_is_ignored(root, relative_path):
        raise SystemExit(f"{relative_path} 仍未被 Git 排除，请检查覆盖该规则的 .gitignore。")


def remove_memory_ignore(root: Path, directory: Path) -> None:
    ignore_file = root / ".gitignore"
    contents = ignore_file.read_bytes()
    rule = memory_ignore_rule(directory)
    updated = b"".join(
        line for line in contents.splitlines(keepends=True) if line.rstrip(b"\r\n") != rule
    )
    if contents != updated:
        ignore_file.write_bytes(updated)


def create_memory(directory: Path) -> None:
    path = directory / MEMORY_FILE
    if path.is_file():
        print(f"已保留项目记忆：{path}")
        return
    template = MEMORY_TEMPLATE.read_bytes()
    try:
        with path.open("xb") as file:
            file.write(template)
    except FileExistsError:
        print(f"已保留项目记忆：{path}")
    else:
        print(f"已创建项目记忆：{path}")
