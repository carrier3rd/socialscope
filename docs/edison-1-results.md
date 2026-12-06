# Edison 1 results (scored Dec 6 2026)

Results for `docs/edison-1-predictions.md` (frozen at commit c1decf9, pushed before any July comment was read).
The five commands in that file were run once, on Dec 6 2026 from 11:16 to 11:24 EST, on the four July week folders,
with the scripts checked against the frozen commit at start. All runs ended with exit code 0 and no error. Nothing
was rerun and nothing was changed after the freeze.

**Score: 12 hits, 0 misses, 0 not scorable.**

Data as read: 1,124,900 comments by 124,480 accounts (Jul 1-28 2026, 18 subreddits); 6,145 accounts with at least
30 comments. Unit: comments (ST-02: comments that reply to a comment).

## Line by line
"Recall" is the mean of the three seeds; the three values are in brackets.

| Line | Predicted | Observed | Verdict |
|---|---|---|---|
| P1 ST-13 v3, 10- and 30-account exact-second operations | recall >= 0.80 each | 1.00 (1.00, 1.00, 1.00) and 1.00 (1.00, 1.00, 1.00) | hit |
| P2 ST-13 v3, sparse operation | recall >= 0.60 | 1.00 (1.00, 1.00, 1.00) | hit |
| P3 ST-13 v3, real flags | <= 5, and 0 with seconds re-drawn | 0 and 0 | hit |
| P4 ST-13 v4c, a cut is found | yes | yes, 1e-3 (all six shuffled copies flag 0 at every cut tried) | hit |
| P5 ST-13 v4c, recall at the cut | >= 0.80 small and medium exact; >= 0.70 for +-5 s jitter | 1.00, 1.00 and 1.00 (every seed 1.00) | hit |
| P6 ST-13 v4c, real flags at the cut | <= 5 | 0 | hit |
| P7 ST-01 SEC, real flags | <= 2 x re-drawn + 5 (= 29) | 14, against 12 re-drawn | hit |
| P8 ST-01 MIN2 | real flags <= 20; quarter-hour recall >= 0.50 | 8 real (chance copies: 3 and 3); 0.88 (0.95, 0.85, 0.85) | hit |
| P9 ST-02 v2, a cut is found | yes | yes, 1e-3 | hit |
| P10 ST-02 v2, recall at the cut | >= 0.80 for op_small, op_medium, op_medium_office | 1.00 (1.00, 1.00, 1.00); 1.00 (1.00, 1.00, 1.00); 0.99 (1.00, 1.00, 0.97) | hit |
| P11 ST-02 v2, real flags at the cut | <= 10 | 0 | hit |
| P12 group office check | every planted office group <= 0.05; at most one of the six ordinary planted groups <= 0.05 | office groups: share 0.99-1.00, 0.000 in all three runs; ordinary groups: 0.49-0.80, none at or below 0.05 | hit |

## Reported, not scored
- **ST-01 scheduler (sched_exact):** caught 1.00 in all three seeds, as it must be.
- **ST-01 MIN2, runs every 15 minutes:** 0.45, 0.40, 0.50 (expected: about half).
- **ST-01 other flags, for the record:** the plain minute test flagged 78 real accounts before the session check
  (88 two-sided); SLEEP 670 and OFFICE 81 real accounts. SLEEP and per-account OFFICE were dropped before the
  freeze; these counts are consistent with why.
- **ST-13 v3 on +-5 s jitter:** 0.00, as designed (v4c covers it).
- **ST-13 v4c, not predicted:** +-10 s jitter 0.99; sparse exact 0.93; +-30 s jitter 0.00.
- **ST-02 v2, expected misses:** one-subreddit operation 0.00, as expected. Two expected misses did not miss:
  the sparse operation 0.90 (1.00, 0.80, 0.90; development 0.40-0.60) and the operation with replies spread over
  30 minutes 0.70 (0.63, 0.70, 0.77; development 0.00).
- **ST-02 v2, the two-subreddit rule:** it dropped one real single-subreddit group in July (as it dropped one in
  development). Without that rule there would have been a real flagged group. Which subreddit it is has not been
  looked at.

