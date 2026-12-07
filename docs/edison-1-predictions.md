# Edison 1 predictions (frozen Dec 6 2026)

Registered prediction. Committed and pushed before any July 2026 comment was read: up to this commit only file
names, sizes and the pull's error lines had been looked at. This file is never edited; anything later goes at the
end as a dated addendum, and results go in `docs/edison-1-results.md`, misses included.

It was rewritten once before freezing, after an independent pre-freeze review (a fresh-clone read by Gemini 4 Neon
High of commit 0a184ff; findings checked against the code before acting), approved by the owner as "draft 2" on
Dec 6 2026, and then read a second time by the same reviewer at commit 3de3e65 (fixes only): no blocking bug, one
wording point on P12, taken up below. What a success would and would not mean is written down beforehand in
`docs/edison-1-implications.md`.

## What changed between draft 1 (0a184ff) and this file
- **Three code bugs fixed (commit 0f31845), all found by the review:** planted co-reply times were overwritten about
  half the time, so the "office-hours" planted group was only about 55% office hours; the tail probability rounded
  anything below about 1e-16 to 0; the group office check ran only in ST-02 v1, not v2. Loaders now also skip a
  comment id they have already loaded, because July's weeks are back to back.
- **ST-02 v2 was rerun on the development weeks** with the fixes (numbers below). The ST-13 and ST-01 development
  runs were not rerun: the probability fix only changes values below 1e-16 (their cut was 1e-3) and the
  development weeks are not adjacent, so de-duplication cannot change them.
- **Predictions reworded** so each names its script, scenario and output field. P7's scheduler line is no longer
  scored (it cannot fail); P8's real-flag line is a flat cap (the old one had about a 1-in-7 chance of failing by
  luck); P12 is scored from v2's own groups. Two weak development results that draft 1 left out are now listed
  under expected misses.

## What is tested
| Test | Version | Script |
|---|---|---|
| ST-13 same-second co-posting | v3 (exact second, 3-core) | scripts/small_tests/same_second_pairs.py |
| ST-13 near-simultaneous co-posting | v4c (within 10 s, >= 3 co-postings, cut from shuffled copies) | scripts/small_tests/same_window_calib.py |
| ST-01 timing rhythm | SEC; MIN2 | scripts/small_tests/st01_rhythm.py, st01_min_session.py |
| ST-02 co-reply | v2 (groups span two subreddits) with its group office check | scripts/small_tests/st02_coreply_v2.py |

Shared code they import: same_second_baseline.py, same_window_pairs.py, same_window_hour.py, rhythm_reference.py,
st02_coreply.py. Not included: ST-01 SLEEP (killed), ST-01 OFFICE per account (wrong level), ST-04 (parked).

## Data
- **Scoring month:** July 2026, four 7-day weeks Jul 1-28 (Eastern days), the 18 subreddits of the development
  weeks, pulled from Arctic Shift with scripts/reddit_pull.py on Dec 5-6 2026. Five comment files failed in the
  first pass (Arctic Shift time-outs) and were completed by resumed retries. Each week folder now holds 18 comment
  zips and 18 post zips (70-74 MB of zips per week).
- **Why July:** the only whole month no Edison test has read (development: weeks of Aug 18, Sep 8, Sep 22; ST-04
  read all of September) and that no other study's lock covers.
- **Unit:** comments in every test; ST-02 counts only comments that reply to a comment. Posts are not used.

## How it is run
From the repo root at the frozen commit, with W1..W4 the four July week folders in date order:
1. `python -I scripts/small_tests/same_second_pairs.py OUT/v3.json W1 W2 W3 W4`
2. `python -I scripts/small_tests/same_window_calib.py compute OUT/v4c 10 W1 W2 W3 W4`, then
   `python -I scripts/small_tests/same_window_calib.py sweep OUT/v4c` (scored file: OUT/v4c/sweep.json)
