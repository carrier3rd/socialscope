# Lamp (M1b): prediction (frozen Dec 5 2026)

> **Status: frozen Dec 5 2026.** This file was committed on Dec 5 2026 as the frozen prediction for Lamp (M1b),
> after four independent reviews (the fourth, of the third's fixes, found no blockers). Until then it was a
> working draft at `docs/drafts/`; its history is in git. Nothing from the test window had been read. From now on
> it is never edited: anything added goes at the end as a dated addendum, and the result goes in a separate
> results file. Before the freeze, step zero part 4 was done (two rounds, Dec 4 and Dec 5 2026, see "What
> "findable" rests on") and the development rerun under this file's code was scored (see "Basis").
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
> **Changed in review 3 (Dec 4 2026):** a comment that also carries the findable form of another listed name is
> now left out of the findable arm as it always was of the unfindable arm (until then a no-effect world could score
> as a hit); the scorer refuses a next-month reply folder that is cut short; the test lock opens only for a file
> that names `m1_sep.py` by its hash; step zero part 4 is recorded; the rules for which run is the verdict, and for
> a run that fails, are spelled out. The two script hashes below changed with it.
>
> **Changed in review 4 (Dec 5 2026, fixes only; no blockers):** two out-of-date numbers corrected; a gap inside a
> next-month reply folder is stated as checked by hand (the scorer reads only its first and last row); the rule
> for a failed run now allows as many fixes as needed while no result has been seen, fixes that only make the code
> run, a re-score after a scorer bug, and a deadline of 2027-06-01 (owner decision). No code or hash changed.
>
> **Not yet built or checked:** the November and December 2026 filter output, the November 2026, December 2026 and
> January 2027 first-seen indexes, and the two next-month reply folders. (Checked Dec 3-4 2026: the October 2026
> first-seen index on the server lists posts and comments as complete.)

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
  S1 exclusions applied. One thread can be in both arms, with a different counted comment in each.
  - *Which arm a comment is in.* A comment that carries the findable form is findable, whatever else it holds.
    A comment without it that carries a form step zero did not test (a plural, a camelCase join) is in neither
    arm, even if it also carries an unfindable spelling. The rest, with an unfindable spelling, are unfindable.
  - *Another listed name, the same rule in both arms (changed Dec 4 2026, third review).* A comment is left out
    of either arm if it, or its thread's post, carries the findable form of another name on the study's list (the
    seven other targets and the four comparison names in `m1_sep.py`). Until Dec 4 2026 only the unfindable arm
    had this rule; see "Limits".
  - *Dodge spellings, one arm only, on purpose.* A comment with a deliberate dodge spelling is left out of the
    unfindable arm, because that arm is meant to hold people who missed the findable spelling by accident, not
    people avoiding it. There is nothing to mirror in the findable arm: a comment that carries the findable form
    is found by the search whatever else it holds, so it stays in the findable arm even if it also holds a dodge
    spelling. How many findable counted comments do so is not reported.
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

## What "findable" rests on (step zero)

"Findable" means: Reddit's own search, on its Comments tab, returns the comment for a search of the name. That
rests on two hand tests by the owner with made-up words in the owner's test subreddit, logged out. Post search:
Nov 30 2026 (design section 22, parts 1 to 3). Comment search (**step zero part 4**):

- **Dec 4 2026, round 1.** One made-up word, one test sub. A new post that does not hold the word, six comments
  under it with one spelling each, and one reply to the first comment. Searched logged out on the Comments tab,
  about 24 minutes after posting.
  - **Found** by a search for the word: the exact word, the possessive (`Word's`), the underscore form
    (`word_piker`), the hyphen form (`word-piker`), and the reply (a reply is found like a top-level comment).
  - **Not found:** a one-letter typo, and the word glued into a longer word (found only by that whole longer
    word).
  - `subreddit:` found them and `-subreddit:` removed them: both work on comments.
  - Sorting by Relevance and by New gave the same set.

  This is the same pattern as post search, and it is the pattern `m1_sep.py` uses.
- **Not tested:** plurals and camelCase joins (comments whose form of the name is one of these are in neither
  arm); a name inside a link address; whether a comment stays findable beyond about 6 hours.
- **The delay.** A first attempt on Dec 3 2026 found nothing 15 minutes after posting; those comments were
  deleted before they were searched again, so it shows only that search had not picked them up by then. On Dec 4
  everything was found at about 24 minutes. So a comment becomes findable some minutes after it is written. The
  cut treats a thread as findable from the second the comment is written (see "Limits").
- **Dec 5 2026, round 2 (the later re-search).** Run at 00:19 ET, about 6 h 15 min after posting, logged out,
  Comments tab, sorted by New (planned for the next morning; the owner ran it that night). A search for the word
  alone, and for the word with `subreddit:`, each found the same five as round 1 (exact word, possessive,
  underscore form, hyphen form, reply) and not the typo or the glued form. So the comments stayed findable for at
  least about 6 hours.

## Outcomes (fixed now)

| Outcome | Rule |
|---|---|
| **Hit** | one-sided p < 0.05 that the outsider ratio is above 1, **and** one-sided p < 0.05 that outsiders-over-regulars is above 1 |
| **Hit, smaller than 1.25** | a hit, and the upper end of the outsider ratio's interval is below 1.25: there is an effect, and it is smaller than the smallest ratio worth caring about (owner, Dec 3) |
| **Miss** | not a hit, and the upper end of the outsider ratio's reported two-sided 95% interval is below **r0 = 1.25**, the smallest ratio worth caring about (owner, Dec 3) |
| **Undetermined** | none of the above |
| **Unscorable** | fewer than **150 matched unfindable threads or fewer than 300 matched findable threads** at the similar-sub level (both are required; design section 16); or a block or p-value is missing; or the results file is not from the registered run (below). A run the scorer refuses is not the verdict (see "No-data dates, and which run is the verdict" and "If a run fails") |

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
are above 1. Expected values: outsider ratio about **1.05** (plausible range 0.7 to 1.5); outsiders-over-regulars
about **1.1** (plausible range 0.75 to 1.6).

Honest odds, **given that a run is scored and its outcome is not "unscorable"**: hit about 10%, undetermined
about 65%, miss about 25%. No number is put on "unscorable" (a dump that never appears, or too few threads). With
the outsider ratio expected near 1, the
first test passes only if there is a real effect of about 1.3 or more; a miss (upper end below 1.25) is more
likely with the centre near 1 than near 1.3; fewer findable threads make the interval wider, which keeps most of
the weight on undetermined.

These values are the owner's choice of Dec 4 2026 ("use your numbers"), made after the development run under the
same cut in both arms (see "Basis"): pooled outsider ratio 1.08 (0.80-1.53), outsiders-over-regulars 1.10
(0.81-1.55), regulars 0.99; September 1.10, August 0.80; all undetermined. That run leaves 4,338 matched findable
threads pooled (1,510 in September), so the cut does not threaten the 300 minimum. That run predates the
third review's change (the other-name rule in the findable arm, Dec 4 2026). The rerun under this file's code
(Dec 4 2026, scored Dec 5) gave pooled outsider ratio 1.09 (0.81-1.53), outsiders-over-regulars 1.11
(0.82-1.57), regulars 0.98; September 1.08, August 0.83; all undetermined; 4,201 matched findable threads pooled
(1,476 in September). The values above were not changed: the centre and interval barely moved. Earlier lines, kept for the
record: before review 2, outsider ratio about 1.3 (0.9 to 1.8), outsiders-over-regulars about 1.2 (0.8 to 1.7),
odds 40 / 45 / 15; after review 2's stricter hit rule, odds 30 / 55 / 15. Both rested on development numbers made
with the cut on the unfindable arm only, which pushed the outsider ratio up.

## Test data

- **Window:** comments created from **2026-11-17 00:00 US Eastern** (05:00 UTC, epoch 1794891600, the moment the
  test lock starts) to the end of **2026-12-31** UTC (T1, T2a, T2b and T3 pooled), with their replies through 7
  days later.
- **Months read:** 2026-10 (look-back only: its trigger rows feed the mention counts, no item comes from it),
  2026-11, 2026-12. The sealed reserve window (2026-10-06 to 2026-10-19 ET) is never read, and a row from it stops
  the run.
- **Replies across a month's end.** A comment in a month's last 7 days has part of its 7 days in the next month.
  Those replies come from one extra pass over the next month's comment dump that keeps every direct reply,
  dated in that next month, to every trigger post and comment of the month: a December pass for November's items
  and a January 2027 pass for December's. The scored run uses them for the comments of Nov 24-30 and Dec 25-31;
  it counts a reply only within 7 days of its comment. Each such reply is checked against the first-seen index of
  the month it is dated in, so the January 2027 index is needed too. A comment whose 7 days run past the supplied
  replies, or into a month with no index, is dropped; it is never counted on part of its replies. A next-month
  folder that holds no reply row stops the run. A next-month folder whose first row is not dated on the next
  month's first day (UTC), or whose last row is not dated after the end of its 7th day, is cut short: the scorer
  refuses the run (changed Dec 4 2026, third review; until then a January dump that stopped on Jan 2 scored as
  the full window).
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
- **No-data dates, and which run is the verdict (owner decision, Dec 3 2026; spelled out Dec 4 2026 after the
  third review).** The Reddit API changes from 2027-01-12 put Arctic Shift at risk, so a dump may never appear. A
  date here means 00:00 UTC on that day.
  - The November 2026 dump must be there by **2027-01-15**, the December 2026 dump by **2027-02-15**, the January
    2027 dump and the January first-seen index by **2027-03-15**.
  - *"There"* means complete on the server at that moment: for a month, its filter output with a trigger row on
    every day of the item window; for a next-month reply folder, rows from the next month's first day to past
    its 7th day; for an index, a manifest that lists posts and comments as complete. Data with a hole in it on
    its no-data date is not there.
  - **The primary window** (the command below) is run as soon as all its data are there.
  - **Fallback 1** (items through **2026-12-24**, whose 7 days end inside December) is run if the January data
    is not there on 2027-03-15. It is run on that date, or as soon after as the run can be made.
  - **Fallback 2** (items **2026-11-17 to 2026-11-23**, whose 7 days end inside November) is run if the December
    dump is not there on 2027-02-15, on that date or as soon after as the run can be made. One week is likely to
    fall under the minimum of 150 and 300 (the two-week rehearsal check had 245 matched unfindable threads); it
    is then unscorable.
  - No November dump on 2027-01-15: **unscorable** (the December windows need November for their look-back).
  - **The date decides, not the order of arrival.** Data that arrives after its no-data date is not used: the
    fallback for that date is the run, also when the late data arrives before the fallback has been made or
    scored.
  - **The first registered run that is scored is the verdict. No second run is scored**, whatever data appears
    later. *Scored* means: the scorer's registered-run check passed and it went on to read the numbers. Its
    answer then stands, whatever it is, "unscorable" for too few threads included.
  - **A run the scorer refuses is not the verdict and does not use the window up.** The scorer refuses a run
    before it reads any number. The reason it gives then begins "not the registered run" or "not scored", and
    its output says `refused_before_scoring: true`. The results file of a refused run is kept and its sha256 is
    given in the results section; nobody reads a number from it. What happens next depends on the reason:
    - *"not the registered run"* (a setting, a hash or the window differs from this file, or the start time is
      missing): the command of this file is run again as written.
    - *a fallback started before its no-data date:* it is run again on or after that date.
    - *data missing or with a hole in it* (a day of the item window with no trigger row, which in a real month
      means missing data; a next-month reply folder that is absent, empty or cut short): that data is not
      there. If it is made complete before its no-data date, the same window is run again. If it is not, the
      rule for missing data applies: the fallback for that date, or unscorable when the month is November. A
      December dump with an empty day on 2027-02-15 therefore leads to fallback 2, wherever in December the
      day is.
  - What the code enforces, and what it cannot. `m1_sep.py` writes the run's UTC start time into the results,
    and the scorer refuses a fallback 1 run started before 2027-03-15 and a fallback 2 run started before
    2027-02-15. The start time is the running machine's own clock. The scorer cannot know whether an earlier
    run was already scored, whether data arrived after its no-data date (it accepts a primary run started at
    any time), whether an index was complete, or whether a next-month reply folder has a gap inside its first 7
    days (it reads only the folder's first and last row times; the reply pass writes one file per UTC day, so a
    file for each of days 1 to 8 is checked by hand before the scored run). Those cases are decided by the dated record, not by code: a
    dated log line for every run made and the scorer's output for every run, refused ones included, are kept,
    and the results section lists them.
- **If a run fails (added Dec 4 2026 after the third review; revised Dec 5 2026 after the fourth, owner
  decision).** The month-end part of this code (the next-month reply folders, the next month's index, the reply
  pass) has run on made-up data only, because the real months do not exist yet. The risk a fix carries is a fix
  made after seeing a result, not the number of fixes, so:
  1. *Fix as often as needed while no result has been seen.* A bug that stops a registered run, the scorer or a
     data-preparation step may be fixed, more than once if needed. Each fix goes in a dated addendum at the end of
     this file that shows the whole diff, gives the new hashes of the changed scripts, and states that no output
     of the test window was read. "Seen" means any person or tool has read an estimate of the window: the results
     file's numbers, or scorer output beyond a refusal. (`m1_sep.py` writes its results file in one step at its
     very end, so a run that stops earlier leaves none.)
  2. *A fix may only make the code run.* It may not change an estimate, a threshold, the matching, the cut, what
     is counted or any rule of this file. If such a thing turns out to be wrong, it is reported as a limit in the
     results, not fixed.
  3. *A scorer bug.* If the scorer refuses complete data because of its own bug, the refusal is not the verdict.
     The check that wrongly refused is fixed under 1 and 2 and the same results file is scored again; the results
     file is not opened by a person in between.
  4. *Deadline.* If no registered run has been scored by **2027-06-01** (00:00 UTC), Lamp is reported as
     unscorable, with every attempt and fix listed.

  A code failure is not missing data: it does not open a fallback window. Apart from 3, any change to the pinned
  code after a result of a window has been written makes that window unscorable.

## The test lock: what it covers

`m1_sep.py` refuses every record dated 2026-11-17 00:00 US Eastern or later, in any filter-output stream it reads,
until this file is committed as `docs/keyword-hunt-predictions.md` with no DRAFT box, with no uncommitted
change to it or to `scripts/kwstudy`, and holding the sha256 of the `m1_sep.py` that is running (the first row of
the table below; added Dec 4 2026, third review: until then any committed file at that path opened the lock).
That is all the lock covers: `m1_sep.py`'s own reads of the filter output.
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
| `scripts/kwstudy/m1_sep.py` | `--expect-script-sha256`, scorer | `d47ff209286338b813d5e3ec4aabd5e022a74ac6a45ec0d52d5da36ca833a3a3` |
| `scripts/kwstudy/score_m1b.py` | printed by the scorer as `scorer_sha256`, to compare with this line | `53c18c83a68dccf3c64c3dde799730a2f5b3a57528d2e1905e3ce003aded7430` |
| first-seen index module (`--index`) | hashed by `m1_sep.py` before it is loaded; scorer | `862b892e8e90d626d9b9a791adddc0d24af3e5e94d69c4dd6cd3f077eaf61070` |
| private terms file | `--expect-terms-sha256`, scorer | `4c1fa2b8325dac1426a7f2602f80973bce9da4e1d5a5adc54d732b2448110a41` |
| term configuration (JSON dump, see above) | `--expect-cfg-sha256`, scorer | `bd20e3bd0757e600397eac64a5b57bd757e4361c780792351278b7da8bda2c49` |
| utility-bot list | `--expect-bots-sha256`, scorer | `44e7e7bfca555d35595e19694fa4ac2726d9d6a3bb302a5d1eec5e9823997198` |
| topic-group table v2 | `--expect-topics-sha256`, scorer | `88c33956be752d75fe560267148e19bba5c871e57e08ee974b8c91389061dcbd` |

**Stated as text; no script checks these.** The data-preparation scripts live in the private repository. Their
outputs do not record which script made them (the reply pass's manifest does), so the results section will state
the hash of each file actually used, and any difference from this table with the reason. The results file does
not record which data folders were read beyond their names, so the results section will also give, for every
folder the run read, the sha256 of its `SHA256SUMS` file (of its manifest where a folder has no such file): the
filter folders of 2026-10, 2026-11 and 2026-12, the two next-month reply folders, and each first-seen index month
used (2026-10, 2026-11, 2026-12, 2027-01). The index module is told its data folder and its salt by the machine's
settings, which the results file does not record; the folder is stated beside the result.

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
  --expect-script-sha256 d47ff209286338b813d5e3ec4aabd5e022a74ac6a45ec0d52d5da36ca833a3a3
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
- that every next-month reply folder the window needs held rows, that its first row is dated on the next
  month's first day and its last row after the end of its 7th day (UTC) (only those two times: a gap between
  them is checked by hand, see "What the code enforces"), and that every day of the item window
  has at least one trigger row (a day with none means missing data).

The results file also records the commit, the Python and numpy versions, the rows read from each next-month
folder with their first and last time, and the look-back days with no trigger row. The scorer prints, for each
arm, what the cut removed and how soon it fell, and how many comments the other-name rule left out (see
"Limits"); no outcome rule reads those numbers.

## Basis (development data, already seen)

**Rerun under the code of this file (Dec 4 2026 20:19-22:59, m1_sep.py d47ff209...), scored as practice on
Dec 5 2026.** Same cut in both arms and the other-name rule in both arms. All at the similar-sub level; p is
one-sided.

| Data | Outsider ratio (95%), p | Regulars' ratio (95%) | Outsiders over regulars (95%), p | Matched unfindable / findable threads | As a verdict under the rule above |
|---|---|---|---|---|---|
| Jun-Oct pooled, topic table v2 | 1.09 (0.81-1.53), p 0.28 | 0.98 (0.87-1.12) | 1.11 (0.82-1.57), p 0.26 | 665 / 4,201 | undetermined |
| September alone | 1.08 (0.66-2.04), p 0.38 | 0.96 (0.80-1.17) | 1.13 (0.69-2.12), p 0.32 | 277 / 1,476 | undetermined |
| August alone | 0.83 (0.47-1.73), p 0.72 | 1.08 (0.85-1.43) | 0.76 (0.45-1.50), p 0.80 | 152 / 789 | undetermined |

The two rehearsal windows were not rerun. Pooled, the other-name rule left out 633 findable comments (82
unfindable, as before); the cut fell within 7 days in 1,635 of 4,640 findable threads (median 0.85 hours after the
counted comment) and 189 of 678 unfindable threads (median 1.2 hours); it removed 252 and 36 outsider replies.
Rule 1 left out 5,628 findable and 541 unfindable comments in threads that already carried the name. The
unfindable arm's comments, replies and cut counts are unchanged from the run below, as they should be (the fix
touches the findable arm only); matched counts can still move by a thread or two, because matching pairs the two
arms (September: 278 before, 277 now). August
stays just above the 150 minimum (152). Every count is above its minimum.

