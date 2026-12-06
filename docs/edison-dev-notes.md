# Edison development notes

**Name (Dec 5 2026, owner):** this program is **Edison** (was "small tests"): Edison tried thousands of filaments and kept
the one that worked; Theranos named its machine Edison. Test IDs stay ST-nn; code stays in scripts/small_tests/ and
data in socialscope_data\small_tests\ so existing paths keep working.

Development checks on reference data (old months or other platforms). Nothing here is a prediction or a result;
each check only decides whether a ledger test (docs/edison-ledger.md) is worth carrying forward. Aggregate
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

## Dec 5 2026: ST-13 v4b, chance per hour (recall fixed; false-alarm floor too high)
Script: scripts/small_tests/same_window_hour.py. Same count as v4 (comment pairs within +-W s), but chance assumes
each comment's second is uniform within its clock hour, not its minute. Same three dev weeks (Aug 18, Sep 8,
Sep 22; nothing from November), same planted scenarios, 3 seeds each. Besides real comments as they are, two chance
checks: seconds re-drawn within the minute (keeps minute bunching) and within the hour (the model's own null).

| | W = 10 s | W = 30 s |
|---|---|---|
| real accounts flagged | 31 (groups 8, 8, 6, 5, 4) | 5,423 (one group of 5,413) |
| seconds re-drawn in minute | 36 | 7,300 |
| seconds re-drawn in hour (null) | **123** | 4,142 |
| 10 accounts, 90 events | 100% | 100% |
| 30 accounts, 240 events | 100% | 97-100% |
| 10 accounts, 30 events (sparse) | 90-100% | 70-100% |
| 30 accounts, +-5 s jitter | 97-100% | 93-100% |
| 30 accounts, +-10 s jitter | 83-100% | 97-100% |
| 30 accounts, +-30 s jitter | 0% | 87-97% |

What it says:
- The v4 failure is fixed: with chance per hour every planted operation is found, sparse and jittered ones
  included (W = 10 for jitter up to +-10 s, W = 30 for +-30 s). Planted groups stay separate from real groups.
- But the test is not calibrated. Under its own null (seconds uniform in the hour) W = 10 still flags 123 accounts,
  more than real data (31) and about the same as the minute re-draw (36). So the 31 real flags are what chance and
  ordinary bunching produce, not evidence of coordination. The edge cut (P < 0.001 per pair) is not corrected for
  ~3.7 million pairs, and a 3-core forms among the busiest accounts by chance.
- W = 30 is unusable as is: thousands of real accounts in one big group under every version.
- Real comments within 10 s of each other were mostly in different subreddit files (14% same file), median gap 5 s.
Next (v4c): set the edge cut so the hour null flags 0 (per-pair correction, or a cut taken from the null run), then
check that planted recall survives. Run time ~25 min (W = 10) and ~50 min (W = 30) on the PC.

## Dec 5 2026: ST-13 v4c, at least 3 co-postings per pair + cut chosen on shuffled data (W = 10)
Script: scripts/small_tests/same_window_calib.py (rule committed in 8998c36 before the run). Same three dev weeks
and planted scenarios as v4b. A pair counts only with >= 3 comment pairs within 10 s; the per-pair cut is the
loosest value in a fixed grid (1e-3 down to 1e-20) at which six shuffled copies of the real data (seconds re-drawn
within the minute, seeds 1-3, and within the hour, seeds 1-3) all flag 0 accounts.

Chosen cut: 1e-3, the loosest value in the grid. Every shuffled copy flags 0 at every cut in the grid; the 3-co-posting
minimum alone removed v4b's chance groups (123 accounts in its hour null). Since the grid stopped at 1e-3, a looser
cut was never tried.

| at cut 1e-3 | seed 1 | seed 2 | seed 3 |
|---|---|---|---|
| shuffled copies (6), accounts flagged | 0 | 0 | 0 |
| real comments, accounts flagged | 0 | | |
| 10 accounts, 90 events | 100% | 100% | 100% |
| 30 accounts, 240 events | 97% | 97% | 100% |
| 10 accounts, 30 events (sparse) | 0% | 0% | 100% |
| 30 accounts, +-5 s jitter | 80% | 100% | 100% |
| 30 accounts, +-10 s jitter | 73% | 93% | 87% |
| 30 accounts, +-30 s jitter | 0% | 0% | 0% |
No planted run flags any real account.

What it says:
- On these dev weeks v4c is clean: 0 real accounts and 0 in any shuffled copy, while still finding busy planted
  operations, exact or with up to +-10 s of delay. That is what v3 (exact second only) could not do.
- The sparse operation is now hit or miss (1 of 3 seeds): with ~3 co-postings per pair over three weeks, many of its
  pairs fall under the 3 minimum. v3 found it 90-100% when the times were exact.
- +-30 s delay beats it (not tried at W = 30; v4b showed that window floods with real accounts).
- Stricter cuts only cost recall (from 1e-5 the medium operations start to drop), so 1e-3 is also the useful cut.
- Caveat: six shuffled copies with 0 flags bound the false-alarm rate only loosely, and the minimum and the cut were
  chosen on these weeks. The fair check is a frozen rule run once on a fresh month (Edison ledger, open item).
Run time about 35 min on the PC; pair tables (integer ids only, no usernames) in
C:\Users\pc-user\socialscope_data\small_tests\st13_v4c_w10.

## Dec 5 2026: ST-04 few hubs on September 2026 links (does not hold; parked)
Script: scripts/small_tests/st04_hubs.py (measures fixed in 3b87bbf before the run; one fix during the run: wave
rows without a label are skipped). Data: the Fault Line (wave attribution) September 2026 run on the server, no new
pass. Unit: links, one per (source subreddit, target thread).
- Wave-starting links: 1,463 link-traced waves; 1,378 whose earliest link came from another subreddit (85 same-
  subreddit dropped), from 1,158 different source subreddits.
- Ordinary links: 1,511,814 cross-subreddit links to threads with >= 5 comments in the month (not wave threads),
  from 170,580 source subreddits (46.8 million link rows read).

| | wave-starting | ordinary |
|---|---|---|
| A. share from the group's own top 1% of sources (Kumar's form) | 3.0% | 28.5% |
| B. same, ordinary drawn at the wave group's size (1,000 draws) | 3.0% | 3.4% (95% of draws 2.8-4.1%) |
| C. share from the 1,706 busiest linking subreddits | 25.0% | 28.5% |

