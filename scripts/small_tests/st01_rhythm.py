"""ST-01 timing rhythm on Reddit dev weeks, account level, with planted accounts (development only; not a
prediction).

Unit: comments. Accounts with >= MIN_POSTS comments in the pooled weeks (all subreddit files in each WEEK_DIR).
Four per-account flags, all fixed here before the first run:
  SEC   second-of-minute not uniform (Zhang & Paxson 2011 chi-square, two-sided at ALPHA; code shared with
        rhythm_reference.py). Bot sign: scheduled posting.
  MIN   minute-of-hour not uniform (same test). Scheduled posting; Zhang & Paxson also saw it in scheduled humans.
  SLEEP no daily sleep gap: >= SLEEP_MIN_POSTS comments and no run of >= SLEEP_GAP_H consecutive hours of the day
        (circular, UTC) without a comment. Bot sign (or a shared account).
  OFFICE office job: for the best whole-hour time zone (UTC-12 .. UTC+14), >= OFFICE_SHARE of comments fall on
        weekdays 09:00-17:59 local, with >= OFFICE_MIN_POSTS comments. Paid sign. The court-confirmed Korean
        operation had only 60% of posts in office hours (dev notes, Keller check), so this flag is expected to miss
        realistic paid accounts; that is one of the things this run checks.
Planted accounts (SIZE each, comment counts drawn from the real eligible accounts' counts; times uniform in the
pooled weeks unless the scenario says otherwise):
  sched_exact   every comment at second 0-2 of its minute (a scheduler).
  sched_quarter every comment at minute 0, 15, 30 or 45, any second.
  no_sleep      times uniform over the whole span (24/7).
  office_strict weekdays 09:00-17:59 UTC+3 only.
  office_keller 60% weekdays 09:00-17:59 UTC+3, 21% weekday evenings 18:00-23:59, 19% weekends 09:00-23:59 (the
                Keller shares; off-hours kept to waking hours, fixed after the one-subreddit smoke test, before
                any full run, because night-time off-hours made these accounts look sleepless).
Chance check: SEC and MIN flags again after every real comment's second (minute) is re-drawn within its minute
(hour). SLEEP and OFFICE have no shuffle null: their real-data rate is reported as the false-flag rate among
ordinary accounts (some real people do work office hours or comment at all hours).
Output: aggregate counts only; no account names.

Usage: python -I st01_rhythm.py OUT.json WEEK_DIR [WEEK_DIR ...]
"""
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from same_second_baseline import load  # noqa: E402
from rhythm_reference import chi2_uniform_p  # noqa: E402

MIN_POSTS = 30          # Zhang & Paxson 2011
ALPHA = 0.001           # two-sided, as in rhythm_reference.py
SLEEP_MIN_POSTS = 100
SLEEP_GAP_H = 4
OFFICE_SHARE = 0.85
OFFICE_MIN_POSTS = 60
SIZE = 20
SEEDS = (1, 2, 3)
SCENARIOS = ("sched_exact", "sched_quarter", "no_sleep", "office_strict", "office_keller")


def two_sided(p):
    return p < ALPHA or p > 1 - ALPHA


