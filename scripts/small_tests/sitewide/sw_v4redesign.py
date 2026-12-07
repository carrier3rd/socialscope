"""Edison sitewide, DEVELOPMENT ONLY (design section 17, Dec 7 2026): three 10-second redesigns of ST-13 v4c, run on
the development week only. Never on a scoring month (refuses any month that is not development-only).

  python -I sw_v4redesign.py ACTS_DIR WORK_DIR OUT_JSON MONTH

  v4f  jitter window: W = 5 s, chance block 30 s (lam_hour's formula, window_probs(5, 30)), Poisson tail, v4c's
       cut grid; cut rule over nine copies (v4c's six + seconds re-drawn within the 30-s block, seeds 1-3).
  v4g  whole-series alignment (DeBot): W = 10 s candidate pairs as v4c; s = m / min(n_A, n_B); an edge needs
       min(n_A, n_B) >= 10 and s >= cut; cut rule over v4c's six copies.
  v4h  disparity-filter backbone: W = 10 s candidate pairs as v4c, w = comment pairs; alpha = min over both ends of
       (1 - w / s_i) ** (k_i - 1), degree 1 -> 1; an edge is kept if alpha < cut; cut rule over v4c's six copies.
Shared: subreddit scope, busy cap 50 within the variant's window, >= 3 comment pairs, 3-core of kept edges, the
same planted runs as v4c (sw_run.plant_runs_spec / plant_rows, test "v4"). Every shuffled copy recomputes its own
profiles and statistics from its own rows (design section 15's v4e flaw). Interpretation notes: design section 17.

Stages (cached in WORK_DIR, so a rerun resumes): census; per data set pass 1 (pair counts, W = 5 and W = 10,
spilled by account range) and pass 2 (30-s profiles of the W = 5 candidates; W = 10 candidate comment-pair events
with comment ids, and (account, subreddit) counts, for v4g); planted runs (exact home-subreddit delta, extended to
v4g's per-subreddit m and n and to v4h's whole candidate graph); criterion 3's shares (thread sizes from the acts
column th). OUT_JSON: aggregate numbers only (no account, subreddit, thread or hash). WORK_DIR is PRIVATE.
Progress: STATUS.txt next to OUT_JSON.
"""
import json
import os
import sys
import time
from fractions import Fraction

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from swcommon import load_constants, check_month, month_bounds, read_acts, save_json, Refused, SMALL_TESTS  # noqa
import sw_pairs as SP  # noqa: E402
import sw_rhythm as SR  # noqa: E402
from sw_run import Status, day_files, census, dense, plant_runs_spec, collect_times, plant_rows, file_day  # noqa

PLANT_ID_BASE = 1 << 62      # comment ids of planted rows (real rows: day << 40 | row)
TOP = 5


# ---------------------------------------------------------------- data sets
def dname(v):
    return "real" if v == "real" else f"null_{v[0]}_{v[1]}"


def null_block(C, kind):
    return {"minute": 60, "hour": 3600, "jitter": C.V4F_BLOCK_S}[kind]


def shuffle_rows(C, g, t, u, ids, cen, kind, seed):
    """sw_run.null_rows with the comment ids carried along; kind 'jitter' re-draws within V4F_BLOCK_S seconds."""
    G, T, U, o = SP.sort_rows(g, t, u)
    r = SR.dup_rank(G, T, U)
    h = SR.mix64(cen["hashes"][U], cen["subs"][G])
    return G, SR.redraw(T, null_block(C, kind), h, r, seed), U, np.asarray(ids, np.int64)[o]


def day_iter(C, files, cen, m0, m1, v):
    """-> per UTC day file: (day, g, t, u, ids) of data set v (real or a shuffled copy)."""
    for di, f in enumerate(files):
        g, t, u = dense(read_acts(f, C, m0, m1), cen)
        ids = (np.int64(di) << np.int64(40)) | np.arange(t.size, dtype=np.int64)
        if v != "real":
            g, t, u, ids = shuffle_rows(C, g, t, u, ids, cen, v[0], v[1])
        yield file_day(f), g, t, u, ids


# ---------------------------------------------------------------- comment-pair events with comment ids
def window_pair_events(g, t, u, w, cap, is_new=None):
    """Rows sorted by (g, t, u) -> (src, dst) row indices of every counted comment pair, exactly the pairs
    sw_pairs.window_pair_keys counts (src the later comment, at most `cap` earlier comments of its scope within w,
    different accounts)."""
    e = np.empty(0, np.int64)
    if t.size == 0:
        return e, e
    c = (g << 32) | t
    low = (g << 32) | np.maximum(t - w, 0)
    j = np.searchsorted(c, low, side="left")
    cnt = np.arange(t.size) - j
    use = cnt <= cap
    if is_new is not None:
        use &= is_new
    npair = np.where(use, cnt, 0)
    S, D = [], []
    for a, b in SP._chunks(npair):
        r, off = SP._expand(npair[a:b])
        src = r + a
        dst = src - 1 - off
        keep = u[src] != u[dst]
        S.append(src[keep])
        D.append(dst[keep])
    return (np.concatenate(S), np.concatenate(D)) if S else (e, e)


