"""Wave attribution, server step 2 of 4 (design 9.6 and 7.1): new-to-sub, arrivals, hourly outsider counts. Dec 1 2026.

  python -I wv_outsiders.py WORK_DIR FIRSTSEEN_PREV_DIR FIRSTSEEN_CUR_DIR MONTH

FIRSTSEEN_*_DIR = firstseen.py output of the month before (April for May) and of the month itself. Their salt_check
must equal the pass's (same study salt), or the step refuses. One author bucket at a time (64; RAM about 1.5 GB at
May 2026 volume):
  new to sub  a comment by account a in sub S at time t is "new to sub" when the first-seen index has no row (a, S)
              with t0 < t and t1 >= t - 28 days (firstseen.py's exact query; both months searched)
  arrival     an account's first comment in a thread, the account being new to the sub at that moment
  outsider    a comment by an account new to the sub; distinct outsider accounts per (sub, UTC hour) are counted for
              every sub with >= 1,000 comments in the month (dense table, hours of the month)
  fsl         the account's first row anywhere in the two index months is at or after the arrival's look-back start
Writes WORK_DIR/arr/bNN.npz.zst (arrivals: t, a, s, th, fsl), oc/bNN.npz.zst (every outsider comment: t, a, s, th),
fp/bNN.npz.zst (items per account and sub: a, s, n),
oa.npz.zst (eligible subs and their hourly distinct outsider accounts), outsiders.json. Deletes ab/ when done.
"""
import json, os, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wvcommon as W  # noqa: E402
from wv_stage import AB  # noqa: E402


def check_index(C, d, month, want_salt, what):
    man = json.load(open(os.path.join(d, "manifest.json")))
    if man.get("salt_check") != want_salt:
        raise W.Refused(f"{what} first-seen index has another salt_check than the pass (hashes would not match)")
    ck = man.get("complete_kinds", {})
    if not (ck.get("posts") and ck.get("comments")):
        raise W.Refused(f"{what} first-seen index is incomplete: {ck}")
    m0, m1 = W.month_bounds(month)
    a, s, t0, t1 = W.read_fsx(os.path.join(d, "firstseen", "b00.fsx.zst"))
    if len(t0) and (int(t0.min()) < m0 - 86400 or int(t1.max()) >= m1 + 86400):
        raise W.Refused(f"{what} first-seen index rows are not from {month}")
    return man


def new_to_sub(C, ia, is_, it0, it1, a, s, t):
    """Vectorised first-seen query. Index arrays sorted any way; returns bool array for the query rows."""
    A = np.concatenate([ia, a]); S = np.concatenate([is_, s])
    o = np.lexsort((S, A))
    g = np.ones(len(A), bool); g[1:] = (A[o][1:] != A[o][:-1]) | (S[o][1:] != S[o][:-1])
    pid = np.empty(len(A), np.int64); pid[o] = np.cumsum(g) - 1
    pi, pq = pid[:len(ia)], pid[len(ia):]
    key = (pi.astype(np.uint64) << np.uint64(32)) | it0.astype(np.uint64)
    ko = np.argsort(key, kind="stable"); key = key[ko]; t1s = it1[ko].astype(np.int64)
    q = (pq.astype(np.uint64) << np.uint64(32)) | t.astype(np.uint64)
    j = np.searchsorted(key, q, side="left") - 1
    jj = np.maximum(j, 0)
    same = (j >= 0) & ((key[jj] >> np.uint64(32)) == pq.astype(np.uint64))
    active = same & (t1s[jj] >= t.astype(np.int64) - C.LOOKBACK_S)
    return ~active


