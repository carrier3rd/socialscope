# Edison upgrades: forecasts registered before they are built or run

**Status: registered Dec 7 2026 (~20:50 EST), at the owner's request ("put those in a predictions file").**
- Never edited from here on; additions only as dated addenda at the end. Results go in
  `docs/edison-upgrades-results.md`, misses included.
- When this was written:
  - none of the upgrades below had been built, except the three 10-second redesigns (design section 17). Their
    development-week run was in progress, and its output did not exist yet;
  - the next scoring month had not been chosen, and no data from it had been read.

**What these are.** Forecasts of what the planned upgrades will do, made by Claude (the project's working session)
from the reading of Dec 7 (target-decoy false-discovery control, missing data in Reddit archives, harder planted
operations, multiverse grids) and from the June 2026 sitewide results. They are looser than a test's own
predictions file. Each upgrade still gets its own frozen predictions file, with exact field names, before it runs on
a scoring month. Where the two disagree, that file governs the test; these lines are scored here as forecasts.

**Terms.**
- **Next scoring month:** the first month, chosen after today, that no Edison test has read sitewide, frozen and
  scored like June 2026.
- **FDR(t):** at cut t, the mean number of flagged accounts over the shuffled copies divided by the number flagged in
  the real data (Elias & Gygi 2007; Benjamini & Hochberg 1995), counted on unique accounts.

## Already measured, so not forecasts (stated for the record)
- On June 2026, v4c's FDR (minute copies, the ones that flag) is about 0.62 at its strictest cut (1e-20: real 534,
  copies 325-336) and about 0.82 at 1e-6 (real 28,753, copies about 23,500). No cut in its grid is near 0.10.

## Forecasts

| ID | Forecast | Scored when | Hit if |
|---|---|---|---|
| U1 | **10-second redesigns on the development week (design section 17):** v4f passes all three criteria; v4g fails; v4h fails | when the Dec 7 development run (sitewide/dev_week3_v4redesign) is read | all three verdicts as stated |
| U2 | **v3 with an FDR cut, next scoring month:** at the loosest cut with FDR <= 0.10, v3 flags between 10 and 300 real accounts | first scoring month with an FDR-cut v3 | 10 <= flagged <= 300 |
| U3 | **What those flags are:** of the flagged groups a person reviews, at least half are scheduled or tool-driven posting (like June's daily streak comments), not an influence operation | after the review of U2's flags | share of reviewed groups judged scheduled or tool-driven >= 0.5 |
| U4 | **v4c stays noisy on a new month:** no cut in v4c's grid has FDR <= 0.10 | next scoring month (if v4c is still reported) | no such cut |
| U5 | **Dump gap audit:** less than 1% of the next scoring month's comments fall in flagged outages (ID-sequence gaps or hours with dropped data) | when the audit is first run on the next scoring month | share < 0.01 |
| U6 | **Harder planted operations:** with a planted set that mixes exact, a few seconds' delay, minutes' delay and cross-subreddit operations, v3's recall averaged over all those scenarios is between 0.40 and 0.60 | first run with that harder set (frozen in its own predictions file) | 0.40 <= mean recall <= 0.60 |
| U7 | **Robustness grid:** across a small grid of alternative windows, cut-offs and minimum counts frozen with the next run, v3's planted-recall lines (P1-P2 style) hit at least 80% of the grid points | first run with a frozen grid | share of grid points with hits >= 0.80 |
| U8 | **Overall direction:** compared with June 2026, the next scoring run reports more flagged leads (U2), lower average planted recall (U6), and FDR at every reported cut | the next scoring run | all three hold |

## Reasons, briefly
- **U1:**
  - v4f's jitter window sits between the planted delay (seconds) and organic bursts (minutes).
  - v4g and v4h meet rotating planted membership. Each planted pair aligns on few comments, and a group's internal
    edges have similar weights, which a disparity filter discards. This weakness was written into design section 17
    before the run.
- **U2/U3:** v3's copy flagged 0 in June, so an FDR cut can loosen it. June's only real group was daily scheduled
  streak comments.
- **U4:** v4c's minute copies flag almost as much as the real data at every cut, on both the development week and
  June.
- **U5:** recent archives are probably more complete than the 2016-17 corpus (about 1% missing a month in Gaffney &
  Matias 2018); not yet measured.
- **U6/U7:** v3 is blind to any delay and to cross-subreddit operations by design, so mixing those in lowers mean
  recall. Its exact-second power has held on every run so far.

## Addendum, Dec 7 2026 (~22:00 EST): forecast for v4i (design section 18), registered before it is built or run
| ID | Forecast | Scored when | Hit if |
|---|---|---|---|
| U9 | v4i meets criteria 1 and 2 (a cut exists; small_exact >= 0.80 and medium_jitter5 >= 0.50) but **fails criterion 3** (real flags concentrated in big threads or single subreddits, as organic sub-minute bunching), so v4i fails overall | when v4i's September run is read | C1 holds, C2 holds, C3 fails |
Reason: the group sum makes planted operations easy to see, and the minute/jitter copies can keep false alarms at
0. But real live threads bunch within the minute, which the minute chance model does not price: those groups
should appear as real flags with high big-thread shares.
