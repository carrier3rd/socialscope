# Small-tests development notes

Development checks on reference data (old months or other platforms). Nothing here is a prediction or a result;
each check only decides whether a ledger test (docs/small-tests-ledger.md) is worth carrying forward. Aggregate
numbers only.

## Dec 5 2026: ST-01 timing rhythm vs a court-confirmed paid human operation
Data: Keller, Schoch, Stier, Yang (2020) replication archive (OSF tpa6u): 194,190 tweets from 813 accounts that
South Korean court records tie to the 2012 intelligence-service campaign, Jun 1 2012 - Jan 1 2013. Also 960,711
tweets from 780 "suspect" accounts the authors found by co-tweeting (circular for timing, shown for contrast only).
Script: scripts/small_tests/rhythm_reference.py (local time = UTC+9; the authors' own code shifts by 8 hours, so
the hour profile may be off by one; it does not change the shares below by much). Synthetic check first: 500
random-time accounts, 0 flagged on second-of-minute; 50 accounts posting every 10 minutes, all 50 flagged.

| | court-confirmed (813) | suspects (780, circular) | even spread |
|---|---|---|---|
| posts 09:00-17:59 local | 60.0% | 54.5% | 37.5% |
| posts on Sat/Sun | 19.3% | 22.2% | 28.6% |
| accounts flagged, second-of-minute (Zhang & Paxson, >= 30 posts) | 2 of 708 | 231 of 611 | ~1.4 of 708 by chance |
| accounts flagged, minute-of-hour | 51 of 708 | 273 of 611 | |
| posts in the same second as another account in the group | 47.6% | 65.1% | 6.7% * |

\* Baseline: each post's second re-drawn at random within its own minute (keeps which minute every account was
active, so it is generous); three draws gave 6.6-6.8%.

What it says for the ledger:
- **The paid side of ST-01 has support.** The confirmed operation is a weekday office job: busiest 11:00-17:00,
  weekends a third quieter than an even spread.
- **The bot side of ST-01 does not misfire on these paid humans.** Second-of-minute flags 2 of 708 accounts, about
  what chance gives. So for bucketing, "flagged on seconds" is evidence for bot, not paid.
- **The strongest signal was not in the plan:** nearly half of the confirmed accounts' posts land in the same second
  as another confirmed account's post, 7 times the baseline. People do not type in the same second; this points to
  one operator or tool posting from several accounts. Proposed as a new ledger row (ST-13, same-second co-posting,
  tags paid and bot), to be checked on Reddit, where Arctic Shift times are whole seconds too.
- Minute-of-hour flags 7% of confirmed accounts: scheduled posting, as Zhang & Paxson found for scheduled humans.
  Not a bot sign on its own.
Limits: one operation, one country, 2012, Twitter.

## Dec 5 2026: ST-13 same-second co-posting, Reddit baseline
Data: weekly comment pulls for Sep 8-14 and Sep 22-28 2026 (development weeks already read; 18 subreddits each),
each subreddit-week's commenters taken as one group. "[deleted]" and AutoModerator left out. Script:
scripts/small_tests/same_second_baseline.py; baseline as in the Keller check (seconds re-drawn within the minute,
3 draws).
- Ratio observed / baseline in the 36 subreddit-weeks: median about 1.0; groups over 5,000 comments all within
  0.94-1.05. Small groups vary more (0.7-1.55; one of about 1,000 comments at 2.4, from 8 comments vs 3 expected).
- Both weeks pooled into one group of ~45,000-50,000 accounts: 0.99 and 1.00.
- The raw share means nothing on its own (14% in the busiest subreddit, 0% in a quiet one); only the ratio is
  comparable. Keller's confirmed campaign: ratio ~7.1.
What it says: ordinary Reddit groups show no same-second excess, so a 7x excess would stand out. Not yet shown:
that the measure finds a small operation hidden inside a large group (at subreddit level it would be diluted);
that needs a pair- or account-level version and a planted-campaign check. Bot Bouncer-listed accounts not yet tested.

## Dec 5 2026: ST-04 few hubs, Kumar 2018 link network (code check)
Data: SNAP soc-redditHyperlinks (Jan 2014 - Apr 2017), each link labelled hostile (-1) or not by the authors' model.
Share of links started by the top 1% of source subreddits (by count of that kind of link):

| | hostile links | other links |
|---|---|---|
| links in post bodies (21,070 hostile of 286,561) | 64.2% | 36.9% |
| links in post titles (61,140 hostile of 571,927) | 80.1% | 50.5% |

