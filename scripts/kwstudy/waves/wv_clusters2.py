"""Sub clusters, version 2 (CANDIDATE; keyword study design 9.6, "Sub clusters, version 2"). Dec 2 2026.

  python -I wv_clusters2.py FIRSTSEEN_BUILD_DIR FIRSTSEEN_STABILITY_DIR V1_CLUSTERS_DIR OUT_DIR

The two first-seen index folders must be the constants' BUILD_MONTH and STABILITY_MONTH (firstseen.py output:
firstseen/bNN.fsx.zst, subs.tsv.zst, manifest.json). V1_CLUSTERS_DIR is the frozen version 1 table (wv_clusters.py).
OUT_DIR must not already hold a table: a built table is never rebuilt or overwritten. No flags: every setting is in
cluster2_constants.py, checked by sha256 before any data is opened.

Method (constants): subs with >= 200 active accounts enter. Accounts used = every account active in 2..100 entering
subs. C[i, j] = accounts used active in both subs; r = row sums of C; L = (R + tau)^-1/2 C (R + tau)^-1/2 with
tau = mean r. Sub vector = the sub's row in the 100 leading eigenvectors of L, each eigenvector times the square
root of its eigenvalue, the row then scaled to length 1. Fine clusters =
spherical k-means, k = 40; coarse groups = the 40 centres clustered into 6. Small subs attach as in version 1.

The same run computes the acceptance checks A1-A4, the reported-only scan of cluster counts, and the blind sheet for
the face check A5 (rated afterwards; wv_clusters2_a5.py scores it).

Outputs (OUT_DIR), none of which holds an account:
  clusters.npz.zst        the candidate table, same columns as version 1; stamped so that no wave program reads it
  clusters.json           counts, sizes, code and table sha256, "status": "candidate"
  FROZEN.sha256           the table's sha256
  acceptance.json         A1-A4 with their pass lines, the cluster-count scan, eigenvalues
  vectors.npy             sub vectors of the entering subs (table order), float32
  a5_sheet.txt            the blind face-check sheet (public sub names only)
  a5_key_DO_NOT_OPEN.json which version and cluster each item is (opened only by wv_clusters2_a5.py)
RAM: about 13 bytes per (account used, sub) pair; September 2026 measured 87.7 million pairs = about 1.2 GB, peak
under 3 GB. Progress lines go to stdout at every stage and at most once a minute inside one (owner rule).
"""
import hashlib, json, os, sys, time
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import ArpackError, LinearOperator, eigsh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wvcommon as W  # noqa: E402
import wv_clusters  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DAY = 86400


# ---------------------------------------------------------------- constants gate and progress
def load_constants2(folder=HERE):
    """-> the cluster2 constants module with SHA256 set; Refused when the hash does not match the lock."""
    raw, K = W._load(os.path.join(folder, "cluster2_constants.py"), "cluster2_constants")
    _, L = W._load(os.path.join(folder, "cluster2_constants_lock.py"), "cluster2_constants_lock")
    have = hashlib.sha256(raw).hexdigest()
    if have != L.EXPECTED_SHA256:
        raise W.Refused(f"cluster2_constants.py sha256 {have} does not match the recorded {L.EXPECTED_SHA256} "
                        "(constants are never edited in place: dated design addendum + new version)")
    if K.VERSION != L.VERSION:
        raise W.Refused(f"cluster2_constants.py VERSION {K.VERSION} != lock VERSION {L.VERSION}")
    K.SHA256 = have
    return K


class Progress:
    """Counts only on stdout: a line per stage and at most once a minute inside one."""

    def __init__(self):
        self.t0 = self.last = time.time()

    def say(self, msg):
        print(f"[{time.time() - self.t0:7.0f} s] {msg}", flush=True)
        self.last = time.time()

    def tick(self, msg_fn):
        if time.time() - self.last >= 60:
            self.say(msg_fn())


class Stamp:
    """Stamp of a candidate table: wave constants + cluster2 constants. It differs from every wave program's stamp,
    so read_cols(path, C) in a wave program refuses a candidate table."""

    def __init__(self, C, K):
        self.STAMP = {"constants_version": C.VERSION, "constants_sha256": C.SHA256, "cluster2_version": K.VERSION,
                      "cluster2_sha256": K.SHA256, "candidate": True}


