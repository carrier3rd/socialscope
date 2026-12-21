# Brigade alarm

Flags hours where unusually many accounts from other tracked subs pile into a sub.
Results and predictions live in the claude.ai project (claude/brigade-alarm-*.md).

## Steps (laptop)
1. Pull the week as usual: `scripts/reddit_pull.py` for all 18 subs (comments), keep the zips under
   `~/socialscope_data/reddit_pulls/<week>/`.
2. Compact each week: `python3 -I scripts/brigade_alarm/load_week.py <week_name> <week_dir_with_zips> <compact_dir> <salt_file>`
   (keeps author hash, sub, time, thread only). Use the SAME salt file for every week; a new salt means recompacting
   all weeks, or homes won't match across weeks. Keep the salt file out of git.
3. Ban list: `python3 -I scripts/brigade_alarm/load_bb.py <compact_dir>/bb_banned.npy <salt_file> <bb zips...>`
   load_bb.py keeps its input zips (since Dec 21 2026; before that it deleted them) and skips listings created inside
   the Bot Bouncer lock (locks.py, Dec 1-31 2026); the skip count is printed.
   (check the output name the main script expects: bb_banned.npy in compact_dir).
4. Run: `python3 -I scripts/brigade_alarm/brigade_alarm.py <compact_dir> <out_dir> --test-week <week_name>`.
   Defaults are v2: homes from baseline weeks, exposure = sub total comments, aug25 excluded, NB alarm.
   Alarm rule: `--alarm-rule v2` (default): the registered v2 rule, outsider accounts above the NB 99.9th
   percentile AND >= 5 outsider accounts, with argument flags (comment spikes from <= 3 accounts) listed apart.
   Each v2 alarm carries a Kumar strength score (`strength_ratio` = outsider accounts / expected,
   `strength_excess` = outsider accounts - expected); `rules.v2.ranked_by_strength` ranks them.
   Kumar et al. 2018's 1.6x rule runs only after detected cross-links: first run `scripts/crosslinks.py` on the
   same week's raw pulls, then pass `--crosslinks <out>/crosslinks.csv` (needs its `link_utc` column, added
   Nov 30 2026). For each link from S into H: distinct S-home accounts commenting in H in the 12 hours from the
   link's hour vs the 12 hours before; mobilized when after > 1.6 x before (`rules.kumar_crosslink`).
   The hourly Kumar set (`rules.kumar`, 1.6x the hour's expectation, no floor) is still written, labelled
   NOT AN ALARM: a development rerun flagged ~20% of sub-hours with it. `--alarm-rule kumar` reproduces the
   Nov 30 runs. `alarms_nb` (v1) is unchanged. History: docs/brigade-alarm-v2-addendum-2026-11-30.md.
   Tests: `python -m pytest -q test/test_brigade_alarm_rule.py` (also covers load_week.py closing each zip
   before deleting it, which failed on Windows before Nov 30 2026).


## Locked windows (`locks.py`, Nov 30 2026)
No alarm run and no deep dive may read locked data. US Eastern days, end exclusive:

| Lock | Window | Why |
|---|---|---|
| brigade v2 test week | Nov 3-9 2026 | registered v2 test week; **unlocked Dec 17 2026** by the owner for the score of record |
| sealed reserve | Oct 6-19 2026 | sealed, never read |
| keyword study | Nov 17 2026 onward | until the keyword study's test windows are scored |
| Bot Bouncer rules | Dec 1-31 2026 | forward test 2 window, rules unchanged (also inside the lock above) |

`brigade_alarm.py` refuses, before it opens any `.npz`, a compact dir holding any week that touches a lock (judged by
the week's name, e.g. `nov03`, AND the time range in its `*_meta.json`; a week with neither is refused) and a locked
`--test-week`. Every week in the dir counts, excluded ones too, because the script opens them all. A lock opens only
when the owner sets `unlocked=True` on it in `locks.py`, in a commit of its own; nothing opens by date. So the v2
score-of-record run on Nov 3-9 needed that commit first (made Dec 17 2026; docs/brigade-alarm-v2-addendum-2026-12-17.md).

## Brigade deep dive (`deepdive.py`, Nov 30 2026)
Owner's request: when something looks super brigaded, pull the post into a separate file and dig into whether outside
interest in it led to the traffic. Runs after the weekly alarm run (or on demand). Private: the queue and dossiers
live on the server under `~/socialscope_data/brigade_deepdive/` and never in git.

**Trigger, fixed Nov 30 2026 before any test week was read.** Every v2 alarm hour (`rules.v2.alarms`) gives
candidates: the thread(s) in that sub-hour with the most distinct outsider accounts (ties all count), plus any other
thread with >= 5 outsider accounts in that hour. A candidate is **super** when its alarm hour has
`strength_ratio >= 2` AND `strength_excess >= 10` (when the hour's expectation is 0 the ratio is unbounded and only
the excess decides). Every candidate is queued and dived; "super" only marks the strong ones. The alarm rows carry
`threads_outsider_accounts` for this (added Nov 30 2026; older results files are refused, rerun the alarm).

**Queue** (`queue.jsonl`, one entry per post, rewritten whole through a temp file): post id, sub, week, first alarm
hour, every alarm hour with its strength and reason, max strength, super flag, baseline weeks of the run, status
(`queued`, `locked`, `done`, `error`), source (`v2 alarm` or `manual`), verdict, dossier path. Never usernames: the
writer refuses any key outside a fixed list.

**Dossier** (`<post_id>/summary.md`, `timeline.csv`, `arrivals.csv`, `links.json`):
- thread timeline: comments per 15 minutes, outsider share, new and cumulative outsider accounts; first arrival of
  each outsider (account = short hash of the alarm's salted hash; home sub by name). Outsiders and homes are the
  alarm's own (same baseline weeks, `brigade_alarm.home_communities`). The dossier shows the thread's wave start,
  the first alarm hour and the post's creation time side by side.
- **wave start (fixed Dec 1 2026, owner decision, before any test week was read; constants `BURST_ACC = 5`,
  `BURST_S = 1800` in deepdive.py):** the earliest time t at or after the post's `created_utc` such that at least
  5 distinct outsider accounts (outsider as the alarm defines it) comment in the thread within the 30 minutes
  starting at t, i.e. in [t, t + 1800 s). t is the burst's first outsider comment (a window that holds 5 accounts
  still holds them when slid forward to its first comment, so this is the earliest burst); a comment at exactly
  t + 1800 s is outside the window. `created_utc` comes from Arctic Shift; without it, the thread's first comment in
  the pull. If no such burst exists, a found link gives `insufficient data` instead of before/after; the links are
  still listed. Only the week's pull is searched for the burst.
- **sub-wide rise (information only, not used for the verdict):** the alarm run writes `lookback_hours` on every
  alarm row (the sub's outsider accounts and the alarm's expected outsider accounts for each of the 12 covered hours
  before the alarm hour H). The dossier shows the earliest hour of the unbroken run of hours, walking back from H-1
  at most 12 hours, whose outsider accounts were strictly above expectation, with the look-back table. A manual
  entry gets the look-back with `add --results <file>`.
- **history of the wave-start rule:** Nov 30 2026 first version: 10th percentile of the first-comment times of the
  outsiders active in the thread in the alarm hour (development demo v1). Nov 30 22:15 to Dec 1: the sub-wide onset
  above as the wave start, plus a floor of 5 outsider accounts in the thread from onset to alarm-hour end (demo v2).
  Replaced Dec 1 2026 because a sub-wide rise can predate the thread (one onset fell before its post was created).
  Both demos used development weeks only.
- where the outsiders came from: home subs with counts and shares, whole thread and first alarm hour.
- traced links, window = first alarm hour - 48 h to last alarm hour end + 48 h, minus any locked days (said in the
  dossier): Arctic Shift crossposts and link posts (below); the tracked subs' raw pulls scanned for the post id as a
  whole token in comment bodies, post text and post URLs; `crosslinks.py`'s `crosslinks.csv` if given; Bluesky
  recorder hours in the window (only those hours are opened, none in a lock; the recorder keeps only events around
  its tracked accounts and began 2026-11-19 17:00 UTC). Links are **counted** only when they point at this post from
  outside its own sub; same-sub items and comments inside the thread are listed apart.
- verdict, fixed categories only, never a claim about who organised anything:
  - `traced link found before the wave`: the earliest counted link is earlier than the wave start;
  - `traced link found after the wave`: the earliest counted link is at or after the wave start;
  - `no public link found (untraced)`: no counted link, and every required search ran cleanly (Arctic Shift post
    lookup, crossposts, URL link posts, tracked-sub pulls) and no part of the window before the wave start was cut
    by a lock;
  - `insufficient data`: no thread data; or a counted link but no wave start (no 30-minute burst of 5 outsider
    accounts); or no link and a required search failed or the window before the wave start (the alarm hour, if
    there is no wave start) was cut by a lock. A missing burst blocks before/after only: a post with no link can
    still be `untraced`.
- manual search-engine queries for the owner (post id in quotes, the URL forms, the title, X and Bluesky search).

**What Arctic Shift can and cannot find** (tested Nov 30 2026):
- can: `posts/ids?ids=<id>` (the post: title, url, crosspost_parent); `posts/search?crosspost_parent_id=<id>`
  (crossposts, all of Reddit, no subreddit needed); `posts/search?url=<prefix>` (link posts anywhere on Reddit whose
  URL starts with the prefix; a prefix match from the scheme, 14-500 characters; the www/old/np/new/plain
  reddit.com, `/comments/<id>` and redd.it forms are all tried). The same filter with the post's own outside URL
  lists other posts of the same link ("other discussions"), shown for context, not counted.
- cannot: comments anywhere on Reddit. `comments/search?body=` needs author, subreddit, link_id or parent_id, and its
  full-text index does not match a post id inside a URL (a comment linking `/comments/1xlappu/` was not found by
  `body=1xlappu`, `body=comments/1xlappu` or the URL slug, even with its subreddit given). So links in comments are
  found only in the pulled comments of the 18 tracked subs. Posts' `query`/`title`/`selftext` search also needs
  author or subreddit. Reddit share links (`/r/<sub>/s/<code>`) carry no post id. Reddit's `/duplicates/<id>.json`
  answered 403 to an unauthenticated client. Off Reddit (X, Discord, stream chats) is left to the manual queries.
- The public Arctic Shift API ends for unregistered apps on Jan 12 2027 (see the Reddit API shutdown plan).

Steps (server, after the weekly alarm run; the compact dir must still exist):
```
python -I scripts/brigade_alarm/deepdive.py enqueue <out>/results_<week>_baseline_total_exaug25.json
python -I scripts/brigade_alarm/deepdive.py run --compact <compact_dir> --pulls <reddit_pulls/<week>/<dates>> [--crosslinks <out>/crosslinks.csv]
python -I scripts/brigade_alarm/deepdive.py list
```
`enqueue` refuses a locked week before opening its results file; `--as-locked` queues it with status `locked`
instead, and `run` never dives a locked entry (nor a locked week, alarm hour or compact dir, whatever the status
says). `add --post <id> --sub <sub> --hour <UTC hour> --week <week>` queues a post by hand (source `manual`), e.g. a
known event the trigger did not pick. `run --offline` skips Arctic Shift. Requests are free; the script pauses 1.5 s
between them.
Tests: `python -m pytest -q test/test_brigade_deepdive.py` (trigger, queue, guard and verdict on synthetic data).
