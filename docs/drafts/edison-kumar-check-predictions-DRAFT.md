# Edison: do the kept tests flag ordinary human brigaders? (Kumar 2018 check) — predictions DRAFT

Status: DRAFT, written Dec 6 2026 before any of the data it predicts was read. Not frozen. Needs the owner's OK and an
independent review (standing rule before every freeze); then it is copied to docs/edison-kumar-check-predictions.md
with the script hashes and committed before the run.

## Question
The three kept Edison tests (ST-13 v3 and v4c, ST-01 SEC and MIN2, ST-02 v2) were built to find bots and paid
operations, and so far have only been checked on planted operations and on 2026 weeks with no known brigade. Kumar
et al. 2018 gives real human mobilizations: people from a source subreddit who come to a target thread after a
cross-link. If the tests flag those people more often than comparable people who did not come, the tests confuse
ordinary human piling-on with coordination, and a flag would need that caveat everywhere it is used.

## People (fixed; built before this draft, dev notes Dec 6 2026)
From the 600 sampled cross-links (300 hostile mobilizations H, 300 friendly C; Kumar's "burst" label):
- **mobilizers**: exclusive members of the source subreddit S (>= 1 comment in S in the 30 days before the link,
  none in T) who comment in the target thread from the link to +72 h. H 3,475, C 2,834 (person-link pairs).
- **controls**: per link, one S member (same rule) who did not comment in the target thread per mobilizer, drawn by a
  seeded hash order. The paper's own comparison group.
- The 46 people who are a mobilizer at one link and a control at another are left out of every comparison.
Unit: comments. Data: every comment by these people anywhere on Reddit, Dec 2013 - Apr 2017 (Arctic Shift archive,
fetched Dec 6 2026; no text). Nothing from it has been read.

## How the tests are run (unchanged frozen scripts)
For each arm (H, C), one folder of per-subreddit comment zips is built from every person's comments in the 28 days
around their link ([link - 14 d, link + 14 d), the length of Edison 1's scoring month). A person in several links
contributes each window; a comment in two windows is loaded once (the loaders skip repeated ids). The frozen scripts
run unchanged on that one folder, exactly as in Edison 1 (same commands, same constants, same cut rules: v4c and
ST-02 v2 choose their cut from shuffled copies of this data). Only the real-data outputs are read; planted runs are
ignored here.
Then, per test and arm: the share of mobilizers flagged and the share of controls flagged (eligible people only, as
each test defines eligibility; ST-01 needs >= 30 comments in the window).

## Expectations, said before the run
- Mobilizers write one comment in the target thread (median) and arrive hours apart (median 4.5 h), so their
  mobilization alone cannot produce the repeated same-second (ST-13) or same-parent (ST-02) co-actions the tests
  need. Any flags should come from the rest of a person's activity, which controls share (same source community).
- ST-01 looks at one account's timing; joining a mobilization says nothing about it.
- 2014-17 Reddit had bots too, so a few flags in both groups are expected and are not errors.

## Predictions
For each of ST-13 v3, ST-13 v4c, ST-01 SEC, ST-01 MIN2, ST-02 v2, and each arm (H, C), ten lines:
- **K1-K10.** The mobilizers' flag rate is not higher than the controls' by a margin a one-sided Fisher exact test
  finds at p < 0.01, AND the absolute difference is under 1 percentage point.
- **K11.** No flagged group (ST-13 v3, v4c; ST-02 v2) contains 3 or more mobilizers of the same link.
- **K12.** (precondition) v4c and ST-02 v2 each find a cut on both arms' shuffled copies. If not, their lines are
  "not scorable".
A miss on K1-K11 is reported as a finding about the test (it confuses human piling-on with coordination), with the
counts, not as a bug.

## Scoring and limits
- Counts only are published; no account is named or described. The people list and histories stay private.
- 2014-17 is not 2026. The check asks whether the tests mistake human brigaders for coordination in principle; it
  says nothing about what brigades look like now.
- Arrival timing is not used by any of the five tests, so the selection (Kumar's burst label) is not re-found.
- Sensitivity: the same lines with the 30 d..4 d membership rule are reported beside, not scored.

## Open questions for the owner before freezing
1. Window: 28 days around the link (proposed) or only the 14 days before it (no mobilization in the data at all)?
2. Margin: 1 percentage point and p < 0.01 (proposed) — enough, or tighter?
3. Score all five test versions (proposed), or only some?