def rng_of(K, stream, i=0):
    return np.random.default_rng([K.SEED, stream, i])


# ---------------------------------------------------------------- reading a month of the first-seen index
def read_month(src, month, C, K, prog):
    """-> dict: us (sub hashes, sorted), accounts, adays (per sub), name_of, E (entering subs, name order), S (small
    subs, name order), X (accounts used x entering subs, csr float64 of ones), files. Same sub rules as version 1."""
    W.check_month(C, month)
    t_m0, t_m1 = W.month_bounds(month)
    W.check_span(C, t_m0, t_m1, f"month {month}")
    man = json.load(open(os.path.join(src, "manifest.json")))
    if not all(man.get("complete_kinds", {}).values()) or len(man.get("complete_kinds", {})) < 2:
        raise W.Refused(f"first-seen index for {month} is not complete (posts and comments)")
    names = W.read_subs_tsv(os.path.join(src, "firstseen", "subs.tsv.zst"))
    files = [os.path.join(src, "firstseen", f"b{k:02d}.fsx.zst") for k in range(64)]
    parts_s, parts_a, parts_d = [], [], []
    for i, f in enumerate(files):
        a, s, ta, _ = W.read_fsx(f)
        keep = (ta >= t_m0) & (ta < t_m1)
        a, s = a[keep], s[keep]
        brk = np.ones(len(a), bool); brk[1:] = (a[1:] != a[:-1]) | (s[1:] != s[:-1])   # rows sorted by (a, s, t0)
        u, c = np.unique(s[brk], return_counts=True); parts_s.append(u); parts_a.append(c)
        u2, c2 = np.unique(s, return_counts=True); parts_d.append((u2, c2))
        prog.tick(lambda: f"{month} pass 1 (accounts per sub): {i + 1}/64 files")
    us, inv = np.unique(np.concatenate(parts_s), return_inverse=True)
    accounts = np.bincount(inv, weights=np.concatenate(parts_a)).astype(np.int64)
    ud, invd = np.unique(np.concatenate([p[0] for p in parts_d]), return_inverse=True)
    adays = np.bincount(invd, weights=np.concatenate([p[1] for p in parts_d])).astype(np.int64)
    if not np.array_equal(us, ud):
        raise W.Refused("first-seen index: sub lists of the two counts differ")
    name_of = np.array([names.get(int(h), f"?{int(h):016x}") for h in us])
    ent = accounts >= K.ENTER_MIN_ACCOUNTS
    sml = (accounts >= K.ATTACH_MIN_ACCOUNTS) & ~ent
    E = np.flatnonzero(ent)[np.argsort(name_of[ent], kind="stable")]       # entering subs in name order (as v1)
    S = np.flatnonzero(sml)[np.argsort(name_of[sml], kind="stable")]
    n = len(E)
    if n <= max(K.DIMS + 1, K.FINE_K):
        raise W.Refused(f"only {n} subs enter clustering; the method needs more than {max(K.DIMS + 1, K.FINE_K)}")
    eidx = np.full(len(us), -1, np.int64); eidx[E] = np.arange(n)
    prog.say(f"{month}: {len(us):,} subs; {n:,} enter; {len(S):,} may attach")
    # pass 2: the accounts used and their entering subs
    idx_parts, cnt_parts = [], []
    seen = np.zeros(4, np.int64)                      # accounts with 0, 1, 2..max, > max entering subs
    for i, f in enumerate(files):
        a, s, ta, _ = W.read_fsx(f)
        keep = (ta >= t_m0) & (ta < t_m1)
        a, s = a[keep], s[keep]
        brk = np.ones(len(a), bool); brk[1:] = (a[1:] != a[:-1]) | (s[1:] != s[:-1])
        a, s = a[brk], s[brk]                         # one row per (account, sub)
        n_all = len(np.unique(a))
        ei = eidx[np.searchsorted(us, s)]
        m = ei >= 0
        a, ei = a[m], ei[m]
        st = np.ones(len(a), bool); st[1:] = a[1:] != a[:-1]
        k = np.diff(np.append(np.flatnonzero(st), len(a)))                 # entering subs per account
        ok = (k >= K.ACCOUNT_MIN_SUBS) & (k <= K.ACCOUNT_MAX_SUBS)
        idx_parts.append(ei[np.repeat(ok, k)].astype(np.int32)); cnt_parts.append(k[ok].astype(np.int64))
        seen += np.array([n_all - len(k), int((k < K.ACCOUNT_MIN_SUBS).sum()), int(ok.sum()), int((k > K.ACCOUNT_MAX_SUBS).sum())])
        prog.tick(lambda: f"{month} pass 2 (accounts used): {i + 1}/64 files")
    indices = np.concatenate(idx_parts); del idx_parts
    counts = np.concatenate(cnt_parts)
    indptr = np.concatenate([[0], np.cumsum(counts)]).astype(np.int64)
    X = sparse.csr_matrix((np.ones(len(indices), np.float64), indices, indptr), shape=(len(counts), n))
    prog.say(f"{month}: {len(counts):,} accounts used, {len(indices):,} (account, sub) pairs; left out: "
             f"{int(seen[0]):,} in no entering sub, {int(seen[1]):,} in one, {int(seen[3]):,} in more than {K.ACCOUNT_MAX_SUBS}")
    return {"us": us, "accounts": accounts, "adays": adays, "name_of": name_of, "E": E, "S": S, "X": X, "files": files,
            "bounds": (t_m0, t_m1), "left_out": [int(x) for x in seen], "salt_check": man.get("salt_check")}


