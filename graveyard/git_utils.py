"""对 git 的最小封装：只需要 ls-files 和 blame。"""

from __future__ import annotations

import re
import subprocess
from typing import Dict, List

_BLAME_HEADER = re.compile(r"^\^?([0-9a-f]{40}) \d+ (\d+)(?: \d+)?")


class GitError(RuntimeError):
    """git 命令失败。"""


def _run(args, cwd="."):
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            errors="replace",
        )
    except FileNotFoundError:
        raise GitError("找不到 git，先把 git 装上喵")
    if proc.returncode != 0:
        msg = (proc.stderr or proc.stdout).strip()
        raise GitError(msg or "git 命令失败: " + " ".join(args))
    return proc.stdout


def tracked_files(cwd=".") -> List[str]:
    """仓库里被跟踪的文件（相对路径）。"""
    out = _run(["ls-files", "-z"], cwd)
    return [p for p in out.split("\0") if p]


def blame_times(path: str, cwd=".") -> Dict[int, int]:
    """返回 {行号: author_time 时间戳}；还没提交过的行不会出现在结果里。"""
    try:
        out = _run(["blame", "--line-porcelain", "--", path], cwd)
    except GitError:
        return {}

    times: Dict[int, int] = {}
    final_line = None
    for line in out.splitlines():
        match = _BLAME_HEADER.match(line)
        if match:
            sha, final_line = match.group(1), int(match.group(2))
            if sha == "0" * 40:
                final_line = None
            continue
        if final_line is not None and line.startswith("author-time "):
            try:
                times[final_line] = int(line.split(" ", 1)[1])
            except ValueError:
                pass
        elif line.startswith("\t"):
            final_line = None
    return times
