"""ST-13 v4: near-simultaneous co-posting within +-W seconds, cluster level (development only; not a prediction).

v3 (same_second_pairs.py) needs the exact same second and is beaten by a few seconds of random delay. v4 counts,
for each pair of accounts, the comment pairs posted within W seconds of each other:
  obs    = number of (comment of A, comment of B) pairs with |tA - tB| <= W;
  lambda = expected number by chance if every comment's second were uniform within its own minute:
           sum over A's and B's comments in the same minute of P_same, plus in adjacent minutes of P_adj,
           where P_same and P_adj are exact for whole seconds (see _probs).
A pair is kept when Poisson P(X >= obs | lambda) < EDGE_P; accounts in the CORE_K-core of kept pairs are flagged.
Same planted scenarios as same_second_pairs.py plus +-10 s and +-30 s jitter; same chance check (every real
comment's second re-drawn within its minute).

Usage: python -I same_window_pairs.py OUT.json W WEEK_DIR [WEEK_DIR ...]
"""
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from same_second_baseline import load  # noqa: E402
from same_second_pairs import EDGE_P, CORE_K, poisson_sf, plant  # noqa: E402

SCENARIOS = [  # name, operations, size, events per week, mode, jitter
    ("small_exact", 1, 10, 30, "exact", 0),
    ("medium_exact", 1, 30, 80, "exact", 0),
    ("sparse_exact", 1, 10, 10, "exact", 0),
    ("medium_jitter5", 1, 30, 80, "jitter", 5),
    ("medium_jitter10", 1, 30, 80, "jitter", 10),
    ("medium_jitter30", 1, 30, 80, "jitter", 30),
]
MAX_IN_WINDOW = 50   # a window with more than this many accounts is site-wide noise, as in v1/v3


def _probs(w):
    same = sum(1 for a in range(60) for b in range(60) if abs(a - b) <= w) / 3600
    adj = sum(1 for a in range(60) for b in range(60) if 60 + b - a <= w) / 3600  # B in the next minute
    return same, adj


def flag_window(rows, w):
    p_same, p_adj = _probs(w)
    rows = sorted(rows, key=lambda r: r[1])
    per_min = defaultdict(lambda: defaultdict(int))
    for u, t in rows:
        per_min[u][t // 60] += 1
    obs = defaultdict(int)
    j = 0
    n = len(rows)
    for i in range(n):
        ui, ti = rows[i]
        while rows[j][1] < ti - w:
            j += 1
        if i - j > MAX_IN_WINDOW:
            continue
        for k in range(j, i):
            uk = rows[k][0]
            if uk != ui:
                obs[(ui, uk) if ui < uk else (uk, ui)] += 1
    adj = defaultdict(set)
    for (a, b), c in obs.items():
        ma, mb = per_min[a], per_min[b]
        lam = 0.0
        for m, na in ma.items():
            lam += na * (mb.get(m, 0) * p_same + (mb.get(m - 1, 0) + mb.get(m + 1, 0)) * p_adj)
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
        stack, size = [u], 0
        seen.add(u)
        while stack:
            x = stack.pop()
            size += 1
            for y in adj[x]:
                if y not in seen:
                    seen.add(y)
                    stack.append(y)
        comps.append(size)
    return set(adj), sorted(comps, reverse=True), len(obs)


def main():
    out, w, weeks = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
    rows = []
    for week in weeks:
        for zp in sorted(Path(week).glob("*_comments_*.zip")):
            rows += load(zp)
    nweeks = len(weeks)
    times = [t for _, t in rows] if nweeks > 1 else None
    res = {"weeks": "+".join(Path(x).name for x in weeks), "window_s": w, "comments": len(rows),
           "accounts": len({u for u, _ in rows}), "edge_p": EDGE_P, "core_k": CORE_K}
    f, c, npairs = flag_window(rows, w)
    res["real_only"] = {"pairs_seen": npairs, "accounts_flagged": len(f), "group_sizes_top10": c[:10]}
    rnd = random.Random(1)
    f, c, _ = flag_window([(u, t - t % 60 + rnd.randrange(60)) for u, t in rows], w)
    res["real_seconds_redrawn"] = {"accounts_flagged": len(f), "group_sizes_top10": c[:10]}
    print(res, flush=True)
    res["scenarios"] = []
    for name, n_ops, size, events, mode, jitter in SCENARIOS:
        for seed in (1, 2, 3):
            allrows, names = plant(rows, random.Random(100 + seed), n_ops, size, events * nweeks, mode, jitter,
                                   name, times)
            fp, cp, _ = flag_window(allrows, w)
            m = {"scenario": name, "seed": seed, "planted_accounts": len(names),
                 "recall": round(len(fp & names) / len(names), 3), "real_accounts_flagged": len(fp - names),
                 "largest_groups": cp[:5]}
            res["scenarios"].append(m)
            print(m, flush=True)
    Path(out).write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
