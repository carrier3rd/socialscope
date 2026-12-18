# Draft addenda for older predictions files (Dec 6 2026 repo audit): APPLIED Dec 17 2026

Applied Dec 17 2026 (owner yes Dec 6, repeated Dec 17) as dated addenda at the end of 20 predictions files; commit ids updated for the Dec 15 history rewrite; the [owner] blanks filled from what is on record (brigade-alarm v1: cloud project files per scripts/brigade_alarm/README.md; repull: not recorded); section D replaced by current status (v8 not run, brigade-alarm-v2 scored, forward-test-2 running).

The Dec 6 2026 audit found that some predictions files do not say where their results are, and that for three
studies git cannot show the predictions were committed before the data was read. Nothing below has been added to
any registered file. Each block is the text proposed for the END of the named file, as a dated addendum (existing
text is never edited). The owner decides which to apply; the places marked **[owner]** need a fact only the
owner has.

## A. Git cannot show the order (predictions and results committed together)

**docs/brigade-alarm-predictions.md**
> **Addendum, Dec 6 2026 (repo audit).** This file says it was written on Nov 5 2026. Its first commit in this
> repository is 003d07e, Nov 9 2026, one second before `brigade-alarm-results.md`. Git therefore does not show that
> the predictions came before the results. Before Nov 9 the file was kept **[owner: where, e.g. the cloud session's
> files / Google Drive, and whether a dated copy still exists]**. Readers should treat the order as stated by the
> authors, not as proven by the commit history.

**docs/repull-predictions.md**
> **Addendum, Dec 6 2026 (repo audit).** This file and `repull-results.md` were first committed three seconds
> apart, so git does not show that the predictions came before the results. Before that commit the file was kept
> **[owner: where]**. The order is as stated by the authors, not proven by the commit history.

**docs/context-flip-calibration-predictions.md**
> **Addendum, Dec 6 2026 (repo audit).** This file and its results file entered the repository in the same commit
> (6b6bfe8), so git does not show that the predictions came before the results. The order is as stated in the
> files, not proven by the commit history.

## B. Results are inside the predictions file (no separate results file)

One addendum each, same wording, for: **commentator-valence-predictions.md, crossover-pooled-predictions.md,
insub-training-predictions.md, opinion-pooled-predictions.md, talking-points-v2-predictions.md,
moth-predictions.md**
> **Addendum, Dec 6 2026 (repo audit).** The results of this study are recorded in this file, below the
> predictions, and there is no separate results file. This predates (or, for moth, departs from) the rule that
> results go in their own `*-results.md`. The predictions section above was not changed when the results were
> added (checked commit by commit on Dec 6 2026).

**docs/sarcasm-prompt-predictions.md**
> **Addendum, Dec 6 2026 (repo audit).** Commit 5a88e2c changed this file's Status line in place and added the
> results below the predictions; there is no separate results file. The prediction text itself was not changed.
> Under the current rule the Status line would have been left alone and the results put in their own file.

**docs/context-subs-predictions.md**
> **Addendum, Dec 6 2026 (repo audit).** Commit 632b74b removed a Results section from this file and moved it to
> `context-subs-results.md`. The predictions were not changed. Recorded here because the file was edited rather
> than appended to.

## C. Results are in another document

**docs/aged-drift-predictions.md, aged-drift-checkpoint-predictions.md, round4-predictions.md,
training-set-predictions.md**
> **Addendum, Dec 6 2026 (repo audit).** The results of this study are written up in
> `docs/bot-calibration-study.md`; there is no separate results file.

**docs/label-audit-predictions.md**
> **Addendum, Dec 6 2026 (repo audit).** The results are in `docs/label-audit.md`; there is no separate results
> file.

**docs/september-baseline-predictions.md**
> **Addendum, Dec 6 2026 (repo audit).** The results are in `docs/opinion-bundles.md`; there is no separate
> results file.

## D. No result recorded yet

**docs/v8-predictions.md**
> **Addendum, Dec 6 2026 (repo audit).** This file says results go in `v8-results.md`. That file does not exist:
> **[owner: was v8 run? If not: "v8 was not run; it was superseded by ..." If it was: where the numbers are.]**

**docs/brigade-alarm-v2-predictions.md**
> **Addendum, Dec 6 2026 (repo audit).** Status: not scored yet. The test week (Nov 3-9 2026) stays locked until it
> is scored; the Nov 30 addendum (`brigade-alarm-v2-addendum-2026-11-30.md`) says how. No result exists as of this
> date.

**docs/forward-test-2-predictions.md**
> **Addendum, Dec 6 2026 (repo audit).** Status: running. December 2026 listings stay unread until Jan 1 2027;
> results will go in `forward-test-2-results.md`.

## Not needing an addendum
bluesky-politics, brigade-alarm (v1, beyond A above), context-flip-calibration (beyond A), context-subs (beyond B),
forward-test, hasan-israel-control-conspiracy, lookup, nov10-botcheck, repull (beyond A),
ukraine-palestine-asymmetry: each has its own results file.
