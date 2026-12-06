#!/usr/bin/env python3
"""Find what an earlier reddit_pull.py run lost at page edges, without touching the original files.

Until Dec 6 2026 the pullers lost the items that shared a page's last second but came on the next page, and
anything at exactly the pull's first second (about 0.05% of comments; see test/test_puller_page_edge.py). This
lists the same subreddit and days again with the fixed puller and saves every item whose id the original zip
does not have:

    <out>/<name>.gapfill.jsonl     the missing items, same fields as the original
    <out>/gapfill_manifest.tsv     one row per zip: counts, and how many of the additions look like the bug

The unit is items (comments or posts), one row per zip. The original zips are only read. Additions are sorted
into: first second of the pull, same second as an item the original has (the page-edge signature), and other
(items the archive gained since, e.g. late ingest). Items the original has but the archive no longer returns
are counted, never removed.

    python scripts/pull_gapfill.py --utc-offset -4 --out D:/gapfill/2026-07-01_to_2026-07-07 path/to/week_folder

--utc-offset must be the one the original pull used (-4 unless it was run with --utc-offset). A zip with a row
in the manifest is skipped, and a half-done listing resumes, so a stopped run can simply be started again."""
import argparse
import collections
import json
import os
import re
import sys
import time
import zipfile
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reddit_pull  # noqa: E402

NAME = re.compile(r"^r_(?P<sub>.+)_(?P<kind>posts|comments)_(?P<start>\d{4}-\d\d-\d\d)_to_(?P<last>\d{4}-\d\d-\d\d)$")
COLUMNS = ("file", "checked", "start", "end_exclusive", "utc_offset", "original", "listed_now", "added",
           "added_first_second", "added_same_second_as_original", "added_other", "original_not_listed_now")


def bounds(start_day, last_day, utc_offset):
    end_day = datetime.fromordinal(datetime.fromisoformat(last_day).toordinal() + 1).date().isoformat()
    s, e = reddit_pull.day_bounds(start_day, end_day, utc_offset)
    return int(s), int(e), end_day


def read_original(zpath):
    """{id: second} for every item in the zip."""
    have = {}
    with zipfile.ZipFile(zpath) as z:
        inner = [n for n in z.namelist() if n.endswith(".jsonl")]
        if len(inner) != 1:
            raise ValueError(f"expected one .jsonl inside, found {len(inner)}")
        with z.open(inner[0]) as fh:
            for line in fh:
                if line.strip():
                    r = json.loads(line)
                    have[r["id"]] = int(float(r["created_utc"]))
    return have


def sort_additions(have, listed, start):
    """Split the listed items the original lacks. Returns (added records, counts by reason)."""
    seconds = collections.Counter(have.values())
    added, why = [], collections.Counter()
    for r in listed:
        if r["id"] in have:
            continue
        t = int(float(r["created_utc"]))
        why["first_second" if t == start else "same_second" if seconds[t] else "other"] += 1
        added.append(r)
    return added, why


