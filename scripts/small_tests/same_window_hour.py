"""ST-13 v4b: near-simultaneous co-posting within +-W seconds, chance given the HOUR (development only; not a
prediction).

Why v4b: v4 (same_window_pairs.py) computed chance given the minute each comment fell in. A co-posting event itself
puts both accounts in the same minute, so with W = 5 chance already "explained" about 11 of 60 seconds of every
planted event, and planted operations other than the small busy one were missed (dev notes, Dec 5 2026).

v4b keeps v4's count and changes the chance model:
  obs    = number of (comment of A, comment of B) pairs with |tA - tB| <= W  (same as v4);
  lambda = expected number if every comment's second were uniform within its own clock hour:
           sum over hours h of nA_h * (nB_h * P_SAME + (nB_{h-1} + nB_{h+1}) * P_ADJ), P_SAME / P_ADJ exact for whole
           seconds (see _probs).
A pair is kept when Poisson P(X >= obs | lambda) < EDGE_P; accounts in the CORE_K-core of kept pairs are flagged.

The risk this brings (named before the run, dev notes): real accounts that reply quickly to each other in a busy
live thread are bunched inside the hour, so the hour model can call them surprising. To see it, three real-data
runs are reported:
  real_only               - real comments as they are;
  real_seconds_in_minute  - every real comment's second re-drawn within its minute (keeps minute-level bunching:
                            flags here come from bunching, not from second-level coordination);
  real_seconds_in_hour    - every real comment's second re-drawn within its hour (the model's own null: flags here
                            are the test's false-alarm floor).
For real flags only aggregates are reported (no names): group sizes, the share of their within-W comment pairs that
are in the same subreddit file, and the median gap in seconds.

Usage: python -I same_window_hour.py OUT.json W WEEK_DIR [WEEK_DIR ...]
"""
import json
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from same_second_baseline import load  # noqa: E402
from same_second_pairs import EDGE_P, CORE_K, poisson_sf, plant  # noqa: E402
from same_window_pairs import SCENARIOS, MAX_IN_WINDOW  # noqa: E402

BLOCK_S = 3600   # chance is computed given the clock hour


def _probs(w, b=BLOCK_S):
    """Exact for two whole-second times uniform in blocks of b seconds."""
    same = (b * (2 * w + 1) - w * (w + 1)) / (b * b)   # both in the same block, |a - c| <= w
    adj = (w * (w + 1) / 2) / (b * b)                   # c in the next block, (b + c) - a <= w
    return same, adj


def _check_probs():
    for w in (0, 1, 5):
        for b in (7, 60):
            s = sum(1 for a in range(b) for c in range(b) if abs(a - c) <= w) / (b * b)
            j = sum(1 for a in range(b) for c in range(b) if b + c - a <= w) / (b * b)
            assert abs(s - _probs(w, b)[0]) < 1e-12 and abs(j - _probs(w, b)[1]) < 1e-12, (w, b)


def flag_window(rows, w):
    """rows: (account, time, subreddit index). Returns flagged accounts, core group sizes, pairs seen, diagnostics."""
    p_same, p_adj = _probs(w)
    rows = sorted(rows, key=lambda r: r[1])
    per_blk = defaultdict(lambda: defaultdict(int))
    for u, t, _ in rows:
        per_blk[u][t // BLOCK_S] += 1
    obs = defaultdict(int)
    same_sub = defaultdict(int)
    gaps = defaultdict(list)
    j = 0
    for i in range(len(rows)):
        ui, ti, si = rows[i]
        while rows[j][1] < ti - w:
            j += 1
        if i - j > MAX_IN_WINDOW:
            continue
        for k in range(j, i):
            uk, tk, sk = rows[k]
            if uk != ui:
                key = (ui, uk) if ui < uk else (uk, ui)
                obs[key] += 1
                same_sub[key] += si == sk
                if len(gaps[key]) < 50:
                    gaps[key].append(ti - tk)
    adj = defaultdict(set)
    for (a, b), c in obs.items():
        ba, bb = per_blk[a], per_blk[b]
        lam = 0.0
        for h, na in ba.items():
            lam += na * (bb.get(h, 0) * p_same + (bb.get(h - 1, 0) + bb.get(h + 1, 0)) * p_adj)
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
    flagged = set(adj)
    edges = {(a, b) for a in adj for b in adj[a] if a < b}
    tot = sum(obs[e] for e in edges)
    diag = {"core_edges": len(edges), "core_edge_copostings": tot,
            "share_same_subreddit": round(sum(same_sub[e] for e in edges) / tot, 3) if tot else None,
            "median_gap_s": statistics.median(g for e in edges for g in gaps[e]) if tot else None}
    return flagged, sorted(comps, reverse=True), len(obs), diag


def main():
    _check_probs()
    out, w, weeks = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
    rows = []
    for week in weeks:
        for zp in sorted(Path(week).glob("*_comments_*.zip")):
            name = zp.name.split("_comments_")[0]
            rows += [(u, t, name) for u, t in load(zp)]
    subs = {s: i for i, s in enumerate(sorted({s for _, _, s in rows}))}
    rows = [(u, t, subs[s]) for u, t, s in rows]
    nweeks = len(weeks)
    times = [t for _, t, _ in rows] if nweeks > 1 else None
    res = {"version": "v4b", "weeks": "+".join(Path(x).name for x in weeks), "window_s": w, "block_s": BLOCK_S,
           "comments": len(rows), "accounts": len({u for u, _, _ in rows}), "edge_p": EDGE_P, "core_k": CORE_K}
    f, c, npairs, d = flag_window(rows, w)
    res["real_only"] = {"pairs_seen": npairs, "accounts_flagged": len(f), "group_sizes_top10": c[:10], **d}
    print({"real_only": res["real_only"]}, flush=True)
    rnd = random.Random(1)
    f, c, _, d = flag_window([(u, t - t % 60 + rnd.randrange(60), s) for u, t, s in rows], w)
    res["real_seconds_in_minute"] = {"accounts_flagged": len(f), "group_sizes_top10": c[:10], **d}
    print({"real_seconds_in_minute": res["real_seconds_in_minute"]}, flush=True)
    rnd = random.Random(2)
    f, c, _, d = flag_window([(u, t - t % BLOCK_S + rnd.randrange(BLOCK_S), s) for u, t, s in rows], w)
    res["real_seconds_in_hour"] = {"accounts_flagged": len(f), "group_sizes_top10": c[:10], **d}
    print({"real_seconds_in_hour": res["real_seconds_in_hour"]}, flush=True)
    res["scenarios"] = []
    two = [(u, t) for u, t, _ in rows]
    for name, n_ops, size, events, mode, jitter in SCENARIOS:
        for seed in (1, 2, 3):
            allrows, names = plant(two, random.Random(100 + seed), n_ops, size, events * nweeks, mode, jitter,
                                   name, times)
            tagged = rows + [(u, t, -1) for u, t in allrows[len(two):]]  # planted comments: their own "subreddit"
            fp, cp, _, _ = flag_window(tagged, w)
            m = {"scenario": name, "seed": seed, "planted_accounts": len(names),
                 "recall": round(len(fp & names) / len(names), 3), "real_accounts_flagged": len(fp - names),
                 "largest_groups": cp[:5]}
            res["scenarios"].append(m)
            print(m, flush=True)
    Path(out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
