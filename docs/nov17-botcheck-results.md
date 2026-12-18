# Bot check of the Nov 17-23 week: results

Scores `docs/nov17-botcheck-predictions.md` (committed as `b4679e3` before this week's shortlist was built or any history pulled). Written by `scripts/weekly_botcheck/score_week.py`; last run 2026-12-18 03:51. Aggregates only; usernames stay private.

**Score: 11 of 12 scored predictions hit** (1 partial).

## How it ran

- Week: 2026-11-17_to_2026-11-23 (Eastern days). 78,717 distinct authors.
- Known bots: Bot Bouncer "banned" listings created before 2026-11-17; 113 of them active this week.
- Groups scored: shortlist 300, random controls 300, known bots 113. Not scored (no finished history or no items): 0.
- Scoring ran twice and the two runs matched.

## Results

| Group | n | Strict line (1%) | Strict + solicitation (gate) | 2% line | 5% line |
|---|---|---|---|---|---|
| Known bots (listed before 2026-11-17) | 113 | 30 (26.5%, 19.3%-35.4%) | 26 (23.0%, 16.2%-31.6%) | 39 (34.5%, 26.4%-43.7%) | 50 (44.2%, 35.4%-53.4%) |
| Random controls | 300 | 5 (1.7%, 0.7%-3.8%) | 4 (1.3%, 0.5%-3.4%) | 7 (2.3%, 1.1%-4.7%) | 19 (6.3%, 4.1%-9.7%) |
| Shortlist | 300 | 21 (7.0%, 4.6%-10.5%) | 3 (1.0%, 0.3%-2.9%) | 41 (13.7%, 10.2%-18.0%) | 110 (36.7%, 31.4%-42.3%) |
| Later bots (first listed in the week) | 13 | 4 (30.8%) | 1 (7.7%) | n/a | 6 (46.2%) |

Intervals are 95% Wilson.
Known bots by account age: 87 a year or older (26 at the strict line), 26 younger (4 at the strict line); median age 6.65 years (flagged at the strict line: 7.76, not flagged: 5.85).
Later bots: 13 active in the week; 0 were in the shortlist and 1 in the controls.

## Predictions

| # | Prediction | Result |
|---|---|---|
| 1 | 75-150 known bots (listed before Nov 17) were active in the 18 subs that week | **Hit** (113) |
| 2 | 3-20 later bots (first listed Nov 17-23) were active that week | **Hit** (13) |
| 3 | v7.1 flags 12-32% of the known bots at the strict line | **Hit** (26.5% (30/113, 19.3%-35.4%)) |
| 4 | v7.1 flags 1.0-4.5% of the random controls at the strict line | **Hit** (1.7% (5/300, 0.7%-3.8%)) |
| 5 | The gate flags at most 2.0% of controls and 10-30% of known bots | **Hit** (controls: 1.3% (4/300, 0.5%-3.4%); known bots: 23.0% (26/113, 16.2%-31.6%)) |
| 6 | The shortlist is flagged at the strict line 3-10% of the time, and 1.0 to 3.5 times as often as controls | **Partial** (shortlist: 7.0% (21/300, 4.6%-10.5%); times the control rate: 4.2) |
| 7 | 0-4 shortlisted, unlisted accounts pass the gate | **Hit** (3) |
| 8 | 60-90% of the known bots are a year old or more, and their median age is 4 years or more | **Hit** (a year or older: 77.0% (87/113, 68.4%-83.8%); median age, years: 6.65) |
| 9 | v7.1 flags 10-35% of the known bots that are a year old or more at the strict line | **Hit** (29.9% (26/87, 21.3%-40.2%)) |
| 10 | The known bots flagged at the strict line are older (median age) than the known bots not flagged | **Hit** (1 = older: 1) |
| 11 | v7.1 flags 10-50% of the later bots at the strict line (fewer than 5 scored: unscorable) | **Hit** (30.8% (4/13, 12.7%-57.6%)) |
| 12 | At most 1 later bot is in the shortlist | **Hit** (0) |

## Review queue

3 shortlisted account(s) passed the gate with no Bot Bouncer listing that could be read. 0 of them are in the second forward test's draw and are held back until that test's window closes. The rest are in a private review file for the owner. Nothing was submitted or published; they are leads only.

## Notes added by hand (Dec 18 2026)

- **Prediction 6 is the only miss part.** The shortlist's strict-line rate (7.0%) is inside 3-10%, but it was 4.2
  times the control rate, above the registered 1.0-3.5. Controls flagged at 1.7% (5/300); with counts this small the
  ratio moves a lot with one or two control accounts (at 4/300 it would be 5.25, at 7/300 it would be 3.0).
- **Run:** stage 1 and 2 ran on the server Dec 17 22:13 to Dec 18 03:28 (713 of 713 histories); scoring ran Dec 18
  03:3x to 03:51. Later bots: 13 active in the week, 12 histories pulled at scoring time and 1 already scored as a
  control.
- **Code:** as stated in the addendum, the history pulls used `socialscope/arctic.py` with the Dec 6 page-edge fix
  (64e7066); the Nov 10 check's histories were pulled before it.
- **Week pull completeness:** this check read the original Nov 26 pull only. The autumn gap-fill later found
  items missing from it: posts, 1 added to an original 13,166 across 18 files; comments, 625 added to an original
  75,773 in the 12 files whose gap-fill finished (the other 6 comment files have tail gaps that were written off and
  not measured). The shortlist and the "authors in the week" count could change slightly with those items; the
  scored groups' histories were pulled per account and do not depend on the week pull.
