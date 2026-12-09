"""Edison sitewide v3.1 (design section 19A, Dec 8 2026): v3 with nine minute copies, an edge-p grid with a decoy-FDR
cut, harder (lag) planted operations and a 3 x 3 robustness grid. Development only until a v3.1 predictions file
freezes it: refuses any month that is neither development-only nor named in V31_FROZEN_MONTHS (empty now).

  python -I sw_v31.py ACTS_DIR WORK_DIR OUT_JSON MONTH [GAP_AUDIT_JSON]

v3 itself is unchanged: comment pairs of two accounts in the same subreddit and the same second (a second with more
than V3_MAX_ACCOUNTS_PER_SECOND accounts adds nothing), a pair needs >= 2 shared seconds, chance per pair
lambda = S0_B / B with S0_B = sum over shared (subreddit, B-second block) of nA x nB (June: B = 60), edge if
P(Poisson(lambda) >= obs) < t, flags = the k-core of the edges (June: k = 3, t = 1e-3).
  data sets   real + nine copies (seconds re-drawn within the minute, sw_run.null_rows, seeds 1-9); each data set's
              pairs and S0 come from its own rows
  points      chance block B in {30, 60, 120} x core k in {2, 3, 4}; (60, 3) is v3.1 itself
  FDR cut     per point: the loosest t in V31_EDGE_P_GRID with real flags >= 1 and mean copy flags / real <= 0.10
  planted     V31_U6_SCENARIOS x seeds 1-3: June's v3 runs (sw_run.plant_runs_spec) plus three lag scenarios;
              exact home-subreddit delta (design section 8), scored at every point and every t
Interpretation notes: design section 19A, "Implementation notes (v3.1)".

Memory: every data set is streamed day by day (pair keys spilled to bucket files, sw_pairs.PairSpill); S0 is summed
day by day from that day's profiles, so no month-wide profile table is held. A planted run holds only its home
subreddits' rows. Half-run protection: census, each data set's pair table and table with S0, and each planted run
are cached in WORK_DIR; a rerun resumes. OUT_JSON: aggregate numbers only (no account, subreddit or hash). WORK_DIR
holds account indices and hashes: PRIVATE. Progress: STATUS.txt next to OUT_JSON.
"""
import json
import os
import sys
import time
from fractions import Fraction

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from swcommon import load_constants, check_month, month_bounds, read_acts, save_json, Refused  # noqa: E402
from swcommon import kcore, component_sizes, poisson_sf_vec  # noqa: E402
import sw_pairs as SP  # noqa: E402
from sw_run import Status, day_files, census, dense, null_rows, plant_runs_spec, collect_times, file_day  # noqa
from sw_v4i import lam_sums, _savez, _load, _progress  # noqa: E402
import sw_v4redesign as RD  # noqa: E402  (peak_memory_gb)

TOP = 10


# ---------------------------------------------------------------- data sets
def dname(v):
    return "real" if v == "real" else f"null_{v[0]}_{v[1]}"


def point_key(block, k):
    return f"b{block}_k{k}"


def points(C):
    return [(b, k) for b in C.V31_GRID_BLOCKS_S for k in C.V31_GRID_CORE_K]


def day_iter(C, files, cen, m0, m1, v):
    """-> per UTC day file: (day, g, t, u) of data set v (real, or a minute copy as sw_run.null_rows makes it)."""
    for f in files:
        g, t, u = dense(read_acts(f, C, m0, m1), cen)
        if v != "real":
            g, t, u = null_rows(g, t, u, cen, v[0], v[1])
        yield file_day(f), g, t, u


def pass1(C, days, n_acc, spill_dir):
    """Same-second pair counts over the month (sw_pairs.DayStream "v3" + PairSpill) -> pairs with obs >= 2, sorted
    by key, and diagnostics (pairs seen, pair events, comments in skipped seconds, rows)."""
    ds = SP.DayStream("v3", 0, C.V3_MAX_ACCOUNTS_PER_SECOND)
    sp = SP.PairSpill(spill_dir, n_acc)
    for _, g, t, u in days:
        sp.add(ds.feed(g, t, u))
    lo, hi, obs, seen = sp.reduce(C.V3_PREFILTER_MIN_OBS)
    try:
        os.rmdir(sp.folder)
    except OSError:
        pass
    k = SP.pair_key(lo, hi)
    if k.size > 1 and not (k[1:] > k[:-1]).all():
        o = np.argsort(k, kind="stable")
        lo, hi, obs = lo[o], hi[o], obs[o]
    return {"lo": lo, "hi": hi, "obs": obs, "meta": np.array([seen, sp.events, ds.skipped, ds.rows])}


