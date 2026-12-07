"""Edison sitewide driver: ST-13 v3 + v4c and ST-01 SEC + MIN2 over one month of Fault Line acts tables.
Dec 6 2026. DEVELOPMENT ONLY: every output is description / development until a predictions file freezes this code
and sw_constants.py. Design and open decisions: docs/drafts/edison-sitewide-design.md.

  python -I sw_run.py ACTS_DIR WORK_DIR OUT_JSON MONTH

ACTS_DIR holds acts/YYYY-MM-DD.npz.zst day files (the pod pass, kwwaves.py; or .npz in the synthetic tests).
Unit: comments (rows with the post flag and rows with a == 0 are dropped). Refuses before opening any data when
the constants hash does not match the lock or MONTH touches a sealed or locked window.

Stages (each writes its result to WORK_DIR atomically; a rerun skips finished stages = half-run protection):
  census     accounts (sorted author hashes), subreddits, comments per account and per subreddit
  pairs_*    one pass per data set (real; v4c's six shuffled copies, the first also v3's): day by day pair keys
             into bucket files, reduced to the pairs that reach the minimum count
  profiles   (account, subreddit, hour) and (account, subreddit, minute) counts of every candidate account
  plants     per planted run: only the home subreddits are recomputed (exact: see plant_run)
  rhythm     ST-01 per account, from author-bucketed (account, time) spill files
Progress: WORK_DIR/STATUS.txt (stage, done/total, ETA). OUT_JSON: aggregate numbers only, no account or subreddit
key. WORK_DIR holds author hashes and pair tables keyed by account index: private, never published.
"""
import json
import os
import random
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from swcommon import load_constants, check_month, month_bounds, read_acts, save_json, Refused  # noqa: E402
import sw_pairs as SP  # noqa: E402
import sw_rhythm as SR  # noqa: E402
from st01_rhythm import plant as st01_plant  # noqa: E402
from st01_min_session import plant_every15  # noqa: E402

RHYTHM_BUCKETS = 64          # engineering
RB = np.dtype([("a", "<u4"), ("t", "<u4")])
TOP = 10


class Status:
    def __init__(self, work):
        self.path = os.path.join(work, "STATUS.txt")
        self.t0 = time.time()
        self.stage_t0 = {}

    def __call__(self, stage, done=None, total=None):
        now = time.time()
        line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {stage}"
        if total:
            s0 = self.stage_t0.setdefault(stage, now)
            if done == 1:
                self.stage_t0[stage] = s0 = now - 1e-9   # the first step's own time is not known; ETA from step 2
            line += f" {done}/{total}"
            if done and done > 1:
                line += f" ETA {(now - s0) / (done - 1) * (total - done):.0f}s"
        line += f" elapsed {now - self.t0:.0f}s"
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
        if not total or done == total:
            print(line, flush=True)


def day_files(acts_dir, m0, m1):
    """-> sorted paths of the UTC day files inside [m0, m1) (ACTS_DIR/acts/ or ACTS_DIR itself)."""
    import calendar
    d = os.path.join(acts_dir, "acts") if os.path.isdir(os.path.join(acts_dir, "acts")) else acts_dir
    out = []
    for f in sorted(os.listdir(d)):
        if not (f.endswith(".npz.zst") or f.endswith(".npz")):
            continue
        try:
            t = calendar.timegm(time.strptime(f.split(".")[0], "%Y-%m-%d"))
        except ValueError:
            continue
        if m0 <= t < m1:
            out.append(os.path.join(d, f))
    return out


def file_day(path):
    import calendar
    return calendar.timegm(time.strptime(os.path.basename(path).split(".")[0], "%Y-%m-%d")) // 86400


def _savez(path, **arrs):
    tmp = path + ".tmp.npz"
    np.savez(tmp, **arrs)
    os.replace(tmp, path)


