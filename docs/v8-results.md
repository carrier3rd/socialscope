# v8 bot model: results (closed Dec 17 2026 as NOT RUN)

Predictions: `v8-predictions.md` (Nov 20 2026, with its addendum of the same day). That file is not edited.

**Outcome: not run. None of the 7 predictions is scored. v7.1 stays the live model on the Lookup page.**

## What happened

- Nov 20 2026: the design and predictions were committed before any data, then the young-control selection script
  (`scripts/v8_young_controls.py`) and the addendum on the pull end date.
- After that, nothing: no young-control sample was drawn or pulled, no v8 model was built, and no v8 score exists.
  No v8 result was seen, so nothing here was shaped by one.
- On Dec 17 2026 the inputs v8 needs (the repull data's frozen train/test split and features, and the Nov 10-16 bot
  check shortlist that the selection script excludes) were not found on the machines in use. Building v8 now would
  mean recovering them, pulling 1,000 account histories from Arctic Shift before its public API closes to
  unregistered apps on Jan 12 2027, and rebuilding the features.
- The owner decided (Dec 17 2026) to close v8 as not run rather than build it, to keep the January share plan on
  track.

## What still stands

The two problems in `v8-predictions.md` ("Why") were seen in data already read and are not tested here: v7.1
wrongly flags young, light accounts more often, and misses aged (likely hijacked or bought) bots more often. The
Lookup page words every result as a lead for review, not proof. A future model would need a new predictions file;
these predictions are not reused.