def main(argv):
    if len(argv) != 4:
        sys.exit("usage: python -I wv_outsiders.py WORK_DIR FIRSTSEEN_PREV_DIR FIRSTSEEN_CUR_DIR MONTH")
    work, fs_prev, fs_cur, month = argv
    C = W.load_constants()
    W.check_month(C, month)
    m0, m1 = W.month_bounds(month)
    pm = W.prev_month(month)
    st = W.load_json(os.path.join(work, "stage.json"), C)
    if st["month"] != month:
        raise W.Refused(f"stage is for {st['month']}")
    salt = st["pass_salt_check"]
    check_index(C, fs_cur, month, salt, "this month's")
    check_index(C, fs_prev, pm, salt, "previous month's")
    # all 64 author buckets must be there (wv_stage.py makes every one); they are deleted only after every output is
    # saved, so a crash leaves them in place and a rerun of this step alone is safe (review finding 5, Dec 2 2026)
    missing = [k for k in range(64) if not os.path.exists(os.path.join(work, "ab", f"b{k:02d}.bin"))]
    if missing:
        raise W.Refused(f"{len(missing)} author buckets missing (first b{missing[0]:02d}); rerun wv_stage.py first")
    t0 = time.time()
    F = C.FLAGS
    subs = W.read_cols(os.path.join(work, "subs.npz.zst"), C)
    el = subs["s"][subs["comments"] >= C.MIN_SUB_COMMENTS]          # sorted (np.unique)
    nh = (m1 - m0) // 3600
    OA = np.zeros((len(el), nh), np.int32)
    for d in ("arr", "fp", "oc"):
        os.makedirs(os.path.join(work, d), exist_ok=True)
    tot = {"rows": 0, "comments": 0, "outsider_comments": 0, "arrivals": 0, "accounts": 0}
    for k in range(64):
        p = os.path.join(work, "ab", f"b{k:02d}.bin")
        r = np.fromfile(p, AB)
        ia, is_, it0, it1 = [], [], [], []
        for d in (fs_prev, fs_cur):
            a_, s_, t0_, t1_ = W.read_fsx(os.path.join(d, "firstseen", f"b{k:02d}.fsx.zst"))
            ia.append(a_); is_.append(s_); it0.append(t0_); it1.append(t1_)
        ia, is_, it0, it1 = (np.concatenate(x) for x in (ia, is_, it0, it1))
        a, s, t, th, fl = r["a"], r["s"], r["t"].astype(np.int64), r["th"], r["fl"]
        is_c = (fl & F["post"]) == 0
        new = new_to_sub(C, ia, is_, it0, it1, a, s, t)
        # account's first index row (both months)
        ua, inv = np.unique(np.concatenate([ia, a]), return_inverse=True)
        first = np.full(len(ua), np.iinfo(np.int64).max)
        np.minimum.at(first, inv[:len(ia)], it0.astype(np.int64))
        first_row = first[inv[len(ia):]]
        fsl = first_row >= t - C.LOOKBACK_S
        # footprint: items per (a, s) in the month
        inm = (t >= m0) & (t < m1)
        o = np.lexsort((s[inm], a[inm]))
        fa, fs_ = a[inm][o], s[inm][o]
        g = np.ones(len(fa), bool); g[1:] = (fa[1:] != fa[:-1]) | (fs_[1:] != fs_[:-1])
        idx = np.flatnonzero(g)
        W.write_cols(os.path.join(work, "fp", f"b{k:02d}.npz.zst"),
                     {"a": fa[idx], "s": fs_[idx], "n": np.diff(np.append(idx, len(fa))).astype(np.int32)}, C, level=3)
        # arrivals: first comment per (a, th), kept when new to the sub then
        c = np.flatnonzero(is_c & inm)
        o = c[np.lexsort((t[c], th[c], a[c]))]
        g = np.ones(len(o), bool); g[1:] = (a[o][1:] != a[o][:-1]) | (th[o][1:] != th[o][:-1])
        first_c = o[g]
        arr = first_c[new[first_c]]
        W.write_cols(os.path.join(work, "arr", f"b{k:02d}.npz.zst"),
                     {"t": t[arr].astype("<u4"), "a": a[arr], "s": s[arr], "th": th[arr], "fsl": fsl[arr]}, C, level=3)
        # every outsider comment (for the thread-level burst start t0, constants v2)
        oc = c[new[c]]
        W.write_cols(os.path.join(work, "oc", f"b{k:02d}.npz.zst"),
                     {"t": t[oc].astype("<u4"), "a": a[oc], "s": s[oc], "th": th[oc]}, C, level=3)
        # hourly distinct outsider accounts, eligible subs
        si = np.searchsorted(el, s[oc]); si = np.minimum(si, max(len(el) - 1, 0))
        m = (len(el) > 0) & (el[si] == s[oc]) if len(el) else np.zeros(len(oc), bool)
        oc, si = oc[m], si[m]
        h = (t[oc] - m0) // 3600
        cellk = si.astype(np.int64) * nh + h
        aa = a[oc]
        o = np.lexsort((aa, cellk))
        g = np.ones(len(o), bool); g[1:] = (cellk[o][1:] != cellk[o][:-1]) | (aa[o][1:] != aa[o][:-1])
        OA.reshape(-1)[:] += np.bincount(cellk[o][g], minlength=OA.size).astype(np.int32)
        tot["rows"] += len(r); tot["comments"] += len(c); tot["outsider_comments"] += int(new[c].sum())
        tot["arrivals"] += len(arr); tot["accounts"] += int(len(np.unique(a)))
        del r, ia, is_, it0, it1
        if k % 8 == 7:
            print(f"bucket {k + 1}/64, {time.time() - t0:.0f} s", flush=True)
    W.write_cols(os.path.join(work, "oa.npz.zst"), {"s": el, "oa": OA, "comments": subs["comments"][subs["comments"] >= C.MIN_SUB_COMMENTS]}, C)
    W.save_json(os.path.join(work, "outsiders.json"), dict(tot, month=month, eligible_subs=int(len(el)),
                index_months=[pm, month], index_start=W.month_bounds(pm)[0], seconds=round(time.time() - t0)), C)
    for k in range(64):                                   # temporary buckets go only after every output is saved
        os.remove(os.path.join(work, "ab", f"b{k:02d}.bin"))
    print(f"outsiders: {tot}, {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main(sys.argv[1:])