class EventStream:
    """sw_pairs.DayStream('v4') that returns events (lo, hi, scope, id of lo's comment, id of hi's comment)."""

    def __init__(self, w, cap):
        self.w, self.cap = w, cap
        self.tail = (np.empty(0, np.int64),) * 4
        self.last_t = None

    def feed(self, g, t, u, ids):
        g, t, u, ids = (np.asarray(x, np.int64) for x in (g, t, u, ids))
        e = np.empty(0, np.int64)
        if t.size == 0:
            return e, e, e, e, e
        if self.last_t is not None and int(t.min()) <= self.last_t:
            raise ValueError("shards must be strictly later than the rows before them")
        tg, tt, tu, ti = self.tail
        G, T, U = np.concatenate([tg, g]), np.concatenate([tt, t]), np.concatenate([tu, u])
        I = np.concatenate([ti, ids])
        new = np.concatenate([np.zeros(tt.size, bool), np.ones(t.size, bool)])
        G, T, U, o = SP.sort_rows(G, T, U)
        I, new = I[o], new[o]
        src, dst = window_pair_events(G, T, U, self.w, self.cap, new)
        self.last_t = int(t.max())
        keep = T >= self.last_t - self.w
        self.tail = (G[keep], T[keep], U[keep], I[keep])
        us, ud = U[src], U[dst]
        sw = us < ud
        return (np.minimum(us, ud), np.maximum(us, ud), G[src], np.where(sw, I[src], I[dst]),
                np.where(sw, I[dst], I[src]))


class AcctSub:
    """Comments per (account, subreddit), for the accounts in `want` (bool array) or all."""

    def __init__(self, n_sub, want=None):
        self.gb = max(1, int(n_sub).bit_length())
        self.want = want
        self.pk, self.pc = [], []
        self.key = self.cnt = None

    def add(self, g, u):
        g, u = np.asarray(g, np.int64), np.asarray(u, np.int64)
        if self.want is not None:
            m = self.want[u]
            g, u = g[m], u[m]
        k, c = SP.count_keys(((u << self.gb) | g).astype(np.uint64))
        self.pk.append(k)
        self.pc.append(c)

    def finish(self):
        k, c = SP.merge_counts(self.pk, self.pc)
        self.pk, self.pc = [], []
        self.key, self.cnt = k.astype(np.int64), c
        return self

    def lookup(self, u, g):
        q = (np.asarray(u, np.int64) << self.gb) | np.asarray(g, np.int64)
        if self.key.size == 0:
            return np.zeros(q.shape, np.int64)
        pos = np.minimum(np.searchsorted(self.key, q), self.key.size - 1)
        return np.where(self.key[pos] == q, self.cnt[pos], 0)


def _distinct_count(ci, x, n):
    """Number of distinct x per group ci (0 .. n-1)."""
    if ci.size == 0:
        return np.zeros(n, np.int64)
    o = np.lexsort((x, ci))
    c2, x2 = ci[o], x[o]
    new = np.ones(c2.size, bool)
    new[1:] = (c2[1:] != c2[:-1]) | (x2[1:] != x2[:-1])
    return np.bincount(c2[new], minlength=n).astype(np.int64)


def align_aggregate(ev, counts):
    """Events (lo, hi, scope, id_lo, id_hi) -> per pair (sorted keys): obs (comment pairs), m_lo / m_hi (distinct
    comments of lo / hi in at least one counted comment pair with the other), n_lo / n_hi (comments of lo / hi in
    the subreddits where the pair has at least one counted comment pair)."""
    lo, hi, gs, il, ih = ev
    key = SP.pair_key(lo, hi)
    K, ci = np.unique(key, return_inverse=True)
    ci = ci.reshape(-1).astype(np.int64)
    n = K.size
    obs = np.bincount(ci, minlength=n).astype(np.int64)
    m_lo = _distinct_count(ci, il, n)
    m_hi = _distinct_count(ci, ih, n)
    if ci.size:
        o = np.lexsort((gs, ci))
        c2, g2 = ci[o], gs[o]
        new = np.ones(c2.size, bool)
        new[1:] = (c2[1:] != c2[:-1]) | (g2[1:] != g2[:-1])
        cs, gsub = c2[new], g2[new]
    else:
        cs = gsub = np.empty(0, np.int64)
    klo, khi = SP.split_key(K)
    n_lo = np.rint(np.bincount(cs, weights=counts.lookup(klo[cs], gsub), minlength=n)).astype(np.int64)
    n_hi = np.rint(np.bincount(cs, weights=counts.lookup(khi[cs], gsub), minlength=n)).astype(np.int64)
    return {"key": K, "obs": obs, "m_lo": m_lo, "m_hi": m_hi, "n_lo": n_lo, "n_hi": n_hi}


def _cat_events(parts):
    if not parts:
        return (np.empty(0, np.int64),) * 5
    return tuple(np.concatenate([p[i] for p in parts]) for i in range(5))


