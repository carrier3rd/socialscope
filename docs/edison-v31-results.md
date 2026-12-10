# Edison sitewide v3.1 results, May 2026

Predictions: `docs/edison-v31-predictions.md` (frozen Dec 9 2026, f89b8e1). Scored Dec 9 2026, misses included.
Nothing in the predictions file was changed after May was read.

**Run.** `sw_v31.py` from a clean detached checkout of f89b8e1, on the PC, Dec 9 11:28-13:34 EST (7,590 s, exit 0,
peak working set 4.9 GB, peak commit 5.25 GB). Gap audit given as the fifth argument. 325,336,376 comments after
deleted and AutoModerator rows were dropped (converter: 349,577,451), 17,791,228 accounts, 422,286 subreddits,
31 days. Unit: comments; scope: one subreddit.

## Scored lines
The cut at the main point (60 s, core k 3) came from the **fallback** rule: `v31.fdr_cut` = 2e-3,
`v31.cut_rule_used` = "fallback_all_copies_0". No grid value met the FDR rule, because the real data flags 0
accounts at every value from 2e-3 down, and the copies flag almost as many as the real data at every looser value.

| Line | Prediction | Result | Verdict |
|---|---|---|---|
| V1 | at the cut, recall >= 0.80 for `small_exact` and `medium_exact` | 10/10, 10/10, 10/10 (1); 30/30 x3 (1) | **HIT** |
| V2 | at the cut, recall >= 0.60 for `sparse_exact` | 10, 10, 9 of 10 (29/30 = 0.97) | **HIT** |
| V3 | `cut_rule_used` = "fdr" and `fdr_cut` >= 1e-3 | "fallback_all_copies_0" at 2e-3 | **MISS** |
| V4 | at 1e-3: all nine copies flag 0, real <= 10 | copies 0 x9; real 0 | **HIT** |

3 of 4.

**Real and copy flags at the main point** (unique accounts; the nine copies listed in seed order):

| edge p | real | copies | FDR |
|---|---|---|---|
| 5e-2 | 16,605 | 15,436-15,759 | 0.94 |
| 2e-2 | 8,695 | 7,893-8,185 | 0.92 |
| 1e-2 | 3,736 | 3,451-3,630 | 0.95 |
| 5e-3 | 1,812 | 0 (copy 3), 1,246-1,644 (the other eight) | 0.70 |
| 2e-3 and stricter | 0 | 0 x9 | - |

At the loose values the real data and the copies look alike: almost everything flagged there is what shuffling seconds
within the minute also produces. Below that, nothing is flagged in either. June's 4 real flags at 1e-3 (one group of
4, judged scheduled streak comments) have no counterpart in May.

## Forecasts scored by this run (docs/edison-upgrades-predictions.md)
Recorded in `docs/edison-upgrades-results.md`. In short: U2 MISS (no FDR cut; real 0 at the fallback cut), U4 not
scorable (v4c not run), U5 HIT (0 flagged hours; scored from the gap audit), U6 HIT by a hair (289/720 = 0.4014),
U7 HIT (9 of 9 points, six of them at fallback cuts with 0 real flags), U8 MISS (part a), U3 not scorable (no
flagged groups to review).

## Reported, not scored
- **Recall at the cut, per scenario** (seeds 1, 2, 3; planted accounts 30 except small/sparse 10): small_exact 1;
  medium_exact 1; sparse_exact 29/30; medium_jitter5 0; medium_lag3 0; medium_lag60 4, 0, 0 (2/45);
  medium_lag300 0, 18, 0 (1/5); cross_sub_exact 0.
- **medium_lag300 seed 2 (18 of 30) is unexplained.** Members of a 300-second lag event spread over up to five
  minutes, so a planted pair shares few minutes and its chance rate is low; two chance same-second coincidences may
  then pass 2e-3. That is a guess, not checked. medium_lag3, whose members share the event's minute, gets 0. U6's hit
  rests on this one seed and on medium_lag60 seed 1: without them U6 would be 0.375, a miss.
- **Robustness grid** (point: rule, cut, real flags at the cut): b30_k2 fdr 2e-3 (10); b30_k3 fallback 2e-3 (0);
  b30_k4 fallback 1e-2 (0); b60_k2 fdr 1e-4 (10); b60_k3 fallback 2e-3 (0); b60_k4 fallback 5e-3 (0); b120_k2 fdr
  1e-4 (20); b120_k3 fallback 2e-3 (0); b120_k4 fallback 5e-3 (0). P1 and P2 hold at all nine.
- **Gap audit:** 0 flagged hours, so no planted event hour falls in one. May's overall missing-ID share is 0.48%
  (1,682,494 IDs), median hourly missing share 0.475%, no repeated IDs.
- Comments in seconds skipped by the 50-accounts-per-second cap: 51.

## What this means
- **Power holds, again.** On a second month no test had read, the same-second test finds every small and medium
  planted operation and 29 of 30 sparse accounts, with nine shuffled copies flagging nothing at the cut.
- **The FDR cut did not do what it was added for.** It was meant to loosen v3 safely and surface more leads (U2:
  10-300). On May there is no loose value where real flags clearly exceed the copies: FDR is 0.70-0.95 wherever
  anything is flagged. So May has no same-second group that the copies cannot explain, at any cut on the grid. That
  is a statement about this test on this month, not a finding that May had no coordination: the test cannot see
  delays of even one second or cross-subreddit operations (jitter5, lag3 and cross_sub all 0).
- **The fallback did all the work** at six of nine robustness points. Those points hit with 0 real flags, so U7's 9/9
  shows recall survives the alternative settings; it does not show the FDR rule works at them.
- **U6 is a narrow and partly lucky hit** (see above).

## Addendum, Dec 9 2026 (~21:00 EST): why medium_lag300 seed 2 and medium_lag60 seed 1 were flagged
Diagnosis run after scoring, at the owner's request; no verdict above changes. Script:
`scripts/small_tests/sitewide/diag_lag_filler.py` (replays every planted run from its fixed seed on May; aggregates
only).
- **Cause: a planting artefact, not the lag.** Besides its events, each planted account gets "filler" comments
  whose times are drawn with replacement from the real comment times of its home subreddits (`plant_rows`, the
  `per` loop, unchanged since Edison 1). When a home subreddit is small, fillers of different planted accounts land
  on the same real timestamp far more often than the minute chance model (1 in 60 within a minute) expects.
- **Evidence.** Planted-planted same-second pairs, by source:
  - lag300 seed 2: 34 event-event, 48 event-filler, 60 filler-filler; 20 planted pairs with 2 or more.
  - lag60 seed 1: 27, 30, 57; 15 pairs.

  Both runs have a small home subreddit (its top 100 seconds hold 7.6% and 7.7% of its comments). Runs whose home
  subreddits are all large have 0-1 such pairs and flag nothing (lag300 seed 1, lag60 seed 2). Real flags rose by 9
  and 5 in those two runs, consistent with fillers landing on real comments' timestamps.
- **Consequences.**
  - **U6's hit is an artefact.** It stays scored as HIT, but it does not show that v3 sees any delayed operation.
    Without the artefact U6 would be at most 0.375, a miss.
  - The exact scenarios' recall rests on event-event pairs (small_exact and sparse_exact: 0-3 filler pairs), so
    V1, V2 and June's P1/P2 are not affected in substance.
  - Any blind-spot scenario can be lifted the same way, so future planted harnesses must fix the filler draw
    (design 19F).
