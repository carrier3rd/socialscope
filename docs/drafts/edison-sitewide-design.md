# Edison sitewide: design draft (Dec 6 2026)

**Status: draft for the owner. Development only.** Nothing here is a prediction. Any number produced under this
design is description or development until a `docs/edison-sitewide-predictions.md` is committed that names the
code commit and the sha256 of `scripts/small_tests/sitewide/sw_constants.py`, before the scoring month is read.
**Unit: comments.** Posts are dropped, and so are rows whose author is `[deleted]`-style or AutoModerator (acts
`a == 0`). No real Reddit data was opened to write this; the code was built and timed on synthetic data only.

Code: `scripts/small_tests/sitewide/` (sw_constants.py + lock, swcommon.py, sw_pairs.py, sw_rhythm.py, sw_run.py,
sw_bench.py). Tests: `test/test_small_tests_sitewide.py`.

## 1. What is scaled, and what is not
Edison 1 (docs/edison-1-predictions.md, results 12 of 12 on July 2026, 18 subreddits, ~1.1 million comments)
passed with four tests. Three of them move to one month of all Reddit comments (~300 million):

| Test | Edison 1 script | Sitewide |
|---|---|---|
| ST-13 v3, same second, 3-core | same_second_pairs.flag_cores | sw_pairs (second_pair_keys, lam_minute) |
| ST-13 v4c, within 10 s, >= 3, cut from shuffled copies | same_window_calib.pair_table / core / sweep | sw_pairs (window_pair_keys, lam_hour) |
| ST-01 SEC and MIN2 | st01_rhythm.flags, st01_min_session.min2 | sw_rhythm |

ST-02 (co-reply) cannot run: the Fault Line acts tables carry no parent comment id. It would need a new pod pass
that keeps `parent_id` (a paid or long local run; not part of this draft).

Input: the Fault Line pod pass's `acts/YYYY-MM-DD.npz.zst`, one per UTC day, columns `t` (u4 created_utc), `a` (u8
salted author hash, 0 = deleted or AutoModerator), `s` (u8 subreddit key), `th` (u8 thread), `fl` (u2 flags; bit 0 =
post), rows sorted by (s, th, t). Read with `wvcommon.read_cols`.

The numpy code flags exactly what the plain-Python functions flag when given the same rows in one scope
(section 10). That is what "the same test" means here; everything below is about what changes around it.

## 2. What changes at sitewide scale, and why
1. **Scope: co-posting is counted within one subreddit** (decision D1). Edison 1 pooled 18 subreddits into one
   scope. Sitewide, Reddit averages ~115 comments a second, so one pooled scope would put more than 50 accounts in
   almost every second and more than 50 comments in almost every 10-second window: the busy caps (section 6) would
   skip nearly everything and the tests would be empty. Pooled without a cap is ~1.7e10 same-second pairs a month
   (~6,600 a second) and far more for v4c, with chance edges from ~1e12 minute-sharing pairs; not feasible on the
   PC and not calibrated. Per subreddit, a comment pairs only with comments of its own subreddit, and chance is
   computed from the two accounts' activity in that subreddit (sum over (subreddit, minute) or (subreddit, hour)
   cells). **Cost: cross-subreddit simultaneous posting is invisible.** In Edison 1's development weeks, 86% of the
   within-10-second co-postings of the real pairs v4b flagged were in different subreddit files (dev notes, v4b),
   so this is a real narrowing;
   a planted `cross_sub_exact` scenario measures it (expected recall 0).
2. **Ties are ordered by account, not by read order.** Inside one (subreddit, second) the rows are sorted by
   account index, so v4c's busy-window cap and the pair list no longer depend on the order files were read.
   Given the same order the numpy code equals Edison 1 exactly (the tests feed both the same (t, account) order).
3. **Shuffled copies and planted placement use hashes and numpy, not one Python random stream.** Edison 1 drew
   re-drawn seconds from `random.Random(seed)` in load order. Sitewide, each comment's new second is
   `splitmix64(author hash, subreddit, time, duplicate rank, seed) mod block`, so a copy does not depend on read
   order, day boundaries or bucket counts. MIN2's 999 offsets per account come from PCG64 seeded by (7, account
   hash). Same distributions as Edison 1; not the same draws.
4. **Events are scaled by days / 7** (Edison 1: events per week x number of week folders): a 30-day month gives
   30 x 30/7 = 129 events for `small_exact`, 343 for `medium_exact`.
5. **ST-01 counts every comment an account made on Reddit that month**, not only in 18 subreddits. Far more accounts
   reach 30 comments, and more reach the 300 at which the test uses 60 bins (stronger).

## 3. Rough sizes for one month (~300 million comments, ~10 million a day)
Measured on synthetic 5- and 10-million-row days (section 11) and multiplied by 30; see the risks for how far
that can be trusted. Single process on the PC (16 GB RAM).

| Step | Per 10M-row day | Month | Peak memory | Disk |
|---|---|---|---|---|
| census (accounts, subreddits) | ~1-2 s | ~1 min | < 1 GB | none |
| one pair pass (read, sort, v3 + v4c keys, unique, spill) | ~11 s (real), ~17 s (a shuffled copy: one more sort) | 6-9 min | ~3 GB | ~0.5 GB a day, ~14 GB a month |
| reduce one pass (64 buckets) | | ~3-4 min | ~1 GB | spill deleted after |
| seven pair passes (real + six copies; v3's copy rides on the first) | | ~1.2-1.5 h | ~3 GB | ~14 GB at a time |
| profiles of candidate accounts | ~1.5 s | ~1 min | depends on candidates (~0.1-1 GB) | none |
| lambda, P, 18 cores per data set | | ~1-5 min each (~5 s per million pairs) | ~1-2 GB | none |
| 36 planted runs (home subreddits only) | ~1.5 s | ~45 s a run, ~30 min | < 2 GB | none |
| ST-01 spill + SEC/plain MIN | | ~2 min | < 2 GB | ~1.6 GB |
| ST-01 MIN2 (real + two copies), ~0.04 s per plain-clumped account | | ~20-40 min each if 1-2% of ~3 million eligible accounts are clumped | < 1 GB | none |
| **Whole month** | | **~3.5-4 h, one process** | **~3 GB** | **~15-20 GB** |

The two unknowns are the number of distinct pairs a real day produces (repeat co-posters in the same subreddit;
synthetic accounts are random) and how many accounts pass the plain MIN test; either could double its row.

## 4. Pair counting, sharded by time (no month-wide pair dictionary)
- **Day by day.** `DayStream` takes one UTC day at a time. v3 cells are (subreddit, second) and never cross a day
  file, so each day stands alone. For v4c the stream keeps the last W = 10 seconds of earlier rows (all
  subreddits) and only the new day's comments generate pairs, so a window across midnight is counted once and
  an empty day carries the tail through. Days must be strictly later than the rows before them (UTC day files
  are; the code refuses otherwise). Tests: whole-array result = streamed result, with pairs across every
  midnight and an empty day in the middle.
- **Per-day unique, spilled by account range.** Each day's pair keys (lower account index << 32 | higher) are
  made unique with counts and appended to bucket files split by the lower account's index range (64 buckets; edges
  at `n x (1 - sqrt(1 - q))`, the distribution of the lower of two random indices, so buckets are about equal).
- **Reduce per bucket.** Each bucket is read alone, its day parts summed, and only pairs with count >= the
  minimum are kept (v4c: 3; v3: 2, see below). Memory is one bucket at a time; disk is the month's day-unique
  pairs for one data set at a time (data sets run one after another and each spill is deleted after its reduce).
- **v3 needs no unbounded pair set either.** Edison 1's v3 tested every pair that shared one second. A pair that
  shared ONE second has lambda >= 1/60 (the shared second is in a shared minute with at least one comment each),
  so P(X >= 1) >= 1 - exp(-1/60) = 0.0165 > 0.001: it can never be an edge. Keeping pairs with >= 2 shared seconds
  is therefore lossless (asserted in the code, tested).

