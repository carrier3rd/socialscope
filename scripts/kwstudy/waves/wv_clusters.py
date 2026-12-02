"""Shared-audience sub clusters for wave attribution (keyword study design 9.6). Dec 1 2026. Built ONCE, from one month
only (constants CLUSTER_MONTH; September 2026 since v2), then frozen by sha256.

  python -I wv_clusters.py FIRSTSEEN_MONTH_DIR OUT_DIR MONTH

FIRSTSEEN_MONTH_DIR is the month's first-seen index (firstseen.py output: firstseen/bNN.fsx.zst, subs.tsv.zst,
manifest.json). Its rows are exactly the account-days of design 9.6: one row per (hashed account, sub, UTC day) with
any post or comment. MONTH must be the constants' CLUSTER_MONTH (2026-09 since v2); anything else is refused. OUT_DIR must not
already hold a table: a frozen table is never rebuilt or overwritten.

Rule (constants): subs with >= 200 active accounts enter; likeness = cosine between account-day vectors; average-
linkage hierarchical clustering on distance 1 - cosine; fine cut = the number of clusters in 10..40 with the best
average silhouette (smaller on a tie); coarse cut = 6 groups of the same tree; a sub with 30-199 accounts joins the
cluster of the entering sub it is most like (none in common: unclustered); below 30: unclustered (not listed).

Output (OUT_DIR): clusters.npz.zst (sub_hash, name, accounts, account_days, role, fine, coarse; stamped),
clusters.json (counts, silhouettes, chosen cut, code and table sha256), FROZEN.sha256 (the table's sha256).
Sub names are public; no account appears in any output. RAM: about 4 bytes x n(n-1)/2 for n entering subs (May 2026 measured:
about 47,700 subs, 4.6 GB) plus about 1 GB, and the same again on disk while it runs; run it on a machine with
>= 7 GB free (not the 7 GB server while anything else runs there).
"""
import json, os, sys, time
import numpy as np
from scipy import sparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wvcommon as W  # noqa: E402

DAY = 86400


# ---------------------------------------------------------------- condensed-matrix helpers
def cbase(n):
    j = np.arange(n, dtype=np.int64)
    return j * n - j * (j + 1) // 2 - j - 1        # pos(a, b) for a < b = base[a] + b


def crow_pos(base, n, i, js=None):
    js = np.arange(n, dtype=np.int64) if js is None else js
    return np.where(js < i, base[js] + i, base[i] + js)


def nn_chain_average(D, n):
    """Average linkage by the nearest-neighbour chain on a condensed float32 distance array D (modified in place).
    Deterministic: equal distances go to the lower slot, and the chain's previous element wins a tie (reciprocal
    nearest neighbours). Returns merges sorted by distance (stable): rows (id_a, id_b, dist, size), scipy Z layout."""
    base = cbase(n)
    js = np.arange(n, dtype=np.int64)
    active = np.ones(n, bool)
    size = np.ones(n, np.int64)
    cid = np.arange(n, dtype=np.int64)
    merges = []
    chain = []
    nact = n
    inf = np.float32(np.inf)
    while nact > 1:
        if not chain:
            chain.append(int(np.flatnonzero(active)[0]))
        a = chain[-1]
        pos = crow_pos(base, n, a, js)
        r = D[pos]
        r[a] = inf
        r[~active] = inf
        b = int(np.argmin(r))
        if len(chain) > 1 and r[chain[-2]] == r[b]:
            b = chain[-2]
        if len(chain) > 1 and b == chain[-2]:
            chain.pop(); chain.pop()
            x, y = min(a, b), max(a, b)
            dist = float(r[b])
            px = crow_pos(base, n, x, js); py = crow_pos(base, n, y, js)
            rx, ry = D[px], D[py]
            new = ((size[x] * rx.astype(np.float64) + size[y] * ry.astype(np.float64)) / (size[x] + size[y])).astype(np.float32)
            m = active.copy(); m[x] = m[y] = False
            D[px[m]] = new[m]
            merges.append((min(cid[x], cid[y]), max(cid[x], cid[y]), dist, size[x] + size[y]))
            active[y] = False
            size[x] += size[y]
            cid[x] = n + len(merges) - 1
            nact -= 1
        else:
            chain.append(b)
    # sort by distance (stable), then relabel the new-cluster ids to the sorted order (as scipy does)
    order = sorted(range(len(merges)), key=lambda k: merges[k][2])
    new_id = {n + old: n + k for k, old in enumerate(order)}
    Z = np.empty((len(merges), 4))
    for k, old in enumerate(order):
        a, b, d, s = merges[old]
        a, b = new_id.get(a, a), new_id.get(b, b)
        Z[k] = (min(a, b), max(a, b), d, s)
    return Z


