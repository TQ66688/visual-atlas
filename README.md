# Visual Atlas · 视觉图鉴

给 Codex 的视觉创作技能。输入一个题目，先用图例比较几个方向，选定后再做海报、图像提示词、界面方案或短片分镜。

**146 幅图例 · 17 组主题 · 中英文检索 · 离线风格选择页**

https://github.com/user-attachments/assets/410655a7-e3de-429d-91a0-3faa3c18e8de

[下载 1080p 完整影片 · 01:18](https://github.com/TQ66688/visual-atlas/releases/download/v1.0.0/visual-atlas.mp4) · [浏览 146 个图例](references/index.md) · [下载 Skill](https://github.com/TQ66688/visual-atlas/releases/latest/download/visual-atlas.zip)

## 同一副耳机，三种视觉方向

| [江南园林](assets/plates/V04-07.webp) | [极简主义建筑](assets/plates/V06-08.webp) | [液态金属](assets/plates/V12-03.webp) |
|:---|:---|:---|
| ![石桥和水面倒影](assets/plates/V04-07.webp) | ![白墙切出蓝天](assets/plates/V06-08.webp) | ![镜面曲面拉出一滴银色液体](assets/plates/V12-03.webp) |
| **A**　耳机和倒影围出静水，雨点只落在外圈。 | **B**　窄墙开一道光缝，耳机在干燥的亮面上。 | **C**　雨线接近耳罩时向两侧分流，弯成银色外壳。 |

[查看风格取舍练习](references/decisions.md) · [编排与运镜](references/editing.md)

## 安装

将仓库放在 Codex 用户技能目录下。macOS 或 Linux 可运行以下命令。

```sh
git clone https://github.com/TQ66688/visual-atlas.git "${CODEX_HOME:-$HOME/.codex}/skills/visual-atlas"
```

也可以下载上方安装包，解压后把整个 `visual-atlas` 文件夹放进技能目录。确认文件路径为 `~/.codex/skills/visual-atlas/SKILL.md`。设置了 `CODEX_HOME` 时使用该目录下的 `skills` 文件夹。已有同名目录时先备份，避免覆盖个人修改。

## 试一次

在新的 Codex 对话里输入下面这句话。

> 用 $visual-atlas 为降噪耳机做一张 4∶5 竖版海报，标题是「把雨声关在外面」。请给三个带图的方向，等我选好再制作。

如果候选如上表，回复 **A+C，色温暖一点**，即可让 A 控制倒影构图，C 只改变头梁的高光。也可以直接说 **换一组**、**B 和 C 各做一张**，或 **你定，直接做**。

带图选择页支持 2–5 项、单选、主辅互换和复制完整指令。网页在本地打开，选择不会自动发送。回到对话回复字母或粘贴复制的指令即可。

## 独立使用工具

在仓库根目录运行。工具使用 Python 3.9+ 标准库，可以离线工作。生成图片或渲染视频需要当前环境提供相应工具。

```sh
# 查找包含两个线索的案例
python3 scripts/find.py '温柔 不对劲'

# 比较不同方向，或按组查看
python3 scripts/find.py '江南园林|Minimalist Architecture|Liquid Metal'
python3 scripts/find.py -e V10 --json

# 将八张设计卡按 18 秒、24 fps 编成剪辑表
python3 scripts/timing.py V12 --seconds 18 --fps 24 --reveal
```

要生成可点击的网页，请按照 [选择页示例](references/choose.md) 传入创作需求、候选编号、画面构想和理由。脚本将所选图片直接嵌入 HTML，方便单文件分享。请先检查需求中是否有不适合分享的信息。

## 资料和贡献

- [SKILL.md](SKILL.md) 说明如何推荐风格、处理选择与混搭。
- [案例数据](references/catalog.jsonl) 每行一条。按 `id` 关联 `assets/plates/<ID>.webp`，`seen` 记录画面线索，`use` 提供制作动作，`avoid` 指出易混点。
- 图例为 AI 生成的视觉练习。画家、建筑与地域名称用于检索和比较，图例不能当作艺术家原作或历史资料。
- 欢迎通过 Issue 或 Pull Request 提交改进。修改后可运行 `python3 -B -m unittest discover -s tests -v` 检查图文对应、检索、选项与时序。

## English quick start

Visual Atlas is a Codex skill for visual direction. Compare 146 illustrated studies across 17 themes, pick a primary style, and optionally borrow one trait from a second choice. The guide and notes are in Chinese, with English names and search terms.

Clone the repository into your Codex skills directory as `visual-atlas`. In a new conversation, try “Use $visual-atlas to suggest three illustrated directions for a quiet night train poster. Wait for my choice.” The offline Python tools support catalog search, a self-contained HTML picker and frame-accurate cut lists. Media generation depends on the tools available in your session.

[MIT License](LICENSE)
