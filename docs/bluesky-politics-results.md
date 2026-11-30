# Bluesky politics module: results

Predictions: `docs/bluesky-politics-predictions.md` (written and approved Nov 19 2026, unchanged; window addendum Nov 26).
One row per numbered prediction, scored hit / miss / partial / not testable exactly as its Scoring section says.
Misses stay in. Everything that reads the test window (Nov 27 to Dec 17 2026 UTC) waits until labels can be taken as
they stand 7 days after it ends: the scorers refuse to run before Dec 25 2026.

Unlabeled is not human: Bluesky moderation labels have precision about 0.84 and recall about 0.22 (Singh et al.), so
every recall and AUC against labeled accounts is partly a measure of missing labels.

## Scorecard

| # | Prediction | Result | Verdict |
|---|---|---|---|
| 1 | Labeled share higher in progressive threads; shares and ratio in range | | pending (window) |
| 1, thread size | Same direction in threads with 20 to 500 replies (addendum under "Where I disagree") | | pending (window) |
| 2a | 3 to 25 block-surge alarms in weeks 2-3 | | pending (window) |
| 2b | At least 70% of alarms within 6 h after a top-10% post | | pending (window) |
| 2c | Labeled share of blockers in alarm hours no more than 1 point higher | | pending (window) |
| 3a | At least one like-farm group of 50+ | | pending (window) |
| 3b | Largest group under 2,000 | | pending (window) |
| 4a | Frozen model's recall at the 5% line lower by 10+ points for reply-only labeled accounts | | pending (window) |
| 4b | A reply-latency feature ranks first among features the Reddit model does not use | | pending (window) |
| 5 | Dormant hijacks: 10 to 99 accounts, under 1% of in-thread repliers | | pending (window) |
| 6a | Model (b) recall at 1% on the Reddit test set 37-55%, 60-89% of the full model's | Model (b) 35% (66 of 189; 95% CI 28-44%) against the full model's 62% (118 of 189; 52-72%): 56% of it (44-72%) | **Partial.** It keeps more than half the full model's recall, but both numbers fall just under their ranges (35 < 37, 56 < 60). |
| 6b | Dropping the score inputs loses more recall at 1% than dropping the subreddit inputs (spec's version) | Score group: -2.1 points (60% left; CI of the loss -3 to +6). Subreddit group: -27.5 points (35% left; CI 16 to 39). Score loss larger in 0 of 2,000 resamples | **Miss.** |
| 6b, counter | Dropping the subreddit inputs loses at least 8 points, and at least twice the score loss ("Where I disagree") | 27.5 points, 13 times the score group's 2.1 | **Hit.** Both parts hold. |
| 7 | 10 to 150 in-thread Tier A accounts with a history | | pending (window) |
| 8 | At least 80% of takedown / unresolving accounts have no history outside our recording | | pending (window) |
| 9 | AUC (a) 0.50-0.65, (b) 0.58-0.75, (b) above (a) | | pending (window) |
| 10 | Over 50% of Skywatch label volume outside the behavioral whitelist | | pending (window) |

Tally so far (Nov 28 2026): 6a partial, 6b miss, the 6b counter-prediction hit. Everything else waits for the window.

## Interpretations fixed before computing (Nov 28 2026)

Written and committed before 6a or 6b was computed and before any window data was read. The full text, with every
constant, is the docstring of `bluesky/evaluate/score_transfer.py` (4a, 4b, 6a, 6b, 9) and of
`bluesky/evaluate/score_labels.py` (10); `bluesky/evaluate/score_window.py` holds the earlier ones (1, 2, 3, 5, 7).

- **Model (b)'s columns** ("columns that exist on both platforms"): the 39 v7.1 inputs minus the 13 that the frozen
  feature code cannot compute from a Bluesky post without a subreddit or a per-item score (`bluesky/features/shared.py`
  MASKED, found by perturbation on Nov 19). 26 columns remain: items, comments, longest_gap_days, interval_cv,
  share_gaps_under_60s, self_repeat, ai_style_share, threads_revisited, top_level_share, words_median, words_cv,
  quoted_share, ai_vocab_share, md_share, sentence_cv, state_media_links, hist_age, true_age, log_items,
  pw_earlier_items, pw_link_share_change, pw_longest_silence_before_window, pw_median_length_ratio,
  pw_posting_rate_ratio, pw_short_comment_share, pw_window_items. Training is the re-pull procedure
  (`scripts/repull_run/score.py`) unchanged, seed 0, restricted to these columns.
- **"The full model's recall"** in 6a and 6b: the v7.1 full model refit with the same procedure and checked against
  the frozen `model_repull.pkl` (published: 62% at the 1% CV line). Every model gets its own 1% CV threshold from its
  own training-control out-of-fold scores.
- **6a** has a range in whole percents: hit if round(recall_b) is 37-55% and round(recall_b / recall_full) is 60-89%;
  partial if model (b) keeps more than half the full model's recall but the range fails; miss otherwise.
- **6b's groups.** Score group = the inputs that need per-item scores: `pw_score_median_change` and `bot_score`
  (whose low_engagement rule reads comment scores). Subreddit group = the 12 subreddit-dependent inputs of
  `shared.MASKED_BY_SUBREDDIT`. `bot_score` needs both, so it is in both groups, as "any other input that needs
  per-item scores" reads. "Dropping" = refitting without the group; loss = full recall minus that recall at the 1%
  line, unrounded. The spec's version is a direction only (hit if the score loss is larger). The counter-prediction
  has two parts (subreddit loss at least 8 points; at least twice the score loss): hit both, partial one, miss none.
  Reported alongside, not used for any verdict: the score group as `pw_score_median_change` alone.
- **Bluesky (4a, 4b, 9)**: positives are in-thread labeled (Tier A plus B) accounts with a history, cut at their first
  label; controls are active unlabeled in-thread repliers with a history and matched anchors. 4a and 9 are scored on
  labeled accounts as written; the "fewer than 30 Tier A with a history" rule suppresses only their Tier A-only
  breakdowns. 4b's Bluesky model and its permutation-importance ranking are defined in the docstring.
- **10**: counted from the Skywatch replay's per-value monthly counts (no subjects stored) through the cutoff month
  (2026-12); negations excluded; whitelist = the eight values plus the prefix committed at the window start.

## Interpretations fixed before computing (Nov 30 2026)

Written and committed before the window ended (it runs to Dec 17) and before any window row was read. These are the
mechanical choices the one-command scorer has to make. The code is `bluesky/evaluate/score_all.py`, with
`snapshot.py` and `score_takedowns.py`; it was tested on planted data and run once on the days before the window
(`--dev`), never on the window. The definitions fixed on Nov 27 and Nov 28 are unchanged.

- **One command.** `python bluesky/evaluate/score_all.py --final` scores every pending line and writes the scorecard.
  It refuses before Dec 25 2026 00:00 UTC, and until both label replays (Bluesky moderation, Skywatch) have been run
  after that time. Without `--final`, any range that reaches Nov 27 or later is refused.
- **The data as it stood at the cutoff.** Labels are read "as they stand 7 days after the window ends": Dec 25 2026
  00:00 UTC. The scorer builds a dated copy of the tables from what was recorded before that instant: Jetstream hours
  before it, history pulls fetched before it, PLC operations before it. A label counts when the newest event for that
  labeler, account and value before the cutoff is not a removal and has not expired. A removal or a new label made
  after the cutoff changes nothing, whatever day the scorer is run. "Has a history" (7, 4a, 4b, 9) means a history
  pull fetched before the cutoff.
- **Verdicts.** Where a prediction has two registered parts, it is a hit when both hold, partial when one holds, a
  miss when neither does (the predictions file's Scoring rule; 6b's counter-prediction and 9 were done the same way).
  Bounds are compared unrounded, as the Nov 27 scorer already did; only 6a was fixed with whole-percent rounding.
  - **1**: direction (progressive share higher) and range (both shares and the ratio in range). Not testable if a
    side has no in-thread repliers. With no labeled government/right replier there is no ratio, so the range fails.
  - **1, thread size**: direction only, as registered ("I expect the direction to hold there too"). Equal shares are a
    miss. Not testable if a side has no repliers in threads of 20 to 500 replies.
  - **2a**: 3 to 25 alarms, inclusive. **2b**: at least 70% of alarms; with no alarms there is no share: not testable.
    **2c**: alarm-hour share minus other-hour share under 0.01; not testable with no alarms or no blockers in the
    other hours.
  - **3a**: at least one group. **3b**: largest group under 2,000; true when none is found, as registered.
  - **5**: two parts, 10 to 99 accounts and under 1% of in-thread repliers.
  - **7**: the range, 10 to 150 inclusive. Whether the count is under 30 is reported next to it.
  - **8**: at least 80%, not testable when no account can be counted. Which accounts count is still open, see below.
  - **4a, 4b, 9, 10**: as fixed on Nov 28. A missing group or too few accounts is "not testable".
- **block_surge periods**: week 1 (Nov 27 to Dec 3) is the baseline and alarms are counted in weeks 2 and 3, as
  registered. The code splits a range at its first third, which is the same thing for the 21-day window.
- **4b, a column with no values**: if a feature has no value for any account in a training fold, that fold's model is
  fitted without it and its importance in that fold is 0. Before this fix the fit stopped with an error (scikit-learn
  1.9.1). With no such column the numbers are identical.
- **like_farm grouping** uses Python's string hashes, which change from run to run. The scorer runs with
  `PYTHONHASHSEED=0` so the same data always gives the same groups. The detector is not changed.
- **10 on development days** (not a result): only whole months that ended before the window start are counted.

Still open on Nov 30, waiting for the owner. Each is to be recorded here, dated, before the window ends:
prediction 8's reading of "no retrievable history" (the code computes two readings; the scorecard uses "tried after
the takedown" until ruled otherwise); whether a delete recorded after the cutoff still removes a record (the code
honors every delete, as spec section 3 says); and tie and minimum-count rules for 2b, 4a, 4b and 8.

