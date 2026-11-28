# Forward test: the frozen scores file was lost. Recovery record (Nov 28, 2026)

This file is new. `docs/forward-test-predictions.md` is unchanged and stays the record of the predictions and of
the frozen file's hash.

## Part 1. Written Nov 28, 2026, 1:00 PM ET, before the forward cohort was rescored

### What was lost and why
- `scores_frozen.csv` (sha256 `7e21ced8...68aa85`, 2,000 hashed accounts, 22 flagged at the 1% threshold and 108 at
  the 5% threshold) and `model_frozen.pkl` (sha256 prefix `a1978ad38af51414`).
- Both were written inside a cloud session's temporary container on Nov 2-3 and never copied out. The container is
  gone. A search by hash on the PC, the server laptop, the old laptop and Google Drive found neither file.
- The model's training inputs made in that container are gone too: the five cohort files (`groups.csv` for insub,
  train, augpanel, sep_test, round4), the Bot Bouncer inventory (`bbinv/private_all.csv`, `bbnov/private_nov.csv`)
  and `seen_all.pkl`. The freeze step that wrote `model_frozen.pkl` was never committed as code.

### What still exists (checked today)
Every file below was copied from the old laptop twice (its RAM is faulty); the two copies are identical, match the
laptop's own sha256, and match the md5 that Google Drive holds for the same file.

| input | sha256 |
|---|---|
| fwd_posts.zip (forward cohort histories, pulled Nov 2) | `d97d0c00ac24d2e2414a0bf97ab2dd77d628afaf138461d6806cefd9013463b1` |
| fwd_comments.zip | `9dfb715c896cef4285a4f35c509ffe408e5ac015617feec1bbef19d085b547ce` |
| fwd_oldest.json | `c93f2658a8cc9ed60f802c2e94e0fd00df4ce06ce53a98b1a6cb808d950683a6` |
| users_to_pull_fwd.txt (2,000 names) | `4e0d75129fa8c3d5c5d41cb463221c2556941f84349f8032027c145e1065f1d7` |
| insub_posts.zip / insub_comments.zip | `a7e983f74dbb622fafeec8972567f826490a63f701eb44da91a4506e62db1405` / `6e4305599e91d34a7dbdb0df5bc0b4f2e60a1d7229d4c72412df350bef9a0e86` |
| train_posts.zip / train_comments.zip | `4b58473887af1ec152169d6012dc58a8a5876c6121f6ffe567ff295d2c32acbb` / `12e99d5b05da696e45fd43c8ec9a331a677db049d6a5a009fc36a4254cf040f5` |
| augpanel_posts.zip / augpanel_comments.zip | `09227a7f98d3bdc42cccd9ee7bfb44a89139a3cd8b34124e56c108a1d9f8906b` / `f36205b84a4071230043eeb3b1068ec05cb489b85737bfd969467342d8249ffc` |
| septest_posts.zip / septest_comments.zip | `3af6f92cd9ba9686c6dcfd1d0124796ed5000eaed3f9cb9f8b50cbfbb4c89ae5` / `87e57954dddf43eca7094c921ed2f94ad83d130b8ba0e628971c96e0f98617d0` |
| round4_posts.zip / round4_comments.zip | `1f99d32ffc6dd09d8c1dc2d8f2e64b56a1b9cbd65852428725c2c1b87e963c54` / `5191301c91a076da4b1940b01c5efe3668b175a0cb8e40af5b330755f1ec48d0` |
| insub / train / augpanel / septest / round4 `_oldest.json` | `d31332e4...`, `333815eb...`, `fdd6f48f...`, `173ad476...`, `e88e0a2d...` |
| Bot Bouncer posts, Jul 1 - Aug 31 | `dd6011b46aa9dae4fe9c0e54e2deef1a5cad2272cf47f46dccd4fecf0aa7644e` |
| Bot Bouncer posts, Sep 1 - Oct 19 | `2d2323df4c5d1468647410e98231ed4cb11c79f613f13ebed7b866ec0453b67b` |
| Bot Bouncer posts, Oct 20 - 27 (pulled Nov 5) | `ad62457eef2c15c8611672f14ba3791035d67420fce4fc4ed6fade01ca5716a2` |
| Bot Bouncer posts, Oct 28 - Nov 2 (pulled Nov 2) | `e65567363d024cd666799411e9b61ee3106e4289acf7382e7e1ee82b8edc2868` |

