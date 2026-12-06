# Edison 1 predictions: DRAFT (not frozen)

Draft for the owner's OK and an independent fresh-clone review. Not a registered prediction until it is copied to
`docs/edison-1-predictions.md`, its script hashes are filled in and it is committed and pushed. The July 2026 data
it predicts is being pulled (started Dec 5 2026) and is sealed: no analysis opens it before that commit.

## What is tested
Three Edison tests (ledger: docs/edison-ledger.md; development: docs/edison-dev-notes.md), each run unchanged on a
month none of them has seen:

| Test | Version | Script (as committed) |
|---|---|---|
| ST-13 same-second co-posting | v3 (exact second, 3-core) | scripts/small_tests/same_second_pairs.py |
| ST-13 near-simultaneous co-posting | v4c (within 10 s, >= 3 co-postings, cut from shuffled copies) | scripts/small_tests/same_window_calib.py |
| ST-01 timing rhythm | SEC (second-of-minute) from st01_rhythm.py; MIN2 (minute-of-hour against session-shifted copies) | scripts/small_tests/st01_rhythm.py, st01_min_session.py |
| ST-02 co-reply | v2 (groups span two subreddits) + group office check from v1 | scripts/small_tests/st02_coreply_v2.py, st02_coreply.py |

Not included: ST-01 SLEEP (killed as built), ST-01 OFFICE per account (wrong level), ST-04 (parked).

## Data
- **Scoring month:** July 2026, four 7-day weeks Jul 1-28 (Eastern days, as every weekly pull), the same 18
  subreddits as the development weeks (Asmongold, Conservative, Destiny, Hasan_Piker, IsraelPalestine, LeftoversH3,
  LivestreamFail, Palestine, PoliticalCompassMemes, TankieTheDeprogram, atrioc, dsa, h3h3productions, neoliberal,
  samharris, thebulwark, thedavidpakmanshow, ukraine), pulled from Arctic Shift with scripts/reddit_pull.py.
- **Why July:** the only whole month that no Edison test has read (development used the weeks of Aug 18, Sep 8 and
  Sep 22; ST-04 read all of September) and that no other study's lock covers (keyword study: Oct 6-19 reserve,
  Nov 17 onward; brigade alarm v2: Nov 3-9).
- **Unit:** comments in every test. ST-02 counts only comments that reply to a comment.
- **Development data stays development data:** nothing below is re-tuned on July.

## How it is run
Each script runs exactly as committed, with the four July week folders as its arguments (the same way the dev runs
took three week folders). Planted operations are added to July's real comments by the scripts themselves, with
their fixed seeds; the number of planted events scales with the number of weeks, as in development.
All outputs are aggregate. Any real account or group that is flagged is described in aggregate only (size,
subreddits, threads, timing) and kept as a private lead; no account is named or labelled anywhere.

## Predictions
"Recall" = share of planted accounts flagged, averaged over the script's three seeds. "Real flags" = real accounts
flagged. Each line is scored hit / miss; a line whose run fails is "not scorable" and says why.

**ST-13 v3 (exact second)**
- P1. Recall >= 0.80 on the 10-account and the 30-account exact-second operations (dev: 0.90-1.00 and 1.00).
- P2. Recall >= 0.60 on the sparse exact-second operation (dev: 0.90-1.00 over three weeks).
- P3. Real flags <= 5, and 0 in the seconds-re-drawn copy (dev: 0 and 0).

**ST-13 v4c (within 10 s)**
- P4. The rule finds a cut (some value in the grid where all six shuffled copies flag 0) (dev: yes, 1e-3).
- P5. At that cut, recall >= 0.80 on the 10- and 30-account exact operations and >= 0.70 on the +-5 s jitter
  operation (dev: 1.00, 0.97-1.00, 0.80-1.00).
- P6. At that cut, real flags <= 5 (dev: 0).

**ST-01 SEC and MIN2**
- P7. SEC real flags <= 2 x the seconds-re-drawn count + 5 (dev: 12 vs 10); scheduler recall >= 0.95 (dev: 1.00).
- P8. MIN2 real flags <= 2 x the larger of its two chance counts + 5 (dev: 7 vs 3 and 2); quarter-hour recall
  >= 0.50 (dev: 0.65-0.85).

**ST-02 v2 (co-reply)**
- P9. The rule finds a cut (dev: yes, 1e-3).
- P10. At that cut, recall >= 0.80 on the 10-account and 30-account operations, organic and office-hours timing
  (dev: 1.00, 0.90-0.97, 0.93-0.97).
- P11. At that cut, real flags <= 10 (dev: 0 after the two-subreddit rule; 33 before it).
- P12. Group office check: every planted office-hours group has <= 5% of random groups at or above its office
  share, and fewer than half of the planted organic groups do (dev: 1-2%; organic 23-95%).

**Stated misses (expected, so not predicted as hits):** ST-02 misses replies spread over 30 minutes and operations
confined to one busy subreddit; ST-13 v4c misses +-30 s jitter; ST-01 MIN2 catches runs every 15 minutes only
about half the time.

## What a result would mean
- Planted recall checks that the method still works on new data with the same cut-off rules; it cannot say how
  real operations look, because the planted ones are our own model of them.
- The real-flag lines are the false-alarm check on a month the tests never saw. Low real flags do not show there
  were no operations in these subreddits in July; the tests can only see the kinds of operation planted here.
- The 18 subreddits are not Reddit. A sitewide version is the next step (owner, Dec 5 2026).

## Before freezing (checklist)
- [ ] Owner's OK on this draft.
- [ ] Independent fresh-clone review; every finding verified and answered.
- [ ] SHA-256 of every listed script filled in below, from the commit that freezes this file.
- [ ] July pull finished; its file list and sizes recorded here without opening the files.
- [ ] Copied to docs/edison-1-predictions.md, committed and pushed before any July file is read.

| Script | SHA-256 |
|---|---|
| (filled at freeze) | |
