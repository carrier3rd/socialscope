#!/usr/bin/env python3
"""Lookback pull for Kumar et al. 2018's member rule in crosslinks.py (added Nov 30 2026).

Kumar counts someone as a source member of a cross-link if they commented in the source sub, and not in the
target sub, in the 30 days before the link (ignoring the 3 days next to it). A panel week alone can't show that,
so this pulls the 30 days before each week, comments only and only id, author, subreddit and created_utc.
Then scripts/member_table.py turns lookback + week into the table crosslinks.py reads.

Usage, from ~/socialscope:
    python3 -I scripts/pull_lookback.py 2026-11-17 [2026-11-24 ...] [--skip 2026-10-06 2026-10-20]
Each date is a panel week's start; the pull covers start-30 days .. start (end exclusive). Overlapping
lookbacks are merged so no day is pulled twice. The sealed window Oct 6-19 2026 (US Eastern) is never pulled,
by the owner's decision of Nov 30 2026; there is no option to include it. --skip leaves out further ranges
(end exclusive; repeatable). Links whose 30 days touch a left-out range get lookback_short in crosslinks.csv.
Writes to ~/socialscope_data/reddit_pulls/lookback/<start>_to_<last day>/. Rerun to resume, like pull_week.py.
"""
import argparse, os, sys
from datetime import date, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Same 18 subs as scripts/pull_week.py (copied: that script runs on import).
SUBS = ["Asmongold", "Conservative", "Destiny", "Hasan_Piker", "IsraelPalestine", "LeftoversH3", "LivestreamFail",
        "Palestine", "PoliticalCompassMemes", "TankieTheDeprogram", "atrioc", "dsa", "h3h3productions", "neoliberal",
        "samharris", "thebulwark", "thedavidpakmanshow", "ukraine"]
FIELDS = "id,author,subreddit,created_utc"
LOOKBACK_DAYS = 30
# Sealed by the owner (Nov 30 2026: "Skip the sealed days"): nothing posted Oct 6-19 2026 is read for membership.
SEALED = (date(2026, 10, 6), date(2026, 10, 20))   # first day, end (exclusive), US Eastern dates as in arctic.py


def ranges_to_pull(starts, skips=(), days=LOOKBACK_DAYS):
    """Union of [start - days, start) over starts, minus skips and always minus SEALED, as sorted (first, end)
    date pairs, end exclusive."""
    want = set()
    for s in starts:
        want |= {s - timedelta(days=k) for k in range(1, days + 1)}
    for a, b in list(skips) + [SEALED]:
        want -= {a + timedelta(days=k) for k in range((b - a).days)}
    out = []
    for d in sorted(want):
        if out and out[-1][1] == d:
            out[-1][1] = d + timedelta(days=1)
        else:
            out.append([d, d + timedelta(days=1)])
    return [tuple(r) for r in out]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("starts", nargs="+", help="panel week start dates, YYYY-MM-DD")
    ap.add_argument("--skip", nargs=2, action="append", default=[], metavar=("FIRST", "END"),
                    help="leave out FIRST .. END (end exclusive); repeatable")
    ap.add_argument("--subs", default=",".join(SUBS))
    ap.add_argument("--out", default=os.path.expanduser("~/socialscope_data/reddit_pulls/lookback"))
    ap.add_argument("--dry-run", action="store_true", help="print the date ranges and stop")
    a = ap.parse_args(argv)
    starts = [date.fromisoformat(s) for s in a.starts]
    skips = [(date.fromisoformat(x), date.fromisoformat(y)) for x, y in a.skip]
    ranges = ranges_to_pull(starts, skips)
    for first, end in ranges:
        print(f"lookback range {first} .. {end - timedelta(days=1)}")
    if a.dry_run:
        return ranges
    from socialscope import arctic
    subs = [s.strip() for s in a.subs.split(",") if s.strip()]
    for first, end in ranges:
        arctic.pull_subreddits(subs, first.isoformat(), end.isoformat(), kinds=("comments",), out_dir=a.out,
                               fields=FIELDS)
    print("lookback pass done; rerun until no 'stopped:' lines, then run scripts/member_table.py")
    return ranges


if __name__ == "__main__":
    main()
