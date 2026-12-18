# Incremental maintenance

Use the local skill without signing in, or run the optional controller with Python 3.11+, macOS or Linux, GitHub CLI authenticated for github.com, and Ruby cff 1.3.0. The controller calls no model. It reads GitHub objects without running scripts from the repositories under review.

## Try it locally

From a checkout, run these commands with a trusted example. An existing output directory is never replaced.

~~~sh
python3 -B scripts/portfolio.py check assets/example --full
python3 -B scripts/portfolio.py init assets/example --out ../example-draft
~~~

Use --scope profile for a personal homepage. The selection includes editable files. Replace placeholders with verified information before publishing.

## Configure read-only discovery

Save these three files under ~/.config/github-portfolio-maintainer with permissions 0600. Replace the example account and immutable node IDs. Use gh api user --jq '[.login,.node_id]' for your identity, and gh api orgs/ORG --jq '[.login,.node_id]' for an organization you manage. Keep private settings outside Git.

**automation.toml**

~~~toml
account = "example"
timezone = "Asia/Taipei"
hour = 9
period_hours = 4
open_pr = false
~~~

**repositories.toml**

~~~toml
private = []
[owners]
example = "REPLACE_WITH_OWNER_NODE_ID"
~~~

**exceptions.toml**

~~~toml
history = []
planned = []
manual = []
[dates]
"example/tool" = "UTC"
~~~

Each list takes exact owner/repository names. Public originals under the configured owners enter the inventory automatically. Private entries are opt-in and local only. Archives and forks stay in the index. Planned entries get checked for new content. The manual list excludes projects with special release lines from automated corrections. A dates entry overrides the timezone used for a given repository's release date.

~~~sh
python3 -B scripts/portfolio.py doctor
python3 -B scripts/portfolio.py scan
python3 -B scripts/portfolio.py plan
python3 -B scripts/portfolio.py report
~~~

The local report lives in ~/.local/state/github-portfolio-maintainer/dashboard/index.html. It supports English and Simplified Chinese. The status command prints a summary. The plan command also shows outstanding checks and patch paths. Use scan --repo OWNER/REPO to select one project or scan --full to bypass cached results. A local check of a whole working tree is more thorough than the remote check of root files. The latter does not visit external sites, compare translations for meaning or test software.

## Opt into pull requests

After inspecting the plan, set open_pr to true only for accounts you are authorized to maintain. To publish a specific correction, run the following command with an actual repository name.

~~~sh
python3 -B scripts/portfolio.py sync --open-pr --repo OWNER/REPO
~~~

Omit --repo only for a deliberate full batch. The controller updates existing, verifiable release badges and links, CFF fields, and matching APA and BibTeX blocks. It skips ambiguous text, custom release lines, unpublished tags and previews. Check the proposed date convention. Historical rows stay intact. Review feature descriptions, translations and screenshots separately.

The controller tracks each PR and commit. It refuses to take over unknown branches, overwrite human edits or merge. A closed PR suppresses resubmission for the same tag. After an interrupted write, inspect the branch and PR on GitHub before taking further action. Changing account, visibility, repository identity or scope may require local confirmation. If a repository returns after an absence, changes name or eligibility, or takes over an old name, automatic proposals for that repository pause. A name alone cannot release the hold.

1. Run the plan command. Verify the owner, repository, visibility and immutable ID on GitHub. For example, use gh api repos/OWNER/REPO --jq '[.full_name,.node_id,.visibility]'. Check the release line and local scope exceptions.
2. Only if you want to resume corrections, add the exact ID and confirmation value printed in the plan under [confirmed] in exceptions.toml. Each value contains the current name and a unique suffix. Use one entry per ID.
3. Run a read-only scan and verify the plan. Remove the used entry. A later change requires a new confirmation. A replacement project needs its own baseline and media review.

## Schedule and recover

The tick command is for your local scheduler. Invoke it on login and at least hourly, including the top of each hour. It checks elapsed time and the configured local date, serializes runs and catches up after sleep. Once the scheduled hour is reached it runs a single batch if PRs are enabled. Disable the scheduler before replacing the installation. Set open_pr back to false to keep reporting without new PRs. A local lock, per-repository state and patches live under ~/.local/state/github-portfolio-maintainer. Do not publish this directory.

The optional baseline.json in that directory stores heads (a mapping of full names to reviewed commit IDs), videos (expected profile IDs) and pins. An optional media-bindings.json maps each slug to a list called shots with start, end, title and paths (glob patterns), plus an images list. Timestamps indicate clips worth reviewing. A path match alone cannot establish that an image or recording has become outdated.

For an upgrade, verify the ZIP checksum and SHA256.json in an independent unpacked folder. Run scripts/portfolio_install.py install --help for the atomic directory installer. Supply the current installation manifest as --expected, the unpacked directory as --source and a separate same-volume history folder as --state. Keep a copy of this installer outside the active directory. Run its rollback command with the same --target and --state to restore the previous installation. The portfolio.py rollback shortcut uses its own installed root and ~/.local/state/github-portfolio-maintainer/install. Preserve the history directory and restore the previous scheduler if needed.
