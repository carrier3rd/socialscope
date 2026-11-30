"""Weekly Bot Bouncer status check for Path 1 (docs/bot-publishing-plan.md, build step 2). Written Nov 11, 2026.

Run by ops/botfinds_weekly.sh after it pulls recent r/BotBouncer posts into reddit_pulls/bb_weekly/. Reads every
Bot Bouncer pull on the laptop (reddit_pulls/bb_*/*/r_BotBouncer_posts_*.zip) and keeps the latest listing per
account, as scripts/bb_inventory.py does (newest post wins; on a tie, the file that sorts later, i.e. the newer pull).

Updates, private, in ~/socialscope_data/botfinds/:
  tracker.csv             every row past to_submit: bb_flair, bb_listed_utc, bb_link, bb_checked_utc, and status
                          banned / pending / cleared / gone (purged) / submitted (not listed yet). banned_since keeps the
                          first date a ban was seen. bb_checked_utc is what the site's "rechecked within 7 days" rule
                          (CLAUDE.md rule 5) reads.
  candidates_private.csv  bb_flair_now: candidates Bot Bouncer has listed on its own since the evidence files were
                          built (reviewers can skip those).
stdout carries counts only.

The forward-test lock (added Nov 30, 2026, approved by the owner that day). Bot Bouncer listings are the outcome
data of the forward tests, so this check reads them only through scripts/weekly_botcheck/wbc.py's Guard, the same
lock as the weekly bot check (docs/weekly-botcheck-design.md, "Living with the second forward test"):
  - A pull whose file name covers any day of a window locked for everyone (Nov 3-30 until Dec 1 and
    docs/forward-test-results.md; Dec 1-31 until Jan 1, 2027 and docs/forward-test-2-results.md) is not opened.
    The Monday pulls of December all reach into December, so none of them is opened until the lock opens; they
    stay on disk for the forward test. A record dated in such a window is dropped on its date alone, whoever it is.
  - Jan 1 - Feb 28, 2027: the listings of the second forward test's 2,100 drawn accounts are dropped until Mar 1,
    2027; everyone else's are read. If the drawn list (forward_test_2/users_to_pull_fwd2.txt) is needed and
    missing, the check stops before writing anything.
  So while a lock is closed the tracker shows what was known before the window (a December listing leaves a row as
  it was: submitted / pending), and bb_checked_utc is not moved, because a check that cannot read the newest
  listings is not a recheck (the site's 7-day rule). A row never goes back to an older listing than it already has.
Before Nov 30 this script read every pull, December's included.

Caveat: Arctic Shift stores a post's flair as captured, so a listing shown as pending may have been decided since.
Pending rows are re-pulled each week; a pending row older than 14 days should be checked by hand on the listing link.

Usage: python3 -I scripts/botfinds/weekly_check.py
"""
import csv, glob, os, sys
from collections import Counter
from datetime import datetime, timezone

# The repo this file is in (was ~/socialscope; the same folder on the server, and it lets the tests run from a clone).
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO)                    # wbc needs the socialscope package
sys.path.insert(0, os.path.join(REPO, "scripts"))
sys.path.insert(0, os.path.join(REPO, "scripts", "botfinds"))
sys.path.insert(0, os.path.join(REPO, "scripts", "weekly_botcheck"))
import bb_inventory  # noqa: E402
import wbc  # noqa: E402
from review_merge import BF, TRACK_COLS, read, write  # noqa: E402

DATA = os.path.expanduser("~/socialscope_data")
BB_GLOB = os.path.join(DATA, "reddit_pulls", "bb_*", "*", "r_BotBouncer_posts_*.zip")
STATUS = {"banned": "banned", "pending": "pending", "purged": "gone"}   # anything else Bot Bouncer sets = cleared
OPEN = ("submitted", "pending", "banned", "cleared", "gone")


