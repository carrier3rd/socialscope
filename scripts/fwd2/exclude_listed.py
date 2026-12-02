#!/usr/bin/env python3
"""Second forward test, Dec 1 step: which drawn accounts already had a Bot Bouncer listing before Dec 1, 2026.

DO NOT RUN BEFORE the first forward test is scored. This step reads Bot Bouncer listings from Nov 3 to Nov 30,
which are the first test's outcomes. The script refuses to start unless docs/forward-test-results.md exists in
the repo (the first test's results file), and it must be told which listing files to read.

An account is left out of the cohort if r/BotBouncer has a listing of any kind for it (banned, pending, organic,
purged, unflaired, ...) created before Dec 1, 2026 00:00 ET. Listings created on or after Dec 1 are ignored here:
they are this test's outcome and are not looked at (only counted as "ignored").

The listing files given must together cover Nov 3 through Nov 30 (the script checks the days it sees). Listings
before Nov 3 were already removed at the draw.

Writes <data>/forward_test_2/listed_before_dec1_private.txt (private: usernames of drawn accounts with a listing)
and exclusion_summary.json (counts and the input files' sha256). Prints counts only.

Usage: python -I scripts/fwd2/exclude_listed.py <BotBouncer posts zip or jsonl> [more files ...]
"""
import json, os, sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fwd2 as F
C = F.C
sys.path.insert(0, os.path.join(C.REPO, "scripts"))
import bb_inventory as bi  # noqa: E402


def main():
    files = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not files:
        sys.exit(__doc__)
    if not os.path.exists(os.path.join(C.REPO, "docs", "forward-test-results.md")):
        sys.exit("docs/forward-test-results.md does not exist: score the first forward test and commit its results "
                 "before this step, which reads the same Nov 3-30 listings.")
    if os.path.exists(F.EXCLUDED):
        sys.exit("the exclusion file already exists; not writing it again")
    drawn = {u.lower(): u for u in F.read_users()}
    first, days, ignored, n, last_hour = {}, set(), 0, 0, False
    for r in bi.iter_records(files):
        try:
            t = float(r.get("created_utc") or 0)
        except (TypeError, ValueError):
            continue
        n += 1
        if t >= F.OUTCOME_START:
            ignored += 1          # this test's outcome window: not read
            continue
        if t >= F.OLD_TEST_START:
            days.add(datetime.fromtimestamp(t, F.ET).strftime("%Y-%m-%d"))
            last_hour = last_hour or t >= F.OUTCOME_START - 3600
        u = bi.extract_username(r)
        if u and u.lower() in drawn:
            first[u.lower()] = min(first.get(u.lower(), t), t)
    want = {f"2026-11-{d:02d}" for d in range(3, 31)}
    missing = sorted(want - days)
    if missing:
        sys.exit(f"the files do not cover every day from Nov 3 to Nov 30; no listing seen on: {', '.join(missing)}")
    # review finding 5 (Dec 2 2026): every day present does not mean the last hour is; Nov 2026 had >= 57 listings
    # in every hour, so an empty final hour means the pull stopped early
    if not last_hour:
        sys.exit("no listing in the final hour before Dec 1: the pull probably stopped an hour early "
                 "(re-pull with --utc-offset -5)")
    with open(F.EXCLUDED, "w", encoding="utf-8", newline="\n") as fh:
        for k in sorted(first):
            fh.write(drawn[k] + "\n")
    out = {"listing_records_read": n, "ignored_dated_dec1_or_later": ignored, "drawn": len(drawn),
           "drawn_with_a_listing_before_dec1": len(first),
           "inputs": {os.path.basename(f): F.sha256_file(f) for f in files}}
    json.dump(out, open(os.path.join(F.DIR, "exclusion_summary.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