## 6a and 6b in detail (scored Nov 28 2026)

Reddit re-pull only, as the predictions file allows at any time: no Bluesky data is read. Test side 189 positives and
478 controls; train side 114 positives and 2,222 controls. Each model is the re-pull procedure (seed 0) refit on its
own columns, with its own 1% line from its training controls' out-of-fold scores. Intervals: 2,000 bootstrap
resamples over accounts (seed 0), stratified, threshold recomputed in each, all models on the same resamples.

| model | inputs | AUC | recall at the 1% line (95% CI) | test FPR |
|---|---|---|---|---|
| full v7.1 (refit) | 39 | 0.931 | 62.4% (51.9-72.0%) | 1.7% |
| (b) shared columns | 26 | 0.817 | 34.9% (28.0-44.4%) | 1.9% |
| without the score group | 37 | 0.930 | 60.3% (52.4-70.4%) | 1.5% |
| without the subreddit group | 27 | 0.827 | 34.9% (25.9-43.9%) | 1.9% |
| without pw_score_median_change only (not scored) | 38 | 0.931 | 63.0% (52.9-72.5%) | 1.5% |

- **The refit reproduces the frozen model exactly**: the same 39 columns, scores identical to `model_repull.pkl` on
  every account (largest difference 0.0), the same three thresholds, and the published 62% (118 of 189).