# ---------------------------------------------------------------- sub vectors
def likeness_operator(X):
    """-> (matvec for L = (R + tau)^-1/2 C (R + tau)^-1/2, r, tau), C = X'X with the diagonal removed."""
    k = np.diff(X.indptr).astype(np.float64)
    nacc = np.asarray(X.sum(axis=0)).ravel()                              # accounts used per sub (diagonal of X'X)
    r = X.T @ (k - 1.0)                                                   # row sums of C
    tau = float(r.mean())
    w = 1.0 / np.sqrt(r + tau) if tau > 0 else np.zeros(len(r))
    XT = X.T                                                              # csc view of the same arrays, no copy

    def matvec(v):
        y = w * np.asarray(v, np.float64).ravel()
        return w * (XT @ (X @ y) - nacc * y)
    return matvec, r, tau


def embed(X, K, prog, what):
    """-> (U: unit sub vectors n x DIMS (zero rows where a sub has no vector), has, eigenvalues, tau, matvecs)."""
    n = X.shape[1]
    mv, r, tau = likeness_operator(X)
    calls = [0]

    def counted(v):
        calls[0] += 1
        prog.tick(lambda: f"{what}: eigenvectors, {calls[0]:,} matrix products so far")
        return mv(v)
    v0 = rng_of(K, K.STREAM_EIG).standard_normal(n)
    try:
        vals, vecs = eigsh(LinearOperator((n, n), matvec=counted, dtype=np.float64), k=K.DIMS, which="LA", v0=v0,
                           tol=K.EIG_TOL, ncv=min(K.EIG_NCV, n), maxiter=K.EIG_MAXITER)
    except ArpackError as e:                          # includes ArpackNoConvergence: no partial result
        raise W.Refused(f"{what}: eigenvectors did not converge ({type(e).__name__}); no table is written")
    o = np.argsort(-vals, kind="stable")
    vals, vecs = vals[o], vecs[:, o]
    big = np.argmax(np.abs(vecs), axis=0)                                  # sign: largest entry positive
    vecs = vecs * np.where(vecs[big, np.arange(vecs.shape[1])] < 0, -1.0, 1.0)
    vecs = vecs * np.sqrt(np.clip(vals, 0.0, None))[None, :]              # weight each direction by sqrt(eigenvalue)
    norm = np.sqrt((vecs * vecs).sum(axis=1))
    has = (r > 0) & (norm > 0)
    U = np.zeros_like(vecs)
    U[has] = vecs[has] / norm[has, None]
    prog.say(f"{what}: {K.DIMS} eigenvectors in {calls[0]:,} matrix products; {int(has.sum()):,} of {n:,} subs have a vector")
    return U, has, vals, tau, calls[0]