def block_sums(C, days, n_acc, n_sub, m0, m1, lo, hi, acct_n):
    """S0_B of every pair (lo, hi) for each B in V31_GRID_BLOCKS_S, from the data set's own rows, summed day by day
    (exact int64). Each pair is summed over the cells of its account with fewer comments in the month (acct_n; ties:
    lo). A block never spans two day files (B divides a day); a repeated block is refused."""
    lo, hi = np.asarray(lo, np.int64), np.asarray(hi, np.int64)
    blocks = tuple(C.V31_GRID_BLOCKS_S)
    S = {b: np.zeros(lo.size, np.int64) for b in blocks}
    if lo.size == 0:
        return S
    want = np.zeros(n_acc, bool)
    want[lo] = True
    want[hi] = True
    swap = acct_n[hi] < acct_n[lo]
    x = np.where(swap, hi, lo)
    y = np.where(swap, lo, hi)
    del swap
    last = {b: None for b in blocks}
    for _, g, t, u in days:
        m = want[u]
        g, t, u = g[m], t[m], u[m]
        if t.size == 0:
            continue
        has = np.zeros(n_acc, bool)
        has[u] = True
        idx = np.flatnonzero(has[x])
        del has
        for b in blocks:
            b0, b1 = int(t.min()) // b, int(t.max()) // b
            if last[b] is not None and b0 <= last[b]:
                raise ValueError("day files share a chance block (or are out of order)")
            last[b] = b1
            P = SP.Profiles(b, n_acc, n_sub, m0 // b, (m1 - m0) // b + 1)
            P.add(g, t, u)
            P.finish()
            S[b][idx] += lam_sums(P, P, x[idx], y[idx])[0]
            del P
    return S


def dataset_table(C, days_fn, n_acc, n_sub, m0, m1, acct_n, spill_dir, pairs_cache=None, st=None, name=""):
    """days_fn() -> a fresh day iterator. -> pair table (lo, hi, obs, S0_<B> for each block; sorted by key), meta."""
    if pairs_cache and os.path.exists(pairs_cache):
        cand = _load(pairs_cache)
    else:
        cand = pass1(C, days_fn(), n_acc, spill_dir)
        if pairs_cache:
            _savez(pairs_cache, cand)
    if st:
        st(f"pairs {name}: {cand['lo'].size} pairs with >= {C.V3_PREFILTER_MIN_OBS} shared seconds; "
           f"peak memory {RD.peak_memory_gb()}")
    S = block_sums(C, days_fn(), n_acc, n_sub, m0, m1, cand["lo"], cand["hi"], acct_n)
    out = {"lo": cand["lo"], "hi": cand["hi"], "obs": cand["obs"], "meta": cand["meta"]}
    for b, s in S.items():
        out[f"S0_{b}"] = s
    return out


# ---------------------------------------------------------------- scoring one table at every point and grid value
def score_table(C, tab, n_real=None, groups=False):
    """-> {point key: {"flagged": [unique flagged accounts per t], and if n_real: "planted" / "real" per t; if groups:
    "groups": [top component sizes per t]}}, t over V31_EDGE_P_GRID."""
    lo, hi = np.asarray(tab["lo"], np.int64), np.asarray(tab["hi"], np.int64)
    obs = np.asarray(tab["obs"], np.int64)
    out = {}
    for b in C.V31_GRID_BLOCKS_S:
        lam = np.asarray(tab[f"S0_{b}"], np.int64) / b
        p = poisson_sf_vec(obs, lam, C.V31_EDGE_P_GRID)
        for k in C.V31_GRID_CORE_K:
            r = {"flagged": []}
            if n_real is not None:
                r["planted"], r["real"] = [], []
            if groups:
                r["groups"] = []
            for t in C.V31_EDGE_P_GRID:
                e = p < t
                nodes, alive = kcore(lo[e], hi[e], k)
                r["flagged"].append(int(nodes.size))
                if n_real is not None:
                    r["planted"].append(int((nodes >= n_real).sum()))
                    r["real"].append(int((nodes < n_real).sum()))
                if groups:
                    r["groups"].append(component_sizes(lo[e][alive], hi[e][alive])[:TOP])
            out[point_key(b, k)] = r
    return out


def fdr_rows(C, real, copies):
    """real: flags per t; copies: list of flags per t (one per copy) -> per-t rows with the exact FDR test."""
    line = Fraction(str(C.V31_FDR_LINE))
    rows = []
    for i, t in enumerate(C.V31_EDGE_P_GRID):
        s = sum(c[i] for c in copies)
        mean = Fraction(s, len(copies))
        r = real[i]
        rows.append({"edge_p": t, "real_flagged": r, "copies_flagged": [c[i] for c in copies],
                     "mean_copy_flags": round(float(mean), 4), "fdr": (round(float(mean / r), 4) if r else None),
                     "qualifies": bool(r >= 1 and mean <= line * r)})
    return rows


def fdr_cut(rows):
    ok = [r["edge_p"] for r in rows if r["qualifies"]]
    return max(ok) if ok else None


def cut_rule(rows):
    """Design 19D: the FDR cut; if none, the loosest grid value at which every copy flags 0 (V31_FALLBACK_RULE);
    else no cut. -> (cut or None, "fdr" | "fallback_all_copies_0" | "none")."""
    c = fdr_cut(rows)
    if c is not None:
        return c, "fdr"
    ok = [r["edge_p"] for r in rows if all(x == 0 for x in r["copies_flagged"])]
    return (max(ok), "fallback_all_copies_0") if ok else (None, "none")


def mean_recall(runs, scen, pk, gi):
    """Exact mean over seeds of planted_flagged / planted_accounts at point pk, grid index gi."""
    rs = [r for r in runs if r["scenario"] == scen]
    if not rs:
        return None, []
    fr = [Fraction(r["points"][pk]["planted"][gi], r["planted_accounts"]) for r in rs]
    return sum(fr) / len(fr), [r["points"][pk]["planted"][gi] for r in rs]


def recall_block(C, runs, pk, gi):
    out = {}
    for scen in C.V31_U6_SCENARIOS:
        m, per = mean_recall(runs, scen, pk, gi)
        out[scen] = {"per_seed_flagged": per,
                     "planted_accounts": [r["planted_accounts"] for r in runs if r["scenario"] == scen],
                     "mean_recall": None if m is None else round(float(m), 4),
                     "mean_recall_exact": None if m is None else f"{m.numerator}/{m.denominator}"}
    return out


def lines_hit(C, runs, pk, gi):
    """P1 and P2 at point pk, grid index gi (exact fractions)."""
    res = {}
    for name, lines in (("P1", C.V31_P1), ("P2", C.V31_P2)):
        ok = True
        for scen, line in lines:
            m, _ = mean_recall(runs, scen, pk, gi)
            ok &= m is not None and m >= Fraction(str(line))
        res[name] = bool(ok)
    return res


# ---------------------------------------------------------------- planted operations
def plant_rows(C, rng, scen, home, elig_subs, times, n_days, first_idx, m0, m1):
    """sw_run.plant_rows (June, frozen; not edited) with one added mode, "lag": the event's first member (as drawn)
    posts at the event time, each other member L = scen[5] or fewer whole seconds later, uniform in [1, L]. Every
    other mode draws exactly what sw_run.plant_rows draws (tested byte-identical). Also returns the event times and
    the members per event (before the month mask), for the gap-audit note and the tests."""
    name, n_ops, size, events, mode, jitter = scen
    ev = int(round(events * n_days / C.DAYS_PER_EVENT_UNIT))
    G, T, U = [], [], []
    EV_T, EV_K = [], []
    h0, h1 = C.PLANT_OFFICE_HOURS
    for o in range(n_ops):
        base = first_idx + o * size
        made = 0
        while made < ev:
            hsub = home[int(rng.integers(len(home)))]
            t = int(times[hsub][int(rng.integers(times[hsub].size))])
            local = t + C.PLANT_OFFSET_H * 3600
            if (local // 86400 + 3) % 7 >= 5 or not h0 <= (local % 86400) // 3600 < h1:
                continue
            k = int(rng.integers(2, min(4, size) + 1))
            members = rng.choice(size, k, replace=False)
            subs = (rng.choice(elig_subs, k, replace=False) if mode == "cross" else np.full(k, hsub))
            for j, (m, sg) in enumerate(zip(members, subs)):
                if mode == "jitter":
                    dt = int(rng.integers(-jitter, jitter + 1))
                elif mode == "lag":
                    dt = 0 if j == 0 else int(rng.integers(1, jitter + 1))
                else:
                    dt = 0
                G.append(int(sg)); T.append(t + dt); U.append(base + int(m))
            EV_T.append(t); EV_K.append(k)
            made += 1
        per = len(T) // max(1, size * (o + 1))
        for i in range(size):
            for _ in range(per):
                hsub = home[int(rng.integers(len(home)))]
                G.append(int(hsub)); T.append(int(times[hsub][int(rng.integers(times[hsub].size))])); U.append(base + i)
    G, T, U = (np.array(x, np.int64) for x in (G, T, U))
    m = (T >= m0) & (T < m1)
    return G[m], T[m], U[m], first_idx + n_ops * size, np.array(EV_T, np.int64), np.array(EV_K, np.int64)


def plant_runs_v31(C, cen):
    """June's v3 runs (sw_run.plant_runs_spec, test "v3": the four v3 scenarios and cross_sub_exact, unchanged) plus
    the lag scenarios, each seed with its own stream; home subreddits drawn as plant_runs_spec does."""
    runs, elig = plant_runs_spec(C, cen)
    runs = [r for r in runs if r["test"] == "v3"]
    w = cen["sub_n"][elig] / cen["sub_n"][elig].sum()
    for li, sc in enumerate(C.V31_LAG_SCENARIOS):
        for seed in C.PLANT_SEEDS:
            rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence(
                [C.PLANT_SEED_BASE + seed, li, 0, 0, C.V31_LAG_SEED_TAG])))
            k = min(C.PLANT_HOME_SUBS, elig.size)
            home = np.sort(rng.choice(elig, k, replace=False, p=w))
            runs.append({"test": "v3", "scenario": sc, "seed": seed, "home": home, "rng": rng})
    assert sorted({r["scenario"][0] for r in runs}) == sorted(C.V31_U6_SCENARIOS)
    return runs, elig


