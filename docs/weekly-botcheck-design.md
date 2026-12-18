# Weekly bot check: standing design and predictions

Drafted Nov 30, 2026. Committed before the Nov 24-30 week's shortlist was built or any of its histories pulled; the
commit's own time is the record. Never edit; addenda go at the end with a date. This one file covers every panel
week from Nov 24-30, 2026 on, so a week needs no new document. Each week's results go in
`docs/botchecks/<week's Tuesday>-results.md`.

It is the Nov 10 check's design (`nov10-botcheck-predictions.md`) with the changes of the Nov 17 check
(`nov17-botcheck-predictions.md`, which lists each change and its reason), made to run by itself.

## A week

A week is the panel pull's week: Tuesday 00:00 to the next Tuesday 00:00, US Eastern, at the offset in force on
each of those two days (EST, UTC-5, from the first Sunday of November; EDT, UTC-4, from the second Sunday of March;
the rule in `socialscope.arctic`, which the panel pull uses). The pull is made on the Thursday after it ends,
07:30, by the task "socialscope reddit weekly".

- Checked Nov 30 on the two newest pulls, times only: Nov 10-16 runs from 00:00:10 EST Tuesday to 23:59:56 EST
  Monday and Nov 17-23 from 00:00:01 to 23:59:57 EST, with no record outside. So the data's edges are the edges
  written here.
- Every window uses these same edges: the week, "listed before the week" and "listed during the week". A record
  or a listing is placed by its own created_utc, never by which file it is in or how that file was cut.
- The completeness step prints each week's edges and the pull's first and last record. A record outside the edges
  fails the step, so a pull cut on any other boundary stops the week before anything is read.
- The two weeks a year with a clock change are 167 or 169 hours long. They are run like any other week.

## What runs, and when

The task "socialscope botcheck weekly" starts `scripts/weekly_botcheck/weekly.py` on Friday, Saturday and Sunday at
06:00. A start with nothing to do ends at once. Each start works through every week that still has a step open,
oldest week first. Every step is done once and recorded; a stopped run continues at the next start.

**Part 1, the Friday after the pull (day 10 after the week starts):**
1. **Completeness.** All 36 files present as zips that pass their CRC check, no unfinished file, no record outside
   the week, no hour without a comment. If not, the week waits for the next start. Nothing else is read first.
2. **Known bots.** Accounts with a Bot Bouncer "banned" listing created before the week's start (00:00 ET). A
   listing counts as banned if any pull saw it banned. The pulls must cover every day up to the cutoff, and one
   pull made on or after the cutoff must hold the day before it.
3. **Shortlist.** `screen.shortlist` with its defaults (rules new, ai_style, ai_lite, downvoted; up to 300 by rule
   strength; 300 random controls, seed 7), plus every known bot active that week.
4. **Histories.** Each account's history across Reddit, newest first, up to 1,000 posts and 1,000 comments, ending
   with the week (end date the next Tuesday, Eastern, exclusive).
5. **Score.** The frozen v7.1 full model as the public lookup runs it (`socialscope/lookup_core.py`,
   `site/public/lookup/model.json`, sha256 `ed30f5b1a21a67b74ef0c96a1e20267e0b90117a50f3fbb385882a9ec449335d`),
   anchored at each account's last item, run twice and compared. Lines: strict 0.4828, 2% line 0.2525, 5% line
   0.0632. Gate: strict line and a solicitation sign.

**Part 2, a week later (the first start on or after day 13, in practice the next Friday):**
6. **The week's listings.** r/BotBouncer posts created in the week are pulled into `reddit_pulls/bb_botcheck/`. By
   then the newest listing of the week is 7 days old.
7. **Later bots.** Accounts whose first listing of any kind was created in the week and that have a banned
   listing. Those active in the week and not already in a group get the same history pull and the same score.
8. **Verdicts and results.** Every prediction below is scored and the results file is written.

Each step is the same code for every week (`run_week.py`, `score_week.py`). The task runs under the job watchdog
with a time budget and stops between pages when the budget is used up or a shutdown is announced.

## What is frozen

- The steps above, the model file (checked by its sha256 before every run), the lines, the gate.
- The shortlist rules, sizes and seed. The history cap and end date.
- The predictions and their scoring rules, below. `weekly-botcheck-predictions.json` is the same table in the
  form the scorer reads; if the two ever disagree, this file wins and the difference is reported.
- A week is scored against the predictions as they stood when its run started. The run records the commit and
  sha256 of this file and of the spec, and refuses to go on if the spec changes afterwards.
- The code refuses to run a week unless this file and the spec are committed with no uncommitted change.

**Changing anything** takes a dated addendum at the end of this file, committed first, and applies only to weeks
whose run has not started. A new model (v8, if it passes its bar in `v8-predictions.md`) is such a change.

## Standing predictions

Each week is scored on all of these. "Nov 10-16" is the only week read when this was written.

