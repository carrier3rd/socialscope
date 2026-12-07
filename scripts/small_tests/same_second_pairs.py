"""ST-13 same-second co-posting, pair level, with planted operations (development only; not a prediction).

Background: one week of real comments (all subreddit files in WEEK_DIR pooled). For every pair of accounts,
  obs    = number of distinct seconds in which both posted;
  lambda = expected count by chance = sum over minutes where both posted of (nA * nB) / 60
           (nA, nB = their comments in that minute; each comment's second treated as uniform in its minute);
a pair is flagged when obs >= MIN_OBS and Poisson P(X >= obs | lambda) < ALPHA / (number of pairs with obs >= 1).
Flagged pairs are joined into groups (connected components).

Planted operations: synthetic accounts added to the real week. Each operation has SIZE accounts; on each of EVENTS
occasions (weekday office hours, UTC+OFFSET local) 2-4 of its accounts post in the same second ("exact") or within
+-JITTER seconds ("jitter", the evasion case). Each planted account also posts SOLO comments at random times, so
about half of its comments are co-posted (as in the Keller 2020 confirmed campaign).

Reports in aggregate only: real accounts flagged (no names), planted accounts flagged (recall), and the same real-
account count after re-drawing every real comment's second within its minute (chance level).

Usage: python -I same_second_pairs.py OUT.json WEEK_DIR [WEEK_DIR ...]  (several weeks = month window)
"""
import json
import math
import random
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from same_second_baseline import load  # noqa: E402

MIN_OBS = 3
ALPHA = 0.01
OFFSET_H = 0          # planted operation's local time = UTC + OFFSET_H
SCENARIOS = [  # name, operations, size, events, mode, jitter
    ("small_exact", 1, 10, 30, "exact", 0),
    ("medium_exact", 1, 30, 80, "exact", 0),
    ("sparse_exact", 1, 10, 10, "exact", 0),
    ("medium_jitter5", 1, 30, 80, "jitter", 5),
]


def poisson_sf(k, lam):
    """P(X >= k) for X ~ Poisson(lam)."""
    if lam <= 0:
        return 0.0 if k > 0 else 1.0
    # Fixed Dec 6 2026 (independent review): this used to return 1 - cdf, which rounds every tail below about
    # 1.1e-16 to exactly 0.0 (so it passed any cut) and returned 1.0 once exp(-lam) underflowed (lam >= 746).
    # Now the upper tail is summed directly, starting from the k-th term computed in logs.
    if k <= 0:
        return 1.0
    if k <= lam:   # the tail is not small here: 1 - lower sum is accurate, each term taken in logs
        low = sum(math.exp(-lam + i * math.log(lam) - math.lgamma(i + 1)) for i in range(k))
        return min(1.0, max(0.0, 1.0 - low))
    term = math.exp(-lam + k * math.log(lam) - math.lgamma(k + 1))
    total, i = 0.0, k
    while term > 0.0:
        total += term
        i += 1
        term *= lam / i
        if i > lam and term < total * 1e-17:
            break
    return min(1.0, total)


