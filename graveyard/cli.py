"""命令行入口：graveyard。"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from typing import Dict, List, Optional

from . import __version__, card, git_utils, render, scan, state

HOOK_MARKER = "code-graveyard post-commit hook"

HOOK_SCRIPT = """#!/bin/sh
# {marker}
[ -n "$GRAVEYARD_DISABLE" ] && exit 0
command -v graveyard >/dev/null 2>&1 || exit 0
graveyard note || true
""".format(marker=HOOK_MARKER)


class GraveyardError(RuntimeError):
    """给用户看的错误。"""


def _repo_root(path: str) -> str:
    return git_utils._run(["rev-parse", "--show-toplevel"], path).strip()


def _scan(root: str):
    data = state.load(root)
    buried = data["buried"]
    graves = scan.scan(root, ignore=data.get("ignore", ()))
    yard = [g for g in graves if g.id not in buried]
    return yard, buried, data


def _resolve(yard: List[scan.Grave], buried: Dict[str, dict], target: str) -> scan.Grave:
    text = target.strip()
    if text.startswith("#"):
        text = text[1:]
    if text.isdigit():
        index = int(text)
        if 1 <= index <= len(yard):
            return yard[index - 1]
        for grave in yard:
            if grave.id == text:
                return grave
        raise GraveyardError(f"没有 #{text} 号坟，先 `graveyard list` 看看")
    for grave in yard:
        if grave.id == text or grave.id.startswith(text):
            return grave
    raise GraveyardError(f"找不到 id 为 {target} 的坟")


# ---------------------------------------------------------------- commands


def cmd_status(args) -> int:
    root = _repo_root(args.repo)
    yard, buried, _ = _scan(root)
    print(
        render.render_status(
            yard,
            buried_count=len(buried),
            repo_name=os.path.basename(root.rstrip(os.sep)) or root,
            no_color=args.no_color,
        )
    )
    return 0


def cmd_list(args) -> int:
    root = _repo_root(args.repo)
    yard, buried, _ = _scan(root)
    graves = list(yard)
    if args.all:
        for grave_id, meta in buried.items():
            graves.append(
                scan.Grave(
                    id=grave_id,
                    kind=str(meta.get("kind", "TODO")),
                    text=str(meta.get("text", "")),
                    file=str(meta.get("file", "")),
                    line=int(meta.get("line", 0) or 0),
                )
            )
    if args.kind:
        kinds = {k.upper() for k in args.kind}
        graves = [g for g in graves if g.kind.upper() in kinds]
    if args.json:
        payload = {
            "repo": os.path.basename(root.rstrip(os.sep)) or root,
            "graves": [g.to_dict() for g in graves],
            "buried": buried,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    print(render.render_list(graves, no_color=args.no_color))
    return 0


# TODO: bury 支持一次安葬多条，省得一条条点

def cmd_bury(args) -> int:
    root = _repo_root(args.repo)
    yard, buried, data = _scan(root)
    grave = _resolve(yard, buried, args.target)
    buried[grave.id] = {
        "kind": grave.kind,
        "text": grave.text,
        "file": grave.file,
        "line": grave.line,
        "age_days": grave.age_days(),
        "buried_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
    }
    path = state.save(root, data)
    print(f"⚰️  已安葬 {grave.file}:{grave.line} —— {grave.kind}: {grave.text or '（没写遗言）'}")
    print(f"   记在 {os.path.relpath(path, root)}，记得也把代码里那行注释删掉喵")
    return 0


def cmd_resurrect(args) -> int:
    root = _repo_root(args.repo)
    _, buried, data = _scan(root)
    if not buried:
        raise GraveyardError("墓园里没有安葬记录")
    ordered = sorted(buried.items(), key=lambda kv: str(kv[1].get("buried_at", "")))
    text = args.target.strip().lstrip("#")
    if text.isdigit():
        index = int(text)
        if not 1 <= index <= len(ordered):
            raise GraveyardError(f"已安葬的只有 {len(ordered)} 座，没有第 {index} 座")
        grave_id, gone = ordered[index - 1]
    else:
        matches = [(key, meta) for key, meta in ordered if key == text or key.startswith(text)]
        if not matches:
            raise GraveyardError(f"没有找到被安葬的 {args.target}")
        grave_id, gone = matches[0]
    buried.pop(grave_id)
    state.save(root, data)
    print(f"🌱 已掘出 {gone.get('file')}:{gone.get('line')} —— {gone.get('kind')}: {gone.get('text')}")
    return 0


def cmd_json(args) -> int:
    root = _repo_root(args.repo)
    yard, buried, _ = _scan(root)
    payload = {
        "repo": os.path.basename(root.rstrip(os.sep)) or root,
        "count": len(yard),
        "total_days": sum(g.age_days() or 0 for g in yard),
        "buried_count": len(buried),
        "graves": [g.to_dict() for g in yard],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2 if args.pretty else None))
    return 0


def cmd_card(args) -> int:
    root = _repo_root(args.repo)
    yard, buried, _ = _scan(root)
    name = os.path.basename(root.rstrip(os.sep)) or root
    output = args.output or os.path.join(root, "graveyard.svg")
    if not os.path.isabs(output):
        output = os.path.join(root, output)
    card.write_svg(output, name, [g.to_dict() for g in yard], buried_count=len(buried))
    print(f"🪦 卡片已生成：{os.path.relpath(output, root)}")
    return 0


def cmd_note(args) -> int:
    root = _repo_root(args.repo)
    yard, _, _ = _scan(root)
    if not yard:
        print("🪦 墓园空空的，很干净。")
        return 0
    oldest = yard[0]
    days = oldest.age_days()
    print(f"🪦 墓园：{len(yard)} 座待葬，最老的 {oldest.file}:{oldest.line} 躺了 {days} 天")
    return 0


def cmd_init(args) -> int:
    root = _repo_root(args.repo)
    data = state.load(root)
    added = []
    for pattern in args.ignore or []:
        if pattern not in data["ignore"]:
            data["ignore"].append(pattern)
            added.append(pattern)
    path = state.save(root, data)
    print(f"🪦 墓园已开张：{os.path.relpath(path, root)}")
    if added:
        print(f"   跳过这些路径：{' '.join(added)}")
    if args.hook:
        _install_hook(root)
    return 0


def cmd_hook(args) -> int:
    root = _repo_root(args.repo)
    if args.uninstall:
        _uninstall_hook(root)
    else:
        _install_hook(root)
    return 0


def _hook_path(root: str) -> str:
    return os.path.join(root, ".git", "hooks", "post-commit")


def _install_hook(root: str) -> None:
    path = _hook_path(root)
    if not os.path.isdir(os.path.dirname(path)):
        raise GraveyardError("这个仓库没有 .git/hooks 目录")
    if os.path.exists(path):
        with open(path, encoding="utf-8", errors="replace") as fh:
            existing = fh.read()
        if HOOK_MARKER not in existing:
            backup = path + ".graveyard.bak"
            os.replace(path, backup)
            print(f"⚠️  原有 post-commit 已备份到 {os.path.basename(backup)}")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(HOOK_SCRIPT)
    os.chmod(path, 0o755)
    print(f"🪝 已装好 post-commit 钩子（GRAVEYARD_DISABLE=1 可临时关掉）")


def _uninstall_hook(root: str) -> None:
    path = _hook_path(root)
    if not os.path.exists(path):
        print("没有装过钩子。")
        return
    with open(path, encoding="utf-8", errors="replace") as fh:
        content = fh.read()
    if HOOK_MARKER not in content:
        raise GraveyardError("这个 post-commit 不是咱装的，不动它")
    os.remove(path)
    backup = path + ".graveyard.bak"
    if os.path.exists(backup):
        os.replace(backup, path)
        print("🪝 钩子已卸下，原来的钩子放回去了")
    else:
        print("🪝 钩子已卸下")


# ---------------------------------------------------------------- parser


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="graveyard",
        description="把仓库里睡着的 TODO 排成一片墓园 🪦",
    )
    parser.add_argument("--repo", default=".", help="仓库路径（默认当前目录）")
    parser.add_argument("--no-color", action="store_true", help="不要颜色")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--repo", default=argparse.SUPPRESS, help="仓库路径（默认当前目录）")
    common.add_argument("--no-color", action="store_true", default=argparse.SUPPRESS, help="不要颜色")
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("status", parents=[common], help="看一眼墓园（默认）")

    lst = sub.add_parser("list", parents=[common], help="列出所有坟")
    lst.add_argument("--kind", nargs="+", metavar="KIND", help="只看某几种：TODO FIXME ...")
    lst.add_argument("--all", action="store_true", help="连已安葬的一起列")
    lst.add_argument("--json", action="store_true", help="输出 JSON")

    bury = sub.add_parser("bury", parents=[common], help="安葬一条（从墓园里移除）")
    bury.add_argument("target", help="编号（如 #3）或 id")

    rise = sub.add_parser("resurrect", parents=[common], help="把安葬的挖回来")
    rise.add_argument("target", help="编号或 id")

    js = sub.add_parser("json", parents=[common], help="输出整座墓园的 JSON")
    js.add_argument("--pretty", action="store_true", help="缩进输出")

    cd = sub.add_parser("card", parents=[common], help="生成 SVG 卡片")
    cd.add_argument("-o", "--output", help="输出路径（默认 graveyard.svg）")

    ini = sub.add_parser("init", parents=[common], help="开张：创建 .graveyard/，可选装钩子")
    ini.add_argument("--hook", action="store_true", help="装 post-commit 钩子")
    ini.add_argument("--ignore", action="append", metavar="GLOB", help="跳过匹配的文件（可多次）")

    hook = sub.add_parser("hook", parents=[common], help="安装 / 卸载 post-commit 钩子")
    hook.add_argument("--uninstall", action="store_true", help="卸载钩子")

    sub.add_parser("note", parents=[common], help="提交后的一行提醒（给钩子用）")
    return parser


HANDLERS = {
    "status": cmd_status,
    "list": cmd_list,
    "bury": cmd_bury,
    "resurrect": cmd_resurrect,
    "json": cmd_json,
    "card": cmd_card,
    "init": cmd_init,
    "hook": cmd_hook,
    "note": cmd_note,
}


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.cmd is None:
        args.cmd = "status"
    handler = HANDLERS.get(args.cmd)
    if handler is None:
        parser.print_help()
        return 2
    try:
        return handler(args)
    except git_utils.GitError as exc:
        print(f"✗ {exc}", file=sys.stderr)
        return 2
    except GraveyardError as exc:
        print(f"✗ {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
