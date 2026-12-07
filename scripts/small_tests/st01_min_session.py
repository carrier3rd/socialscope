"""ST-01 MIN with a session null (development only; not a prediction).

Why: in st01_rhythm.py the minute-of-hour flag (MIN) used a chi-square test that assumes comments are independent.
People comment in bursts, so one session of a dozen comments within a few minutes clumps the minute-of-hour on its
own: shifting whole sessions still gave 45-50 flags against 64 real (dev notes, Dec 5 2026).

MIN2, fixed here before the run: an account is flagged when
  1. the plain MIN test flags it on the clumped side (chi-square p < ALPHA), and
  2. its chi-square statistic is larger than in every one of N_SHIFTS session-shifted copies of itself
     (sessions = runs of comments with gaps <= SESSION_GAP_S; each whole session moved by a random offset in
     [-1800, 1800) s, which re-draws its minute-of-hour while keeping the gaps inside it). p <= 1 / (N_SHIFTS + 1).
  The too-even side of the plain test is not used (bursts do not make comments too even).
Known blind spot, tested on purpose: a scheduler posting every 15 minutes in one long run is one session, so
shifting it keeps its pattern. Scenario sched_every15 measures how much that costs.
Planted: sched_quarter as in st01_rhythm.py (single comments at :00/:15/:30/:45); sched_every15 (runs of 4-12
comments 15 minutes apart starting on a quarter hour, any second). Chance checks: MIN2 on real comments with minutes
re-drawn within the hour, and with whole sessions shifted once.

Usage: python -I st01_min_session.py OUT.json WEEK_DIR [WEEK_DIR ...]
"""
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from same_second_baseline import load  # noqa: E402
from rhythm_reference import chi2_uniform_p, FINE_BINS_AT  # noqa: E402
from st01_rhythm import MIN_POSTS, ALPHA, SIZE, SEEDS, plant  # noqa: E402

SESSION_GAP_S = 1800
N_SHIFTS = 999
NULL_SEED = 7


def chi2_stat(ts):
    n = len(ts)
    bins = 60 if n >= FINE_BINS_AT else 6
    width = 3600 // bins
    c = Counter((t % 3600) // width for t in ts)
    e = n / bins
    return sum((c.get(b, 0) - e) ** 2 / e for b in range(bins))


def sessions(ts):
    ts = sorted(ts)
    out, cur = [], [ts[0]]
    for a, b in zip(ts, ts[1:]):
        if b - a > SESSION_GAP_S:
            out.append(cur)
            cur = [b]
        else:
            cur.append(b)
    out.append(cur)
    return out


def shift(sess, rnd):
    res = []
    for s in sess:
        off = rnd.randrange(-1800, 1800)
        res += [t + off for t in s]
    return res


def min2(ts, rnd):
    if chi2_uniform_p([t % 3600 for t in ts], 3600) >= ALPHA:
        return False
    obs = chi2_stat(ts)
    sess = sessions(ts)
    for _ in range(N_SHIFTS):
        if chi2_stat(shift(sess, rnd)) >= obs:
            return False
    return True


def count(accts, seed):
    rnd = random.Random(seed)
    return sum(min2(ts, rnd) for ts in accts.values())


def plant_every15(rnd, counts, t0, t1):
    out = {}
    for i in range(SIZE):
        n = rnd.choice(counts)
        ts = []
        while len(ts) < n:
            start = rnd.randrange(t0, t1)
            start = start - start % 900
            for k in range(rnd.randint(4, 12)):
                ts.append(start + 900 * k + rnd.randrange(60))
        out[f"__planted_every15_{i}"] = ts[:n]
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
    plain = sum(chi2_uniform_p([t % 3600 for t in ts], 3600) < ALPHA for ts in real.values())
    res = {"weeks": "+".join(Path(w).name for w in weeks), "unit": "comments", "accounts_eligible": len(real),
           "constants": {"SESSION_GAP_S": SESSION_GAP_S, "N_SHIFTS": N_SHIFTS, "ALPHA": ALPHA, "SIZE": SIZE},
           "real_plain_min_clumped": plain, "real_min2": count(real, NULL_SEED)}
    print(res, flush=True)
    rnd = random.Random(1)
    res["null_minutes_redrawn_min2"] = count({u: [t - t % 3600 + rnd.randrange(3600) for t in ts]
                                              for u, ts in real.items()}, NULL_SEED)
    rnd = random.Random(2)
    res["null_sessions_shifted_min2"] = count({u: shift(sessions(ts), rnd) for u, ts in real.items()}, NULL_SEED)
    print({k: res[k] for k in ("null_minutes_redrawn_min2", "null_sessions_shifted_min2")}, flush=True)
    res["planted"] = []
    for name in ("sched_quarter", "sched_every15"):
        for seed in SEEDS:
            r = random.Random(100 + seed)
            p = plant(r, name, counts, t0, t1) if name == "sched_quarter" else plant_every15(r, counts, t0, t1)
            m = {"scenario": name, "seed": seed, "min2_recall": count(p, NULL_SEED) / SIZE,
                 "plain_min_recall": sum(chi2_uniform_p([t % 3600 for t in ts], 3600) < ALPHA
                                         for ts in p.values()) / SIZE}
            res["planted"].append(m)
            print(m, flush=True)
    Path(out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
