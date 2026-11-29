# Second forward test: design and predictions

Written Nov 28, 2026, 10:40 PM ET. At this point the cohort has been drawn (names only) and nothing else: no
history has been pulled, no account of the cohort has been scored, and no Bot Bouncer listing dated Nov 3 or later
has been pulled, opened or looked at. Never edit; addenda go at the end with a date. Results go in
`forward-test-2-results.md`.

Why a second test: the first test's frozen scores were lost (`forward-test-recovery.md`,
`forward-test-deviation-2026-11-28.md`). This one stores every file on the server and on Google Drive before its
hash is committed, and hashes accounts with the project salt.

## Design (frozen)

- **Model:** the frozen v7.1 full model, the one the public Lookup tab and the Nov 10 bot check use
  (`socialscope/lookup_core.py` with `site/public/lookup/model.json`, sha256
  `ed30f5b1a21a67b74ef0c96a1e20267e0b90117a50f3fbb385882a9ec449335d`; exported from `model_repull.pkl`, sha256
  `deef01ce6b8a7de23aa896711b19396292a573705f051e2c3077c7bf208b57a4`, scikit-learn 1.9.1, with identical outputs
  on all 3,264 study accounts, `lookup-results.md`). No refit.
  - Why not the in-sub model of the first test: the original is lost, and the Nov 28 refit is a second draw of a
    recipe with a known artifact (histories capped newest-first and cut at the listing date, thresholds read off the
    test controls; `repull-explained.md`). v7.1 is the model that fixed those, it has been frozen since Nov 9, its
    file exists in three places, and it needs no library to run (plain Python trees), so it cannot drift.
- **Lines (from the model file, set on training data):** strict 0.4828 (1% target), 2% line 0.2525, 5% line
  0.0632. "Flagged" means at or above the line. **Gate** = at or above the strict line and a solicitation sign
  (`solicit_handle` or `solicit_broad`), as on the lookup page.
- **Cohort source:** accounts with a post or comment in the 18 panel subs during Nov 17-23, 2026 (Eastern days),
  from the weekly pull made Nov 26 (36 files, all passed their CRC check). This is the latest full week on hand;
  the Nov 24-30 week is not pulled until Dec 3, after the cutoff. 78,717 accounts.
- **Left out at the draw:** "[deleted]" and AutoModerator; the 859 active accounts that were in the first forward
  test; the 1,298 in the model's study lists (insub, train, augpanel, septest, round4); the 206 with a Bot Bouncer
  listing of any kind created before Nov 3 (the four listing pulls that end before Nov 3). 76,467 candidates.
- **Draw:** candidates sorted, 2,100 drawn with seed 20261128 (`scripts/fwd2/draw_cohort.py`); the list keeps the
  draw order. sha256 of the list: `b0e3eb8ba4950ed876709d53714dffdf9c488b6ba3368c5d90453e076465413e`.
- **Histories:** every drawn account, newest first, up to 1,000 posts and 1,000 comments, **ending before Nov 28,
  2026 00:00 ET** for everyone (the data cutoff, already past when the pull starts), plus the oldest item time.
  Pulled from Arctic Shift starting tonight (`scripts/fwd2/pull_histories.py`).
- **Listing exclusion, done on Dec 1 and not before:** a drawn account with a Bot Bouncer listing of any kind
  created before Dec 1, 2026 00:00 ET is left out. Listings of Nov 3-30 are the first test's outcomes, so this step
  runs only after the first test is scored and its results file is committed (`scripts/fwd2/exclude_listed.py`
  refuses to run without that file).
- **Cohort:** the first 2,000 accounts in draw order that are not left out, have a finished history pull and have
  at least one item before the data cutoff. If fewer than 2,000 qualify, the cohort is everyone who does.
- **Score:** each cohort account once, on its items before the data cutoff, anchored at its last item
  (`scripts/fwd2/score_fwd2.py`). The scores file (hashed accounts, project salt) is written on Dec 1, copied to
  the server's data folder and to Google Drive, checked there, and only then is its sha256 committed, the same day.
