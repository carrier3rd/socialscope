"""ST-02 co-reply, cluster level, with planted operations, plus ST-01's office rhythm at group level (development
only; not a prediction).

Unit: comments that reply to another comment (parent t1_). Replies to the post itself are thread participation,
not co-reply, and are left out (as in scripts/analyze.py).

Co-reply event: accounts A and B both reply to the same parent comment within W_S seconds of each other.
  obs(A, B)    = number of distinct parent comments on which A and B co-reply.
  lambda(A, B) = sum over threads where both replied of nA * nB * q_thread, where q_thread is the thread's own
                 share of different-account reply pairs that are co-replies (so a busy thread where everyone
                 answers the same few comments has a high q, and co-replying there is not surprising).
  A pair counts when obs >= MIN_OBS and Poisson P(X >= obs | lambda) < CUT; flagged accounts = the CORE_K-core.
CUT is chosen as in ST-13 v4c (rule fixed before any output): the loosest value in CUT_GRID at which every null run
flags 0 accounts. Null runs: inside each thread, the authors of the replies are shuffled among those replies (keeps
every account's reply count per thread and each thread's shape; breaks who replies to what), seeds 1-3.

Planted operations (synthetic accounts added to the real weeks; parents are real reply-able comments):
  op_small    10 accounts, 30 events per week, 2-4 accounts reply to one real comment within W_S
  op_medium   30 accounts, 80 events per week
  op_sparse   10 accounts, 10 events per week
  op_slow     30 accounts, 80 events per week, but replies spread over 30 minutes (beyond W_S: the blind spot)
  Each planted account also writes as many solo replies to random real comments. Events and solo replies are at
  real comment times ("organic" timing) or, for the _office copies of op_medium, on weekdays 09:00-17:59 UTC+3.
Group office check (ST-01 at group level): for each flagged group, the pooled share of its comments on weekdays
09:00-17:59 at the best whole-hour time zone, against N_GROUP_DRAWS random groups of real eligible accounts with the
same number of accounts; reported as the share of random groups at or above it (small = office-like).
Output: aggregate counts only; no names.

Usage: python -I st02_coreply.py OUT.json WEEK_DIR [WEEK_DIR ...]
"""
import bisect
import json
import math
import random
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from same_second_baseline import SKIP  # noqa: E402
from same_second_pairs import poisson_sf  # noqa: E402
from st01_rhythm import is_weekday  # noqa: E402

W_S = 600
MIN_OBS = 3
CORE_K = 3
CUT_GRID = [10.0 ** -k for k in range(3, 21)]
NULL_SEEDS = (1, 2, 3)
SEEDS = (1, 2, 3)
MIN_GROUP_COMMENTS = 30
TARGET_LOOKBACK_S = 6 * 3600   # planted replies answer a comment written in the 6 hours before
N_GROUP_DRAWS = 1000
SCENARIOS = [  # name, size, events per week, spread_s, timing
    ("op_small", 10, 30, W_S, "organic"),
    ("op_medium", 30, 80, W_S, "organic"),
    ("op_sparse", 10, 10, W_S, "organic"),
    ("op_slow", 30, 80, 1800, "organic"),
    ("op_medium_office", 30, 80, W_S, "office"),
]


_SEEN_IDS = set()


def load_replies(zp):
    rows = []
    with zipfile.ZipFile(zp) as z:
        for name in z.namelist():
            with z.open(name) as f:
                for line in f:
                    try:
                        d = json.loads(line)
                        u, t, p, th = d.get("author"), int(d.get("created_utc")), d.get("parent_id"), d.get("link_id")
                        cid = d.get("id")
                    except (ValueError, TypeError):
                        continue
                    if u and u not in SKIP and th and cid:
                        if cid in _SEEN_IDS:    # Dec 6 2026 (review): no comment counted twice across week files
                            continue
                        _SEEN_IDS.add(cid)
                        rows.append((u, t, p or "", th, "t1_" + cid))
    return rows


