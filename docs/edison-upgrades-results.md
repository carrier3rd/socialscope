# Edison upgrades: forecast results

Forecasts: `docs/edison-upgrades-predictions.md` (registered Dec 7 2026, 2fbb66c). Scored as each piece runs;
misses included.

| ID | Forecast | Result | Verdict |
|---|---|---|---|
| U1 | v4f passes all three section-17 criteria; v4g fails; v4h fails | all three fail (planted recall 0 at every cut; design section 17 result, Dec 7 ~21:40) | **MISS** (v4f failed; the v4g and v4h parts were right) |
| U2-U8 | (not yet run) | | pending |

**U1, why it missed.** The forecast missed a structural limit. All three variants need >= 3 co-postings per account
pair, and the rotating planted operations give a planted pair only ~2.2 (small) or ~0.6 (medium) co-postings in a
development week (design section 17, diagnosis). v4f's jitter idea was never really tested: the planted pairs never
became candidates.
