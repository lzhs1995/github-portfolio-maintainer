---
name: github-portfolio-maintainer
description: Prepare new GitHub projects and first submissions, or maintain a profile, project README, visual demo, changelog and citation. 新项目首次提交、GitHub 主页、仓库介绍、图稿、视频与引用维护。
metadata:
  short-description: Maintain a coherent public GitHub portfolio
---

# GitHub Portfolio Maintainer

Use this skill to prepare a first submission, improve a project README or help visitors discover projects through a GitHub profile. Start with the visitor's task. Keep each claim tied to current repository evidence. Follow explicit task scope and publication authorization. This skill does not grant permission to create a repository, change visibility, upload media, open or merge PRs, modify releases, or publish profile changes.

## Choose the scope

- For the first submission, read [project-readme-spec.md](references/project-readme-spec.md). Start with the task, first command and expected result. For a local project without a remote, use the candidate tree, mark live checks pending and avoid placeholder URLs. For a private repository keep its contents and checks local unless authorized. Ordinary code maintenance needs only an impact check on the documented behavior.
- Use the basic README audit for a small first release or a simple example. Reserve --full for a complete portfolio presentation with the six core headings, three figures, CHANGELOG.md and CITATION.cff. Lack of a video, translation, tag or release need not delay a first useful README. Record license status accurately and leave license choice to the owner.
- For a new public repository, prepare accurate project identity, README, license status and a useful first-visit experience before calling the presentation ready. For a new public project, read [profile-readme-spec.md](references/profile-readme-spec.md) and suggest a short description, consistent topics, a place in the workflow directory and whether a pin would help. Keep these as proposals unless the owner authorizes changes.
- For a README or profile-only task, change only requested documentation and media. Do not change code, releases, branch protection, stars, topics, or repository metadata unless requested.
- For a specific narrow edit, load the relevant reference and apply only that slice. Avoid broad rewrites that reopen settled content.
- Use the current owner’s verified public profile and any relevant material they provided. Confirm the audience, languages, repository ownership and release status for this project. Keep account-specific details separate.

If present, `~/.config/github-portfolio-maintainer/profile.toml` can supply optional, user-only preferences for the current account. Keep it local. Never publish it, copy it into project files or treat it as authorization. The scripts work without it.

## Ongoing maintenance

For a recurring inventory or release check, read [the automation guide](docs/automation.md). Use scripts/portfolio.py with Python 3.11+ for local drafts, scoped checks, a read-only scan or a local report. Check existing state before a new scan. Inspect only affected paths and review timestamps as suggestions. Use sync or a scheduled tick with write access only within explicit owner authorization. A maintenance PR always requires a separate merge decision. Do not infer publication from a local patch.

## Evidence before copy

When online checks are in scope and a GitHub remote exists, use the `gh` CLI for repository, release, branch, license, star, PR, and workflow metadata. Read the source that supports material feature claims. Resolve local clone ownership from git remotes. Verify repository visibility, default branch, archive/fork relationship, latest release, source version, language files, current README image paths and linked artifacts. Treat API fields and README text as separate evidence where necessary.

Mark facts as verified, inferred, planned, or unverified. Do not convert a proposed plan into completed work. Do not advertise a planned repository as implemented, an unreleased version as released, or a sample as a user result. Report stale or contradictory sources and continue the independent parts of the task.

For exact source citations on GitHub, prefer a commit-pinned `/blob/<commit>/path?plain=1#Lx-Ly` link. In a signed-out browser, verify that the Code view highlights the intended first line after loading settles. Preserve other query parameters. HTTP success alone does not verify the landing position. Keep existing working links unless the task includes link maintenance.

When linking to a first step, check that the cited range contains the actual command or action. Show prerequisites and the expected result alongside it. Distinguish a documented example from one you ran. If the browser reports an overlay, compare the settled source text and line number with a screenshot of the highlight at both narrow and desktop widths. Report any remaining uncertainty.

## Build for a first-time visitor

Adapt the following sequence to what a visitor can try.

1. Identify who the project is for and the concrete task it helps with.
2. Show one strong, truthful first-screen signal. Use the project name, a concise value statement, only substantiated badges, language navigation that matches files, and a useful demo or visual when available.
3. Let a visitor find the quickest safe first action and the expected visible result.
4. Explain the features, architecture, boundaries, and relationship to other projects with evidence. Keep detail proportional to the project.
5. Include checks, release state, citation, license and changelog where they are useful and supported.
6. Keep links, relative paths, anchors and existing inbound references working across all maintained README languages.

For a full page, illustrate numbered features with real captures or clearly labeled diagrams. Map the actual components under Architecture. Under Related projects, give a dated comparison supported by public evidence or two local source files. Include NOTICE where required. Align every language variant before review.