What it says: A's gap is only group size (a small group spread over many sources always looks less concentrated).
Size-matched (B) and with a fixed hub list (C), links that start waves are no more concentrated than ordinary
links, slightly less if anything. Kumar's result is not a size effect (his hostile group was the smaller one and
still more concentrated). Limits: Kumar's links were labelled hostile; Fault Line waves are any outsider burst, most
on threads with no listed name. Parked, not killed: it can come back only with a hostility label on waves (see
ST-09). Aggregate result: C:\Users\pc-user\socialscope_data\small_tests\st04_hubs_2026-09.json (server copy beside
the script in the server's socialscope_data\small_tests).

## Dec 5 2026: ST-01 timing rhythm, account level, Reddit dev weeks with planted accounts
Script: scripts/small_tests/st01_rhythm.py (flags and scenarios fixed in 55f6e9a before the full run; one planting
fix before it, after a one-subreddit smoke test: the Keller-like accounts' off-hours were moved to waking hours).
Unit: comments. Aug 18, Sep 8, Sep 22 weeks pooled: 97,308 accounts, 4,307 with >= 30 comments (1,969 with >= 60,
1,093 with >= 100). Planted: 20 accounts per scenario, comment counts drawn from the real eligible accounts, 3 seeds.
Recall below is over all 20 planted accounts, so it includes those too small for a flag's minimum.

| flag | real accounts flagged | chance check | sched_exact | sched_quarter | no_sleep | office_strict | office_keller |
|---|---|---|---|---|---|---|---|
| SEC second-of-minute | 12 | 10 (seconds re-drawn) | **100%** | 0% | 0% | 0% | 0% |
| MIN minute-of-hour | 64 | 7 (minutes re-drawn); 45-50 (whole sessions shifted) | 0-5% | **85-100%** | 0% | 0% | 0% |
| SLEEP no 4-hour gap | 409 of 1,093 | none | 20-35% | 20-25% | 15-25% | 0% | 0% |
| OFFICE >= 85% weekday 9-18 | 90 of 1,969 | none | 0% | 0% | 0% | 45-65% | **0%** |

What it says:
- **SEC works and finds nothing real**: schedulers are caught 100%; real accounts are at chance (12 vs 10). These
  subreddits' active commenters show no second-level scheduling in these weeks.
- **MIN works on schedulers, but its chance check was too clean.** Re-drawing each minute breaks up ordinary
  bursts of commenting; shifting whole sessions (split at 30-minute gaps) still gives 45-50 flags, so most of the
  64 real flags are bursty humans. Peak minutes are spread evenly over the hour (no :00 pile-up). One real account
  has over 30% of its comments in a single minute of the hour: a private lead at most. MIN needs the session null.
- **SLEEP fails both ways**: 37% of heavy real commenters fill every hour of the day at some point in three weeks,
  and the planted 24/7 accounts are mostly too small to qualify. Killed as built; a per-day version (typical
  day's longest gap) could replace it.
- **OFFICE misses realistic paid accounts, as expected**: 0% of the Keller-like accounts (60% office hours), while
  4.6% of ordinary accounts pass the strict bar. Office rhythm only works for groups (a cluster's pooled profile
  against its subreddits'), not one account at a time.
Run time 23 s on the PC. Output C:\Users\pc-user\socialscope_data\small_tests\st01_rhythm_3wk.{json,log}.

## Dec 5 2026: ST-01 MIN2, minute-of-hour against session-shifted copies
Script: scripts/small_tests/st01_min_session.py (rule in 80f12d0 before the run). An account is flagged only if the
plain minute test flags it as clumped AND its clumping beats all 999 copies of itself with each comment session
(gaps <= 30 min) shifted as a whole. Same three dev weeks, 4,307 accounts with >= 30 comments.

| | plain MIN (clumped side) | MIN2 |
|---|---|---|
| real accounts | 61 | 7 |
| minutes re-drawn (chance) | | 3 |
| whole sessions shifted once (chance) | | 2 |
| planted quarter-hour posters (3 seeds) | 85-100% | 65-85% |
| planted runs every 15 min (the blind spot) | 65-75% | 50-55% |

What it says: MIN2 removes the bursty-human flags (61 -> 7, against 2-3 by chance), so real accounts show little or
no minute-of-hour scheduling. The price is about 20 points of recall on schedulers; runs every 15 minutes are still
caught half the time because separate runs land on the same quarter hours. MIN2 replaces MIN in ST-01.

## Dec 5 2026: ST-02 co-reply, cluster level, with planted operations and the group office check
Script: scripts/small_tests/st02_coreply.py (rules in 5b738ff before the run). Unit: comments replying to a
comment (521,036 of 780,745 comments; 97,308 accounts), same three dev weeks. Co-reply = two accounts reply to the
same comment within 10 minutes; a pair needs >= 3 such comments; chance from each thread's own co-reply rate; cut
chosen on three copies with reply authors shuffled inside each thread (rule as in ST-13 v4c).

Chosen cut: 1e-3 (shuffled copies flag 0 at every cut in the grid).

| at cut 1e-3 | seed 1 | seed 2 | seed 3 |
|---|---|---|---|
| shuffled copies, accounts flagged | 0 | 0 | 0 |
| real comments, accounts flagged | 33 (one group) | | |
| 10 accounts, 90 events | 100% | 100% | 100% |
| 30 accounts, 240 events | 90% | 97% | 93% |
| 10 accounts, 30 events (sparse) | 80% | 60% | 0% |
| 30 accounts, replies spread over 30 min (blind spot) | 0% | 0% | 0% |
| 30 accounts, office hours | 93% | 97% | 93% |

The real group, aggregate only: 33 accounts, a median of 651 comments each in three weeks; all 1,553 of their
co-replies are in r/neoliberal, over 27 threads of about 9,000-11,000 comments each (the daily discussion threads).
It is a social circle of megathread regulars who answer each other every day, not an operation. The shuffled copies
cannot produce it because shuffling authors breaks who-talks-to-whom; real chat threads have that structure.
At a cut of 1e-4 it disappears and planted recall barely moves, but picking the cut after seeing real data would be
tuning on it; the rule picked 1e-3.

Group office check (pooled weekday 09:00-17:59 share at the best time zone, against 1,000 random real groups of the
same size): planted office-hours groups 0.54-0.56, at or below 1-2% of random groups; planted organic groups
0.37-0.50 (23-95% of random groups at or above); the real megathread group 0.44 (46%). So the group-level office
check separates a paid-style group from organic ones, as ST-01 at account level could not.

What it says:
- Co-reply finds planted operations that reply within 10 minutes, busy or medium, organic or office-hours timing.
  Sparse ones are hit or miss; slow ones (replies spread over half an hour) are missed.
- Its false flags are chat-thread cliques. v2 needs a rule that tells a megathread circle from an operation, fixed
  before any further run. Options: leave out chat-style megathreads (a size cap), or require a group's co-replies to
  span at least two subreddits (operations in the published cases act across targets; Kumar's "recurs across
  targets"). The second costs single-subreddit operations.
- Office rhythm belongs at group level; keep it as BK-01's paid-vs-organic signal.
Run time about 10 minutes on the PC. Output C:\Users\pc-user\socialscope_data\small_tests\st02_coreply_3wk.{json,log}.

## Dec 5 2026: ST-02 v2, groups must span two subreddits
Script: scripts/small_tests/st02_coreply_v2.py (rule in 3080d55 before the run; option 2 of the two offered, chosen
by Claude, the owner did not object). A flagged group is kept only if two or more subreddits each hold >= 10% of its
co-reply events. Same weeks and planted scenarios as v1, plus op_one_sub (30 accounts, every target in one
subreddit with >= 10,000 comments).

| at cut 1e-3 (chosen; shuffled copies 0) | seed 1 | seed 2 | seed 3 |
|---|---|---|---|
| real accounts flagged | 0 (the megathread group of v1 dropped) | | |
| 10 accounts, 90 events | 100% | 100% | 100% |
| 30 accounts, 240 events | 90% | 97% | 93% |
| 30 accounts, office hours | 93% | 97% | 93% |
| 10 accounts, sparse | 80% | 60% | 0% |
| 30 accounts, replies over 30 min | 0% | 0% | 0% |
| 30 accounts, one subreddit | 0% | 0% | 0% |

What it says: the rule removes v1's only false group and costs nothing on the cross-subreddit planted operations.
The one-subreddit operation is missed at every cut, and not only because of the new rule: it was never flagged
before the rule either (0 groups dropped), because its targets sit in a busy subreddit whose threads already have
high co-reply rates. So ST-02 as built cannot see an operation confined to one big chatty subreddit. Stated as a
limit for the predictions file.

## Dec 6 2026: independent pre-freeze review, fixes, and the ST-02 v2 rerun
Review: Gemini 4 Neon (High) read a fresh clone of commit 0a184ff (the draft predictions and all ten scripts). Its
three most serious findings were checked against the code and confirmed; fixes are in 0f31845:
- **ST-02 planting bug.** A planted reply's time was max(drawn time, target comment's time + 1) with the target
  drawn from the whole span, so about half of the drawn times were replaced. The "office-hours" planted group was
  only 54-56% office hours, and planted activity piled up late in the span. Now the drawn time is kept and the
  target is a real comment from the six hours before it.
- **Tail probability.** poisson_sf returned 1 - cdf, which is exactly 0 for any tail below about 1.1e-16; such
  pairs passed every cut, making the five strictest grid values meaningless. Now the upper tail is summed directly.
  No development result used a cut below 1e-3.
- **Office check lived only in v1.** It is now in v2, on v2's kept groups, with every group listed.
- Loaders skip a comment id already loaded (July's weeks are adjacent; the development weeks are not).

ST-02 v2 rerun on the three development weeks after the fixes (this supersedes the two ST-02 tables above):

| at cut 1e-3 (chosen; shuffled copies 0) | seed 1 | seed 2 | seed 3 |
|---|---|---|---|
| real accounts flagged | 0 (one single-subreddit group dropped) | | |
| 10 accounts, 90 events | 100% | 100% | 100% |
| 30 accounts, 240 events | 90% | 93% | 90% |
| 30 accounts, office hours | 93% | 87% | 93% |
| 10 accounts, sparse | 40% | 60% | 60% |
| 30 accounts, replies over 30 min | 0% | 0% | 0% |
| 30 accounts, one subreddit | 0% | 0% | 0% |

Group office check, now on properly planted groups: office-hours groups have an office share of 0.99 and no random
group of real accounts reaches it (0.000 in all three seeds); organic planted groups 0.39-0.46, with 50-85% of
random groups at or above. The earlier "1-2%" was the bug's doing: the separation is much wider than it looked.
Other findings (scoring wording, a line that could not fail, a line likely to fail by luck, weak results left out)
are answered in draft 2 of the predictions file. Output: small_tests\st02_coreply_v2b_3wk.json.

## Dec 6 2026: Kumar 2018 rebuilt from the monthly archive; the human reference group (BK-01) and planting numbers
**Data.** The API pull (section above) was replaced the same day by a pass over Arctic Shift's archive as monthly
Parquet files (Hugging Face open-index/arctic): the 1,791 sampled posts (all found; every link timed from its source
post) and every comment in each link's source (S) and target (T) subreddit from 30 days before to 72 hours after the
link (208,028,921 comments, 4,690 files, no failures). Compared with the 192 links the API pull had saved: link
times equal in all 192, control threads identical, no API comment missing; the archive has 50,651 more comments in
5 threads the API pull cut at 20,000 and 161 more elsewhere (119 of them the page-edge bug of the API pull's
pre-fix code). Private copies on the PC; no names leave them.

**Who counts (Kumar et al. 2018, Section 2).** Members of S: at least one comment in S in the 30 days before the
link and none in T (exclusive members); mobilizers ("attackers"): S members who comment in the target thread after
the link; a mobilization ends 3 days after the link. Main rule: membership over the full 30 days before the link.
Sensitivity rule: the same without the last 4 days, because a footnote drops comments within 3 days of the link
"for analyses of user history" without saying whether that covers membership. The two give nearly the same people
(H 3,475 vs 3,497 mobilizers; C 2,834 vs 2,831). Matched comparison members, as in the paper: per link, one S member
who did not comment in the target thread per mobilizer, drawn by a seeded hash order (every link had enough).

| unit: people in the target thread from the link to +72 h | H (300 hostile mobilizations) | C (300 friendly) |
|---|---|---|
| links with at least one mobilizer | 254 | 266 |
| mobilizers (main rule) | 3,475 | 2,834 |
| mobilizers per link, quartiles / 90th pct / max | 1, 2, 7 / 20 / 359 | 1, 2, 5 / 15 / 517 |
| mobilizers as a share of named commenters after the link (median link) | 4.5% | 11.7% |
| first comment after the link, minutes (10th, 25th, 50th, 75th, 90th pct) | 38, 105, 273, 567, 983 | 44, 112, 280, 524, 966 |
| mobilizers arriving within 1 h / 6 h / 24 h | 15% / 60% / 97% | 14% / 60% / 95% |
| comments per mobilizer, median / 90th pct / max | 1 / 3 / 139 | 1 / 3 / 100 |

What this means for planted brigades (ST-05, ST-06 and any later human-track test):
- **Real mobilizations are small and slow.** The typical one brings 2 people from the source; a quarter bring 7 or
  more, a tenth 15-20 or more. Half arrive more than 4.5 hours after the link, and most write one comment. Planted
  operations of 30 accounts posting within seconds of each other look nothing like this.
- **Hostile and friendly mobilizations have the same timing.** What differs is the crowd they land in: hostile ones
  are a smaller share of the thread (4.5% vs 11.7% of named commenters), and the threads have many more target
  regulars (133,369 vs 66,272 defenders across 300 links each).
- Arrival timing describes the planted shape only. It cannot be a test on these people: Kumar found them by a burst
  of arrivals (more than 1.6 times the matched thread's rate within 12 hours).
Next (owner, Dec 6: "1-4"): a check of the kept tests (ST-13, ST-01, ST-02) on these people and their matched
controls. Their whole comment histories (Dec 2013 - Apr 2017, no text) are being fetched; a predictions file comes
first and nothing is read before it is committed.
