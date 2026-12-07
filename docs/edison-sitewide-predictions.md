# Edison sitewide predictions, June 2026 (FROZEN)

**Status: FROZEN Dec 7 2026 with the owner's OK.** Text copied unchanged from draft 2 (a7dc79f, `docs/drafts/edison-sitewide-predictions-draft.md`) apart from this status line, the title and the checklist. Never edited from here on; additions only as dated addenda at the end. Nothing here is registered until this
text is copied unchanged (apart from the review notes and the checklist) to `docs/edison-sitewide-predictions.md`,
committed and pushed **before any June 2026 comment is read**. Up to this draft, June has only been converted to acts
tables: the converter's counts (`manifest.json`: 347,582,376 comments in 30 UTC day files, 0 unreadable lines, 0
outside the month) are the only June numbers anyone has seen. No June pair, flag, profile or rhythm number exists.

Design and development record: `docs/drafts/edison-sitewide-design.md` (sections 1-16). Development week: September
8-14 2026 (September is development only; it was read sitewide before). Edison 1, which this scales up:
`docs/edison-1-predictions.md` and `docs/edison-1-results.md` (12 of 12 on July 2026, 18 subreddits).

## What changed after the review of draft 1
- **Bug fixed (bb97acc):** `sw_rhythm.dup_rank` returned 0 for every row, so in the shuffled copies an account's
  comments in one second were moved together instead of one by one. It touched the copies behind P3-P5. The
  development week was rerun on the fixed code (Dec 7, `dev_week2`): the copy numbers barely moved (SEC 1,105 ->
  1,096; MIN2 258 and 525 unchanged; v3 copy 0); planted recall unchanged.
- **v4e taken out of the run** (it had failed; its candidates made the minute profiles several times larger, a
  memory risk), profiles built with a lower peak, unneeded tables freed before the planted runs.
- **Exact planted counts** (`planted_flagged`) are written, and recall is scored from them, not from rounded values.
- Wording: what resumes after an interruption, the comment count after dropping deleted authors, size limits.

## What is tested
| Test | What it flags | Code |
|---|---|---|
| ST-13 v3 | accounts in a 3-core of pairs that post in the same second, in the same subreddit, more often than chance (Poisson tail < 0.001, chance from shared subreddit-minutes) | sw_run.py, sw_pairs.py |
| ST-01 SEC | accounts whose comments bunch at particular seconds of the minute (two-sided, p < 0.001) | sw_run.py, sw_rhythm.py |
| ST-01 MIN2 | accounts whose comments bunch at particular minutes of the hour, beyond what their sessions explain (999 session-shifted copies) | sw_run.py, sw_rhythm.py |