def cut(Z, n, k):
    """Labels 0..k-1 after the first n-k merges of Z (union-find), clusters numbered by their lowest member."""
    parent = np.arange(2 * n - 1)

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for m in range(n - k):
        a, b = int(Z[m, 0]), int(Z[m, 1])
        parent[find(a)] = n + m
        parent[find(b)] = n + m
    roots = np.array([find(i) for i in range(n)])
    _, first = np.unique(roots, return_index=True)
    order = np.argsort(first)                          # numbered by first member (subs are in name order)
    lab_of_root = {int(roots[first[o]]): i for i, o in enumerate(order)}
    return np.array([lab_of_root[int(r)] for r in roots], np.int32)


def silhouettes(Dpath, n, labels_by_k, kmax):
    """Average silhouette for every k, from one sequential pass over the saved distances (rows' j > i parts are
    contiguous) that sums each point's distances to the kmax clusters; the cuts of one tree are nested, so every
    coarser k is a sum of kmax columns. Singleton clusters score 0."""
    D = np.load(Dpath, mmap_mode="r")
    base = cbase(n)
    L = labels_by_k[kmax]
    S = np.zeros((n, kmax))
    for i in range(n - 1):
        d = np.asarray(D[base[i] + i + 1:base[i] + n], dtype=np.float64)
        S[i] += np.bincount(L[i + 1:], weights=d, minlength=kmax)
        S[i + 1:, L[i]] += d
    del D
    out = {}
    for k, lab in labels_by_k.items():
        M = np.zeros((kmax, k))
        for c in range(kmax):                          # each kmax cluster lies inside one k cluster
            M[c, lab[np.flatnonzero(L == c)[0]]] = 1
        Sk = S @ M
        cnt = np.bincount(lab, minlength=k).astype(np.float64)
        own = lab
        a = Sk[np.arange(n), own] / np.maximum(cnt[own] - 1, 1)
        other = Sk / cnt
        other[np.arange(n), own] = np.inf
        b = other.min(axis=1)
        s = np.where(cnt[own] > 1, (b - a) / np.maximum(np.maximum(a, b), 1e-300), 0.0)
        out[k] = float(s.mean())
    return out


