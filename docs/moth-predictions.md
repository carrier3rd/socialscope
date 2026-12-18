# Moth: frozen prediction (Dec 3 2026)

Moth asks whether Bluesky posts that name Hasan Piker in a spelling a search would find ("hasan piker",
"hasanabi") draw more replies from strangers than posts that name him only in a misspelled form that keeps the
surname ("hassan piker" and similar), using the poster's regular repliers as the control. Code and constants:
`bluesky/moth/` (constants version 4, sha256 `af9af19bd90ef60327115e17cd6048beb87dc1e328bf41fb3146f487b598d0f6`,
FROZEN). Data from tiago.zip/datasets.

**Held-out units:** top-level posts created 2026-09-01 to 2026-10-29 (UTC). Not yet scored; they are scored once,
after this file is committed.

**Prediction:** the headline number, outsiders' Mantel-Haenszel risk ratio divided by regulars' (block
`all_units`), lies between 0.75 and 1.35, and its 95% bootstrap interval includes 1: no search effect.

- **Hit for the prediction:** the estimate is in [0.75, 1.35] and the interval includes 1.
- **Search effect:** the interval lies wholly above 1. That would contradict the prediction.
- **Anything else** (for example an estimate outside the range with an interval that includes 1): reported as a
  miss on the range, with no search effect shown.

Basis: development months (units 2026-07-29 to 2026-08-31), constants v3: ratio 0.96 (0.69-1.31); outsiders 1.16
(0.90-1.55), regulars 1.20 (0.90-1.69). Development was looked at three times (v1, v2, v3); each change is
recorded in the private design with its reason (v2: a stratum for the poster's usual attention; v3: fixes from an
independent code review). Limits: follows made before July 2026 are not in the data; a search for the surname
alone finds both arms; keyword feeds and keyword search cannot be told apart; quote posts cannot be excluded.

## Result (added Dec 3 2026, after scoring; the prediction above is unchanged)

Scored once with constants v4 (sha256 af9af19b..., checked at run start), units 2026-09-01 to 2026-10-29:
7,534 searchable posts (4,190 posters), 375 misspelled posts (310 posters).

| | searchable | misspelled | Mantel-Haenszel risk ratio (95%) |
|---|---|---|---|
| a stranger replied within 48 h | 15.5% | 13.6% | 1.09 (0.86-1.46) |
| a regular replied within 48 h | 15.8% | 11.2% | 1.26 (0.95-1.74) |
| **strangers relative to regulars** | | | **0.86 (0.63-1.23)** |

**Hit: 0.86 is inside [0.75, 1.35] and the interval includes 1. No search effect.** Without hashtag posts: 0.87
(0.63-1.22). Within the 64 posters who used both spellings: 1.11 (0.57-2.36). Data from tiago.zip/datasets.

---

**Addendum, Dec 17 2026 (from the Dec 6 2026 repo audit).** The results of this study are recorded in this file, below the predictions, and there is no separate results file. This predates (or rather departs from) the rule that results go in their own `*-results.md`. The predictions section above was not changed when the results were added (checked commit by commit on Dec 6 2026).
