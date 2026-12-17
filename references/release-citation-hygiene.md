# 发布记录、引用与署名

## 先确定能公开写出的事实

在当前仓库根目录核对 origin、默认分支、完整 tag 列表和实际发布记录。对照所选稳定线或预览线，核实 tag、目标提交、发布日期及预发布标记。浅克隆缺 tag 或仅查 latest 无法证明没有版本。可用以下只读命令核实。

~~~sh
git remote get-url origin
repo=$(gh repo view --json nameWithOwner --jq .nameWithOwner)
gh api --paginate "repos/$repo/tags?per_page=100" --jq '.[] | [.name,.commit.sha] | @tsv'
gh api --paginate "repos/$repo/releases?per_page=100" --jq '.[] | [.tag_name,.draft,.prerelease,.published_at,.html_url] | @tsv'
~~~

- 已发布的项目在 README 里列版本、日期、用户可见变化、兼容性和限制，链接 CHANGELOG.md 及真实 Release。明确区分预发布版与稳定版。主分支版本超前时列入 Unreleased，徽章只链接存在的版本。
- 有 tag 但缺 GitHub Release 时如实写 tag，并核对该项目的实际发布渠道。无可核实发布时省略 CFF 的 version 和 date-released。无 tag 时可写 “No tagged releases yet”，链接已合并 PR 和对应提交。避免把最近提交日、今天或安装包里的候选版本当作发布事实。
- 个人主页、组织索引及未来计划页按页面用途处理。以下命令用于需要提供软件引用的项目。

## 生成与逐字核对

1. 检查仓库根目录 CITATION.cff 中的作者、标题、来源仓、项目 URL、许可及版本证据。保留作者认可的拼写和上游归属。存在 tag 时核对名称，例如 v1.2.3 对应 CFF 的 1.2.3。带组件名称的 tag 应按项目约定核对完整名称。
2. 使用本技能的 [cite.rb](../scripts/cite.rb) 生成侧栏同款文字。分隔行 `===BIBTEX===` 之前为 APA，之后为 BibTeX。各完整 README 译本在 Citation 或引用节依次使用三反引号围栏，语言分别为 `text` 和 `bibtex`。逐字保留大小写、转义、换行、空格和引用键。只翻译前后说明。尚未发布时省略版本和年月，勿补 n.d. 或占位版本。
3. 目录链接指向本页真实标题或标题紧前的显式锚点。中英混合标题可用 `<a id="citation"></a>` 和 `[Citation](#citation)`。引用节末说明 GitHub 侧栏的 Cite this repository 从 `[CITATION.cff](CITATION.cff)` 生成同样的 APA 和 BibTeX。语言跳转页只放指向完整译本的有效链接。逐个核实锚点。中英标题 `## Citation | 引用` 的默认锚点在本地检查器中为 `#citation--引用`，两侧空格各生成一个短横线。译本可用 `./README.zh-CN.md#引用` 跳到同级完整文件。发布前再到 GitHub 核实实际落点。

在目标仓库根目录运行。依赖 Python 3.10+、Ruby 和 cff gem 1.3.0，脚本仅读取输入。下方第一行适用于标准共享路径。使用隔离 HOME 或解压包时，把 skill 设为当前 SKILL.md 所在目录的绝对路径，保留原 HOME。若隔离 HOME 下找不到 cff，cite.rb 会在本次 Ruby 进程中核对同一系统账号与同版本 Ruby 的个人安装目录。设置了 GEM_HOME 或 GEM_PATH 时沿用指定环境。依赖缺失仍返回 2。

~~~sh
skill="$HOME/.agents/skills/github-portfolio-maintainer"
ruby "$skill/scripts/cite.rb" CITATION.cff
python3 -B "$skill/scripts/check_cite.py" --json .
~~~

[check_cite.py](../scripts/check_cite.py) 默认支持多个目录。带发布参数时，同一次命令的所有仓库应共享所给发布事实。可选的独立 schema 校验只调用 `cffconvert --validate -i CITATION.cff`。cffconvert 的 apalike 和 bibtex 导出有不同的姓名、URL 和引用键格式，README 沿用 ruby-cff 生成的文字。命令中的 tag 与日期仅供演示，使用时换成已核实的值。

~~~sh
python3 -B "$skill/scripts/check_cite.py" --release-tag v1.2.3 --release-date 2025-02-01 .
python3 -B "$skill/scripts/check_cite.py" --no-release .
python3 -B "$skill/scripts/check_cite.py" --json --cffconvert /absolute/path/to/cffconvert .
~~~

| 结果 | 解释 |
| --- | --- |
| 0 | 所请求的本地检查通过。未提供发布参数显示 NOT_CHECKED，未提供 cffconvert 显示 NOT_RUN。 |
| 1 | 内容不一致，例如缺标题、APA 差一格、译本错误、跳转失效或发布信息不符。 |
| 2 | 参数无效或缺少所需工具。参数错误由 argparse 写入标准错误。 |

脚本扫描根目录 README*.md，识别项目常用的英中引用标题和内联 Markdown 链接。只将 2500 字符以内、无二级及以下标题和代码围栏、含 README 本地链接的非主页文件视作跳转候选。复杂 Markdown、自定义站点路由和标签真实性需结合实际网页核查。传入的发布参数是外部核实的输入，脚本不联网，不据本地 tag 缺失推定未发布。

## 发布前后复查

- 对直接复用、依赖或设计参考分别记录上游、许可与必要的版权声明。检查 LICENSE、NOTICE 以及 CFF 许可是否相符。不要自行替缺少许可的项目指定许可。
- 如果展示 Star History，核对图表和点击链接对应同一个 owner/repo，实际解码图像，并保留可点击的文字链接。第三方服务暂不可用就记录缺口，勿虚构增长数据。
- 公开前检查文件差异、截图、图像元数据、示例和说明，排除私人路径、未公开研究材料及敏感信息。纯文档 PR 的运行文件变更应为零。核对 CI、图像、各译本锚点、署名和真实提交。除非另有授权，不创建或更改 Release、tag 或包版本。
- 合并后从默认分支回读 CFF 与各译本，另开 GitHub 的 Cite this repository 面板核对 APA 和 BibTeX，记录仓库、提交、日期与未验证事项。本地生成和网页回读分别记录。
