# Lamp (M1b): prediction to be frozen — DRAFT, not yet the frozen file

> **Status: draft for the owner's OK and an independent review.** The freeze is the commit of this text, unchanged
> except for this box, as `docs/keyword-hunt-predictions.md`. That commit also opens the test lock in
> `scripts/kwstudy/m1_sep.py` (no record dated 2026-11-17 or later is read before it). Nothing from the test window
> has been read.

## The question

Do comments that name Hasan Piker in a spelling Reddit's search finds draw more **outsiders** (accounts with no
earlier activity in that subreddit) into their threads than comments that name him in an accidental spelling the
search cannot find? If something hunts for the name through search, the findable comments should attract more
outsiders. Regulars of the subreddit see both kinds of comment the same way, so they are the comparison.

## What is scored (one number, scored once)

- **Unit:** a comment naming the target with a tier A form (an unambiguous name form), in a thread whose post does
  not name him; one counted comment per thread, the earliest (design section 8.2, "M1b redefined on comments",
  owner decisions Dec 3 2026).
- **Arms:** findable (`vis_A_comment_only`) against accidental unfindable spellings, misspellings and glued forms
  with no deliberate dodge spellings (`inv_A_accidental`). Target: the name the S1 search string finds (Hasan).
  S1 exclusions applied.
- **Outcome per thread:** at least one outsider reply within 7 days (168 hours).
- **Statistic:** the Mantel-Haenszel risk ratio, findable over unfindable, with threads matched across **similar
  subs** (mention-rate bin x activity band x topic group, x thread depth x age x size). Interval and p-value from
  10,000 resamples of whole subreddits (seed 20260930).
- **Read from:** `tables["comment|hasan|s1"]["tier_a_only"]["comment_only_thread"]["arms"]["inv_A_accidental"]["levels"]["similar_sub"]["outsiders"]`
  by `scripts/kwstudy/score_m1b.py`.

## Outcomes (fixed now)

| Outcome | Rule |
|---|---|
| **Hit** | one-sided p < 0.05 that the ratio is above 1 (share of resamples at or below 1) |
| **Miss** | the upper end of the reported 95% interval is below **r0 = 1.25**, the smallest ratio worth caring about (owner, Dec 3) |
| **Undetermined** | neither |
| **Unscorable** | fewer than 30 matched unfindable threads, or the block is missing |

**Low confidence** is added to any outcome when the same-subreddit version has 30 or more matched unfindable
threads and its interval excludes the similar-sub estimate.

*Note on "miss":* section 16 of the design words the miss limit as a one-sided 95% upper limit. The script reports a
two-sided 95% interval, so the scorer uses its upper end (the 97.5th percentile). That makes a miss slightly
harder to reach. This file governs.

## The prediction

**The ratio is above 1: outsiders are drawn to findable comments (search-driven arrivals).** Expected value about
**1.3**, with a plausible range of **0.9 to 1.8**.

Honest odds, from how much the development months disagree: hit about 40%, undetermined about 45%, miss about 15%.

## Test data

- **Window:** comments created **2026-11-17 to 2026-12-31** (T1, T2a, T2b and T3 pooled), with their replies
  through 7 days later.
- **Months read:** 2026-10 (look-back only), 2026-11, 2026-12, and January 2027 replies for the last week of
  December items. The 28-day look-back from 2026-11-17 starts on 2026-10-20, just clear of the sealed reserve
  window (2026-10-06 to 2026-10-19 ET), which is never read.
- **If a dump never appears** (the Reddit API changes from 2027-01-12 put Arctic Shift at risk), in this order:
  1. no January 2027 replies: items through **2026-12-24** only;
  2. no December 2026 dump: items **2026-11-17 to 2026-11-23** (whose follow windows close by 2026-11-30);
  3. no November 2026 dump: **unscorable**.

  Whichever applies is stated beside the result. The rule is fixed now, before any test data exists.

## Pinned code and inputs (checked at run start; any mismatch stops the run)

| What | sha256 |
|---|---|
| `scripts/kwstudy/m1_sep.py` | `84abae0f94d3f8d99d5426ec251956a1db05c0d29940157c77c0cd3c42d86cb5` |
| `scripts/kwstudy/score_m1b.py` | `0b1cf64509bb66e8b647455198bfabff6455b56b66272338d8d1bff32d7dce8a` |
| private terms file | `4c1fa2b8325dac1426a7f2602f80973bce9da4e1d5a5adc54d732b2448110a41` |
| filter config | `bd20e3bd0757e600397eac64a5b57bd757e4361c780792351278b7da8bda2c49` |
| utility-bot list | `44e7e7bfca555d35595e19694fa4ac2726d9d6a3bb302a5d1eec5e9823997198` |
| topic-group table v2 | `88c33956be752d75fe560267148e19bba5c871e57e08ee974b8c91389061dcbd` |
| `scripts/kwstudy/waves/name_groups.py` (v3) | `c1a25e1a6a81421ca019f5d083ca3510721515acaead7b8f594a94e206e4eb22` |

Run as the development runs were (`run_m1_comments_t2.bat` settings, `--nboot 10000`), into a new folder. The
dumps are filtered with the current filter, which writes the thread-post stream the comment unit needs.

## Basis (development data, already seen)

| Data | Ratio (95%) | Matched unfindable threads | As a verdict |
|---|---|---|---|
| Jun-Oct pooled, topic table v2 | 1.48 (1.11-2.09) | 668 | hit |
| Rehearsal build, 2026-06-30 to 09-07 | 1.32 (0.91-2.09) | 384 | undetermined |
| **Rehearsal check, 2026-09-08 to 09-21** | **1.58 (1.00-3.05)**, p 0.026 | 245 | hit |
| August alone | 0.92 (0.54-1.96) | 153 | undetermined |
| September alone | 1.74 (1.12-3.23) | 280 | hit |
| July alone | — | 6 | unscorable (see limits) |

Regulars, Jun-Oct pooled: 1.09; outsiders over regulars: 1.35 (1.01-1.91). Raw shares before matching are about
equal (8.3% against 8.7%). No small set of accounts accounts for the outsiders.

## Limits, stated before the result

- **Chosen after looking.** The post unit showed nothing on development data; the comment unit was chosen after
  that. This test is the first time the comment unit meets unseen data.
- **The effect is uneven by month:** strong in September, absent in August. Only two development months are clean.
- **June and July cannot feed the comment unit:** they were filtered before the thread-post stream existed, so the
  code cannot confirm a thread's post does not name the target and drops nearly every thread (July: 6). Re-filtering
  would mean downloading the raw months again (about 80 GB each); it was not done.
- **Search-driven is not the same as bots.** People who search the name and join in would produce the same
  pattern. Who is behind it is out of scope unless the result is overwhelming (owner, Dec 3).
- The topic table was labelled by two model labellers from subreddit names only (agreement 498/581).

Misses and undetermined results are reported the same way as hits. This file is never edited after the freeze;
results go in a dated section below.
