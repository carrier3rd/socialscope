# Lamp (M1b): prediction to be frozen — DRAFT, not yet the frozen file

> **Status: DRAFT for the owner's OK, revised Dec 3 2026 after the independent review.** The freeze is the commit
> of this text as `docs/keyword-hunt-predictions.md`, unchanged except for the title's DRAFT note and this box
> (the test lock refuses a file that still says DRAFT in its first 15 lines). Nothing from the test window has
> been read.
>
> **Open before the freeze (owner):**
> 1. *Paths in the command line* are written as on the server from the notes; check them against
>    `run_m1_comments_t2.bat` before the freeze.
> 2. *Not yet built or checked:* the two next-month reply folders, the January 2027 first-seen index, and that
>    the October 2026 first-seen index is complete on the server (see "Test data").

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
  10,000 resamples of whole subreddits (seed 20260930). The p-value is the share of resamples in which the ratio
  is at or below 1; a resample with no outsider thread in either arm counts as "at or below 1".
- **Read from:** `tables["comment|hasan|s1"]["tier_a_only"]["comment_only_thread"]["arms"]["inv_A_accidental"]["levels"]["similar_sub"]["outsiders"]`
  by `scripts/kwstudy/score_m1b.py`.

## Outcomes (fixed now)

| Outcome | Rule |
|---|---|
| **Hit** | one-sided p < 0.05 that the ratio is above 1 |
| **Hit, smaller than 1.25** | a hit whose interval's upper end is also below 1.25: there is an effect, and it is smaller than the smallest ratio worth caring about (owner, Dec 3) |
| **Miss** | not a hit, and the upper end of the reported two-sided 95% interval is below **r0 = 1.25**, the smallest ratio worth caring about (owner, Dec 3) |
| **Undetermined** | none of the above |
| **Unscorable** | fewer than **150 matched unfindable threads or fewer than 300 matched findable threads** at the similar-sub level (both are required; design section 16); or the block is missing; or the results file is not from the registered run (below) |

**Low confidence** is added to any outcome when the same-subreddit version has 30 or more matched unfindable
threads, has a finite ratio, and its interval excludes the similar-sub estimate.

*Note on "miss":* section 16 of the design words the miss limit as a one-sided 95% upper limit. The script reports a
two-sided 95% interval, so the scorer uses its upper end (the 97.5th percentile). That makes a miss slightly
harder to reach. This file governs.

*An "unbounded" interval end.* When too many resamples have no finite ratio, the script writes an interval end as
"unbounded". The scorer reads that as infinity: an unbounded upper end is never below 1.25.

*No outsider thread at all in the unfindable arm.* Then there is no finite ratio, and none is reported. The result
states the bound: the unfindable rate is under about 3/n (n = matched unfindable threads), so the ratio is at least
the findable rate divided by 3/n. The outcome comes from Fisher's exact test on the matched counts, one-sided
(the chance that every outsider thread falls in the findable arm): **hit** below 0.05, otherwise
**undetermined**. This test ignores the matching groups; it is used in this case only. Low confidence is added if
the same-subreddit interval lies wholly below the stated bound.

## The prediction

**The ratio is above 1: outsiders are drawn to findable comments (search-driven arrivals).** Expected value about
**1.3**, with a plausible range of **0.9 to 1.8**.

Honest odds, from how much the development months disagree: hit about 40%, undetermined about 45%, miss about 15%.

## Test data

- **Window:** comments created from **2026-11-17 00:00 US Eastern** (05:00 UTC, epoch 1794891600, the moment the
  test lock starts) to the end of **2026-12-31** UTC (T1, T2a, T2b and T3 pooled), with their replies through 7
  days later.
- **Months read:** 2026-10 (look-back only: its trigger rows feed the mention counts, no item comes from it),
  2026-11, 2026-12. The sealed reserve window (2026-10-06 to 2026-10-19 ET) is never read, and a row from it stops
  the run.
