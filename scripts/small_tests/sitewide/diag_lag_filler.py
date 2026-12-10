"""Diagnosis (Dec 9 2026, after May was scored): why medium_lag300 seed 2 and medium_lag60 seed 1 flag planted accounts.
Replays plant_rows from the fixed seeds; aggregates only (no ids, no names)."""
import sys, os, itertools
import numpy as np
sys.path.insert(0, r"C:\Users\pc-user\projects\socialscope-work\scripts\small_tests\sitewide")
from swcommon import load_constants, month_bounds
import sw_run as R, sw_v31 as V
from sw_v4i import _load
C = load_constants(); m0, m1 = month_bounds("2026-05")
acts = r"C:\Users\pc-user\socialscope_data\sitewide\acts_2026-05"
cen = _load(r"C:\Users\pc-user\socialscope_data\sitewide\may_v31\work\census.npz")
files = R.day_files(acts, m0, m1)
runs, elig = V.plant_runs_v31(C, cen)
allsubs = np.unique(np.concatenate([r["home"] for r in runs]))
times = R.collect_times(C, files, cen, m0, m1, allsubs, lambda *a, **k: None)
def conc(t):
    # observed same-second pairs vs what the minute model expects (sum n_m^2 / 60)
    _, cs = np.unique(t, return_counts=True); _, cm = np.unique(t // 60, return_counts=True)
    ss = (cs * (cs - 1)).sum() / 2; mm = (cm * (cm - 1)).sum() / 2 / 60
    top = np.sort(cs)[::-1]
    return ss / mm if mm else float("nan"), int(top[0]), round(float(top[:100].sum() / t.size), 4)
n_acc = cen["hashes"].size
for r in runs:
    name = r["scenario"][0]
    stats = [conc(times[int(h)]) for h in r["home"]]
    g, t, u, n_all, ev_t, ev_k = V.plant_rows(C, r["rng"], r["scenario"], r["home"], elig, times, len(files), n_acc, m0, m1)
    n_ev = int(ev_k.sum())
    src = np.zeros(t.size, bool); src[:n_ev] = True          # n_ops = 1 for medium scenarios: event rows come first
    # planted-planted same-second pairs (same subreddit), by where the two rows came from
    key = g * (1 << 40) + t
    o = np.argsort(key, kind="stable"); ks, us, ss = key[o], u[o], src[o]
    cnt = {"event-event": 0, "event-filler": 0, "filler-filler": 0}; pair_obs = {}
    i = 0
    while i < ks.size:
        j = i
        while j < ks.size and ks[j] == ks[i]: j += 1
        for a, b in itertools.combinations(range(i, j), 2):
            if us[a] == us[b]: continue
            kind = "event-event" if ss[a] and ss[b] else ("filler-filler" if not ss[a] and not ss[b] else "event-filler")
            cnt[kind] += 1
            p = (min(us[a], us[b]), max(us[a], us[b])); pair_obs[p] = pair_obs.get(p, 0) + 1
        i = j
    ge2 = sum(1 for v in pair_obs.values() if v >= 2)
    print(f"{name:16s} s{r['seed']} home conc(ss/minute-model, top-second n, top100 share) {stats} | same-second planted pairs {cnt} | pairs obs>=2: {ge2}")
