# Edison: do the kept tests flag ordinary human brigaders? (Kumar 2018 check) — predictions DRAFT 2

Status: DRAFT 2, Dec 6 2026, written before any of the data it predicts was read. Not frozen. Owner answers recorded
below; an independent review comes next (standing rule before every freeze), then this text is copied to
docs/edison-kumar-check-predictions.md with the script hashes and committed before the folders are built or run.
Draft 1 (fce4738, 45a7c66) is superseded: its group-level line is dropped (see "Changes from draft 1").

## Question
The three kept Edison tests (ST-13 v3 and v4c, ST-01 SEC and MIN2, ST-02 v2) were built to find bots and paid
operations, and so far have only been checked on planted operations and on 2026 weeks with no known brigade. Kumar
et al. 2018 gives real human mobilizations: people from a source subreddit who come to a target thread after a
cross-link. If the tests flag those people more often than comparable people who did not come, the tests confuse
ordinary human piling-on with coordination, and every flag would need that caveat.

## People (fixed before this draft; dev notes Dec 6 2026)
From the 600 sampled cross-links (300 hostile mobilizations H, 300 friendly C; Kumar's "burst" label):
- **mobilizers**: exclusive members of the source subreddit S (>= 1 comment in S in the 30 days before the link,
  none in T; Kumar et al. 2018 Section 2) who comment in the target thread from the link to +72 h.
- **controls**: per link, one S member (same rule) who did not comment in the target thread per mobilizer, drawn by a
  seeded hash order (the paper's own comparison group).
- People who are a mobilizer at one link and a control at another are left out of everything (46 people).
Unit: comments. Data: every comment by these people anywhere on Reddit, Dec 2013 - Apr 2017 (Arctic Shift archive,
fetched Dec 6 2026; ids, accounts, subreddits, times, thread and parent ids; no text). Nothing from it has been read.

## How the tests are run
1. `python -I scripts/small_tests/kumar_check_build.py OUT` builds four folders, one per arm and group:
   OUT/H_mob/kumar_H_mob, OUT/H_ctl/kumar_H_ctl, OUT/C_mob/kumar_C_mob, OUT/C_ctl/kumar_C_ctl. Each holds one comment
   zip per subreddit with every comment its people wrote in [link - 14 d, link + 14 d) for each link where they have
   that role (window: owner, Dec 6 2026; it includes the mobilization itself, which is the point). A comment that
   falls in two of a person's windows is written once. It also writes OUT/counts.json (people and comments per
   folder). Before the 46 dual-role people are removed, the mobilizer and control lists of an arm are the same size
   (one control per mobilizer per link).
2. The frozen Edison scripts run unchanged on each folder F, exactly the Edison 1 commands with one folder:
   `same_second_pairs.py R/F/v3.json F`; `same_window_calib.py compute R/F/v4c 10 F` then `sweep R/F/v4c`;
   `st01_rhythm.py R/F/st01.json F`; `st01_min_session.py R/F/min2.json F`; `st02_coreply_v2.py R/F/st02.json F`.
   v4c and ST-02 v2 choose their own cut from shuffled copies of that folder, by their frozen rule. Only real-data
   outputs are read; the planted runs inside the scripts are ignored (they are not calibrated to this data).
3. Why separate folders: the frozen scripts report how many real accounts they flag, never which. Running mobilizers
   and controls as separate populations gives each group its own count without changing any script.

## What is compared (per test, per arm)
| test | flagged (numerator) | out of (denominator) |
|---|---|---|
| ST-13 v3 | `v3_real_only.accounts_flagged` in v3.json | `people_with_comments` in counts.json |
| ST-13 v4c | `at_chosen.real.flagged` in v4c/sweep.json | `people_with_comments` in counts.json |
| ST-01 SEC | `real.SEC` in st01.json | `accounts_eligible` in st01.json |
| ST-01 MIN2 | `real_min2` in min2.json | `accounts_eligible` in min2.json |
| ST-02 v2 | `at_chosen.real.flagged` in st02.json | `people_with_comments` in counts.json |

Rate = flagged / out of, for the mobilizer folder (m) and the control folder (c) of the same arm.

## Expectations, said before the run
- Mobilizers write one comment in the target thread (median) and arrive hours apart (median 4.5 h), so the
  mobilization alone cannot make the repeated same-second (ST-13) or same-parent (ST-02) co-actions these tests need.
  Flags should come from the rest of a person's activity, which the controls share (same source communities).
- ST-01 looks at one account's own timing; joining a mobilization says nothing about it.
- 2014-17 Reddit had bots too, so a few flags in both groups are expected and are not errors.

## Predictions (owner, Dec 6 2026: margin fine; all five tests)
For each test in (ST-13 v3, ST-13 v4c, ST-01 SEC, ST-01 MIN2, ST-02 v2) and each arm (H, C):
- **K1-K10.** HIT if both: (a) rate(m) - rate(c) < 0.01 (one percentage point), and (b) a one-sided Fisher exact
  test of "mobilizers flagged more often than controls" (2x2 table: flagged / not flagged, by folder) gives
  p >= 0.01. MISS otherwise. If both folders flag nobody, it is a HIT.
  Numbering: K1 v3 H, K2 v3 C, K3 v4c H, K4 v4c C, K5 SEC H, K6 SEC C, K7 MIN2 H, K8 MIN2 C, K9 ST-02 H,
  K10 ST-02 C.
- **K11 (precondition).** v4c and ST-02 v2 find a cut (`chosen_cut` not null) in all four folders. Where they do
  not, the lines that need that cut are "not scorable", with the reason.

A MISS is reported as a finding about the test (it confuses human piling-on with coordination), with the counts.

## Scoring rules and limits
- A run that crashes makes its lines "not scorable"; fixes follow the failed-run rule (only to make code run, as a
  dated addendum with the diff and new hashes, before any result is seen).
- Counts only are published. No account is named or described; the people list and histories stay private.
- 2014-17 is not 2026: this asks whether the tests mistake human brigaders for coordination in principle, not what
  brigades look like now.
- None of the five tests uses arrival timing in the target thread, the trait Kumar's label selected on.
- Not scored, reported beside: the same lines with the 30 d..4 d membership rule; flag counts of the planted runs.

## Owner answers (Dec 6 2026)
1. Window: 28 days around the link, including the mobilization. OK.
2. Margin: 1 percentage point and p < 0.01: fine.
3. Tests: all five.

## Changes from draft 1
- Draft 1's group line ("no flagged group holds 3+ mobilizers of the same link") is dropped: the frozen scripts never
  say which accounts they flag, so it cannot be scored without changing them. Separate folders replace the pooled
  run.
- Denominators, output fields and the exact HIT rule are now written out; the precondition became K11.
