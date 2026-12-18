# GitHub Portfolio Maintainer

[English](README.md) · [简体中文](README.zh-CN.md) · 繁體中文

讓第一次開啟專案的人知道該執行哪條指令、會看到什麼結果。這套代理技能提供可編輯的 GitHub 首頁和 README 範本，並在本機核對連結、譯本結構與引用。

[快速開始](#快速開始) · [功能](#功能) · [架構](#架構) · [引用](#引用)

[![觀看雙語 README 與四個合成分數的本機檢查。](docs/showcase/cover.png)](docs/showcase/demo.mp4)

[觀看 24 秒示範](docs/showcase/demo.mp4) · 無聲 MP4，附獨立字幕 [English](docs/showcase/demo.en.vtt) / [简体中文](docs/showcase/demo.zh-CN.vtt) / [繁體中文](docs/showcase/demo.zh-TW.vtt) · [文字實錄](docs/showcase/session.txt)

## 快速開始

在新目錄中用 Git 和 Python 3.10+ 試跑內建範例。完整測試還需要 Ruby 與 cff gem 1.3.0。若尚未安裝該版本，請在自己的 Ruby 環境中執行 `gem install cff -v 1.3.0`。

```sh
git clone --branch v0.2.1 https://github.com/lzhs1995/github-portfolio-maintainer.git
cd github-portfolio-maintainer
python3 -B assets/example/mean.py
python3 -B scripts/templates.py --test
```

第一條 Python 指令輸出 `N=4 mean=5`。[四個合成分數](assets/example/mean.py)相加等於 20。第二條指令通過時結束碼為 0，可在 JSON 中核對以下欄位。

| 欄位 | 預期值 |
|---|---|
| `status` · `full` · `citations` | `PASS` |
| `output` | `N=4 mean=5` |
| `languages` | `README.md` · `README.zh-TW.md` |
| `images` | `4` |

測試對象是[雙語範例](assets/example/README.md)。處理自己的專案時，可以讓支援技能的代理讀取複製目錄中的 [SKILL.md](SKILL.md)，也可以直接執行腳本。可以先這樣提問：「請閱讀我的 README，用範例資料試跑第一條指令，列出失效連結和遺漏的相依套件，保持原檔不變。」

## 功能

1. **驗證首次執行結果。** 用[獨立計算](assets/example/check.py)複核程式輸出。
2. **核對兩個譯本。** 檢查語言切換、本機目標、章節與圖片引用。譯文含義仍需人工複核。
3. **比對引用。** 將 APA 與 BibTeX 逐字對照 ruby-cff 的輸出。

![本機檢查顯示結果、雙語 README 和引用均通過。](docs/showcase/figure-1.png)

*圖 1。真實終端記錄的排版節選。[查看完整記錄](docs/showcase/session.txt)。*

### 從八組範本中選擇

| 任務 | 可編輯素材 |
|---|---|
| 介紹專案 | [01 個人首頁](assets/templates/01-profile) · [02 專案 README](assets/templates/02-project) |
| 展示介面 | [03 GUI](assets/templates/03-gui) · [04 CLI](assets/templates/04-cli) |
| 解釋運作方式 | [05 架構](assets/templates/05-architecture) · [06 比較](assets/templates/06-comparison) |
| 準備發布 | [07 影片](assets/templates/07-video) · [08 發布](assets/templates/08-release) |

在複製目錄中執行以下指令，讀取範例並顯示選用方案。依[範本指南](references/templates.md)調整內容。

```sh
python3 -B scripts/templates.py assets/example
```

## 架構

![選擇器讀取本機專案並傳回 JSON 方案，指定輸出目錄後另行複製範本。](docs/showcase/figure-2.png)

*圖 2。選擇器讀取檔名和 README 標題。若要複製所選檔案，可附加 `--out ../portfolio-draft`，目標須為技能與專案之外的新目錄。分享前請檢查占位欄位。*

本機測試涵蓋內建範例檔案。瀏覽器渲染、遠端存放庫狀態與發布情況需要另行核實。

### 持續維護

選用的維護程式檢查專案變化，在本機面板標出可能受影響的鏡頭。經授權後，每個專案只開一份維護 PR，集中更新版本徽章和引用，由你決定是否合併。使用 Python 3.11+ 和 GitHub CLI [設定巡檢和排程](docs/automation.md)。

~~~sh
python3 -B scripts/portfolio.py check assets/example --full
~~~

## 相關專案

**本機比較**

2026-12-18，對同一[合成範例](assets/example/mean.py)分別指定兩個階段執行[選擇器](scripts/templates.py)。範例已有引用檔案，因此兩種方案皆選入發布素材。

![本範例首次提交選出 2 組 6 份檔案，完整展示選出 5 組 12 份檔案。](docs/showcase/figure-3.png)

*圖 3。將下列選項之一加在選擇指令末尾。數量隨專案內容變化。*

| 選項 | 選中的組別 | 檔案數 |
|---|---|---|
| `--stage first` | `project` · `release` | 6 |
| `--stage full` | `project` · `cli` · `architecture` · `comparison` · `release` | 12 |

## 更新紀錄

[v0.2.1 · 版本說明](CHANGELOG.md)

## 引用

GitHub 的兩種引用格式均來自 [CITATION.cff](CITATION.cff)。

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

## Star 歷史

可在[專案的 Star 頁面](https://github.com/lzhs1995/github-portfolio-maintainer/stargazers)查看目前紀錄。

## 授權條款

[MIT](LICENSE) · [NOTICE](NOTICE)