def _load(path):
    with np.load(path, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


# ---------------------------------------------------------------- census
def census(C, files, m0, m1, work, st):
    p = os.path.join(work, "census.npz")
    if os.path.exists(p):
        return _load(p)
    ak, ac, sk, sc = [], [], [], []
    rows = 0
    for i, f in enumerate(files):
        t, a, s = read_acts(f, C, m0, m1)
        rows += t.size
        k, c = SP.count_keys(a)
        ak.append(k); ac.append(c)
        k, c = SP.count_keys(s)
        sk.append(k); sc.append(c)
        st("census", i + 1, len(files))
    a, an = SP.merge_counts(ak, ac)
    s, sn = SP.merge_counts(sk, sc)
    if a.size >= 1 << 32:
        raise Refused("more than 2**32 accounts: pair keys would not fit")
    d = {"hashes": a, "acct_n": an, "subs": s, "sub_n": sn, "rows": np.array(rows)}
    _savez(p, **d)
    return d


def dense(day, cen):
    t, a, s = day
    return np.searchsorted(cen["subs"], s).astype(np.int64), t, np.searchsorted(cen["hashes"], a).astype(np.int64)


def null_rows(g, t, u, cen, kind, seed):
    """Shuffled copy: every comment's second re-drawn within its minute or hour, from a hash (order-free)."""
    G, T, U, _ = SP.sort_rows(g, t, u)
    r = SR.dup_rank(G, T, U)
    h = SR.mix64(cen["hashes"][U], cen["subs"][G])
    return G, SR.redraw(T, 60 if kind == "minute" else 3600, h, r, seed), U


def variant_name(v):
    return "real" if v == "real" else f"null_{v[0]}_{v[1]}"


# ---------------------------------------------------------------- pair passes
def pair_pass(C, files, cen, m0, m1, work, v, st):
    name = variant_name(v)
    out = os.path.join(work, f"cand_{name}.npz")
    if os.path.exists(out):
        return _load(out)
    n_acc = cen["hashes"].size
    do3 = v == "real" or tuple(v) in tuple(tuple(x) for x in C.V3_NULLS)
    s4 = SP.PairSpill(os.path.join(work, f"spill4_{name}"), n_acc)
    d4 = SP.DayStream("v4", C.V4_W, C.V4_MAX_IN_WINDOW)
    if do3:
        s3 = SP.PairSpill(os.path.join(work, f"spill3_{name}"), n_acc)
        d3 = SP.DayStream("v3", 0, C.V3_MAX_ACCOUNTS_PER_SECOND)
    for i, f in enumerate(files):
        g, t, u = dense(read_acts(f, C, m0, m1), cen)
        if v != "real":
            g, t, u = null_rows(g, t, u, cen, v[0], v[1])
        s4.add(d4.feed(g, t, u))
        if do3:
            s3.add(d3.feed(g, t, u))
        st(f"pairs {name}", i + 1, len(files))
    lo, hi, obs, seen = s4.reduce(C.V4_MIN_OBS)
    res = {"v4_lo": lo, "v4_hi": hi, "v4_obs": obs,
           "v4_meta": np.array([seen, s4.events, s4.written, d4.skipped, d4.rows])}
    if do3:
        lo, hi, obs, seen3 = s3.reduce(C.V3_PREFILTER_MIN_OBS)
        res.update({"v3_lo": lo, "v3_hi": hi, "v3_obs": obs,
                    "v3_meta": np.array([seen3, s3.events, s3.written, d3.skipped, d3.rows])})
    _savez(out, **res)
    return res


def build_profiles(C, files, cen, m0, m1, cands, st):
    n_acc, n_sub = cen["hashes"].size, cen["subs"].size
    want4 = np.zeros(n_acc, bool)
    want3 = np.zeros(n_acc, bool)
    for c in cands.values():
        want4[c["v4_lo"]] = True
        want4[c["v4_hi"]] = True
        if "v3_lo" in c:
            want3[c["v3_lo"]] = True
            want3[c["v3_hi"]] = True
    P4 = SP.Profiles(C.V4_BLOCK_S, n_acc, n_sub, m0 // C.V4_BLOCK_S, (m1 - m0) // C.V4_BLOCK_S + 1, want4)
    # minute profiles serve v3 and v4e (design section 15): v4 candidates are added; v3's lookups touch only its
    # own pairs' accounts, so v3's lambdas are unchanged
    P3 = SP.Profiles(C.V3_CHANCE_BLOCK_S, n_acc, n_sub, m0 // 60, (m1 - m0) // 60 + 1, want3 | want4)
    for i, f in enumerate(files):
        g, t, u = dense(read_acts(f, C, m0, m1), cen)
        P4.add(g, t, u)
        P3.add(g, t, u)
        st("profiles", i + 1, len(files))
    # The shuffled copies keep every comment in its minute (v3, v4c minute) or hour (v4c hour), so these real
    # profiles are also the shuffled copies' profiles: one profile pass serves every data set.
    return P4.finish(), P3.finish()


def v3_score(C, lo, hi, obs, P3):
    lam = SP.lam_minute(P3, lo, hi)
    p = SP.poisson_sf_vec(obs, lam, (C.V3_EDGE_P,))
    e = p < C.V3_EDGE_P
    nodes, alive = SP.kcore(lo[e], hi[e], C.CORE_K)
    return nodes, SP.component_sizes(lo[e][alive], hi[e][alive]), lam


# ---------------------------------------------------------------- planted operations
def plant_rows(C, rng, scen, home, elig_subs, times, n_days, first_idx, m0, m1):
    name, n_ops, size, events, mode, jitter = scen
    ev = int(round(events * n_days / C.DAYS_PER_EVENT_UNIT))
    G, T, U = [], [], []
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
            for m, sg in zip(members, subs):
                dt = int(rng.integers(-jitter, jitter + 1)) if mode == "jitter" else 0
                G.append(int(sg)); T.append(t + dt); U.append(base + int(m))
            made += 1
        per = len(T) // max(1, size * (o + 1))
        for i in range(size):
            for _ in range(per):
                hsub = home[int(rng.integers(len(home)))]
                G.append(int(hsub)); T.append(int(times[hsub][int(rng.integers(times[hsub].size))])); U.append(base + i)
    G, T, U = (np.array(x, np.int64) for x in (G, T, U))
    m = (T >= m0) & (T < m1)
    return G[m], T[m], U[m], first_idx + n_ops * size


def plant_runs_spec(C, cen):
    """Every planted run: (test, scenario, seed, home subreddit indices), drawn from the census only."""
    elig = np.flatnonzero(cen["sub_n"] >= C.PLANT_MIN_SUB_COMMENTS)
    if elig.size < C.PLANT_HOME_SUBS:
        elig = np.argsort(cen["sub_n"])[::-1][:max(C.PLANT_HOME_SUBS, 1)]
    w = cen["sub_n"][elig] / cen["sub_n"][elig].sum()
    runs = []
    for test, scens in (("v3", C.V3_SCENARIOS), ("v4", C.V4_SCENARIOS), ("v3", C.CROSS_SUB_SCENARIOS),
                        ("v4", C.CROSS_SUB_SCENARIOS)):
        for si, sc in enumerate(scens):
            for seed in C.PLANT_SEEDS:
                rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence(
                    [C.PLANT_SEED_BASE + seed, si, test == "v4", sc[4] == "cross"])))
                k = min(C.PLANT_HOME_SUBS, elig.size)
                home = np.sort(rng.choice(elig, k, replace=False, p=w))
                runs.append({"test": test, "scenario": sc, "seed": seed, "home": home, "rng": rng})
    return runs, elig


def collect_times(C, files, cen, m0, m1, subs, st):
    want = np.zeros(cen["subs"].size, bool)
    want[subs] = True
    parts = {int(s): [] for s in subs}
    for i, f in enumerate(files):
        g, t, u = dense(read_acts(f, C, m0, m1), cen)
        m = want[g]
        gm, tm = g[m], t[m]
        o = np.argsort(gm, kind="stable")
        gm, tm = gm[o], tm[o]
        for s in np.unique(gm):
            a, b = np.searchsorted(gm, [s, s + 1])
            parts[int(s)].append(tm[a:b])
        st("plant times", i + 1, len(files))
    return {s: (np.concatenate(v) if v else np.array([m0], np.int64)) for s, v in parts.items()}


def plant_run(C, files, cen, m0, m1, run, real, P4, P3, chosen, st):
    """Exact delta: planted comments only enter their own subreddits, so every pair count outside them is the real
    one. Within them, the real-only and the real+planted counts are both recomputed day by day; a real pair's new
    count is real total - real in these subreddits + real+planted in these subreddits (plants can only remove
    real pairs, through the busy caps, never add them). Pairs with a planted account are new; their chance needs
    only cells in these subreddits (a planted account has no other cells)."""
    test = run["test"]
    g_p, t_p, u_p = run["rows"]
    n_real = cen["hashes"].size
    H = np.unique(g_p)
    inH = np.zeros(cen["subs"].size, bool)
    inH[H] = True
    kind, cap, w = (("v3", C.V3_MAX_ACCOUNTS_PER_SECOND, 0) if test == "v3" else ("v4", C.V4_MAX_IN_WINDOW, C.V4_W))
    sr, sp = SP.DayStream(kind, w, cap), SP.DayStream(kind, w, cap)
    lo_r, hi_r, obs_r = real[f"{test}_lo"], real[f"{test}_hi"], real[f"{test}_obs"]
    K = SP.pair_key(lo_r, hi_r)
    o = np.argsort(K, kind="stable")
    K, lo_r, hi_r, obs_r = K[o], lo_r[o], hi_r[o], obs_r[o]
    blk_h = (m0 // C.V4_BLOCK_S, (m1 - m0) // C.V4_BLOCK_S + 1)
    blk_m = (m0 // 60, (m1 - m0) // 60 + 1)
    n_all = run["n_all"]
    PH = (SP.Profiles(C.V4_BLOCK_S, n_all, cen["subs"].size, *blk_h) if test == "v4"
          else SP.Profiles(60, n_all, cen["subs"].size, *blk_m))
    PHm = SP.Profiles(C.V4E_BLOCK_S, n_all, cen["subs"].size, *blk_m) if test == "v4" else None
    pday = t_p // 86400
    kr, cr, kp, cp = [], [], [], []

    def keep(keys):
        """only pair counts that can matter: real candidate pairs and pairs with a planted account"""
        k, c = SP.count_keys(keys)
        m = SP.split_key(k)[1] >= n_real
        if K.size:
            m |= K[np.minimum(np.searchsorted(K, k), K.size - 1)] == k
        return k[m], c[m]
    used = np.zeros(t_p.size, bool)
    for i, f in enumerate(files):
        g, t, u = dense(read_acts(f, C, m0, m1), cen)
        m = inH[g]
        g, t, u = g[m], t[m], u[m]
        pm = pday == file_day(f)
        used |= pm
        G = np.concatenate([g, g_p[pm]]); T = np.concatenate([t, t_p[pm]]); U = np.concatenate([u, u_p[pm]])
        k, c = keep(sr.feed(g, t, u)); kr.append(k); cr.append(c)
        k, c = keep(sp.feed(G, T, U)); kp.append(k); cp.append(c)
        PH.add(G, T, U)
        if PHm is not None:
            PHm.add(G, T, U)
        st(f"plant {test} {run['scenario'][0]} seed {run['seed']}", i + 1, len(files))
    kr, cr = SP.merge_counts(kr, cr)
    kp, cp = SP.merge_counts(kp, cp)
    PH.finish()
    if PHm is not None:
        PHm.finish()

    def look(keys, cnts, q):
        if keys.size == 0:
            return np.zeros(q.size, np.int64)
        pos = np.minimum(np.searchsorted(keys, q), keys.size - 1)
        return np.where(keys[pos] == q, cnts[pos], 0)
    new_obs = obs_r - look(kr, cr, K) + look(kp, cp, K)
    pl = (kp & np.uint64(0xFFFFFFFF)).astype(np.int64) >= n_real
    lo_p, hi_p = SP.split_key(kp[pl])
    obs_p = cp[pl]
    min_obs = C.V3_PREFILTER_MIN_OBS if test == "v3" else C.V4_MIN_OBS
    mp = obs_p >= min_obs
    lo_p, hi_p, obs_p = lo_p[mp], hi_p[mp], obs_p[mp]
    mr = new_obs >= min_obs
    planted = np.arange(n_real, n_all)
    if test == "v3":
        lam_r = SP.lam_minute(P3, lo_r[mr], hi_r[mr])
        lam_p = SP.lam_minute(PH, lo_p, hi_p)
        lo = np.concatenate([lo_r[mr], lo_p]); hi = np.concatenate([hi_r[mr], hi_p])
        obs = np.concatenate([new_obs[mr], obs_p]); lam = np.concatenate([lam_r, lam_p])
        p = SP.poisson_sf_vec(obs, lam, (C.V3_EDGE_P,))
        cuts = {"edge_p": C.V3_EDGE_P}
    else:
        lo = np.concatenate([lo_r[mr], lo_p]); hi = np.concatenate([hi_r[mr], hi_p])
        obs = np.concatenate([new_obs[mr], obs_p])
        pv = {}
        for t4, real_prof, plant_prof, block in (("v4c", P4, PH, C.V4_BLOCK_S), ("v4e", P3, PHm, C.V4E_BLOCK_S)):
            ps, pa = SP.window_probs(C.V4_W, block)
            lam = np.concatenate([SP.lam_hour(real_prof, lo_r[mr], hi_r[mr], ps, pa),
                                  SP.lam_hour(plant_prof, lo_p, hi_p, ps, pa)])
            pv[t4] = SP.poisson_sf_vec(obs, lam, C.V4_CUT_GRID)
        p = pv["v4c"]
        cuts = {f"{c:.0e}": c for c in C.V4_CUT_GRID}
    res = {"test": test, "scenario": run["scenario"][0], "seed": run["seed"], "planted_accounts": int(planted.size),
           "planted_comments": int(t_p.size), "planted_comments_without_day_file": int((~used).sum()),
           "home_subreddits": int(len(run["home"]))}
    for name, cut in cuts.items():
        nodes, comps = SP.v4_core(lo, hi, p, cut, C.CORE_K)
        res[name] = {"recall": round(float(np.isin(planted, nodes).mean()), 3) if planted.size else None,
                     "real_flagged": int((nodes < n_real).sum()), "largest_groups": comps[:5]}
    if test == "v4":
        res["at_chosen"] = res[f"{chosen['v4c']:.0e}"] if chosen["v4c"] is not None else None
        e = {}
        for name, cut in cuts.items():
            nodes, comps = SP.v4_core(lo, hi, pv["v4e"], cut, C.CORE_K)
            e[name] = {"recall": round(float(np.isin(planted, nodes).mean()), 3) if planted.size else None,
                       "real_flagged": int((nodes < n_real).sum()), "largest_groups": comps[:5]}
        res["v4e"] = e
        res["v4e_at_chosen"] = e[f"{chosen['v4e']:.0e}"] if chosen["v4e"] is not None else None
    return res


# ---------------------------------------------------------------- ST-01
def rhythm(C, files, cen, m0, m1, work, st):
    out = os.path.join(work, "rhythm.json")
    if os.path.exists(out):
        with open(out, encoding="utf-8") as fh:
            return json.load(fh)
    elig = cen["acct_n"] >= C.MIN_POSTS
    eidx = np.flatnonzero(elig)
    m = eidx.size
    loc = np.full(cen["hashes"].size, -1, np.int64)
    loc[eidx] = np.arange(m)
    bdir = os.path.join(work, "rhythm_buckets")
    os.makedirs(bdir, exist_ok=True)
    for f in os.listdir(bdir):
        os.remove(os.path.join(bdir, f))
    nb = RHYTHM_BUCKETS
    for i, f in enumerate(files):
        _, t, u = dense(read_acts(f, C, m0, m1), cen)
        lu = loc[u]
        k = lu >= 0
        lu, t = lu[k], t[k]
        b = lu * nb // max(m, 1)
        o = np.argsort(b, kind="stable")
        lu, t, b = lu[o], t[o], b[o]
        for x in np.unique(b):
            a, z = np.searchsorted(b, [x, x + 1])
            rec = np.empty(z - a, RB)
            rec["a"], rec["t"] = lu[a:z], t[a:z]
            with open(os.path.join(bdir, f"r{x:03d}.bin"), "ab") as fh:
                fh.write(rec.tobytes())
        st("rhythm spill", i + 1, len(files))
    tot = {"real": {}, "real_seconds_redrawn": {}, "null_minutes_redrawn": {}, "null_sessions_shifted": {}}
    sd = C.RHYTHM_NULL_SEEDS
    for x in range(nb):
        p = os.path.join(bdir, f"r{x:03d}.bin")
        if not os.path.exists(p):
            continue
        arr = np.fromfile(p, RB)
        os.remove(p)
        o = np.lexsort((arr["t"], arr["a"]))
        lu, t = arr["a"][o].astype(np.int64), arr["t"][o].astype(np.int64)
        ids, acc = np.unique(lu, return_inverse=True)
        hashes = cen["hashes"][eidx[ids]]
        r = SR.dup_rank(acc, t)
        h = hashes[acc]
        for key, (aa, tt) in (("real", (acc, t)),
                              ("real_seconds_redrawn", (acc, SR.redraw(t, 60, h, r, sd["sec_redrawn"]))),
                              ("null_minutes_redrawn", (acc, SR.redraw(t, 3600, h, r, sd["min2_minutes_redrawn"]))),
                              ("null_sessions_shifted", (acc, SR.shift_sessions_once(acc, t, hashes, sd["min2_sessions_shifted"], C)))):
            if key == "real_seconds_redrawn":
                c = {"SEC": int(SR.sec_flags(aa, tt, ids.size, C).sum())}
            elif key == "real":
                c = SR.rhythm_counts(aa, tt, ids.size, hashes, C)
            else:
                m2, _ = SR.min2_flags(aa, tt, ids.size, C, SR.numpy_offsets(hashes, C))
                c = {"MIN2": int(m2.sum())}
            for kk, v in c.items():
                tot[key][kk] = tot[key].get(kk, 0) + v
        st("rhythm buckets", x + 1, nb)
    counts = cen["acct_n"][elig].tolist()
    planted = []
    if counts:
        for name in C.RHYTHM_SCENARIOS:
            for seed in C.PLANT_SEEDS:
                r = random.Random(C.PLANT_SEED_BASE + seed)
                d = (plant_every15(r, counts, m0, m1) if name == "sched_every15"
                     else st01_plant(r, name, counts, m0, m1))
                acc = np.concatenate([np.full(len(v), i) for i, v in enumerate(d.values())])
                tt = np.concatenate([np.array(v, np.int64) for v in d.values()])
                o = np.lexsort((tt, acc))
                acc, tt = acc[o], tt[o]
                hs = np.arange(len(d), dtype=np.uint64) + np.uint64(seed << 20)
                c = SR.rhythm_counts(acc, tt, len(d), hs, C)
                planted.append({"scenario": name, "seed": seed, "sec_recall": c["SEC"] / len(d),
                                "min2_recall": c["MIN2"] / len(d), "plain_min_recall": c["plain_min_clumped"] / len(d)})
    res = {"accounts_eligible": int(m), **tot, "planted": planted}
    with open(out + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(res, fh)
    os.replace(out + ".tmp", out)
    return res


# ---------------------------------------------------------------- main
def main(argv):
    if len(argv) != 4:
        sys.exit("usage: python -I sw_run.py ACTS_DIR WORK_DIR OUT_JSON MONTH")
    acts, work, out, month = argv
    C = load_constants()
    dev_only = check_month(C, month)
    m0, m1 = month_bounds(month)
    os.makedirs(work, exist_ok=True)
    st = Status(work)
    st(f"STARTED pid {os.getpid()} month {month}")
    files = day_files(acts, m0, m1)
    if not files:
        raise Refused(f"no acts day files for {month} in {acts}")
    timing = {}
    t0 = time.time()
    cen = census(C, files, m0, m1, work, st)
    timing["census_s"] = round(time.time() - t0, 1)
    n_days = len(files)
    variants = ["real"] + [tuple(v) for v in C.V4_NULLS]
    cands = {}
    for v in variants:
        t0 = time.time()
        cands[variant_name(v)] = pair_pass(C, files, cen, m0, m1, work, v, st)
        timing[f"pairs_{variant_name(v)}_s"] = round(time.time() - t0, 1)
    t0 = time.time()
    P4, P3 = build_profiles(C, files, cen, m0, m1, cands, st)
    timing["profiles_s"] = round(time.time() - t0, 1)
    res = {"version": "edison-sitewide draft", "status": "DEVELOPMENT ONLY (no predictions file)", "unit": C.UNIT,
           "scope": C.SCOPE, "month": month, "development_only_because": dev_only, "days": n_days,
           "comments": int(cen["rows"]), "accounts": int(cen["hashes"].size), "subreddits": int(cen["subs"].size)}
    # v3
    v3 = {}
    for name, c in cands.items():
        if "v3_lo" not in c:
            continue
        nodes, comps, _ = v3_score(C, c["v3_lo"], c["v3_hi"], c["v3_obs"], P3)
        meta = c["v3_meta"]
        v3[name] = {"accounts_flagged": int(nodes.size), "group_sizes_top10": comps[:TOP],
                    "pairs_with_any_shared_second": int(meta[0]), "pairs_kept_prefilter": int(c["v3_lo"].size),
                    "comments_in_skipped_seconds": int(meta[3])}
    res["v3"] = v3
    # v4c sweep (hour chance block) and v4e sweep (minute chance block, design section 15): the same pairs,
    # copies, grid and cut rule
    nulls = [variant_name(tuple(v)) for v in C.V4_NULLS]
    chosen = {}
    for test, prof, block in (("v4c", P4, C.V4_BLOCK_S), ("v4e", P3, C.V4E_BLOCK_S)):
        ps, pa = SP.window_probs(C.V4_W, block)
        P = {name: SP.poisson_sf_vec(c["v4_obs"], SP.lam_hour(prof, c["v4_lo"], c["v4_hi"], ps, pa), C.V4_CUT_GRID)
             for name, c in cands.items()}
        grid = []
        for cut in C.V4_CUT_GRID:
            row = {"cut": cut}
            for name, c in cands.items():
                nodes, comps = SP.v4_core(c["v4_lo"], c["v4_hi"], P[name], cut, C.CORE_K)
                row[name] = {"flagged": int(nodes.size), "groups": comps[:5]}
            grid.append(row)
        ok = [r["cut"] for r in grid if all(r[k]["flagged"] == 0 for k in nulls)]
        chosen[test] = max(ok) if ok else None
        res[test] = {"rule": C.V4_CUT_RULE, "chance_block_s": block, "chosen_cut": chosen[test],
                     "at_chosen": next((r for r in grid if r["cut"] == chosen[test]), None), "grid": grid}
        for name in P:                          # private: per-pair P of every data set, for sw_v4diag.py
            np.save(os.path.join(work, f"pv_{test}_{name}.npy"), P[name])
    res["v4_pairs"] = {"pairs_seen": {k: int(c["v4_meta"][0]) for k, c in cands.items()},
                       "pairs_kept_min_obs": {k: int(c["v4_lo"].size) for k, c in cands.items()},
                       "comments_skipped_busy_window": {k: int(c["v4_meta"][3]) for k, c in cands.items()},
                       "pair_events": {k: int(c["v4_meta"][1]) for k, c in cands.items()}}
    # planted
    t0 = time.time()
    runs, elig = plant_runs_spec(C, cen)
    allsubs = np.unique(np.concatenate([r["home"] for r in runs]))
    times = collect_times(C, files, cen, m0, m1, allsubs, st)
    n_real = cen["hashes"].size
    planted = []
    for r in runs:
        g, t, u, r["n_all"] = plant_rows(C, r["rng"], r["scenario"], r["home"], elig, times, n_days, n_real,
                                         m0, m1)
        r["rows"] = (g, t, u)
        planted.append(plant_run(C, files, cen, m0, m1, r, cands["real"], P4, P3, chosen, st))
    res["planted"] = planted
    timing["plants_s"] = round(time.time() - t0, 1)
    t0 = time.time()
    res["st01"] = rhythm(C, files, cen, m0, m1, work, st)
    timing["rhythm_s"] = round(time.time() - t0, 1)
    res["timing"] = timing
    save_json(out, res, C)
    st("DONE")
    return res


if __name__ == "__main__":
    main(sys.argv[1:])