3. `python -I scripts/small_tests/st01_rhythm.py OUT/st01.json W1 W2 W3 W4`
4. `python -I scripts/small_tests/st01_min_session.py OUT/min2.json W1 W2 W3 W4`
5. `python -I scripts/small_tests/st02_coreply_v2.py OUT/st02.json W1 W2 W3 W4`
The four folders are passed separately: the scripts scale planted events by the number of folders.
**The cut is chosen on July, by rule, not by result:** v4c and ST-02 v2 pick their cut as the loosest grid value at
which every shuffled copy of July flags no account. Real flags and planted recall play no part in that choice.
Nothing else is set on July.

## Scoring rules
- "Recall" for a scenario = the mean of the script's printed `recall` values over its three seeds. Each scenario
  named on a line must meet the bar on its own.
- "Real flags" = the real-comments-only run, never the real accounts flagged inside a planted run.
- If a cut rule finds no cut (P4 or P9 misses), the lines that depend on that cut are "not scorable".
- A run that crashes makes its lines "not scorable" with the reason; the fix and a rerun follow the failed-run rule
  (fixes only to make code run, written up as a dated addendum, before any result has been seen).

## Predictions
**ST-13 v3** (OUT/v3.json)
- P1. `v3_recall` >= 0.80 for `small_exact` and for `medium_exact` (dev, three weeks: 1.00 and 1.00).
- P2. `v3_recall` >= 0.60 for `sparse_exact` (dev: 0.90-1.00).
- P3. `v3_real_only.accounts_flagged` <= 5 and `v3_real_seconds_redrawn.accounts_flagged` = 0 (dev: 0 and 0).

**ST-13 v4c** (OUT/v4c/sweep.json)
- P4. `chosen_cut` is not null (dev: 1e-3). A precondition more than a test: it can hardly miss.
- P5. At the chosen cut, recall >= 0.80 for `plant_small_exact` and `plant_medium_exact`, and >= 0.70 for
  `plant_medium_jitter5` (dev: 1.00, 0.97-1.00, 0.80-1.00).
- P6. `at_chosen.real.flagged` <= 5 (dev: 0).

**ST-01** (OUT/st01.json, OUT/min2.json)
- P7. `real.SEC` <= 2 x `real_seconds_redrawn.SEC` + 5 (dev: 12 vs 10). Loose: it allows about twice the chance
  rate. (`sched_exact` recall is reported but not scored: the planted scheduler is caught by arithmetic.)
- P8. `real_min2` <= 20 (dev: 7 of 4,307 eligible accounts, against 2-3 by chance), and `min2_recall` >= 0.50 for
  `sched_quarter` (dev: 0.65-0.85).

**ST-02 v2** (OUT/st02.json)
- P9. `chosen_cut` is not null (dev: 1e-3). A precondition, as P4.
- P10. At the chosen cut, recall >= 0.80 for `op_small`, `op_medium` and `op_medium_office` (dev after the fixes:
  1.00; 0.90-0.93; 0.87-0.93).
- P11. `at_chosen.real.flagged` <= 10 (dev: 0; one single-subreddit group dropped by the two-subreddit rule).
- P12. Group office check, from `group_office`: in each of the three `op_medium_office` runs there is at least one
  planted group (`planted` true), and every planted group there has `random_groups_at_or_above` <= 0.05 (dev:
  office share 0.99, 0.000 in all three). Across the six `op_small` and `op_medium` runs, at most one planted group
  has `random_groups_at_or_above` <= 0.05 (dev: none; 0.57-0.85). A planted group with `office_share` null is left
  out; an office run with no scorable planted group (none, or only groups with `office_share` null) is a miss.

## Expected misses (stated, not scored)
- ST-13 v4c: the sparse exact-second operation (dev: 0%, 0%, 100%); +-10 s jitter is found only partly (dev:
  73-93%, not predicted); +-30 s jitter 0%.
- ST-02 v2: the sparse operation (dev after the fixes: 40-60%); replies spread over 30 minutes (0%); an operation
  confined to one busy subreddit (0%).
- ST-01 MIN2: runs every 15 minutes are caught about half the time.