The paper's 74% (top 1% of sources start 74% of hostile mobilizations) falls between the two; it counts
mobilizations, not links, so an exact match is not expected. All linking is concentrated, but hostile linking much
more so; the friendly links are the control any few-hubs test needs. Next: the same measure on 2026 cross-links.

## Dec 5 2026: ST-13 pair and cluster level, planted operations
Script: scripts/small_tests/same_second_pairs.py. Background: each September week pooled (about 270,000 and 244,000
comments, ~50,000 accounts). Planted operations added to it: synthetic accounts posting in the same second as each
other on weekday office-hours "events" (2-4 accounts per event), plus as many solo comments at random times, so about
half their comments are co-posted, as in the Keller campaign. Three seeds each.
Three versions were tried, in this order, on the same planted scenarios. Choosing v3 after seeing v1 and v2 fail is a
development choice; only a fresh month can test it.
- v1 pairs: a pair is flagged with >= 3 shared seconds, Poisson tail below 0.01 / pairs. Missed most planted
  accounts: in one week a given pair of operation accounts rarely shares 3 seconds.
- v2 accounts: an account's shared seconds with anyone vs chance. Caught nothing: in a pooled week ~27 comments land
  each minute, so any account shares a second with someone about a third of the time.
- v3 clusters: keep a pair when its shared seconds are unlikely by chance (Poisson tail < 0.001, no correction), then
  keep only accounts with at least 3 such partners inside the group (3-core).

| planted operation (one week) | v1 | v2 | v3 caught | real accounts flagged (v3) |
|---|---|---|---|---|
| 10 accounts, 30 events | 0-40% | 0% | **90-100%** | 0 |
| 30 accounts, 80 events | 0-7% | 0% | **47-57%** | 0 |
| 10 accounts, 10 events | 0% | 0% | 0% | 0 |
| 30 accounts, 80 events, +-5 s jitter | 0% | 0% | 0% | 0 |

Real comments alone, both weeks: v1, v2, v3 flag 0 accounts; with seconds re-drawn, also 0. Results were identical
in both weeks because no real account entered any planted group.
What it says: v3 finds a small, busy, exact-second operation inside a week of ~50,000 accounts with no false
flags. It misses sparse operations (10 events a week) and is beaten by a few seconds of random delay. So it fits
tool-driven operations of the Keller kind, not careful ones. Zero real flags means either none of these 18
subreddits had such an operation in those weeks, or one is beyond this test. Next: a month-long window (more
events per pair) and a jitter-tolerant version, which needs its own baseline.

## Dec 5 2026: ST-13 month window (three weeks pooled)
Same script, now taking several weeks: Aug 18, Sep 8 and Sep 22 2026 pooled (780,745 comments, 97,308 accounts; Aug
25 left out, most of its files were cut short). Events per week as before, times three; planted times drawn from
real comment times so nothing lands in the gaps between weeks. The weeks are not adjacent, so this stands in for a
month rather than being one.

| planted operation (events over three weeks) | v1 pairs | v3 clusters | real accounts flagged (v3) |
|---|---|---|---|
| 10 accounts, 90 events | 100% | **100%** | 0 |
| 30 accounts, 240 events | 33-67% | **100%** | 0 |
| 10 accounts, 30 events (sparse) | 0-60% | **90-100%** | 0 |
| 30 accounts, 240 events, +-5 s jitter | 0% | 0% | 0 |

Real comments alone: 0 accounts flagged by any version; with seconds re-drawn, 0.
What it says: over about a month, v3 finds every exact-second planted operation tried, including the sparse one
missed in a single week, with no false flags among ~97,000 real accounts. Jitter of a few seconds still beats it.
Run time about 2 minutes on the PC.

## Dec 5 2026: ST-13 v4, +-5 s window (failed; cause found)
Script: scripts/small_tests/same_window_pairs.py, same three weeks and planted scenarios plus +-10 s and +-30 s
jitter. With W = 5: 10 accounts / 90 events caught 90-100%, but every other scenario 0%, including exact-second
ones v3 catches; real accounts flagged 0. The +-10 s run was stopped part way (same cause).
Cause: chance is computed given the minutes each account was active. A co-posting event itself puts the two
accounts in the same minute, so with a 5 s window chance already explains about 11 of 60 seconds of it; a pair
needs many more shared events before it is surprising. Exact-second matching (1 of 60) did not have this problem.
Next: condition chance on the hour (or a longer block) instead of the minute, and check the real-comment flags
carefully, since fast reply chains in live threads could then look surprising.
