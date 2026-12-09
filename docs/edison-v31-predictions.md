# Edison sitewide v3.1 predictions, May 2026 (FROZEN)

**Status: FROZEN Dec 9 2026 with the owner's OK ("yes freeze it and run may").** Text copied unchanged from draft 2 (fcb6227, `docs/drafts/edison-v31-predictions-draft.md`) apart from this status line, the title and the checklist. Never edited from here on; additions only as dated addenda at the end. (Draft 1: 9c46e79.) Nothing here counts until this text is copied unchanged (apart
from the title, this status line and the checklist) to `docs/edison-v31-predictions.md`, committed and pushed
**before sw_v31.py reads May 2026**. Once frozen it is never edited; additions only as dated addenda at the end.
Results, misses included, go in `docs/edison-v31-results.md`.

**What has been seen of May.** The converter's counts (`acts_2026-05/manifest.json`: 349,577,451 comments in 31
UTC day files, 0 unreadable lines, 0 outside the month) and, by mistake, the gap audit's headline in its
STATUS.txt (design 19E). No May pair, flag, profile, recall or copy number exists. Because the gap-audit result
was seen, **this file has no gap-audit line** (owner, Dec 9). The Dec 7 forecast U5 was registered before the
audit ran and is scored with the other forecasts in `docs/edison-upgrades-results.md`.

Design: `docs/drafts/edison-sitewide-design.md`, sections 19A (v3.1), 19C (development week), 19D (cut fallback),
19E (May named, U5 dropped). Forecasts this run scores: `docs/edison-upgrades-predictions.md` (U2, U4, U6, U7, U8;
registered Dec 7 2026, before v3.1 was built). Earlier run: June 2026, `docs/edison-sitewide-predictions.md` and
`docs/edison-sitewide-results.md` (6 of 6).

## What changed after the review of draft 1
Fresh-clone review (Antigravity, Gemini 4 Neon High, read-only, of 9c46e79, Dec 9 2026). Each point checked against
the code before it was used. No crash, memory, data, leakage or privacy problem found. Changes:
- **Hash table:** `scripts/small_tests/same_second_pairs.py` was missing. swcommon.py imports its `poisson_sf`
  (used near each grid value). Added. (June's frozen table also left it and `rhythm_reference.py` out; neither file
  has changed since.)
- **U6 cannot reasonably hit, and U8(b) cannot miss** (stated, not changed: both forecasts were registered Dec 7 and
  are never edited). U6 is the mean over eight scenarios; the three exact ones can give at most 3/8 = 0.375, below
  U6's lower bound of 0.40. Reaching 0.40 needs the five delayed or cross-subreddit scenarios to add 0.20 between
  them, which a same-second test is not built to do. So U6 is expected to miss and U8(b) (mean < 0.60) to hold
  whatever happens. The eight-scenario mix was fixed on Dec 8 (design 19A), after U6; the forecast was not checked
  against it then. U8 in practice turns on part (a).
- **No cut and fallback, spelled out:** U8 added to the no-cut rule; exact fields named for U8 (a)-(c); U7 can count
  points whose cut came from the fallback.
- **Known limits:** two properties of the fixed grid added (the 120-second point underprices chance in the minute
  copies; the 30-second point never accepts a pair with only 2 shared seconds at 1e-3).

## What is tested
**v3.1** = v3 unchanged (same second, same subreddit, chance from shared subreddit-minutes, at least 2 shared
seconds per pair, 3-core, at most 50 accounts per second) plus:
1. nine shuffled copies (seconds re-drawn within the minute, seeds 1-9) instead of one;
2. a grid of edge p values (5e-2 down to 1e-10) and a cut chosen by rule: the loosest value with real flags >= 1
   and decoy FDR <= 0.10 (FDR = mean copy flags / real flags, unique accounts). If none qualifies, the fallback
   is the loosest value at which all nine copies flag 0 (design 19D). If neither exists, there is no cut. The
   output names the rule used (`v31.cut_rule_used`: "fdr", "fallback_all_copies_0" or "none");
3. harder planted operations: June's five v3 scenarios plus three lag scenarios (medium size, each member after
   the first posts 1 to L seconds later, L = 3, 60, 300), three seeds each, 24 runs;
