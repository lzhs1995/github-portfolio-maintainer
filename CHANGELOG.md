# Changelog

Release dates use Asia/Taipei. See [GitHub Releases](https://github.com/lzhs1995/github-portfolio-maintainer/releases) for downloads.

## 0.2.2 · 2026-12-19

- Refresh an existing maintenance PR when the default branch has moved past the original merge base and the proposed files are unchanged.
- Ask reviewers to check hand-written changelog tables in new PRs. Preserve existing PR descriptions.
- Record a local review of a specific commit with the ack command. Require both commit IDs when the comparison reaches GitHub's file limit.

## 0.2.1 · 2026-12-18

- Pause automatic proposals when a repository disappears and returns or a different repository takes over its name.
- Require a new, single-use confirmation for each change in identity or eligibility. Old name-only confirmations no longer release a hold.
- Keep a replacement repository separate from the previous project's review baseline and media.

## 0.2.0 · 2026-12-18

- Discover public repositories, group changes since the last review and flag media that may need attention.
- Review local patch previews and track pull requests in a bilingual offline dashboard.
- Optionally propose existing citation and release badge corrections in one PR per repository. Merging remains manual.
- Add a versioned directory installer and rollback. The optional controller requires Python 3.11+.

## 0.1.0 · 2026-12-18

- Start with a runnable example or select a complete project presentation.
- Provide eight editable template sets, visual evidence guides and synthetic examples.
- Check README links, citations, figure geometry and desktop/mobile rendering.
- Separate personal configuration from shared skill files.