def pair_table(rows):
    """rows: (author, time, parent, thread, own id). Returns {(a, b): (obs, P)} for obs >= MIN_OBS."""
    by_parent = defaultdict(list)
    per_thread = defaultdict(lambda: defaultdict(int))
    for u, t, p, th, _ in rows:
        if p.startswith("t1_"):
            by_parent[p].append((t, u, th))
            per_thread[th][u] += 1
    co = defaultdict(set)          # (a, b) -> parents
    co_th = defaultdict(int)       # thread -> co-reply pairs
    for p, items in by_parent.items():
        items.sort()
        seen = set()
        for i, (ti, ui, th) in enumerate(items):
            for tj, uj, _ in items[i + 1:]:
                if tj - ti > W_S:
                    break
                if uj != ui:
                    key = (ui, uj) if ui < uj else (uj, ui)
                    if key not in seen:
                        seen.add(key)
                        co[key].add(p)
                        co_th[th] += 1
    q = {}
    for th, cnt in per_thread.items():
        n = sum(cnt.values())
        pairs = (n * n - sum(c * c for c in cnt.values())) / 2
        q[th] = co_th.get(th, 0) / pairs if pairs else 0.0
    threads_of = defaultdict(set)
    for th, cnt in per_thread.items():
        for u in cnt:
            threads_of[u].add(th)
    out = {}
    for (a, b), ps in co.items():
        obs = len(ps)
        if obs < MIN_OBS:
            continue
        lam = sum(per_thread[th][a] * per_thread[th][b] * q[th] for th in threads_of[a] & threads_of[b])
        out[(a, b)] = (obs, poisson_sf(obs, lam))
    return out


def core(pairs, cut):
    adj = defaultdict(set)
    for (a, b), (_, p) in pairs.items():
        if p < cut:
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
        stack, comp = [u], []
        seen.add(u)
        while stack:
            x = stack.pop()
            comp.append(x)
            for y in adj[x]:
                if y not in seen:
                    seen.add(y)
                    stack.append(y)
        comps.append(comp)
    return set(adj), sorted(comps, key=len, reverse=True)


def null_rows(rows, seed):
    rnd = random.Random(seed)
    by_th = defaultdict(list)
    for i, r in enumerate(rows):
        if r[2].startswith("t1_"):
            by_th[r[3]].append(i)
    out = list(rows)
    for idx in by_th.values():
        authors = [rows[i][0] for i in idx]
        rnd.shuffle(authors)
        for i, a in zip(idx, authors):
            u, t, p, th, cid = rows[i]
            out[i] = (a, t, p, th, cid)
    return out


def office_time(rnd, times):
    while True:
        t = rnd.choice(times)
        loc = t + 3 * 3600
        if is_weekday(loc) and 9 <= (loc % 86400) // 3600 < 18:
            return t


def plant(rows, rnd, name, size, events, spread, timing, times):
    # Fixed Dec 6 2026 (independent review). Before: the time was max(when(), target time + 1) with the target
    # drawn from the whole span, so about half of the drawn times (office hours included) were replaced by the
    # target's own time and planted activity piled up late in the span. Now the time is drawn first and kept, and
    # the target is a real comment written in the TARGET_LOOKBACK_S before it (a reply answers a recent comment).
    targets = sorted((r[1], r[4], r[3]) for r in rows)   # (time, comment id, thread)
    ttimes = [x[0] for x in targets]
    accts = [f"__planted_{name}_{i}" for i in range(size)]
    new = []
    k = 0

    def when():
        return office_time(rnd, times) if timing == "office" else rnd.choice(times)

    def draw():
        while True:
            t = when()
            lo, hi = bisect.bisect_left(ttimes, t - TARGET_LOOKBACK_S), bisect.bisect_left(ttimes, t)
            if hi > lo:
                _, cid, th = targets[rnd.randrange(lo, hi)]
                return t, cid, th
    for _ in range(events):
        t, cid, th = draw()
        for u in rnd.sample(accts, rnd.randint(2, min(4, size))):
            k += 1
            new.append((u, t + rnd.randint(0, spread), cid, th, f"t1_planted{k}"))
    per = len(new) // size
    for u in accts:
        for _ in range(per):
            t, cid, th = draw()
            k += 1
            new.append((u, t, cid, th, f"t1_planted{k}"))
    return rows + new, set(accts)


