#!/usr/bin/env python3
"""Completeness check of one panel week's pull: counts only. Written Nov 30, 2026.

This is the only look at a week that is allowed before its predictions are committed (as in the Nov 10 check:
"file counts, duplicates, hourly gaps, deleted share; no account, flag or score was read"). It reads each record's
id, created_utc and whether the author field is "[deleted]", and nothing else: no account name is kept, compared or
counted, and no text is read. No Bot Bouncer file is touched.

  python -I scripts/weekly_botcheck/completeness.py 2026-11-17            prints the counts as JSON
  python -I scripts/weekly_botcheck/completeness.py --dir <folder> 2026-11-17   the same for a pull in another folder

"ok" is true when all 36 files (18 subs, posts and comments) are there as zips that pass their CRC check, no
unfinished .jsonl is left, no record lies outside the week, and no hour of the week is without a comment.
The week is Tuesday 00:00 to the next Tuesday 00:00 US Eastern as socialscope.arctic counts it (EST in winter), the
boundary the panel pull itself uses; first_record and last_record show where the data really starts and ends.
Exit code 0 when ok, 1 when not.
"""
import glob, json, os, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wbc as W
from socialscope import arctic  # noqa: E402

HOURS = 168          # a usual week; the two weeks a year with a clock change have 167 or 169 (see check)


def _gaps(hist):
    """(empty hours, longest run of empty hours) in a 168-slot list of counts."""
    empty = longest = run = 0
    for n in hist:
        if n:
            run = 0
        else:
            empty += 1
            run += 1
            longest = max(longest, run)
    return empty, longest


def check(week, subs=W.SUBS):
    d = week.pull_dir
    want = {f"r_{s}_{k}_{week.label}.zip": (s, k) for s in subs for k in W.KINDS}
    have = sorted(os.path.basename(p) for p in glob.glob(os.path.join(d, "*.zip")))
    out = {"week": week.label, "folder_found": os.path.isdir(d), "zips": len(have), "zips_expected": len(want),
           "missing": sorted(set(want) - set(have)), "unexpected": sorted(set(have) - set(want)),
           "unfinished_jsonl": len(glob.glob(os.path.join(d, "*.jsonl"))), "failed_crc": []}
    HOURS = round((week.t1 - week.t0) / 3600)
    out["hours_in_week"] = HOURS
    kinds = {k: {"records": 0, "duplicate_ids": 0, "outside_week": 0, "no_time": 0, "deleted_author": 0,
                 "hours": [0] * HOURS} for k in W.KINDS}
    span = [None, None]
    ids = {k: set() for k in W.KINDS}
    per_sub = {}
    for name in have:
        if name not in want:
            continue
        sub, kind = want[name]
        K = kinds[kind]
        hist, n = [0] * HOURS, 0
        try:
            with zipfile.ZipFile(os.path.join(d, name)) as z:
                if z.testzip() is not None:
                    out["failed_crc"].append(name)
                    continue
                for member in z.namelist():
                    with z.open(member) as fh:
                        for line in fh:
                            try:
                                r = json.loads(line)
                            except json.JSONDecodeError:
                                continue
                            n += 1
                            i = r.get("id")
                            if i in ids[kind]:
                                K["duplicate_ids"] += 1
                            else:
                                ids[kind].add(i)
                            if r.get("author") == "[deleted]":
                                K["deleted_author"] += 1
                            try:
                                t = float(r.get("created_utc"))
                            except (TypeError, ValueError):
                                K["no_time"] += 1
                                continue
                            span[0] = t if span[0] is None or t < span[0] else span[0]
                            span[1] = t if span[1] is None or t > span[1] else span[1]
                            if not week.t0 <= t < week.t1:
                                K["outside_week"] += 1
                                continue
                            h = min(HOURS - 1, int((t - week.t0) // 3600))
                            hist[h] += 1
                            K["hours"][h] += 1
        except zipfile.BadZipFile:
            out["failed_crc"].append(name)
            continue
        K["records"] += n
        empty, longest = _gaps(hist)
        per_sub.setdefault(sub, {})[kind] = {"records": n, "empty_hours": empty, "longest_gap_hours": longest}
    for k, K in kinds.items():
        empty, longest = _gaps(K.pop("hours"))
        K["empty_hours_of_168"], K["longest_gap_hours"] = empty, longest      # key name kept; see hours_in_week
        K["deleted_author_share"] = round(K["deleted_author"] / K["records"], 4) if K["records"] else None
    out["kinds"] = kinds
    out["week_starts"], out["week_ends"] = arctic._fmt(week.t0) + " ET", arctic._fmt(week.t1) + " ET (exclusive)"
    out["first_record"] = arctic._fmt(span[0]) + " ET" if span[0] is not None else None
    out["last_record"] = arctic._fmt(span[1]) + " ET" if span[1] is not None else None
    out["per_sub"] = per_sub
    # a busy sub (5,000+ comments in the week) silent for 6+ hours in a row is worth a look; not part of "ok"
    out["busy_subs_with_a_6h_gap"] = sorted(s for s, v in per_sub.items()
                                            if v.get("comments", {}).get("records", 0) >= 5000
                                            and v["comments"]["longest_gap_hours"] >= 6)
    out["ok"] = bool(out["folder_found"] and not out["missing"] and not out["unfinished_jsonl"]
                     and not out["failed_crc"] and all(K["outside_week"] == 0 for K in kinds.values())
                     and kinds["comments"]["records"] > 0 and kinds["comments"]["empty_hours_of_168"] == 0)
    return out


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    data = None
    if "--dir" in argv:
        data = argv[argv.index("--dir") + 1]
        args = [a for a in args if a != data]
    if len(args) != 1:
        sys.exit(__doc__)
    week = W.Week(args[0])
    if data:
        week.pull_dir = data
    out = check(week)
    print(json.dumps(out, indent=1))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
