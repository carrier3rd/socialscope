# Forward test: how it will be scored now that the frozen scores are lost

Written Nov 28, 2026, 10:20 PM ET, before any Bot Bouncer listing dated Nov 3 or later was pulled, opened or looked
at for this test. Never edit; addenda go at the end with a date. `docs/forward-test-predictions.md` is unchanged.
Background: `docs/forward-test-recovery.md` (the frozen `scores_frozen.csv` and its model were left in a cloud
container and cannot be rebuilt; a same-recipe refit flags 42 and 92 accounts where the frozen file flagged 22
and 108).

## The owner's decision (Nov 28, 2026)

1. Predictions 2, 3 and 5 are reported as **unscorable as registered**. The per-account flags they need were in the
   lost file.
2. They are also scored on the rebuilt file as a **labelled deviation**. Every deviation result is second-best
   evidence: it tests a refit made on Nov 28, day 26 of the 28-day outcome window, not the model frozen on Nov 2.
   No deviation result counts as a hit or a miss of the registered prediction, and none goes into a scorecard total.
3. A fresh forward test is started (`docs/forward-test-2-predictions.md`).

## What is scored as registered

- **Prediction 1** (0.5-3% of the cohort, 10-60 accounts, banned by Nov 30). It needs no scores. Cohort: the 2,000
  names in `users_to_pull_fwd.txt` (sha256 `4e0d7512...65f1d7`).
- **Prediction 4** was scored on Nov 3 from the frozen file (22 flagged, 1.1%, held). It stands as recorded.

## Outcome, as it will be read

A cohort account counts as banned if r/BotBouncer has a listing for it created from Nov 3 00:00 ET up to, not
including, Dec 1 00:00 ET, and its latest listing in that window carries the flair "banned" in a Bot Bouncer posts
pull made after Nov 30 (`scripts/bb_inventory.py`, latest verdict per account). The flair is what Arctic Shift
returns on the pull date. An account that is listed in the window with any other flair (pending, organic, purged,
unflaired) is counted separately and reported, not counted as banned.

## The deviation scoring, fixed now

File: `scores_rebuilt_2026-11-28.csv`, sha256
`bcaa5bb6d69557ae15ac6e24e67d35cac51b08f60bfc3ecec5567709261775c5`. It is checked against that hash before use.
Two versions of each flag are reported, side by side, both labelled as deviations:

| name | flagged "at the 1% threshold" | flagged "above the 5% threshold" |
|---|---|---|
| **A. rebuilt thresholds** | `flag_1pct` = 1 (42 accounts; the refit's own 1% line, score above 0.339875) | `flag_5pct` = 1 (92 accounts; score above 0.117352) |
| **B. frozen counts** | the 22 highest scores | the 108 highest scores |

Version B keeps the number of flagged accounts the frozen file had. Accounts are ranked by `score`, highest first;
there is no tie at rank 22, 42, 92 or 108 (checked today on the scores alone). Version A is named first because it
is what part 1 of the recovery record fixed before the rescoring; neither is "the" result.

- **Prediction 2, deviation.** Ban rate of flagged accounts divided by ban rate of unflagged accounts, for A (42 vs
  1,958) and for B (22 vs 1,978). Reported with the four counts and 95% Wilson intervals on both rates. "Held on
  the rebuilt file" if the ratio is 10 or more. If no unflagged account is banned and at least one flagged account
  is, the ratio is unbounded and that counts as held. If no flagged account is banned, it is missed. If nobody in
  the cohort is banned, it is unscorable.
- **Prediction 3, deviation.** Of the banned accounts, the share above the 5% threshold, for A (92) and B (108).
  "Held on the rebuilt file" if the share is 35-65%. With fewer than 5 banned accounts the share is reported with
  its counts but called too few to judge.
- **Prediction 5, deviation.** The hand check reads the accounts flagged at the 1% threshold under A that are not
  banned (the 22 of version B are among the 42, so one read covers both). The reader judges each account "looks
  like a hijacked solicitation account" or not, without seeing its score or rank. Reported for A and for B: the
  count judged hijacked-solicitation over the count read, with a Wilson interval. "Held on the rebuilt file" if
  the share is at least one third. Usernames and notes from the read stay private.

Wording in the results file: each deviation line starts with "Deviation (rebuilt Nov 28, not the frozen scores):".
The registered verdict for 2, 3 and 5 stays "unscorable (frozen file lost)".

## Order of work on Dec 1

1. Commit nothing new to this file. Pull the Bot Bouncer posts for Nov 3-30 after Nov 30 has ended (Eastern).
2. Score prediction 1, then the deviations above, in a new `docs/forward-test-results.md`, misses included.
3. Only after that file is committed, the second forward test's listing exclusion and scoring may run (its
   exclusion reads the same Nov 3-30 listings).