def flag(rows):
    by_sec = defaultdict(set)
    per_min = defaultdict(lambda: defaultdict(int))
    for u, t in rows:
        by_sec[t].add(u)
        per_min[u][t // 60] += 1
    obs = defaultdict(int)
    for users in by_sec.values():
        if 1 < len(users) <= 50:   # a second with > 50 accounts is site-wide noise, not a pair signal
            for a, b in combinations(sorted(users), 2):
                obs[(a, b)] += 1
    cands = [p for p, c in obs.items() if c >= MIN_OBS]
    cut = ALPHA / max(1, len(obs))
    flagged = []
    for a, b in cands:
        ma, mb = per_min[a], per_min[b]
        if len(ma) > len(mb):
            ma, mb = mb, ma
        lam = sum(n * mb[m] for m, n in ma.items() if m in mb) / 60
        if poisson_sf(obs[(a, b)], lam) < cut:
            flagged.append((a, b))
    accts = {u for p in flagged for u in p}
    # connected components
    parent = {u: u for u in accts}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b in flagged:
        parent[find(a)] = find(b)
    comps = defaultdict(set)
    for u in accts:
        comps[find(u)].add(u)
    return flagged, accts, sorted((len(c) for c in comps.values()), reverse=True), len(obs)


MIN_ACCT_POSTS = 5


def flag_accounts(rows):
    """Account level (v2, Dec 5 2026, added after v1 pair-level missed planted operations in one week).
    obs = the account's comments that share a second with another account's comment;
    exp = sum over its comments of 1 - (59/60)^k, k = other accounts' comments in that minute;
    flag when obs >= MIN_OBS and Poisson P(X >= obs | exp) < ALPHA / accounts tested.
    Flagged accounts are then joined by shared seconds among themselves (components)."""
    by_sec = defaultdict(set)
    by_min = defaultdict(int)
    per_user_min = defaultdict(lambda: defaultdict(int))
    for u, t in rows:
        by_sec[t].add(u)
        by_min[t // 60] += 1
        per_user_min[u][t // 60] += 1
    obs = defaultdict(int)
    exp = defaultdict(float)
    n = defaultdict(int)
    for u, t in rows:
        n[u] += 1
        if len(by_sec[t]) > 1:
            obs[u] += 1
        k = by_min[t // 60] - per_user_min[u][t // 60]
        exp[u] += 1 - (59 / 60) ** k
    tested = [u for u in n if n[u] >= MIN_ACCT_POSTS]
    cut = ALPHA / max(1, len(tested))
    flagged = {u for u in tested if obs[u] >= MIN_OBS and poisson_sf(obs[u], exp[u]) < cut}
    parent = {u: u for u in flagged}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for users in by_sec.values():
        f = [u for u in users if u in flagged]
        for a in f[1:]:
            parent[find(a)] = find(f[0])
    comps = defaultdict(set)
    for u in flagged:
        comps[find(u)].add(u)
    return flagged, sorted((len(c) for c in comps.values()), reverse=True), len(tested)


EDGE_P = 0.001
CORE_K = 3


def flag_cores(rows):
    """Cluster level (v3, Dec 5 2026, added after v1 and v2 missed planted operations in one week).
    Keep a pair as an edge when it shared >= 1 second and Poisson P(X >= obs | lambda) < EDGE_P (no correction);
    then take the CORE_K-core of that graph (every member has >= CORE_K kept partners inside it).
    Accounts in the core are flagged; components of the core are the groups."""
    by_sec = defaultdict(set)
    per_min = defaultdict(lambda: defaultdict(int))
    for u, t in rows:
        by_sec[t].add(u)
        per_min[u][t // 60] += 1
    obs = defaultdict(int)
    for users in by_sec.values():
        if 1 < len(users) <= 50:
            for a, b in combinations(sorted(users), 2):
                obs[(a, b)] += 1
    adj = defaultdict(set)
    for (a, b), c in obs.items():
        ma, mb = per_min[a], per_min[b]
        if len(ma) > len(mb):
            ma, mb = mb, ma
        lam = sum(n * mb[m] for m, n in ma.items() if m in mb) / 60
        if poisson_sf(c, lam) < EDGE_P:
            adj[a].add(b)
            adj[b].add(a)
    changed = True
    while changed:
        changed = False
        for u in [u for u in adj if len(adj[u]) < CORE_K]:
            for v in adj[u]:
                adj[v].discard(u)
            del adj[u]
            changed = True
    seen, comps = set(), []
    for u in adj:
        if u in seen:
            continue
        stack, comp = [u], 0
        seen.add(u)
        while stack:
            x = stack.pop()
            comp += 1
            for y in adj[x]:
                if y not in seen:
                    seen.add(y)
                    stack.append(y)
        comps.append(comp)
    return set(adj), sorted(comps, reverse=True)


def plant(rows, rnd, n_ops, size, events, mode, jitter, tag, times=None):
    """times: if given (several non-adjacent weeks), event and solo times are drawn from real comment times so that
    planted activity only falls where there is background; otherwise uniform between first and last comment."""
    t0 = min(t for _, t in rows)
    t1 = max(t for _, t in rows)

    def draw():
        return rnd.choice(times) if times else rnd.randrange(t0, t1)
    planted = []
    names = set()
    for o in range(n_ops):
        accts = [f"__planted_{tag}_{o}_{i}" for i in range(size)]
        names.update(accts)
        made = 0
        while made < events:
            t = draw()
            local = t + OFFSET_H * 3600
            if (local // 86400 + 3) % 7 >= 5 or not 9 <= (local % 86400) // 3600 < 18:  # 1970-01-01 was a Thursday
                continue
            for u in rnd.sample(accts, rnd.randint(2, min(4, size))):
                planted.append((u, t + (rnd.randint(-jitter, jitter) if mode == "jitter" else 0)))
            made += 1
        per = len(planted) // max(1, size * n_ops)
        for u in accts:
            for _ in range(per):
                planted.append((u, draw()))
    return rows + planted, names


def main():
    # Several WEEK_DIRs (Dec 5 2026, "month window"): weeks are pooled, events per week are multiplied by the
    # number of weeks, and planted times are drawn from real comment times.
    out, weeks = sys.argv[1], sys.argv[2:]
    rows = []
    for week in weeks:
        for zp in sorted(Path(week).glob("*_comments_*.zip")):
            rows += load(zp)
    nweeks = len(weeks)
    times = [t for _, t in rows] if nweeks > 1 else None
    real_accounts = {u for u, _ in rows}
    res = {"week": "+".join(Path(w).name for w in weeks), "weeks": nweeks, "comments": len(rows), "accounts": len(real_accounts),
           "min_obs": MIN_OBS, "alpha": ALPHA}

    f3, c3 = flag_cores(rows)
    res["v3_real_only"] = {"accounts_flagged": len(f3), "group_sizes_top10": c3[:10]}
    fa, ca, nt = flag_accounts(rows)
    res["v2_real_only"] = {"accounts_tested": nt, "accounts_flagged": len(fa), "group_sizes_top10": ca[:10]}
    _, accts, comps, npairs = flag(rows)
    res["real_only"] = {"pairs_with_any_shared_second": npairs, "accounts_flagged": len(accts),
                        "group_sizes_top10": comps[:10]}
    rnd = random.Random(1)
    shuffled = [(u, t - t % 60 + rnd.randrange(60)) for u, t in rows]
    f3s, c3s = flag_cores(shuffled)
    res["v3_real_seconds_redrawn"] = {"accounts_flagged": len(f3s), "group_sizes_top10": c3s[:10]}
    fs, cs, _ = flag_accounts(shuffled)
    res["v2_real_seconds_redrawn"] = {"accounts_flagged": len(fs), "group_sizes_top10": cs[:10]}
    _, accts_s, comps_s, _ = flag(shuffled)
    res["real_seconds_redrawn"] = {"accounts_flagged": len(accts_s), "group_sizes_top10": comps_s[:10]}
    print({k: v for k, v in res.items()})

    res["scenarios"] = []
    for name, n_ops, size, events, mode, jitter in SCENARIOS:
        for seed in (1, 2, 3):
            r = random.Random(100 + seed)
            allrows, names = plant(rows, r, n_ops, size, events * nweeks, mode, jitter, name, times)
            _, accts_p, comps_p, _ = flag(allrows)
            got = len(accts_p & names)
            real_flagged = len(accts_p - names)
            m = {"scenario": name, "seed": seed, "planted_accounts": len(names),
                 "planted_comments": len(allrows) - len(rows),
                 "planted_flagged": got, "recall": round(got / len(names), 3),
                 "real_accounts_flagged": real_flagged, "largest_groups": comps_p[:5]}
            f2, c2, _ = flag_accounts(allrows)
            m["v2_planted_flagged"] = len(f2 & names)
            m["v2_recall"] = round(len(f2 & names) / len(names), 3)
            m["v2_real_accounts_flagged"] = len(f2 - names)
            m["v2_largest_groups"] = c2[:5]
            f3p, c3p = flag_cores(allrows)
            m["v3_recall"] = round(len(f3p & names) / len(names), 3)
            m["v3_real_accounts_flagged"] = len(f3p - names)
            m["v3_largest_groups"] = c3p[:5]
            res["scenarios"].append(m)
            print(m)
    Path(out).write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
