# Profile README and Project Portfolio

Apply this reference when maintaining a public developer profile README, repository discovery links, topic collections, or pinned repositories. Confirm which account the owner wants to present. Use only details approved for that audience.

## Profile structure

- Preserve the account holder's verified name, role, organization, focus, and preferred languages. Do not infer credentials from repositories.
- Put a concise introduction before project navigation. Say who the person is, what they work on, and what visitors can explore.
- Group projects by visitor workflow or domain. Separate stable tools from previews, planned work, archived work, mirrors, and upstream forks.
- Include only repositories the account holder owns, maintains, or explicitly presents. Determine ownership from live GitHub metadata and local remotes, not from folder names.
- Check default branch, README, visibility, archived state, license, latest release, source version, and meaningful activity before adding claims or promotion links.
- Keep links useful and direct. Prefer repository pages for projects and short, published videos for demonstrations. Avoid private notes, issue drafts, internal paths, and stale releases.
- Keep all language versions semantically aligned. Preserve existing anchors and language filenames. Never translate names, commands, package IDs, versions, or URLs.
- Keep the pinned set small and representative. Verify current pins in the rendered profile. Choose projects that demonstrate distinct capabilities and are usable by the intended audience. A repository list does not prove it is pinned.
- Include the organization entry only when active and its public repositories and relationship to the account are understood.

## Status and project identity

Use an explicit status whenever readers could mistake planned or preview work for a supported release. Suitable labels include stable, preview, planned, archived, and upstream. Explain the status beside the link.

For a planned repository, state what is actually present. A placeholder or status page is not an implementation. For a preview, distinguish it from the stable line. For a frozen snapshot, point to the maintained repository when applicable.

For forks, mirrors, renamed projects, and similarly named repositories, verify local remotes, GitHub fork metadata and commit ancestry. Explain what is original, inherited, and which copy visitors should use. Similar names alone do not justify consolidation.

## Select projects for the profile

For each candidate, record who maintains it, its audience, the first action a visitor can try and what they should see. Suggest a short description, relevant topics and a place in the directory. Reserve prominent positions for projects that represent distinct visitor needs. Check existing pins before proposing a change.

Verify related stable, experimental and archived repositories separately. A larger version number alone cannot establish lineage. Check that each package points back to the correct source and that project and demonstration links agree in both directions.

Keep private inventories, exclusion lists and access details out of the published profile. Leave account changes, repository transfers and archival decisions to a separately authorized task. Verify ownership, incoming links and dependencies before recommending a move.

## Discovery audit

1. Start from the current profile README and any owner-provided inventory or maintenance notes.
2. Fetch public repository metadata with gh. Inspect the project README and source when making a feature claim.
3. Compare every profile link to the live repository and default branch. Check URL, visibility, archive/fork status, release status, and current name.
4. Compare homepage videos with the public channel and per-repository video IDs. A local file does not prove an upload exists.
5. Check rendered navigation, anchors, images, pins, and language switching on the live profile. In a fresh signed-out context, test both a real click and a direct URL at desktop and narrow widths. After images have settled, confirm the intended heading and first result are visible. A changed URL fragment alone proves little. If jumping is unreliable, preserve incoming anchors and propose a direct repository link or a compact video index. Check its project-to-video mapping against the original list. Keep player times separate from API durations.
6. Report stale, private, planned, and missing targets separately. Do not silently remove content that may have a management purpose.

## Change scope

A profile-only change should leave repository code, releases, and topics untouched unless the task explicitly includes them. For broad portfolio maintenance, stage a dated inventory and group related changes so a reviewer can check every claim against its source.