- **Outcome:** the account's latest Bot Bouncer listing created from Dec 1, 2026 00:00 ET up to, not including,
  Jan 1, 2027 00:00 ET carries the flair "banned", in a Bot Bouncer posts pull made after Dec 31. Listings with
  another flair are counted and reported separately. **Scheduled check: Jan 1, 2027.**
- **Our own reports:** a cohort account that the owner submits to Bot Bouncer from this project's review queue
  during the window is reported separately and does not count as a ban, because that ban would not be independent
  of our own flags.
- **Secondary, longer window:** the same outcome from Dec 1, 2026 through Feb 28, 2027, checked Mar 1, 2027 and
  reported separately.
- **Privacy:** usernames stay in the private data folder. This repo gets aggregates and hashed ids only.

## What to expect from this test, said before it runs

Few accounts will be banned. In the Nov 10-16 week, 8 of 61,055 active accounts were first listed and banned in
that same week (`nov10-botcheck-results.md`), and 206 of this week's 78,717 active accounts had any listing in the
four months before Nov 3. Both put the monthly rate for a random active account near 0.05%, which is about one
account in 2,000. The first test's prediction 1 (0.5-3%) was written without those numbers. So predictions 3 and
4 below will probably be unscorable, and the parts of this test that can say something are the flag rates
(prediction 2), the blind read (prediction 5) and the longer window (prediction 6).

## Predictions

| # | Prediction | Confidence |
|---|---|---|
| 1 | 0 to 6 cohort accounts (0-0.3%) are banned between Dec 1 and Dec 31. Best guess: 1. | medium |
| 2a | The strict line flags 1-4% of the cohort (Nov 10 random controls: 2.7%; re-pull test controls: 1.7%). | medium |
| 2b | The 5% line flags 4-10% of the cohort (Nov 10 controls: 6.7%; re-pull test controls: 7.5%). | medium |
| 2c | The gate flags at most 1.5% of the cohort (Nov 10 controls: 1.0%). | medium |
| 3 | If 3 or more accounts are banned: accounts at or above the 5% line are banned at 5 times or more the rate of accounts below it. With fewer than 3 banned: unscorable. | low |
| 4 | If 3 or more accounts are banned: 20-60% of them were at or above the 5% line (known bots active Nov 10-16: 39%). With fewer than 3 banned: unscorable. | low |
| 5 | Blind read: the gate accounts not banned by Dec 31, mixed with the same number of cohort accounts below the 5% line (drawn with seed 20261128), read without scores. The gate accounts are judged bot-like at least 3 times as often as the others, and at least a third of them are judged bot-like. | medium-low |
| 6 | Secondary window: 1 to 12 cohort accounts (0.05-0.6%) are banned between Dec 1, 2026 and Feb 28, 2027. | medium-low |

## Scoring

Each prediction is a hit, a miss or unscorable on these numbers, with 95% Wilson intervals for rates and the counts
shown, misses included. Predictions 2a-2c are scored on Dec 1 when the scores are frozen (they need no outcome).
Predictions 1, 3, 4 and 5 are scored on or after Jan 1, 2027; prediction 6 on or after Mar 1, 2027. For prediction
3, if no account below the 5% line is banned and at least one above it is, the ratio is unbounded and counts as a
hit. For prediction 5, if the gate flags fewer than 5 unbanned accounts, the read is still done and reported but
called too few to judge.

## Addendum, Nov 28, 2026, 10:25 PM ET (before the history pull started; nothing above is changed)

- The header's time is wrong: this file was committed at 10:22 PM ET (`ed9bd19`), not written at 10:40 PM.
- "Its file exists in three places" means: `model.json` is in git, and `model_repull.pkl` is on Google Drive and
  on the old laptop.
- The two base rates quoted work out to 0.05-0.07% a month, not "near 0.05%". The predictions are unchanged.
- Prediction 5, the comparison sample: the cohort accounts below the 5% line are sorted by hashed id and the
  sample is taken with Python's `random.Random(20261128).sample`.
