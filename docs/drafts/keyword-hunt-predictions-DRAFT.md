# Lamp (M1b): prediction to be frozen — DRAFT, not yet the frozen file

> **Status: DRAFT, not frozen. Revised Dec 3-4 2026 after the second independent review, and on Dec 4 2026 so
> that the cut is the same in both arms (owner decision; see "Changed Dec 4 2026" below).** The freeze is the
> commit of this text as `docs/keyword-hunt-predictions.md`, unchanged except for the title's DRAFT note and this
> box (the test lock refuses a file that still says DRAFT in its first 15 lines). Nothing from the test window has
> been read.
>
> **The freeze waits for:**
> 1. *Step zero part 4 (comment search).* The owner is doing it by hand. Until it is recorded, the claim that a
>    name search finds a comment rests on post search only.
> 2. *The owner's decision on the odds line and the two expected values.* They were written before the cut was
>    applied to both arms and need a fresh look: see the note to the owner under "The prediction".
> 3. A third independent review. (The development run of this code was done on Dec 4 2026: see "Basis". It
>    leaves 4,338 matched findable threads pooled; every practice window is undetermined.)
>
> **Changed in review 2** (details in each section): a hit now needs outsiders *relative to regulars* as well; the
> no-data dates and the rule for which run is the verdict are fixed; threads are not matched on size (the text
> said they were); the index module is pinned by hash and two data-preparation scripts are named by hash; an
> empty next-month reply folder or a day without data makes the run unscorable; the unit and the limits are worded
> exactly; server paths are out of this file.
>
> **Changed Dec 4 2026** (owner: "go ahead with the b3 fix", meaning apply the same cut to both arms): the cut
> that the unfindable arm always had now applies to the findable arm in the same way ("What is scored"). Until
> then the outsider ratio was above 1 even with no effect at all. The requirement that outsiders also beat
> regulars stays, as a second guard. The two script hashes below changed with it.
>
> **Not yet built or checked:** the two next-month reply folders and the January 2027 first-seen index. (Checked
> Dec 3-4 2026: the October 2026 first-seen index on the server lists posts and comments as complete.)

## The question

Do comments that name Hasan Piker in a spelling Reddit's search finds draw more **outsiders** (accounts with no
activity in that subreddit in the 28 days before) into their threads than comments that name him in an accidental
spelling the search cannot find? If something hunts for the name through search, the findable comments should
attract more outsiders, and it should not attract more **regulars** in the same way. Regulars are the comparison:
the result is a hit only if the outsider ratio is above 1 *and* above the same ratio computed for regulars.

## What is scored (scored once)

