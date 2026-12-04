# Bot check of the Nov 17-23 week: design and predictions

Drafted Nov 30, 2026. Committed after the first forward test was scored (`forward-test-results.md`) and before the
shortlist was built or any history pulled; the commit's own time is the record. Up to the commit, the week's pull
was only checked for completeness (file counts, duplicates, hourly gaps, deleted share); no account, flag or score
was read, and no Bot Bouncer listing dated Nov 3 or later was opened. Never edit; addenda go at the end. Results go
in `nov17-botcheck-results.md`.

This is the second weekly bot check. The first (`nov10-botcheck-predictions.md`, `nov10-botcheck-results.md`)
hit 3 of 8. The design below is the same wherever that check worked. Each change is listed with its reason, and
every reason comes from the Nov 10 results.

## Completeness check (Nov 30, counts only)

All 36 files (18 subs, posts and comments) are there and pass their CRC check. 13,166 posts and 445,051 comments.
No duplicate ids, no record outside the week, no hour of the week without a comment. The author field is
"[deleted]" on 0.38% of comments and on 1 post. The week's author count, 78,717, was already published in
`forward-test-2-predictions.md`, so it is not a prediction here.

**The week's edges, as the data has them.** The first record is Nov 17, 00:00:01 EST and the last is Nov 23,
23:59:57 EST; 3,433 records fall in the first hour and 2,488 in the last. So the pull holds exactly Tuesday Nov 17
00:00 to Tuesday Nov 24 00:00 Eastern Standard Time (05:00 UTC both days). The panel pull takes its day edges from
`socialscope.arctic`, which uses the Eastern offset of the date. (`scripts/reddit_pull.py`, a different script, uses
a fixed UTC-4 unless told otherwise; the panel pull does not go through it.)

## Design (frozen)

- **Data:** all posts and comments in the 18 panel subs, Nov 17-23, 2026 (Eastern days), pulled Nov 26.
- **Every time window here uses the same edges:** 00:00 Eastern Standard Time (05:00 UTC). "The week" is created_utc
  from 1794891600 (Nov 17 00:00 EST) up to, not including, 1795496400 (Nov 24 00:00 EST). "Before Nov 17" for a
  listing means created_utc below 1794891600. "Nov 17-23" for a listing means the same two numbers as the week.
  "Before Dec 1" means below 1796101200. A listing is placed by its own created_utc, never by which pull file it
  is in or how that file was cut.
- **Known bots:** accounts with a Bot Bouncer "banned" listing created before Nov 17, 2026 00:00 ET, in any
  r/BotBouncer pull on the server. A listing counts as banned if any pull saw it banned. **Later bots:** accounts
  whose first listing of any kind was created Nov 17-23 (Eastern) and that have a banned listing.
- **Stage 1:** `screen.shortlist` with its defaults (rules new, ai_style, ai_lite, downvoted; up to 300 shortlisted
  by rule strength; a random control group of the same size, seed 7), plus every known bot active that week.
- **Stage 2:** each account's history across Reddit, newest first, up to 1,000 posts and 1,000 comments, ending
  Nov 23 (pull end date Nov 24, Eastern, exclusive). Every account is scored at its last item in that pull.
- **Score:** the frozen v7.1 full model exactly as the public lookup runs it (`socialscope/lookup_core.py`,
  `site/public/lookup/model.json`, sha256 `ed30f5b1a21a67b74ef0c96a1e20267e0b90117a50f3fbb385882a9ec449335d`), with
  its lines: strict 0.4828 (1% target), 2% line 0.2525, 5% line 0.0632. "Flagged" means at or above the line.
- **Gate:** "strict + solicitation" = at or above the strict line and a solicitation sign (`solicit_handle` or
  `solicit_broad`), as on the lookup page.
- **Later bots are scored too (new):** once the week's listings are read, every later bot active that week that
  is not already in a group gets the same history pull (ending Nov 23) and the same score.
- **Account age:** the account's age at its last item, as the lookup computes it. "A year old or more" means 365
  days or more.
- **Review:** shortlisted accounts with no Bot Bouncer listing of any kind that pass the gate go to the existing
  review queue (`scripts/botfinds`, Path 1): two separate reads, and only the owner submits. Nothing is published
  unless Bot Bouncer bans the account.
- **Code:** `scripts/weekly_botcheck/run_week.py 2026-11-17 --spec docs/nov17-botcheck-predictions.json`, then
  `score_week.py` with the same arguments. Both refuse to run unless this file and the spec are committed. The
  spec (`nov17-botcheck-predictions.json`) is the predictions table below in a form the scorer reads; if the two
  ever disagree, this file wins and the difference is reported.