def _filter_events(ev, K, n_real=None):
    """Keep events whose pair key is in sorted K (or, when n_real is given, whose higher account is planted)."""
    key = SP.pair_key(ev[0], ev[1])
    m = np.zeros(key.size, bool)
    if K.size:
        m = K[np.minimum(np.searchsorted(K, key), K.size - 1)] == key
    if n_real is not None:
        m |= ev[1] >= n_real
    return tuple(x[m] for x in ev)


# ---------------------------------------------------------------- statistics per variant
def v4f_pvalues(C, lo, hi, obs, P30):
    ps, pa = SP.window_probs(C.V4F_W, C.V4F_BLOCK_S)
    return SP.poisson_sf_vec(obs, SP.lam_hour(P30, lo, hi, ps, pa), C.V4F_CUT_GRID)


def v4g_parts(m_lo, m_hi, n_lo, n_hi):
    """-> (m, min n): m is the smaller account's matched comments; on a tie in n, the larger of the two m."""
    mn = np.minimum(n_lo, n_hi)
    m = np.where(n_lo < n_hi, m_lo, np.where(n_hi < n_lo, m_hi, np.maximum(m_lo, m_hi)))
    return m, mn


def v4h_alpha(lo, hi, w):
    """Disparity filter: alpha_ij = min over both ends of (1 - w_ij / s_i) ** (k_i - 1); a degree-1 end gives 1."""
    lo, hi = np.asarray(lo, np.int64), np.asarray(hi, np.int64)
    w = np.asarray(w, np.float64)
    if lo.size == 0:
        return np.empty(0, np.float64)
    nodes, inv = np.unique(np.concatenate([lo, hi]), return_inverse=True)
    inv = inv.reshape(-1)
    ea, eb = inv[:lo.size], inv[lo.size:]
    s = np.bincount(ea, weights=w, minlength=nodes.size) + np.bincount(eb, weights=w, minlength=nodes.size)
    k = np.bincount(ea, minlength=nodes.size) + np.bincount(eb, minlength=nodes.size)

    def end(x):
        return np.where(k[x] == 1, 1.0, np.power(1.0 - w / s[x], (k[x] - 1).astype(np.float64)))
    return np.minimum(end(ea), end(eb))


def edge_mask(C, variant, st, cut):
    if variant == "v4f":
        return st["p"] < cut
    if variant == "v4g":
        pct = int(round(cut * 100))                 # exact: 100 m >= pct x min n, in integers
        return (st["mn"] >= C.V4G_MIN_ACTIVITIES) & (100 * st["m"] >= pct * st["mn"])
    return st["alpha"] < cut


def flagged(C, variant, st, cut):
    e = edge_mask(C, variant, st, cut)
    nodes, alive = SP.kcore(st["lo"][e], st["hi"][e], C.CORE_K)
    return nodes, SP.component_sizes(st["lo"][e][alive], st["hi"][e][alive])


def variants(C):
    """name -> (window, grid in the constants' order, looser(a, b) -> a is looser than b, null data sets)."""
    return {"v4f": (C.V4F_W, tuple(C.V4F_CUT_GRID), True, tuple(tuple(v) for v in C.V4F_NULLS)),
            "v4g": (C.V4G_W, tuple(C.V4G_CUT_GRID), False, tuple(tuple(v) for v in C.V4_NULLS)),
            "v4h": (C.V4H_W, tuple(C.V4H_CUT_GRID), True, tuple(tuple(v) for v in C.V4_NULLS))}


def loose_order(grid, larger_is_looser):
    """Grid sorted from strict to loose."""
    return sorted(grid, reverse=not larger_is_looser)


def choose_cut(grid, larger_is_looser, null_flags):
    """null_flags: {name: [flag count per grid value]} -> loosest cut at which every null flags 0 (or None)."""
    ok = [c for i, c in enumerate(grid) if all(f[i] == 0 for f in null_flags.values())]
    if not ok:
        return None
    return loose_order(ok, larger_is_looser)[-1]


def one_looser(grid, larger_is_looser, cut):
    if cut is None:
        return None
    o = loose_order(grid, larger_is_looser)
    i = o.index(cut)
    return o[i + 1] if i + 1 < len(o) else None


# ---------------------------------------------------------------- one data set: pass 1 and pass 2
def pass1(C, days, n_acc, spill_dir, do5, do10):
    """-> candidate pairs (lo, hi, obs; sorted by key) for W = 5 and/or W = 10, plus pair-count diagnostics."""
    streams = {}
    if do5:
        streams[5] = (SP.DayStream("v4", C.V4F_W, C.V4_MAX_IN_WINDOW), SP.PairSpill(os.path.join(spill_dir, "w5"), n_acc))
    if do10:
        streams[10] = (SP.DayStream("v4", C.V4G_W, C.V4_MAX_IN_WINDOW),
                       SP.PairSpill(os.path.join(spill_dir, "w10"), n_acc))
    for _, g, t, u, _ids in days:
        for ds, sp in streams.values():
            sp.add(ds.feed(g, t, u))
    out = {}
    for w, (ds, sp) in streams.items():
        lo, hi, obs, seen = sp.reduce(C.V4_MIN_OBS)
        o = np.argsort(SP.pair_key(lo, hi), kind="stable")
        out[f"w{w}_lo"], out[f"w{w}_hi"], out[f"w{w}_obs"] = lo[o], hi[o], obs[o]
        out[f"w{w}_meta"] = np.array([seen, sp.events, ds.skipped, ds.rows])
        try:
            os.rmdir(sp.folder)
        except OSError:
            pass
    return out