# ---------------------------------------------------------------- main
def main(argv):
    if len(argv) != 3:
        sys.exit("usage: python -I wv_clusters.py FIRSTSEEN_MONTH_DIR OUT_DIR MONTH")
    src, out, month = argv
    C = W.load_constants()
    if month != C.CLUSTER_MONTH:
        raise W.Refused(f"clusters are built from {C.CLUSTER_MONTH} only (design 9.6), not {month}")
    W.check_month(C, month)
    t_m0, t_m1 = W.month_bounds(month)
    W.check_span(C, t_m0, t_m1, f"month {month}")
    if os.path.exists(os.path.join(out, "clusters.npz.zst")) or os.path.exists(os.path.join(out, "FROZEN.sha256")):
        raise W.Refused(f"{out} already holds a frozen cluster table; it is never rebuilt or overwritten")
    man = json.load(open(os.path.join(src, "manifest.json")))
    if not all(man.get("complete_kinds", {}).values()) or len(man.get("complete_kinds", {})) < 2:
        raise W.Refused("first-seen index for the month is not complete (posts and comments)")
    t0 = time.time()
    names = W.read_subs_tsv(os.path.join(src, "firstseen", "subs.tsv.zst"))
    files = [os.path.join(src, "firstseen", f"b{k:02d}.fsx.zst") for k in range(64)]

    # pass 1: accounts and account-days per sub
    acc, ad = {}, {}
    parts_s, parts_a, parts_d = [], [], []
    for f in files:
        a, s, ta, _ = W.read_fsx(f)
        keep = (ta >= t_m0) & (ta < t_m1)
        a, s = a[keep], s[keep]
        brk = np.ones(len(a), bool); brk[1:] = (a[1:] != a[:-1]) | (s[1:] != s[:-1])   # rows sorted by (a, s, t0)
        u, c = np.unique(s[brk], return_counts=True); parts_s.append(u); parts_a.append(c)
        u2, c2 = np.unique(s, return_counts=True); parts_d.append((u2, c2))
    us, inv = np.unique(np.concatenate(parts_s), return_inverse=True)
    accounts = np.bincount(inv, weights=np.concatenate(parts_a)).astype(np.int64)
    ud, invd = np.unique(np.concatenate([p[0] for p in parts_d]), return_inverse=True)
    adays = np.bincount(invd, weights=np.concatenate([p[1] for p in parts_d])).astype(np.int64)
    assert np.array_equal(us, ud)
    name_of = np.array([names.get(int(h), f"?{int(h):016x}") for h in us])
    ent = accounts >= C.CLUSTER_MIN_ACCOUNTS
    sml = (accounts >= C.ATTACH_MIN_ACCOUNTS) & ~ent
    E = np.flatnonzero(ent)[np.argsort(name_of[ent], kind="stable")]       # entering subs in name order
    S = np.flatnonzero(sml)[np.argsort(name_of[sml], kind="stable")]
    n, ns = len(E), len(S)
    if n < C.FINE_CUT_RANGE[1] + 1:
        raise W.Refused(f"only {n} subs enter clustering; the rule needs more than {C.FINE_CUT_RANGE[1]}")
    eidx = np.full(len(us), -1, np.int64); eidx[E] = np.arange(n)
    sidx = np.full(len(us), -1, np.int64); sidx[S] = np.arange(ns)
    print(f"{len(us):,} subs; {n:,} enter (>= {C.CLUSTER_MIN_ACCOUNTS} accounts); {ns:,} may attach; "
          f"condensed matrix {n * (n - 1) // 2 * 4 / 1e9:.2f} GB", flush=True)

    # pass 2: shared account-days, accumulated into a condensed uint32 array
    D = np.zeros(n * (n - 1) // 2, np.uint32)
    base = cbase(n)
    CS = sparse.csr_matrix((ns, n), dtype=np.float64)
    for f in files:
        a, s, ta, _ = W.read_fsx(f)
        keep = (ta >= t_m0) & (ta < t_m1)
        a, s, day = a[keep], s[keep], (ta[keep] // DAY).astype(np.int64)
        k = np.searchsorted(us, s)
        ei, si = eidx[k], sidx[k]
        o = np.lexsort((day, a))
        a, day, ei, si = a[o], day[o], ei[o], si[o]
        g = np.ones(len(a), bool); g[1:] = (a[1:] != a[:-1]) | (day[1:] != day[:-1])
        gid = np.cumsum(g) - 1
        ng = int(gid[-1]) + 1 if len(gid) else 0
        me = ei >= 0
        X = sparse.csr_matrix((np.ones(me.sum()), (gid[me], ei[me])), shape=(ng, n))
        P = sparse.triu(X.T @ X, k=1).tocoo()
        D[base[P.row.astype(np.int64)] + P.col.astype(np.int64)] += P.data.astype(np.uint32)
        ms = si >= 0
        if ms.any():
            Xs = sparse.csr_matrix((np.ones(ms.sum()), (gid[ms], si[ms])), shape=(ng, ns))
            CS = CS + (Xs.T @ X).tocsr()
        del X, P
    print(f"co-occurrence done, {time.time() - t0:.0f} s", flush=True)
    normE = adays[E].astype(np.float64)
    # convert in place to float32 distance = 1 - cosine, row by row (each row's j > i part is contiguous)
    Df = D.view(np.float32)
    for i in range(n - 1):
        lo, hi = base[i] + i + 1, base[i] + n
        c = D[lo:hi].astype(np.float64)
        Df[lo:hi] = (1.0 - c / np.sqrt(normE[i] * normE[i + 1:])).astype(np.float32)
    del D
    os.makedirs(out, exist_ok=True)
    dpath = os.path.join(out, "_distances_tmp.npy")      # kept on disk for the silhouette pass (linkage overwrites Df)
    np.save(dpath, Df)
    Z = nn_chain_average(Df, n)
    del Df
    print(f"linkage done, {time.time() - t0:.0f} s", flush=True)
    k0, k1 = C.FINE_CUT_RANGE
    labels = {k: cut(Z, n, k) for k in range(k0, k1 + 1)}
    sil = silhouettes(dpath, n, labels, k1)
    os.remove(dpath)
    best = max(sil.values())
    kfine = min(k for k in sil if sil[k] == best)
    fine = labels[kfine]
    coarse = cut(Z, n, C.COARSE_CUT)
    # small subs attach to the entering sub they are most like
    CS = CS.tocsr()
    att_fine = np.full(ns, -1, np.int32); att_coarse = np.full(ns, -1, np.int32)
    normS = adays[S].astype(np.float64)
    for r in range(ns):
        lo, hi = CS.indptr[r], CS.indptr[r + 1]
        if hi == lo:
            continue
        cols = CS.indices[lo:hi]; vals = CS.data[lo:hi] / np.sqrt(normS[r] * normE[cols])
        m = vals.max()
        j = int(cols[vals == m].min())
        att_fine[r], att_coarse[r] = fine[j], coarse[j]
    hashes = np.concatenate([us[E], us[S]]).astype("<u8")
    role = np.concatenate([np.full(n, "clustered"), np.where(att_fine >= 0, "attached", "unclustered")])
    tab = {"sub_hash": hashes, "name": np.concatenate([name_of[E], name_of[S]]),
           "accounts": np.concatenate([accounts[E], accounts[S]]), "account_days": np.concatenate([adays[E], adays[S]]),
           "role": role, "fine": np.concatenate([fine + 1, np.where(att_fine >= 0, att_fine + 1, 0)]).astype(np.int32),
           "coarse": np.concatenate([coarse + 1, np.where(att_coarse >= 0, att_coarse + 1, 0)]).astype(np.int32)}
    tp = os.path.join(out, "clusters.npz.zst")
    W.write_cols(tp, tab, C)
    h = W.file_sha256(tp)
    meta = {"month": month, "subs_total": int(len(us)), "subs_entering": n, "subs_attached": int((att_fine >= 0).sum()),
            "subs_30_199_unclustered": int((att_fine < 0).sum()), "subs_under_30": int((accounts < C.ATTACH_MIN_ACCOUNTS).sum()),
            "silhouette_by_k": {str(k): round(v, 6) for k, v in sil.items()}, "fine_k": kfine, "coarse_k": C.COARSE_CUT,
            "fine_sizes": np.bincount(fine, minlength=kfine).tolist(), "coarse_sizes": np.bincount(coarse, minlength=C.COARSE_CUT).tolist(),
            "seed": C.SEED, "table_sha256": h, "code_sha256": W.file_sha256(os.path.abspath(__file__)),
            "input_manifest_salt_check": man.get("salt_check"), "seconds": round(time.time() - t0),
            "note": "cluster numbers are neutral; plain-language names may be added later without changing membership"}
    W.save_json(os.path.join(out, "clusters.json"), meta, C)
    with open(os.path.join(out, "FROZEN.sha256"), "w") as fh:
        fh.write(f"{h}  clusters.npz.zst\n")
    print(f"clusters: fine k={kfine} (silhouette {best:.4f}), coarse 6; table sha256 {h}; {time.time() - t0:.0f} s")


def load_frozen(C, folder, adopted_v2=None):
    """-> (table dict, meta). Refuses a table not built from CLUSTER_MONTH, under other constants, or whose bytes do
    not match its FROZEN.sha256 / clusters.json record. A version 2 table (wv_clusters2.py) is accepted only when its
    bytes hash to the adopted pin (cluster_adoption.V2_TABLE_SHA256; adopted_v2 overrides it in tests only)."""
    tp = os.path.join(folder, "clusters.npz.zst")
    frozen = open(os.path.join(folder, "FROZEN.sha256")).read().split()[0]
    mp = os.path.join(folder, "clusters.json")
    stamp = C
    if "cluster2_version" in (W.load_json(mp).get("_stamp") or {}):
        import cluster_adoption
        import wv_clusters2
        stamp = wv_clusters2.Stamp(C, wv_clusters2.load_constants2())
        pin = adopted_v2 or cluster_adoption.V2_TABLE_SHA256
        if W.file_sha256(tp) != pin:
            raise W.Refused("this version 2 cluster table is not the adopted one (cluster_adoption.py)")
    meta = W.load_json(mp, stamp)
    h = W.file_sha256(tp)
    if h != frozen or h != meta["table_sha256"]:
        raise W.Refused(f"cluster table sha256 {h} does not match its frozen record")
    if meta["month"] != C.CLUSTER_MONTH:
        raise W.Refused(f"cluster table was built from {meta['month']}, not {C.CLUSTER_MONTH}")
    return W.read_cols(tp, stamp), meta


if __name__ == "__main__":
    main(sys.argv[1:])