**Not tested: the 10-second co-posting test.** v4c (Edison 1's kept version) fails as built at sitewide scale: on the
development week its cut rule lands at 1e-13, where planted recall is 0 (design section 15). The one fix tried, v4e
(minute chance block), failed both criteria written before it ran, and is no longer run. The driver still computes
v4c on June with all six shuffled copies (owner's D4); those numbers are **reported only, as description of a test
that failed sitewide, and nothing is predicted or scored from them.**

**Unit: comments.** Posts are not in the June acts tables; rows whose author is deleted or AutoModerator (a = 0) are
dropped. **Scope: one subreddit** (D1): two comments co-post only if they are in the same subreddit. ST-01 counts
every comment an account made anywhere on Reddit in June; accounts with >= 30 comments in June are tested.

## Data
- **Scoring month: June 2026** (UTC, June 1 00:00 to July 1 00:00). Unread sitewide by any Edison test; outside the
  sealed (Oct 6-19 2026) and locked (Nov 3 2026 on) windows; not in the development-only window (September 2026).
  Edison 1 read 18 subreddits of July, not June.
- **Source:** the Academic Torrents monthly comments dump RC_2026-06.zst (48,180,477,828 bytes), converted on the PC
  on Dec 6-7 2026 by `scripts/small_tests/sitewide/sw_acts_from_dump.py` (sha256 c7b796d5...) to
  `acts_2026-06/acts/2026-06-DD.npz.zst`, columns and hashing as the Fault Line acts tables the development week
  used: author = keyed blake2b-64 with the study salt (salt check matched the September tables), subreddit =
  wvcommon.sub_hash, thread = the post id, rows sorted by (subreddit, thread, time). The dump was deleted after the
  conversion. The acts tables are private.
- **Difference from the development week's input:** September's tables came from the Fault Line pod pass; June's
  from the slim converter (same columns, same hash functions, comments only). The two converters were not run on
  the same month side by side.

## How it is run
On the PC, from a clean checkout of the frozen commit, with the project venv's Python 3.12 (numpy, zstandard):

    python -I scripts/small_tests/sitewide/sw_run.py <data>/sitewide/acts_2026-06 <data>/sitewide/june_run/work <data>/sitewide/june_run/out.json 2026-06

`<data>` is the private data folder. The run is detached with a STATUS file and a jobs.tsv row. After an
interruption the driver reuses the finished census, pair passes and ST-01 stages; the profiles and the 36 planted runs
start again from the beginning. The output's `comments` count is after deleted and AutoModerator rows are dropped,
so it is lower than the converter's 347,582,376. The output's `status` field is a fixed string ("DEVELOPMENT ONLY (no predictions
file)") in the code: it does not change with this file and is not part of the scoring. **Nothing is chosen on June
except v4c's cut, which the code picks by rule and which is reported only.**

## Scoring rules
- **Recall** for a scenario = the mean over its three seeds (PLANT_SEEDS 1, 2, 3) of `edge_p.planted_flagged /
  planted_accounts` in the `planted` entries with `test` = "v3" (ST-13; the exact count, not the rounded
  `edge_p.recall`), or of `min2_recall` in `st01.planted` (ST-01; 20 accounts a run, so exact). Each scenario named on a line
  must meet the bar on its own.
- **Real flags** = the real-comments-only data set (`v3.real`, `st01.real`), never real accounts flagged inside a
  planted run.
- A run that crashes, runs out of memory or disk, or stops makes the lines it did not reach "not scorable", with the
  reason. A fix follows the failed-run rule: only changes that make the code run, written up as a dated addendum
  here before any June result is looked at, and a rerun.
- No line is changed, dropped or reinterpreted after June is read. Results, misses included, go in
  `docs/edison-sitewide-results.md`.

## Predictions
**ST-13 v3** (out.json `v3`, `planted`)
- **P1.** Recall >= 0.80 for `small_exact` and for `medium_exact`. (Development week, one week of events: 0.97 and
  0.47. A month has 30/7 as many events per pair; Edison 1's three-week pooled development run went from one week's
  90-100% and 47-57% to 100% and 100%, and July scored 1.00 and 1.00.)
- **P2.** Recall >= 0.60 for `sparse_exact`. (Development week: 0.00, as Edison 1's one-week run; Edison 1 three
  weeks: 0.90-1.00; July: 1.00. This line is the most exposed to the week-to-month step.)
- **P3.** `v3.null_minute_1.accounts_flagged` = 0, and `v3.real.accounts_flagged` <= 10. (Development week: 0 and 0,
  among 8.9 million accounts.)

**ST-01** (out.json `st01`), lines as rates against the same month's copies (owner's D5)
- **P4.** `st01.real.SEC` <= 2 x `st01.real_seconds_redrawn.SEC`. (Development week, rerun on the fixed code: 1,290 vs 1,096, ratio 1.18;
  Edison 1 July: 14 vs 12.)
- **P5.** `st01.real.MIN2` <= 3 x the larger of `st01.null_sessions_shifted.MIN2` and
  `st01.null_minutes_redrawn.MIN2`. (Development week, rerun: 861 vs 525 and 258, ratio 1.64 to the larger; Edison 1 July:
  8 vs 3 and 3.)
- **P6.** MIN2 recall >= 0.50 for `sched_quarter`. (Development week: 0.80 (0.70, 0.90, 0.80); Edison 1 July: 0.88.)

## Expected misses and reported numbers (stated, not scored)
- v3: `medium_jitter5` (a few seconds of random delay) about 0 (development week: 0); `cross_sub_exact` (accounts
  post in the same second but in different subreddits) 0, the stated blind spot of per-subreddit scope.
- ST-01: `sched_every15` caught about half the time by MIN2 (development week: 0.43); `sched_exact` caught by SEC
  (development week: 1.00); reported, not scored, as in Edison 1.
- v4c: chosen cut (or none), real and copy flags per cut, planted recall: reported as a failed test's
  description. The busy-window skipped share (`v4_pairs.comments_skipped_busy_window`) is reported.
- Counts: comments, accounts, subreddits, ST-01 eligible accounts, run time.

## Known limits
- **Week to month.** Every planted-recall line rests on one development week plus Edison 1's month runs; the
  sitewide code has never run a whole month. A month has ~4.4 times the rows of the development week, so memory and
  disk are untested at this size (development week on the fixed code: 30 minutes, peak memory 3.2 GB, peak work folder 1.2 GB; a month should need
about 2.5-3 hours).
- **Size limits that would stop the run, not change it:** the minute profile key must fit in 63 bits (accounts,
  subreddits and minutes of the month; about 61 bits expected), and the work folder needs disk (no free-space check in
  the driver). Either failure is a failed run under the rules above.
- **Per-subreddit scope hides cross-subreddit coordination** (in Edison 1's development weeks, 86% of flagged
  real pairs' 10-second co-postings were in different subreddits).
- **Real flags are not false alarms by themselves.** P3's real line allows 10. If more are flagged while the copy
  flags 0, the line misses; what follows is an aggregate description only (no account named, no subreddit named),
  and any claim about them needs a new prediction.
- **ST-01 at this scale is a screen, not evidence about any account.** With hundreds of thousands of eligible
  accounts, ALPHA = 0.001 gives hundreds of chance flags; only the ratio to the same month's copies is scored.
- **The shuffled copies are not full "no coordination" baselines** (Edison 1's stated limits apply): MIN2's
  session shift keeps bursts but not clock-anchored habits.
- **Different random draws from Edison 1** (hash-based copies and per-account PCG64 streams); the tests show the
  functions agree with Edison 1's given the same draws (`test/test_small_tests_sitewide.py`, 24 tests).

## What a result would mean
- P1, P2, P6: the methods still find our own planted operations at sitewide scale on a month they never saw. They
  say nothing about how real operations look.
- P3, P4, P5: the false-alarm side holds on a month the tests never saw, against Reddit-wide chance. A hit does not
  show that June had no operations; it shows the tests do not fire much beyond chance.
- A miss on P1 or P2 with P3 holding would mean the sitewide v3 loses power that Edison 1 had (for example through
  the busy cap or the subreddit scope), not that it raises false alarms.

## Freeze checklist
- [x] Independent fresh-clone review of draft 1 (a4f37ea; Gemini 4 Neon High): one real bug (dup_rank), a memory
      risk, minor points; every finding checked against the code; fixes in bb97acc and draft 2.
- [x] Second independent read of the fixes (09e602c): code ready to freeze, no new bug; three stale lines in the
      draft fixed.
- [x] Owner's OK (Dec 7 2026: "freeze it now").
- [x] SHA-256 of every file below recomputed from `git show a7dc79f:<path>` (Dec 7 2026): all eight match the table.
- [x] `docs/edison-sitewide-predictions.md` committed and pushed before any June number other than the converter's
      counts is produced.

SHA-256 of each file as committed (the content of `git show <commit>:<path>`; code last changed in bb97acc;
constants VERSION 2):

| File | SHA-256 |
|---|---|
| scripts/small_tests/sitewide/sw_constants.py | 8e78280c8cff751cdb25999355de6101293b24ef59ec9a0c450fe0df5336e882 |
| scripts/small_tests/sitewide/sw_constants_lock.py | 5d84fde70614ed9039c357e29d2ccd3f264fc84e36a88a1c41df6916addafa5a |
| scripts/small_tests/sitewide/sw_run.py | 3ef9ca5f37bcec776dbe67cca231060ca77b40ca1855a04cc0b0cd9e9b4cc47f |
| scripts/small_tests/sitewide/sw_pairs.py | 0be7d7744b31f40f0bb335e7a9199eb851c251ffcc3c9b2282be36e52867e116 |
| scripts/small_tests/sitewide/sw_rhythm.py | 441942738db800d5565e4ba19577713a250bb8f1abef89a6e9fcbcdbe06aa919 |
| scripts/small_tests/sitewide/swcommon.py | 9b935537b47bb7c44662c89ea0d912cd628f351646e573206932b903c6b5faaa |
| scripts/kwstudy/waves/wvcommon.py | fa6178447cd30b5061c6065cf760791d175aea65af8a0b3a62fc3a497b68dabd |
| scripts/small_tests/sitewide/sw_acts_from_dump.py (already run) | c7b796d5b657dec2cf18ffe9af4ad2da7f878b4273b5044041cd52385f82b894 |