def gapfill_one(zpath, out_dir, utc_offset, pause):
    name = os.path.basename(zpath)[:-4]
    m = NAME.match(name)
    if not m:
        raise ValueError("file name is not r_<sub>_<kind>_<start>_to_<last day>.zip")
    start, end, end_day = bounds(m["start"], m["last"], utc_offset)
    have = read_original(zpath)
    outside = sum(not (start <= t < end) for t in have.values())
    if outside:
        raise ValueError(f"{outside} original items lie outside the days in the name at UTC offset "
                         f"{utc_offset:g}: wrong --utc-offset?")
    first_fields = None
    with zipfile.ZipFile(zpath) as z, z.open(z.namelist()[0]) as fh:
        line = fh.readline()
        if line.strip():
            first_fields = set(json.loads(line))
    kind = m["kind"]
    wanted = reddit_pull.FIELDS[kind]
    if first_fields is not None and not first_fields <= set(wanted.split(",")):
        wanted = None   # the original kept every field (--all-fields)
    listing = os.path.join(out_dir, name + ".listing.tmp.jsonl")
    reddit_pull.pull(kind, m["sub"], start, end, listing, wanted, pause)
    with open(listing, encoding="utf-8") as fh:
        listed = [json.loads(line) for line in fh if line.strip()]
    ids_now = {r["id"] for r in listed}
    if len(ids_now) != len(listed):
        raise ValueError("the new listing holds an id twice")
    added, why = sort_additions(have, listed, start)
    tmp = os.path.join(out_dir, name + ".gapfill.jsonl.part")
    with open(tmp, "w", encoding="utf-8") as fh:
        for r in added:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, os.path.join(out_dir, name + ".gapfill.jsonl"))
    os.remove(listing)
    return {"file": name + ".zip", "checked": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "start": m["start"],
            "end_exclusive": end_day, "utc_offset": f"{utc_offset:g}", "original": len(have),
            "listed_now": len(listed), "added": len(added), "added_first_second": why["first_second"],
            "added_same_second_as_original": why["same_second"], "added_other": why["other"],
            "original_not_listed_now": len(set(have) - ids_now)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="zips made by reddit_pull.py, or folders of them")
    ap.add_argument("--out", required=True, help="folder for the gap-fill files (not the folder of the originals)")
    ap.add_argument("--utc-offset", type=float, required=True, help="the offset the original pull used (-4 or -5)")
    ap.add_argument("--kinds", nargs="+", default=["comments", "posts"], choices=["posts", "comments"])
    ap.add_argument("--pause", type=float, default=1.0, help="seconds between requests")
    a = ap.parse_args()

    zips = []
    for p in a.paths:
        zips += sorted(os.path.join(p, f) for f in os.listdir(p) if f.endswith(".zip")) if os.path.isdir(p) else [p]
    zips = [z for z in zips if any(f"_{k}_" in os.path.basename(z) for k in a.kinds)]
    for z in zips:
        if os.path.abspath(os.path.dirname(z)) == os.path.abspath(a.out):
            sys.exit("--out must not be the folder that holds the original zips")
    os.makedirs(a.out, exist_ok=True)
    manifest, status = os.path.join(a.out, "gapfill_manifest.tsv"), os.path.join(a.out, "GAPFILL_STATUS.txt")
    done = set()
    if os.path.exists(manifest):
        with open(manifest, encoding="utf-8") as fh:
            done = {line.split("\t")[0] for line in fh}
    else:
        with open(manifest, "w", encoding="utf-8") as fh:
            fh.write("\t".join(COLUMNS) + "\n")

    def say(state, i, extra=""):
        with open(status, "w", encoding="utf-8") as fh:
            fh.write(f"pull_gapfill  state: {state}\nupdated: {time.strftime('%Y-%m-%d %H:%M:%S')}   pid: {os.getpid()}\n"
                     f"zips done: {i}/{len(zips)}   failed this run: {len(failed)}\n{extra}"
                     f"unit: items (comments or posts) the original zip lacks; originals are not changed\n")

    failed, t0, fresh = [], time.time(), 0
    say("running", sum(os.path.basename(z) in done for z in zips))
    for i, z in enumerate(zips, 1):
        if os.path.basename(z) in done:
            continue
        try:
            row = gapfill_one(z, a.out, a.utc_offset, a.pause)
        except Exception as e:   # one bad file must not stop the rest; it is named in the status file and at the end
            failed.append((os.path.basename(z), f"{type(e).__name__}: {e}"))
            print(f"  FAILED {os.path.basename(z)}: {type(e).__name__}: {e}")
        else:
            with open(manifest, "a", encoding="utf-8") as fh:
                fh.write("\t".join(str(row[c]) for c in COLUMNS) + "\n")
            print(f"  {row['file']}: original {row['original']:,}, added {row['added']} "
                  f"(first second {row['added_first_second']}, same second {row['added_same_second_as_original']}, "
                  f"other {row['added_other']}), gone since {row['original_not_listed_now']}")
        fresh += 1
        left = sum(os.path.basename(x) not in done for x in zips[i:])
        eta = time.strftime("%Y-%m-%d %H:%M", time.localtime(time.time() + (time.time() - t0) / fresh * left))
        say("running", i, f"ETA: {eta}\n" + "".join(f"FAILED {n}: {e}\n" for n, e in failed))
    say("FAILED on some zips (rerun to retry them)" if failed else "done", len(zips),
        "".join(f"FAILED {n}: {e}\n" for n, e in failed))
    print(f"done: {len(zips) - len(failed)} of {len(zips)} zips checked, {len(failed)} failed. Manifest: {manifest}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
