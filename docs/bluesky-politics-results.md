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
| 6a | Model (b) recall at 1% on the Reddit test set 37-55%, 60-89% of the full model's | | to be scored (Reddit only) |
| 6b | Dropping the score inputs loses more recall at 1% than dropping the subreddit inputs (spec's version) | | to be scored (Reddit only) |
| 6b, counter | Dropping the subreddit inputs loses at least 8 points, and at least twice the score loss ("Where I disagree") | | to be scored (Reddit only) |
| 7 | 10 to 150 in-thread Tier A accounts with a history | | pending (window) |
| 8 | At least 80% of takedown / unresolving accounts have no history outside our recording | | pending (window) |
| 9 | AUC (a) 0.50-0.65, (b) 0.58-0.75, (b) above (a) | | pending (window) |
| 10 | Over 50% of Skywatch label volume outside the behavioral whitelist | | pending (window) |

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

## Data used

- Reddit (6a, 6b): the re-pull feature set `features_repull.pkl` (Nov 6 2026) and the frozen v7.1 model
  `model_repull.pkl` (Nov 9 2026, scikit-learn 1.9.1, sha256 deef01ce...b57a4), the files behind
  `docs/repull-results.md`. Hashed ids only.