def _office_masks():
    """Hour-of-week bins (UTC hours since the epoch, mod 168) that are weekday 09:00-17:59 at each offset."""
    masks = []
    for off in range(-12, 15):
        m = []
        for b in range(168):
            loc = b + off
            if (loc // 24 + 3) % 7 < 5 and 9 <= loc % 24 < 18:   # hour 0 of the epoch was a Thursday
                m.append(b)
        masks.append(m)
    return masks


MASKS = _office_masks()


def week_hist(ts):
    h = [0] * 168
    for t in ts:
        h[(t // 3600) % 168] += 1
    return h


def office_share_hist(h):
    n = sum(h)
    return max(sum(h[b] for b in m) for m in MASKS) / n


def group_office(group, hist, pool, rnd):
    tot = [sum(col) for col in zip(*(hist[u] for u in group))]
    if sum(tot) < MIN_GROUP_COMMENTS:
        return None
    obs = office_share_hist(tot)
    ge = 0
    for _ in range(N_GROUP_DRAWS):
        g = [sum(col) for col in zip(*(hist[u] for u in rnd.sample(pool, len(group))))]
        ge += office_share_hist(g) >= obs
    return {"office_share": round(obs, 3), "random_groups_at_or_above": ge / N_GROUP_DRAWS}


def main():
    out, weeks = sys.argv[1], sys.argv[2:]
    rows = []
    for week in weeks:
        for zp in sorted(Path(week).glob("*_comments_*.zip")):
            rows += load_replies(zp)
    times = [r[1] for r in rows]
    nweeks = len(weeks)
    res = {"weeks": "+".join(Path(w).name for w in weeks), "unit": "comments replying to a comment",
           "comments": len(rows), "replies_to_comments": sum(r[2].startswith("t1_") for r in rows),
           "accounts": len({r[0] for r in rows}),
           "constants": {"W_S": W_S, "MIN_OBS": MIN_OBS, "CORE_K": CORE_K, "MIN_GROUP_COMMENTS": MIN_GROUP_COMMENTS,
                         "N_GROUP_DRAWS": N_GROUP_DRAWS}}
    print(res, flush=True)
    sets = {"real": (pair_table(rows), set())}
    for s in NULL_SEEDS:
        sets[f"null_{s}"] = (pair_table(null_rows(rows, s)), set())
        print("null", s, "pairs kept", len(sets[f"null_{s}"][0]), flush=True)
    planted_rows = {}
    for name, size, ev, spread, timing in SCENARIOS:
        for seed in SEEDS:
            allrows, names = plant(rows, random.Random(100 + seed), name, size, ev * nweeks, spread, timing, times)
            sets[f"{name}_{seed}"] = (pair_table(allrows), names)
            planted_rows[f"{name}_{seed}"] = allrows
            print(name, seed, "pairs kept", len(sets[f"{name}_{seed}"][0]), flush=True)
    res["pairs_kept"] = {k: len(v[0]) for k, v in sets.items()}
    grid = []
    for cut in CUT_GRID:
        row = {"cut": cut}
        for k, (pairs, names) in sets.items():
            f, comps = core(pairs, cut)
            row[k] = ({"recall": round(len(f & names) / len(names), 3), "real_flagged": len(f - names),
                       "groups": [len(c) for c in comps[:5]]} if names else
                      {"flagged": len(f), "groups": [len(c) for c in comps[:5]]})
        grid.append(row)
    ok = [r["cut"] for r in grid if all(r[f"null_{s}"]["flagged"] == 0 for s in NULL_SEEDS)]
    chosen = max(ok) if ok else None
    res["chosen_cut"] = chosen
    res["grid"] = grid
    res["at_chosen"] = next((r for r in grid if r["cut"] == chosen), None)
    print(json.dumps({"chosen_cut": chosen, "at_chosen": res["at_chosen"]}), flush=True)
    if chosen is not None:
        rnd = random.Random(5)
        office = {}
        for k in ["real"] + [f"{n}_{s}" for n, *_ in SCENARIOS for s in SEEDS]:
            rr = rows if k == "real" else planted_rows[k]
            times_of = defaultdict(list)
            for r in rr:
                times_of[r[0]].append(r[1])
            hist = {u: week_hist(ts) for u, ts in times_of.items()}
            pool = [u for u, ts in times_of.items() if len(ts) >= 30 and not u.startswith("__planted_")]
            _, comps = core(sets[k][0], chosen)
            names = sets[k][1]
            office[k] = [dict(size=len(c), planted=bool(names) and all(u in names for u in c),
                              **(group_office(c, hist, pool, rnd) or {"office_share": None}))
                         for c in comps[:5]]
        res["group_office"] = office
        print(json.dumps(office), flush=True)
    Path(out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
