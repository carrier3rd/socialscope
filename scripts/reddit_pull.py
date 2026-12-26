#!/usr/bin/env python3
"""
reddit_pull.py - download subreddit posts and comments from Arctic Shift for a date range,
zip them, and save them into your Google Drive folder.

Runs anywhere with plain Python 3.8+ (no installs needed), including Google Colab on a phone.

Examples
  # one week, six subs, posts and comments, saved into Google Drive
  python3 reddit_pull.py --subs LivestreamFail h3h3productions Destiny Hasan_Piker atrioc h3snark \
      --start 2026-10-06 --end 2026-10-13

  # Bot Bouncer listings (posts only) for the calibration study
  python3 reddit_pull.py --subs BotBouncer --kinds posts --start 2026-09-01 --end 2026-10-27

Dates are in Eastern time; --end is exclusive (2026-10-13 means "through Oct 12").

Where files go
  By default the script looks for your Google Drive for desktop folder ("My Drive") and saves into
  My Drive/reddit_pulls/<start>_to_<end>/. Install Google Drive for desktop and sign in first, or pass
  --out with any folder. Each sub and kind becomes one zip, e.g. r_Destiny_comments_2026-10-06_to_2026-10-12.zip,
  which the social-coordination skill reads directly.

Re-running the same command resumes where it stopped, so an interrupted pull doesn't start over.
"""
import argparse, glob, http.client, io, json, os, platform, sys, time, urllib.error, urllib.parse, urllib.request, zipfile
from datetime import datetime, timedelta, timezone

API = "https://arctic-shift.photon-reddit.com/api/{kind}/search"
ET = timezone(timedelta(hours=-4))  # EDT; good enough for day boundaries in Mar-Nov
# Only the fields the analysis uses: keeps files about a tenth of full size.
FIELDS = {
    "posts": "id,author,author_fullname,subreddit,created_utc,title,selftext,url,url_overridden_by_dest,domain,"
             "score,num_comments,link_flair_text,distinguished,removed_by_category,crosspost_parent_list,"
             "permalink,over_18,stickied",
    "comments": "id,author,author_fullname,subreddit,created_utc,body,link_id,parent_id,score,distinguished,permalink",
}


def find_drive():
    home = os.path.expanduser("~")
    candidates = []
    if platform.system() == "Darwin":
        candidates += glob.glob(os.path.join(home, "Library", "CloudStorage", "GoogleDrive-*", "My Drive"))
    if platform.system() == "Windows":
        for letter in "GHIJKLMNOPQRSTUVWXYZ":
            candidates.append(f"{letter}:\\My Drive")
    candidates += [os.path.join(home, "Google Drive", "My Drive"), os.path.join(home, "Google Drive"),
                   os.path.join(home, "My Drive")]
    for c in candidates:
        if os.path.isdir(c):
            return c
    return None


class BadRequest(Exception):
    pass


# The API's exact parameter rules aren't fully documented, so the first request tries a few request
# styles and remembers the one the server accepts.
STYLE = {}


def _iso(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def _variants(kind, sub, after, before, fields):
    base = {"subreddit": sub, "sort": "asc"}
    for dates in ("epoch", "iso"):
        for lim in (100, "auto"):
            for use_fields in ((True, False) if fields else (False,)):
                q = dict(base, limit=lim)
                q["after"] = int(after) if dates == "epoch" else _iso(after)
                q["before"] = int(before) if dates == "epoch" else _iso(before)
                if use_fields:
                    q["fields"] = fields
                yield (dates, lim, use_fields), q


def _busy(body):
    """Fixed Nov 30, 2026: Arctic Shift answers an overloaded query with 422 "Timeout. Maybe slow down a bit".
    That was treated as a bad request and ended the pull; it is now retried with back-off, as socialscope/arctic.py
    already does."""
    b = body.lower()
    return "timeout" in b or "slow down" in b


def _get(url, tries=6):
    delay = 2
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "reddit_pull/1.1 (research)"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.loads(r.read().decode("utf-8"))
            if isinstance(data, dict) and data.get("error"):
                # Fixed Dec 25 2026: a busy error in a 200 body ended as BadRequest after the retries, so pull() never
                # sliced it as it slices a 422. It is now the same 422, retried (and given up on) just below.
                if _busy(str(data["error"])):
                    msg = str(data["error"])
                    raise urllib.error.HTTPError(url, 422, msg[:300], None, io.BytesIO(msg.encode("utf-8")))
                raise BadRequest(str(data["error"]))
            return data.get("data", data) if isinstance(data, dict) else data
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:300]
            if e.code in (400, 404, 422) and not _busy(body):
                raise BadRequest(f"{e.code}: {body}")
            if attempt == tries - 1:
                raise
            print(f"    retrying in {delay}s ({e.code} {body[:80]})", flush=True)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ConnectionError, http.client.IncompleteRead) as e:
            if attempt == tries - 1:
                raise
            print(f"    retrying in {delay}s ({e})", flush=True)
        time.sleep(delay)
        delay = min(delay * 2, 60)