## Differences from development that matter for reading this
- **Planted recall is higher than in development almost everywhere.** July is four back-to-back weeks; development
  was three separate weeks. The scripts scale planted events with the number of weeks, so every planted pair has
  more chances to reach the three co-occurrences the tests need. That, not a better test, is the likely reason the
  sparse and slow operations were found more often than expected. The stated blind spots (sparse, slow) are
  therefore weaker in a longer window than development suggested, but this was not predicted and is not a result.
- **The chosen cuts were the same as in development (1e-3) in both tests**, and no shuffled copy flagged anyone at
  any cut, so the live-thread risk named in the predictions file (a stricter cut costing recall) did not arise.

## What this shows and does not show
As written beforehand in `docs/edison-1-implications.md`:
- On a month they had never seen, the three tests flagged 0 real accounts at group level (ST-13 v3, v4c, ST-02
  v2), and the two per-account rhythm checks stayed near their chance counts (14 vs 12; 8 vs 3). That is the
  false-alarm record: it is about real accounts.
- Planted operations were found at least as well as in development. That shows the tests transfer to new data; it
  does not show that real operations look like the planted ones.
- No coordinated group was found in these 18 subreddits in July by these tests. That is not evidence there was
  none: slow, single-subreddit or loosely timed coordination is outside what these tests can see.
- Nothing here is about Reddit beyond these 18 subreddits, or about any account.

## Outputs
Aggregate outputs: `C:\Users\pc-user\socialscope_data\small_tests\edison1\` (v3.json, v4c/sweep.json, st01.json,
min2.json, st02.json, logs, STATUS.txt). The v4c pair tables in that folder hold accounts as integers and stay
private. No account names were written anywhere.

## Addendum, Dec 6 2026 (same day, after scoring): the weekly puller drops a few same-second comments
Found by an independent review of another pull and then checked on the July files. Arctic Shift's `after` filter
is exclusive, but `scripts/reddit_pull.py` continues each page from the last comment's own second as if it were
inclusive. Any comment that shares the last second of a 100-comment page but did not fit on that page is never
fetched. Evidence in the July data (three subreddits' files, 207,913 comments): 0 of 2,076 page boundaries have the
same second on both sides, where the files' own rate (4.7% of neighbouring comments share a second) predicts about
98. So roughly 0.05% of comments are missing, and they are by construction comments that share a second with
another comment in the same subreddit: about 1% of same-subreddit same-second neighbours.

What this means for the lines above:
- **Verdicts are not changed.** Planted operations are added after loading, so their recall is untouched. The
  real-flag lines (P3, P6, P7, P8, P11) rest on real comments: each observed count could be slightly low. A
  coordinated group would have to lose most of its repeated same-second events to this roughly 1% loss to go from
  flagged to unflagged, which is not plausible; but "0 real accounts flagged" should be read with this gap known.
- **The same loss is in the development weeks** (same puller), so development and July are affected alike.
- Not fixed here: the scored run stands as run. The puller needs fixing, and the lost seconds can be re-fetched
  (each page-edge second is known from the files), which must happen while Arctic Shift is still available.

## Addendum, Dec 6 2026 (evening): the missing July items, counted
The puller was fixed the same day (public main f804fdc; docs/puller-page-edge-2026-12-06.md). Instead of re-fetching
page edges from the API, the July 2026 monthly dumps (comments and posts) were filtered to the 18 subreddits and
compared with every one of the 144 weekly files Edison 1 read. The weekly files were only read; nothing above was
rerun. Unit: comments and posts, Jul 1-28 (Eastern days, as pulled).

| | in the weekly files | in the dump, missing from the files | of which: same second as a saved item | first second of a week | other |
|---|---|---|---|---|---|
| comments | 1,207,978 | 1,019 (0.084%) | 556 | 2 | 461 |
| posts | 29,323 | 10 | 0 | 0 | 10 |

No item in the weekly files is missing from the dump.
- The page-edge loss itself (same second, plus the first second of a week) is 558 comments, 0.046%: the earlier
  estimate of about 0.05% holds.
- The 471 "other" items do not have the page-edge signature. They sit mostly in the two busiest subreddits
  (r/Destiny and r/LivestreamFail, 386 of them). The likeliest reading is items that reached the archive after the
  weekly pull ran; this is not verified.
- The verdicts above are unchanged; the addendum before this one gives the reasoning. The gap-fill files are kept
  privately with the pulls; any rerun on filled data would be a new, separately labelled analysis.