- **Replies across a month's end.** A comment in a month's last 7 days has part of its 7 days in the next month.
  Those replies come from one extra pass over the next month's comment dump that keeps every direct reply to the
  month's last-week trigger posts and comments: a December pass for Nov 24-30 and a January 2027 pass for
  Dec 25-31. Each such reply is checked against the first-seen index of the month it is dated in, so the January
  2027 index is needed too. A comment whose 7 days run past the supplied replies, or into a month with no index,
  is dropped; it is never counted on part of its replies.
- **The window that starts Nov 17: a 27-day look-back (owner decision, Dec 3 2026, evening).** Each thread is
  placed in a similar-sub group by the 14-day design window of its first counted reply (of the comment itself when
  it has none), using the subreddit's activity and mention counts in the 28 days before that window. Windows and
  days are UTC. For the window that starts Nov 17, the 28th day back is Oct 20 UTC, and the seal runs to Oct 20
  04:00 UTC (midnight Eastern). A day that touches the seal is never read. So **for that one window the look-back
  is 27 days, 2026-10-21 to 2026-11-16 UTC, and both counts are multiplied by 28/27 before they are binned**. The
  windows that start Dec 1, Dec 15 and Dec 29 keep 28 days. October's first-seen index (activity) and filter
  output (mentions) must be on the server for Oct 21-31.
- **If a dump never appears** (the Reddit API changes from 2027-01-12 put Arctic Shift at risk):
  1. no January 2027 comment dump or no January first-seen index: items through **2026-12-24** only (their 7 days
     end inside December), with the fallback 1 command below;
  2. no December 2026 dump: items **2026-11-17 to 2026-11-23** only (their 7 days end inside November), with the
     fallback 2 command below. One week is likely to fall under the minimum of 150 and 300 (the two-week
     rehearsal check had 245 matched unfindable threads); it is then unscorable;
  3. no November 2026 dump: **unscorable** (the December windows need November for their look-back).

  Whichever applies is stated beside the result. The rule is fixed now, before any test data exists.

## The test lock: what it covers

`m1_sep.py` refuses every record dated 2026-11-17 00:00 US Eastern or later, in any filter-output stream it reads,
until this file is committed as `docs/keyword-hunt-predictions.md` with no DRAFT box and with no uncommitted
change to it or to `scripts/kwstudy`. That is all the lock covers: `m1_sep.py`'s own reads of the filter output.
It does not cover the steps that prepare the data: the filter pass, the next-month reply passes and the building
of the first-seen index all read the raw months. Those steps compute no outcome and compare no arms; they are not
a reading of results.

## Pinned code and inputs (checked at run start; any mismatch stops the run)

The two script hashes are sha256 over the file with Windows line ends (CRLF) read as LF, so every checkout gives
the same value (`.gitattributes` also forces LF for these files). The other four are sha256 of the file as it is.

| What | Flag | sha256 |
|---|---|---|
| `scripts/kwstudy/m1_sep.py` | `--expect-script-sha256` | `17cb065cca10bb115b649c40f79dde58c448c7dc7b748b5ded0d824e748720ed` |
| `scripts/kwstudy/score_m1b.py` | (printed by the scorer as `scorer_sha256`) | `ff96b381e3a7066b8a6c5c7c4ee5d971ba979b7bf198c1a905c26791f45f3435` |
| first-seen index module (`--index`) | (written to the results by `m1_sep.py`; checked by the scorer) | `862b892e8e90d626d9b9a791adddc0d24af3e5e94d69c4dd6cd3f077eaf61070` |
| private terms file | `--expect-terms-sha256` | `4c1fa2b8325dac1426a7f2602f80973bce9da4e1d5a5adc54d732b2448110a41` |
| term configuration (public patterns plus private terms) | `--expect-cfg-sha256` | `bd20e3bd0757e600397eac64a5b57bd757e4361c780792351278b7da8bda2c49` |
| utility-bot list | `--expect-bots-sha256` | `44e7e7bfca555d35595e19694fa4ac2726d9d6a3bb302a5d1eec5e9823997198` |
| topic-group table v2 | `--expect-topics-sha256` | `88c33956be752d75fe560267148e19bba5c871e57e08ee974b8c91389061dcbd` |

