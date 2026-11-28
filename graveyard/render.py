"""终端里的墓园。"""

from __future__ import annotations

import os
import sys
from typing import List, Optional

from .scan import Grave

RESET = "\x1b[0m"
DIM = "\x1b[2m"
BOLD = "\x1b[1m"
PURPLE = "\x1b[35m"
AMBER = "\x1b[33m"
GREY = "\x1b[90m"

# TODO: 让墓碑字符画可选，想给 iOS 项目摆 iPhone 形状的
TOMBSTONE = [
    "        ________",
    "       /        \\",
    "      |   RIP    |",
    "      |__________|",
    "         ||  ||",
]


def color_enabled(stream=sys.stdout, no_color: bool = False) -> bool:
    if no_color or os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    try:
        return bool(stream.isatty())
    except (AttributeError, ValueError):
        return False


class Painter:
    def __init__(self, enabled: bool):
        self.enabled = enabled

    def __call__(self, code: str, text: str) -> str:
        if not self.enabled:
            return text
        return f"{code}{text}{RESET}"


def _age_text(days: Optional[int]) -> str:
    if days is None:
        return "尚未下葬"
    if days == 0:
        return "今天"
    return f"{days} 天"


def _when_text(days: Optional[int]) -> str:
    if days is None:
        return "刚挖好，还没埋"
    if days < 30:
        return f"才 {days} 天，还新鲜"
    if days < 180:
        return f"躺了 {days} 天，开始长草"
    if days < 365:
        return f"{days} 天没人管，坟头草很高了"
    years = days // 365
    return f"{days} 天（{years} 年了），属于古董"


def render_status(
    graves: List[Grave],
    buried_count: int = 0,
    repo_name: str = "",
    no_color: bool = False,
    limit: int = 5,
) -> str:
    paint = Painter(color_enabled(no_color=no_color))
    lines: List[str] = []
    for art in TOMBSTONE:
        lines.append(paint(GREY, art))
    lines.append("")

    if not graves:
        lines.append(paint(BOLD, "墓园空空的。"))
        lines.append(paint(DIM, "这个仓库很干净，一条遗留注释都没有喵 🍃"))
        if buried_count:
            lines.append(paint(DIM, f"（已经安葬了 {buried_count} 座坟）"))
        return "\n".join(lines)

    days = sum(g.age_days() or 0 for g in graves)
    title = repo_name or "这个仓库"
    lines.append(
        paint(BOLD, title)
        + paint(DIM, " · ")
        + paint(AMBER, f"{len(graves)} 座待葬")
        + paint(DIM, " · 累计沉睡 ")
        + paint(AMBER, f"{days:,} 天")
        + (paint(DIM, f" · 已安葬 {buried_count} 座") if buried_count else "")
    )
    lines.append("")

    oldest = graves[0]
    lines.append(
        paint(PURPLE, f"最老的 #{1}  ")
        + paint(DIM, f"{oldest.file}:{oldest.line}")
        + paint(DIM, "  ")
        + paint(AMBER, _age_text(oldest.age_days()))
    )
    lines.append("  " + paint(BOLD, f"{oldest.kind}: {oldest.text or '（没写遗言）'}"))
    lines.append("  " + paint(DIM, _when_text(oldest.age_days())))
    lines.append("")

    rest = graves[1:limit]
    if rest:
        lines.append(paint(DIM, f"还有 {len(graves) - 1} 座："))
        for index, grave in enumerate(rest, 2):
            lines.append(
                "  "
                + paint(PURPLE, f"#{index}")
                + " "
                + paint(DIM, f"{grave.file}:{grave.line}")
                + "  "
                + paint(AMBER, _age_text(grave.age_days()))
                + "  "
                + f"{grave.kind}: {grave.text}"
            )
        lines.append("")
    lines.append(paint(DIM, "安葬一条：graveyard bury <编号> ｜ 全部：graveyard list"))
    return "\n".join(lines)


def render_list(graves: List[Grave], no_color: bool = False) -> str:
    paint = Painter(color_enabled(no_color=no_color))
    if not graves:
        return paint(DIM, "墓园空空的。")
    width = max(len(f"{g.file}:{g.line}") for g in graves)
    lines = []
    for index, grave in enumerate(graves, 1):
        where = f"{grave.file}:{grave.line}"
        lines.append(
            paint(PURPLE, f"#{index:<3}")
            + " "
            + where.ljust(width)
            + "  "
            + paint(AMBER, _age_text(grave.age_days()).rjust(8))
            + "  "
            + f"{grave.kind}: {grave.text}"
        )
    return "\n".join(lines)