def home_days(C, files, cen, m0, m1, H):
    """Real rows of the subreddits in the bool mask H, every day file in order: [(day, g, t, u)]."""
    out = []
    for f in files:
        t, a, s = read_acts(f, C, m0, m1)
        g = np.searchsorted(cen["subs"], s).astype(np.int64)
        m = H[g]
        out.append((file_day(f), g[m], t[m], np.searchsorted(cen["hashes"], a[m]).astype(np.int64)))
    return out


def plant_eval(C, hdays, prow, n_real, n_all, n_sub, m0, m1, real):
    """Exact delta (design section 8). hdays: the real rows of this run's home subreddits, every day in order.
    Planted comments enter only those subreddits, so a real pair's count becomes real - real-in-home +
    (real+planted)-in-home (it can only fall: a busy second can only lose pairs) and its S0 is unchanged; a real pair
    below 2 can never reach 2. Pairs with a planted account are new; their S0 come from the month's profiles of the
    home subreddits (a planted account posts nowhere else). -> post-planting table (lo, hi, obs, S0_<B>)."""
    g_p, t_p, u_p = (np.asarray(x, np.int64) for x in prow)
    pday = t_p // 86400
    K = SP.pair_key(real["lo"], real["hi"])
    cap = C.V3_MAX_ACCOUNTS_PER_SECOND
    dr, dp = SP.DayStream("v3", 0, cap), SP.DayStream("v3", 0, cap)
    kr, cr, kp, cp = [], [], [], []
    used = np.zeros(t_p.size, bool)

    def keep(keys):
        k, c = SP.count_keys(keys)
        m = SP.split_key(k)[1] >= n_real
        if K.size:
            m |= K[np.minimum(np.searchsorted(K, k), K.size - 1)] == k
        return k[m], c[m]

    def merged(day, g, t, u):
        pm = pday == day
        return (np.concatenate([g, g_p[pm]]), np.concatenate([t, t_p[pm]]), np.concatenate([u, u_p[pm]])), pm
    for day, g, t, u in hdays:
        (G, T, U), pm = merged(day, g, t, u)
        used |= pm
        k, c = keep(dr.feed(g, t, u)); kr.append(k); cr.append(c)
        k, c = keep(dp.feed(G, T, U)); kp.append(k); cp.append(c)
    kr, cr = SP.merge_counts(kr, cr)
    kp, cp = SP.merge_counts(kp, cp)

    def look(keys, vals, q):
        if keys.size == 0:
            return np.zeros(q.size, np.int64)
        pos = np.minimum(np.searchsorted(keys, q), keys.size - 1)
        return np.where(keys[pos] == q, vals[pos], 0)
    mn = C.V3_PREFILTER_MIN_OBS
    new = np.asarray(real["obs"], np.int64) - look(kr, cr, K) + look(kp, cp, K)
    mr = new >= mn
    pl = (SP.split_key(kp)[1] >= n_real) & (cp >= mn)
    lo_p, hi_p = SP.split_key(kp[pl])
    ob_p = cp[pl]
    want = np.zeros(n_all, bool)
    want[lo_p] = True
    want[hi_p] = True
    out = {"lo": np.concatenate([real["lo"][mr], lo_p]), "hi": np.concatenate([real["hi"][mr], hi_p]),
           "obs": np.concatenate([new[mr], ob_p]), "planted_comments_without_day_file": int((~used).sum())}
    for b in C.V31_GRID_BLOCKS_S:
        PH = SP.Profiles(b, n_all, n_sub, m0 // b, (m1 - m0) // b + 1, want)
        for day, g, t, u in hdays:
            (G, T, U), _ = merged(day, g, t, u)
            PH.add(G, T, U)
        PH.finish()
        out[f"S0_{b}"] = np.concatenate([np.asarray(real[f"S0_{b}"], np.int64)[mr], lam_sums(PH, PH, lo_p, hi_p)[0]])
    return out


# ---------------------------------------------------------------- gap audit (optional input)
def outage_hours(audit, month):
    if audit.get("month") != month:
        raise Refused(f"gap audit is for {audit.get('month')!r}, not {month}")
    return {int(h["hour_start_utc"]) for h in audit["flagged_hours"]}


# ---------------------------------------------------------------- main
def main(argv):
    if len(argv) not in (4, 5):
        sys.exit("usage: python -I sw_v31.py ACTS_DIR WORK_DIR OUT_JSON MONTH [GAP_AUDIT_JSON]")
    acts, work, out, month = argv[:4]
    gap_path = argv[4] if len(argv) == 5 else None
    C = load_constants()
    dev_only = check_month(C, month)
    if not dev_only and month not in C.V31_FROZEN_MONTHS:
        raise Refused(f"{month} is neither a development-only month nor in V31_FROZEN_MONTHS: v3.1 (design section "
                      "19A) runs on a scoring month only after a predictions file freezes it")
    assert C.V31_JUNE_EDGE_P == C.V3_EDGE_P and C.V31_JUNE_EDGE_P in C.V31_EDGE_P_GRID
    assert C.V31_MAIN_POINT == (C.V3_CHANCE_BLOCK_S, C.CORE_K)
    m0, m1 = month_bounds(month)
    gap = None
    if gap_path:
        with open(gap_path, encoding="utf-8") as fh:
            gap = outage_hours(json.load(fh), month)
    os.makedirs(work, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    st = Status(work)
    st.path = os.path.join(os.path.dirname(os.path.abspath(out)), "STATUS.txt")
    st(f"STARTED pid {os.getpid()} month {month} (sw_v31, design section 19A)")
    files = day_files(acts, m0, m1)
    if not files:
        raise Refused(f"no acts day files for {month} in {acts}")
    T0 = time.time()
    timing = {}
    cen = census(C, files, m0, m1, work, st)
    n_acc, n_sub = cen["hashes"].size, cen["subs"].size
    acct_n = cen["acct_n"].astype(np.int64)
    res = {"version": "edison-sitewide section 19A v3.1", "status": "DEVELOPMENT ONLY (no predictions file)",
           "unit": C.UNIT, "scope": C.SCOPE, "month": month, "development_only_because": dev_only,
           "frozen_for_v31": month in C.V31_FROZEN_MONTHS, "days": len(files), "comments": int(cen["rows"]),
           "accounts": int(n_acc), "subreddits": int(n_sub), "edge_p_grid": list(C.V31_EDGE_P_GRID),
           "fdr_line": C.V31_FDR_LINE, "fdr_rule": C.V31_FDR_RULE, "copies": [list(v) for v in C.V31_NULLS],
           "points": [list(p) for p in points(C)], "main_point": list(C.V31_MAIN_POINT)}
    datasets = ["real"] + [tuple(v) for v in C.V31_NULLS]
    per, scores = {}, {}
    real = None
    for v in datasets:
        name = dname(v)
        t0 = time.time()
        tp = os.path.join(work, f"v31_table_{name}.npz")
        if os.path.exists(tp):
            tab = _load(tp)
        else:
            def days_fn(v=v, name=name):
                return _progress(day_iter(C, files, cen, m0, m1, v), st, f"{name} day pass", len(files))
            tab = dataset_table(C, days_fn, n_acc, n_sub, m0, m1, acct_n, os.path.join(work, f"v31_spill_{name}"),
                                os.path.join(work, f"v31_pairs_{name}.npz"), st, name)
            _savez(tp, tab)
            try:
                os.remove(os.path.join(work, f"v31_pairs_{name}.npz"))
            except OSError:
                pass
        scores[name] = score_table(C, tab, groups=(v == "real"))
        seen, events, skipped, rows = (int(x) for x in tab["meta"])
        per[name] = {"rows": rows, "pairs_with_any_shared_second": seen, "pair_events": events,
                     "comments_in_skipped_seconds": skipped, "pairs_kept_min_obs": int(tab["lo"].size)}
        if v == "real":
            real = tab
        else:
            del tab
        timing[f"{name}_s"] = round(time.time() - t0, 1)
        st(f"data set {name} done ({timing[f'{name}_s']} s); peak memory {RD.peak_memory_gb()}")
    res["datasets"] = per
    nulls = [dname(tuple(v)) for v in C.V31_NULLS]
    grid = list(C.V31_EDGE_P_GRID)
    pres, cuts = {}, {}
    for b, k in points(C):
        pk = point_key(b, k)
        rows = fdr_rows(C, scores["real"][pk]["flagged"], [scores[n][pk]["flagged"] for n in nulls])
        if "groups" in scores["real"][pk]:
            for r, gsz in zip(rows, scores["real"][pk]["groups"]):
                r["real_group_sizes_top"] = gsz
        cuts[pk], how = cut_rule(rows)           # design 19D: FDR cut, else the all-copies-0 fallback
        pres[pk] = {"chance_block_s": b, "core_k": k, "by_edge_p": rows, "fdr_cut": cuts[pk], "cut_rule_used": how}
    # planted runs
    t0 = time.time()
    runs, elig = plant_runs_v31(C, cen)
    times = None
    planted = []
    for ri, r in enumerate(runs):
        pp = os.path.join(work, f"v31_plant_{ri:02d}.json")
        if os.path.exists(pp):
            with open(pp, encoding="utf-8") as fh:
                planted.append(json.load(fh))
            continue
        if times is None:
            allsubs = np.unique(np.concatenate([x["home"] for x in runs]))
            times = collect_times(C, files, cen, m0, m1, allsubs, st)
        g_p, t_p, u_p, n_all, ev_t, ev_k = plant_rows(C, r["rng"], r["scenario"], r["home"], elig, times,
                                                     len(files), n_acc, m0, m1)
        H = np.zeros(n_sub, bool)
        H[np.unique(g_p)] = True
        hd = home_days(C, files, cen, m0, m1, H)
        ev = plant_eval(C, hd, (g_p, t_p, u_p), n_acc, n_all, n_sub, m0, m1, real)
        del hd
        pr = {"scenario": r["scenario"][0], "seed": r["seed"], "planted_accounts": int(n_all - n_acc),
              "planted_comments": int(t_p.size), "events": int(ev_t.size), "home_subreddits": int(len(r["home"])),
              "planted_comments_without_day_file": ev["planted_comments_without_day_file"],
              "points": score_table(C, ev, n_real=n_acc),
              "event_hours_utc": sorted({int(x) for x in (ev_t - ev_t % 3600)})}
        del ev
        with open(pp + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(pr, fh)
        os.replace(pp + ".tmp", pp)
        planted.append(pr)
        st("plant runs", ri + 1, len(runs))
    del times
    timing["plants_s"] = round(time.time() - t0, 1)
    st(f"plants done; peak memory {RD.peak_memory_gb()}")
    # per point: recall at the FDR cut, P1 / P2
    hits = 0
    for b, k in points(C):
        pk = point_key(b, k)
        c = cuts[pk]
        if c is None:
            pres[pk].update({"at_fdr_cut": "no cut", "P1": False, "P2": False, "hit": False})
            continue
        gi = grid.index(c)
        ln = lines_hit(C, planted, pk, gi)
        row = pres[pk]["by_edge_p"][gi]
        pres[pk].update({"at_fdr_cut": {"real_flagged": row["real_flagged"], "fdr": row["fdr"],
                                        "recall": recall_block(C, planted, pk, gi)},
                         **ln, "hit": bool(ln["P1"] and ln["P2"])})
        hits += pres[pk]["hit"]
    res["robustness_points"] = pres
    res["robustness"] = {"points_hit": hits, "points": len(points(C)),
                         "share_hit": round(hits / len(points(C)), 4)}
    # v3.1 itself (the main point)
    mk = point_key(*C.V31_MAIN_POINT)
    mc = cuts[mk]
    jgi = grid.index(C.V31_JUNE_EDGE_P)
    v31 = {"fdr_cut": mc, "cut_rule_used": pres[mk]["cut_rule_used"], "fallback_rule": C.V31_FALLBACK_RULE, "fdr_by_edge_p": [{"edge_p": r["edge_p"], "fdr": r["fdr"]} for r in pres[mk]["by_edge_p"]],
           "recall_by_edge_p": {s: [recall_block(C, planted, mk, i)[s]["mean_recall"] for i in range(len(grid))]
                                for s in C.V31_U6_SCENARIOS}}
    jrow = pres[mk]["by_edge_p"][jgi]
    v31["june_rule"] = {"edge_p": C.V31_JUNE_EDGE_P, "real_flagged": jrow["real_flagged"],
                        "copies_flagged": jrow["copies_flagged"], "fdr": jrow["fdr"],
                        "recall": recall_block(C, planted, mk, jgi), **lines_hit(C, planted, mk, jgi)}
    if mc is None:
        v31.update({"U2_real_flagged_at_fdr_cut": "no cut", "U6_mean_recall_at_fdr_cut": "no cut"})
    else:
        gi = grid.index(mc)
        fr = [Fraction(p["points"][mk]["planted"][gi], p["planted_accounts"])
              for p in planted if p["scenario"] in C.V31_U6_SCENARIOS]
        m = sum(fr) / len(fr)
        v31.update({"U2_real_flagged_at_fdr_cut": pres[mk]["by_edge_p"][gi]["real_flagged"],
                    "U6_mean_recall_at_fdr_cut": round(float(m), 4),
                    "U6_mean_recall_exact": f"{m.numerator}/{m.denominator}", "U6_runs": len(fr)})
    res["v31"] = v31
    res["planted"] = [{k: v for k, v in p.items() if k != "event_hours_utc"} for p in planted]
    if gap is None:
        res["gap_audit"] = "not given"
    else:
        res["gap_audit"] = {"flagged_hours": len(gap), "planted_events_in_flagged_hours": [
            {"scenario": p["scenario"], "seed": p["seed"],
             "event_hours_flagged": sum(1 for h in p["event_hours_utc"] if h in gap)} for p in planted]}
    timing["total_s"] = round(time.time() - T0, 1)
    res["timing"] = timing
    res["memory"] = RD.peak_memory_gb()
    save_json(out, res, C)
    st(f"DONE; v3.1 FDR cut {mc}; robustness {hits}/{len(points(C))}; peak memory {res['memory']}")
    return res


if __name__ == "__main__":
    main(sys.argv[1:])
