# Edison: do the kept tests flag ordinary human brigaders? (Kumar 2018 check) — results

Scored Dec 6 2026, ~21:11 EST, by the frozen scorer, against docs/edison-kumar-check-predictions.md (frozen at
edison 57e5138 before any of the data was read). Run from a checkout pinned at 57e5138; the 13 script hashes were
checked against the frozen file before the build (13/13 match). Unit: comments. Counts only; no account is named.

## Result: 9 of 9 HIT
| line | test | arm | mobilizers flagged / accounts | controls flagged / accounts | diff (pp) | Fisher p | result |
|---|---|---|---|---|---|---|---|
| K1 | ST-13 v3 | H | 0 / 3,445 | 0 / 3,322 | 0 | 1 | HIT |
| K2 | ST-13 v3 | C | 0 / 2,820 | 0 / 2,719 | 0 | 1 | HIT |
| K3 | ST-13 v4c (cut 1e-3) | H | 0 / 3,445 | 0 / 3,322 | 0 | 1 | HIT |
| K4 | ST-13 v4c (cut 1e-3) | C | 0 / 2,820 | 0 / 2,719 | 0 | 1 | HIT |
| K5 | ST-01 SEC | H | 5 / 2,495 | 3 / 1,617 | +0.02 | 0.61 | HIT |
| K6 | ST-01 SEC | C | 7 / 1,862 | 4 / 1,384 | +0.09 | 0.46 | HIT |
| K7 | ST-01 MIN2 | H | 2 / 2,495 | 2 / 1,617 | -0.04 | 0.83 | HIT |
| K8 | ST-01 MIN2 | C | 2 / 1,862 | 2 / 1,384 | -0.04 | 0.79 | HIT |
| K9 | precondition: v4c finds a cut in all four folders | | 1e-3 in all four | | | | HIT |

Reported beside, not scored: ST-02 v2 chose 1e-3 in all four folders and flagged 0 mobilizers and 0 controls in
both arms.

## The folders (built Dec 6 2026, 20:56)
6,306 mobilizer-control pairs (6,309 mobilizers; 3 had no possible control). Comments in [link - 14 d, link + 14 d):
| folder | people listed | with comments | comments |
|---|---|---|---|
| H mobilizers | 3,445 | 3,445 | 531,574 |
| H controls | 3,460 | 3,322 | 277,485 |
| C mobilizers | 2,820 | 2,820 | 418,318 |
| C controls | 2,828 | 2,719 | 259,632 |
Match quality (activity in the source subreddit before the link): exact 30-day count for 95% of H pairs and 92% of
C pairs; medians equal (H 3 and 3, C 4 and 4). Mobilizers still wrote 1.6-1.9 times as many comments as their
controls in the window, the gap the frozen limits named (activity elsewhere on Reddit and after the link is not
matched). That gap can only push mobilizer flags up; none appeared.

## How far this goes
- **ST-01 (SEC, MIN2): the cleanest result.** Both tests flagged a few accounts in both groups (0.1-0.4%, the
  2014-17 background the predictions expected), at the same rate for mobilizers and controls. Joining a brigade did
  not make people look clock-driven.
- **ST-13 v3: a real negative.** The planted runs inside the script, reported beside (not calibrated to this data,
  as the predictions say), still found planted same-second groups in these folders: mean recall per folder 0.83-0.97
  for small exact groups and 0.44-0.73 for medium exact ones (0-0.13 for sparse, 0 for 5 s jitter, as in Edison 1).
  So v3 could flag a tight group here and flagged no human brigader.
- **ST-13 v4c: weaker.** Its planted recall in these folders was near zero except small exact groups (0.6-0.9 in
  the runs that caught them), because one-week plants are spread over 3.3 years of data. Zero flags here say less.
- **ST-02 v2: says nothing here.** Planted recall 0 in every scenario and folder (its thread background breaks on
  people-only folders, the reason it was not scored).
- Limits as frozen: 2014-17 Reddit, not 2026; people-only folders, not whole subreddits; none of the tests uses the
  arrival timing Kumar's label selected on.

## Files (private, not published)
refdata/kumar_check/OUT (comment zips with account names), R/*/v4c/*.pkl.gz; aggregate outputs R/*/ *.json and
R/score.json stay with the private data too; the counts above are the published part.