- **Unit:** a comment naming the target with a tier A form (an unambiguous name form), in a thread whose post does
  not carry the findable name; one counted comment per thread and arm, the earliest (design section 8.2, "M1b
  redefined on comments", owner decisions Dec 3 2026).
- **Arms:** findable (`vis_A_comment_only`) against accidental unfindable spellings, misspellings and glued forms
  with no deliberate dodge spellings (`inv_A_accidental`). Target: the name the S1 search string finds (Hasan).
  S1 exclusions applied. An unfindable comment is left out if it, or its thread's post, carries the findable form
  of another listed name. A comment whose only form of the name is an untested one (a plural, a camelCase join)
  is in neither arm. One thread can be in both arms, with a different counted comment in each.
- **The cut, the same in both arms (changed Dec 4 2026, owner decision).** Once a comment in a thread carries
  the findable name, the thread can be found by a name search. Two rules follow. They apply to the findable arm
  exactly as to the unfindable arm:
  1. *A comment is not counted if another comment in its thread already carried the findable name before it.* So
     the counted findable comment is the first comment in its thread to carry the findable name, and the counted
     unfindable comment comes before any comment that carries it.
  2. *Replies to a counted comment stop counting once another comment in the thread carries the findable name:*
     a reply dated after such a comment is left out. The counted comment never triggers this itself (in the
     findable arm it carries the name). A reply that writes the name is still counted; the replies after it are
     not.

  Until Dec 4 2026 only the unfindable arm had these two rules. "Limits" says what that did and what is left.
- **Outcome per thread:** at least one outsider reply within 7 days (168 hours). Only **direct replies to the
  counted comment** count, not replies elsewhere in the thread.
  - *Outsider* = the replying account has no post or comment in that subreddit in the 28 days before the reply,
    to the second, by the first-seen index. A *regular* is a replying account that has one.
  - A reply whose outsider flag is unknown (the index has no answer) is left out of both counts; the number of
    such replies is reported.
  - Dropped before counting: replies by deleted accounts, AutoModerator, the listed utility bots, replies marked
    as a moderator's, replies whose text was removed or deleted, and replies by the author of the counted comment.
- **Statistic:** the Mantel-Haenszel risk ratio, findable over unfindable, with threads matched across **similar
  subs**: mention-rate bin x activity band x topic group, x whether the comment is top-level or deeper x the
  thread's age when the comment was written.
  - **Threads are not matched on size.** The registered first-seen index holds no thread sizes (checked on the
    server, Dec 3-4 2026: the module has no `thread_size_at`), so every thread is in size group "na".
  - *Activity* is **account-days**: the number of distinct accounts with a post or comment in the subreddit on
    each day, summed over the look-back days. It is not a comment count. It sets the activity band and is the
    denominator of the mention rate.
  - A subreddit that is not in the frozen topic table goes to topic group "other".
  - A thread whose look-back is not fully known cannot be placed and is counted as unmatched.
- **Two ratios, each with a p-value.** (1) The outsider ratio. (2) The outsider ratio divided by the regulars'
  ratio (same threads, same matching, outcome "at least one regular reply"). Intervals and p-values come from
  10,000 resamples of whole subreddits (seed 20260930), the same resamples for both. Each p-value is the share of
  resamples in which the ratio is at or below 1. In (1), a resample with no outsider thread in either arm counts
  as "at or below 1". In (2), every resample in which the ratio of the two ratios is not a finite number counts
  as "at or below 1".
- **Read from:** `tables["comment|hasan|s1"]["tier_a_only"]["comment_only_thread"]["arms"]["inv_A_accidental"]["levels"]["similar_sub"]`,
  blocks `outsiders`, `regulars` and `outsider_rr_over_regular_rr`, by `scripts/kwstudy/score_m1b.py`.
- **One primary, one level.** Lamp is the only primary prediction of this study. The conditional primary P1-NE
  has not joined, so there is no Holm correction: each test is one-sided at 0.05. The hit needs both tests to
  pass; requiring both cannot raise the chance of a false hit.

## Outcomes (fixed now)

| Outcome | Rule |
|---|---|
| **Hit** | one-sided p < 0.05 that the outsider ratio is above 1, **and** one-sided p < 0.05 that outsiders-over-regulars is above 1 |
| **Hit, smaller than 1.25** | a hit, and the upper end of the outsider ratio's interval is below 1.25: there is an effect, and it is smaller than the smallest ratio worth caring about (owner, Dec 3) |
| **Miss** | not a hit, and the upper end of the outsider ratio's reported two-sided 95% interval is below **r0 = 1.25**, the smallest ratio worth caring about (owner, Dec 3) |
| **Undetermined** | none of the above |
| **Unscorable** | fewer than **150 matched unfindable threads or fewer than 300 matched findable threads** at the similar-sub level (both are required; design section 16); or a block or p-value is missing; or the results file is not from the registered run (below) |

**Low confidence** is added to any outcome when the same-subreddit version has 30 or more matched unfindable
threads, has a finite ratio, and its interval excludes the similar-sub estimate. A same-subreddit interval that is
unbounded at both ends says nothing and is not a reason.

*Note on "miss":* section 16 of the design words the miss limit as a one-sided 95% upper limit. The script reports a
two-sided 95% interval, so the scorer uses its upper end (the 97.5th percentile). That makes a miss slightly
harder to reach. This file governs.

*An "unbounded" interval end.* When too many resamples have no finite ratio, the script writes an interval end as
"unbounded". The scorer reads that as infinity: an unbounded upper end is never below 1.25.

*No outsider thread at all in the unfindable arm.* Then there is no finite ratio, and none is reported. The result
states the bound: the unfindable rate is under about 3/n (n = matched unfindable threads), so the ratio is at least
the findable rate divided by 3/n. The outcome comes from Fisher's exact test on the matched counts, one-sided
(the chance that every outsider thread falls in the findable arm): **hit** below 0.05, otherwise
**undetermined**. This test ignores the matching groups and does not compare outsiders with regulars; it is used
in this case only. Low confidence is added if the same-subreddit interval lies wholly below the stated bound, or
if the regulars' own ratio is above 1 with one-sided p < 0.05 (regulars favour the findable arm too).

## The prediction

**Outsiders are drawn to findable comments, and more than regulars are (search-driven arrivals).** Both ratios
are above 1. Expected values: outsider ratio about **1.3** (plausible range 0.9 to 1.8); outsiders-over-regulars
about **1.2** (plausible range 0.8 to 1.7).

Honest odds, from how much the development months disagree: hit about 30%, undetermined about 55%, miss about 15%.
(Revised Dec 3-4 2026 for the stricter hit rule; before it the line read 40%, 45%, 15%. The miss rule did not
change, so the ten points move from hit to undetermined.)

> **NOTE TO THE OWNER (Dec 4 2026). To be settled and removed before the freeze.**
> The three numbers above (outsider ratio about 1.3, outsiders-over-regulars about 1.2, odds 30 / 55 / 15) were
> set **before** the cut was applied to both arms. They are left exactly as they were. They need a fresh look,
> because the development numbers they rest on were made with the cut on the unfindable arm only, and that
> pushes the outsider ratio up. Proposed replacements, from arithmetic on the development figures and not from a
> new run (a development run under the new rule should replace this arithmetic):
> - **Outsider ratio: about 1.05 (plausible range 0.7 to 1.5).** The development 1.48 came with a cut that removed
>   36 of 91 outsider replies from the unfindable arm and none from the findable arm; taking a similar share from
>   the findable arm brings 1.48 down to roughly 0.9 to 1.1.
> - **Outsiders-over-regulars: about 1.1 (plausible range 0.75 to 1.6).** This ratio was already partly protected
>   (1.35 on development data), but if outsiders reply later than regulars the old cut raised it too; under the
>   new rule it should land between about 1.0 and 1.35.
> - **Odds: hit about 10%, undetermined about 65%, miss about 25%.** With the outsider ratio expected near 1, the
>   first test passes only if there is a real effect of about 1.3 or more; a miss (upper end below 1.25) becomes
>   more likely as the centre moves from 1.3 toward 1; fewer findable threads make the interval wider, which
>   keeps most of the weight on undetermined.
>
> **Development run under the new rule, Dec 4 2026 (see "Basis"):** pooled outsider ratio 1.08 (0.80-1.53),
> outsiders-over-regulars 1.10 (0.81-1.55), regulars 0.99; September 1.10, August 0.80; all undetermined. The
> findable arm keeps 4,338 matched threads pooled (1,510 in September), so rule 1 does not threaten the 300
> minimum. The proposals above fit these numbers; the owner sets the final ones.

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
  is dropped; it is never counted on part of its replies. A next-month folder that holds no reply row stops the
  run.
- **The window that starts Nov 17: a 27-day look-back (owner decision, Dec 3 2026, evening).** Each thread is
  placed in a similar-sub group by the 14-day design window of its first counted reply (of the comment itself when
  it has none), using the subreddit's activity and mention counts in the 28 days before that window. Windows and
  days are UTC. For the window that starts Nov 17, the 28th day back is Oct 20 UTC, and the seal runs to Oct 20
  04:00 UTC (midnight Eastern). A day that touches the seal is never read. So **for that one window the look-back
  is 27 days, 2026-10-21 to 2026-11-16 UTC, and both counts are multiplied by 28/27 before they are binned**. The
  windows that start Dec 1, Dec 15 and Dec 29 keep 28 days. October's first-seen index (activity) and filter
  output (mentions) must be on the server for Oct 21-31.
- **The outsider flag always uses the full 28 days.** It is measured to the second, not in whole days. The
  earliest possible reply is at 2026-11-17 05:00 UTC, and its 28 days start at Oct 20 05:00 UTC, one hour after
  the seal ends. So no reply's look-back touches the seal, and the 27-day rule above does not apply to the
  outsider flag. (Checked in the index module and its builder, Dec 3-4 2026: both cut at the seal's exact second,
  and October activity from Oct 20 04:00 UTC on is in the index.)
- **No-data dates, and which run is the verdict (owner decision, Dec 3 2026).** The Reddit API changes from
  2027-01-12 put Arctic Shift at risk, so a dump may never appear. A date here means 00:00 UTC on that day.
  - The November 2026 dump must be there by **2027-01-15**, the December 2026 dump by **2027-02-15**, the January
    2027 dump and the January first-seen index by **2027-03-15**.
  - **The primary window** (the command below) runs as soon as all its data exist.
  - **Fallback 1** (items through **2026-12-24**, whose 7 days end inside December) may run only if the January
    data is not there by 2027-03-15.
  - **Fallback 2** (items **2026-11-17 to 2026-11-23**, whose 7 days end inside November) may run only if the
    December dump is not there by 2027-02-15. One week is likely to fall under the minimum of 150 and 300 (the
    two-week rehearsal check had 245 matched unfindable threads); it is then unscorable.
  - No November dump by 2027-01-15: **unscorable** (the December windows need November for their look-back).
  - **The first registered run that is scored is the verdict. No second run is scored**, whatever data appears
    later.
  - What the code enforces: `m1_sep.py` writes the run's UTC start time into the results, and the scorer answers
    "unscorable" for a fallback 1 run started before 2027-03-15 or a fallback 2 run started before 2027-02-15.
    The start time is the running machine's own clock. The other rules are kept by the people running it and
    are stated beside the result.

## The test lock: what it covers

`m1_sep.py` refuses every record dated 2026-11-17 00:00 US Eastern or later, in any filter-output stream it reads,
until this file is committed as `docs/keyword-hunt-predictions.md` with no DRAFT box and with no uncommitted
change to it or to `scripts/kwstudy`. That is all the lock covers: `m1_sep.py`'s own reads of the filter output.
It does not cover the filter pass or the building of the first-seen index, which read the raw months; those
steps compute no outcome and compare no arms, so they are not a reading of results. The next-month reply pass
checks the lock itself: it refuses a test-period month until this file is frozen.

## Pinned code and inputs

Every script hash is sha256 over the file with Windows line ends (CRLF) read as LF, so every checkout gives the
same value (`.gitattributes` also forces LF for the two public scripts). The terms file, the utility-bot list and
the topic table are hashed as the files are. The term configuration is not a file: its hash is the sha256 of the
JSON dump (sorted keys) of the public patterns in `m1_sep.py` merged with the private terms.

**Checked by code.** A mismatch in a row with a flag stops the run at its start. The scorer checks the six hashes
the results file carries (every row but its own) and answers "unscorable" on any mismatch.

| What | Checked by | sha256 |
|---|---|---|
| `scripts/kwstudy/m1_sep.py` | `--expect-script-sha256`, scorer | `32174b4c58cc9f5b58d2aba8ae7132fb4161cd08a1a73cb69f6b968d3dd4b8db` |
| `scripts/kwstudy/score_m1b.py` | printed by the scorer as `scorer_sha256`, to compare with this line | `04bab4ce3f87f9c59ac2f01cb5cca328f1d35669e0bb1a49ea95195012c01d38` |
| first-seen index module (`--index`) | hashed by `m1_sep.py` before it is loaded; scorer | `862b892e8e90d626d9b9a791adddc0d24af3e5e94d69c4dd6cd3f077eaf61070` |
| private terms file | `--expect-terms-sha256`, scorer | `4c1fa2b8325dac1426a7f2602f80973bce9da4e1d5a5adc54d732b2448110a41` |
| term configuration (JSON dump, see above) | `--expect-cfg-sha256`, scorer | `bd20e3bd0757e600397eac64a5b57bd757e4361c780792351278b7da8bda2c49` |
| utility-bot list | `--expect-bots-sha256`, scorer | `44e7e7bfca555d35595e19694fa4ac2726d9d6a3bb302a5d1eec5e9823997198` |
| topic-group table v2 | `--expect-topics-sha256`, scorer | `88c33956be752d75fe560267148e19bba5c871e57e08ee974b8c91389061dcbd` |

**Stated as text; no script checks these.** The data-preparation scripts live in the private repository. Their
outputs do not record which script made them (the reply pass's manifest does), so the results section will state
the hash of each file actually used, and any difference from this table with the reason.

| What | File (private repository) | sha256 |
|---|---|---|
| dump filter (makes each month's filter output) | `kwfilter.py` | `cf1bd6df0bb819ace3c55173f3a0124c55eb1990c245457de72f5b50c03eede3` |
| first-seen index builder (will build the November, December and January indexes) | `firstseen.py` | `bd9af496826c526b7b50d9c03c5364722e15c1cfa85447bbee2f3ee5405cd0ea` |
| next-month reply pass (December pass for Nov 24-30, January pass for Dec 25-31): keeps the next month's direct replies to every trigger post and comment of the month, in the filter's own reply-row format; refuses test-period months until the test lock is open; its manifest records its own hash | `kwreplies_next.py` | `96843f50dc0db2bbf967f20feb0787eaf37f352b0b710442436403c0979ecefb` |

The dumps are filtered with the filter named above, which writes the thread-post stream the comment unit needs.

**The command** (one line; split here for reading), run from the repo root on the server into a new folder.
`<data>` and `<private>` stand for the server's data folder and private input folder; the exact paths are kept
privately.

```
python -I scripts\kwstudy\m1_sep.py
  --months 2026-10,2026-11,2026-12
  --items-from 2026-11-17T00:00:00-05:00 --items-to 2027-01-01
  --out <data>\kwstudy_results\pooled\m1_lamp_test
  --base-root <data>\dumps\kwstudy
  --private-terms <private>\m1_private_terms.json
  --index <private>\fs_index.py
  --utility-bots <private>\utility_bots.json
  --topic-groups <private>\topic_groups_v2.json
  --next-replies 2026-11+comments=<data>\dumps\kwstudy\2026-11_decreplies
  --next-replies 2026-12+comments=<data>\dumps\kwstudy\2026-12_janreplies
  --expect-script-sha256 32174b4c58cc9f5b58d2aba8ae7132fb4161cd08a1a73cb69f6b968d3dd4b8db
  --expect-terms-sha256 4c1fa2b8325dac1426a7f2602f80973bce9da4e1d5a5adc54d732b2448110a41
  --expect-cfg-sha256 bd20e3bd0757e600397eac64a5b57bd757e4361c780792351278b7da8bda2c49
  --expect-bots-sha256 44e7e7bfca555d35595e19694fa4ac2726d9d6a3bb302a5d1eec5e9823997198
  --expect-topics-sha256 88c33956be752d75fe560267148e19bba5c871e57e08ee974b8c91389061dcbd
```

`--items-from` is the exact start, midnight US Eastern on Nov 17. `--items-to 2027-01-01` is 00:00 UTC on Jan 1.
The number of resamples is the script's default, 10,000; the command does not set it.
**Fallback 1** (no January data by 2027-03-15) is the same command with `--items-to 2026-12-25` and without the
`--next-replies 2026-12+comments=...` line. **Fallback 2** (no December dump by 2027-02-15) is the same command
with `--months 2026-10,2026-11`, `--items-to 2026-11-24` and no `--next-replies` line.

Then `python -I scripts\kwstudy\score_m1b.py <out>\m1_results.json`. Before it reads any number, the scorer checks
that the results file comes from this run and answers "unscorable" with the reason if not:

- 10,000 resamples, seed 20260930, similar-sub matching as the primary, the first-seen index (not the
  coverage-biased fallback);
- the six hashes the results file carries: `m1_sep.py`, the index module, the terms file, the term
  configuration, the utility-bot list and the topic table (the seventh, the scorer's own, is printed for
  comparison with the table above);
- the months, item window and reply months of the command or of fallback 1 or 2;
- for a fallback, a start time on or after its no-data date;
- that every next-month reply folder the window needs held rows, and that every day of the item window has at
  least one trigger row (a day with none means missing data).

The results file also records the commit, the Python and numpy versions, the rows read from each next-month
folder with their first and last time, and the look-back days with no trigger row. The scorer prints, for each
arm, what the cut removed and how soon it fell (see "Limits"); no outcome rule reads those numbers.

## Basis (development data, already seen)

**Rerun Dec 4 2026 with the code of this file (the same cut in both arms), scored as practice.** All at the
similar-sub level; p is one-sided.

| Data | Outsider ratio (95%), p | Regulars' ratio (95%) | Outsiders over regulars (95%), p | Matched unfindable / findable threads | As a verdict under the rule above |
|---|---|---|---|---|---|
| Jun-Oct pooled, topic table v2 | 1.08 (0.80-1.53), p 0.31 | 0.99 (0.87-1.12) | 1.10 (0.81-1.55), p 0.29 | 665 / 4,338 | undetermined |
| September alone | 1.10 (0.68-2.06), p 0.35 | 0.96 (0.80-1.16) | 1.15 (0.70-2.15), p 0.29 | 278 / 1,510 | undetermined |
| August alone | 0.80 (0.45-1.72), p 0.74 | 1.09 (0.85-1.42) | 0.74 (0.43-1.49), p 0.83 | 152 / 818 | undetermined |

The two rehearsal windows were not rerun. Pooled, the cut fell within 7 days in 1,736 of 4,835 findable threads
(median 0.85 hours after the counted comment) and 189 of 678 unfindable threads (median 1.2 hours); it removed
274 and 36 outsider replies. Rule 1 left out 6,066 findable and 541 unfindable comments in threads that already
carried the name. The findable arm stays far above 300 matched threads.

**The earlier table, made with the cut on the unfindable arm only (kept for the record, superseded).** The
one-sided p for outsiders-over-regulars was not computed on these runs; its two-sided 95% interval was.

| Data | Outsider ratio (95%) | Outsiders over regulars (95%) | Matched unfindable threads | As a verdict under the rule above |
|---|---|---|---|---|
| Jun-Oct pooled, topic table v2 | 1.48 (1.11-2.09), p 0.004 | 1.35 (1.01-1.91) | 668 | hit |
| Rehearsal build, 2026-06-30 to 09-07 | 1.32 (0.91-2.09), p 0.072 | 1.17 (0.80-1.84) | 384 | undetermined |
| **Rehearsal check, 2026-09-08 to 09-21** | **1.58 (1.00-3.05)**, p 0.026 | 1.53 (0.94-2.95) | 245 | hit or undetermined: the interval includes 1, so the new p is above 0.025 and cannot be read off it (under the old rule: hit) |
| August alone | 0.92 (0.54-1.96), p 0.59 | 0.81 (0.49-1.62) | 153 | undetermined |
| September alone | 1.74 (1.12-3.23), p 0.008 | 1.69 (1.07-3.11) | 280 | hit |
| July alone | — | — | 6 | unscorable (see limits) |

Regulars, Jun-Oct pooled: 1.09 (0.96-1.24). Raw shares before matching are about equal (8.3% against 8.7%). No
small set of accounts accounts for the outsiders.

These numbers come from runs made before the second review's fixes and **before the cut was applied to both
arms (Dec 4 2026)**. The review's other fixes change what a run records and refuses and add the new p; they do
not change which threads or replies are counted. The Dec 4 change does, in the findable arm: a findable comment
in a thread that already carried the name is left out, and replies after another findable comment stop counting.
So every outsider ratio and regulars' ratio in this table was made with the cut on one arm only. The rerun above
shows what that did: the pooled outsider ratio fell from 1.48 to 1.08 and September's from 1.74 to 1.10.

## Limits, stated before the result

- **Chosen after looking.** The post unit showed nothing on development data; the comment unit was chosen after
  that. This test is the first time the comment unit meets unseen data.
- **The cut used to bias the outsider ratio upward; since Dec 4 2026 it is the same in both arms.** Before that
  date replies to an unfindable comment stopped counting once the findable name appeared later in the thread, and
  replies to a findable comment never stopped. So even if spelling made no difference at all, the unfindable arm
  kept fewer replies and the outsider ratio was above 1. On made-up data with no effect, where the findable name
  appears later in half the threads, the outsider ratio came out at 1.96 and the regulars' ratio near 2. With the
  same cut in both arms the same made-up data gives 0.94 (interval 0.81 to 1.07) for outsiders and 0.99 for
  regulars, and each arm counts exactly the replies that came before the later comment.
- **One rule can still fall at different moments in the two arms.** The cut falls when *another* comment writes
  the findable name. That can happen sooner, or more often, in one arm than in the other. If people who answer a
  findable comment repeat the name sooner than people who answer a misspelt one, the findable arm loses more
  replies, which works against a hit; the opposite pattern would work for one. Each run reports, for each arm:
  the threads in which the cut fell within the 7 days and the median time to it, the outsider and regular replies
  it removed, the threads whose outcome it could have changed, and the comments rule 1 left out. The scorer
  prints them beside the result.
- **The comparison with regulars is kept as a second guard.** A hit still needs outsiders-over-regulars above 1.
  It covers whatever raises or lowers both kinds of reply alike, a cut that falls unevenly between the arms
  included. It is exact only if an outsider's reply and a regular's reply are equally likely to come after the
  cut. (On made-up data where every regular replies before the later comment and every outsider after it, the
  one-sided cut scored a no-effect world as a hit. With the cut in both arms it does not.) In the pooled
  development run the one-sided cut removed 36 of the 91 outsider replies to unfindable comments; how many
  regulars' replies it removed was not recorded.
- **Rule 1 makes the findable arm smaller and changes what is in it.** The counted findable comment is now the
  first comment in its thread to carry the findable name. A tier A comment that follows an earlier plain mention
  of the name is left out, as an unfindable comment after one always was. How many findable threads remain is not
  known until the development run; under 300 matched findable threads the result is unscorable.
- **For comments of Dec 25-31 the cut cannot see January.** The January pass keeps direct replies only, so a
  findable comment written in January is not known and replies after it are still counted. Since Dec 4 2026 this
  holds for both arms alike (before, it worked against a hit).
- **The effect is uneven by month:** strong in September, absent in August. Only two development months are clean.
- **June and July cannot feed the comment unit:** they were filtered before the thread-post stream existed, so the
  code cannot confirm a thread's post does not name the target and drops nearly every thread (July: 6). Re-filtering
  would mean downloading the raw months again (about 80 GB each); it was not done.
- **A thread posted before November 2026 is always dropped.** October is read for the mention counts only and
  its posts are not kept, so a comment in such a thread has no known post and is left out. A December comment in
  a thread posted in November is used only if November's filter output holds that post (it holds the posts that
  matched a keyword themselves, and the thread posts of that month's keyword comments other than hits on a common
  first name alone); otherwise the comment is dropped. Both arms alike.
- **Threads are not matched on size**, and activity is account-days, not comments (see "What is scored").
- **Search-driven is not the same as bots.** People who search the name and join in would produce the same
  pattern. Who is behind it is out of scope unless the result is overwhelming (owner, Dec 3).
- The topic table was labelled by two model labellers from subreddit names only (agreement 498/581).

Misses and undetermined results are reported the same way as hits. This file is never edited after the freeze;
results go in a dated section below.