- **Privacy:** usernames stay in `~/socialscope_data/weekly_botcheck/2026-11-17/` (never committed). This repo gets
  aggregates only.

### The second forward test

Its cohort was drawn from this same week, so about 2-3% of any random group here is in its draw.
- The check reads no Bot Bouncer listing dated Dec 1, 2026 or later. The code drops such a record on its date alone
  and does not open a pull file that holds a December day.
- An account in the draw is scored here like any other. Its score here ends Nov 23; its frozen score in that test
  ends Nov 27 and is not touched or read.
- An account in the draw that passes the gate is counted in prediction 7 but is **held out of the review queue**
  until Jan 1, 2027, so this check cannot cause a ban that the forward test would then count.
- Nothing published joins an account's membership in the draw with any listing.

## What changed since the Nov 10 check, and why

| Change | Reason, from `nov10-botcheck-results.md` |
|---|---|
| Ranges are set from the Nov 10 numbers, not from the repull test. | Predictions 2, 4, 6, 7 and 8 missed because the repull test's rates did not carry over to a live week. |
| Later bots are pulled and scored. | None of the 8 later bots was in the shortlist or the controls, so the check said nothing about bots found after the week. |
| Known bots are split by account age, with predictions 8-10. | The results' lead: the known bots were old accounts (median about 7.5 years, 77% older than a year), and the ones caught were older than the ones missed. That was read after scoring; here it is predicted first. |
| No author-count prediction. | The count for this week is already published. |
| One known-bot list, cut at Nov 17 00:00 ET, feeds both the shortlist and the counts. | Nov 10 reported 83 known bots active but 82 in the group; the two steps built their lists separately (one cut at midnight UTC, one at midnight Eastern). |
| Verdicts can be partial or unscorable, with a smallest group size written down. | Nov 10's prediction 6 had two parts and one held. |

Not changed: the model, the lines, the gate, the shortlist rules and sizes, the seed, the history cap and end
date, the review path. Not used: scoring only the items after a takeover break. The Nov 10 results proposed it,
and it is part of the v8 test (`v8-predictions.md`); v7.1 stays the model here because it is the one live on the
lookup page.

## Predictions

| # | Prediction | Confidence | Nov 10-16 |
|---|---|---|---|
| 1 | 75-150 known bots (listed before Nov 17) were active in the 18 subs that week. | medium | 83 |
| 2 | 3-20 later bots (first listed Nov 17-23) were active that week. | medium-low | 8 |
| 3 | v7.1 flags 12-32% of the known bots at the strict line. | medium | 20.7% |
| 4 | v7.1 flags 1.0-4.5% of the random controls at the strict line. | medium | 2.7% |
| 5 | The gate flags at most 2.0% of controls and 10-30% of known bots. | medium | 1.0%, 19.5% |
| 6 | The shortlist is flagged at the strict line 3-10% of the time, and 1.0 to 3.5 times as often as controls. | medium-low | 6.0%, 2.25 times |
| 7 | 0-4 shortlisted, unlisted accounts pass the gate. | medium | 1 |
| 8 | 60-90% of the known bots are a year old or more, and their median age is 4 years or more. | medium | 77%, about 7.5 years |
| 9 | v7.1 flags 10-35% of the known bots that are a year old or more at the strict line. | medium-low | not measured |
| 10 | The known bots flagged at the strict line are older (median age) than the known bots not flagged. | medium-low | about 8.5 against 6.4 years |
| 11 | v7.1 flags 10-50% of the later bots at the strict line. | low | not measured |
| 12 | At most 1 later bot is in the shortlist. | medium | 0 |

## Scoring

- Every lowest and highest value counts as inside the range. Rates are counts divided, not rounded first.
- Known bots, controls and shortlist are the accounts in each group that were scored. An account with no finished
  history or no items is left out of the rate and counted in the results.
- A part is **unscorable** when its group is too small: under 30 known bots (predictions 3, 5, 8), under 20 aged
  known bots (9), under 250 controls or shortlisted accounts (4, 5, 6), under 5 later bots (11); when the controls
  have no strict flag (the ratio in 6); or when no known bot, or every known bot, is flagged (10).
- Predictions 5, 6 and 8 have two parts. Both hit: **hit**. One hit: **partial**. Neither: **miss**. An unscorable
  part is set aside and the other part decides.
- "Unlisted" in prediction 7 means no Bot Bouncer listing of any kind created before Dec 1, 2026.
- Rates get 95% Wilson intervals. Misses are reported.
- Predictions 2, 11 and 12 need the week's listings. They are read on or after Dec 1 in a pull of Nov 17-23
  listings made that day or later.
