"""ST-13 same-second co-posting: Reddit baseline (development only; not a prediction).

For each subreddit-week comment file (zipped JSONL from the weekly pulls), treat that week's commenters as one
group and report, in aggregate only:
  observed = share of comments posted in the same second as a comment by another account in the group;
  baseline = the same share after each comment's second is re-drawn at random within its own minute
             (keeps which minute every account was active; mean of 3 draws, seeds 1-3);
  ratio    = observed / baseline.
The Keller 2020 court-confirmed campaign gave 0.476 vs 0.067 (ratio ~7.1) under the same baseline.
Also reports a pooled group: all files of a week together.

Excludes author "[deleted]" and "AutoModerator". Never prints account names. Standard library only.

Usage: python -I same_second_baseline.py OUT.json WEEK_DIR [WEEK_DIR ...]
"""
import json
import random
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

SKIP = {"[deleted]", "AutoModerator"}
SEEDS = (1, 2, 3)


def share(rows):
    by = defaultdict(set)
    for u, t in rows:
        by[t].add(u)
    return sum(len(by[t]) > 1 for _, t in rows) / len(rows) if rows else 0.0


def redraw(rows, seed):
    rnd = random.Random(seed)
    return [(u, t - t % 60 + rnd.randrange(60)) for u, t in rows]


def measure(rows):
    obs = share(rows)
    base = sum(share(redraw(rows, s)) for s in SEEDS) / len(SEEDS)
    return {"comments": len(rows), "accounts": len({u for u, _ in rows}),
            "observed": round(obs, 4), "baseline": round(base, 4),
            "ratio": round(obs / base, 2) if base else None}


_SEEN_IDS = set()


def load(zp):
    rows = []
    with zipfile.ZipFile(zp) as z:
        for name in z.namelist():
            with z.open(name) as f:
                for line in f:
                    try:
                        d = json.loads(line)
                        u, t = d.get("author"), int(d.get("created_utc"))
                    except (ValueError, TypeError):
                        continue
                    # Dec 6 2026 (independent review): skip a comment id already loaded in this run, so that
                    # back-to-back weekly files cannot count a boundary comment twice.
                    cid = d.get("id")
                    if cid is not None:
                        if cid in _SEEN_IDS:
                            continue
                        _SEEN_IDS.add(cid)
                    if u and u not in SKIP:
                        rows.append((u, t))
    return rows


def main():
    out, dirs = sys.argv[1], sys.argv[2:]
    res = {"groups": [], "pooled": []}
    for d in dirs:
        pooled = []
        for zp in sorted(Path(d).glob("*_comments_*.zip")):
            rows = load(zp)
            pooled += rows
            m = measure(rows)
            m["file"] = zp.name
            res["groups"].append(m)
            print(m)
        m = measure(pooled)
        m["week_dir"] = Path(d).name
        res["pooled"].append(m)
        print("POOLED", m)
    Path(out).write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
