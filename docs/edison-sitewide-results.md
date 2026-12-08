# Edison sitewide results, June 2026

Scored Dec 7 2026 against `docs/edison-sitewide-predictions.md` (frozen Dec 7 2026, commit fc775c6), mechanically
and with nothing changed after the data was read. **6 of 6 predictions HIT.**

## The run
- Code: a clean, detached checkout of the frozen commit fc775c6; the working copies of every hashed file were checked
  against the predictions file's SHA-256 table before the run.
- Ran on the PC Dec 7 2026, 16:02 to 20:05 EST (14,589 s), with no errors and an empty stderr.
- Input: June 2026 (UTC), all comments.
  - 324,171,455 comments after deleted and AutoModerator rows are dropped (the converter counted 347,582,376 before
    dropping them).
  - 17,811,501 accounts and 408,690 subreddits.
  - 2,170,205 accounts eligible for ST-01 (at least 30 comments in June).
- The output's `status` field reads "DEVELOPMENT ONLY (no predictions file)". As the predictions file says, that is a
  fixed string in the code and is not part of the scoring.
- Aggregate output only. No account, hash or subreddit is named here.

## Scored lines

| Line | Prediction | Result | Verdict |
|---|---|---|---|
| P1 | v3 recall >= 0.80 for `small_exact` and `medium_exact` | small_exact 10/10, 10/10, 10/10 (mean 1.00); medium_exact 30/30 x3 (1.00) | **HIT** |
| P2 | v3 recall >= 0.60 for `sparse_exact` | 10/10 x3 (1.00) | **HIT** |
| P3 | `v3.null_minute_1.accounts_flagged` = 0 and `v3.real.accounts_flagged` <= 10 | copy 0; real 4 (one group of 4) | **HIT** |
| P4 | `st01.real.SEC` <= 2 x `st01.real_seconds_redrawn.SEC` | 4,810 vs 4,243 (ratio 1.13; line 8,486) | **HIT** |
| P5 | `st01.real.MIN2` <= 3 x max(`null_sessions_shifted.MIN2`, `null_minutes_redrawn.MIN2`) | 4,063 vs max(1,972, 1,104) = 1,972 (ratio 2.06; line 5,916) | **HIT** |
| P6 | MIN2 recall >= 0.50 for `sched_quarter` | 1.00, 0.90, 0.75 (mean 0.88) | **HIT** |

Recall comes from the exact counts (`edge_p.planted_flagged / planted_accounts` for v3; `min2_recall` for ST-01), as
the scoring rules require.

## Expected misses and reported numbers (stated, not scored)
- **v3 blind spots, as predicted:** `medium_jitter5` 0/30 in all three seeds (a few seconds of delay); `cross_sub_exact` 0/30 in all three
  (same second, different subreddits: the stated blind spot of subreddit scope).
- **ST-01 other scenarios, as predicted:** `sched_exact` is caught by SEC 1.00 x3 (and by MIN2 0.00, as designed);
  `sched_every15` MIN2 0.65, 0.65, 0.60 (development week: 0.43).
- **v3 counts:** 19,205,182 account pairs shared at least one second; 307,420 survived the lossless pre-filter
  (295,423 in the copy); 51 comments fell in seconds over the busy cap. The 4 real flagged accounts form one group of 4.
  That is a lead for review, not a finding.
- **v4c (10-second test), reported as a test that fails sitewide:** **no cut** in the grid (1e-3 to 1e-20).
  - The three minute copies flag about 97,000 accounts at 1e-3 and still 325-336 at 1e-20. The real data flags
    80,586 and 534 at those cuts.
  - The hour copies flag 0-8 at 1e-3 and 0 from 1e-6 on.
  - This is the same failure as on the development week (design section 15), larger at month scale. Nothing is
    concluded from v4c's real flags.
  - The busy cap skipped 604,154 comments (0.19%).
- **Run time by stage (s):**

  | Stage | Seconds |
  |---|---|
  | census | 37 |
  | pair passes | 354-472 each |
  | profiles | 79 |
  | planted runs | 9,143 |
  | rhythm | 602 |

## What it means (as the predictions file set out)
- **P1 and P2.** The sitewide same-second test (v3) keeps Edison 1's power on a full month: it finds small, medium and
  sparse planted operations that post in the same second.
- **P3, P4 and P5.** The false-alarm side holds on a month the tests never saw, against Reddit-wide chance.
  - v3 flags 4 real accounts against 0 in its copy.
  - The rhythm counts sit close to their redrawn copies: SEC 1.13x, MIN2 2.06x, both under their lines.
  - This does not show that June had no operations. It shows that these tests do not fire much beyond chance at
    this scale.
- **P6.** The minute-of-hour test still finds quarter-hour schedules at month scale.
- **Limits that still apply.**
  - v3 sees only exact-second, same-subreddit co-posting; any delay or a cross-subreddit operation is invisible to it.
  - The 10-second test remains failed. Three redesigns are being tested on the development week (design section 17).
  - Planted operations are synthetic. Real operations may look different.

## Addendum, Dec 7 2026: what the 4 real v3 flags are (private review, aggregate)
The owner asked for a look at the one flagged group. Its four accounts were re-derived from the frozen run's own work
files with the frozen code. Each of the group's 6 pairs shared exactly 3 seconds; chance expected 0.07-0.18 per pair.
- **All 9 shared seconds fall in one thread**: a pinned daily check-in thread in a community about keeping Reddit
  activity streaks. In it the accounts comment at 14:00:01-14:00:03 UTC on most days. The gaps between their comments
  there are 86,399-86,401 s (one day, give or take a second); all four hit the same second once.
- Outside that thread the four look ordinary: 38-66+ comments each in June, spread over 112 subreddits and 211
  threads, active on all 30 days.
- **Reading:** each account runs a daily scheduled comment at the same clock time (likely the same streak-keeping
  tool or setting). That is automation, which the test is built to catch, but it is not an influence operation.
  Scheduled "keep my streak" posting is therefore a known innocent source of same-second co-posting.
- When leads are reported, daily check-in and streak threads should be shown as their own category.
- No account, subreddit or thread is named here: naming them would identify flagged accounts, which stay unpublished.
  This does not change any scored line (P3 counted flags, not their nature).
