# Edison upgrades: forecast results

Forecasts: `docs/edison-upgrades-predictions.md` (registered Dec 7 2026, 2fbb66c). Scored as each piece runs;
misses included.

| ID | Forecast | Result | Verdict |
|---|---|---|---|
| U1 | v4f passes all three section-17 criteria; v4g fails; v4h fails | all three fail (planted recall 0 at every cut; design section 17 result, Dec 7 ~21:40) | **MISS** (v4f failed; the v4g and v4h parts were right) |
| U2 | v3 with an FDR cut flags 10-300 real accounts on the next scoring month | May 2026: no grid value met the FDR rule; the cut came from the fallback (2e-3), where real flags are 0 (`v31.cut_rule_used` "fallback_all_copies_0") | **MISS** |
| U3 | at least half of U2's reviewed flagged groups are scheduled or tool-driven | no flagged groups at the cut | not scorable |
| U4 | v4c has no cut with FDR <= 0.10 on the next scoring month | v4c not run on May (sw_v31.py does not compute it) | not scorable |
| U5 | under 1% of the next scoring month's comments fall in flagged outages | May 2026 gap audit: 0 flagged hours, share 0/1 (missing-ID share overall 0.48%) | **HIT** |
| U6 | mean recall over the harder mix between 0.40 and 0.60 | 289/720 = 0.4014 at the fallback cut 2e-3 | **HIT** (narrow; see below) |
| U7 | at least 80% of robustness grid points hit | 9 of 9 (six at fallback cuts with 0 real flags) | **HIT** |
| U8 | more leads than June, lower mean recall, FDR at every reported cut | (a) real flags at the cut 0, not > 4: miss; (b) 289/720 < 3/5: holds; (c) holds | **MISS** (part a) |

**U1, why it missed.** The forecast missed a structural limit. All three variants need >= 3 co-postings per account
pair, and the rotating planted operations give a planted pair only ~2.2 (small) or ~0.6 (medium) co-postings in a
development week (design section 17, diagnosis). v4f's jitter idea was never really tested: the planted pairs never
became candidates.

**U2-U8, scored Dec 9 2026 on May 2026** (run and details: `docs/edison-v31-results.md`; field names fixed in
`docs/edison-v31-predictions.md` before May was read).
- **U2 and U8 missed for one reason:** on May the copies flag almost as many accounts as the real data wherever
  anything is flagged (FDR 0.70-0.95), and nothing is flagged below that. The forecast assumed v3's clean copies in
  June meant a looser cut would find more real leads; in May there was nothing beyond chance to find on this grid.
- **U5 hit, with a caveat:** the working session saw the audit's headline in its STATUS file on Dec 9 before
  opening out.json (design 19E). The forecast itself was registered Dec 7, before the audit ran.
- **U6 hit narrowly and partly by luck.** The three exact scenarios give at most 3/8 = 0.375 (the Dec 9 review
  pointed this out before May was read; draft 2 expected a miss). The hit comes from two seeds of delayed
  scenarios: medium_lag300 seed 2 (18 of 30 flagged, cause unchecked) and medium_lag60 seed 1 (4 of 30). Without
  them U6 would be 0.375.
- **U7's 9/9** shows recall holds across the grid, not that the FDR rule works there: six points used the fallback.
