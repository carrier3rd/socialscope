# Brigade alarm v2: addendum, Dec 17 2026 (baseline week oct13 dropped; run inputs fixed before the test week is read)

Added after `brigade-alarm-v2-predictions.md` (Nov 5 2026) and `brigade-alarm-v2-addendum-2026-11-30.md`. Neither is
edited. Written and committed before the Nov 3-9 test week is opened; no v2 result on Nov 3-9 exists or has been read.

## 1. oct13 dropped from the baseline (owner decision, Dec 17 2026)

The registered baseline for the Nov 3-9 test is aug18, sep08, sep22, oct13, oct20, oct27. oct13 lies inside the
sealed reserve (Oct 6-19 2026, sealed by the owner on Nov 30 2026, "never read"; `scripts/brigade_alarm/locks.py`).
The two rules conflict. The owner chose to keep the seal: **the baseline for the score of record is aug18, sep08,
sep22, oct20, oct27** (five weeks). The registered rule is otherwise unchanged (`--alarm-rule v2`, defaults).

Known consequence, found on development data on Nov 30 2026 (addendum of that date, section 7): v2's NB cut depends on
which baseline weeks are used (the LivestreamFail Oct 27 hour had 16.8 expected accounts in the Nov 5 setup and 19.7
in the Nov 30 setup). So the Nov 3-9 alarms under this baseline may differ from what the registered six-week baseline
would have given. The predictions were not changed to allow for this; they are scored as written.

## 2. Run inputs, fixed now

- Weeks, all comments, from the PC's copies of the weekly pulls (`socialscope_data/reddit_pulls/<week>/`):
  aug18, sep08, sep22, oct20 (5 subs only: atrioc, Destiny, h3h3productions, Hasan_Piker, LivestreamFail, from the
  `six_oct20` pull), oct27 (the full Oct 27 - Nov 2 pull, 18 subs), nov03 (test week, 18 subs). aug25 is not used.
- The original pull zips only. The autumn gap-fill (Dec 11-17 2026) wrote missing items to side files next to the
  oct27 and nov03 pulls; those side files are NOT merged, so the data is what the predictions were written for. The
  results file states how many items the gap-fill found for nov03.
- Ban list (prediction 5): r/BotBouncer posts flaired "banned" from the seven post zips on the PC covering
  2026-07-01 to 2026-11-23 (bb_julaug, bb_pre_oct20, bb_oct20_27, bb_nov, bb_weekly x3). Nothing from December.
- A new salt made for this run only, kept out of git, deleted after the run (as in the Nov 30 development rerun).
- `scripts/crosslinks.py` is not run for this score; the cross-link Kumar check (descriptive only) is left out and
  the results file says so.

## 3. Scoring notes fixed now

- Predictions 1-5 are scored from `rules.v2` of the run. Prediction 6 needs a blind human read of threads; until a
  person does that read, it is reported as "not scored (blind read pending)", not as a hit or a miss.
- Exposure on record: on Dec 13 2026 a Patient Zero diagnostic printed the whole-subreddit weekly comment total for
  r/Hasan_Piker for Nov 3-9 (14,017; Patient Zero addendum A2). One weekly total, no hours, threads or accounts. It is
  stated in the results; it does not bear on any hourly v2 prediction.

## 4. Unlock

The "brigade v2 test week" lock in `locks.py` is opened (`unlocked=True`) in the next commit, on its own, by the
owner's decision of Dec 17 2026. The sealed reserve stays closed.