## Known limits (from the review; not fixed, stated)
- **Shuffled copies are not full "no coordination" baselines.** ST-02's author shuffle breaks who-talks-to-whom, so
  a real circle of friends who answer each other across two of these subreddits (for example a streamer's two
  communities) would be flagged as a group; P11 is where that would show. The session shift in MIN2 keeps bursts
  but not clock-anchored habits (a show that starts on the hour).
- **v4c skips 10-second windows holding more than 50 comments** while still counting those comments in the chance
  rate, so co-posting inside a very busy burst is under-counted (conservative for real flags, can cost recall).
- **v4c's minute-shuffled copies keep live-thread bursts**, so a busy live thread in July could push the chosen
  cut stricter than 1e-3; development notes show recall on medium operations drops from 1e-5.
- **ST-01 plants at uniform times across the span**, and July's four weeks are back to back while the development
  weeks had gaps, so planted accounts are about twice as dense in time as in development.
- The group office check compares against random groups pooled by comment count; a few very active accounts can
  dominate a random group.
- The v4c pair tables (`OUT/v4c/*.pkl.gz`) hold accounts as integers in load order; they stay private.

## What a result would mean
- Planted recall checks that the method still works on new data with the same rules. It cannot say how real
  operations look: the planted ones are our own model of them.
- The real-flag lines are the false-alarm check on a month the tests never saw. Few real flags do not show there
  were no operations in these subreddits in July.
- The 18 subreddits are not Reddit. A sitewide version is the next step (owner, Dec 5 2026).

## Freeze checklist
- [x] Independent fresh-clone review of draft 1; findings checked; fixes in 0f31845 and in this draft.
- [x] July pull complete; file counts and sizes recorded above without opening the files.
- [x] Owner's OK on draft 2 (Dec 6 2026).
- [x] Second independent read of the fixes (commit 3de3e65): no blocking bug.
- [x] SHA-256 of every script below.
- [x] This file committed and pushed before any July file is read.

Low-severity notes from the second read, left as they are (changing code now would need a third read): the group
office check would crash if a flagged group had more accounts than there are real accounts with 30 comments;
planting would loop forever on an input with no weekday office-hours comments; about 1% of the office-hours
group's event replies spill past 18:00 by up to 10 minutes. None can occur on four weeks of these 18 subreddits. If
one does, the run is a failed run under the scoring rules above.

SHA-256 of each script as committed (the content of `git show 1f72e16:<path>`; the scripts were last changed in
0f31845). The run uses these exact files.

| Script | SHA-256 |
|---|---|
| scripts/small_tests/same_second_baseline.py | 6bd71d59f9a922183ad7edb67cee32fb56a028753d5c38a7e8d336ccd876d9e8 |
| scripts/small_tests/same_second_pairs.py | ccdf0f91709965b37edc4cb36dc4c999bd596ad6548603dd17a17b77380ec097 |
| scripts/small_tests/same_window_pairs.py | 40174c014468df2193c48efe6089a790ec0f5b7b899f35fa460c7795f2a3fa29 |
| scripts/small_tests/same_window_hour.py | ffc9c560e3b750d90ddcad6d014196544308c9d1f578fc5cb6fc35ac3247ac58 |
| scripts/small_tests/same_window_calib.py | 4c3b729de7e55ad1242bbe2068c24e953d474ef5b0bc4c869d9f7035a48bea5f |
| scripts/small_tests/rhythm_reference.py | 9831ef366d5d8799bd45c11366d6d394458616b91a30c4ae3c03263cb4c32943 |
| scripts/small_tests/st01_rhythm.py | c65aae1a77612bd5aa2111e063c8b7dd32725205587dfdf0b74dc92328a9d58a |
| scripts/small_tests/st01_min_session.py | 6c2625136b27901800053ae4fef8f8ee74a0798289eb50a2bfd1271d8bd17b0c |
| scripts/small_tests/st02_coreply.py | 453aa08eeaeb6e5dafa99fa6d594e9beae979c61b5d5b9959692d0e638caa80f |
| scripts/small_tests/st02_coreply_v2.py | 2145fe3c26a0827a9179539e8ecf8bd1c9ea28505a260c9cc73a778b51503313 |