Code: the `socialscope` package and `scripts/insub_run` exported from commit `829fa6a` (the package did not change
between the training run and the freeze). Scripts used today: `archive/scripts/fwd_recovery/`, copies of the
archived originals with only the container paths replaced, plus a cohort rebuild (`build.py`) that follows
`scripts/repull_run/groups.py`.

### Outcome rule kept
No Bot Bouncer listing dated Nov 3 or later was opened, pulled or looked at. The rebuild scripts name the four
listing files above and refuse any file ending on or after Nov 3; the forward cohort's user list is never joined
to a listing file. The predictions are not scored here.

### The model cannot be rebuilt byte for byte
The model was refit today with the original recipe (same features, same settings, `random_state=0`). Compared with
the numbers recorded on Nov 2 in `docs/insub-training-predictions.md`:

| | recorded Nov 2 | refit Nov 28 |
|---|---|---|
| test positives / pending / train positives (with history) | 186 / 259 / 114 | 186 / 259 / 114 |
| aged share of test positives | 62% (55-69) | 62% (55-69), 115/186 |
| solicit_handle: aged positives / all positives | 54% (45-63) / 37% | 54% (45-63) / 37%, 62/115 and 69/186 |
| solicit_broad: aged positives / all positives | 75% (66-82) / 50% | 75% (66-82) / 50%, 86/115 and 93/186 |
| primary tier, positives | 33% (26-40) | 33% (26-40), 61/186 |
| primary OR handle, positives | 66% | 66%, 123/186 |
| **test controls / train controls** | **483 / 2,216** | **478 / 2,221** |
| solicit_handle / solicit_broad / primary on test controls | 2.1% (10/483) / 6.0% / 4.6% | 1.9% (9/478) / 5.0% (24/478) / 4.6% (22/478) |
| gradient boosting AUC | 0.965 | 0.961 |
| recall at 1% false alarms | 67% (60-74) | 74% (67-80), 138/186 |
| logistic regression recall at 1% | 53% | 55% |
| without volume features, recall at 1% | 57% | 60% |
| size-matched controls, recall at 1% | 62% (52-71) | 68% (58-77) |
| pending flagged at the 1% threshold | 19% | 24% |

- **The bot side is reproduced exactly.** Every count and percentage for positives and pending matches. So the
  histories, the listing dates, the cut and the feature code are the same as on Nov 2.
- **The control side is not.** The same 1,000 random in-sub accounts are found (none listed, all active in the 18
  subs on Oct 20-26), but the hash-parity split puts 478 in the test half and 522 in the train half. The record
  says 483 and 517 (517 + 1,700 panel controls - 1 without history = the recorded 2,216). The split depends only on
  the account name and the project salt. The same names with the project's salt cannot give a different split, so
  the cloud container most likely had its own salt file (the salt file is not in git, and the package creates a
  random one where none exists). That salt is gone with the container. Lowercased names and 28 trivial salts were
  tried; none gives 483.
- **Consequences.** If the container's split was unrelated to ours, about half of the 478 test controls and
  about 260 of the 2,221 training controls differ from the Nov 2 run. The refit is a second draw of the same recipe, not the same model: its file hash is
  `7594722b203e13ff99156533fb43a24699041c5f5b5d825a5c7dddabf3fc91f6` (two fits today gave identical bytes), not
  `a1978ad38af51414...`. Its thresholds (0.339875 at 1%, 0.117352 at 5%) are read off a different 478 controls.
  Library versions today: Python 3.12.10, scikit-learn 1.9.1, numpy 2.5.5, scipy 1.18.1 on Windows. The cloud
  container's versions were never recorded, so even with identical cohorts the file bytes could have differed.
- **The scores file cannot match its hash either,** whatever model is used: its account column was hashed with
  the lost salt. For the same reason the original file, if a copy ever turns up, could not be joined to account
  names directly; its rows would have to be matched through `n_items` and the rule columns.

### What will be run next, fixed before running it
1. One rescoring of the forward cohort: `archive/scripts/fwd_recovery/score_fwd.py` on the four forward inputs
   above, cutoff 1793682000 (Nov 3 00:00 ET), with the refit model `7594722b...` and its own two thresholds.
   No second model, no threshold tuning, no changes after seeing the counts.
2. Report the file's sha256 and the flagged counts next to the recorded 22 (1%) and 108 (5%).
3. Do not score the predictions and do not open outcomes.

Part 2 below is added after that run.
