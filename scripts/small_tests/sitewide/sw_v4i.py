"""Edison sitewide, DEVELOPMENT ONLY (design section 18, Dec 7 2026): v4i, a group-level 10-second test on one full
month. Never on a scoring month (refuses any month that is not development-only).

  python -I sw_v4i.py ACTS_DIR WORK_DIR OUT_JSON MONTH

  1. comment pairs within W = 10 s in the same subreddit, busy cap 50 (v4c's count, sw_pairs.window_pair_keys);
  2. chance per account pair from (subreddit, minute) profiles of the data set's OWN rows, in integers:
     S0 = sum n_i n_j over shared minutes, S1 = sum n_i (n_j[minute - 1] + n_j[minute + 1]),
     lambda = (A S0 + B S1) / D with window_probs(10, 60) = (A / D, B / D) = (1150 / 3600, 55 / 3600);
  3. candidate edges: obs >= 2 and D obs >= 2 (A S0 + B S1) (exact, in integers);
  4. groups: connected components of the 3-core of the candidate edges; a component of more than 500 accounts is
     "giant": reported, never flagged;
  5. p_G = P(Poisson(Lambda_G) >= X_G), X_G = sum obs, Lambda_G = sum lambda over the group's edges;
  6. flagged = accounts of non-giant groups with p_G < cut; grid 1e-3, 1e-6, ..., 1e-60; cut rule: the loosest cut at
     which all nine shuffled copies (seconds re-drawn within the minute, hour, 30-s block; seeds 1-3) flag 0.
Planted runs: sw_run.plant_runs_spec / plant_rows (test "v4"), exact home-subreddit delta. Criterion 3 shares:
sw_v4redesign.share_counts. Interpretation notes: design section 18 ("Implementation notes").

Memory: pair counts are spilled by day (sw_pairs.PairSpill); lambda is summed day by day from that day's minute
profiles (plus the neighbouring days' boundary minutes), so no month-wide profile table is ever held.
Stages are cached in WORK_DIR (a rerun resumes). OUT_JSON: aggregate numbers only (no account, subreddit, thread
or hash). WORK_DIR is PRIVATE. Progress: STATUS.txt next to OUT_JSON.
"""
import json
import os
import sys
import time
from fractions import Fraction

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from swcommon import load_constants, check_month, month_bounds, read_acts, save_json, Refused, kcore  # noqa: E402
from swcommon import poisson_sf_vec  # noqa: E402
import sw_pairs as SP  # noqa: E402
import sw_rhythm as SR  # noqa: E402
from sw_run import Status, day_files, census, dense, plant_runs_spec, collect_times, plant_rows, file_day  # noqa
import sw_v4redesign as RD  # noqa: E402

TOP = 10


# ---------------------------------------------------------------- data sets
def dname(v):
    return "real" if v == "real" else f"null_{v[0]}_{v[1]}"


def shuffle_rows(C, g, t, u, cen, kind, seed):
    """sw_run.null_rows (hash of account, subreddit, second, duplicate rank, seed); 'jitter' re-draws within
    V4I_JITTER_BLOCK_S seconds."""
    G, T, U, _ = SP.sort_rows(g, t, u)
    r = SR.dup_rank(G, T, U)
    h = SR.mix64(cen["hashes"][U], cen["subs"][G])
    block = {"minute": 60, "hour": 3600, "jitter": C.V4I_JITTER_BLOCK_S}[kind]
    return G, SR.redraw(T, block, h, r, seed), U


def day_iter(C, files, cen, m0, m1, v):
    """-> per UTC day file: (day, g, t, u) of data set v (real or a shuffled copy)."""
    for f in files:
        g, t, u = dense(read_acts(f, C, m0, m1), cen)
        if v != "real":
            g, t, u = shuffle_rows(C, g, t, u, cen, v[0], v[1])
        yield file_day(f), g, t, u


# ---------------------------------------------------------------- chance in integers
def lam_coefs(C):
    """-> (A, B, D) with window_probs(W, block) == (A / D, B / D)."""
    w, b = C.V4I_W, C.V4I_BLOCK_S
    A, B, D = b * (2 * w + 1) - w * (w + 1), w * (w + 1) // 2, b * b
    ps, pa = SP.window_probs(w, b)
    assert (A / D, B / D) == (ps, pa)
    return A, B, D


