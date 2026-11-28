"""扫描仓库，把 TODO / FIXME / HACK 这类遗言挖出来并算出年龄。"""

from __future__ import annotations

import fnmatch
import hashlib
import os
import re
import time
from dataclasses import dataclass
from typing import Dict, List, Optional

from . import git_utils

KINDS = ("TODO", "FIXME", "HACK", "XXX", "BUG", "WTF")
MAX_BYTES = 512 * 1024
# FIXME: 字符串里出现的 TODO 也会被算成坟，暂时忍了
_KIND_RE = re.compile(r"\b(" + "|".join(KINDS) + r")\b[：:\-\s]*(.*)")
_COMMENT_MARKERS = ("<!--", "//", "/*", "#", ";", "--", "%", "*")
_TRIM = " \t*/#-—:："


@dataclass
class Grave:
    """一座坟：一条还活着的遗留注释。"""

    id: str
    kind: str
    text: str
    file: str
    line: int
    author_ts: Optional[int] = None

    def age_days(self, now: Optional[float] = None) -> Optional[int]:
        if self.author_ts is None:
            return None
        now = time.time() if now is None else now
        return max(0, int((now - self.author_ts) // 86400))

    def to_dict(self, now: Optional[float] = None) -> Dict[str, object]:
        return {
            "id": self.id,
            "kind": self.kind,
            "text": self.text,
            "file": self.file,
            "line": self.line,
            "age_days": self.age_days(now),
        }


def make_id(file: str, kind: str, text: str, occurrence: int) -> str:
    """由内容生成稳定 id：行号变了也不会换坟。"""
    raw = f"{file}\0{kind}\0{text}\0{occurrence}".encode("utf-8")
    return hashlib.sha1(raw).hexdigest()[:10]


def _read_text(path: str) -> Optional[str]:
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return None
        with open(path, "rb") as fh:
            blob = fh.read()
    except OSError:
        return None
    if b"\0" in blob:
        return None
    return blob.decode("utf-8", "replace")


def _is_comment(line: str, start: int) -> bool:
    """判断关键词前面像不像注释：注释标记之后只隔了空白。"""
    prefix = line[:start]
    for marker in _COMMENT_MARKERS:
        index = prefix.rfind(marker)
        if index == -1:
            continue
        if prefix[index + len(marker):].strip() == "":
            return True
    return False


def _find(path: str):
    text = _read_text(path)
    if text is None:
        return []
    hits = []
    seen: Dict[tuple, int] = {}
    for lineno, line in enumerate(text.splitlines(), 1):
        match = _KIND_RE.search(line)
        if not match:
            continue
        kind = match.group(1)
        colon_after = line[match.start(1) + len(kind):match.start(1) + len(kind) + 1]
        if colon_after not in (":", "：") and not _is_comment(line, match.start(1)):
            continue
        body = match.group(2).strip().strip(_TRIM).strip()
        for tail in ("-->", "*/", '"""', "'''"):
            if body.endswith(tail):
                body = body[: -len(tail)].strip().strip(_TRIM).strip()
        key = (kind, body)
        occurrence = seen.get(key, 0)
        seen[key] = occurrence + 1
        hits.append((kind, body, lineno, occurrence))
    return hits


def scan(root: str = ".", ignore=()) -> List[Grave]:
    """扫描仓库，返回按年龄从老到新排序的坟。"""
    graves: List[Grave] = []
    patterns = [p for p in ignore if p]
    for rel in git_utils.tracked_files(root):
        if any(fnmatch.fnmatch(rel, pattern) for pattern in patterns):
            continue
        path = os.path.join(root, rel)
        if not os.path.isfile(path):
            continue
        hits = _find(path)
        if not hits:
            continue
        times = git_utils.blame_times(rel, root)
        for kind, body, lineno, occurrence in hits:
            grave = Grave(
                id=make_id(rel, kind, body, occurrence),
                kind=kind,
                text=body,
                file=rel,
                line=lineno,
            )
            grave.author_ts = times.get(lineno)
            graves.append(grave)
    graves.sort(key=_sort_key)
    return graves


def _sort_key(grave: Grave):
    age = grave.age_days()
    return (-(age if age is not None else -1), grave.file, grave.line)


def total_days(graves: List[Grave], now: Optional[float] = None) -> int:
    return sum(g.age_days(now) or 0 for g in graves)
