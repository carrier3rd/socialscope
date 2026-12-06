"""ST-02 v2: co-reply groups must recur across subreddits (development only; not a prediction).

Why: v1 (st02_coreply.py) flagged one real group, 33 regulars of r/neoliberal's daily discussion threads answering
each other (dev notes, Dec 5 2026). A social circle stays in its home threads; operations in the published cases act
across targets (Kumar 2018 "recurs across targets", one of the traits found in 3+ studies). Chosen by Claude on
Dec 5 2026 (option 2 of two offered; the owner did not object), fixed before this run:

  A flagged group (connected part of the CORE_K-core, as in v1) is kept only if its members' co-reply events
  (both accounts in the group, same parent comment, within W_S) fall in at least MIN_SUBS subreddits that each
  hold at least MIN_SUB_SHARE of those events. Groups that fail are dropped whole.
  The cut is chosen as in v1, after this filter: the loosest value in CUT_GRID at which every null run flags 0.

Known cost, stated before the run: an operation confined to one subreddit is missed. Scenario op_one_sub (30
accounts, 80 events per week, every target in one subreddit) measures it. Everything else is v1's.

Usage: python -I st02_coreply_v2.py OUT.json WEEK_DIR [WEEK_DIR ...]
"""
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import st02_coreply as v1  # noqa: E402

MIN_SUBS = 2
MIN_SUB_SHARE = 0.10
SCENARIOS = v1.SCENARIOS + [("op_one_sub", 30, 80, v1.W_S, "organic")]


def group_subs(group, rows, sub_of_th):
    g = set(group)
    by_parent = defaultdict(list)
    for u, t, p, th, _ in rows:
        if u in g and p.startswith("t1_"):
            by_parent[p].append((t, u, th))
    ev = Counter()
    for items in by_parent.values():
        items.sort()
        for i, (ti, ui, th) in enumerate(items):
            if any(uj != ui and tj - ti <= v1.W_S for tj, uj, _ in items[i + 1:]):
                ev[sub_of_th.get(th)] += 1
                break
    tot = sum(ev.values())
    return sum(1 for c in ev.values() if tot and c / tot >= MIN_SUB_SHARE), tot


def flagged(pairs, cut, rows, sub_of_th):
    _, comps = v1.core(pairs, cut)
    kept = [c for c in comps if group_subs(c, rows, sub_of_th)[0] >= MIN_SUBS]
    return {u for c in kept for u in c}, kept, len(comps) - len(kept)


def plant_one_sub(rows, rnd, name, size, events, spread, timing, times, sub_of_th):
    """v1.plant with every target (events and solo replies) drawn from one subreddit's comments."""
    subs = Counter(sub_of_th[r[3]] for r in rows)
    big = sorted(s for s, c in subs.items() if c >= 10000)
    target_sub = rnd.choice(big) if big else subs.most_common(1)[0][0]
    keep = [r for r in rows if sub_of_th[r[3]] == target_sub]
    allrows, names = v1.plant(keep, rnd, name, size, events, spread, timing, times)
    return rows + allrows[len(keep):], names


def main():
    out, weeks = sys.argv[1], sys.argv[2:]
    rows, sub_of_th = [], {}
    for week in weeks:
        for zp in sorted(Path(week).glob("*_comments_*.zip")):
            s = zp.name.split("_comments_")[0]
            for r in v1.load_replies(zp):
                rows.append(r)
                sub_of_th[r[3]] = s
    times = [r[1] for r in rows]
    nweeks = len(weeks)
    res = {"version": "v2", "weeks": "+".join(Path(w).name for w in weeks), "unit": "comments replying to a comment",
           "constants": {"W_S": v1.W_S, "MIN_OBS": v1.MIN_OBS, "CORE_K": v1.CORE_K, "MIN_SUBS": MIN_SUBS,
                         "MIN_SUB_SHARE": MIN_SUB_SHARE}}
    sets = {"real": (v1.pair_table(rows), set(), rows)}
    for s in v1.NULL_SEEDS:
        nr = v1.null_rows(rows, s)
        sets[f"null_{s}"] = (v1.pair_table(nr), set(), nr)
        print("null", s, flush=True)
    for name, size, ev, spread, timing in SCENARIOS:
        for seed in v1.SEEDS:
            rnd = random.Random(100 + seed)
            if name == "op_one_sub":
                allrows, names = plant_one_sub(rows, rnd, name, size, ev * nweeks, spread, timing, times, sub_of_th)
            else:
                allrows, names = v1.plant(rows, rnd, name, size, ev * nweeks, spread, timing, times)
            sets[f"{name}_{seed}"] = (v1.pair_table(allrows), names, allrows)
            print(name, seed, flush=True)
    grid = []
    for cut in v1.CUT_GRID:
        row = {"cut": cut}
        for k, (pairs, names, rr) in sets.items():
            f, kept, dropped = flagged(pairs, cut, rr, sub_of_th)
            row[k] = ({"recall": round(len(f & names) / len(names), 3), "real_flagged": len(f - names),
                       "groups": [len(c) for c in kept[:5]], "groups_dropped_one_sub": dropped} if names else
                      {"flagged": len(f), "groups": [len(c) for c in kept[:5]], "groups_dropped_one_sub": dropped})
        grid.append(row)
        if all(row[k].get("recall", 0) == 0 and row[k].get("flagged", 0) == 0 and row[k].get("real_flagged", 0) == 0
               for k in sets):
            break   # nothing left at stricter cuts
    ok = [r["cut"] for r in grid if all(r[f"null_{s}"]["flagged"] == 0 for s in v1.NULL_SEEDS)]
    res["chosen_cut"] = max(ok) if ok else None
    res["at_chosen"] = next((r for r in grid if r["cut"] == res["chosen_cut"]), None)
    res["grid"] = grid
    print(json.dumps({"chosen_cut": res["chosen_cut"], "at_chosen": res["at_chosen"]}), flush=True)
    # Group office check on v2's own kept groups (added Dec 6 2026 after the independent review: it used to exist
    # only in v1, at v1's cut and on v1's unfiltered groups). Every kept group is listed; a group counts as planted
    # when at least half of its accounts are planted; a group with fewer than MIN_GROUP_COMMENTS comments has
    # office_share None and is not scorable.
    if res["chosen_cut"] is not None:
        rnd = random.Random(5)
        office = {}
        for k, (pairs, names, rr) in sets.items():
            if k.startswith("null_"):
                continue
            times_of = defaultdict(list)
            for r in rr:
                times_of[r[0]].append(r[1])
            hist = {u: v1.week_hist(ts) for u, ts in times_of.items()}
            pool = [u for u, ts in times_of.items() if len(ts) >= 30 and not u.startswith("__planted_")]
            _, kept, _ = flagged(pairs, res["chosen_cut"], rr, sub_of_th)
            office[k] = [dict(size=len(c), planted_share=round(sum(u in names for u in c) / len(c), 3),
                              planted=bool(names) and sum(u in names for u in c) * 2 >= len(c),
                              **(v1.group_office(c, hist, pool, rnd) or {"office_share": None}))
                         for c in kept]
        res["group_office"] = office
        print(json.dumps(office), flush=True)
    Path(out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