4. a robustness grid of nine points (chance block 30, 60, 120 s x core k 2, 3, 4), each with its own cut by the
   same rule. (60 s, k 3) is v3.1 itself.

**Unit: comments.** Rows whose author is deleted or AutoModerator are dropped. **Scope: one subreddit.** Not
tested: ST-01 (it was scored on June and is not part of v3.1), the 10-second test (failed sitewide; v4j parked).

## Data
- **Scoring month: May 2026** (UTC, May 1 00:00 to June 1 00:00). No Edison test has read May sitewide or per
  subreddit. Outside the sealed (Oct 6-19 2026) and locked (Nov 3 2026 on) windows, and not the development month
  (September 2026). June 2026 was read by the June run; May was not.
- **Source:** Academic Torrents RC_2026-05.zst (47,844,685,635 bytes, torrent
  55199eff9368cde1f5c1262dd7c1af09f7503ea5), converted Dec 9 2026 by `sw_acts_from_dump.py` (sha256 c7b796d5...,
  the June converter) to `acts_2026-05/acts/2026-05-DD.npz.zst`, same hashing as June (salt check matched). The dump
  was deleted after the conversion and the gap audit. The acts tables are private.

## How it is run
On the PC, from a clean checkout of the frozen commit, with the project venv's Python 3.12:

    python -I scripts/small_tests/sitewide/sw_v31.py <data>/sitewide/acts_2026-05 <data>/sitewide/may_v31/work <data>/sitewide/may_v31/out.json 2026-05 <data>/sitewide/gap_audit_2026-05/out.json

The fifth argument hands the gap audit's flagged hours to the driver, which reports per planted run how many event
hours fall in a flagged hour (context only; nothing is dropped and nothing is scored from it). The run is detached
with a STATUS file, a jobs.tsv row and a heavy_jobs marker. After an interruption it reuses finished data-set tables
and planted runs. The output's `status` field is a fixed string in the code ("DEVELOPMENT ONLY (no predictions
file)") and is not part of the scoring; `frozen_for_v31` will read true. **Nothing is chosen on May except the cut,
which the code picks by the rule above.**

## Scoring rules
- **Field names** are those of `out.json`. "The cut" = `v31.fdr_cut` (the value chosen by the FDR rule or the
  fallback); "the main point" = `robustness_points.b60_k3`.
- **Recall** for a scenario = `robustness_points.b60_k3.at_fdr_cut.recall.<scenario>.mean_recall_exact` (exact mean
  over seeds 1-3 of planted_flagged / planted_accounts). Each scenario named on a line must meet the bar on its own.
- **Real flags** come from the real data set only, never from real accounts flagged inside a planted run.
- **No cut** (`v31.fdr_cut` null, `cut_rule_used` "none"): every line evaluated at the cut (V1, V2, U2, U6, U8) is
  a miss, not "not scorable". In that case the code writes the string "no cut" in `v31.U2_real_flagged_at_fdr_cut`,
  `v31.U6_mean_recall_at_fdr_cut` and `robustness_points.b60_k3.at_fdr_cut`, and does not write
  `v31.U6_mean_recall_exact`.
- **Fallback cut** (`cut_rule_used` "fallback_all_copies_0"): this only happens when real flags are 0 at that cut
  (otherwise the FDR rule would have qualified there). V1, V2 and U6 are evaluated at it; V3 and U2 miss. A run that crashes, runs out of memory or disk, or stops makes the lines it did not reach
  "not scorable"; fixes follow the failed-run rule (only changes that make the code run, a dated addendum here
  before any May result is seen, then a rerun).
- No line is changed, dropped or reinterpreted after May is read.

## Predictions (v3.1's own lines)
- **V1.** At the cut, recall >= 0.80 for `small_exact` and for `medium_exact`. (June at 1e-3: 1.00 and 1.00.
  September week at 1e-3: 0.97 and 0.47.)
- **V2.** At the cut, recall >= 0.60 for `sparse_exact`. (June: 1.00. September week: 0.00.)
- **V3.** `v31.cut_rule_used` = "fdr", and `v31.fdr_cut` >= 1e-3 (the FDR cut is the June value or looser). (June:
  real 4 at 1e-3 with its one copy at 0. September week: real 0 at every value from 1e-2 down, so no FDR cut on a
  week.)
