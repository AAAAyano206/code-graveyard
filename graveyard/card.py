"""把墓园画成一张 760×340 的 SVG 卡片。"""

from __future__ import annotations

import time
import unicodedata
from typing import Dict, List, Optional, Sequence

WIDTH = 760
HEIGHT = 340


def _esc(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _cell_width(char: str) -> int:
    if unicodedata.east_asian_width(char) in ("W", "F"):
        return 2
    return 1


def _fit(text: str, width: int) -> str:
    out = []
    used = 0
    for char in text:
        cost = _cell_width(char)
        if used + cost > width:
            out.append("…")
            break
        out.append(char)
        used += cost
    return "".join(out)


def _age_text(days: Optional[int]) -> str:
    if days is None:
        return "未下葬"
    if days == 0:
        return "今天"
    return f"{days} 天"


# TODO: 卡片上给「已安葬」的坟留一块小空地

def render_svg(
    repo: str,
    graves: Sequence[Dict[str, object]],
    buried_count: int = 0,
    now: Optional[float] = None,
) -> str:
    now = time.time() if now is None else now
    ages = []
    for grave in graves:
        days = grave.get("age_days")
        if days is None and grave.get("author_ts") is not None:
            days = max(0, int((now - float(grave["author_ts"])) // 86400))
        ages.append(days)
    total_days = sum(a for a in ages if a) or 0
    count = len(graves)
    top = list(graves)[:3]
    oldest_days = ages[0] if ages else None

    parts: List[str] = []
    add = parts.append
    add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="{_esc(repo)} 的墓园">')
    add("<defs>")
    add('<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#14111c"/>'
        '<stop offset="1" stop-color="#241b31"/></linearGradient>')
    add('<linearGradient id="stone" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#332b4a"/>'
        '<stop offset="1" stop-color="#241e33"/></linearGradient>')
    add("</defs>")
    add(f'<rect width="{WIDTH}" height="{HEIGHT}" rx="18" fill="url(#bg)"/>')
    add(f'<rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{HEIGHT - 1}" rx="17.5" '
        'fill="none" stroke="#352c49" stroke-width="1"/>')

    # 左边的墓碑
    add('<path d="M100 236 L100 158 A50 50 0 0 1 200 158 L200 236 Z" '
        'fill="url(#stone)" stroke="#4c3f6b" stroke-width="1.5"/>')
    add('<rect x="88" y="236" width="124" height="9" rx="3" fill="#1d1829" stroke="#3a3152"/>')
    add('<text x="150" y="186" text-anchor="middle" font-family="Georgia, serif" '
        'font-size="26" letter-spacing="3" fill="#dcd0f2">RIP</text>')
    add(f'<text x="150" y="212" text-anchor="middle" font-size="13" fill="#9d90bd">'
        f'{_esc(_age_text(oldest_days))}</text>')

    # 右边的文字区
    add(f'<text x="252" y="68" font-size="12" letter-spacing="3" fill="#6d6488" '
        f'font-family="ui-monospace, SFMono-Regular, Menlo, monospace">{_esc(repo)}</text>')
    add(f'<text x="250" y="120" font-size="46" font-weight="700" fill="#f4effc">'
        f'{count}</text>')
    add(f'<text x="{250 + 26 * len(str(count)) + 10}" y="118" font-size="17" fill="#b4a8cf">'
        '座待葬</text>')
    add(f'<text x="252" y="148" font-size="13" fill="#8b82a3">'
        f'累计沉睡 {total_days:,} 天'
        + (f'  ·  已安葬 {buried_count} 座' if buried_count else "")
        + '</text>')
    add('<line x1="252" y1="166" x2="710" y2="166" stroke="#2f2742" stroke-width="1"/>')

    if not top:
        add('<text x="252" y="206" font-size="15" fill="#a79bc4">墓园空空的，一条遗留注释都没有。</text>')
        add('<text x="252" y="232" font-size="13" fill="#655d7c">干净得像刚扫过地。</text>')
    else:
        for index, grave in enumerate(top):
            y = 200 + index * 34
            days = ages[index] if index < len(ages) else None
            where = f"{grave.get('file')}:{grave.get('line')}"
            add(f'<text x="252" y="{y}" font-size="13" font-weight="700" fill="#c9a7eb">'
                f'#{index + 1}</text>')
            add(f'<text x="276" y="{y}" font-size="13" fill="#9a90b4" '
                f'font-family="ui-monospace, SFMono-Regular, Menlo, monospace">'
                f'{_esc(_fit(where, 44))}</text>')
            add(f'<text x="710" y="{y}" text-anchor="end" font-size="13" fill="#e3c69a">'
                f'{_esc(_age_text(days))}</text>')
            text = str(grave.get("text") or "（没写遗言）")
            add(f'<text x="276" y="{y + 13}" font-size="12" fill="#6f6788">'
                f'{_esc(_fit(text, 70))}</text>')

        if count > len(top):
            add(f'<text x="252" y="300" font-size="12" fill="#655d7c">'
                f'+ 还有 {count - len(top)} 座，`graveyard list` 看全部</text>')

    add(f'<text x="252" y="324" font-size="12" fill="#5d5673">每一条 TODO 都在等人</text>')
    add(f'<text x="710" y="324" text-anchor="end" font-size="12" fill="#5d5673" '
        'font-family="ui-monospace, SFMono-Regular, Menlo, monospace">code-graveyard</text>')
    add("</svg>")
    return "\n".join(parts) + "\n"


def write_svg(path: str, repo: str, graves, buried_count: int = 0) -> str:
    svg = render_svg(repo, graves, buried_count=buried_count)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(svg)
    return path
