# Preparing a project README

## Start from the first result

For an early project, start with one command, its expected result and any limits. For a full refresh, choose the sections below that have supporting evidence. Keep existing working links, section IDs, exact filenames and language conventions on an established project. A small maintenance change only needs the affected checks. A profile, a private tool, a planned repository, a fork and a short language redirect each need different treatment. Do not create missing product functionality just to fill a section.

Check the current default branch and local working tree separately. Record owner, repository, commit, date, visibility, release/tag, license, supported environments, tested example, artifact location, target languages and any restrictions. Keep the evidence beside the work outside the public repository. For a local project without a remote, use the candidate tree and mark live checks pending. Do not guess the final URL, license, badges, stars, published tag or video ID.

**Visitor test.** Within five seconds a reader should be able to name the task. Within thirty seconds show a recognizable result. A reader who skips the video should still have a usable first step. Test the whole route from a profile link to the README, demo, quickstart, expected result and source. Avoid requiring a sign-in to see the public demonstration.

## Suggested page order

| Reader question | What to put on the page |
|---|---|
| What can I do here? | Use the repository name, existing identity, one concrete promise, language links and only badges whose targets exist. Give the main result its own first-screen image and alt text. Put quickstart and demo links in a short navigation line. |
| Can I see it? | In Demo, link a legible cover to the verified public video. A short, lightweight preview can help. Offer a static option, duration and caption languages. Keep the detailed walkthrough available. |
| Why use it? | Show a real inconvenience and the observable change. Avoid claims of speed or superiority without measurements. |
| Which steps matter? | In Features, use numbered tasks linked one-to-one to Figure 1. For each step describe the action and its visible result. |
| How does it work? | In Architecture, walk one input through the actual components in Figure 2. Explain where data live, which process writes and what comes back. |
| How do I start? | In Quickstart, give requirements, a copyable minimal command or file, and an expected first observation. Where useful, give the equivalent prompt and manual steps. Test in an isolated example. |
| What could surprise me? | In Boundaries, disclose required apps, licenses, versions, supported platforms, side effects, mock services and limits on inference or recovery. |
| How do I check it? | In Check, report a reproducible command, expected output and exit status. Distinguish a deliberately failing input from a broken installation. |
| What belongs together? | In Related projects, pair Figure 3 with a dated, readable comparison table and direct links. Explicitly address provenance and differences. |
| Can I cite or reuse it? | End with Changelog, Citation, Star History and License, plus NOTICE and attribution where required. Follow [release and citation checks](release-citation-hygiene.md). |

Use [the figure guide](visual-fig123-pipeline.md) and [the publication guide](video-and-publication.md). If a component has no supporting material, describe its actual status or omit the unsupported claim. A planned project needs scope, current contents and a real next step. A private project keeps its disclosure boundary. Do not promote either as ready to use.

## Localize without drift

Read every maintained README, including whether a file is a full translation or a redirect. Match the script of the surrounding paragraph, including Simplified and Traditional Chinese. Preserve original quoted labels, titles, filenames, code, flags, keys, numeric results, checksum values and artifact IDs. Localize prose, captions and alt text. Use the primary language of the project for shared figures, with localized alt text and captions. A new language is a scope choice. Keep deliberate redirects as redirects and test their targets.

Compare each full translation against the same facts and numbered features. Check navigation in each language after changing headings. A translated link can require a different anchor. Check image paths on case-sensitive filesystems. Some repositories scan every flag mentioned in the README, including explanatory text. Run their actual public-content, runtime-contract and CI checks on the proposed tree. Do not change a validator to make a docs-only update pass.

## A verifiable first action

In the [sample folder](../assets/example/README.md), run `python3 mean.py`. The script uses four synthetic scores. Expect `N=4 mean=5` and exit code 0. Run `python3 check.py` to compare the result with a separate calculation. Expect `PASS N=4 mean=5`. For your project, choose similarly small input and test the outcome with the documented prerequisites.

## Comparing two local methods

When both methods belong to the same repository, start the Related projects section with the visible line `**Local comparison**`, `**本機比較**` or `**本机比较**` in the corresponding language. Give the date you checked them in `YYYY-MM-DD` format. Link directly to at least two distinct local source files, include Figure 3 and show how the same input passes through each method. Keep external links out of this section. Use relative paths with exact case to nonempty source files inside the repository. The checker accepts `.py`, `.rb`, `.sh`, `.js`, `.ts`, `.go`, `.R` and `.rs` and skips symbolic links. Use the same sources in each language. The [worked example](../assets/example/README.md#related-projects) and its [translation](../assets/example/README.zh-TW.md#相關專案) show this format.

Use the external project comparison format below when you discuss other repositories. A local comparison only supports claims about the linked files and the input you tested.

## Review comparison tables and navigation pages

Compare each full README with its language peers at the same revision. For a short navigation page, verify its destinations and section anchors, then check the video IDs in the destination pages. Count unique project videos separately from organization introductions. An oEmbed result checks public metadata. Playback, subtitle availability and the upload source each need their own evidence.

Where one table describes relationships and a second lists projects in columns, match each column to a unique repository link or its explicit alias. Verify the role and the source of each value. Keep the date of a star snapshot separate from the last commit date and state time zones if the distinction matters. If a dependency, design reference or citation lacks comparison data, explain its role. Keep useful citations even if a count warning remains. When platform labels and source declarations differ, name each source and its revision. Check the release or branch that implements the referenced feature, especially when the default branch contains a different component. Design references document inspiration. A claim about user demand requires separate evidence.

## Local review

From the skill folder run `python3 -B scripts/audit_repo_readme.py /absolute/path/to/repo`. Add `--full` for a complete project presentation, `--base BASE` for a documentation-only change relative to its verified base commit, and `--online` only for links intended to be public. Inspect every finding. A scan does not verify claims, real usability or release rights. Confirm the public rendering after an authorized merge.