def is_weekday(t):
    return (t // 86400 + 3) % 7 < 5   # 1970-01-01 was a Thursday


def office_share(ts):
    best = 0.0
    for off in range(-12, 15):
        n = sum(1 for t in ts if is_weekday(t + off * 3600) and 9 <= ((t + off * 3600) % 86400) // 3600 < 18)
        best = max(best, n / len(ts))
    return best


def flags(ts):
    f = set()
    if two_sided(chi2_uniform_p([t % 60 for t in ts], 60)):
        f.add("SEC")
    if two_sided(chi2_uniform_p([t % 3600 for t in ts], 3600)):
        f.add("MIN")
    if len(ts) >= SLEEP_MIN_POSTS:
        hours = {(t % 86400) // 3600 for t in ts}
        run = best = 0
        for h in list(range(24)) * 2:
            run = run + 1 if h not in hours else 0
            best = max(best, run)
        if min(best, 24) < SLEEP_GAP_H:
            f.add("SLEEP")
    if len(ts) >= OFFICE_MIN_POSTS and office_share(ts) >= OFFICE_SHARE:
        f.add("OFFICE")
    return f


def count_flags(accts):
    c = Counter()
    for ts in accts.values():
        fl = flags(ts)
        c.update(fl)
        c["any"] += bool(fl)
    return {k: c.get(k, 0) for k in ("SEC", "MIN", "SLEEP", "OFFICE", "any")}


def plant(rnd, name, counts, t0, t1):
    out = {}
    for i in range(SIZE):
        n = rnd.choice(counts)
        ts = []
        while len(ts) < n:
            t = rnd.randrange(t0, t1)
            if name == "sched_exact":
                t = t - t % 60 + rnd.randint(0, 2)
            elif name == "sched_quarter":
                t = t - t % 3600 + 900 * rnd.randint(0, 3) + rnd.randrange(60)
            elif name in ("office_strict", "office_keller"):
                loc = t + 3 * 3600
                office = is_weekday(loc) and 9 <= (loc % 86400) // 3600 < 18
                if name == "office_strict" and not office:
                    continue
                if name == "office_keller":
                    want = rnd.random()
                    kind = "office" if want < 0.60 else ("weekday_other" if want < 0.81 else "weekend")
                    h = (loc % 86400) // 3600
                    have = ("office" if office else ("weekday_other" if is_weekday(loc) and h >= 18 else
                            ("weekend" if not is_weekday(loc) and h >= 9 else None)))
                    if kind != have:
                        continue
            ts.append(t)
        out[f"__planted_{name}_{i}"] = ts
    return out


def main():
    out, weeks = sys.argv[1], sys.argv[2:]
    per = defaultdict(list)
    for week in weeks:
        for zp in sorted(Path(week).glob("*_comments_*.zip")):
            for u, t in load(zp):
                per[u].append(t)
    allt = [t for ts in per.values() for t in ts]
    t0, t1 = min(allt), max(allt)
    real = {u: ts for u, ts in per.items() if len(ts) >= MIN_POSTS}
    counts = [len(ts) for ts in real.values()]
    res = {"weeks": "+".join(Path(w).name for w in weeks), "unit": "comments", "accounts_all": len(per),
           "accounts_eligible": len(real), "constants": {"MIN_POSTS": MIN_POSTS, "ALPHA": ALPHA,
           "SLEEP_MIN_POSTS": SLEEP_MIN_POSTS, "SLEEP_GAP_H": SLEEP_GAP_H, "OFFICE_SHARE": OFFICE_SHARE,
           "OFFICE_MIN_POSTS": OFFICE_MIN_POSTS, "SIZE": SIZE},
           "eligible_with_sleep_min": sum(1 for c in counts if c >= SLEEP_MIN_POSTS),
           "eligible_with_office_min": sum(1 for c in counts if c >= OFFICE_MIN_POSTS)}
    res["real"] = count_flags(real)
    print(res, flush=True)
    rnd = random.Random(1)
    sec = {u: [t - t % 60 + rnd.randrange(60) for t in ts] for u, ts in real.items()}
    res["real_seconds_redrawn"] = {"SEC": count_flags(sec)["SEC"]}
    mn = {u: [t - t % 3600 + rnd.randrange(3600) for t in ts] for u, ts in real.items()}
    res["real_minutes_redrawn"] = {"MIN": count_flags(mn)["MIN"]}
    print(res["real_seconds_redrawn"], res["real_minutes_redrawn"], flush=True)
    res["planted"] = []
    for name in SCENARIOS:
        for seed in SEEDS:
            p = plant(random.Random(100 + seed), name, counts, t0, t1)
            m = {"scenario": name, "seed": seed, **{k: v / SIZE for k, v in count_flags(p).items()}}
            res["planted"].append(m)
            print(m, flush=True)
    Path(out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
