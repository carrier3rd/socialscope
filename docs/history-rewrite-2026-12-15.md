# History rewrite, Dec 15 2026

On Dec 15, 2026 the history of this repository was rewritten again at the owner's request, before the project is
shared publicly. Every commit got a new id.

## What was removed
- Private machine details visible in old commits: home and user-folder paths on the project's three machines, and
  one machine name. They are replaced with neutral words (`server-user`, `pc-user`, `laptop-user`, `PC`), except
  inside the registered file versions described below.
- A personal email address that was briefly the Bots-tab dispute contact (replaced by the GitHub issues link on
  Dec 6, 2026). It now reads `[email removed]` in old commits.
- 96 full third-party video transcripts under `data/antiwest/transcripts/`, which this repo had no right to
  republish. They were removed from the current files on Dec 6, 2026; now they are gone from every commit. The
  folder's index and README stay.
- Seven branches whose work was already merged into `main` were deleted instead of rewritten.

## What did not change
- **Every author and commit date is kept exactly**, so the timestamps that show predictions were committed before
  their data still hold.
- **No file whose SHA-256 is quoted in any document was touched.** Before rewriting, every 64-character SHA-256
  written in any version of any `.md` file was collected; every file version with one of those hashes kept its
  exact bytes. All 51 such file versions still match. Seven of them (six versions of `scripts/kwstudy/m1_sep.py`
  and one of `scripts/small_tests/kumar_check_build.py`) keep a machine name or a user-folder name that was
  replaced everywhere else; neither identifies anyone. One of those `m1_sep.py` versions is the one on `main` today,
  until the Lamp branch is merged.
- No commit was dropped (1,152 before and after), and the tip of `main` is byte-identical to before.
- The test suite gives the same result on the old and new tips of `main` and `lamp-freeze-fixes`.
- Commit ids quoted inside commit messages were updated to the new ids by the rewrite tool.

## Following an old commit id
Predictions and results files are never edited, so they still quote the old ids. Look an old id up in
[`history-rewrite-2026-12-15-commit-map.tsv`](history-rewrite-2026-12-15-commit-map.tsv) (old full id, new full
id; every commit in the history). Ids from before the Nov 19, 2026 rewrite are covered by
[`history-rewrite-2026-11-19.md`](history-rewrite-2026-11-19.md).

GitHub keeps old commits reachable by their old id until GitHub Support removes them: pull request #1 (closed)
still points at an old commit, and pull request #2's timeline links old commits. Any copy made before today also
still has them. If you cloned this repository before Dec 15, 2026, clone it again.