## 5. The chance rate per pair without every account's profile in memory
- After the reduce, only accounts in a candidate pair need a profile. One more pass over the days counts
  (account, subreddit, hour) and (account, subreddit, minute) cells for those accounts only, as sorted 63-bit keys.
- **One profile pass serves every data set.** The shuffled copies keep each comment in its minute (v3 and v4c
  minute copies) or its hour (v4c hour copies), so their hour and minute profiles equal the real ones.
- lambda is computed in chunks of pairs: each pair's lower account's cells are expanded, the higher account's
  counts in the same, previous and next block are looked up by binary search, and the terms are summed per pair
  in ascending block order with `bincount` (sequential), so the doubles are bit-identical to Edison 1's loop
  (tested: equal P values, not only equal flags). v3's lambda is an integer sum / 60, exact in any order.
- The Poisson tail is the same series as Edison 1's; any value within 1e-9 of a cut in use is recomputed with the
  plain function. Where obs <= lambda the tail is > 1/2 (Ramanujan's bound for integer means; the tail grows with
  lambda) and is stored as 1.0: no cut is above 1/2, so no flag changes.

## 6. The very-busy cap (MAX_IN_WINDOW) at this scale (decision D2)
Edison 1: a (pooled) second with more than 50 accounts adds no v3 pair; a comment with more than 50 earlier
comments within 10 s adds no v4c pair (both still count toward chance). Over 18 pooled subreddits (~0.46 comments
a second) that only touched rare bursts. Per subreddit sitewide:
- v3's cap (50 distinct accounts in one subreddit-second) almost never binds.
- v4c's cap binds whenever a subreddit runs above ~4.5 comments a second (50 in 11 seconds): live game, election
  and stream threads, and the very largest subreddits at their daily peak. Those comments then add no pair at all,
  so coordination inside them is invisible (conservative for false flags, a loss of recall). The skipped share is
  reported per data set (`comments_skipped_busy_window`).