def listings(paths, guard):
    """{name lower: (flair, listing time, link)} for the latest listing per account that the guard lets through,
    the number of files read, and the number left unopened because a lock covers one of their days."""
    readable = guard.readable(paths)
    latest = {}
    for u, ts, post in guard.iter_records(readable, name_of=bb_inventory.extract_username):
        ts = int(ts)
        prev = latest.get(u)
        if prev is None or ts >= prev[1]:
            link = post.get("permalink") or ""
            if link.startswith("/"):
                link = "https://www.reddit.com" + link
            latest[u] = (bb_inventory.normalize_flair(post.get("link_flair_text")), ts, link)
    return latest, len(readable), len(paths) - len(readable)


def day(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")


def make_guard():
    return wbc.Guard(repo=REPO, cohort=wbc.read_cohort(DATA))


def main(guard=None, bb_glob=BB_GLOB, bf=BF, now=None):
    """Tests pass a guard, folders and the time; the scheduled run passes nothing (the real clock and git)."""
    guard = guard or make_guard()
    now = now or datetime.fromtimestamp(guard.now, timezone.utc)
    # Locks for everyone whose window has begun: the newest listings cannot be read, so this is not a full recheck.
    behind = [l for l in guard.closed("all") if guard.now >= l.t0]
    for l in behind:
        print("locked:", guard.why(l))
    try:
        if any(guard.now >= l.t0 for l in guard.closed("cohort")):
            guard.need_cohort()            # stop now rather than part-way through the files
        latest, n, n_locked = listings(sorted(glob.glob(bb_glob)), guard)
    except wbc.Locked as e:
        print(f"botfinds weekly check stopped, nothing written: {e}")
        return 2
    print(f"Bot Bouncer pulls read: {n} files ({n_locked} left unopened by the lock), {len(latest):,} listed "
          f"accounts, newest listing {day(max(v[1] for v in latest.values())) if latest else 'n/a'}")

    track_path = os.path.join(bf, "tracker.csv")
    track = read(track_path)
    moved, older = Counter(), 0
    for t in track.values():
        if t.get("status") not in OPEN:
            continue
        hit = latest.get((t.get("username") or "").lower())
        old = t.get("status")
        if hit and day(hit[1]) < (t.get("bb_listed_utc") or ""):
            hit, older = None, older + 1   # the row already has a newer listing (seen before a lock, or a pull since moved)
        if hit:
            flair, ts, link = hit
            t.update(bb_flair=flair, bb_listed_utc=day(ts), bb_link=link)
            t["status"] = STATUS.get(flair, "cleared")
            if t["status"] == "banned" and not t.get("banned_since"):
                t["banned_since"] = now.strftime("%Y-%m-%d")
        if not behind:
            t["bb_checked_utc"] = now.strftime("%Y-%m-%d %H:%M")
        if t["status"] != old:
            moved[f"{old}->{t['status']}"] += 1
    if track:
        write(track_path, TRACK_COLS, list(track.values()))
    print("tracker:", dict(Counter(t.get("status") for t in track.values())) or "empty", "; changes:", dict(moved) or "none",
          f"; kept a newer listing: {older}" if older else "",
          "; recheck date not moved (locked)" if behind and track else "")

    cand_path = os.path.join(bf, "candidates_private.csv")
    cand = read(cand_path)
    on_own = Counter()
    for c in cand.values():
        hit = latest.get((c.get("username") or "").lower())
        c.setdefault("bb_flair_now", "")
        if hit or not behind:              # while locked, no readable listing says nothing new: keep what was there
            c["bb_flair_now"] = hit[0] if hit else ""
        if hit and c["account"] not in track:
            on_own[hit[0]] += 1
    if cand:
        cols = list(next(iter(cand.values())).keys())
        write(cand_path, cols, list(cand.values()))
    print(f"candidates: {len(cand)}; listed by Bot Bouncer on its own since: {sum(on_own.values())} {dict(on_own)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
