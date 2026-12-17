# 四筆合成分數的平均數

[English](README.md) · 繁體中文 · [快速開始](#快速開始) · [驗證](#驗證) · [引用](#引用)

先手算平均數，再用 Python 核對。只需安裝 Python。

![2、4、6、8 的平均數是 5。](assets/result.svg)

四筆分數相加得到 20，除以 4 得到 5。

## 功能

1. **執行程式。** 在範例目錄中執行下方指令。
2. **解讀輸出。** N 是分數筆數，第二欄是算術平均數。

![執行 python3 mean.py 後印出 N=4 mean=5。](assets/figure-1.svg)

*圖 1．指令和實測輸出的排版示意圖，資料為合成分數。*

## 架構

![Python 程式讀取四個常數並將一行文字寫到標準輸出。](assets/figure-2.svg)

程式呼叫 statistics.mean 計算平均數，再用 len 取得筆數。資料都留在同一個程序中。

## 快速開始

使用 Python 3.10 或更新版本，在下列檔案所在的目錄開啟終端機。 [mean.py](mean.py)

```sh
python3 mean.py
```

```text
N=4 mean=5
```

程式的結束碼為 0。

## 使用限制

分數固定寫在原始碼中，沒有讀取調查資料，也不接受外部檔案。

## 驗證

```sh
python3 check.py
```

預期顯示 PASS N=4 mean=5 且結束碼為 0。[檢查程式](check.py) 使用加總與除法另行核對。

## 相關專案

**本機比較**

![平均數函式和直接計算使用相同的四筆分數，結果都是 5。](assets/figure-3.svg)

2026-12-18 使用同一組合成分數 2、4、6、8 執行兩支程式。檢查程式另行算出預期輸出，再核對主程式的輸出與結束碼。

| 原始碼 | 方法 | 結果 |
|---|---|---|
| [mean.py](mean.py) | 呼叫 `statistics.mean` | `N=4 mean=5` |
| [check.py](check.py) | 總分除以筆數，即 20 ÷ 4 | `PASS N=4 mean=5` |

## 變更紀錄

[變更紀錄](CHANGELOG.md) · 本練習未獨立發行。

## 引用

[CITATION.cff](CITATION.cff) · 作者為虛構名稱。

### APA

```text
Example Research Group. Mean of four synthetic scores [Computer software]
```

### BibTeX

```bibtex
@software{Example_Research_Group_Mean_of_four,
author = {{Example Research Group}},
title = {{Mean of four synthetic scores}}
}
```

## Star 歷史

本練習沒有獨立的 GitHub 儲存庫或星標紀錄。

## 授權

重用條款請參閱發行套件的授權文件。 [範例說明](NOTICE.md)
