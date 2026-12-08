"""Edison sitewide, DEVELOPMENT ONLY (design section 19B, step B1, Dec 8 2026): measure what Leiden/CPM community
detection does to v4i's candidate-edge graph. A measurement, not a test: no pass/fail, no constants module entry
(the gamma grid below is the measurement's own range; step B2 fixes the chosen gamma in sw_constants before any
test runs).

  python -I sw_v4j_measure.py ACTS_DIR V4I_WORK_DIR WORK_DIR OUT_JSON MONTH

V4I_WORK_DIR: a finished sw_v4i.py work folder for the same acts (census.npz and edges_<data set>.npz are read,
never written). For every data set (real, nine copies) and every planted run (sw_v4i's 21, recomputed with
sw_v4i.plant_eval), and every gamma:
  3-core of the candidate edges (as v4i) -> Leiden, CPM quality, edge weight = obs, seed 1 -> communities;
  each community: X = sum obs, Lambda = sum lambda over its internal core edges, p = Poisson tail (v4i step 5);
  a community of more than 500 accounts is "giant" (never flagged), as v4i.
Reported (aggregate only): community size distribution; flags by v4i's cut grid; v4i's cut rule over the nine copies;
decoy FDR; per planted run, the share of planted accounts in communities of <= 500, their communities' planted
share (purity), and planted / real flags by cut.

Credit: Leiden (Traag, Waltman & van Eck 2019) and CPM (Traag, Van Dooren & Nesterov 2011), from background knowledge,
not read in this project; community detection after filtering as in Nizzoli et al. 2021 (read Dec 7).
WORK_DIR and V4I_WORK_DIR are PRIVATE. Progress: STATUS.txt next to OUT_JSON.
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from swcommon import load_constants, check_month, month_bounds, save_json, Refused, kcore, poisson_sf_vec  # noqa
from sw_run import Status, day_files, census, plant_runs_spec, collect_times, plant_rows  # noqa: E402
import sw_v4i as V  # noqa: E402
import sw_v4redesign as RD  # noqa: E402

GAMMAS = (0.5, 1.0, 2.0, 4.0, 8.0)      # measurement range (design 19B); weights are obs, so gamma is co-postings per pair
LEIDEN_SEED = 1
SMALL = 500                             # = V4I_GIANT
SIZE_BINS = (1, 3, 5, 10, 20, 50, 100, 200, 500, 1000, 10000, 100000, 10 ** 9)
TOP = 10


def communities(C, lo, hi, obs, S0, S1, gamma):
    """Candidate edges -> v4i-shaped groups dict, communities from Leiden/CPM on the CORE_K-core."""
    import igraph as ig
    import leidenalg as la
    lo, hi = np.asarray(lo, np.int64), np.asarray(hi, np.int64)
    _, alive = kcore(lo, hi, C.CORE_K)
    l, h = lo[alive], hi[alive]
    ob = np.asarray(obs, np.int64)[alive]
    nodes, inv = np.unique(np.concatenate([l, h]), return_inverse=True)
    inv = inv.reshape(-1)
    ea, eb = inv[:l.size], inv[l.size:]
    if nodes.size:
        g = ig.Graph(n=int(nodes.size), edges=np.column_stack([ea, eb]).tolist(), directed=False)
        part = la.find_partition(g, la.CPMVertexPartition, weights=ob.astype(float).tolist(),
                                 resolution_parameter=float(gamma), seed=LEIDEN_SEED)
        lab = np.asarray(part.membership, np.int64)
    else:
        lab = np.empty(0, np.int64)
    k = int(lab.max()) + 1 if lab.size else 0
    size = np.bincount(lab, minlength=k).astype(np.int64)
    inside = lab[ea] == lab[eb] if l.size else np.zeros(0, bool)
    el = lab[ea][inside]
    X = np.zeros(k, np.int64)
    s0 = np.zeros(k, np.int64)
    s1 = np.zeros(k, np.int64)
    np.add.at(X, el, ob[inside])
    np.add.at(s0, el, np.asarray(S0, np.int64)[alive][inside])
    np.add.at(s1, el, np.asarray(S1, np.int64)[alive][inside])
    lam = V.lam_float(C, s0, s1)
    giant = size > C.V4I_GIANT
    p = np.ones(k, np.float64)
    ok = np.flatnonzero(~giant & (X > 0))
    if ok.size:
        p[ok] = poisson_sf_vec(X[ok], lam[ok], C.V4I_CUT_GRID)
    return {"nodes": nodes, "lab": lab, "size": size, "X": X, "lam": lam, "p": p, "giant": giant,
            "core_edges": int(l.size), "edges_inside": int(inside.sum())}


def size_hist(size):
    return {f"<={b}": int(((size <= b) & (size > (SIZE_BINS[i - 1] if i else 0))).sum())
            for i, b in enumerate(SIZE_BINS)}


def summary(C, gr):
    s = V.group_summary(C, gr)
    s["edges_inside_communities"] = gr["edges_inside"]
    s["community_size_hist"] = size_hist(gr["size"])
    s["accounts_in_communities_le_500"] = int(gr["size"][gr["size"] <= SMALL].sum())
    s["largest_communities"] = sorted(gr["size"].tolist(), reverse=True)[:TOP]
    return s


def planted_summary(C, gr, n_real):
    pf, rf = [], []
    for cut in C.V4I_CUT_GRID:
        nd = V.flagged_accounts(C, gr, cut)
        pf.append(int((nd >= n_real).sum()))
        rf.append(int((nd < n_real).sum()))
    pl = gr["nodes"] >= n_real
    labs = gr["lab"][pl]
    small = gr["size"][labs] <= SMALL if labs.size else np.zeros(0, bool)
    cl = np.unique(labs)
    pcount = np.bincount(labs, minlength=gr["size"].size) if labs.size else np.zeros(gr["size"].size, np.int64)
    purity = [round(float(pcount[c] / gr["size"][c]), 4) for c in cl]
    return {"planted_in_core": int(pl.sum()), "planted_in_communities_le_500": int(small.sum()),
            "communities_with_planted": int(cl.size),
            "sizes_of_communities_with_planted": sorted(gr["size"][cl].tolist(), reverse=True)[:TOP],
            "purity_of_communities_with_planted": sorted(purity, reverse=True)[:TOP],
            "min_p_of_communities_with_planted": (float(gr["p"][cl].min()) if cl.size else None),
            "planted_flagged_by_grid": pf, "real_flagged_by_grid": rf}


def main(argv):
    if len(argv) != 5:
        sys.exit("usage: python -I sw_v4j_measure.py ACTS_DIR V4I_WORK_DIR WORK_DIR OUT_JSON MONTH")
    acts, v4i_work, work, out, month = argv
    C = load_constants()
    dev_only = check_month(C, month)
    if not dev_only:
        raise Refused(f"{month} is not a development-only month: v4j step B1 runs on development data only")
    m0, m1 = month_bounds(month)
    os.makedirs(work, exist_ok=True)
    st = Status(work)
    st.path = os.path.join(os.path.dirname(os.path.abspath(out)), "STATUS.txt")
    st(f"STARTED pid {os.getpid()} month {month} (sw_v4j_measure, design 19B step B1)")
    files = day_files(acts, m0, m1)
    if not files:
        raise Refused(f"no acts day files for {month} in {acts}")
    T0 = time.time()
    cen = census(C, files, m0, m1, v4i_work, st)        # cached there by sw_v4i (read only)
    n_acc, n_sub = cen["hashes"].size, cen["subs"].size
    res = {"version": "edison-sitewide section 19B step B1 (v4j community measurement)",
           "status": "DEVELOPMENT ONLY, measurement (no pass/fail)", "unit": C.UNIT, "month": month,
           "days": len(files), "comments": int(cen["rows"]), "gammas": list(GAMMAS), "leiden_seed": LEIDEN_SEED,
           "grid": list(C.V4I_CUT_GRID), "cut_rule": C.V4I_CUT_RULE}
    names = ["real"] + [V.dname(tuple(v)) for v in C.V4I_NULLS]
    per = {gm: {} for gm in GAMMAS}
    real = None
    for name in names:
        ep = os.path.join(v4i_work, f"edges_{name}.npz")
        if not os.path.exists(ep):
            raise Refused(f"missing {ep}: run sw_v4i.py on these acts first")
        cp = os.path.join(work, f"comm_{name}.json")
        if os.path.exists(cp):
            with open(cp, encoding="utf-8") as fh:
                d = json.load(fh)
        else:
            edges = V._load(ep)
            d = {}
            for gm in GAMMAS:
                t0 = time.time()
                gr = communities(C, edges["lo"], edges["hi"], edges["obs"], edges["S0"], edges["S1"], gm)
                d[str(gm)] = summary(C, gr) | {"seconds": round(time.time() - t0, 1)}
                st(f"{name} gamma {gm}: {gr['size'].size} communities, largest {int(gr['size'].max()) if gr['size'].size else 0}"
                   f" ({d[str(gm)]['seconds']} s); peak memory {RD.peak_memory_gb()}")
            with open(cp + ".tmp", "w", encoding="utf-8") as fh:
                json.dump(d, fh)
            os.replace(cp + ".tmp", cp)
            if name == "real":
                real = edges
            del edges
        for gm in GAMMAS:
            per[gm][name] = d[str(gm)]
    res["by_gamma"] = {}
    for gm in GAMMAS:
        nulls = {n: per[gm][n]["flagged_by_grid"] for n in names[1:]}
        res["by_gamma"][str(gm)] = {"datasets": per[gm], "chosen_cut": V.choose_cut(C, nulls),
                                    "decoy_fdr_by_grid": V.decoy_fdr(per[gm]["real"]["flagged_by_grid"], nulls)}
    # planted runs (sw_v4i's 21, recomputed: post-planting candidate edges are not cached by sw_v4i)
    if real is None:
        real = V._load(os.path.join(v4i_work, "edges_real.npz"))
    runs, elig = plant_runs_spec(C, cen)
    runs = [r for r in runs if r["test"] == "v4"]
    allsubs = np.unique(np.concatenate([r["home"] for r in runs]))
    times = collect_times(C, files, cen, m0, m1, allsubs, st)
    inU = np.zeros(n_sub, bool)
    inU[allsubs] = True
    cache = []
    for day, g, t, u in V._progress(V.day_iter(C, files, cen, m0, m1, "real"), st, "plant home rows", len(files)):
        m = inU[g]
        cache.append((day, g[m].astype(np.int32), t[m], u[m].astype(np.int32)))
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
        ev = V.plant_eval(C, hd, (g_p, t_p, u_p), n_acc, r["n_all"], n_sub, m0, m1, real)
        del hd
        pr = {"scenario": r["scenario"][0], "seed": r["seed"], "planted_accounts": int(r["n_all"] - n_acc),
              "by_gamma": {}}
        for gm in GAMMAS:
            gr = communities(C, ev["lo"], ev["hi"], ev["obs"], ev["S0"], ev["S1"], gm)
            pr["by_gamma"][str(gm)] = planted_summary(C, gr, n_acc)
        with open(pp + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(pr, fh)
        os.replace(pp + ".tmp", pp)
        planted.append(pr)
        st("plant runs", ri + 1, len(runs))
    del cache
    res["planted"] = planted
    # one line per (scenario, gamma): planted share in small communities, and recall at the copies' cut
    tab = {}
    for gm in GAMMAS:
        cut = res["by_gamma"][str(gm)]["chosen_cut"]
        gi = list(C.V4I_CUT_GRID).index(cut) if cut is not None else None
        for scen in dict.fromkeys(p["scenario"] for p in planted):
            rs = [p for p in planted if p["scenario"] == scen]
            n = sum(p["planted_accounts"] for p in rs)
            tab.setdefault(scen, {})[str(gm)] = {
                "share_planted_in_communities_le_500": round(
                    sum(p["by_gamma"][str(gm)]["planted_in_communities_le_500"] for p in rs) / n, 4),
                "recall_at_copies_cut": (round(sum(p["by_gamma"][str(gm)]["planted_flagged_by_grid"][gi]
                                                   for p in rs) / n, 4) if gi is not None else None)}
    res["planted_table"] = tab
    res["timing_s"] = round(time.time() - T0, 1)
    res["memory"] = RD.peak_memory_gb()
    save_json(out, res, C)
    st(f"DONE; peak memory {res['memory']}")
    return res


if __name__ == "__main__":
    main(sys.argv[1:])
