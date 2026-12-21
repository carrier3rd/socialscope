#!/usr/bin/env python3
"""Build the member table that crosslinks.py --member-table reads (added Nov 30 2026).

One row per (sub, hashed author, UTC day) on which that author commented in that sub, from comment dumps:
the lookback pull (scripts/pull_lookback.py) plus the panel weeks being scored. Authors are stored as
HMAC-SHA256 with the socialscope salt, first 16 hex characters, so the table holds no usernames; the salt is read,
never printed. A sidecar <out>.meta.json records which days each sub covers, so crosslinks.py can mark links whose
30-day lookback is incomplete. Build once and reuse it for every crosslinks run over those weeks.

Sealed window (owner's decision, Nov 30 2026: "Skip the sealed days"): nothing posted Oct 6-19 2026 (US Eastern)
is read. Every input name must carry a YYYY-MM-DD_to_YYYY-MM-DD date range (as the panel and lookback pulls
write); a name without a parseable range (for example a monthly dump), or one whose range overlaps that window,
is refused before any file is opened. A comment from inside the window in any file stops the build with nothing
written. The UTC days touching the window
(Oct 6 to Oct 20) are never counted as covered, so crosslinks.py marks affected links lookback_short.

Usage, from ~/socialscope:
    python3 -I scripts/member_table.py ~/socialscope_data/reddit_pulls/lookback/*/r_*_comments_*.zip \
        ~/socialscope_data/reddit_pulls/nov17/*/r_*_comments_*.zip -o ~/socialscope_data/crosslinks/member_table.tsv.gz
"""
import argparse, glob, gzip, hashlib, hmac, json, os, re, sys, time
from collections import defaultdict
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reddit_io import SKIP, iter_records

DAY = 86400
DEFAULT_SALT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".socialscope_salt")
# Oct 6 2026 00:00 EDT to Oct 20 2026 00:00 EDT, as unix seconds (EDT = UTC-4 through Nov 1).
SEALED_TS = (1791259200, 1792468800)
SEALED_DAYS = range(SEALED_TS[0] // DAY, SEALED_TS[1] // DAY + 1)   # UTC days that touch the window
LABEL = re.compile(r"(\d{4}-\d{2}-\d{2})_to_(\d{4}-\d{2}-\d{2})")


class SealedData(Exception):
    """An input holds or may hold posts from the sealed Oct 6-19 2026 window."""


def check_names(paths):
    """Refuse, before opening anything, any file whose name has no parseable <first>_to_<last day> date range
    (its dates cannot be checked first), a reversed or impossible range, or a range overlapping Oct 6-19 2026."""
    for p in paths:
        base = os.path.basename(p)
        labels = LABEL.findall(base)
        if not labels:
            raise SealedData(f"{base} has no YYYY-MM-DD_to_YYYY-MM-DD date range in its name, so it may hold "
                             "sealed days; refused unopened")
        for first, last in labels:
            try:
                date.fromisoformat(first), date.fromisoformat(last)
            except ValueError:
                raise SealedData(f"{base} has a date range that is not a real date; refused unopened")
            if first > last:
                raise SealedData(f"{base} has a reversed date range; refused unopened")
            if first <= "2026-10-19" and last >= "2026-10-06":
                raise SealedData(f"{base} covers the sealed Oct 6-19 2026 window; leave it out")


def read_salt(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read().strip()


def author_key(author, salt):
    return hmac.new(salt.encode("utf-8"), author.encode("utf-8"), hashlib.sha256).hexdigest()[:16]


def day_of(ts):
    return int(float(ts) // DAY)


def runs(days):
    """Sorted day ints -> [[first, last], ...] runs of consecutive days."""
    out = []
    for d in sorted(days):
        if out and out[-1][1] == d - 1:
            out[-1][1] = d
        else:
            out.append([d, d])
    return out


def build(paths, out, salt_path=DEFAULT_SALT):
    files = [f for p in paths for f in (sorted(glob.glob(p)) or [p])]
    check_names(files)
    salt = read_salt(salt_path)
    rows = set()
    covered = defaultdict(set)
    n = 0
    for r in iter_records(files):
        if r.get("created_utc") is not None and SEALED_TS[0] <= float(r["created_utc"]) < SEALED_TS[1]:
            raise SealedData("an input holds an item from the sealed Oct 6-19 2026 window; nothing was written")
        if "title" in r or r.get("author") in SKIP or not r.get("subreddit") or r.get("created_utc") is None:
            continue   # comments only, as in the paper
        sub, d = str(r["subreddit"]).lower(), day_of(r["created_utc"])
        rows.add((sub, author_key(r["author"], salt), d))
        if d not in SEALED_DAYS:
            covered[sub].add(d)
        n += 1
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with gzip.open(out, "wt", encoding="utf-8") as fh:
        fh.write("sub\tauthor_key\tday\n")
        for sub, key, d in sorted(rows):
            fh.write(f"{sub}\t{key}\t{d}\n")
    meta = {"built_utc": int(time.time()), "comments_read": n, "rows": len(rows),
            "author_key": "hmac-sha256(socialscope salt, author)[:16]", "day": "floor(created_utc / 86400), UTC",
            "inputs": sorted({os.path.basename(p) for p in files}),
            "sealed_left_out": "2026-10-06 to 2026-10-19 US Eastern; UTC days Oct 6-20 not counted as covered",
            "covered_days": {s: runs(ds) for s, ds in sorted(covered.items())}}
    with open(out + ".meta.json", "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=1)
    return meta


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("-o", "--out", default=os.path.expanduser("~/socialscope_data/crosslinks/member_table.tsv.gz"))
    ap.add_argument("--salt", default=DEFAULT_SALT, help="salt file (read, never printed)")
    a = ap.parse_args(argv)
    try:
        meta = build(a.inputs, a.out, a.salt)
    except SealedData as e:
        sys.exit(f"refused: {e}")
    print(f"read {meta['comments_read']:,} comments; wrote {meta['rows']:,} rows to {a.out}")
    for s, rs in meta["covered_days"].items():
        gaps = len(rs) - 1
        print(f"  r/{s}: days {rs[0][0]}..{rs[-1][1]}" + (f", {gaps} gap(s)" if gaps else ""))


if __name__ == "__main__":
    main()