def fetch(kind, sub, after, before, fields, tries=6):
    key = kind
    errors = []
    for style, q in _variants(kind, sub, after, before, fields):
        if key in STYLE and style != STYLE[key]:
            continue
        url = API.format(kind=kind) + "?" + urllib.parse.urlencode(q)
        try:
            data = _get(url, tries)
            if key not in STYLE:
                STYLE[key] = style
                print(f"  ({kind}: server accepted dates={style[0]}, limit={style[1]}, "
                      f"fields={'trimmed' if style[2] else 'all'})", flush=True)
            return data
        except BadRequest as e:
            errors.append(f"{style}: {e}")
            if key in STYLE:
                raise
    raise BadRequest("every request style was refused:\n      " + "\n      ".join(errors))


def pull(kind, sub, start, end, path, fields, pause):
    """Append everything in [start, end) to path as JSON lines, resuming from the last line if present."""
    after, seen_at_edge, count = start, set(), 0
    if os.path.exists(path):
        last_t, edge, good, broken = None, set(), [], False
        with open(path, "rb") as fh:
            for line in fh:
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    broken = True  # a half-written last line from an interrupted run
                    continue
                good.append(line)
                count += 1
                t = int(float(rec["created_utc"]))
                edge = edge | {rec["id"]} if t == last_t else {rec["id"]}
                last_t = t
        if broken:
            with open(path, "wb") as fh:
                fh.writelines(good)
        if last_t is not None:
            after, seen_at_edge = last_t, edge
            print(f"  resuming {os.path.basename(path)} at {datetime.fromtimestamp(after, ET):%Y-%m-%d %H:%M} ({count} so far)")
    # Fixed Dec 16 2026: in the autumn gap-fill, 25 weekly comment listings of busy subreddits failed every retry on
    # 422 "Timeout. Maybe slow down a bit", most of them on the same request in the last hour of the window; a longer
    # pause (1 -> 2.5 -> 5 s) did not help. socialscope/arctic.py already falls back to time slices; this did not. Now a 422 that survives _get's back-off shrinks the
    # request's `before` to a slice (halving, down to MIN_SLICE seconds) and the pull walks the rest slice by slice,
    # doubling the slice again after each finished one. With cut == end this is the old loop exactly.
    MIN_SLICE = 60
    cut, width = end, None
    with open(path, "a", encoding="utf-8") as out:
        while after < end:
            # Fixed Dec 6 2026: the API's `after` is exclusive (created_utc > after; checked live). `after` here
            # is the first second still wanted, so asking from it lost the first second of the pull and, at each
            # page edge, the items sharing the page's last second (~0.05% of comments). Ask from after - 1;
            # seen_at_edge drops the repeats.
            try:
                page = fetch(kind, sub, after - 1, cut, fields)
            except urllib.error.HTTPError as e:
                if e.code != 422 or cut - after <= MIN_SLICE:
                    raise
                width = max(MIN_SLICE, (cut - after) // 2)
                cut = after + width
                print(f"\n    422 after back-off: slicing, next request ends {datetime.fromtimestamp(cut, ET):%Y-%m-%d %H:%M:%S}"
                      f" ({width} s slice)", flush=True)
                continue
            fresh = [r for r in page if r.get("id") not in seen_at_edge]
            if not fresh:
                if len(page) < 100:
                    if cut >= end:
                        break
                    # slice finished with nothing new; move to the next slice
                    after, seen_at_edge = cut, set()
                    width = width * 2
                    cut = min(end, after + width)
                    continue
                after += 1  # a full page all in one second: step past it
                seen_at_edge = set()
                continue
            for r in fresh:
                out.write(json.dumps(r, ensure_ascii=False) + "\n")
            count += len(fresh)
            newest = int(float(fresh[-1]["created_utc"]))
            # items sharing the newest second may continue on the next page; remember them to skip repeats
            edge = {r["id"] for r in fresh if int(float(r["created_utc"])) == newest}
            seen_at_edge = edge | (seen_at_edge if newest == after else set())
            after = newest
            print(f"  r/{sub} {kind}: {count:,} through {datetime.fromtimestamp(newest, ET):%Y-%m-%d %H:%M}", end="\r", flush=True)
            if len(page) < 100:
                if cut >= end:
                    break
                # slice finished. `before` is treated as exclusive; if the API ever returns created_utc == cut,
                # keep those ids in seen_at_edge so the next slice (which asks from cut - 1) drops the repeats.
                seen_at_edge = edge if newest >= cut else set()
                after = max(after, cut)
                width = width * 2
                cut = min(end, after + width)
            time.sleep(pause)
    print(f"  r/{sub} {kind}: {count:,} items" + " " * 30)
    return count


def day_bounds(start_day, end_day, utc_offset=-4):
    """Epoch seconds of start_day 00:00 and end_day 00:00 (exclusive) at the given offset from UTC."""
    tz = timezone(timedelta(hours=utc_offset))
    return (datetime.fromisoformat(start_day).replace(tzinfo=tz).timestamp(),
            datetime.fromisoformat(end_day).replace(tzinfo=tz).timestamp())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--subs", nargs="+", required=True, help="subreddit names without r/")
    ap.add_argument("--start", required=True, help="first day, YYYY-MM-DD (Eastern)")
    ap.add_argument("--end", required=True, help="day after the last day, YYYY-MM-DD (exclusive)")
    ap.add_argument("--kinds", nargs="+", default=["posts", "comments"], choices=["posts", "comments"])
    ap.add_argument("--out", default=None, help="folder to save into (default: Google Drive/My Drive/reddit_pulls)")
    ap.add_argument("--all-fields", action="store_true", help="keep every field (files get much bigger)")
    ap.add_argument("--pause", type=float, default=0.5, help="seconds between requests, to be polite to the API")
    ap.add_argument("--keep-jsonl", action="store_true", help="keep the unzipped .jsonl next to each zip")
    # Added Nov 30, 2026: ET above is fixed at UTC-4 (summer time), so from Nov 2 to mid-March every day boundary
    # is an hour early (--end 2026-12-01 stopped at Nov 30 23:00 EST). Pass --utc-offset -5 for winter dates.
    # The default keeps every existing caller (weekly pulls) exactly as before.
    ap.add_argument("--utc-offset", type=float, default=-4,
                    help="hours from UTC for the --start/--end day boundaries (default -4, EDT; use -5 Nov-Mar)")
    a = ap.parse_args()

    start, end = day_bounds(a.start, a.end, a.utc_offset)
    last_day = (datetime.fromisoformat(a.end) - timedelta(days=1)).date().isoformat()
    label = f"{a.start}_to_{last_day}"
    base = a.out
    if not base:
        drive = find_drive()
        if not drive:
            sys.exit("Couldn't find a Google Drive folder. Install Google Drive for desktop and sign in, "
                     "or pass --out with a folder path.")
        base = os.path.join(drive, "reddit_pulls")
    folder = os.path.join(base, label)
    os.makedirs(folder, exist_ok=True)
    print(f"saving to {folder}")

    failed = []
    for sub in a.subs:
        for kind in a.kinds:
            name = f"r_{sub}_{kind}_{label}"
            jsonl = os.path.join(folder, name + ".jsonl")
            zpath = os.path.join(folder, name + ".zip")
            if os.path.exists(zpath) and not os.path.exists(jsonl):
                print(f"  {name}.zip already done, skipping")
                continue
            try:
                n = pull(kind, sub, start, end, jsonl, None if a.all_fields else FIELDS[kind], a.pause)
            except (BadRequest, urllib.error.URLError, TimeoutError, ConnectionError, http.client.IncompleteRead,
                    json.JSONDecodeError) as e:      # everything _get gives up with, so one sub can't stop the rest
                print(f"  r/{sub} {kind}: failed\n      {type(e).__name__}: {e}")
                failed.append(f"r/{sub} {kind}")
                if os.path.exists(jsonl) and os.path.getsize(jsonl) == 0:
                    os.remove(jsonl)
                continue
            with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
                z.write(jsonl, arcname=name + ".jsonl")
            if not a.keep_jsonl:
                os.remove(jsonl)
            print(f"  saved {name}.zip ({os.path.getsize(zpath) / 1e6:.1f} MB, {n:,} items)")
    if failed:   # Fixed Dec 25 2026: this printed "done" and exited 0 whatever had failed
        print(f"FAILED: {len(failed)} pull(s) have no zip; run the same command again to resume:")
        for f in failed:
            print(f"  {f}")
        return 1
    print("done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