- Options: (a) keep 50 per subreddit-window (Edison 1's rule and number; bounds work at 50 partners per comment);
  (b) a relative cap, k x the subreddit-hour's expected window count with a hard ceiling, which keeps big
  subreddits in but needs a new constant and re-tuning; (c) thread scope for busy subreddits.
- **Recommendation: (a) for the first sitewide development run**, measuring the skipped share by subreddit size; move
  to (b) only if the development week shows a large share of all comments skipped, and then as a new constants
  version tuned on development data only.

## 7. Shuffled copies and the cut rule
- Same copies as Edison 1: v3 one copy (seconds re-drawn within the minute, seed 1; the same data as v4c's first
  minute copy, so it is computed in the same pass); v4c six copies (minute 1-3, hour 1-3). The cut rule is
  unchanged: the loosest value in 1e-3 .. 1e-20 at which every copy flags 0 accounts.
- Each copy is a full pass (read, pairs, spill, reduce): seven passes in all. Fewer copies would save time but
  bound the false-alarm rate more loosely (decision D4).
- Sitewide the copies are much bigger tests of chance than in Edison 1 (millions of pairs instead of thousands).
  If any copy flags accounts at every cut down to 1e-20, v4c "fails as built", as the rule already says. That is
  the main risk for v4c sitewide (section 13).

## 8. Planted operations
- **ST-13.** Same scenarios (v3: four; v4c: six; plus `cross_sub_exact`, reported only). Each run draws 3 home
  subreddits with probability proportional to their comments, among subreddits with >= 1,000 comments in the month
  (decision D3). Each event happens in one home subreddit (uniform) at the time of a real comment there, kept only
  on weekdays 09:00-17:59 UTC as in Edison 1; 2-4 accounts post at that second (exact) or within +-J s
  (jitter). Solo comments as in Edison 1 (as many as the account's event comments), at real comment times in the
  home subreddits.
- **Exact and cheap.** A planted run does not redo the month. Planted comments enter only the home subreddits, so
  every count outside them is the real one; inside them both the real-only and the real+planted counts are
  recomputed day by day. A real pair's count becomes `total - real in home + real+planted in home` (adding comments
  can only remove real pairs, through the busy caps, so no real pair below the minimum can rise above it), and
  its chance is unchanged. Pairs with a planted account are new; their chance needs only home-subreddit cells (a
  planted account has no others). Tested against a full recount.
- **ST-01.** As Edison 1: 20 planted accounts per run with comment counts drawn from the real eligible accounts'
  counts, times uniform over the month: `sched_exact`, `sched_quarter`, `sched_every15` (expected about half).

## 9. What is re-tuned on a sitewide development week, and what is not
**Not re-tuned (fixed from Edison 1, the thing being tested):** W = 10 s, chance blocks (minute for v3, hour for
v4c), MIN_OBS = 3, 3-core, v3's edge cut 0.001, the cut grid and the cut rule, the kinds and seeds of shuffled
copies, MIN_POSTS = 30, the 6/60-bin rule at 300, ALPHA = 0.001, SESSION_GAP_S = 30 min, 999 shifts, the planted
scenarios' sizes, events and timing.
**Decided or checked on the development week, never on the scoring month:**
- the busy-cap rule (D2), from the skipped share;
- the scope (D1) stays per subreddit unless the development week shows it cannot work;
- the home-subreddit rule for planted operations (D3) and the number of shuffled copies (D4), from cost;
- the scoring lines. Edison 1's ST-01 lines were absolute counts (P7: real SEC <= 2 x re-drawn + 5; P8: <= 20).
  Sitewide there will be millions of eligible accounts and thousands of chance flags, so the lines must become
  rates or ratios against the same-month shuffled copies, set from the development week (D5);
- run time and disk on real data (section 3 is synthetic).
The v4c cut itself is not tuned: the rule picks it on each month from that month's own shuffled copies.

## 10. Equivalence with Edison 1 (tests)
`test/test_small_tests_sitewide.py` (unittest; skips without numpy; the .npz.zst reader test also needs
zstandard). With one scope and the same row order, on random synthetic rows with live-thread bursts, planted
operations from Edison 1's own `plant()`, and shuffled copies:
- v3: the same flagged accounts and the same component sizes as `same_second_pairs.flag_cores`;
- v4c: the same pair set, the same counts, bit-identical P values (where P <= 1/2), and the same cores at all 18
  cuts as `same_window_calib.pair_table` and `core`, at W = 0, 10 and 30;
- ST-01: SEC equal to `st01_rhythm.flags`; MIN plain and MIN2 equal to `rhythm_reference.chi2_uniform_p` and
  `st01_min_session.min2` given the same random offsets (the chi-square sums are bit-identical, including Python
  3.12's compensated `sum()`).
Edge cases: empty input, one account, pairs exactly W and W + 1 apart, ties in one second, exactly 50 and 51
earlier comments in a window, 50 and 51 accounts in a second, pairs across midnight, an empty day, out-of-order
days refused. Sitewide machinery: streamed = whole-array, spill/reduce = in-memory, the planted-run delta = a full
recount, the driver end to end on a synthetic June (no author or subreddit key in the output, a rerun reuses
finished stages), edited constants refused, sealed and locked months refused.

## 11. Speed (synthetic, Dec 6 2026, the PC)
`python -I scripts/small_tests/sitewide/sw_bench.py OUT.json ROWS` (venv Python 3.12 with numpy 2.5.5 and
zstandard). Synthetic day: 100,000 subreddits, the biggest 2.4% of the day, a day-night cycle, 20 live threads at
2-8 comments a second (5-10% of the day), heavy-tailed accounts. Seconds:

| Step | 5M rows | 10M rows |
|---|---|---|
| read one .npz.zst acts day (27 / 54 MB) | 0.42 | 0.83 |
| sort by (subreddit, time, account) | 2.47 | 5.66 |
| v3 pair keys | 0.27 (1.8M pair events) | 0.54 (3.2M) |
| v4c pair keys | 0.91 (15.4M pair events) | 2.17 (41.4M) |
| per-day unique + bucket spill | 0.74 (176 MB) | 1.89 (474 MB) |
| reduce one day's buckets | 1.76 | 2.82 |
| hour profiles of candidate accounts | 0.34 | 0.63 |
| lambda for 2 million pairs | 4.86 | 9.66 |
| Poisson tails, 2 million pairs | 0.64 | 0.65 |
| 3-cores at all 18 cuts, 2 million pairs | 5.41 | 5.59 |
| ST-01 SEC / plain MIN, 50,000 accounts, 7.5M comments | 0.19 / 0.20 | 0.17 / 0.16 |
| ST-01 MIN2 incl. plain (51-61 clumped accounts) | 2.02 | 2.34 |
| peak working set | 1.9 GB | 3.0 GB |

Comments skipped by the v4c busy cap: 300,508 of 5M (6%) and 334,498 of 10M (3.3%), all in the synthetic live
threads. v4c pair events grow faster than rows (15.4M -> 41.4M when rows double) because busier subreddits pair
quadratically; that is why the month figure uses the 10M-row day. The extrapolation in section 3 is a planning
number, not a measurement: no real day has been run.

### Implemented and not implemented
Implemented: the constants module and its sha256 gate; v3 and v4c pair counting (whole array and day-streamed),
the bucket spill and reduce, profiles and lambda, the vectorised Poisson tail, 3-core and components; SEC, plain
MIN and MIN2 with the permutation only for plain-clumped accounts; order-free shuffled copies; planted operations
with the exact home-subreddit delta; the month driver with stage-level resume and STATUS.txt; the synthetic
benchmark.
Not implemented: the relative busy cap (D2 option b); a seal mode (sealed months are refused instead); resume inside
a pass or a planted run; running days in parallel; ST-02; any scoring lines (D5); any run on real data.

## 12. Months
- **Not usable:** October 2026 (touches the sealed Oct 6-19 window; this code has no seal mode and refuses it);
  November 3 2026 onward (locked).
- **Development only:** September 2026 (read sitewide by ST-04 and the Fault Line waves pass; marked in the
  constants, reported in every output).
- **Partly read:** July 2026 (Edison 1 scored 18 subreddits) and August 2026 (Edison development week of Aug 18,
  18 subreddits). The rest of Reddit in those months is unread, but the 18 subreddits are inside any sitewide run.
- **Unread sitewide:** June 2026 and earlier.
- Acts tables exist only where a Fault Line pass was run (September 2026, and the pass's tables are deleted 90 days
  after its run). Any other month needs a new dump pass: on the PC first (owner rule: dump passes run locally), or
  on Runpod only with a priced go-ahead.

## 13. Open decisions for the owner (with recommendations)
- **D1 Scope.** Per subreddit (recommended; the only version that is feasible and calibratable at this size), or
  pooled with a relative cap, or per thread. Recommendation: per subreddit, with `cross_sub_exact` reported as the
  stated blind spot.
- **D2 Busy cap.** Keep 50 per subreddit-window (recommended for the first development run) or a relative cap
  (section 6).
- **D3 Where planted operations post.** 3 home subreddits drawn by volume among subreddits with >= 1,000 comments
  (recommended: it tests the busy subreddits where chance is hardest), or uniform over subreddits, or one
  subreddit-size class per scenario.
- **D4 Shuffled copies.** Keep all six for v4c (recommended: the cut rule is the reason v4c is clean; the copies
  are the false-alarm check) or cut to three (minute 1, hour 1, hour 2) to save about 40% of v4c's time.
- **D5 Scoring lines.** Restate ST-01's lines as rates against the same month's copies (recommended), set from the
  development week; keep "0 real group flags" style lines for ST-13 only if the development week supports them.
- **D6 Months.** Develop on one week of September 2026 (recommended: already read, development only, its acts may
  still be on disk); score on June 2026 (recommended: unread sitewide, outside every lock) or August 2026.
- **D7 Where it runs.** On the PC (recommended: it fits, section 11) after a new local dump pass for the scoring
  month; Runpod only with a priced go-ahead.
- **D8 ST-02.** Leave it out of the sitewide program (recommended for now), or pay for a pass that keeps parent ids.

## 14. Risks
1. **v4c may fail as built sitewide.** The shuffled copies will hold millions of candidate pairs. The hour chance
   model treats every second of an hour alike, but a live thread bunches comments inside the hour; the minute copies
   keep that bunching, so if they produce a 3-core of busy live-thread accounts at every cut down to 1e-20, the rule
   finds no cut. The development week answers this first, before any scoring month is named.
2. **The busy cap hides the busiest places** (section 6): coordination inside a live thread or a top subreddit at
   peak is invisible under the Edison 1 cap.
3. **Cross-subreddit coordination is invisible** under per-subreddit scope (D1). Edison 1's real co-postings were
   mostly across subreddits.
4. **The timings are synthetic.** Real data has repeat co-posters and real burst shapes; pair counts, candidate
   pairs, disk and MIN2 time could each be several times the estimate. A one-day real development run is the
   first measurement.
5. **ST-01 at scale is a screen, not evidence.** At ALPHA = 0.001 per account, millions of accounts give thousands
   of chance flags; only the excess over the same month's copies means anything, and no account-level claim
   follows. Outputs stay aggregate.
6. **Different random draws from Edison 1.** Shuffled copies and MIN2 offsets now come from hashes and numpy, so
   sitewide numbers on the 18 subreddits would not repeat Edison 1's numbers draw for draw (the tests show the
   functions agree given the same draws).
7. **Exactness of the chi-square match depends on Python 3.12's `sum()`** and on `np.power` matching Python's `**`
   (true on this PC; checked by the tests). Flags would differ only for statistics within an ulp of a tie.
8. **Data availability.** Acts tables exist only for months a Fault Line pass covered, and are deleted 90 days after
   the run; the source dumps are at risk from Jan 12 2027. A new scoring month needs a new dump pass.
9. **Private intermediates.** WORK_DIR holds salted author hashes and pair tables keyed by account index (like
   Edison 1's v4c pickles): never published or committed. The output JSON holds aggregate numbers only (tested).
10. **The driver has run only on synthetic months.** It re-reads the month once per data set and per planted run
    (simple, resumable, but ~45 reads); half-run protection is per stage (census, each pair pass, ST-01), not per
    day, and planted runs restart from the beginning if interrupted.

## 15. Addendum, Dec 6 2026 (~23:45 EST): v4c fails on the development week; v4e, written before it runs
**What the development week (Sep 8-14 2026, development-only month) showed.** v4c's three hour copies flag 0
accounts at every cut, but its three minute copies flag accounts all the way down to 1e-12 (686-745 at 1e-3, 21-28
at 1e-6). The cut rule therefore lands at 1e-13, where every planted scenario has recall 0: v4c "fails as built"
sitewide (risk 1 above). Reading: the hour chance model treats every second of an hour alike, but comments bunch
inside the hour (live threads, peaks); the minute copies keep that bunching, so chance co-posting looks surprising.
The owner chose (Dec 6) to try a fix on the development week in parallel with the June dump pass, and to drop the
10-second test from the June predictions if the fix fails.

**v4e: v4c with the chance block at one minute instead of one hour.** Everything else as v4c: W = 10 s, at least 3
comment pairs, 3-core, busy cap 50, the same six shuffled copies (seconds re-drawn within the minute, seeds 1-3;
within the hour, seeds 1-3), the same cut grid and cut rule, the same planted scenarios and seeds. Chance per pair
is lam_hour's formula with blocks of 60 s: na x (nb_same x p_same + (nb_prev + nb_next) x p_adj) over shared
(subreddit, minute) cells, p from window_probs(10, 60). This is a change made after seeing the development week,
so v4e is a new, development-only test version, not Edison 1's kept v4c.

**Pass criteria (fixed before any v4e number is computed):**
1. The cut rule finds a cut in the grid (some cut at which all six copies flag 0 accounts).
2. At that cut, mean planted recall over the three seeds is at least 0.80 for `small_exact` and at least 0.50 for
   `medium_jitter5` (the case v3 cannot see: v3's recall there is 0).
Both must hold. If v4e passes, it goes into the June predictions in place of v4c (v4c is reported as failing
sitewide). If it fails, the June predictions carry no 10-second test and the ledger records why.
**Reported, not pass/fail:** real flags at the chosen cut and one grid step looser; flags of each copy at 1e-3;
for the accounts flagged in the real data and in the minute copies (v4c at 1e-3 and 1e-6, v4e at its cut and at
1e-3), the share of their comments in their top subreddit and in threads with >= 1,000 and >= 5,000 comments in the
week, against all accounts with a candidate pair (aggregate shares only; no account or subreddit named).
Known limit: re-drawing seconds within the minute is exactly what v4e's chance model assumes, so the minute copies
are a weaker false-alarm check for v4e than for v4c; within-minute bunching of real live threads is not modelled
and would show only as real flags with a high mega-thread share.

**Result (Dec 7 2026, ~01:10 EST; development week Sep 8-14; out_v4e.json, v4diag.json, aggregate): v4e FAILS both
criteria.**
1. No cut: the three hour copies flag 80-8,319 accounts at every cut from 1e-3 to 1e-20 (the minute copies and the
   real data flag 0 everywhere). Part of this is a flaw in this run, found after it: the hour copies move comments
   to other minutes, but the chance was computed from the real data's minute profiles (the code's "one profile
   pass serves every data set" is true for v4c's hour block, not for a minute block). The verdict does not depend
   on it, because of 2.
2. No power: even at the loosest cut (1e-3), planted recall is 0 in every scenario and seed (small_exact,
   medium_jitter5 and all others). Planted co-postings fall in shared minutes, so a minute chance model expects
   them: conditioning on the minute removes the signal the test looks for.
Per the rule written above, **the June predictions carry no 10-second test**; v4c is reported as failing sitewide.
v3 (same second) and ST-01 go ahead. Re-run of v4c alongside: identical to the first run (cut 1e-13, recall 0).

**Diagnosis (reported, not pass/fail).** Baseline, all 263,418 accounts in a real v4 candidate pair: 50% of their
comments in their own top subreddit, 16% in threads with >= 1,000 comments, 7% in threads with >= 5,000.
- v4c minute-copy flags at 1e-3 (686-745 accounts): 73-77% in their top subreddit, 28-31% in >= 1,000-comment
  threads, 16-17% in >= 5,000. At 1e-6 (28 accounts, copy 1): 85%, 27%, 18%. The false alarms are single-subreddit
  regulars of busy threads, as the bunching reading predicted.
- v4c real flags at 1e-3 (1,442): 52%, 19%, 11%, close to baseline. At 1e-6 (234 accounts; copies 21-28): 34% in
  their top subreddit, 5% in >= 1,000-comment threads, 0.1% in >= 5,000: spread across subreddits and outside big
  threads, unlike the copies' false alarms. An unexplained development-week observation, not a finding: nothing
  was predicted about it, and v4c's chance model is known to be wrong at this scale.

## 16. Addendum, Dec 7 2026: the owner's decisions D2-D5
The owner accepted the four recommendations ("yes", Dec 7 2026), after the development week:
- **D2:** keep the busy cap of 50 per subreddit-window (the development week skipped 0.2% of comments for v4c:
  160,699 of 79.3 million; v3's per-second cap skipped none).
- **D3:** planted operations post in 3 home subreddits drawn by comment volume among subreddits with >= 1,000
  comments (as built).
- **D4:** keep all six shuffled copies. They now feed only v4c and v4e, which are reported, not scored.
- **D5:** ST-01's lines are rates against the same month's copies. Draft lines: real SEC <= 2 x the re-drawn copy;
  real MIN2 <= 3 x the larger of the two MIN2 copies (development week ratios 1.17 and 1.64).
Draft predictions for June 2026: `docs/drafts/edison-sitewide-predictions-draft.md` (v3 and ST-01 only).

**Pre-freeze review of draft 1 (Dec 7 2026).** A fresh-clone review found that `sw_rhythm.dup_rank` returned 0 for
every row (shuffled copies moved an account's same-second comments together) and a memory risk from v4e's
candidates in the minute profiles. Fixed in bb97acc (v4e is no longer run; V4E_BLOCK_S stays in the constants,
unused). Development week rerun on the fixed code (`dev_week2`, 30 minutes, peak memory 3.2 GB, work folder 1.2 GB):
SEC copy 1,096 (was 1,105), MIN2 copies 258 and 525 (unchanged), v3 real and copy 0, v4c cut 1e-13, planted recall
unchanged.

## 17. Addendum, Dec 7 2026 (~19:00 EST): three 10-second redesigns, written before any of them runs
**Why.** v4c fails sitewide (section 15): its chance model treats the hour as uniform, and busy-thread regulars bunch
inside it. v4e (one-minute block) removed the false alarms but also the signal: planted co-postings fall in shared
minutes. Reading done on Dec 7 (private research notes) gives three candidate fixes. The owner said (Dec 7): "all
3 on a development week". All three are **development-only** test versions, run only on the development week
(Sep 8-14 2026, development-only month). None touches the frozen June 2026 run.

**Shared by all three.** Subreddit scope; candidate comment pairs within the variant's window W, a comment with more
than 50 earlier comments of its subreddit within W adds no pair (busy cap as v4c); a pair needs >= 3 such comment
pairs; flagged accounts = the 3-core of kept edges. The same planted scenarios, seeds and planting code as v4c.
**Every shuffled copy recomputes its own profiles and statistics from its own rows** (fixes the v4e run flaw noted
in section 15).

**v4f, jitter window (Amarasingham et al. 2012, Jeck & Niebur 2015).** W = 5 s; chance block = 30 s.
- Chance per pair: lam_hour's formula with blocks of 30 s and window_probs(5, 30), over shared (subreddit, 30-s
  block) cells; Poisson tail.
- The cut grid and cut rule are as v4c's.
- Null copies: v4c's six (seconds re-drawn within the minute, seeds 1-3; within the hour, seeds 1-3), plus three
  jitter copies (seconds re-drawn within the 30-s block, seeds 1-3). All nine are in the cut rule.
- Idea: the operations' time scale (seconds) is below the block; organic bursts (minutes) are above it.
- Known limits:
  - The jitter copies match its own chance model, so they are a weak check; real false alarms would show up in
    criterion 3, not in the copies.
  - medium_jitter10 and medium_jitter30 are outside W by design (reported, expected low).

**v4g, whole-series alignment (DeBot, Chavoshi et al.).** W = 10 s; candidate pairs as v4c.
- For each pair, n_A and n_B = each account's comments in the subreddits where the pair co-posted. m_AB = the number
  of the smaller account's comments with a comment of the other within W. Alignment s = m_AB / min(n_A, n_B).
- An edge needs min(n_A, n_B) >= 10 (DeBot's ten activities) and s >= cut. Cut grid: 0.95, 0.90, ..., 0.30 (strict
  to loose).
- Cut rule: the loosest cut at which v4c's six copies all flag 0 accounts.
- Expected weakness, stated now: planted operations rotate members (2-4 of the group per event) and each member also
  gets background comments, so any one pair aligns on only a small share of its comments. Low planted recall is
  likely and would be a fact about this statistic against these scenarios.

**v4h, backbone filter (Nizzoli et al. 2021; the disparity filter of Serrano, Boguna, Vespignani 2009).** W = 10 s;
candidate pairs as v4c, edge weight w = number of comment pairs within W.
- For each account, strength s_i = the sum of its edge weights and degree k_i = its number of edges. Edge
  significance alpha_ij = min over its two ends of (1 - w_ij / s_i)^(k_i - 1). A degree-1 end gives 1.
- An edge is kept if alpha_ij < cut. Cut grid 1e-1 .. 1e-10 (strict = smaller); cut rule as v4g.
- Expected weakness, stated now: a planted group's internal edges have similar weights, and a disparity filter keeps
  only edges that are unusually heavy for their account. Low planted recall is likely.

**Pass criteria (fixed before any v4f/v4g/v4h number is computed; each variant judged on its own):**
1. The cut rule finds a cut in the variant's grid (all of its copies flag 0 accounts there).
2. At that cut, mean planted recall over the three seeds is at least 0.80 for `small_exact` and at least 0.50 for
   `medium_jitter5`.
3. The real data's flagged accounts at that cut do not look like v4c's false alarms: the share of their comments in
   threads with >= 1,000 comments in the week, and the share in their own top subreddit, are each at most 1.5 times
   the same share for all accounts in that variant's candidate pairs. No real flags satisfies this trivially (the
   count is reported).

A variant passes only if all three hold. If more than one passes, the one with the higher mean `medium_jitter5`
recall is carried to a future predictions file (a tie goes to v4f, the simplest). If none passes, the ledger records
three more failed 10-second designs and the 10-second test stays out.
**Reported, not pass/fail:**
- every scenario's recall at the chosen cut and one grid step looser;
- each copy's flags at the loosest grid value;
- real flags at the chosen cut and one step looser;
- run time and peak memory.

**Implementation notes (Dec 7 2026, ~19:00 EST, written before any v4f/v4g/v4h code touched real data).** Constants
version 3 (`V4F_*`, `V4G_*`, `V4H_*`, `V4R_*`); driver `scripts/small_tests/sitewide/sw_v4redesign.py` (refuses any
month that is not development-only). Where the text above leaves a choice, the code does this:
- *Busy cap.* "Within W" is the variant's own window: for v4f a comment with more than 50 earlier comments of its
  subreddit within 5 s adds no pair; for v4g and v4h within 10 s (v4c's rule).
- *Candidate pairs.* For all three, pairs with >= 3 counted comment pairs (v4c's minimum) in that data set: W = 5 s
  for v4f, W = 10 s for v4g and v4h (one candidate set shared by both).
- *v4g.* "Co-posted" subreddits = those where the pair has at least one counted comment pair. n_A = all of A's
  comments in the week in those subreddits. m = the smaller account's distinct comments that are in at least one
  counted comment pair with the other (same subreddit, within 10 s, busy cap applied), so m <= n. When n_A = n_B,
  m is the larger of the two accounts' matched counts. The cut is compared exactly in integers (100 m >= 100 x cut
  x min(n_A, n_B)).
- *v4h.* s_i and k_i are taken over that data set's whole candidate graph (all pairs with >= 3 comment pairs),
  w = comment-pair count; in a planted run they are recomputed on the post-planting candidate graph.
- *Copies.* v4f's nine copies at W = 5 with 30-s profiles built from each copy's own rows; v4g's and v4h's six
  copies at W = 10 with each copy's own events and (account, subreddit) counts. The jitter copies use the same
  order-free re-draw as the minute and hour copies (sw_run.null_rows: hash of account, subreddit, second,
  duplicate rank, seed), with a 30-s block; jitter seed k therefore shares its hash with minute seed k, modulo a
  different block.
- *Planted runs.* sw_run.plant_runs_spec's v4 runs and plant_rows unchanged, so the planted rows are identical to
  v4c's; the same rows serve all three variants. `cross_sub_exact` is run and reported only. The exact
  home-subreddit delta (section 8) is extended to v4g's per-subreddit m and n; tested equal to a full recount.
- *Criterion 2.* Mean recall over seeds as an exact fraction of the per-seed planted_flagged / planted_accounts.
- *Criterion 3.* Shares are comment-weighted as in sw_v4diag (sum of the accounts' comments in their own top
  subreddit, or in threads with >= 1,000 comments in the week, over the sum of their comments). Baseline = every
  account in the variant's real candidate pairs (W = 5 for v4f, W = 10 for v4g and v4h). Compared exactly in
  integers against 1.5 x the baseline share. If the cut rule finds no cut, criteria 2 and 3 are not evaluated and
  the variant fails.
- *Carried variant.* Among passing variants, the higher mean `medium_jitter5` recall; a tie goes to v4f, then v4g.

**Result (Dec 7 2026, ~21:40 EST; development week Sep 8-14; sitewide/dev_week3_v4redesign/out.json, aggregate):
v4f, v4g and v4h all FAIL; none is carried forward.**
- Run: 3,844 s, exit 0, peak commit 3.9 GB, after a clean one-day smoke test. Sanity: W = 10 candidate pairs are
  1,546,051 (real) and 1,649,687 (minute copy 1), identical to dev_week2.
- **Criterion 1 (a cut exists): holds for all three.** v4f 1e-3 (nothing flags anywhere: real, copies and plants are
  0 at every cut); v4g 0.65 (copies start flagging at 0.50 and reach ~1,800-1,900 at 0.30); v4h 1e-7 (copies flag
  ~5,000 at 0.1 and 0 from 1e-6).
- **Criterion 2 (recall): fails for all three.** small_exact and medium_jitter5 are 0 of 10 and 0 of 30 in every
  seed, at the chosen cut and at **every** cut in each grid, including the loosest (where v4g and v4h flag
  thousands of real accounts).
- Criterion 3: holds trivially (0 real flags at each chosen cut).
- **Diagnosis (after the run; changes no verdict).** All three need >= 3 comment pairs within W per account pair
  before a pair is even a candidate. The planted operations rotate members (each event uses 2-4 of the group, with
  k uniform in {2,3,4}), so a given planted pair co-posts on average events x E[k(k-1)]/(n(n-1)):
  - **2.2 times a week** in small_exact (10 accounts, 30 events);
  - **0.61** in medium_jitter5 (30 accounts, 80 events).
  Almost no planted pair reaches 3, so no variant can see them on one week. v3 is not affected: its minimum is 2
  shared seconds, and an exact-second match is far less likely by chance.
  On a 30-day month the same pairs would co-post ~9.5 and ~2.6 times. The medium_jitter5 line is therefore close to
  unreachable for ANY pair test with a minimum of 3, even on a month: it was a design flaw in criterion 2 (v4c's
  own development-week recall there was also 0), noted here and not used to re-score anything.
- **Lesson for any next 10-second design:** count at the group level (an account's co-postings with any member of
  a candidate group), not per pair. Or develop on a month, not a week. Check reachability of every pass line
  against the planted scenarios' arithmetic before fixing criteria.

## 18. Addendum, Dec 7 2026 (~22:00 EST): v4i, a group-level 10-second test on a full month, written before it runs
**Why.** Section 17's variants judged pairs one by one and needed >= 3 co-postings per pair. Rotating planted
operations give a pair only ~2.2 / ~0.6 co-postings a week. A group's members together co-post hundreds of times. The
owner (Dec 7): "try a group-level version on a full month". Development only, on **September 2026** (the
development-only month), all comments sitewide. Nothing here touches June 2026 (scored) or any scoring month.

**v4i definition.**
1. Comment pairs within W = 10 s in the same subreddit. A comment with more than 50 earlier comments of its
   subreddit within W adds no pair (v4c's busy cap).
2. Chance per account pair: lambda_ij = sum over shared (subreddit, minute) cells of n_i x n_j x p_same, plus the
   adjacent-minute term (lam_hour's formula with 60-s blocks, window_probs(10, 60): p_same = 0.319). Computed from
   each data set's own rows (each copy its own profiles).
3. Candidate edges: obs_ij >= 2 and obs_ij >= 2 x lambda_ij.
4. Candidate groups: connected components of the 3-core of candidate edges. A component of more than 500 accounts is
   reported ("giant") and not flagged (a stated blind spot).
5. Group statistic: X_G = sum of obs over G's candidate edges; Lambda_G = sum of lambda over the same edges;
   p_G = Poisson upper tail P(N >= X_G | Lambda_G). Using edges only biases chance upwards for any group; the copies
   go through the same procedure and calibrate this.
6. Flagged accounts = members of groups with p_G < cut. Cut grid 10^-k for k = 3, 6, ..., 60. Cut rule: the
   loosest cut at which every copy flags 0 accounts.
7. Copies (nine): seconds re-drawn within the minute (seeds 1-3), within the hour (seeds 1-3), within the 30-s
   block (seeds 1-3), all with section 17's null_rows hashing.

Planted operations: the same scenarios, seeds and planting code as v4c (sw_run.plant_rows), over 30 days.

**Reachability, checked before fixing the criteria** (expected values; k uniform in {2,3,4}):
- small_exact: 129 events, X_G ~ 429 co-postings vs Lambda_G ~ 137; log10 p_G ~ -88. Per pair ~9.5, so every pair
  reaches obs >= 2; obs/lambda ~ 3.1 > 2.
- medium_jitter5: 343 events (a +-5 s jitter keeps every pair within 10 s), X_G ~ 1,143 vs ~365; log10 p_G ~ -231.
  Per pair ~2.6, so P(obs >= 2) ~ 0.74; each member keeps ~21 candidate edges, far above the 3-core's 3.
Both recall lines are reachable, unless the copies force the cut below about 1e-80 (then they are not; reported).

**Pass criteria (fixed before any v4i number is computed):**
1. The cut rule finds a cut in the grid (all nine copies flag 0 accounts there).
2. At that cut, mean planted recall over three seeds is at least 0.80 for small_exact and at least 0.50 for
   medium_jitter5.
3. Real flagged accounts at that cut are not like v4c's false alarms: their comment shares in threads with >= 1,000
   comments in the month, and in their own top subreddit, are each at most 1.5 times the shares for all accounts
   in v4i's candidate edges. No real flags satisfies this trivially (reported).

**Reported, not pass/fail:**
- every scenario's recall at every cut;
- copies' and real flags at every cut;
- the decoy FDR at every cut (mean copy flags / real flags, unique accounts);
- giant components (count and sizes);
- run time and peak memory.
If v4i passes, it may go into a future scoring month's predictions; if it fails, the ledger records it.

**Implementation notes (Dec 7 2026, ~22:30 EST, written before any v4i code touched real data).** Constants version 4
(`V4I_*`); driver `scripts/small_tests/sitewide/sw_v4i.py` (refuses any month that is not development-only). Where
the text above leaves a choice, the code does this:
- *Comment pairs.* obs_ij is v4c's count (sw_pairs.window_pair_keys: comment pairs of two different accounts in
  the same subreddit within 10 s; a comment with more than 50 earlier comments of its subreddit within 10 s adds
  no pair), streamed day by day across midnight as v4c.
- *lambda_ij in integers.* With S0 = sum over shared (subreddit, minute) of n_i x n_j and S1 = sum over (subreddit,
  minute) of n_i x (n_j one minute earlier + n_j one minute later), lambda_ij = (1150 x S0 + 55 x S1) / 3600, which
  is lam_hour's formula with window_probs(10, 60) (p_same = 1150/3600 = 0.319, p_adj = 55/3600). S0 and S1 are
  exact integers summed day by day (a day's table also holds the neighbouring days' boundary minutes), so the
  result does not depend on summation order. The edge rule obs >= 2 x lambda is compared exactly in integers:
  3600 x obs >= 2 x (1150 x S0 + 55 x S1). Lambda_G = (1150 x sum S0 + 55 x sum S1) / 3600 over the group's edges.
- *G's candidate edges* = the candidate edges left in the 3-core with both ends in G (every candidate edge between
  two members of the core survives the core).
- *Giant.* A component with more than 500 accounts (501 or more) is counted and its size reported; its p_G is not
  computed and its accounts are never flagged, at any cut.
- *p_G* = swcommon.poisson_sf_vec(X_G, Lambda_G) (values within 1e-9 of a grid cut recomputed with the plain
  same_second_pairs.poisson_sf). Groups do not depend on the cut: the cut only thresholds p_G.
- *Flags at a cut* = accounts in non-giant groups with p_G < cut (strict). Loosest cut = largest grid value.
- *Decoy FDR at a cut* = mean over the nine copies of their flagged accounts / the real data's flagged accounts;
  reported as undefined where the real data flags 0 (the copies' mean is still reported).
- *Copies.* As section 17 (sw_run.null_rows hashing: account, subreddit, second, duplicate rank, seed; jitter
  copies re-draw within the 30-s block). Each copy computes its own obs, lambda (its own minute profiles), edges,
  core and groups from its own rows.
- *Planted runs.* sw_run.plant_runs_spec's v4 runs and plant_rows unchanged (21 runs: six scenarios plus
  cross_sub_exact, reported only), over the 30 day files (small_exact 129 events, medium_* 343). Exact
  home-subreddit delta as section 8: a real pair's obs = real - real-in-home + (real+planted)-in-home and its
  lambda is unchanged, so only the real candidate edges can stay edges (obs can only fall); pairs with a planted
  account are new and their S0/S1 come from the month's minute profiles of the home subreddits (a planted account
  posts nowhere else). Groups, p_G and flags are then recomputed on the whole post-planting graph. Tested equal to
  a full recount.
- *Recall* = planted accounts in flagged groups / planted accounts (a flagged group may also hold real accounts);
  criterion 2's mean over seeds is an exact fraction. Real accounts flagged in each planted run are reported.
- *Criterion 3.* Baseline = every account with at least one candidate edge (step 3, before the 3-core) in the real
  data. Mega-threads = threads with >= 1,000 comments in the month (acts column th). Shares comment-weighted as in
  section 17 (sw_v4redesign.share_counts), compared exactly in integers against 1.5 x the baseline share. If the
  cut rule finds no cut, criteria 2 and 3 are not evaluated and v4i fails.
- *Also reported (sanity, not pass/fail):* per data set the pairs seen, pairs with obs >= 2 and with obs >= 3 (the
  latter comparable with v4c's candidate pairs), candidate edges, accounts in the 3-core, groups, giants.

**Development observation, Dec 7 2026 (~22:45 EST); the month run was NOT launched.**
- A one-week measurement run of v4i (Sep 8-14, sitewide/dev_week4_v4i; 2,791 s, peak 3.1 GB; obs >= 3 sanity counts
  identical to dev_week3) showed a structural flaw in step 4 of the design.
- The 3-core of candidate edges (obs >= 2 and obs >= 2 x lambda) is **one giant component of 224,378 accounts** in
  the real week; the copies' cores are giants too (229k-304k).
- Every in-core planted account of small_exact and medium_jitter5 (all seeds) sits inside the giant, which section
  18 does not flag. Recall is therefore 0 at every cut; the only planted run flagged at all was medium_jitter10 seed
  1 (9 accounts).
- The week's cut rule gave 1e-24 (the jitter copies flag 14-44 accounts down to 1e-21).
- A month has denser edges, so the giant would be the same or larger. The owner was told; the month run would only
  confirm a known failure, so it was stopped.
- **The flaw is the design's** (author: the main session): connected components of a k-core do not separate groups
  in a busy, densely linked platform. A reachability check on real data's component sizes (not only on planted
  arithmetic) would have caught it.
- **Next if this track continues:** split candidate structure with community detection (as Nizzoli et al. 2021 did
  after backbone filtering; Pacheco et al. 2021 second-hand). Real operations form small per-operator clusters
  (Keller et al. 2020). Check real component and community sizes on a week before fixing any criteria.
- Forecast U9 (docs/edison-upgrades-predictions.md) stays unscored: the frozen month test was not run.

## 19. Addendum, Dec 8 2026: two tracks after v4i, written before any code for them exists or any data is read
The owner (Dec 8): "1 yes 2 yes", meaning both tracks. They are independent. Track A feeds the next scoring month.
Track B is development only.

### 19A. Track A: "v3.1", the upgrades for the next scoring month (candidate: May 2026)
v3 itself is unchanged: same-second co-posting, subreddit scope, minute chance block, prefilter obs >= 2, 3-core,
the 50-accounts-per-second cap. Four additions, each forecast in docs/edison-upgrades-predictions.md (U2-U8) before
it is built:
1. **More copies.** Nine shuffled copies instead of one: seconds re-drawn within the minute, seeds 1-9. v3's
   chance model is the minute, so the minute copy is its matched decoy (June's single copy was minute seed 1).
2. **Cut grid and an FDR cut.** The per-pair edge p (frozen 1e-3 in June) gets a grid:
   5e-2, 2e-2, 1e-2, 5e-3, 2e-3, 1e-3, 1e-4, 1e-5, 1e-6, 1e-8, 1e-10. At each grid value the flags are the 3-core of
   the edges with p below it. Decoy FDR(t) = mean flagged accounts over the nine copies / real flagged accounts,
   unique accounts (Elias & Gygi 2007's target-decoy idea, read Dec 7 via Gemini's methods batch). The
   **FDR cut** is the loosest grid value with real flags >= 1 and FDR <= 0.10. The June rule (1e-3) is also
   reported at 1e-3, for continuity.
3. **Harder planted operations.** On top of v3's four scenarios and cross_sub_exact, three "lag" scenarios
   (medium size: 1 operation, 30 accounts, 80 events per 7 days). In a lag event, the first member posts at the
   event time and each other member posts a uniform whole number of seconds later, in [1, L]:
   medium_lag3 (L = 3), medium_lag60 (L = 60), medium_lag300 (L = 300). v3 cannot see any of them except by chance
   (same second only). That blindness is the point: U6 measures how much of a realistic mix v3 misses. Mean
   recall for U6 is over all eight scenarios (small_exact, medium_exact, sparse_exact, medium_jitter5,
   medium_lag3, medium_lag60, medium_lag300, cross_sub_exact), seeds 1-3, at the FDR cut.
4. **Robustness grid (multiverse, Steegen et al. 2016, read Dec 7 via Gemini).** Nine points: chance block
   {30, 60, 120 s} x core k {2, 3, 4}, each at the FDR cut found by the same rule within that point. A point hits
   if P1 (recall >= 0.80 for small_exact and medium_exact) and P2 (recall >= 0.60 for sparse_exact) both hold there.
   (60 s, k 3) is v3.1 itself.
5. **Dump gap audit** (Gaffney & Matias 2018: about 1% of comments missing per month in the 2016-17 Pushshift
   corpus; read Dec 7 via Gemini). It runs on the raw monthly file before the file is deleted, and needs no
   usernames. Comment IDs are base-36 numbers that Reddit gives out in rising order. Per clock hour (by
   created_utc), it records:
   - comments present;
   - the lowest and highest ID;
   - the IDs missing between consecutive present IDs (in ID order, assigned to the hour of the lower ID).

   An hour is a **flagged outage** if either:
   - its missing share (missing / (present + missing)) is above max(0.05, 3 x the month's median hourly missing
     share); or
   - its comment count is below 0.5 x the median of the same hour-of-week in that month.

   It reports the share of the month's comments that fall in flagged outages (U5), every flagged hour, and the
   month's overall missing-ID share. If an outage hour holds planted-event times, that is noted. Nothing is
   dropped from the scoring run because of the audit; it is context for the results.

Scoring-month needs: the May 2026 comments file (about 48 GB) needs the owner's yes and enough free disk (C: had
42 GB free on Dec 8, short of the ~54 GB needed). A predictions file for v3.1 is drafted, reviewed by a fresh
clone and frozen before May is read. It also needs the U2-U8 field names. The code is built and checked first on
September (the development month): synthetic tests first, then a September week.

**Implementation notes (v3.1), Dec 8 2026, written before any v3.1 code exists or touches data.** Constants version
5 (`V31_*`); driver `scripts/small_tests/sitewide/sw_v31.py`; audit `scripts/small_tests/sitewide/sw_gap_audit.py`.
Where the text above leaves a choice, the code does this:
- *sw_run.py is not edited.* Its sha256 is frozen in docs/edison-sitewide-predictions.md (June). The lag mode lives
  in `sw_v31.plant_rows`, a copy of `sw_run.plant_rows` with one added branch; a test proves it gives byte-identical
  rows (and leaves the random stream in the same state) as `sw_run.plant_rows` for every existing scenario and seed.
- *Lag events.* "First member" = the first of the event's members as drawn (`rng.choice` order); it posts at the
  event time. Each other member, in that order, draws its own delay `rng.integers(1, L + 1)`. The draw happens only
  in lag mode, so no other mode's random stream changes.
- *Planted runs.* The five v3 scenarios of June (`small_exact`, `medium_exact`, `sparse_exact`, `medium_jitter5`,
  `cross_sub_exact`) are `sw_run.plant_runs_spec`'s test "v3" runs unchanged: same seeds, home subreddits and rows as
  June. The lag runs draw from `SeedSequence([PLANT_SEED_BASE + seed, index in V31_LAG_SCENARIOS, 0, 0,
  V31_LAG_SEED_TAG])` (a fifth entry, so no stream equals an existing one), home subreddits as `plant_runs_spec`
  does. 24 runs (eight scenarios x seeds 1-3), each with the exact home-subreddit delta of section 8.
- *obs >= 2 is a rule, not only a pre-filter.* At the loose grid values one shared second could pass (for example
  1 - exp(-1/60) = 0.0165 < 2e-2), so June's "lossless" argument no longer holds there. 19A keeps v3's "prefilter
  obs >= 2", so a pair needs at least 2 shared seconds at every grid value and every robustness point.
- *Chance at block B.* lambda = S0_B / B, S0_B = the integer sum over shared (subreddit, B-second block) of nA x nB,
  from each data set's own rows (each copy its own profiles). At B = 60 this is June's lam_minute exactly (tested).
  B = 30, 60, 120 all divide a day, so no block crosses a day file.
- *Copies at the robustness points.* The same nine minute copies serve all nine points; a point changes the chance
  model and the core, not the copies. At B = 30 each copy's lambda uses its own 30-s profile (the minute re-draw moves
  comments between half-minutes).
- *FDR.* Unique flagged accounts. FDR(t) = (sum of the nine copies' flags / 9) / real flags, undefined when real
  flags are 0. The cut rule compares exactly in fractions: real >= 1 and sum <= 9 x 0.10 x real. The loosest grid
  value = the largest p.
- *No FDR cut.* If no grid value qualifies at a point, that point's recall at the FDR cut is not evaluated and the
  point is not a hit (it still counts in the nine). If v3.1 itself (60 s, k 3) has no FDR cut, U2 and U6 are reported
  as "no cut"; the June rule (1e-3) is reported either way.
- *Recall.* Per scenario, the exact mean over seeds of planted_flagged / planted_accounts. U6 = the mean over the 24
  runs (eight scenarios x three seeds), equal to the mean of the eight scenario means. P1 and P2 at a point use the
  same exact fractions. Real accounts flagged inside planted runs are reported, never used in the FDR.
- *Month gate.* The driver runs on a development-only month, or on a month named in `V31_FROZEN_MONTHS` (empty
  now). Every other month is refused before any data is opened.
- *Gap audit.* Each line is parsed with orjson and only "id" and "created_utc" are accessed; the author field is
  never accessed, kept or written. IDs are base-36 integers. Comments created outside the month are counted and left
  out of the hourly table and of the gap sequence (an outlier ID would otherwise create one huge false gap); a
  repeated ID counts once (repeats are reported). Missing IDs = the gaps between consecutive present in-month IDs,
  each assigned to the hour of the lower ID; the ten largest gaps are reported so one odd gap can be seen. Missing-
  share median over hours with present + missing > 0; an hour with neither gets no missing-share flag. Hour of week
  by UTC, Monday 00:00 = 0; the same-hour-of-week median includes the hour itself (4 or 5 values; with an even count,
  the mean of the middle two). Both rules are strict ("above", "below") and exact in fractions. U5 = comments present
  in flagged hours / comments present in the month. The audit keeps state in a work folder and resumes after a
  stop by skipping the decompressed bytes already counted. Planted events in outage hours: `sw_v31.py` takes the
  audit's output as an optional fifth argument and reports, per planted run, the events whose time falls in a
  flagged hour.

### 19B. Track B: "v4j", community detection for the group-level 10-second test (development only)
v4i's 3-core of candidate edges was one 224k-account component on the September week (section 18). v4j keeps
v4i's steps 1-3 (pairs within 10 s, lambda, candidate edges) and the 3-core. It then splits the core into
communities with the Leiden algorithm, optimising the Constant Potts Model (CPM), weighted by obs.
- Credit, Leiden: Traag, Waltman & van Eck 2019. Credit, CPM: Traag, Van Dooren & Nesterov 2011. Neither paper
  has been read in this project; this is background knowledge. CPM is chosen because, unlike modularity, it has
  no resolution limit, so it does not merge small groups inside a big network.
- Community detection after filtering also follows Nizzoli et al. 2021, read in full Dec 7. Keller et al. 2020,
  read in full Dec 7, found small per-operator clusters.

Then v4i's step 5 (group Poisson tail) runs per community.

**Step B1, measurement only, no pass/fail.** As section 18's lesson says, check real community sizes before fixing
criteria. Use the September week (Sep 8-14, already development data; reuse dev_week4_v4i's saved edges). For CPM
resolutions gamma in {0.5, 1, 2, 4, 8}, with seed 1, report:
- community size distribution, for the real data and the nine copies;
- for every planted run (small_exact, medium_jitter5 and the rest, three seeds): where planted accounts land, as
  the share of planted accounts in communities of <= 500 accounts, and the planted share of their communities
  (purity);
- flags by cut and copies' flags by cut (v4i's grid and cut rule).

Aggregate numbers only. Output: sitewide/dev_week5_v4j_measure.

**Step B2.** Only after B1 is read: a dated addendum fixes gamma, the pass criteria (with reachability checked
against both the planting arithmetic and B1's real community sizes) and the run (a September month). Then the
run. If B1 shows that no gamma separates planted groups (planted share in communities <= 500 below 0.8 for
small_exact at every gamma), track B stops and the ledger records why.

### 19C. Development observations, Dec 8 2026 (~20:15 EST); September week Sep 8-14 only
**B1 (v4j community measurement; sitewide/dev_week5_v4j_measure, 6,140 s, peak 1.7 GB).**
- The split works: on the real week the 224k-account core splits into small communities. At gamma 0.5 the largest
  is 49 accounts; at gamma 1 it is 24; there are no giants at any gamma. Copies look alike.
- Planted groups come out pure. At gamma 1, small_exact lands in 2 communities per seed (sizes 8+2, 7+4, 9+2), with
  purity 1.0 apart from one mixed community of 4. At gamma >= 4 they shatter into singletons, because a planted pair
  co-posts only about 2-3 times in a week and gamma is in co-postings per pair.
- The shuffled copies are the barrier. Their communities reach very small p:
  - at gamma 1, the copies still flag 97 accounts at 1e-24 and no cut exists down to 1e-60;
  - at gamma 2 the cut is 1e-33;
  - at gamma 4, 1e-12;
  - at gamma 8, 1e-9.

  Planted p values are 1e-11 to 1e-16 at gamma 1, so recall at the copies' cut is 0 at every gamma. Cause: the
  community p sums only edges that were already selected for high obs (obs >= 2 x lambda), and Leiden then picks
  the densest sets. That double selection makes the Poisson tail far too optimistic, for copies as well as real
  data. The stop rule in 19B (planted share in communities <= 500 below 0.8) is not triggered: the share is 1.0
  for small_exact. But that measure turned out to be too weak a test.
- **What B2 would need** (not decided; for the owner):
  - a month, where planted pairs co-post about 4x as often (section 18's arithmetic);
  - a community score that does not reuse the selected edges, for example calibrated directly against the copies'
    community scores at the same size, or held-out days (find communities on half the days, score them on the
    other half).

**v3.1 on the week (sitewide/dev_week6_v31, 2,014 s, peak 1.9 GB).** The code ran end to end.
- The real week flags 0 accounts at every edge p from 1e-2 down (June's month flagged 4 at 1e-3). The copies flag
  only at 5e-2 and 2e-2 (FDR 0.93 and 0.88). So no grid value has real flags >= 1 with FDR <= 0.10, and the FDR cut
  is "none" on this week. Every robustness point is a miss for the same reason (0/9).
- Planted recall at 1e-3 on the week: small_exact 0.97, medium_exact 0.47, sparse_exact 0. The lag, jitter5 and
  cross-subreddit scenarios are 0 at every cut, as expected for a same-second test.
- **Rule gap found before any scoring month was read:** as written, the FDR cut gives "no cut" whenever real flags
  are few, even when the copies are clean. A dated addendum before the v3.1 predictions are frozen should add a
  fallback: if no grid value meets the FDR rule, use June's rule (the loosest value at which all nine copies flag
  0). The owner decides; nothing is changed yet.

### 19D. Addendum, Dec 8 2026 (~20:40 EST): the owner's decisions on 19C
The owner (Dec 8): "1 yes / 2 park it / 3 yes".
1. **v3.1 cut fallback, adopted before any scoring month is read.** If no grid value meets the FDR rule, the cut is
   the loosest grid value at which all nine copies flag 0 accounts (June's rule, now applied over nine copies). If
   that does not exist either, there is no cut. Output says which rule chose the cut. Constants version 6 adds
   V31_FALLBACK_RULE; nothing earlier changes.
2. **Track B (v4j) parked.** Its 19C diagnosis stays on record: the communities are right, the community score is
   biased. It may be resumed later with an unbiased score on a full month.
3. **May 2026 download approved.** May 2026 becomes the candidate scoring month for v3.1. RC_2026-05.zst is
   47,844,685,635 bytes (Academic Torrents 55199eff9368cde1f5c1262dd7c1af09f7503ea5, from Arctic Shift's
   download_links.md). The gap audit runs on it before the file is deleted. Nothing from May is analysed before the
   v3.1 predictions are frozen. The audit's output file is not opened before then.

### 19E. Addendum, Dec 9 2026 (~10:15 EST): May 2026 named for v3.1; U5 dropped from the v3.1 predictions
- **May acts built.** run_may.py finished Dec 9 02:40: 349,577,451 comments in 31 UTC day files, 0 unreadable lines,
  0 outside the month, salt check matched (`acts_2026-05/manifest.json`); gap audit written; dump deleted. These
  converter counts are the only May numbers produced for analysis.
- **Slip, recorded before the predictions are drafted.** While checking that the gap audit had finished, the working
  session printed `gap_audit_2026-05/STATUS.txt`, which carries the audit's headline (flagged hours and the share of
  comments in them). Its `out.json` was not opened. So the May gap-audit result is no longer blind. The owner
  (Dec 9): drop it. The v3.1 predictions file has no gap-audit line. The Dec 7 forecast U5
  (`docs/edison-upgrades-predictions.md`) was registered before the audit ran and is scored in that file's results
  as registered. Lesson: a job's STATUS file shows progress only; results go only in its output file.
- **Constants version 7:** `V31_FROZEN_MONTHS = ("2026-05",)`, so sw_v31.py may read May once its predictions file
  is frozen. Nothing else changes. The month-gate test now uses April 2026 as its refused example. 65 tests OK.

### 19F. Addendum, Dec 9 2026 (~21:00 EST): after May; the owner's decisions
May 2026 scored (`docs/edison-v31-results.md`): V1, V2, V4 hit; V3 missed. The owner (Dec 9): "1 cut it / 2 check
it / 3 do it".
1. **The FDR cut is dropped.** On May it found nothing: the copies flag 70-95% as many accounts as the real data
   wherever anything is flagged, and the cut came from the fallback. Future same-second runs use June's rule over the
   nine copies (the loosest grid value at which every copy flags 0; that is V31_FALLBACK_RULE) as the rule itself.
   Nothing frozen changes. The code change waits for the next predictions file, and that file states it.
2. **Lag check done; the cause is a planting artefact** (results addendum). Filler comments are drawn with
   replacement from the real timestamps of the home subreddits, so in a small home subreddit planted accounts share
   seconds by construction. Any future planted harness must fix this before it is used for a prediction. Two
   options, to be decided with the next design:
   - draw each filler's minute from the real times and its second uniformly within that minute;
   - or require home subreddits above a minimum size.

   Either fix also needs a test that blind-spot scenarios stay at 0 on synthetic data. June and May verdicts stand
   as scored.
3. **edison-sitewide-2 is merged into main.**
