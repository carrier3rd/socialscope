"""Edison sitewide, DEVELOPMENT ONLY (design section 15, Dec 6 2026): where do the accounts that v4c / v4e flag post?
Reads a finished sw_run.py WORK_DIR (census, cand_*.npz, pv_*.npy) and the same acts days, and reports aggregate
shares only:
  for each (test, data set, cut) in GROUPS: accounts flagged, their comments, the share of those comments in each
  account's own top subreddit, and in threads with >= 1,000 and >= 5,000 comments in the period
  baseline: the same shares over every account in any v4 candidate pair of the real data
No account, subreddit or thread is named. Run only on a development month (refuses otherwise).

  python -I sw_v4diag.py ACTS_DIR WORK_DIR OUT_JSON MONTH
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from swcommon import load_constants, check_month, month_bounds, save_json, Refused, SMALL_TESTS  # noqa: E402
import sw_pairs as SP  # noqa: E402
from sw_run import day_files  # noqa: E402

# Dec 7 2026: sw_run.py no longer writes v4e (pre-freeze review); this script reads the Dec 6 outputs of commit
# 230bac3 (dev_week1/work) and is not run again.
MEGA = (1000, 5000)
GROUPS = [("v4c", "real", 1e-3), ("v4c", "real", 1e-6), ("v4c", "null_minute_1", 1e-3),
          ("v4c", "null_minute_1", 1e-6), ("v4c", "null_minute_2", 1e-3), ("v4c", "null_minute_3", 1e-3),
          ("v4e", "real", 1e-3), ("v4e", "null_minute_1", 1e-3), ("v4e", "null_hour_1", 1e-3)]


def read_full(path, C, m0, m1):
    waves = os.path.join(os.path.dirname(SMALL_TESTS), "kwstudy", "waves")
    if waves not in sys.path:
        sys.path.insert(0, waves)
    import wvcommon  # noqa: E402
    d = wvcommon.read_cols(path)
    t = d["t"].astype(np.int64)
    keep = (d["a"] != C.SKIP_AUTHOR_HASH) & (t >= m0) & (t < m1) & ((d["fl"] & C.ACTS_POST_BIT) == 0)
    return d["a"][keep], d["s"][keep], d["th"][keep]


def main(argv):
    acts, work, out, month = argv
    C = load_constants()
    if not check_month(C, month):
        raise Refused(f"{month} is not a development-only month: this diagnosis reads per-account detail")
    m0, m1 = month_bounds(month)
    files = day_files(acts, m0, m1)
    with np.load(os.path.join(work, "census.npz")) as z:
        hashes = z["hashes"]
    flagged = {}
    for test, name, cut in GROUPS:
        with np.load(os.path.join(work, f"cand_{name}.npz")) as z:
            lo, hi = z["v4_lo"], z["v4_hi"]
        P = np.load(os.path.join(work, f"pv_{test}_{name}.npy"))
        nodes, _ = SP.v4_core(lo, hi, P, cut, C.CORE_K)
        flagged[(test, name, cut)] = np.asarray(nodes, np.int64)
    with np.load(os.path.join(work, "cand_real.npz")) as z:
        base = np.unique(np.concatenate([z["v4_lo"], z["v4_hi"]])).astype(np.int64)
    want = np.zeros(hashes.size, bool)
    want[base] = True
    for v in flagged.values():
        want[v] = True
    # pass 1: comments per thread
    tk, tc = [], []
    for f in files:
        _, _, th = read_full(f, C, m0, m1)
        k, c = SP.count_keys(th)
        tk.append(k); tc.append(c)
    thk, thn = SP.merge_counts(tk, tc)
    # pass 2: per wanted account: comments, per (account, subreddit) counts, comments in big threads
    n = np.zeros(hashes.size, np.int64)
    big = {m: np.zeros(hashes.size, np.int64) for m in MEGA}
    ask, asc = [], []
    for f in files:
        a, s, th = read_full(f, C, m0, m1)
        u = np.searchsorted(hashes, a)
        m = want[u]
        u, s, th = u[m], s[m], th[m]
        n += np.bincount(u, minlength=hashes.size)
        size = thn[np.searchsorted(thk, th)]
        for mm in MEGA:
            big[mm] += np.bincount(u[size >= mm], minlength=hashes.size)
        k, c = SP.count_keys((u.astype(np.uint64) << np.uint64(32)) ^ (s & np.uint64(0xFFFFFFFF)))
        ask.append(k); asc.append(c)
    k, c = SP.merge_counts(ask, asc)
    acc = (k >> np.uint64(32)).astype(np.int64)
    top = np.zeros(hashes.size, np.int64)
    np.maximum.at(top, acc, c.astype(np.int64))

    def describe(idx):
        if idx.size == 0:
            return {"accounts": 0}
        tot = int(n[idx].sum())
        r = {"accounts": int(idx.size), "comments": tot,
             "share_in_own_top_subreddit": round(float(top[idx].sum() / tot), 3),
             "median_account_top_subreddit_share": round(float(np.median(top[idx] / np.maximum(n[idx], 1))), 3)}
        for mm in MEGA:
            r[f"share_in_threads_ge_{mm}"] = round(float(big[mm][idx].sum() / tot), 3)
        return r
    res = {"status": "DEVELOPMENT ONLY", "month": month, "days": len(files), "unit": "comments",
           "baseline_all_real_v4_candidate_accounts": describe(base),
           "groups": [dict(test=t, data=nm, cut=ct, **describe(v)) for (t, nm, ct), v in flagged.items()]}
    save_json(out, res, C)
    print(json.dumps(res, indent=1))
    return res


if __name__ == "__main__":
    main(sys.argv[1:])
