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
