# Editable templates · 可編輯範本

Start with what a visitor can do. Choose the smallest supported set. Copy only the parts you need to a new working folder. In the editable text, replace every {{field}} with verified material or remove the unsupported block and its navigation. Keep source logs, the release checklist and media receipts private. A template never grants publication authority.

| Use | Editable sources | Adaptation |
|---|---|---|
| 01 研究者首頁 | [English and Traditional Chinese](../assets/templates/01-profile/README.md) | Confirm the actual public name, research question and visitors. Group by research step. Preserve incoming anchors, the Videos directory, localized navigation and any verified organization link. Adapt the [profile layout](profile-readme-spec.md) to the owner’s audience and language choices. |
| 02 專案首頁 | [First step](../assets/templates/02-project/first.en.md) · [首次提交](../assets/templates/02-project/first.zh-TW.md) · [Full](../assets/templates/02-project/README.md) · [完整版](../assets/templates/02-project/README.zh-TW.md) | Start with one action and a result. Keep the original README language names and add translations only in scope. Align numbers, commands, evidence and links in all full versions. For Chinese-first projects localize figure text too. |
| 03 GUI 實拍 | [Layout](../assets/templates/03-gui/layout.svg) · [Bounds](../assets/templates/03-gui/geometry.json) · [Sources](../assets/templates/03-gui/sources.csv) | Preserve the complete application and a focused crop side by side. |
| 04 CLI 展示 | [Layout](../assets/templates/04-cli/layout.svg) · [Bounds](../assets/templates/04-cli/geometry.json) · [Sources](../assets/templates/04-cli/sources.csv) | Increase the terminal font before capture. Keep the command and key output together. Provide the result crop and selectable text below the image. |
| 05 架構 | [Figure 2](../assets/templates/05-architecture/figure-2.svg) | Trace one input through a verified component and output. Solid arrows carry input, dashed arrows carry results. Add components only when the source supports them. |
| 06 比較 | [Figure 3](../assets/templates/06-comparison/figure-3.svg) · [Two tables](../assets/templates/06-comparison/table.md) | Give each peer a role, one shared task, one concrete difference, provenance and a snapshot date. Record the commit date separately. Repeat table rows for additional sources. |
| 07 影片 | [Cover](../assets/templates/07-video/cover.svg) · [Storyboard](../assets/templates/07-video/storyboard.csv) · [Preview](../assets/templates/07-video/preview.md) · [Acceptance](../assets/templates/07-video/acceptance.csv) | Start from the actual recording. The sample 30 s timing is editable. Replace every cue and align both languages. |
| 08 發布 | [Changelog](../assets/templates/08-release/CHANGELOG.md) · [Citation](../assets/templates/08-release/CITATION.cff) · [Attribution](../assets/templates/08-release/NOTICE.md) · [Private review](../assets/templates/08-release/checklist.md) | Retain earlier entries. Use a verified author, preserve credits, omit unknown versions, and generate citation text with the [existing helper](release-citation-hygiene.md). |

## Choose automatically

Run from the skill directory. The default output is a read-only selection. Add the optional output flag only with a fresh staging directory outside the source and repository. A template copy contains editable fields and still needs review.

```sh
python3 -B scripts/templates.py assets/example
python3 -B scripts/templates.py assets/example --scope project --stage full --interface cli --out /tmp/portfolio-new-draft
python3 -B scripts/templates.py assets/example --scope profile
python3 -B scripts/templates.py --test
```

- A plan or unpublished first script starts with the short project page. State missing functionality explicitly. The full layout suits an evidenced three-figure presentation. The selector uses local filenames and sections as clues. Confirm project maturity, release and visibility independently. Explicit task scope wins.
- For a small edit, select only the affected module with --scope. Reconcile the selected pieces with the existing source before changing anything. A profile and a repository are separate surfaces. A planned profile entry stays a proposal.
- 保留現有專案的檔名、語言、錨點、連結和使用習慣。既有簡體版沿用簡體，繁體版沿用繁體，導覽頁保留導覽用途。圖檔副檔名依專案調整。小修只取相關段落。未發布的專案不填虛構網址、徽章或版本。

## Capture and video

The GUI and CLI sheets use a white 4400 × 2300 canvas. Replace the entire context and result groups with original pixels, including shadows. Fit each source proportionally within the marked slot, leave any extra space blank and update actual window, halo and label bounds. Record source-pixel crops as x/y/w/h, export the collision list and SHA-256 from the finished composition, then run audit_fig1_geometry.py on the exported PNG. The sample geometry describes the empty layout only. Follow [the figure guide](visual-fig123-pipeline.md) for the 838 and 324 px checks and attribution. Never present the empty layouts as evidence.

For each language start with [English SRT](../assets/templates/07-video/captions.en.srt), [English VTT](../assets/templates/07-video/captions.en.vtt), [繁中 SRT](../assets/templates/07-video/captions.zh-TW.srt) and [繁中 VTT](../assets/templates/07-video/captions.zh-TW.vtt). Keep identical timing and cue text across formats within a language. Add a row for each intended clip × language × width. Use the [playback checks](video-and-publication.md) before assigning a pass. The preview card can link to a confirmed demo or show a static alternative. Swapping a public asset needs separate permission.

## Worked local example

Open the [English](../assets/example/README.md) or [繁中](../assets/example/README.zh-TW.md) page. The test requires Python 3.10+, Ruby and cff 1.3.0. The example has no separate release. The [README guide](project-readme-spec.md) explains how to document a local comparison. Here the example checks a standard-library mean against direct arithmetic on the same synthetic scores. For a new project, replace every example-specific fact. The test checks local commands, both languages, the three figures, citations and layout selection. Public rendering, real capture and media playback need separate evidence.
