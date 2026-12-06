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

- July 2026 (Edison 1 input): gap-fill started Dec 6 2026; counts to be added below when it ends.
- Edison development weeks: next.
- Other pulls: not gap-filled.
