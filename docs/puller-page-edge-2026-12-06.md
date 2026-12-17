# Puller fix, Dec 6 2026: comments lost at page edges

Dated record. It changes no prediction or result; it says what every Reddit pull made before this date is missing
and from when pulls are complete.

## What was wrong
The archive this project pulls from (Arctic Shift) treats both ends of a time range as exclusive: `after=T` returns
items later than second T, not from T on. Both pullers (`scripts/reddit_pull.py` and `_page_all` in
`socialscope/arctic.py`) asked for the next page from the last second they had already saved. So:

- at each page edge, comments that shared the page's last second but were served on the next page were dropped;
- anything at exactly the first second of a pull was dropped (for back-to-back weekly pulls, that is the second
  where one week ends and the next begins).

Pulls that walk newest-first (account histories) did not have the page-edge loss.

## How much
The unit is comments (and posts) in a subreddit pull.

- July 2026 pull of 18 subreddits: no page edge shares a second across the edge, where about 98 of 2,076 would be
  expected, so about 0.05% of comments are missing. All of them share a second with a saved comment in the same
  subreddit.
- A 15-minute sample of one very busy subreddit, pulled with the old and the fixed code on Dec 6 2026: 1,974
  against 2,000 comments (1 at the first second, 25 at page edges). The fixed pull lost nothing the old one had.

The loss is small, but it is not random: it removes same-second pairs, which is exactly what the same-second
co-posting tests count. Those tests therefore saw slightly fewer same-second events than happened.

## What changed
Both pullers now ask from one second earlier and drop repeats by id (commit 791a306; tests in
`test/test_puller_page_edge.py`, which fail on the old code). Merged to main on Dec 6 2026. Every pull started
after that merge is complete at page edges; every earlier pull has the loss described above. One older limit
remains: more than a full page of items inside a single second cannot be paged by time (not seen inside one
subreddit).

## Earlier pulls
`scripts/pull_gapfill.py` lists a pulled subreddit and week again and saves the items the original file lacks to
separate side files with a count per file. Original files are never changed, and no frozen input is replaced. A
study that reruns anything on gap-filled data says so in a dated addendum to its own results file.

- July 2026 (Edison 1 input): done Dec 6 2026 by comparing with the July monthly dumps rather than the API
  (see below).
- Edison development weeks (Aug 18-24, Sep 8-14, Sep 22-28): done Dec 6 2026 from the monthly dumps; counts below.
- The five weekly pulls of Oct 27 - Nov 30: API gap-fill started Dec 11 2026 (the November dump is not out yet, and
  the API may close on Jan 12 2027); counts will be added here when it ends.
- Other pulls: not gap-filled.

## July 2026, counted (added Dec 6 2026, evening)
The July 2026 monthly dumps, filtered to the 18 subreddits, were compared with all 144 weekly files of Jul 1-28. Of
1,207,978 comments in the files, 1,019 (0.084%) are in the dump but not the files: 556 share a second with a saved
comment and 2 fall on the first second of a week (558, 0.046%: the page-edge loss), and 461 do not have that
signature (mostly in the two busiest subreddits; likely items that reached the archive after the pull, not
verified). Posts: 10 of 29,323, none with the signature. Nothing in the files is missing from the dump.
Details: docs/edison-1-results.md (branch edison), last addendum.

## Edison development weeks, counted (added Dec 11 2026; the comparison ran Dec 6 2026)
The August and September 2026 monthly dumps, filtered to the 18 subreddits, were compared with the weekly files of
the three development weeks. The unit is items (comments and posts together). Items in the dump but not in the
files, and how many of them carry the page-edge signature (same second as a saved item, or the week's first second):

| Week | Items in the files | In dump, not in files | Page-edge signature |
|---|---:|---:|---:|
| Aug 18-24 | 291,858 | 154 | 105 |
| Sep 8-14 | 301,860 | 165 | 115 |
| Sep 22-28 | 269,186 | 140 | 101 |

Nothing in the files is missing from the dump. Same picture as July.

**Addendum, Dec 16 2026: 422 time slicing in scripts/reddit_pull.py.** In the autumn gap-fill (the Oct 27 - Nov 30
weekly pulls), 25 comment listings of busy subreddits failed every retry on Arctic Shift's 422 "Timeout. Maybe slow
down a bit", most of them on the same request in the last hour of the window; pausing longer between requests (1, 2.5,
then 5 s) did not help. `pull()` now treats a 422 that survives the back-off by asking for a shorter time span (half
the remaining span each time, down to 60 s) and walking the rest of the window slice by slice. A run that never sees
such a 422 makes exactly the same requests as before. socialscope/arctic.py already fell back to time slices.
Tests: test/test_puller_page_edge.py (`test_reddit_pull_422_*`).
