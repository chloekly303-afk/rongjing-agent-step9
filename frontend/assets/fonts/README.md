# 本地字体资产

本目录全部字体离线随包提供，不依赖 CDN / 系统字体。

| 字体 | 文件 | 用途 | 许可 |
| --- | --- | --- | --- |
| Instrument Serif | instrument-serif-latin-400-normal.woff2 / italic.woff2 | 英文大标题、衬线强调、数字 | SIL OFL 1.1（`vendor/licenses/instrument-serif-OFL.txt`） |
| Manrope | manrope-latin-wght-normal.woff2 | 拉丁文 UI、英文正文与按钮 | SIL OFL 1.1（`vendor/licenses/manrope-OFL.txt`） |
| IBM Plex Mono | ibm-plex-mono-latin-400 / 500-normal.woff2 | 代码、数据、标签与编号 | SIL OFL 1.1（`vendor/licenses/ibm-plex-mono-OFL.txt`） |
| Noto Sans SC（子集） | noto-sans-sc-ui-subset.woff2 | 中文 UI 正文、表单、说明与标签 | SIL OFL 1.1（`vendor/licenses/noto-sans-sc-OFL.txt`） |
| Noto Serif SC（子集） | noto-serif-sc-display-subset.woff2 | 中文标题与编辑型大字 | SIL OFL 1.1（`vendor/licenses/noto-serif-sc-OFL.txt`） |

Noto 子集由系统 Noto Sans SC / Noto Serif SC 可变字体使用 fonttools 生成，覆盖项目全部中文用字 + GB2312 一级常用汉字（3755 字）+ 常用标点；未包含的生僻字按 `--ui` / `--display-cn` 栈回退到系统 Noto / 思源 / 苹方 / 微软雅黑。字体子集只为本地排版稳定性，不改变原文与数据。

字体栈（见 `frontend/pages.css`）：

- `--display`: Instrument Serif → Noto Serif SC Local → 系统中文宋体
- `--display-cn`: Noto Serif SC Local → Noto / 思源宋体 → 系统宋体
- `--ui`: Manrope → Noto Sans SC Local → Noto / 苹方 / 微软雅黑
- `--mono`: IBM Plex Mono → Noto Sans SC Local → 系统等宽