def lam_float(C, S0, S1):
    A, B, D = lam_coefs(C)
    return (A * np.asarray(S0, np.int64) + B * np.asarray(S1, np.int64)) / D


def lam_sums(PX, PY, x, y):
    """Over each X account's cells c in PX: S0 += n_X(c) n_Y(c), S1 += n_X(c) (n_Y(c - 1) + n_Y(c + 1)), Y's counts
    from PY (same key layout). Exact int64 sums (cumulative sums over the expanded cells, which are in pair order)."""
    x = np.asarray(x, np.int64)
    y = np.asarray(y, np.int64)
    S0 = np.zeros(x.size, np.int64)
    S1 = np.zeros(x.size, np.int64)
    if x.size == 0 or PX.key.size == 0:
        return S0, S1
    s0, s1 = PX.cells_of(x)
    n = s1 - s0
    sh = PX.gb + PX.bb
    assert (PY.gb, PY.bb, PY.base, PY.block_s) == (PX.gb, PX.bb, PX.base, PX.block_s)
    mask = (1 << sh) - 1
    for a, b in SP._chunks(n, SP.LAMBDA_CHUNK):
        nn = n[a:b]
        if int(nn.sum()) == 0:
            continue
        r, off = SP._expand(nn)
        pi = r + a
        ci = s0[pi] + off
        low = PX.key[ci] & mask
        na = PX.cnt[ci]
        base = y[pi] << sh
        same = na * PY.lookup(base | low)
        adj = na * (PY.lookup(base | (low - 1)) + PY.lookup(base | (low + 1)))
        ends = np.cumsum(nn)
        for S, v in ((S0, same), (S1, adj)):
            cs = np.concatenate([[0], np.cumsum(v)])
            S[a:b] += cs[ends] - cs[ends - nn]
    return S0, S1


