<div align="center">

# 🪦 code-graveyard

**每一条 TODO 都在等人。**

把仓库里睡着的 `TODO` / `FIXME` / `HACK` 全挖出来，用 `git blame` 算出它们躺了多久，排成一片墓园。

越老的坟越靠前，最老的那条封为「镇墓之宝」。

[![test](https://github.com/AAAAyano206/code-graveyard/actions/workflows/test.yml/badge.svg)](https://github.com/AAAAyano206/code-graveyard/actions/workflows/test.yml)
[![release](https://img.shields.io/github/v/release/AAAAyano206/code-graveyard?label=release&color=ff69b4)](https://github.com/AAAAyano206/code-graveyard/releases)
[![graveyard card](https://github.com/AAAAyano206/code-graveyard/actions/workflows/graveyard-card.yml/badge.svg)](https://github.com/AAAAyano206/code-graveyard/actions/workflows/graveyard-card.yml)

![graveyard card](graveyard.svg)

</div>

## 它长什么样

在仓库里敲 `graveyard`：

```text
        ________
       /        \
      |   RIP    |
      |__________|
         ||  ||

graveyard-demo · 5 座待葬 · 累计沉睡 9,093 天

最老的 #1  src/render.py:2  2825 天
  TODO: 支持暗色主题
  2825 天（7 年了），属于古董

还有 4 座：
  #2 src/api.py:2  2330 天  FIXME: 这里没有处理超时
  #3 src/legacy.py:1  1773 天  HACK: 先这么写，等有空再说
  #4 src/legacy.py:4  1773 天  TODO: 删掉这个文件
  #5 README.md:3  392 天  TODO: 补一张截图

安葬一条：graveyard bury <编号> ｜ 全部：graveyard list
```

`graveyard list` 是紧凑清单，`graveyard json` 给脚本用，`graveyard card` 画一张能贴 README 的 SVG。

## 安装

```bash
pipx install git+https://github.com/AAAAyano206/code-graveyard
# 或者
uv tool install git+https://github.com/AAAAyano206/code-graveyard
```

只依赖 Python 3.9+ 和 git，没有第三方运行时依赖。

## 命令

| 命令 | 做什么 |
| --- | --- |
| `graveyard` / `graveyard status` | 打印墓园，最老的坟在最前面 |
| `graveyard list [--kind TODO FIXME] [--all]` | 紧凑清单；`--all` 连已安葬的一起列 |
| `graveyard bury <编号或 id>` | 安葬一条，从此它不再出现在墓园里 |
| `graveyard resurrect <编号或 id>` | 反悔了，把它挖回来 |
| `graveyard json [--pretty]` | 整座墓园的 JSON |
| `graveyard card [-o graveyard.svg]` | 生成 760×340 的 SVG 卡片 |
| `graveyard init [--hook] [--ignore GLOB]` | 开张 `.graveyard/`，可选装钩子、跳过某些文件 |
| `graveyard hook [--uninstall]` | 手动装卸钩子 |

全局参数 `--repo <路径>` 可以指向任意仓库，`--no-color` 关掉颜色（也尊重 `NO_COLOR`）。

## 它是怎么算的

| 部分 | 规则 |
| --- | --- |
| 找坟 | 扫描 `git ls-files` 里所有文本文件，挑出 `TODO` / `FIXME` / `HACK` / `XXX` / `BUG` / `WTF` |
| 算年龄 | 对含有关键词的文件跑一次 `git blame --line-porcelain`，取那一行的 `author-time`；没提交过的行显示「尚未下葬」 |
| 排序 | 年龄从大到小；年龄相同按文件、行号 |
| 编号 | 每次显示时按当前顺序给 `#1 #2 …`，安葬时请用 `#编号` 或 id |
| id | 由「文件 + 关键词 + 内容 + 第几次出现」哈希而来，挪了行号也不会换坟 |
| 安葬 | 记在 `.graveyard/graveyard.json`，建议随仓库提交，这样换台机器还记得哪些埋过 |

只认像注释的关键词（前面是 `#`、`//`、`/*` 这类标记，或关键词紧跟冒号），所以文档正文里提到的关键词不会变成坟。
跳过二进制文件（含 `\0`）和大于 512KB 的文件；不改你的代码，只读 git。

`.graveyard/graveyard.json` 里的 `ignore` 支持 glob，比如这个仓库自己就写了 `"*.md"` 和 `"tests/*"` —— 文档和测试夹具里的关键词不算数。

## 自动更新卡片

仓库自带 [`.github/workflows/graveyard-card.yml`](.github/workflows/graveyard-card.yml)：每次 push 到 `main`、以及每天 0 点，Action 会重新扫一遍仓库、重画 `graveyard.svg` 并提交回去（带 `[skip ci]`，不会自己触发自己）。

想给自己仓库也来一张，把那个 workflow 拷过去就行，记得在 **Settings → Actions → General** 里允许 *Read and write permissions*。

## 隐私

- 全部在本地跑，不联网
- 只读 git 元数据和被跟踪的文件内容
- 不上传任何东西；`.graveyard/graveyard.json` 里只有文件名、关键词和一句注释

## 发版

1. 改 `pyproject.toml` 和包里 `__init__.py` 的版本号，在 `CHANGELOG.md` 顶部补一段 `## v0.2.0`
2. `git tag -a v0.2.0 -m "v0.2.0" && git push origin v0.2.0`
3. `release` 工作流会自动跑测试、构建 wheel/sdist，并按 CHANGELOG 生成中文 Release

要重发已有版本，就在 Actions 里手动跑 `release`、填上 tag——会更新那次 Release 的说明和附件。

## 开发

```text
graveyard/
  cli.py        命令行与子命令
  scan.py       找 TODO + 用 blame 算年龄
  git_utils.py  git ls-files / blame 的最小封装
  state.py      .graveyard/graveyard.json 读写
  render.py     终端里的墓园
  card.py       760×340 SVG 卡片
tests/          pytest，21 项
```

```bash
git clone https://github.com/AAAAyano206/code-graveyard
cd code-graveyard
python -m venv .venv && .venv/bin/pip install -e . pytest
.venv/bin/pytest -q
```

## License

MIT