- **6a.** Model (b) keeps 56% of the full model's recall at the 1% line (bootstrap 44-72%). The prediction's ranges
  (37-55%; 60-89% of the full model) both miss by 2 to 4 points, while "keeps most" holds: partial. Its AUC falls from
  0.931 to 0.817.
- **6b.** Almost all of what model (b) loses is the subreddit group: model (b) and "without the subreddit group"
  differ only by `pw_score_median_change` and land on the same recall (35%). The score group costs 2 points, inside
  noise (its interval runs from a 3-point gain to a 6-point loss); `pw_score_median_change` alone costs nothing. The
  spec's version ("karma-like features cost the most") misses; the counter-prediction written next to it hits.
- What this means for the Bluesky test (prediction 9): the Reddit model's strength at the strict line rests mostly on
  subreddit inputs that have no Bluesky meaning; on its own platform the shared-columns model already gives up nearly
  half the recall.

Model (b) as saved for the Bluesky run: `repull/out/model_shared_b.pkl`, sha256
`3bc5ce26f4347676a902fd643dbcbb7975ec9affe48fc5fd67229c1f26eb5c28` (scikit-learn 1.9.1, seed 0). Outputs:
`repull/out/transfer_reddit.json` (counts, rates and intervals only).

## Data used

- Reddit (6a, 6b): the re-pull feature set `features_repull.pkl` (Nov 6 2026) and the frozen v7.1 model
  `model_repull.pkl` (Nov 9 2026, scikit-learn 1.9.1, sha256 deef01ce...b57a4), the files behind
  `docs/repull-results.md`. Hashed ids only.