# ---------------------------------------------------------------- spherical k-means
def skmeans(U, k, K, stream, restarts, weights=None, prog=None, what=""):
    """Spherical k-means on unit rows U (m x d). -> (labels 0..k-1, centres k x d, objective, restart kept).
    Deterministic: default_rng([SEED, stream, restart]); the restart with the lowest objective, the lower on a tie."""
    m = len(U)
    if m < k:
        raise W.Refused(f"{what}: {m} points for {k} clusters")
    w = np.ones(m) if weights is None else np.asarray(weights, np.float64)
    best = None
    for r in range(restarts):
        rng = rng_of(K, stream, r)
        # k-means++ start
        first = int(rng.choice(m, p=w / w.sum()))
        chosen = [first]
        d = np.clip(1.0 - U @ U[first], 0.0, None)
        for _ in range(1, k):
            p = w * d
            p[chosen] = 0.0
            tot = p.sum()
            if tot > 0:
                j = int(rng.choice(m, p=p / tot))
            else:                                     # fewer distinct points than centres: lowest unused index
                free = np.ones(m, bool); free[chosen] = False
                j = int(np.flatnonzero(free)[0])
            chosen.append(j)
            d = np.minimum(d, np.clip(1.0 - U @ U[j], 0.0, None))
        cen = U[chosen].copy()
        lab = None
        for it in range(K.KM_MAX_ITER):
            sim = U @ cen.T
            new = np.argmax(sim, axis=1)
            own = sim[np.arange(m), new]
            # empty clusters take the point farthest from its own centre (lowest index on a tie)
            cnt = np.bincount(new, minlength=k)
            if (cnt == 0).any():
                dist = 1.0 - own
                taken = np.zeros(m, bool)
                for c in np.flatnonzero(cnt == 0).tolist():
                    cand = np.where(taken | (cnt[new] <= 1), -np.inf, dist)
                    j = int(np.argmax(cand))
                    cnt[new[j]] -= 1; new[j] = c; cnt[c] += 1; taken[j] = True
                    own[j] = 1.0
            if lab is not None and np.array_equal(new, lab):
                break
            lab = new
            ind = sparse.csr_matrix((w, (lab, np.arange(m))), shape=(k, m))
            cen = ind @ U
            nrm = np.sqrt((cen * cen).sum(axis=1))
            cen = cen / np.where(nrm > 0, nrm, 1.0)[:, None]
            if prog is not None:
                prog.tick(lambda: f"{what}: k-means restart {r + 1}/{restarts}, iteration {it + 1}")
        obj = float((w * (1.0 - (U * cen[lab]).sum(axis=1))).sum())
        if best is None or obj < best[2]:
            best = (lab.copy(), cen.copy(), obj, r)
    return best


def renumber(lab):
    """Cluster numbers 0.. ordered by each cluster's first member (the rows are subs in name order)."""
    _, first = np.unique(lab, return_index=True)
    order = np.argsort(first)
    new_of = np.empty(len(order), np.int64)
    new_of[np.unique(lab)[order]] = np.arange(len(order))
    return new_of[lab], new_of


def cluster_subs(U, has, K, prog, what):
    """-> (fine labels over all entering subs, -1 where no vector; coarse labels likewise; centres; objectives)."""
    idx = np.flatnonzero(has)
    lab, cen, obj, kept = skmeans(U[idx], K.FINE_K, K, K.STREAM_KM_FINE, K.KM_RESTARTS, prog=prog, what=what + " fine")
    lab, new_of = renumber(lab)
    cen2 = np.empty_like(cen); cen2[new_of] = cen
    sizes = np.bincount(lab, minlength=K.FINE_K)
    clab, _, cobj, ckept = skmeans(cen2, K.COARSE_K, K, K.STREAM_KM_COARSE, K.KM_COARSE_RESTARTS, weights=sizes, what=what + " coarse")
    coarse_sub, cnew = renumber(clab[lab])                               # numbered by first sub in name order
    fine = np.full(len(U), -1, np.int64); fine[idx] = lab
    coarse = np.full(len(U), -1, np.int64); coarse[idx] = coarse_sub
    return fine, coarse, cen2, {"fine_objective": obj, "fine_restart_kept": kept, "coarse_objective": cobj,
                                "coarse_restart_kept": ckept}