def _profiles(C, n_acc, n_sub, m0, m1, g, t, u, want=None):
    bs = C.V4I_BLOCK_S
    P = SP.Profiles(bs, n_acc, n_sub, m0 // bs, (m1 - m0) // bs + 1, want)
    P.add(g, t, u)
    return P.finish()


def _with_neighbours(days):
    prev = None
    it = iter(days)
    cur = next(it, None)
    while cur is not None:
        nxt = next(it, None)
        yield prev, cur, nxt
        prev, cur = cur, nxt


def pair_sums(C, days, n_acc, n_sub, m0, m1, lo, hi, acct_n):
    """S0, S1 of every pair (lo, hi) from the data set's own rows, summed day by day. Each pair is summed over the
    cells of its account with fewer comments in the month (acct_n; ties: lo); a day's lookup table also holds the
    previous day's last minute and the next day's first minute. Days must not share a minute."""
    lo, hi = np.asarray(lo, np.int64), np.asarray(hi, np.int64)
    want = np.zeros(n_acc, bool)
    want[lo] = True
    want[hi] = True
    swap = acct_n[hi] < acct_n[lo]
    x = np.where(swap, hi, lo)
    y = np.where(swap, lo, hi)
    del swap
    S0 = np.zeros(lo.size, np.int64)
    S1 = np.zeros(lo.size, np.int64)
    bs = C.V4I_BLOCK_S

    def kept(d):
        day, g, t, u = d
        m = want[u]
        return day, g[m], t[m], u[m]
    last_blk = None
    for prev, cur, nxt in _with_neighbours(kept(d) for d in days):
        _, g, t, u = cur
        if t.size == 0:
            continue
        blk = t // bs
        b0, b1 = int(blk.min()), int(blk.max())
        if last_blk is not None and b0 <= last_blk:
            raise ValueError("day files share a minute (or are out of order)")
        last_blk = b1
        G, T, U = [g], [t], [u]
        for nb, edge in ((prev, b0 - 1), (nxt, b1 + 1)):
            if nb is not None and nb[2].size:
                m = (nb[2] // bs) == edge
                G.append(nb[1][m]); T.append(nb[2][m]); U.append(nb[3][m])
        PX = _profiles(C, n_acc, n_sub, m0, m1, g, t, u)
        PY = _profiles(C, n_acc, n_sub, m0, m1, np.concatenate(G), np.concatenate(T), np.concatenate(U))
        has = np.zeros(n_acc, bool)
        has[u] = True
        idx = np.flatnonzero(has[x])
        del has
        a0, a1 = lam_sums(PX, PY, x[idx], y[idx])
        S0[idx] += a0
        S1[idx] += a1
        del PX, PY, a0, a1, idx
    return S0, S1


def edge_mask(C, obs, S0, S1):
    """obs >= V4I_MIN_OBS and obs >= V4I_LAMBDA_RATIO x lambda, exactly: D obs >= ratio (A S0 + B S1)."""
    A, B, D = lam_coefs(C)
    obs = np.asarray(obs, np.int64)
    return (obs >= C.V4I_MIN_OBS) & (D * obs >= C.V4I_LAMBDA_RATIO * (A * np.asarray(S0, np.int64)
                                                                      + B * np.asarray(S1, np.int64)))


# ---------------------------------------------------------------- groups
def component_labels(lo, hi):
    """-> (sorted nodes, dense component label per node), the same partition as swcommon.component_sizes."""
    lo = np.asarray(lo, np.int64)
    hi = np.asarray(hi, np.int64)
    if lo.size == 0:
        return np.empty(0, np.int64), np.empty(0, np.int64)
    nodes, inv = np.unique(np.concatenate([lo, hi]), return_inverse=True)
    inv = inv.reshape(-1)
    ea, eb = inv[:lo.size], inv[lo.size:]
    lab = np.arange(nodes.size)
    while True:
        m = np.minimum(lab[ea], lab[eb])
        new = lab.copy()
        np.minimum.at(new, ea, m)
        np.minimum.at(new, eb, m)
        new = new[new]
        if np.array_equal(new, lab):
            break
        lab = new
    _, dense_lab = np.unique(lab, return_inverse=True)
    return nodes, dense_lab.reshape(-1).astype(np.int64)


def groups(C, lo, hi, obs, S0, S1):
    """Candidate edges -> groups of the CORE_K-core: nodes, label per node, size, X, Lambda, p (1.0 for giants)."""
    lo, hi = np.asarray(lo, np.int64), np.asarray(hi, np.int64)
    _, alive = kcore(lo, hi, C.CORE_K)
    l, h = lo[alive], hi[alive]
    nodes, lab = component_labels(l, h)
    k = int(lab.max()) + 1 if lab.size else 0
    size = np.bincount(lab, minlength=k).astype(np.int64)
    el = lab[np.searchsorted(nodes, l)] if l.size else np.empty(0, np.int64)
    X = np.zeros(k, np.int64)
    s0 = np.zeros(k, np.int64)
    s1 = np.zeros(k, np.int64)
    np.add.at(X, el, np.asarray(obs, np.int64)[alive])
    np.add.at(s0, el, np.asarray(S0, np.int64)[alive])
    np.add.at(s1, el, np.asarray(S1, np.int64)[alive])
    lam = lam_float(C, s0, s1)
    giant = size > C.V4I_GIANT
    p = np.ones(k, np.float64)
    ok = np.flatnonzero(~giant)
    if ok.size:
        p[ok] = poisson_sf_vec(X[ok], lam[ok], C.V4I_CUT_GRID)
    return {"nodes": nodes, "lab": lab, "size": size, "X": X, "lam": lam, "p": p, "giant": giant,
            "core_edges": int(l.size)}


def flagged_accounts(C, gr, cut):
    fg = (~gr["giant"]) & (gr["p"] < cut)
    return gr["nodes"][fg[gr["lab"]]] if gr["lab"].size else np.empty(0, np.int64)


def group_summary(C, gr):
    """Aggregate numbers only."""
    size, giant = gr["size"], gr["giant"]
    fl, ng, big = [], [], []
    for cut in C.V4I_CUT_GRID:
        fg = (~giant) & (gr["p"] < cut)
        fl.append(int(size[fg].sum()))
        ng.append(int(fg.sum()))
        big.append(sorted(size[fg].tolist(), reverse=True)[:TOP])
    ok = ~giant
    return {"core_accounts": int(gr["nodes"].size), "core_edges": gr["core_edges"], "groups": int(size.size),
            "giant_groups": int(giant.sum()), "giant_sizes": sorted(size[giant].tolist(), reverse=True),
            "accounts_in_giants": int(size[giant].sum()),
            "non_giant_group_sizes_top": sorted(size[ok].tolist(), reverse=True)[:TOP],
            "flagged_by_grid": fl, "groups_flagged_by_grid": ng, "largest_flagged_groups_by_grid": big}


# ---------------------------------------------------------------- one data set
def pass1(C, days, n_acc, spill_dir):
    """-> pairs with obs >= V4I_MIN_OBS (lo, hi, obs; sorted by key) and diagnostics."""
    ds = SP.DayStream("v4", C.V4I_W, C.V4I_MAX_IN_WINDOW)
    sp = SP.PairSpill(spill_dir, n_acc)
    for _, g, t, u in days:
        sp.add(ds.feed(g, t, u))
    lo, hi, obs, seen = sp.reduce(C.V4I_MIN_OBS)
    try:
        os.rmdir(sp.folder)
    except OSError:
        pass
    k = SP.pair_key(lo, hi)
    if k.size > 1 and not (k[1:] > k[:-1]).all():
        o = np.argsort(k, kind="stable")
        lo, hi, obs = lo[o], hi[o], obs[o]
    return {"lo": lo, "hi": hi, "obs": obs,
            "meta": np.array([seen, sp.events, ds.skipped, ds.rows, int((obs >= 3).sum())])}


def dataset_edges(C, days_fn, n_acc, n_sub, m0, m1, acct_n, spill_dir, st=None, name=""):
    """days_fn() -> a fresh day iterator. -> candidate edges (lo, hi, obs, S0, S1; sorted by key) and counts."""
    cand = pass1(C, days_fn(), n_acc, spill_dir)
    if st:
        st(f"pass1 {name} done: {cand['lo'].size} pairs with obs >= {C.V4I_MIN_OBS}; peak memory {RD.peak_memory_gb()}")
    S0, S1 = pair_sums(C, days_fn(), n_acc, n_sub, m0, m1, cand["lo"], cand["hi"], acct_n)
    e = edge_mask(C, cand["obs"], S0, S1)
    out = {"lo": cand["lo"][e], "hi": cand["hi"][e], "obs": cand["obs"][e], "S0": S0[e], "S1": S1[e],
           "meta": np.concatenate([cand["meta"], [cand["lo"].size, int(e.sum())]])}
    return out


def dataset_counts(meta, edges):
    seen, events, skipped, rows, ge3, ge2, ne = (int(x) for x in meta)
    acc = np.unique(np.concatenate([edges["lo"], edges["hi"]])).size
    return {"rows": rows, "pairs_seen": seen, "pair_events": events, "comments_skipped_busy_window": skipped,
            "pairs_obs_ge2": ge2, "pairs_obs_ge3": ge3, "candidate_edges": ne, "accounts_in_candidate_edges": int(acc)}


# ---------------------------------------------------------------- planted runs (exact home-subreddit delta)
def plant_eval(C, home_days, prow, n_real, n_all, n_sub, m0, m1, real):
    """home_days: [(day, g, t, u)] the real rows of this run's home subreddits, every day in order. prow: planted
    (g, t, u). real: the real data set's candidate edges (lo, hi, obs, S0, S1; sorted by key). Planted comments
    enter only the home subreddits: a real pair's obs becomes real - real-in-home + (real+planted)-in-home (it can
    only fall) and its S0 / S1 are unchanged, so only real candidate edges can stay edges. Pairs with a planted
    account are new; their S0 / S1 come from the month's minute profiles of the home subreddits (a planted account
    posts nowhere else). -> post-planting candidate edges (lo, hi, obs, S0, S1) and a count of planted comments
    that fell on no day file."""
    g_p, t_p, u_p = (np.asarray(x, np.int64) for x in prow)
    pday = t_p // 86400
    K = SP.pair_key(real["lo"], real["hi"])
    dr = SP.DayStream("v4", C.V4I_W, C.V4I_MAX_IN_WINDOW)
    dp = SP.DayStream("v4", C.V4I_W, C.V4I_MAX_IN_WINDOW)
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
    for day, g, t, u in home_days:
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
    new = real["obs"] - look(kr, cr, K) + look(kp, cp, K)
    mr = edge_mask(C, new, real["S0"], real["S1"])
    pl = (SP.split_key(kp)[1] >= n_real) & (cp >= C.V4I_MIN_OBS)
    lo_p, hi_p = SP.split_key(kp[pl])
    ob_p = cp[pl]
    want = np.zeros(n_all, bool)
    want[lo_p] = True
    want[hi_p] = True
    bs = C.V4I_BLOCK_S
    PH = SP.Profiles(bs, n_all, n_sub, m0 // bs, (m1 - m0) // bs + 1, want)
    for day, g, t, u in home_days:
        (G, T, U), _ = merged(day, g, t, u)
        PH.add(G, T, U)
    PH.finish()
    s0p, s1p = lam_sums(PH, PH, lo_p, hi_p)
    mp = edge_mask(C, ob_p, s0p, s1p)
    return {"lo": np.concatenate([real["lo"][mr], lo_p[mp]]), "hi": np.concatenate([real["hi"][mr], hi_p[mp]]),
            "obs": np.concatenate([new[mr], ob_p[mp]]), "S0": np.concatenate([real["S0"][mr], s0p[mp]]),
            "S1": np.concatenate([real["S1"][mr], s1p[mp]]),
            "planted_comments_without_day_file": int((~used).sum())}


def plant_summary(C, ev, n_real):
    gr = groups(C, ev["lo"], ev["hi"], ev["obs"], ev["S0"], ev["S1"])
    pf, rf = [], []
    for cut in C.V4I_CUT_GRID:
        nodes = flagged_accounts(C, gr, cut)
        pf.append(int((nodes >= n_real).sum()))
        rf.append(int((nodes < n_real).sum()))
    pl_nodes = gr["nodes"] >= n_real
    in_giant = gr["giant"][gr["lab"]] if gr["lab"].size else np.zeros(0, bool)
    pl_groups = np.unique(gr["lab"][pl_nodes])
    best = float(gr["p"][pl_groups].min()) if pl_groups.size else None
    acc_e = np.unique(np.concatenate([ev["lo"], ev["hi"]]))
    return {"planted_flagged_by_grid": pf, "real_flagged_by_grid": rf,
            "planted_in_candidate_edges": int((acc_e >= n_real).sum()),
            "planted_in_core": int(pl_nodes.sum()), "planted_in_giant": int((pl_nodes & in_giant).sum()),
            "groups_with_planted": int(pl_groups.size),
            "sizes_of_groups_with_planted": sorted(gr["size"][pl_groups].tolist(), reverse=True)[:TOP],
            "min_p_of_groups_with_planted": best}


# ---------------------------------------------------------------- cut rule
def choose_cut(C, null_flags):
    """null_flags: {name: [flags per grid value]} -> the loosest (largest) cut at which every null flags 0."""
    ok = [c for i, c in enumerate(C.V4I_CUT_GRID) if all(f[i] == 0 for f in null_flags.values())]
    return max(ok) if ok else None


def decoy_fdr(real_flags, null_flags):
    out = []
    for i, r in enumerate(real_flags):
        mean = sum(f[i] for f in null_flags.values()) / len(null_flags)
        out.append({"mean_copy_flags": round(mean, 3), "real_flags": r,
                    "fdr": (round(mean / r, 4) if r else None)})
    return out


# ---------------------------------------------------------------- cache helpers
def _savez(path, d):
    tmp = path + ".tmp.npz"
    np.savez(tmp, **d)
    os.replace(tmp, path)


def _load(path):
    with np.load(path, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def _progress(it, st, stage, total):
    for i, x in enumerate(it):
        yield x
        st(stage, i + 1, total)


# ---------------------------------------------------------------- main
def main(argv):
    if len(argv) != 4:
        sys.exit("usage: python -I sw_v4i.py ACTS_DIR WORK_DIR OUT_JSON MONTH")
    acts, work, out, month = argv
    C = load_constants()
    dev_only = check_month(C, month)
    if not dev_only:
        raise Refused(f"{month} is not a development-only month: v4i (design section 18) runs on development data only")
    assert (C.V4R_MEGA_THREAD, C.V4R_PASS_SHARE_RATIO) == (C.V4I_MEGA_THREAD, C.V4I_PASS_SHARE_RATIO)
    m0, m1 = month_bounds(month)
    os.makedirs(work, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    st = Status(work)
    st.path = os.path.join(os.path.dirname(os.path.abspath(out)), "STATUS.txt")
    st(f"STARTED pid {os.getpid()} month {month} (sw_v4i, design section 18)")
    files = day_files(acts, m0, m1)
    if not files:
        raise Refused(f"no acts day files for {month} in {acts}")
    T0 = time.time()
    timing = {}
    cen = census(C, files, m0, m1, work, st)
    n_acc, n_sub = cen["hashes"].size, cen["subs"].size
    acct_n = cen["acct_n"].astype(np.int64)
    res = {"version": "edison-sitewide section 18 v4i", "status": "DEVELOPMENT ONLY (no predictions file)",
           "unit": C.UNIT, "scope": C.SCOPE, "month": month, "development_only_because": dev_only,
           "days": len(files), "comments": int(cen["rows"]), "accounts": int(n_acc), "subreddits": int(n_sub),
           "grid": list(C.V4I_CUT_GRID), "cut_rule": C.V4I_CUT_RULE,
           "lambda_coefficients_A_B_D": list(lam_coefs(C))}
    datasets = ["real"] + [tuple(v) for v in C.V4I_NULLS]
    per = {}
    real = real_gr = None
    for v in datasets:
        name = dname(v)
        t0 = time.time()
        ep = os.path.join(work, f"edges_{name}.npz")
        if os.path.exists(ep):
            edges = _load(ep)
        else:
            def days_fn(v=v, name=name):
                return _progress(day_iter(C, files, cen, m0, m1, v), st, f"{name} day pass", len(files))
            edges = dataset_edges(C, days_fn, n_acc, n_sub, m0, m1, acct_n, os.path.join(work, f"spill_{name}"),
                                  st, name)
            _savez(ep, edges)
        gr = groups(C, edges["lo"], edges["hi"], edges["obs"], edges["S0"], edges["S1"])
        per[name] = dataset_counts(edges["meta"], edges) | group_summary(C, gr)
        if v == "real":
            real, real_gr = edges, gr
        else:
            del edges, gr
        timing[f"{name}_s"] = round(time.time() - t0, 1)
        st(f"data set {name} done ({timing[f'{name}_s']} s); peak memory {RD.peak_memory_gb()}")
    res["datasets"] = per
    nulls = {dname(tuple(v)): per[dname(tuple(v))]["flagged_by_grid"] for v in C.V4I_NULLS}
    cut = choose_cut(C, nulls)
    res["chosen_cut"] = cut
    res["decoy_fdr_by_grid"] = decoy_fdr(per["real"]["flagged_by_grid"], nulls)
    # planted runs
    t0 = time.time()
    runs, elig = plant_runs_spec(C, cen)
    runs = [r for r in runs if r["test"] == "v4"]
    allsubs = np.unique(np.concatenate([r["home"] for r in runs]))
    times = collect_times(C, files, cen, m0, m1, allsubs, st)
    inU = np.zeros(n_sub, bool)
    inU[allsubs] = True
    cache = []
    for day, g, t, u in _progress(day_iter(C, files, cen, m0, m1, "real"), st, "plant home rows", len(files)):
        m = inU[g]
        cache.append((day, g[m].astype(np.int32), t[m], u[m].astype(np.int32)))
    st(f"plant home rows cached: {sum(c[2].size for c in cache)} rows; peak memory {RD.peak_memory_gb()}")
    planted = []
    for ri, r in enumerate(runs):
        pp = os.path.join(work, f"plant_{ri:02d}.json")
        g_p, t_p, u_p, r["n_all"] = plant_rows(C, r["rng"], r["scenario"], r["home"], elig, times, len(files),
                                               n_acc, m0, m1)
        if os.path.exists(pp):
            with open(pp, encoding="utf-8") as fh:
                planted.append(json.load(fh))
            continue
        H = np.zeros(n_sub, bool)
        H[np.unique(g_p)] = True
        hd = [(d, g[H[g]].astype(np.int64), t[H[g]], u[H[g]].astype(np.int64)) for d, g, t, u in cache]
        ev = plant_eval(C, hd, (g_p, t_p, u_p), n_acc, r["n_all"], n_sub, m0, m1, real)
        del hd
        pr = {"scenario": r["scenario"][0], "seed": r["seed"], "planted_accounts": int(r["n_all"] - n_acc),
              "planted_comments": int(t_p.size), "home_subreddits": int(len(r["home"])),
              "planted_comments_without_day_file": ev["planted_comments_without_day_file"],
              **plant_summary(C, ev, n_acc)}
        with open(pp + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(pr, fh)
        os.replace(pp + ".tmp", pp)
        planted.append(pr)
        st("plant runs", ri + 1, len(runs))
    del cache
    timing["plants_s"] = round(time.time() - t0, 1)
    st(f"plants done; peak memory {RD.peak_memory_gb()}")
    res["planted"] = planted
    res["recall_by_grid"] = {}
    for scen in dict.fromkeys(p["scenario"] for p in planted):
        rs = [p for p in planted if p["scenario"] == scen]
        res["recall_by_grid"][scen] = {
            "planted_accounts_per_seed": [p["planted_accounts"] for p in rs],
            "planted_flagged_per_seed_by_grid": [[p["planted_flagged_by_grid"][i] for p in rs]
                                                 for i in range(len(C.V4I_CUT_GRID))]}
    # criterion 3 (real data only)
    t0 = time.time()
    grp = {"base_candidate_edges": np.unique(np.concatenate([real["lo"], real["hi"]]))}
    if cut is not None:
        grp[f"v4i@{cut!r}"] = flagged_accounts(C, real_gr, cut)
    c3p = os.path.join(work, "crit3_counts.json")
    if os.path.exists(c3p):
        with open(c3p, encoding="utf-8") as fh:
            counts = json.load(fh)
    else:
        counts = RD.share_counts(C, files, cen, m0, m1, grp, st)
        with open(c3p, "w", encoding="utf-8") as fh:
            json.dump(counts, fh)
    timing["crit3_s"] = round(time.time() - t0, 1)
    for d in counts.values():
        d["share_in_own_top_subreddit"] = RD._share(d, "comments_in_own_top_subreddit")
        d["share_in_threads_ge_1000"] = RD._share(d, "comments_in_threads_ge_1000")
    res["criterion3_counts"] = counts
    # verdict
    vd = {"c1_cut_found": cut is not None, "chosen_cut": cut}
    if cut is None:
        vd.update({"c2_recall": "not evaluated (no cut)", "c2_pass": False,
                   "c3": "not evaluated (no cut)", "c3_pass": False})
    else:
        gi = list(C.V4I_CUT_GRID).index(cut)
        rec, ok2 = {}, True
        for scen, line in C.V4I_PASS_RECALL:
            rs = [p for p in planted if p["scenario"] == scen]
            mean = sum(Fraction(p["planted_flagged_by_grid"][gi], p["planted_accounts"]) for p in rs) / len(rs)
            rec[scen] = {"per_seed_flagged": [p["planted_flagged_by_grid"][gi] for p in rs],
                         "planted_accounts": [p["planted_accounts"] for p in rs],
                         "mean_recall": round(float(mean), 4), "line": line,
                         "pass": bool(mean >= Fraction(line).limit_denominator(1000))}
            ok2 &= rec[scen]["pass"]
        base = counts["base_candidate_edges"]
        fl = counts[f"v4i@{cut!r}"]
        ok3, note = RD.crit3_check(C, fl, base)
        vd.update({"c2_recall": rec, "c2_pass": bool(ok2),
                   "c3": {"real_flagged": fl["accounts"], "note": note,
                          "flagged_share_threads_ge_1000": fl["share_in_threads_ge_1000"],
                          "baseline_share_threads_ge_1000": base["share_in_threads_ge_1000"],
                          "flagged_share_own_top_subreddit": fl["share_in_own_top_subreddit"],
                          "baseline_share_own_top_subreddit": base["share_in_own_top_subreddit"],
                          "ratio_line": C.V4I_PASS_SHARE_RATIO},
                   "c3_pass": bool(ok3)})
    vd["pass"] = bool(vd["c1_cut_found"] and vd["c2_pass"] and vd["c3_pass"])
    res["verdict"] = vd
    timing["total_s"] = round(time.time() - T0, 1)
    res["timing"] = timing
    res["memory"] = RD.peak_memory_gb()
    save_json(out, res, C)
    st(f"DONE; verdict pass={vd['pass']}; peak memory {res['memory']}")
    return res


if __name__ == "__main__":
    main(sys.argv[1:])