| # | Prediction | Confidence | Nov 10-16 |
|---|---|---|---|
| S1 | 8-22 known bots are active per 10,000 authors. | medium | 13.6 |
| S2 | 2-20 later bots (first listed during the week) were active that week. | medium-low | 8 |
| S3 | v7.1 flags 12-32% of the known bots at the strict line. | medium | 20.7% |
| S4 | v7.1 flags 1.0-4.5% of the random controls at the strict line. | medium | 2.7% |
| S5 | The gate flags at most 2.0% of controls and 10-30% of known bots. | medium | 1.0%, 19.5% |
| S6 | The shortlist is flagged at the strict line 3-10% of the time, and 1.0 to 3.5 times as often as controls. | medium-low | 6.0%, 2.25 times |
| S7 | 0-4 shortlisted, unlisted accounts pass the gate. | medium | 1 |
| S8 | 60-90% of the known bots are a year old or more, and their median age is 4 years or more. | medium | 77%, about 7.5 years |
| S9 | v7.1 flags 10-35% of the known bots that are a year old or more at the strict line. | medium-low | not measured |
| S10 | The known bots flagged at the strict line are older (median age) than the known bots not flagged. | medium-low | about 8.5 against 6.4 years |
| S11 | v7.1 flags 10-50% of the later bots at the strict line. | low | not measured |
| S12 | At most 1 later bot is in the shortlist. | medium | 0 |
| P1 | Pooled over the weeks from Nov 24-30 on: v7.1 flags 10-40% of the later bots at the strict line. | medium-low | not measured |

The ranges are the Nov 17 check's. If the Nov 17 results are in before this file is committed, the ranges may be
changed once, here, with the reason; after the commit only an addendum can change them.

## Scoring

- Every lowest and highest value counts as inside the range. Rates are counts divided, not rounded first.
- Each group is the accounts in it that were scored. An account with no finished history or no items is left out
  of the rate and counted in the results.
- A part is **unscorable** when its group is too small: under 30 known bots (S3, S5, S8), under 20 aged known bots
  (S9), under 250 controls or shortlisted accounts (S4, S5, S6), under 5 later bots (S11); when the controls have
  no strict flag (the ratio in S6); or when no known bot, or every known bot, is flagged (S10).
- S5, S6 and S8 have two parts. Both hit: **hit**. One hit: **partial**. Neither: **miss**. An unscorable part is
  set aside and the other part decides.
- A prediction whose numbers are not in yet is **deferred** and shown that way in the results file.
- **P1** adds the later bots over every week from Nov 24-30 on, in week order. It is scored once, in the first
  week where the total scored reaches 20, and only when no earlier week is still waiting for its later bots.
- Rates get 95% Wilson intervals.
- A verdict, once written, is never changed. A later run only fills in deferred ones. Misses stay in the file and
  in the count at its top ("N of M scored predictions hit").

## What is published

- `docs/botchecks/<Tuesday>-results.md`: counts, rates, intervals, verdicts. Aggregates only.
- The scorer writes it into the week's private folder under `public/` (counts only). A session copies it into the
  repo and commits it. The task never commits or pushes.
- Usernames stay in `~/socialscope_data/weekly_botcheck/<Tuesday>/` and are never committed.
- Review candidates go to the existing review queue (`scripts/botfinds`, Path 1). Only the owner submits. Nothing
  is published about an account unless Bot Bouncer bans it.

## Living with the second forward test

The second forward test (`forward-test-2-predictions.md`) counts Bot Bouncer bans of 2,100 drawn accounts from Dec
1 to Dec 31, 2026, read after Dec 31, with a longer window to Feb 28, 2027. Neither study may leak into the other.

**The lock.** `scripts/weekly_botcheck/wbc.py` (`Guard`) is the only code here that opens a Bot Bouncer file.
- Listings created Dec 1-31, 2026 are not read until Jan 1, 2027 has come **and** `docs/forward-test-2-results.md`
  is committed. A record in that window is dropped on its date alone. A pull file whose name covers any December
  day is not opened at all. The week's own listings pull (step 6) is not made while the week is locked.
- The same lock holds listings of Nov 3-30 until Dec 1 and the first test's results file.
- From Jan 1 to Feb 28, 2027 the listings of the 2,100 drawn accounts are dropped before anything is counted, until
  Mar 1, 2027. Everyone else's are read as usual. So no weekly number can show whether a drawn account was banned.

**What that does to December weeks.**
- Known bots: for a week that starts after Dec 1, the cutoff is Dec 1, not the week's start. Bots first listed in
  December are not known bots that week. The results file states the cutoff.
- "Unlisted" in S7 means no listing that could be read at the time.
- S2, S11, S12 and P1 are deferred for the weeks Dec 1-7 through Dec 22-28, and are scored on the first start after
  the lock opens (early January). The Dec 29-Jan 4 week waits the same way.
- Everything else is scored on time.

**Drawn accounts in a weekly check.**
- They are shortlisted, used as controls and scored like any other account. The score here reads only the
  account's history up to the week's end. The frozen forward-test score is not read or changed.
- A drawn account that passes the gate is counted in S7 but **held out of the review queue** until Jan 1, 2027, so
  this check cannot cause a ban the forward test would count. The held count is in the results file.
- Nothing published joins membership in the draw with a listing.

If the list of drawn accounts is missing, the check stops. The Monday "botfinds weekly" job is separate: it pulls
recent r/BotBouncer posts for the owner's own submissions. Since Nov 30, 2026 its tracker update
(`scripts/botfinds/weekly_check.py`) reads those pulls only through the same `Guard`, so it is held by the same lock.
