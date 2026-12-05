"""Timing-rhythm reference check (small-tests ledger ST-01, development only; not a prediction).

Reads a CSV of posts (one row per post: an account column and a UTC timestamp column) from a reference
group and reports, in aggregate only:
  - group rhythm: share of posts by local hour and weekday (local = UTC + --tz-hours);
  - per-account Zhang & Paxson (2011) chi-square tests for uniform second-of-minute and minute-of-hour
    (accounts with >= 30 posts; 60 bins if >= 300 posts, else 6; flag two-sided at 0.001:
    p < 0.001 "clumped", p > 0.999 "too even");
  - same-second share: posts that land in the same second as a post by another account in the group.

Never prints account names. Standard library only.

Usage: python -I rhythm_reference.py CSV --user-col user_name --time-col date --tz-hours 9 --label nis --out OUT.json
"""
import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

MIN_POSTS = 30          # Zhang & Paxson 2011
FINE_BINS_AT = 300      # 60 bins at or above this many posts, else 6
ALPHA = 0.001           # two-sided: p < ALPHA or p > 1 - ALPHA


def _gammaincc(a, x):
    """Regularized upper incomplete gamma Q(a, x) (Numerical Recipes series / continued fraction)."""
    if x <= 0:
        return 1.0
    gln = math.lgamma(a)
    if x < a + 1:
        s, term, n = 1.0 / a, 1.0 / a, a
        for _ in range(10000):
            n += 1
            term *= x / n
            s += term
            if abs(term) < abs(s) * 1e-15:
                break
        return max(0.0, 1.0 - s * math.exp(-x + a * math.log(x) - gln))
    b, c, d = x + 1 - a, 1e300, 1 / (x + 1 - a)
    h = d
    for i in range(1, 10000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = 1e-300 if abs(d) < 1e-300 else d
        c = b + an / c
        c = 1e-300 if abs(c) < 1e-300 else c
        d = 1 / d
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-15:
            break
    return math.exp(-x + a * math.log(x) - gln) * h


def chi2_uniform_p(values, period):
    n = len(values)
    bins = 60 if n >= FINE_BINS_AT else 6
    width = period // bins
    counts = Counter(v // width for v in values)
    exp = n / bins
    stat = sum((counts.get(b, 0) - exp) ** 2 / exp for b in range(bins))
    return _gammaincc((bins - 1) / 2, stat / 2)


def parse_time(s):
    s = s.strip().replace("Z", "").replace("T", " ")
    return datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--user-col", required=True)
    ap.add_argument("--time-col", required=True)
    ap.add_argument("--tz-hours", type=float, required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    posts = defaultdict(list)
    bad = 0
    with open(a.csv, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            try:
                posts[row[a.user_col]].append(parse_time(row[a.time_col]))
            except (KeyError, ValueError):
                bad += 1
    tz = timedelta(hours=a.tz_hours)
    all_t = [t for ts in posts.values() for t in ts]
    n = len(all_t)

    hours = Counter((t + tz).hour for t in all_t)
    wdays = Counter((t + tz).weekday() for t in all_t)  # Monday = 0
    office = sum(hours[h] for h in range(9, 18))         # 09:00-17:59 local
    weekend = wdays[5] + wdays[6]

    # same second, different account
    by_sec = defaultdict(set)
    for u, ts in posts.items():
        for t in ts:
            by_sec[t].add(u)
    same_sec = sum(len([1 for t in ts if len(by_sec[t]) > 1]) for ts in posts.values())

    res = {"sec": Counter(), "min": Counter(), "either": 0, "tested": 0}
    for ts in posts.values():
        if len(ts) < MIN_POSTS:
            continue
        res["tested"] += 1
        flags = []
        for key, vals, period in (("sec", [t.second for t in ts], 60),
                                  ("min", [t.minute * 60 + t.second for t in ts], 3600)):
            p = chi2_uniform_p(vals, period)
            tag = "clumped" if p < ALPHA else ("too_even" if p > 1 - ALPHA else "ok")
            res[key][tag] += 1
            flags.append(tag != "ok")
        res["either"] += any(flags)

    out = {
        "label": a.label, "rows_bad": bad, "posts": n, "accounts": len(posts),
        "first": min(all_t).isoformat() if all_t else None, "last": max(all_t).isoformat() if all_t else None,
        "tz_hours": a.tz_hours,
        "hour_share": {h: round(hours[h] / n, 4) for h in range(24)},
        "weekday_share_mon0": {d: round(wdays[d] / n, 4) for d in range(7)},
        "office_hours_share_9_18": round(office / n, 4), "uniform_office_share": round(9 / 24, 4),
        "weekend_share": round(weekend / n, 4), "uniform_weekend_share": round(2 / 7, 4),
        "same_second_other_account_share": round(same_sec / n, 4),
        "zp_accounts_tested": res["tested"],
        "zp_second_of_minute": dict(res["sec"]), "zp_minute_of_hour": dict(res["min"]),
        "zp_flagged_either": res["either"],
    }
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({k: v for k, v in out.items() if k not in ("hour_share", "weekday_share_mon0")}, indent=1))
    print("hour_share", out["hour_share"])
    print("weekday_share", out["weekday_share_mon0"])


if __name__ == "__main__":
    main()