**The command** (one line; split here for reading), run from the repo root on the server into a new folder:

```
python scripts\kwstudy\m1_sep.py
  --months 2026-10,2026-11,2026-12
  --items-from 2026-11-17T00:00:00-05:00 --items-to 2027-01-01
  --out C:\Users\server-user\socialscope_data\kwstudy_results\pooled\m1_lamp_test
  --base-root C:\Users\server-user\socialscope_data\dumps\kwstudy
  --private-terms C:\Users\server-user\kwstudy\m1_private_terms.json
  --index C:\Users\server-user\kwstudy_tools\fs_index.py
  --utility-bots C:\Users\server-user\kwstudy\utility_bots.json
  --topic-groups C:\Users\server-user\kwstudy\topic_groups_v2.json
  --next-replies 2026-11+comments=C:\Users\server-user\socialscope_data\dumps\kwstudy\2026-11_decreplies
  --next-replies 2026-12+comments=C:\Users\server-user\socialscope_data\dumps\kwstudy\2026-12_janreplies
  --nboot 10000
  --expect-script-sha256 17cb065cca10bb115b649c40f79dde58c448c7dc7b748b5ded0d824e748720ed
  --expect-terms-sha256 4c1fa2b8325dac1426a7f2602f80973bce9da4e1d5a5adc54d732b2448110a41
  --expect-cfg-sha256 bd20e3bd0757e600397eac64a5b57bd757e4361c780792351278b7da8bda2c49
  --expect-bots-sha256 44e7e7bfca555d35595e19694fa4ac2726d9d6a3bb302a5d1eec5e9823997198
  --expect-topics-sha256 88c33956be752d75fe560267148e19bba5c871e57e08ee974b8c91389061dcbd
```

`--items-from` is the exact start, midnight US Eastern on Nov 17. `--items-to 2027-01-01` is 00:00 UTC on Jan 1.
**Fallback 1** (no January data) is the same command with `--items-to 2026-12-25` and without the
`--next-replies 2026-12+comments=...` line. **Fallback 2** (no December dump) is the same command with
`--months 2026-10,2026-11`, `--items-to 2026-11-24` and no `--next-replies` line.

Then `python -I scripts\kwstudy\score_m1b.py <out>\m1_results.json`. Before it reads the number, the scorer checks
that the results file comes from this run and answers "unscorable" with the reason if not: 10,000 resamples, seed
20260930, similar-sub matching as the primary, the first-seen index (not the coverage-biased fallback), the five
hashes above, and the months, item window and reply months of the command or of fallback 1 or 2.

The dumps are filtered with the current filter, which writes the thread-post stream the comment unit needs.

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

These runs used the code before the review fixes. The fixes change which items a run keeps near a month's end and
how a resample with no events is counted; the development numbers were not rerun.

## Limits, stated before the result

- **Chosen after looking.** The post unit showed nothing on development data; the comment unit was chosen after
  that. This test is the first time the comment unit meets unseen data.
- **The effect is uneven by month:** strong in September, absent in August. Only two development months are clean.
- **June and July cannot feed the comment unit:** they were filtered before the thread-post stream existed, so the
  code cannot confirm a thread's post does not name the target and drops nearly every thread (July: 6). Re-filtering
  would mean downloading the raw months again (about 80 GB each); it was not done.
- **A thread posted in an earlier month** is used only if that month's filter output holds its post; otherwise the
  comment is dropped, in both arms alike.
- **Search-driven is not the same as bots.** People who search the name and join in would produce the same
  pattern. Who is behind it is out of scope unless the result is overwhelming (owner, Dec 3).
- The topic table was labelled by two model labellers from subreddit names only (agreement 498/581).

Misses and undetermined results are reported the same way as hits. This file is never edited after the freeze;
results go in a dated section below.
