# Changelog

## v0.1.0 — 2026-11-28

第一个版本。

- 扫描注释里的 TODO / FIXME / HACK / XXX / BUG / WTF，用 `git blame` 算出埋了多久
- 只认注释上下文，README、文档里的关键词不会误报
- `graveyard bury` / `resurrect` 安葬与复活，快照存 `.graveyard/graveyard.json`
- 终端墓碑列表 + SVG 墓园卡片，Action 自动更新
