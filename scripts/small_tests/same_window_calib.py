"""ST-13 v4c: v4b's window count and hour-level chance, with the edge cut calibrated on shuffled data (development
only; not a prediction).

Why: v4b's own null (seconds re-drawn within the hour) flagged 123 accounts at W = 10, more than real data (31),
because a per-pair cut of P < 0.001 over ~3.7 million pairs lets thousands of pairs through by luck (dev notes,
Dec 5 2026). Two changes, chosen by the owner on Dec 5 2026 before this was run:
  1. a pair needs at least MIN_OBS = 3 co-postings within W before it can count;
  2. the per-pair cut is taken from shuffled data instead of fixed by hand.

Rule for the cut, written before any v4c output was seen:
  CUT = the loosest value in CUT_GRID at which every null run flags 0 accounts (3-core of kept pairs). Null runs:
  real comments with seconds re-drawn within their minute (seeds 1-3) and within their hour (seeds 1-3). Real data
  and planted operations are NOT used to choose the cut. Real flags and planted recall are then read at CUT.
  If no value in the grid gives 0 in every null run, v4c fails as built.

This script (step 1) computes, once per data set, every pair's co-posting count and Poisson tail P, and saves the
pairs with count >= MIN_OBS to a pickle (accounts as integer ids only; no usernames are written). Step 2
(sweep()) reads the pickles and applies CUT_GRID, so trying cuts costs seconds, not a rerun.

Usage: python -I same_window_calib.py compute OUT_DIR W WEEK_DIR [WEEK_DIR ...]
       python -I same_window_calib.py sweep OUT_DIR
"""
import gzip
import json
import pickle
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from same_second_baseline import load  # noqa: E402
from same_second_pairs import CORE_K, poisson_sf, plant  # noqa: E402
from same_window_pairs import SCENARIOS, MAX_IN_WINDOW  # noqa: E402
from same_window_hour import BLOCK_S, _probs, _check_probs  # noqa: E402

MIN_OBS = 3
CUT_GRID = [10.0 ** -k for k in range(3, 21)]   # 1e-3 down to 1e-20
NULLS = [("minute", 1), ("minute", 2), ("minute", 3), ("hour", 1), ("hour", 2), ("hour", 3)]


def pair_table(rows, w):
    """rows: (account id, time). Returns {(a, b): (obs, P)} for pairs with obs >= MIN_OBS."""
    p_same, p_adj = _probs(w)
    rows = sorted(rows, key=lambda r: r[1])
    per_blk = defaultdict(lambda: defaultdict(int))
    for u, t in rows:
        per_blk[u][t // BLOCK_S] += 1
    obs = defaultdict(int)
    j = 0
    for i in range(len(rows)):
        ui, ti = rows[i]
        while rows[j][1] < ti - w:
            j += 1
        if i - j > MAX_IN_WINDOW:
            continue
        for k in range(j, i):
            uk = rows[k][0]
            if uk != ui:
                obs[(ui, uk) if ui < uk else (uk, ui)] += 1
    out = {}
    for (a, b), c in obs.items():
        if c < MIN_OBS:
            continue
        ba, bb = per_blk[a], per_blk[b]
        lam = 0.0
        for h, na in ba.items():
            lam += na * (bb.get(h, 0) * p_same + (bb.get(h - 1, 0) + bb.get(h + 1, 0)) * p_adj)
        out[(a, b)] = (c, poisson_sf(c, lam))
    return out, len(obs)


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
    return set(adj), sorted(comps, reverse=True)


def save(out_dir, name, obj):
    with gzip.open(Path(out_dir) / f"{name}.pkl.gz", "wb") as f:
        pickle.dump(obj, f)
    with open(Path(out_dir) / "progress.txt", "a", encoding="utf-8") as f:
        f.write(f"saved {name}\n")


def compute(out_dir, w, weeks):
    _check_probs()
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    raw = []
    for week in weeks:
        for zp in sorted(Path(week).glob("*_comments_*.zip")):
            raw += load(zp)
    ids = {}
    rows = [(ids.setdefault(u, len(ids)), t) for u, t in raw]
    del raw
    meta = {"weeks": "+".join(Path(x).name for x in weeks), "window_s": w, "block_s": BLOCK_S, "min_obs": MIN_OBS,
            "comments": len(rows), "accounts": len(ids)}
    (Path(out_dir) / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    done = {p.name.split(".")[0] for p in Path(out_dir).glob("*.pkl.gz")}   # resume after a half run
    if "real" not in done:
        t, n = pair_table(rows, w)
        save(out_dir, "real", {"pairs": t, "pairs_seen": n})
    for kind, seed in NULLS:
        name = f"null_{kind}_{seed}"
        if name in done:
            continue
        blk = 60 if kind == "minute" else BLOCK_S
        rnd = random.Random(seed)
        t, n = pair_table([(u, x - x % blk + rnd.randrange(blk)) for u, x in rows], w)
        save(out_dir, name, {"pairs": t, "pairs_seen": n})
    nweeks = len(weeks)
    times = [t for _, t in rows]
    for sname, n_ops, size, events, mode, jitter in SCENARIOS:
        for seed in (1, 2, 3):
            name = f"plant_{sname}_{seed}"
            if name in done:
                continue
            allrows, names = plant(rows, random.Random(100 + seed), n_ops, size, events * nweeks, mode, jitter,
                                   sname, times)
            pid = {}
            allrows = [(u if isinstance(u, int) else pid.setdefault(u, -1 - len(pid)), t) for u, t in allrows]
            t, n = pair_table(allrows, w)
            save(out_dir, name, {"pairs": t, "pairs_seen": n, "planted_ids": set(pid.values())})
    with open(Path(out_dir) / "progress.txt", "a", encoding="utf-8") as f:
        f.write("DONE\n")


def sweep(out_dir):
    d = Path(out_dir)
    sets = {p.name.split(".")[0]: pickle.load(gzip.open(p)) for p in sorted(d.glob("*.pkl.gz"))}
    nulls = [k for k in sets if k.startswith("null_")]
    assert len(nulls) == len(NULLS), "not every null run is saved yet"
    grid = []
    for cut in CUT_GRID:
        row = {"cut": cut}
        for k, v in sets.items():
            f, c = core(v["pairs"], cut)
            if k.startswith("plant_"):
                pl = v["planted_ids"]
                row[k] = {"recall": round(len(f & pl) / len(pl), 3), "real_flagged": len(f - pl), "groups": c[:5]}
            else:
                row[k] = {"flagged": len(f), "groups": c[:5]}
        grid.append(row)
    ok = [r["cut"] for r in grid if all(r[k]["flagged"] == 0 for k in nulls)]
    chosen = max(ok) if ok else None
    res = {"rule": "loosest cut at which every null run flags 0", "chosen_cut": chosen,
           "pairs_kept_min_obs": {k: len(v["pairs"]) for k, v in sets.items()},
           "at_chosen": next((r for r in grid if r["cut"] == chosen), None), "grid": grid}
    (d / "sweep.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({"chosen_cut": chosen, "at_chosen": res["at_chosen"]}, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "compute":
        compute(sys.argv[2], int(sys.argv[3]), sys.argv[4:])
    else:
        sweep(sys.argv[2])
