# GitHub Portfolio Maintainer

[English](README.md) · 简体中文 · [繁體中文](README.zh-TW.md)

让第一次打开项目的人知道该运行哪条命令、会看到什么结果。这套智能体技能提供可编辑的 GitHub 主页和 README 模板，并在本地核对链接、译本结构与引用。

[快速上手](#快速上手) · [功能](#功能) · [架构](#架构) · [引用](#引用)

[![观看双语 README 与四个合成分数的本地检查。](docs/showcase/cover.png)](docs/showcase/demo.mp4)

[观看 24 秒演示](docs/showcase/demo.mp4) · 无声 MP4，附独立字幕 [English](docs/showcase/demo.en.vtt) / [简体中文](docs/showcase/demo.zh-CN.vtt) / [繁體中文](docs/showcase/demo.zh-TW.vtt) · [文字实录](docs/showcase/session.txt)

## 快速上手

在新目录中用 Git 和 Python 3.10+ 试跑内置示例。完整测试还需要 Ruby 与 cff gem 1.3.0。若尚未安装该版本，请在自己的 Ruby 环境中运行 `gem install cff -v 1.3.0`。

```sh
git clone --branch v0.2.1 https://github.com/lzhs1995/github-portfolio-maintainer.git
cd github-portfolio-maintainer
python3 -B assets/example/mean.py
python3 -B scripts/templates.py --test
```

第一条 Python 命令输出 `N=4 mean=5`。[四个合成分数](assets/example/mean.py)相加等于 20。第二条命令通过时退出码为 0，可在 JSON 中核对以下字段。

| 字段 | 预期值 |
|---|---|
| `status` · `full` · `citations` | `PASS` |
| `output` | `N=4 mean=5` |
| `languages` | `README.md` · `README.zh-TW.md` |
| `images` | `4` |

测试对象是[双语示例](assets/example/README.md)。处理自己的项目时，可以让支持技能的智能体读取克隆目录中的 [SKILL.md](SKILL.md)，也可以直接运行脚本。可以先这样提问：“请阅读我的 README，用示例数据试跑第一条命令，列出失效链接和遗漏的依赖，保持原文件不变。”

## 功能

1. **验证首次运行结果。** 用[独立计算](assets/example/check.py)复核程序输出。
2. **核对两个译本。** 检查语言切换、本地目标、章节和图片引用。译文含义仍需人工复核。
3. **比对引用。** 将 APA 和 BibTeX 逐字对照 ruby-cff 的输出。

![本地检查显示结果、双语 README 和引用均通过。](docs/showcase/figure-1.png)

*图 1。真实终端记录的排版节选。[查看完整记录](docs/showcase/session.txt)。*

### 从八组模板中选择

| 任务 | 可编辑材料 |
|---|---|
| 介绍项目 | [01 个人主页](assets/templates/01-profile) · [02 项目 README](assets/templates/02-project) |
| 展示界面 | [03 GUI](assets/templates/03-gui) · [04 CLI](assets/templates/04-cli) |
| 解释工作原理 | [05 架构](assets/templates/05-architecture) · [06 比较](assets/templates/06-comparison) |
| 准备发布 | [07 视频](assets/templates/07-video) · [08 发布](assets/templates/08-release) |

在克隆目录中运行以下命令，读取示例并显示选用方案。按[模板指南](references/templates.md)调整内容。

```sh
python3 -B scripts/templates.py assets/example
```

## 架构

![选择器读取本地项目并返回 JSON 方案，指定输出目录后另行复制模板。](docs/showcase/figure-2.png)

*图 2。选择器读取文件名和 README 标题。若要复制所选文件，可追加 `--out ../portfolio-draft`，目标须为技能与项目之外的新目录。分享前请检查占位字段。*

本地测试覆盖内置示例文件。浏览器渲染、远端仓库状态和发布情况需要另行核实。

### 持续维护

可选的维护程序检查项目变化，在本机面板标出可能受影响的镜头。经授权后，每仓只开一份维护 PR，集中更新版本徽章和引用，由你决定是否合并。使用 Python 3.11+ 和 GitHub CLI [配置巡检和定时任务](docs/automation.md)。

~~~sh
python3 -B scripts/portfolio.py check assets/example --full
~~~

## 相关项目

**本机比较**

2026-12-18，对同一[合成示例](assets/example/mean.py)分别指定两个阶段运行[选择器](scripts/templates.py)。示例已包含引用文件，因此两种方案都选中了发布材料。

![本示例首次提交选出 2 组 6 份文件，完整展示选出 5 组 12 份文件。](docs/showcase/figure-3.png)

*图 3。将下列选项之一加在选择命令末尾。数量随项目内容变化。*

| 选项 | 选中的组 | 文件数 |
|---|---|---|
| `--stage first` | `project` · `release` | 6 |
| `--stage full` | `project` · `cli` · `architecture` · `comparison` · `release` | 12 |

## 更新日志

[v0.2.1 · 版本说明](CHANGELOG.md)

## 引用

GitHub 的两种引用格式均来自 [CITATION.cff](CITATION.cff)。

```text
Lu, R. (2026). GitHub Portfolio Maintainer (Version 0.2.1) [Computer software]. https://github.com/lzhs1995/github-portfolio-maintainer
```

```bibtex
@software{Lu_GitHub_Portfolio_Maintainer_2026,
author = {Lu, Ruipeng},
license = {MIT},
month = dec,
title = {{GitHub Portfolio Maintainer}},
url = {https://github.com/lzhs1995/github-portfolio-maintainer},
version = {0.2.1},
year = {2026}
}
```

## Star 历史

可在[仓库的 Star 页面](https://github.com/lzhs1995/github-portfolio-maintainer/stargazers)查看当前记录。

## 许可证

[MIT](LICENSE) · [NOTICE](NOTICE)