- **V4.** June rule for continuity, at the main point and 1e-3 (`v31.june_rule`): every one of the nine
  `copies_flagged` is 0, and `real_flagged` <= 10. (June: copy 0, real 4. September week: copies all 0, real 0.)

## Forecasts scored by this run (from docs/edison-upgrades-predictions.md, Dec 7 2026)
Field names fixed here; the forecasts' wording governs, and their results go in `docs/edison-upgrades-results.md`.
- **U2** (10 <= real flagged <= 300 at the loosest cut with FDR <= 0.10): `v31.U2_real_flagged_at_fdr_cut`, scored
  only if `v31.cut_rule_used` = "fdr". If the cut came from the fallback, there was no FDR cut, and U2 misses.
- **U4** (v4c stays noisy): **not scorable on May.** sw_v31.py does not compute v4c. Stated, not run.
- **U6** (mean recall over the eight scenarios between 0.40 and 0.60): `v31.U6_mean_recall_exact` (exact fraction),
  at the cut (FDR or fallback). No cut: miss. Expected to miss: see "What changed" (at most 0.375 from the exact
  scenarios).
- **U7** (at least 80% of grid points hit): `robustness.share_hit` >= 0.80 (at least 8 of 9 points with P1 and P2
  both holding at that point's own cut). A point whose cut came from the fallback (real flags 0 there) counts as a
  hit if P1 and P2 hold at it; a point with no cut is a miss and stays in the nine.
- **U8** (compared with June: more flagged leads, lower mean planted recall, FDR at every reported cut): all three
  of (a) `v31.cut_rule_used` = "fdr" and `v31.U2_real_flagged_at_fdr_cut` > 4 (June's real flags); (b)
  `v31.U6_mean_recall_exact` < 3/5 (June's mean over its five v3 scenarios at 1e-3: 1, 1, 1, 0, 0); (c) for every
  entry of `robustness_points.b60_k3.by_edge_p` with `real_flagged` >= 1, the same grid value in
  `v31.fdr_by_edge_p` has a non-null `fdr`. Parts (b) and (c) cannot miss (see "What changed"); U8 turns on (a).
- **U3** (at least half of the reviewed flagged groups are scheduled or tool-driven): scored after a person reviews
  the flagged groups privately; the result is published as an aggregate share only. No account or subreddit named.
- **U5**: not here (see above).

## Expected misses and reported numbers (stated, not scored)
- Per-scenario recall at the cut for `medium_jitter5`, the three lag scenarios and `cross_sub_exact` (all near 0 for
  a same-second test; `medium_lag3` may catch some, because two later members can land in the same second).
- Real and copy flags at every grid value and every robustness point; real group sizes; which rule chose each cut.
- Planted event hours inside the gap audit's flagged hours.
- Counts: comments, accounts, subreddits, run time, peak memory.

## Known limits
- **Week to month for the new parts.** v3.1 has run on one development week only (2,007 s, peak working set
  1.9 GB, work folder 165 MB, 79.3 million comments). May has 4.4 times the rows. Expected about 2.5-4 hours; memory
  and disk at month size are untested. A failure stops the run; it does not change it.
- **The cut rule is new.** On the September week neither rule gave a cut with real flags (the FDR rule had no
  value; the fallback would land where real flags are 0). V3 is the line most exposed to that.
- **Nine copies are not full "no coordination" baselines.** They keep each account's minutes and subreddits and
  re-draw only the second, so they price chance within the minute, nothing coarser.
- **Real flags are leads, not false alarms and not findings.** What they are (U3) needs a person's review and stays
  private apart from an aggregate share.
- **Two properties of the fixed robustness grid** (design 19A; not bugs). All nine points share the same minute
  copies. At the 120-second point the chance rate is S0_120 / 120, half the within-minute rate the copies actually
  have when a pair shares only one minute of the block, so copies can flag more there and force a stricter cut or
  none. At the 30-second point a pair with 2 shared seconds has lambda >= 1/15 and P >= 2.1e-3, so it is never an
  edge at 2e-3 or stricter. Both expose U7, mainly at `b120_k2`.
- **The gap audit is context only**, and its May result was seen before this file (design 19E).

## What a result would mean
- V1, V2: v3's same-second power holds on a second unseen month, now with a cut chosen by rule instead of fixed.
- V3, V4: the FDR rule can loosen v3 on a full month without the copies flagging, and June's 1e-3 line still
  holds against nine copies instead of one.
- U6 and the reported lag/jitter numbers: how much of a realistic mix of operations a same-second test cannot see.
  They say nothing about how real operations look.

## Freeze checklist
- [x] Independent fresh-clone review of draft 1 (9c46e79; Gemini 4 Neon High, Dec 9): no blocking bug; hash table
      gap fixed; U6/U8 arithmetic and the no-cut/fallback rules written into draft 2; every finding checked against
      the code. Minor notes left as they are: sw_v31.py's docstring still says V31_FROZEN_MONTHS is empty; STATUS.txt
      repeats the cut at the end of the run; `planted_events_in_flagged_hours` counts distinct hours; work-folder
      caches are not stamped with the month (the run uses a fresh folder).
- [x] Owner's OK (Dec 9 2026: "yes freeze it and run may").
- [x] SHA-256 of every file below recomputed from `git show fcb6227:<path>` (Dec 9 2026): all 17 match the table; no code changed since 4033e7b.
- [x] `docs/edison-v31-predictions.md` committed and pushed before sw_v31.py reads May.

SHA-256 of each file as committed at 4033e7b (constants VERSION 7; recomputed at the freeze commit):

| File | SHA-256 |
|---|---|
| scripts/small_tests/sitewide/sw_constants.py | 37a83b5721249e27665830e2f04ef3c301cc923fbb9a14136672f490053c6dfa |
| scripts/small_tests/sitewide/sw_constants_lock.py | 50814ed994bc5631fa072be4c5276f6436a29ccb4e2ec2dccf708bf9e6bfb453 |
| scripts/small_tests/sitewide/sw_v31.py | b6a2ef491e66de9d33a38a4cfefddb3320d90e4e443d182fa8cecd25a3669d33 |
| scripts/small_tests/sitewide/sw_run.py | 3ef9ca5f37bcec776dbe67cca231060ca77b40ca1855a04cc0b0cd9e9b4cc47f |
| scripts/small_tests/sitewide/sw_pairs.py | 0be7d7744b31f40f0bb335e7a9199eb851c251ffcc3c9b2282be36e52867e116 |
| scripts/small_tests/sitewide/sw_rhythm.py | 441942738db800d5565e4ba19577713a250bb8f1abef89a6e9fcbcdbe06aa919 |
| scripts/small_tests/sitewide/sw_v4i.py | 10b999a7bb0caa5abbae114b2465efe786391d815cd1de591a7d13e5c4b0bddf |
| scripts/small_tests/sitewide/sw_v4redesign.py | 6f20fb6a9de0f33261bacbcf23b2ad1743695f435e699b8e0fb60d7e630868da |
| scripts/small_tests/sitewide/swcommon.py | 9b935537b47bb7c44662c89ea0d912cd628f351646e573206932b903c6b5faaa |
| scripts/kwstudy/waves/wvcommon.py | fa6178447cd30b5061c6065cf760791d175aea65af8a0b3a62fc3a497b68dabd |
| scripts/small_tests/st01_rhythm.py (imported by sw_run) | c65aae1a77612bd5aa2111e063c8b7dd32725205587dfdf0b74dc92328a9d58a |
| scripts/small_tests/st01_min_session.py (imported by sw_run) | 6c2625136b27901800053ae4fef8f8ee74a0798289eb50a2bfd1271d8bd17b0c |
| scripts/small_tests/same_second_pairs.py (imported by swcommon) | ccdf0f91709965b37edc4cb36dc4c999bd596ad6548603dd17a17b77380ec097 |
| scripts/small_tests/same_second_baseline.py (imported) | 6bd71d59f9a922183ad7edb67cee32fb56a028753d5c38a7e8d336ccd876d9e8 |
| scripts/small_tests/rhythm_reference.py (imported) | 9831ef366d5d8799bd45c11366d6d394458616b91a30c4ae3c03263cb4c32943 |
| scripts/small_tests/sitewide/sw_acts_from_dump.py (already run) | c7b796d5b657dec2cf18ffe9af4ad2da7f878b4273b5044041cd52385f82b894 |
| scripts/small_tests/sitewide/sw_gap_audit.py (already run) | 888664f7024365bf7134808396bb1754cb37e03500930c973d30e82c2b2e4546 |