def pass2(C, days, n_acc, n_sub, m0, m1, cand, keep_profiles=False):
    """From the data set's OWN rows: 30-s profiles of its W = 5 candidates (v4f), and its W = 10 candidates'
    events and (account, subreddit) counts (v4g). -> per-variant statistic arrays (and the profiles if asked)."""
    do5, do10 = "w5_lo" in cand, "w10_lo" in cand
    if do5:
        want5 = np.zeros(n_acc, bool)
        want5[cand["w5_lo"]] = True
        want5[cand["w5_hi"]] = True
        P30 = SP.Profiles(C.V4F_BLOCK_S, n_acc, n_sub, m0 // C.V4F_BLOCK_S, (m1 - m0) // C.V4F_BLOCK_S + 1, want5)
    if do10:
        K10 = SP.pair_key(cand["w10_lo"], cand["w10_hi"])
        want10 = np.zeros(n_acc, bool)
        want10[cand["w10_lo"]] = True
        want10[cand["w10_hi"]] = True
        AS = AcctSub(n_sub, want10)
        es = EventStream(C.V4G_W, C.V4_MAX_IN_WINDOW)
        parts = []
    for _, g, t, u, ids in days:
        if do5:
            P30.add(g, t, u)
        if do10:
            AS.add(g, u)
            parts.append(_filter_events(es.feed(g, t, u, ids), K10))
    st = {}
    if do5:
        P30.finish()
        lo, hi, obs = cand["w5_lo"], cand["w5_hi"], cand["w5_obs"]
        st["v4f"] = {"lo": lo, "hi": hi, "p": v4f_pvalues(C, lo, hi, obs, P30)}
        if keep_profiles:
            st["P30"] = P30
    if do10:
        AS.finish()
        agg = align_aggregate(_cat_events(parts), AS)
        del parts
        if not (np.array_equal(agg["key"], K10) and np.array_equal(agg["obs"], cand["w10_obs"])):
            raise AssertionError("W = 10 events do not reproduce the pass-1 candidate counts")
        assert (agg["m_lo"] <= agg["n_lo"]).all() and (agg["m_hi"] <= agg["n_hi"]).all()
        lo, hi = cand["w10_lo"], cand["w10_hi"]
        m, mn = v4g_parts(agg["m_lo"], agg["m_hi"], agg["n_lo"], agg["n_hi"])
        st["v4g"] = {"lo": lo, "hi": hi, "m": m, "mn": mn}
        st["v4h"] = {"lo": lo, "hi": hi, "alpha": v4h_alpha(lo, hi, cand["w10_obs"])}
        st["w10_agg"] = agg
    return st


def flags_by_grid(C, st):
    """-> {variant: {"flagged": [...], "groups": [...]}} over each variant's grid."""
    out = {}
    for vn, (_, grid, _, _) in variants(C).items():
        if vn not in st:
            continue
        fl, gr = [], []
        for cut in grid:
            nodes, comps = flagged(C, vn, st[vn], cut)
            fl.append(int(nodes.size))
            gr.append(comps[:TOP])
        out[vn] = {"flagged": fl, "largest_groups": gr}
    return out


# ---------------------------------------------------------------- planted runs (exact home-subreddit delta)
def plant_eval(C, home_days, prow, n_real, n_all, n_sub, m0, m1, real):
    """home_days: [(day, g, t, u, ids)] the real rows of this run's home subreddits, every day in order.
    prow: planted (g, t, u). real: the real data set's candidates (w5_*, w10_* sorted by key), its 30-s profiles
    'P30' and its W = 10 aggregates 'w10_agg'. Planted comments enter only the home subreddits, so outside them every
    count is the real one; inside them the real-only and the real+planted events are both recomputed. A real pair's
    obs, m and n become real - real-in-home + (real+planted)-in-home; its v4f chance is unchanged (real accounts'
    rows are unchanged); pairs with a planted account are new and live only in the home subreddits. v4h's strengths
    and degrees are recomputed on the whole post-planting candidate graph.
    -> {variant: {"st": statistic arrays over the post-planting candidate pairs}}"""
    g_p, t_p, u_p = (np.asarray(x, np.int64) for x in prow)
    i_p = PLANT_ID_BASE + np.arange(t_p.size, dtype=np.int64)
    pday = t_p // 86400
    K5 = SP.pair_key(real["w5_lo"], real["w5_hi"])
    K10 = SP.pair_key(real["w10_lo"], real["w10_hi"])
    cap = C.V4_MAX_IN_WINDOW
    d5r, d5p = SP.DayStream("v4", C.V4F_W, cap), SP.DayStream("v4", C.V4F_W, cap)
    e10r, e10p = EventStream(C.V4G_W, cap), EventStream(C.V4G_W, cap)
    PH = SP.Profiles(C.V4F_BLOCK_S, n_all, n_sub, m0 // C.V4F_BLOCK_S, (m1 - m0) // C.V4F_BLOCK_S + 1)
    AS = AcctSub(n_sub)
    k5r, c5r, k5p, c5p, evr, evp = [], [], [], [], [], []
    used = np.zeros(t_p.size, bool)

    def keep5(keys):
        k, c = SP.count_keys(keys)
        m = SP.split_key(k)[1] >= n_real
        if K5.size:
            m |= K5[np.minimum(np.searchsorted(K5, k), K5.size - 1)] == k
        return k[m], c[m]
    for day, g, t, u, ids in home_days:
        pm = pday == day
        used |= pm
        G = np.concatenate([g, g_p[pm]]); T = np.concatenate([t, t_p[pm]])
        U = np.concatenate([u, u_p[pm]]); I = np.concatenate([ids, i_p[pm]])
        k, c = keep5(d5r.feed(g, t, u)); k5r.append(k); c5r.append(c)
        k, c = keep5(d5p.feed(G, T, U)); k5p.append(k); c5p.append(c)
        evr.append(_filter_events(e10r.feed(g, t, u, ids), K10, n_real))
        evp.append(_filter_events(e10p.feed(G, T, U, I), K10, n_real))
        PH.add(G, T, U)
        AS.add(G, U)
    PH.finish()
    AS.finish()

    def look(keys, vals, q):
        if keys.size == 0:
            return np.zeros(q.size, np.int64)
        pos = np.minimum(np.searchsorted(keys, q), keys.size - 1)
        return np.where(keys[pos] == q, vals[pos], 0)
    out = {"planted_comments_without_day_file": int((~used).sum())}
    # v4f (W = 5)
    k5r, c5r = SP.merge_counts(k5r, c5r)
    k5p, c5p = SP.merge_counts(k5p, c5p)
    new = real["w5_obs"] - look(k5r, c5r, K5) + look(k5p, c5p, K5)
    mr = new >= C.V4_MIN_OBS
    pl = SP.split_key(k5p)[1] >= n_real
    lo_p, hi_p = SP.split_key(k5p[pl])
    ob_p = c5p[pl]
    mp = ob_p >= C.V4_MIN_OBS
    ps, pa = SP.window_probs(C.V4F_W, C.V4F_BLOCK_S)
    lo = np.concatenate([real["w5_lo"][mr], lo_p[mp]])
    hi = np.concatenate([real["w5_hi"][mr], hi_p[mp]])
    obs = np.concatenate([new[mr], ob_p[mp]])
    lam = np.concatenate([SP.lam_hour(real["P30"], real["w5_lo"][mr], real["w5_hi"][mr], ps, pa),
                          SP.lam_hour(PH, lo_p[mp], hi_p[mp], ps, pa)])
    out["v4f"] = {"lo": lo, "hi": hi, "obs": obs, "p": SP.poisson_sf_vec(obs, lam, C.V4F_CUT_GRID)}
    # v4g, v4h (W = 10)
    ar = align_aggregate(_cat_events(evr), AS)
    ap = align_aggregate(_cat_events(evp), AS)
    ra = real["w10_agg"]
    vals = {}
    for f in ("obs", "m_lo", "m_hi", "n_lo", "n_hi"):
        vals[f] = ra[f] - look(ar["key"], ar[f], K10) + look(ap["key"], ap[f], K10)
    mr = vals["obs"] >= C.V4_MIN_OBS
    pl = (SP.split_key(ap["key"])[1] >= n_real) & (ap["obs"] >= C.V4_MIN_OBS)
    lo_p, hi_p = SP.split_key(ap["key"][pl])
    lo = np.concatenate([real["w10_lo"][mr], lo_p])
    hi = np.concatenate([real["w10_hi"][mr], hi_p])
    cat = {f: np.concatenate([vals[f][mr], ap[f][pl]]) for f in vals}
    assert (cat["m_lo"] <= cat["n_lo"]).all() and (cat["m_hi"] <= cat["n_hi"]).all()
    m, mn = v4g_parts(cat["m_lo"], cat["m_hi"], cat["n_lo"], cat["n_hi"])
    out["v4g"] = {"lo": lo, "hi": hi, "m": m, "mn": mn, "obs": cat["obs"]}
    out["v4h"] = {"lo": lo, "hi": hi, "alpha": v4h_alpha(lo, hi, cat["obs"]), "obs": cat["obs"]}
    return out


def plant_summary(C, ev, n_real, n_planted):
    res = {}
    for vn, (_, grid, _, _) in variants(C).items():
        pf, rf = [], []
        for cut in grid:
            nodes, _ = flagged(C, vn, ev[vn], cut)
            pf.append(int((nodes >= n_real).sum()))
            rf.append(int((nodes < n_real).sum()))
        res[vn] = {"planted_flagged": pf, "real_flagged": rf}
    return res


# ---------------------------------------------------------------- criterion 3: where the flagged accounts post
def read_th(path, C, m0, m1):
    """-> (a, s, th) of comments (as read_acts), from .npz.zst or plain .npz."""
    if path.endswith(".npz.zst"):
        waves = os.path.join(os.path.dirname(SMALL_TESTS), "kwstudy", "waves")
        if waves not in sys.path:
            sys.path.insert(0, waves)
        import wvcommon  # noqa: E402
        d = wvcommon.read_cols(path)
    else:
        with np.load(path, allow_pickle=False) as z:
            d = {k: z[k] for k in z.files}
    t = d["t"].astype(np.int64)
    keep = (d["a"] != C.SKIP_AUTHOR_HASH) & (t >= m0) & (t < m1)
    if "fl" in d:
        keep &= (d["fl"] & C.ACTS_POST_BIT) == 0
    return d["a"][keep], d["s"][keep].astype(np.uint64), d["th"][keep].astype(np.uint64)


def share_counts(C, files, cen, m0, m1, groups, st):
    """groups: {label: account index array} -> {label: {accounts, comments, in_top_subreddit, in_mega_threads}}
    (integer counts; the shares are computed by the caller). As sw_v4diag: comment-weighted over the accounts."""
    n_acc = cen["hashes"].size
    want = np.zeros(n_acc, bool)
    for v in groups.values():
        want[v] = True
    tk, tc = [], []
    for i, f in enumerate(files):
        _, _, th = read_th(f, C, m0, m1)
        k, c = SP.count_keys(th)
        tk.append(k); tc.append(c)
        st("crit3 threads", i + 1, len(files))
    thk, thn = SP.merge_counts(tk, tc)
    del tk, tc
    n = np.zeros(n_acc, np.int64)
    big = np.zeros(n_acc, np.int64)
    AS = AcctSub(cen["subs"].size, want)
    for i, f in enumerate(files):
        a, s, th = read_th(f, C, m0, m1)
        u = np.searchsorted(cen["hashes"], a).astype(np.int64)
        g = np.searchsorted(cen["subs"], s).astype(np.int64)
        m = want[u]
        u, g, th = u[m], g[m], th[m]
        n += np.bincount(u, minlength=n_acc)
        size = thn[np.searchsorted(thk, th)]
        big += np.bincount(u[size >= C.V4R_MEGA_THREAD], minlength=n_acc)
        AS.add(g, u)
        st("crit3 accounts", i + 1, len(files))
    AS.finish()
    top = np.zeros(n_acc, np.int64)
    np.maximum.at(top, AS.key >> AS.gb, AS.cnt)
    out = {}
    for label, idx in groups.items():
        idx = np.asarray(idx, np.int64)
        out[label] = {"accounts": int(idx.size), "comments": int(n[idx].sum()),
                      "comments_in_own_top_subreddit": int(top[idx].sum()),
                      "comments_in_threads_ge_1000": int(big[idx].sum())}
    return out


def _share(d, k):
    return round(d[k] / d["comments"], 4) if d.get("comments") else None


def crit3_check(C, flag, base):
    """Each share of the flagged accounts <= V4R_PASS_SHARE_RATIO x the baseline's (exact, in integers)."""
    if flag["accounts"] == 0:
        return True, "no real flags (holds trivially)"
    r = Fraction(C.V4R_PASS_SHARE_RATIO).limit_denominator(1000)
    ok = True
    for k in ("comments_in_threads_ge_1000", "comments_in_own_top_subreddit"):
        lhs = Fraction(flag[k], flag["comments"])
        rhs = r * Fraction(base[k], base["comments"])
        ok &= lhs <= rhs
    return bool(ok), None


# ---------------------------------------------------------------- memory
def peak_memory_gb():
    try:
        import ctypes
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        k32 = ctypes.WinDLL("kernel32")
        psapi = ctypes.WinDLL("psapi")
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
        pmc = PMC()
        pmc.cb = ctypes.sizeof(PMC)
        psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb)
        return {"peak_working_set_gb": round(pmc.PeakWorkingSetSize / 2**30, 2),
                "peak_commit_gb": round(pmc.PeakPagefileUsage / 2**30, 2)}
    except Exception:  # pragma: no cover (not Windows)
        try:
            import resource
            return {"peak_rss_gb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 2)}
        except Exception:
            return {}


# ---------------------------------------------------------------- cache helpers
def _savez(path, d):
    tmp = path + ".tmp.npz"
    np.savez(tmp, **d)
    os.replace(tmp, path)


def _load(path):
    with np.load(path, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def _save_stats(path, st):
    d = {}
    for vn in ("v4f", "v4g", "v4h"):
        for k, v in st.get(vn, {}).items():
            d[f"{vn}__{k}"] = v
    for k, v in st.get("w10_agg", {}).items():
        d[f"agg__{k}"] = v
    if "P30" in st:
        d["P30__key"], d["P30__cnt"] = st["P30"].key, st["P30"].cnt
        d["P30__meta"] = np.array([st["P30"].block_s, st["P30"].base, st["P30"].bb, st["P30"].gb])
    _savez(path, d)


def _load_stats(path):
    z = _load(path)
    st = {}
    for k, v in z.items():
        a, b = k.split("__")
        if a == "agg":
            st.setdefault("w10_agg", {})[b] = v
        elif a == "P30":
            continue
        else:
            st.setdefault(a, {})[b] = v
    if "P30__key" in z:
        P = SP.Profiles.__new__(SP.Profiles)
        P.block_s, P.base, P.bb, P.gb = (int(x) for x in z["P30__meta"])
        P.key, P.cnt, P.want = z["P30__key"], z["P30__cnt"], None
        st["P30"] = P
    return st


# ---------------------------------------------------------------- main
def main(argv):
    if len(argv) != 4:
        sys.exit("usage: python -I sw_v4redesign.py ACTS_DIR WORK_DIR OUT_JSON MONTH")
    acts, work, out, month = argv
    C = load_constants()
    dev_only = check_month(C, month)
    if not dev_only:
        raise Refused(f"{month} is not a development-only month: the section 17 redesigns run on development data only")
    m0, m1 = month_bounds(month)
    os.makedirs(work, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    st = Status(work)
    st.path = os.path.join(os.path.dirname(os.path.abspath(out)), "STATUS.txt")
    st(f"STARTED pid {os.getpid()} month {month} (sw_v4redesign, design section 17)")
    files = day_files(acts, m0, m1)
    if not files:
        raise Refused(f"no acts day files for {month} in {acts}")
    T0 = time.time()
    timing = {}
    cen = census(C, files, m0, m1, work, st)
    n_acc, n_sub = cen["hashes"].size, cen["subs"].size
    V = variants(C)
    datasets = ["real"] + list(dict.fromkeys(V["v4f"][3] + V["v4g"][3]))
    res = {"version": "edison-sitewide section 17 redesigns", "status": "DEVELOPMENT ONLY (no predictions file)",
           "unit": C.UNIT, "scope": C.SCOPE, "month": month, "development_only_because": dev_only,
           "days": len(files), "comments": int(cen["rows"]), "accounts": int(n_acc), "subreddits": int(n_sub)}
    flags = {}
    pairs = {}
    real = None
    for v in datasets:
        name = dname(v)
        do5 = v == "real" or v in V["v4f"][3]
        do10 = v == "real" or v in V["v4g"][3]
        t0 = time.time()
        cp = os.path.join(work, f"cand_{name}.npz")
        if os.path.exists(cp):
            cand = _load(cp)
        else:
            cand = pass1(C, _progress(day_iter(C, files, cen, m0, m1, v), st, f"pass1 {name}", len(files)),
                         n_acc, os.path.join(work, f"spill_{name}"), do5, do10)
            _savez(cp, cand)
        sp = os.path.join(work, f"stats_{name}.npz")
        if os.path.exists(sp):
            stt = _load_stats(sp)
        else:
            stt = pass2(C, _progress(day_iter(C, files, cen, m0, m1, v), st, f"pass2 {name}", len(files)),
                        n_acc, n_sub, m0, m1, cand, keep_profiles=(v == "real"))
            _save_stats(sp, stt)
        flags[name] = flags_by_grid(C, stt)
        pairs[name] = {f"w{w}": {"pairs_seen": int(cand[f"w{w}_meta"][0]), "pair_events": int(cand[f"w{w}_meta"][1]),
                                 "comments_skipped_busy_window": int(cand[f"w{w}_meta"][2]),
                                 "candidate_pairs": int(cand[f"w{w}_lo"].size)}
                       for w in (5, 10) if f"w{w}_lo" in cand}
        if v == "real":
            real = dict(cand)
            real.update(stt)
        timing[f"{name}_s"] = round(time.time() - t0, 1)
        st(f"data set {name} done; peak memory {peak_memory_gb()}")
    res["pairs"] = pairs
    # cut rule per variant
    chosen = {}
    for vn, (w, grid, larger, nulls) in V.items():
        nf = {dname(n): flags[dname(n)][vn]["flagged"] for n in nulls}
        chosen[vn] = choose_cut(grid, larger, nf)
        res[vn] = {"window_s": w, "grid": list(grid), "cut_rule": C.V4R_CUT_RULE, "nulls": list(nf),
                   "chosen_cut": chosen[vn], "one_step_looser": one_looser(grid, larger, chosen[vn]),
                   "flags_by_grid": {name: flags[name][vn] for name in ["real"] + list(nf)}}
    # planted runs
    t0 = time.time()
    runs, elig = plant_runs_spec(C, cen)
    runs = [r for r in runs if r["test"] == "v4"]
    allsubs = np.unique(np.concatenate([r["home"] for r in runs]))
    times = collect_times(C, files, cen, m0, m1, allsubs, st)
    inU = np.zeros(n_sub, bool)
    inU[allsubs] = True
    cache = []
    for day, g, t, u, ids in _progress(day_iter(C, files, cen, m0, m1, "real"), st, "plant home rows", len(files)):
        m = inU[g]
        cache.append((day, g[m], t[m], u[m], ids[m]))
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
        hd = [(d, g[H[g]], t[H[g]], u[H[g]], i[H[g]]) for d, g, t, u, i in cache]
        ev = plant_eval(C, hd, (g_p, t_p, u_p), n_acc, r["n_all"], n_sub, m0, m1, real)
        pr = {"scenario": r["scenario"][0], "seed": r["seed"], "planted_accounts": int(r["n_all"] - n_acc),
              "planted_comments": int(t_p.size), "home_subreddits": int(len(r["home"])),
              "planted_comments_without_day_file": ev["planted_comments_without_day_file"],
              **plant_summary(C, ev, n_acc, r["n_all"] - n_acc)}
        with open(pp + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(pr, fh)
        os.replace(pp + ".tmp", pp)
        planted.append(pr)
        st(f"plant runs", ri + 1, len(runs))
    del cache
    timing["plants_s"] = round(time.time() - t0, 1)
    st(f"plants done; peak memory {peak_memory_gb()}")
    for vn, (_, grid, larger, _) in V.items():
        res[vn]["planted"] = [{k: p[k] for k in ("scenario", "seed", "planted_accounts", "planted_comments",
                                                  "home_subreddits", "planted_comments_without_day_file")}
                              | {"planted_flagged_by_grid": p[vn]["planted_flagged"],
                                 "real_flagged_by_grid": p[vn]["real_flagged"]} for p in planted]
    # criterion 3 groups (real data only)
    t0 = time.time()
    groups = {"base_w5": np.unique(np.concatenate([real["w5_lo"], real["w5_hi"]])),
              "base_w10": np.unique(np.concatenate([real["w10_lo"], real["w10_hi"]]))}
    for vn, (_, grid, larger, _) in V.items():
        cuts = [chosen[vn], one_looser(grid, larger, chosen[vn])] if chosen[vn] is not None \
            else [loose_order(grid, larger)[0]]
        for cut in cuts:
            if cut is not None:
                groups[f"{vn}@{cut!r}"] = flagged(C, vn, real[vn], cut)[0]
    c3p = os.path.join(work, "crit3_counts.json")
    if os.path.exists(c3p):
        with open(c3p, encoding="utf-8") as fh:
            counts = json.load(fh)
    else:
        counts = share_counts(C, files, cen, m0, m1, groups, st)
        with open(c3p, "w", encoding="utf-8") as fh:
            json.dump(counts, fh)
    timing["crit3_s"] = round(time.time() - t0, 1)
    for k, d in counts.items():
        d["share_in_own_top_subreddit"] = _share(d, "comments_in_own_top_subreddit")
        d["share_in_threads_ge_1000"] = _share(d, "comments_in_threads_ge_1000")
    res["criterion3_counts"] = counts
    # verdict
    verdict = {}
    for vn, (_, grid, larger, _) in V.items():
        cut = chosen[vn]
        vd = {"c1_cut_found": cut is not None, "chosen_cut": cut}
        if cut is None:
            vd.update({"c2_recall": "not evaluated (no cut)", "c2_pass": False,
                       "c3": "not evaluated (no cut)", "c3_pass": False})
        else:
            gi = grid.index(cut)
            rec, ok2 = {}, True
            for scen, line in C.V4R_PASS_RECALL:
                rs = [p for p in planted if p["scenario"] == scen]
                mean = sum(Fraction(p[vn]["planted_flagged"][gi], p["planted_accounts"]) for p in rs) / len(rs)
                rec[scen] = {"per_seed_flagged": [p[vn]["planted_flagged"][gi] for p in rs],
                             "planted_accounts": [p["planted_accounts"] for p in rs],
                             "mean_recall": round(float(mean), 4), "line": line,
                             "pass": mean >= Fraction(line).limit_denominator(1000)}
                ok2 &= rec[scen]["pass"]
            base = counts["base_w5" if vn == "v4f" else "base_w10"]
            fl = counts[f"{vn}@{cut!r}"]
            ok3, note = crit3_check(C, fl, base)
            vd.update({"c2_recall": rec, "c2_pass": bool(ok2),
                       "c3": {"real_flagged": fl["accounts"], "note": note,
                              "flagged_share_threads_ge_1000": fl["share_in_threads_ge_1000"],
                              "baseline_share_threads_ge_1000": base["share_in_threads_ge_1000"],
                              "flagged_share_own_top_subreddit": fl["share_in_own_top_subreddit"],
                              "baseline_share_own_top_subreddit": base["share_in_own_top_subreddit"],
                              "ratio_line": C.V4R_PASS_SHARE_RATIO},
                       "c3_pass": ok3})
        vd["pass"] = bool(vd["c1_cut_found"] and vd["c2_pass"] and vd["c3_pass"])
        verdict[vn] = vd
    passing = [vn for vn in V if verdict[vn]["pass"]]
    carried = None
    if passing:
        best = max(verdict[vn]["c2_recall"]["medium_jitter5"]["mean_recall"] for vn in passing)
        carried = next(vn for vn in ("v4f", "v4g", "v4h") if vn in passing
                       and verdict[vn]["c2_recall"]["medium_jitter5"]["mean_recall"] == best)
    verdict["passing"] = passing
    verdict["carried"] = carried
    res["verdict"] = verdict
    timing["total_s"] = round(time.time() - T0, 1)
    res["timing"] = timing
    res["memory"] = peak_memory_gb()
    save_json(out, res, C)
    st(f"DONE; peak memory {res['memory']}")
    return res


def _progress(it, st, stage, total):
    for i, x in enumerate(it):
        yield x
        st(stage, i + 1, total)


if __name__ == "__main__":
    main(sys.argv[1:])
