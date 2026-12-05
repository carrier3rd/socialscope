# Forward test: results

Written Dec 01, 2026, 19:01 (server clock, Eastern) from `scripts/fwd1/score_fwd1.py`, scored as fixed in `docs/forward-test-deviation-2026-11-28.md`. Predictions: `docs/forward-test-predictions.md`.

## Outcome data

- Bot Bouncer posts pulled after Nov 30: 136209 records read, 131101 created Nov 3 00:00 ET - Dec 1 00:00 ET, 0 dated Dec 1 or later (not read: the second test's outcome), 5108 before Nov 3 (skipped).
- input `r_BotBouncer_posts_2026-11-02_to_2026-11-30.zip` sha256 `2d5a7cce55ebe1a54ec05c7c3d86c219a672f3910ed1be9b90bc186341fd1f1a`
- input `users_to_pull_fwd.txt` sha256 `4e0d75129fa8c3d5c5d41cb463221c2556941f84349f8032027c145e1065f1d7`
- input `scores_rebuilt_2026-11-28.csv` sha256 `bcaa5bb6d69557ae15ac6e24e67d35cac51b08f60bfc3ecec5567709261775c5`
- input `fwd_posts.zip` sha256 `d97d0c00ac24d2e2414a0bf97ab2dd77d628afaf138461d6806cefd9013463b1`
- input `fwd_comments.zip` sha256 `9dfb715c896cef4285a4f35c509ffe408e5ac015617feec1bbef19d085b547ce`
- Cohort: 2000 accounts. Listed in the window: 3; latest flair banned: 1; other flairs (not counted as banned): pending 2.

## Predictions

1. **miss** (registered). Banned by Nov 30: 1/2000 = 0.1% (95% CI 0.0%-0.3%); predicted 10-60 (0.5-3%).
2. Registered: **unscorable (frozen file lost)**.
   - Deviation (rebuilt Nov 28, not the frozen scores): version A (rebuilt thresholds, 42 flagged): missed. Flagged 0/42 = 0.0% (95% CI 0.0%-8.4%); unflagged 1/1958 = 0.1% (95% CI 0.0%-0.3%); ratio 0.0.
   - Deviation (rebuilt Nov 28, not the frozen scores): version B (frozen counts, top 22): missed. Flagged 0/22 = 0.0% (95% CI 0.0%-14.9%); unflagged 1/1978 = 0.1% (95% CI 0.0%-0.3%); ratio 0.0.
3. Registered: **unscorable (frozen file lost)**.
   - Deviation (rebuilt Nov 28, not the frozen scores): version A (92 above the 5% threshold): too few to judge (1 banned, fewer than 5). Banned accounts above the 5% threshold: 0/1 = 0.0% (95% CI 0.0%-79.3%).
   - Deviation (rebuilt Nov 28, not the frozen scores): version B (top 108): too few to judge (1 banned, fewer than 5). Banned accounts above the 5% threshold: 0/1 = 0.0% (95% CI 0.0%-79.3%).
4. **held**, as recorded Nov 3 from the frozen file (22 flagged, 1.1%). For reference only, the rebuilt file flags 42 (2.1%).
5. Registered: **unscorable (frozen file lost)**.
   - Deviation (rebuilt Nov 28, not the frozen scores): pending the blind hand check of the 42 accounts flagged under A that are not banned (22 of them are in version B's 22). Held on the rebuilt file if at least a third are judged hijacked solicitation accounts. Added here as a dated addendum after the read.

Every deviation line is second-best evidence (a refit made on day 26 of the window) and counts in no scorecard total.

## Ruling on the order of the prediction-2 rules

`docs/forward-test-deviation-2026-11-28.md` gives "no flagged account banned = missed" and "nobody in the cohort
banned = unscorable" with no order. Ruled Dec 1 2026, about 6:00 PM ET, before the outcome listings were pulled:
"unscorable" comes first (the scorer's existing order). It does not apply here: one cohort account was banned, so
the deviation versions of prediction 2 are scored "missed".

## Addendum, Dec 4 2026: prediction 5 hand check (deviation)

Read by the owner on Dec 4 2026, about 8:00-8:45 PM ET, from a sheet showing the 42 accounts flagged under A and
not banned, sorted by name, each with its own posts and comments up to Nov 3 2026, with no score, rank or version.
The key to version B membership was not seen before the read was finished; it was matched afterwards. One account
was left blank on the sheet; the owner gave it as "no" a few minutes later, after the key had been matched (it is not
in version B, and one more "no" cannot raise the share). Usernames and notes stay private.

5. Registered: **unscorable (frozen file lost)**.
   - Deviation (rebuilt Nov 28, not the frozen scores): version A (42 flagged, not banned): **missed**. Judged
     hijacked solicitation accounts 1/42 = 2.4% (95% Wilson CI 0.4%-12.3%); predicted at least one third. Without the
     late mark it is 1/41 (0.4%-12.6%); with that account as "yes" it would be 2/42; missed either way.
   - Deviation (rebuilt Nov 28, not the frozen scores): version B (the top 22, all read): **missed**. 1/22 = 4.5%
     (95% Wilson CI 0.8%-21.8%).

What it means: the flagged accounts Bot Bouncer had not banned mostly read as ordinary people to a human reader,
not as hijacked accounts Bot Bouncer had yet to reach. The prediction's explanation ("Bot Bouncer's coverage lags,
not that the model is wrong") is not supported on this test. Like every deviation line, this counts in no
scorecard total.