# ---------------------------------------------------------------- scores
def silhouette(U, lab, chunk=2000):
    """Mean cosine silhouette of unit rows U with labels lab (any integers). A point alone in its cluster scores 0;
    fewer than 2 clusters scores 0."""
    _, lab = np.unique(lab, return_inverse=True)
    k = int(lab.max()) + 1 if len(lab) else 0
    if k < 2:
        return 0.0
    m = len(U)
    cnt = np.bincount(lab, minlength=k).astype(np.float64)
    onehot = sparse.csr_matrix((np.ones(m), (np.arange(m), lab)), shape=(m, k))
    tot = 0.0
    for lo in range(0, m, chunk):
        hi = min(lo + chunk, m)
        simsum = np.asarray((onehot.T @ (U @ U[lo:hi].T)).T)              # (hi-lo) x k: sum of cosines to each cluster
        dsum = cnt[None, :] - simsum                                       # sum of (1 - cosine)
        own = lab[lo:hi]
        rows = np.arange(hi - lo)
        a = dsum[rows, own] / np.maximum(cnt[own] - 1.0, 1.0)
        other = dsum / cnt[None, :]
        other[rows, own] = np.inf
        b = other.min(axis=1)
        den = np.maximum(a, b)
        s = np.where((cnt[own] > 1) & (den > 0), (b - a) / np.where(den > 0, den, 1.0), 0.0)
        tot += float(s.sum())
    return tot / m


def adjusted_rand(a, b):
    """Adjusted Rand index of two labelings of the same items (Hubert & Arabie 1985). 1.0 when both are one cluster."""
    a = np.unique(np.asarray(a), return_inverse=True)[1].astype(np.int64)
    b = np.unique(np.asarray(b), return_inverse=True)[1].astype(np.int64)
    n = len(a)
    if n < 2:
        return 1.0
    c2 = lambda x: (x * (x - 1.0) / 2.0).sum()                            # noqa: E731
    nij = np.unique(a * (int(b.max()) + 1) + b, return_counts=True)[1].astype(np.float64)
    sa = c2(np.bincount(a).astype(np.float64)); sb = c2(np.bincount(b).astype(np.float64))
    exp = sa * sb / (n * (n - 1.0) / 2.0)
    mx = (sa + sb) / 2.0
    return 1.0 if mx == exp else float((c2(nij) - exp) / (mx - exp))