**Rerun Dec 4 2026 with the same cut in both arms but the other-name rule on the unfindable arm only (the code
before the third review's fix), scored as practice; kept for the record, superseded.** All at the similar-sub
level; p is one-sided.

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
  of the name is left out, as an unfindable comment after one always was. The Dec 4 2026 development run left
  4,338 matched findable threads pooled (1,510 in September) under this rule, before the other-name rule below
  was applied to the findable arm; the rerun under both rules left 4,201 (1,476 in September). Under 300 matched
  findable threads the result is unscorable.
- **The other-name rule was on one arm only until Dec 4 2026 (third review).** A comment that also carries the
  findable form of another listed name, or sits under a post that does, was left out of the unfindable arm and
  kept in the findable arm. If such comments draw more outsiders (they may: they can be found by a search for
  the other name), the outsider ratio is above 1 with no effect of the spelling. On made-up data with no effect,
  where a quarter of the comments also name another listed person and draw more replies, the outsider ratio came
  out at 1.53, 1.29 and 1.31 and scored as a hit each time; with the rule in both arms the same data gives 1.10,
  0.90 and 0.93, no hit. The other names are matched as plain words, and some are ordinary words or first names
  ("destiny", "ethan", "dave", "hutch"), so the rule also removes comments that use those words for something
  else, from both arms alike. It makes the findable arm smaller: in the development rerun under this code it left
  out 633 findable comments (82 unfindable), and matched findable threads fell from 4,338 to 4,201 pooled. Each run
  reports how many comments the rule left out of each arm.
- **The two spellings are written by different people.** Nobody is assigned a spelling. People who write a handle
  or misspell the name may differ from people who write it plainly: in who they are, where they post and what
  they say. Matching on similar subs, depth and thread age removes part of that, and the comparison with regulars
  removes what moves both kinds of reply alike. What is left cannot be told apart from an effect of search.
- **A name inside a link address is not seen.** Link addresses are removed before the name is looked for. A
  comment whose only findable form of the name sits inside a link address is therefore not findable here: with an
  unfindable spelling in its text it is in the unfindable arm, and it does not make its thread findable for the
  cut. Whether Reddit's search matches words inside link addresses was not tested (see "What "findable" rests
  on").
- **Comment search was tested in two rounds.** One made-up word, one test sub, searched at about 24 minutes and
  again at about 6 hours. A comment
  is not findable in its first minutes (nothing was found at 15 minutes on Dec 3 2026), while the cut treats a
  thread as findable from the second a comment carries the name. Replies in those minutes are cut although
  search could not yet have led to them; this is the same in both arms. The comments were still findable at about
  6 hours; longer was not tested.
- **For comments of Dec 25-31 the cut cannot see January.** The January pass keeps direct replies only, so a
  findable comment written in January is not known and replies after it are still counted. Since Dec 4 2026 this
  holds for both arms alike (before, it worked against a hit).
- **The development months disagree.** Under the development rerun of this code September gives 1.08 and August
  0.83, both undetermined (under the earlier one-sided cut: 1.74 and 0.92). Only two development months are clean.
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

---

## NOTE, Dec 21 2026: how the no-data dates are recorded (added before any number of the test window was read)

Owner's decision (Dec 21 2026). This note says how keeping the "No-data dates" rule above is shown. It changes no
rule, no setting, no hash and no run.

What was already on the server when this note was written: the November 2026 filter output and the November
first-seen index were copied there on 2026-12-20 (23:16 US Eastern). Only counts were taken from them before this
note: trigger rows per UTC day for Nov 1-16 (the look-back check) and a re-hash of their SHA256SUMS. No number of
the test window was read.

1. **A dated snapshot, made by the machine.** `lamp_snapshot.py` (private repository; sha256
   `f5d0c52682219275d6119aaa7ea496028e6e7111d85e0ba86cdc60537eaaf8ed`, LF line ends) runs on the server every day
   at 00:00 UTC, from the day it is set up (its first snapshot's time is in its ledger) to 2027-03-15. It only
   reads. For each folder the primary run reads (filter output 2026-10, 2026-11, 2026-12; the two next-month reply
   folders; first-seen index 2026-10, 2026-11, 2026-12, 2027-01) it records the file list, hashes every file in
   SHA256SUMS again, counts trigger rows per UTC day of the item window (counts only; they compare no arms), checks
   reply days 1-8 and the first and last reply time, reads the index manifests, and writes THERE or NOT THERE per
   folder by the rule above. It also records two outside clocks (HTTP Date headers) next to the server's own.
2. **Sent off the machine.** The sha256 of each snapshot is emailed to the owner's own mailbox soon after it is
   made, so its time does not rest on our own clock or our own commits.
3. **The tie to the run.** The results section gives the sha256 of every SHA256SUMS the run read (see "Stated as
   text" above). The run is the primary of record only if each of them equals the value in a snapshot that shows
   that folder THERE at or before the folder's no-data date.
4. **Between snapshots.** A folder counts as there on its no-data date when the last snapshot before that instant
   and the first one after it both show it THERE with the same SHA256SUMS sha256. **If no pair of snapshots brackets
   the instant (for example the server was off), the folder is not there: unproven counts against the run.**
5. **Reply folders follow their source dump's date:** 2026-11_decreplies by 2027-02-15, 2026-12_janreplies by
   2027-03-15. The November and December indexes follow their months' dumps (2027-01-15, 2027-02-15); the January
   index is due 2027-03-15 as written above.
6. **A dump that is published but not yet filtered onto the server is not there.** "There" means on the server and
   complete, as written above.
7. Threads left unplaced and replies whose outsider flag is unknown are reported in the results with no limit,
   from the results file, after the verdict.

---

## ADDENDUM, Dec 21 2026: corrections to the NOTE above, and snapshot script v2

Owner's decision (Dec 21 2026, W33). This addendum corrects two false statements in the NOTE of the same day, says
when the snapshot really runs, and records version 2 of the snapshot script. It changes no rule of the
pre-registration, no setting and no hash of the scored run. The NOTE above stays as it was written.

**Correction 1: test-window counts were read before the NOTE.** The NOTE's heading says "added before any number of
the test window was read", and its text says only Nov 1-16 counts were taken and "No number of the test window was
read". That is false. At 17:52 UTC on Dec 21, four minutes before the NOTE was committed (17:56 UTC), a trial run
of `lamp_snapshot.py` on the server counted trigger rows per UTC day for the November item window (Nov 17 from
05:00 UTC to Nov 30), posts and comments separately. Those counts went into a scratch file on the server that was
deleted afterwards. What was taken from them and written down is that no day of the window had zero trigger rows.
The counts are totals of trigger rows: no arm, no exposed-versus-control split and no outcome was computed. A second
trial run (of v2, below) at 20:35 UTC made the same counts and the same verdicts, and its scratch output was also
deleted. The daily snapshots described in item 1 of the NOTE make these same counts every day by design.

**Correction 2: the sha256 is not emailed automatically.** Item 2 of the NOTE says the sha256 of each snapshot "is
emailed to the owner's own mailbox soon after it is made". No mail is set up on the server. The sender script
appends each new snapshot's name and sha256 to `outbox.tsv` on the server, and a person or a Claude session reads
that file and mails the lines from the owner's mailbox by hand. Until that is done, a snapshot's time rests on the
server's clock and the two outside clocks it recorded, which come through the same machine. A snapshot's mail date
is the off-machine proof of its time; one mailed late proves only that it existed by the mail date.

**When the snapshot runs.** The NOTE says "every day at 00:00 UTC". The task was written for 00:00 UTC, but Windows
stored the start as 19:00 at UTC-5 (7 PM US Eastern). It runs at 00:00 UTC until the US clock change on
2027-03-14; after that it may run at 23:00 UTC. A run at 23:00 UTC on 2027-03-14 and one at 23:00 UTC on
2027-03-15 still bracket the last no-data date (2027-03-15 00:00 UTC). Item 4 of the NOTE uses the time each
snapshot records, not the schedule. If the server was off or asleep at a run time, the task runs when the server
is next available, and that snapshot carries the later time.

**The first snapshots are version 1.** The first scheduled snapshot (Dec 22 2026, 00:00 UTC) and those after it
until version 2 is installed are made by version 1, sha256
`f5d0c52682219275d6119aaa7ea496028e6e7111d85e0ba86cdc60537eaaf8ed` (the one named in the NOTE). Every snapshot
records the sha256 of the script that made it.

**Version 2 of the snapshot script.** Version 1 has two faults:
- it treated only `*.jsonl.zst` and `*.fsx.zst` files as data, so a missing or mismatched
  `firstseen/subs.tsv.zst` in a first-seen index folder still gave THERE;
- any error during a run stopped it without writing a record.

Version 2, `lamp_snapshot.py` in the private repository, sha256
`4d5367858f9c7f29da0a92105c5f0977059e1b42da21bc810d386f5dd6ca2311` (LF line ends), changes only these things:
- `*.tsv.zst` and `*.tar` files are data. A data file in SHA256SUMS that is missing or does not match, or one on
  disk that is not listed, makes its folder NOT THERE.
- An index folder is THERE only if `firstseen/subs.tsv.zst` exists and is listed in its SHA256SUMS.
- An item whose check raises an error is recorded as FAILED, with the error type only, and the run exits 2. The
  other items are still checked. A FAILED item does not show the folder THERE, so under item 4 of the NOTE it
  cannot help prove the folder was there.
- If the whole snapshot cannot be built, the script writes `lamp_snapshot_<time>_FAILED.json` (time, script sha256,
  error type) with a FAILED line in the ledger, and exits 1.

None of this is a new rule. The rule is the frozen "No-data dates" rule above, and the NOTE says how it is
shown. Version 2 checks that same rule more strictly: it can find a folder NOT THERE where version 1 found it THERE,
and never the other way round. So version 2 can only count against the run, never for it. For the same reason,
version 1 snapshots are not used as evidence for the first-seen index folders, because version 1 did not check
`subs.tsv.zst`. All index no-data dates (2027-01-15, 2027-02-15, 2027-03-15) fall after version 2 is installed.
Version 1 snapshots are kept.

---

## ADDENDUM 2, Dec 21 2026: one exception to "never the other way round", and the final version 2 hash

Owner's decision (Dec 21 2026, W34). This addendum corrects one sentence of the addendum above and replaces the
version 2 hash it gives. It changes no rule of the pre-registration, no setting and no hash of the scored run.

**(a) The exception.** The addendum above says version 2 "can find a folder NOT THERE where version 1 found it
THERE, and never the other way round", so it "can only count against the run, never for it". That holds for each
folder's check, but not for a snapshot as a whole. There is one exception. When the check of one item raises an
error, version 1 stops and writes no snapshot at all, so under item 4 of the NOTE every folder counts as not there
for that night. Version 2 records that item as FAILED and still checks the other folders, which can then show
THERE. In that case version 2 can help the run for the other folders. Each of those folders is checked exactly as
version 1 would have checked it had it not stopped, with version 2's stricter data-file checks. The FAILED item
itself never counts as there.

**(b) The final version 2 hash.** A review the same evening found two gaps in version 2's failure records. If the
script could not hash itself, its failure record failed too. If the ledger line could not be added after a
complete snapshot was written, the failure record had the same name pattern as a failed snapshot. The fixed file,
`lamp_snapshot.py` in the private repository, has sha256
`e29d71a754041ed576cf8cf9883032a0476d2d6521fcc81fb58289576c72f44b` (LF line ends). It replaces
`4d5367858f9c7f29da0a92105c5f0977059e1b42da21bc810d386f5dd6ca2311` as version 2. The fixes change no verdict, only
what is written when something fails:
- if the script cannot read its own file, the hash is written as "unreadable";
- the ledger line is tried 3 times;
- if all three tries fail, a separately named `lamp_snapshot_<time>_LEDGER_APPEND_FAILED.json` names the complete
  snapshot and its sha256.

Version `4d536785...` was never installed on the server. Everything the addendum above says of version 2 applies to
`e29d71a7...`.

---

## ADDENDUM 3, Dec 21 2026: a folder whose source was cut is reported as "source cut"

Owner's decision (Dec 21 2026, W35). This addendum adds one label to how Lamp's results are reported. It changes
no rule, no setting, no hash and no score.

**Why.** Reddit is closing its public Data API. Reports of Reddit's announcement (TechCrunch, Sep 30 2026, and
others; Reddit's own post was not read for this note) say it begins cutting off apps that have not registered on
Jan 12 2027 and ends all remaining public access in March 2027. The monthly Reddit dumps the primary run reads are
built and published by Arctic Shift, which gets its data through that API. So the dumps Lamp still needs may never
be published:
- the filter output for 2026-12;
- the reply folders 2026-11_decreplies and 2026-12_janreplies;
- the first-seen indexes for 2026-12 and 2027-01.

**The label.** At a folder's no-data date, the results report it in one of three ways:
- **there**, under the rule above;
- **not there**, when the folder is missing or incomplete for any other reason, including a failed or late run on
  our side;
- **source cut**, when the dump the folder is built from has not been published by its no-data date, and Arctic
  Shift's maintainer has said that Arctic Shift lost its Reddit source, or its public data has stopped. The results
  name the statement or the evidence, with its date.

**Scoring is unchanged.** A "source cut" folder is not there. Under the frozen "No-data dates" rule and item 4 of the
NOTE, it counts against the run exactly as any other folder that is not there. The label only says why the folder
is missing, so a cut source is not reported as our failure, and our failure is not reported as a cut source. If
the evidence is unclear, the folder is reported as **not there**, not as source cut.