## Visuals and media

Prefer a clear project artifact or real interface state over decorative illustration. A complete interface overview and a focused result image serve different visitor needs. Try image widths of 838 CSS pixels on desktop and 324 pixels in a narrow viewport. Measure the actual width on the target page and check legibility in each supported theme.

If a demo promises that a file can be edited, test the advertised action on a copy in the intended application, save, reopen and inspect the result. For a slide diagram, check where the connectors land after moving a box. Matching shape IDs alone cannot establish that the intended attachment points survive editing. Record the application and distinguish automated movement from a recorded mouse drag.

Label real captures, rendered views, synthetic data, redrawn case material, cropped frames and animations accurately. Never paint invented interface content into a screenshot. Keep source hashes, frame numbers/timecodes, crop coordinates and editing decisions with the production evidence. Use accessibility text and captions. Avoid publishing private paths, identifiers, credentials, research data or unreviewed logs.

Read only the supporting media or visual reference needed for the task. A video upload or public asset replacement requires explicit task authorization and a remote readback.

## Pre-publish and handoff

Inspect all affected README variants. Validate commands and files on the exact candidate tree. Check anchors and relative links, citation output, feature-image provenance, image decode, privacy, and all changed paths. Run repository tests and local render checks that are safe. State any tests that depend on CI or an authenticated live client.

For a PR, keep changes within the authorized scope. Preserve the configured author and follow the project’s rules for attribution. Credit contributors for what they wrote and reviewers for what they checked. Seek independent review for substantial changes or sensitive claims. Respect the agreed review and required CI before an authorized merge. After merge, read back the default branch and inspect the rendered page. Distinguish local files, loaded skills, and end-to-end behavior.

Report what changed, how to verify it and any remaining gaps. Use repository-relative paths and public links for public reports. Keep local paths and private receipts in the owner’s handoff. Do not present an upload response, successful build, or local render as proof of public availability.

## References

- [Profile structure and account boundaries](references/profile-readme-spec.md)
- [Repository narrative and localization](references/project-readme-spec.md)
- [Figure provenance and real-capture production](references/visual-fig123-pipeline.md)
- [Changelog, citation, NOTICE and Star History](references/release-citation-hygiene.md)
- [Video planning and publication readback](references/video-and-publication.md)

## Run the checks that apply

Start in the project root with Python 3.10 or later. The basic README audit is local and works before a first commit. Write receipts outside the repository. Set skill to the absolute directory containing this SKILL.md. For an isolated HOME or an unpacked backup, use the path supplied by the client or the extracted folder. Keep HOME unchanged. The assignment below assumes a shared installation under `$HOME/.agents/skills`. Adjust it for other layouts.

~~~sh
skill="$HOME/.agents/skills/github-portfolio-maintainer"
python3 -B "$skill/scripts/audit_repo_readme.py" .
~~~

For a repository that has CITATION.cff, verify its APA and BibTeX with the bundled Ruby helper. Add --no-release only after confirming the project has never had a release. For a released project, use the verified tag and date as described in the citation reference. Keep the two Python checkers together so that language links and section anchors use the same parser.

Ruby must have cff 1.3.0 installed. If an isolated HOME hides the gem, cite.rb checks the current account’s matching Ruby gem directory in that process only. Explicit GEM_HOME or GEM_PATH settings take precedence. Report exit 2 if the dependency remains unavailable.

~~~sh
python3 -B "$skill/scripts/check_cite.py" --json .
~~~

For a panorama, pass the actual figure and its geometry record to scripts/audit_fig1_geometry.py. To check rendering, give scripts/render_check.py an existing trusted HTML file or an authorized public GitHub URL and set --out to a new JSON file outside the repository. Use a local HTML preview for unpublished content. Read each tool's --help before choosing optional checks.

The four checks cover local links and language parity, CFF alignment using the bundled Ruby helper, declared panorama geometry, and Chrome rendering respectively. The last one loads a public page or trusted HTML. Only run relevant checks. Exit 0 covers the selected assertions, 1 indicates findings, and 2 requires resolving missing evidence, inputs or tooling. Reconcile any findings in all affected languages and review the exact candidate again. A local result does not establish public availability.

## Editable templates · 可編輯範本

For a new GitHub project or a requested presentation change, select the applicable [editable templates](references/templates.md) automatically. Use a short first step for an early project and keep an existing project's filenames, anchors, languages and working links. Apply the full set only when the project and request support it. For profiles, adapt the example categories and languages to the audience and preserve existing navigation anchors. Use the GUI or CLI capture sheet only for the actual interface shown. Add architecture, comparison, video and release materials when supported. Keep private working sheets outside the repository. The [worked bilingual project](assets/example/README.md) uses synthetic scores and clearly marked typeset results.