# ---------------------------------------------------------------- small subs (the version 1 rule, unchanged)
def attach_small(M, fine, coarse, prog):
    """-> (fine, coarse) for the small subs S: the cluster of the entering sub with the highest cosine of account-day
    vectors over all accounts (shared account-days / sqrt of the two subs' account-days); lowest index on a tie;
    -1 when no account-day is shared with a clustered entering sub."""
    us, E, S, adays = M["us"], M["E"], M["S"], M["adays"]
    n, ns = len(E), len(S)
    t_m0, t_m1 = M["bounds"]
    eidx = np.full(len(us), -1, np.int64); eidx[E] = np.arange(n)
    sidx = np.full(len(us), -1, np.int64); sidx[S] = np.arange(ns)
    CS = sparse.csr_matrix((ns, n), dtype=np.float64)
    for i, f in enumerate(M["files"]):
        a, s, ta, _ = W.read_fsx(f)
        keep = (ta >= t_m0) & (ta < t_m1)
        a, s, day = a[keep], s[keep], (ta[keep] // DAY).astype(np.int64)
        kk = np.searchsorted(us, s)
        ei, si = eidx[kk], sidx[kk]
        o = np.lexsort((day, a))
        a, day, ei, si = a[o], day[o], ei[o], si[o]
        g = np.ones(len(a), bool); g[1:] = (a[1:] != a[:-1]) | (day[1:] != day[:-1])
        gid = np.cumsum(g) - 1
        ng = int(gid[-1]) + 1 if len(gid) else 0
        me, ms = ei >= 0, si >= 0
        if ms.any() and me.any():
            Xe = sparse.csr_matrix((np.ones(int(me.sum())), (gid[me], ei[me])), shape=(ng, n))
            Xs = sparse.csr_matrix((np.ones(int(ms.sum())), (gid[ms], si[ms])), shape=(ng, ns))
            CS = CS + (Xs.T @ Xe).tocsr()
        prog.tick(lambda: f"small subs: shared account-days, {i + 1}/64 files")
    CS = CS.tocsr()
    normE, normS = adays[E].astype(np.float64), adays[S].astype(np.float64)
    att_f = np.full(ns, -1, np.int64); att_c = np.full(ns, -1, np.int64)
    for r in range(ns):
        lo, hi = CS.indptr[r], CS.indptr[r + 1]
        cols = CS.indices[lo:hi]
        ok = fine[cols] >= 0                              # only entering subs that have a cluster
        if not ok.any():
            continue
        cols = cols[ok]; vals = CS.data[lo:hi][ok] / np.sqrt(normS[r] * normE[cols])
        j = int(cols[vals == vals.max()].min())
        att_f[r], att_c[r] = fine[j], coarse[j]
    return att_f, att_c


# ---------------------------------------------------------------- face-check sheet (A5)
def face_items(K, version, names, accounts, lab, stream_i):
    """Seeded draws of A5_DRAWS subs among those with a cluster; one item per distinct cluster drawn.
    -> list of {version, cluster, draws, shown (names, alphabetical)}."""
    pool = np.flatnonzero(lab >= 0)
    rng = rng_of(K, K.STREAM_FACE, stream_i)
    drawn = rng.choice(pool, size=min(K.A5_DRAWS, len(pool)), replace=False)
    out = []
    for c in sorted(set(int(lab[j]) for j in drawn)):
        mem = np.flatnonzero(lab == c)
        order = mem[np.lexsort((names[mem], -accounts[mem]))]             # largest first, name on a tie
        if len(order) <= K.A5_TOP + K.A5_RANDOM:
            show = order
        else:
            rest = order[K.A5_TOP:]
            pick = rng_of(K, K.STREAM_FACE, 1000 * (stream_i + 1) + c).choice(len(rest), size=K.A5_RANDOM, replace=False)
            show = np.concatenate([order[:K.A5_TOP], rest[np.sort(pick)]])
        out.append({"version": version, "cluster": c + 1, "draws": int((lab[drawn] == c).sum()),
                    "shown": sorted(str(x) for x in names[show])})
    return out


def write_face_sheet(K, out, items):
    order = rng_of(K, K.STREAM_FACE, 99).permutation(len(items))
    lines = ["Face check. For each item, answer yes or no: do these subreddits look like ONE recognisable audience",
             "(one community of interest, language, region, fandom or topic)? A mixed bag is 'no'.",
             "Answer one line per item, exactly: <item number> yes   or   <item number> no", ""]
    key = {}
    for pos, i in enumerate(order.tolist(), 1):
        lines.append(f"{pos:02d}: " + ", ".join(items[i]["shown"]))
        key[f"{pos:02d}"] = {k: items[i][k] for k in ("version", "cluster", "draws")}
    with open(os.path.join(out, "a5_sheet.txt"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(os.path.join(out, "a5_key_DO_NOT_OPEN.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"items": key, "draws_per_version": K.A5_DRAWS}, fh, indent=1, sort_keys=True)


# ---------------------------------------------------------------- main
def main(argv):
    if len(argv) != 4:
        sys.exit("usage: python -I wv_clusters2.py FIRSTSEEN_BUILD_DIR FIRSTSEEN_STABILITY_DIR V1_CLUSTERS_DIR OUT_DIR")
    src, src_stab, v1dir, out = argv
    C = W.load_constants()
    K = load_constants2()
    if K.BUILD_MONTH != C.CLUSTER_MONTH:
        raise W.Refused(f"cluster2 BUILD_MONTH {K.BUILD_MONTH} is not the wave constants' CLUSTER_MONTH {C.CLUSTER_MONTH}")
    if os.path.exists(os.path.join(out, "clusters.npz.zst")) or os.path.exists(os.path.join(out, "FROZEN.sha256")):
        raise W.Refused(f"{out} already holds a cluster table; it is never rebuilt or overwritten")
    prog = Progress()
    t0 = time.time()
    v1tab, v1meta = wv_clusters.load_frozen(C, v1dir)
    prog.say("1/8 reading the build month")
    M = read_month(src, K.BUILD_MONTH, C, K, prog)
    X, E, n = M["X"], M["E"], len(M["E"])
    names, accs = M["name_of"][E], M["accounts"][E]

    prog.say("2/8 sub vectors and clusters (build month, all accounts used)")
    U, has, eigvals, tau, mvs = embed(X, K, prog, "build")
    fine, coarse, centres, kminfo = cluster_subs(U, has, K, prog, "build")
    nvec = int(has.sum())
    sizes = np.bincount(fine[has], minlength=K.FINE_K)

    # ---- A1 balance
    num, den = K.A1_MAX_LARGEST_SHARE
    a1 = {"largest_fine_cluster": int(sizes.max()), "subs_with_vector": nvec, "share": float(sizes.max() / nvec),
          "pass_line": f"at most {num}/{den}", "pass": bool(int(sizes.max()) * den <= num * nvec)}

    # ---- A2 separation, against version 1 on the same sample and vectors
    prog.say("3/8 check A2 (silhouette) and the cluster-count scan")
    v1c = v1tab["role"] == "clustered"
    v1_fine_of = dict(zip(v1tab["sub_hash"][v1c].tolist(), v1tab["fine"][v1c].tolist()))
    v1lab = np.array([v1_fine_of.get(int(h), -1) for h in M["us"][E]], np.int64)
    pool = np.flatnonzero(has & (v1lab >= 0))
    samp = np.sort(rng_of(K, K.STREAM_SIL_SAMPLE).choice(pool, size=min(K.A2_SAMPLE, len(pool)), replace=False))
    sil2, sil1 = silhouette(U[samp], fine[samp]), silhouette(U[samp], v1lab[samp])
    a2 = {"sample": int(len(samp)), "silhouette_v2": sil2, "silhouette_v1_same_vectors": sil1,
          "subs_entering_not_in_v1": int((has & (v1lab < 0)).sum()),
          "pass_line": f"at least {K.A2_MIN_SILHOUETTE} and above version 1", "pass": bool(sil2 >= K.A2_MIN_SILHOUETTE and sil2 > sil1)}
    kscan = {}
    idx = np.flatnonzero(has)
    pos_in_idx = np.searchsorted(idx, samp)
    for kk in K.KSCAN:
        lab_k = skmeans(U[idx], kk, K, K.STREAM_KSCAN, K.KSCAN_RESTARTS, prog=prog, what=f"scan k={kk}")[0]
        kscan[str(kk)] = round(silhouette(U[samp], lab_k[pos_in_idx]), 6)
        prog.say(f"scan: {kk} clusters, silhouette {kscan[str(kk)]:.4f} (reported only)")

    # ---- A3 split-half stability
    prog.say("4/8 check A3 (two halves of the accounts)")
    perm = rng_of(K, K.STREAM_HALVES).permutation(X.shape[0])
    half = X.shape[0] // 2
    halves = []
    for h, rows in enumerate((np.sort(perm[:half]), np.sort(perm[half:]))):
        Xh = X[rows]
        Uh, hash_, _, _, _ = embed(Xh, K, prog, f"half {h + 1}")
        fh_, _, _, _ = cluster_subs(Uh, hash_, K, prog, f"half {h + 1}")
        halves.append((fh_, hash_, int(Xh.shape[0])))
        del Xh, Uh
    both = halves[0][1] & halves[1][1]
    ari3 = adjusted_rand(halves[0][0][both], halves[1][0][both])
    a3 = {"accounts_per_half": [halves[0][2], halves[1][2]], "subs_compared": int(both.sum()), "ari": ari3,
          "pass_line": f"at least {K.A3_MIN_ARI}", "pass": bool(ari3 >= K.A3_MIN_ARI)}
    del halves

    # ---- small subs (needs nothing from X)
    del X; M["X"] = None
    prog.say("5/8 small subs attach (version 1 rule)")
    att_f, att_c = attach_small(M, fine, coarse, prog)

    # ---- A4 month stability
    prog.say("6/8 check A4 (rebuilt on the stability month)")
    M2 = read_month(src_stab, K.STABILITY_MONTH, C, K, prog)
    U2, has2, _, _, _ = embed(M2["X"], K, prog, "stability month")
    fine2, _, _, _ = cluster_subs(U2, has2, K, prog, "stability month")
    h1, h2 = M["us"][E][has], M2["us"][M2["E"]][has2]
    common, i1, i2 = np.intersect1d(h1, h2, return_indices=True)
    ari4 = adjusted_rand(fine[has][i1], fine2[has2][i2])
    a4 = {"month": K.STABILITY_MONTH, "subs_entering": int(len(M2["E"])), "subs_compared": int(len(common)), "ari": ari4,
          "pass_line": f"at least {K.A4_MIN_ARI}", "pass": bool(ari4 >= K.A4_MIN_ARI)}
    del M2, U2

    # ---- table (same columns as version 1), candidate stamp
    prog.say("7/8 writing the candidate table")
    S = M["S"]
    ns = len(S)
    os.makedirs(out, exist_ok=True)
    stamp = Stamp(C, K)
    role = np.concatenate([np.where(has, "clustered", "unclustered"), np.where(att_f >= 0, "attached", "unclustered")])
    tab = {"sub_hash": np.concatenate([M["us"][E], M["us"][S]]).astype("<u8"),
           "name": np.concatenate([names, M["name_of"][S]]),
           "accounts": np.concatenate([accs, M["accounts"][S]]),
           "account_days": np.concatenate([M["adays"][E], M["adays"][S]]),
           "role": role,
           "fine": np.concatenate([fine + 1, att_f + 1]).astype(np.int32),          # 0 = no cluster
           "coarse": np.concatenate([coarse + 1, att_c + 1]).astype(np.int32)}
    tp = os.path.join(out, "clusters.npz.zst")
    W.write_cols(tp, tab, stamp)
    h = W.file_sha256(tp)
    np.save(os.path.join(out, "vectors.npy"), U.astype(np.float32))
    code_sha = W.file_sha256(os.path.abspath(__file__))
    meta = {"status": "candidate; not adopted; no wave program reads this table", "month": K.BUILD_MONTH,
            "subs_total": int(len(M["us"])), "subs_entering": n, "subs_entering_without_vector": int(n - nvec),
            "subs_attached": int((att_f >= 0).sum()), "subs_30_199_unclustered": int((att_f < 0).sum()),
            "subs_under_30": int((M["accounts"] < K.ATTACH_MIN_ACCOUNTS).sum()),
            "accounts_used": int(a3["accounts_per_half"][0] + a3["accounts_per_half"][1]), "accounts_left_out": M["left_out"],
            "fine_k": K.FINE_K, "coarse_k": K.COARSE_K, "fine_sizes": sizes.tolist(),
            "coarse_sizes": np.bincount(coarse[has], minlength=K.COARSE_K).tolist(), "kmeans": kminfo, "tau": tau,
            "eigen_matrix_products": mvs, "seed": K.SEED, "table_sha256": h, "code_sha256": code_sha,
            "v1_table_sha256": v1meta["table_sha256"], "input_manifest_salt_check": M["salt_check"],
            "seconds": round(time.time() - t0),
            "note": "cluster numbers are neutral; plain-language names may be added later without changing membership"}
    W.save_json(os.path.join(out, "clusters.json"), meta, stamp)
    with open(os.path.join(out, "FROZEN.sha256"), "w") as fh:
        fh.write(f"{h}  clusters.npz.zst\n")

    # ---- A5 sheet and the acceptance record
    prog.say("8/8 face-check sheet and acceptance record")
    v1E = np.flatnonzero(v1c)
    items = face_items(K, "v2", names, accs, fine, 0) + \
        face_items(K, "v1", v1tab["name"][v1E], v1tab["accounts"][v1E].astype(np.int64), v1tab["fine"][v1E].astype(np.int64) - 1, 1)
    write_face_sheet(K, out, items)
    acc = {"A1_balance": a1, "A2_separation": a2, "A3_split_half": a3, "A4_month": a4,
           "A5_face_check": {"status": "sheet written; rated afterwards and scored by wv_clusters2_a5.py",
                             "items": len(items), "pass_line": f"version 2 minus version 1 at least {K.A5_MIN_MARGIN_POINTS} points, both raters"},
           "A1_to_A4_all_pass": bool(a1["pass"] and a2["pass"] and a3["pass"] and a4["pass"]),
           "reported_only_silhouette_by_cluster_count": kscan, "eigenvalues": [round(float(x), 8) for x in eigvals],
           "table_sha256": h, "code_sha256": code_sha, "seconds": round(time.time() - t0)}
    W.save_json(os.path.join(out, "acceptance.json"), acc, stamp)
    prog.say("done")
    print(f"clusters2: {nvec:,} subs in {K.FINE_K} fine clusters (largest {a1['share']:.1%}); A1 {'pass' if a1['pass'] else 'FAIL'}, "
          f"A2 {'pass' if a2['pass'] else 'FAIL'} ({sil2:.4f} vs v1 {sil1:.4f}), A3 {'pass' if a3['pass'] else 'FAIL'} ({ari3:.3f}), "
          f"A4 {'pass' if a4['pass'] else 'FAIL'} ({ari4:.3f}); table sha256 {h}; {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main(sys.argv[1:])
