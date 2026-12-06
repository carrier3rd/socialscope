"""Edison sitewide: speed and memory on a SYNTHETIC day (no Reddit data is read). Dec 6 2026.

  python -I sw_bench.py OUT_JSON [ROWS]      (ROWS default 5,000,000)

Builds one synthetic UTC day shaped like Reddit comments: ~100,000 subreddits with heavy-tailed sizes (the biggest
~2.4% of the day), a day-night cycle, 20 live-thread bursts of 1-2 hours at 2-8 comments a second, and heavy-tailed
accounts. Times every per-day step of sw_run.py (v3 and v4c pair keys, the per-day unique + bucket spill, the
profiles, lambda and P for the candidate pairs, the ST-01 per-account statistics and MIN2), plus reading a
.npz.zst acts file of that size when zstandard is installed. Peak memory is the process's peak working set.
"""
import json
import os
import sys
import tempfile
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from swcommon import load_constants  # noqa: E402
import sw_pairs as SP  # noqa: E402
import sw_rhythm as SR  # noqa: E402

DAY0 = 1780272000            # 2026-06-01 00:00 UTC; synthetic times only


def peak_mb():
    try:
        import ctypes
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        c = PMC()
        c.cb = ctypes.sizeof(PMC)
        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        k32.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
        if not k32.K32GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(c), c.cb):
            raise OSError("GetProcessMemoryInfo failed")
        return round(c.PeakWorkingSetSize / 2**20)
    except Exception:  # noqa: BLE001
        try:
            import resource
            return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
        except Exception:  # noqa: BLE001
            return None


def synth_day(n, seed=1):
    rng = np.random.default_rng(seed)
    n_sub = 100_000
    w = (np.arange(n_sub) + 4.0) ** -1.0          # biggest subreddit ~2.4% of comments
    w /= w.sum()
    gb, tb = [], []
    for b in range(20):                             # live threads: 1-2 h at 2-8 comments a second
        s = int(rng.integers(0, 200))
        start = int(rng.integers(0, 86400 - 2 * 3600))
        dur = int(rng.integers(3600, 2 * 3600))
        k = int(rng.uniform(2, 8) * dur)
        gb.append(np.full(k, s))
        tb.append(start + rng.integers(0, dur, k))
    nb = sum(x.size for x in gb)
    g = rng.choice(n_sub, n - nb, p=w)
    cand = rng.integers(0, 86400, 3 * (n - nb))     # day-night cycle: density 1 + 0.6 sin
    keep = rng.random(cand.size) < (1 + 0.6 * np.sin(2 * np.pi * (cand / 86400 - 0.3))) / 1.6
    t = cand[keep][: n - nb]
    g = np.concatenate([g[: t.size]] + gb)
    t = np.concatenate([t] + tb) + DAY0
    u = (rng.pareto(0.9, t.size) * 3e5).astype(np.int64) % 30_000_000
    return g.astype(np.int64), t.astype(np.int64), u, w[0], nb / t.size


def main(argv):
    out = argv[0]
    n = int(argv[1]) if len(argv) > 1 else 5_000_000
    C = load_constants()
    res = {"rows": n, "synthetic": True}
    T = {}
    t0 = time.time()
    g, t, u, top, live = synth_day(n)
    T["synthesise"] = time.time() - t0
    res["top_subreddit_share"] = round(float(top), 4)
    res["live_thread_share"] = round(float(live), 3)
    res["distinct_accounts"] = int(np.unique(u).size)
    n_acc = 30_000_000

    if True:
        try:
            import zstandard  # noqa: F401
            sys.path.insert(0, os.path.join(os.path.dirname(HERE), "..", "kwstudy", "waves"))
            import wvcommon as W
            d = tempfile.mkdtemp()
            p = os.path.join(d, "2026-06-01.npz.zst")
            stamp = type("C", (), {"STAMP": {"constants_version": 2, "constants_sha256": "synthetic"}})
            o = np.lexsort((t, g))
            W.write_cols(p, {"t": t[o].astype(np.uint32), "a": (u[o] + 1).astype(np.uint64),
                             "s": g[o].astype(np.uint64), "th": np.zeros(t.size, np.uint64),
                             "fl": np.zeros(t.size, np.uint16), "tok": np.zeros(t.size, np.uint64)}, stamp, level=3)
            res["acts_file_mb"] = round(os.path.getsize(p) / 2**20)
            t0 = time.time()
            from swcommon import read_acts
            read_acts(p, C, DAY0, DAY0 + 86400)
            T["read_acts_zst"] = time.time() - t0
            os.remove(p)
            os.rmdir(d)
        except ImportError:
            res["read_acts_zst"] = "zstandard not installed: not measured"

    t0 = time.time()
    G, Tt, U, _ = SP.sort_rows(g, t, u)
    T["sort_rows"] = time.time() - t0

    t0 = time.time()
    k3, sk3 = SP.second_pair_keys(G, Tt, U, C.V3_MAX_ACCOUNTS_PER_SECOND, presorted=True)
    T["v3_pair_keys"] = time.time() - t0
    res["v3_pair_events"] = int(k3.size)
    res["v3_comments_in_skipped_seconds"] = sk3

    t0 = time.time()
    k4, sk4 = SP.window_pair_keys(G, Tt, U, C.V4_W, C.V4_MAX_IN_WINDOW, presorted=True)
    T["v4_pair_keys"] = time.time() - t0
    res["v4_pair_events"] = int(k4.size)
    res["v4_comments_skipped_busy_window"] = sk4
    res["peak_mb_after_pair_keys"] = peak_mb()

    d = tempfile.mkdtemp()
    try:
        t0 = time.time()
        sp = SP.PairSpill(d, n_acc)
        sp.add(k4)
        T["v4_unique_and_spill"] = time.time() - t0
        res["v4_unique_pairs_day"] = sp.written
        res["v4_spill_mb_day"] = round(sum(os.path.getsize(os.path.join(d, f)) for f in os.listdir(d)) / 2**20)
        t0 = time.time()
        lo, hi, obs, seen = sp.reduce(1)
        T["v4_reduce_one_day"] = time.time() - t0
    finally:
        for f in os.listdir(d):
            os.remove(os.path.join(d, f))
        os.rmdir(d)
    del k4
    # candidates: within one day few pairs reach 3; take the 3+ pairs plus a sample to stand in for a month's
    m = obs >= C.V4_MIN_OBS
    res["v4_pairs_obs3_one_day"] = int(m.sum())
    rng = np.random.default_rng(2)
    pick = np.flatnonzero(m)
    extra = rng.choice(obs.size, min(obs.size, 2_000_000), replace=False)
    sel = np.unique(np.concatenate([pick, extra]))
    lo, hi, obs = lo[sel], hi[sel], np.maximum(obs[sel], 3)
    res["lambda_pairs_timed"] = int(lo.size)
    t0 = time.time()
    want = np.zeros(n_acc, bool)
    want[lo] = True
    want[hi] = True
    P4 = SP.Profiles(3600, n_acc, 100_000, DAY0 // 3600, 24 * 31 + 1, want)
    P4.add(g, t, u)
    P4.finish()
    T["profiles_hour"] = time.time() - t0
    res["profile_cells_hour"] = int(P4.key.size)
    t0 = time.time()
    ps, pa = SP.window_probs(C.V4_W, C.V4_BLOCK_S)
    lam = SP.lam_hour(P4, lo, hi, ps, pa)
    T["lambda_hour"] = time.time() - t0
    t0 = time.time()
    p = SP.poisson_sf_vec(obs, lam, C.V4_CUT_GRID)
    T["poisson"] = time.time() - t0
    t0 = time.time()
    for cut in C.V4_CUT_GRID:
        SP.v4_core(lo, hi, p, cut, C.CORE_K)
    T["cores_18_cuts"] = time.time() - t0
    res["peak_mb_after_lambda"] = peak_mb()
    del P4, lo, hi, obs, lam, p

    # ST-01 on one rhythm bucket's worth of rows: accounts with >= 30 comments, bursty
    t0 = time.time()
    m_acc = 50_000
    cnt = np.minimum(30 + (rng.pareto(1.2, m_acc) * 40).astype(np.int64), 5000)
    acc = np.repeat(np.arange(m_acc), cnt)
    starts = DAY0 + rng.integers(0, 30 * 86400, acc.size)
    burst = rng.random(acc.size) < 0.5
    tt = np.where(burst, starts + rng.integers(0, 900, acc.size), starts)   # bursty, not clock-anchored
    o = np.lexsort((tt, acc))
    acc, tt = acc[o], tt[o]
    T["st01_synthesise"] = time.time() - t0
    res["st01_rows"] = int(acc.size)
    res["st01_accounts"] = m_acc
    hashes = np.arange(m_acc, dtype=np.uint64) * np.uint64(2654435761)
    t0 = time.time()
    sec = SR.sec_flags(acc, tt, m_acc, C)
    T["st01_sec"] = time.time() - t0
    t0 = time.time()
    clumped, _, _ = SR.min_plain(acc, tt, m_acc, C)
    T["st01_min_plain"] = time.time() - t0
    t0 = time.time()
    m2, _ = SR.min2_flags(acc, tt, m_acc, C, SR.numpy_offsets(hashes, C))
    T["st01_min2_incl_plain"] = time.time() - t0
    res["st01_sec_flags"] = int(sec.sum())
    res["st01_plain_clumped"] = int(clumped.sum())
    res["st01_min2"] = int(m2.sum())
    res["st01_min2_seconds_per_clumped_account"] = round(T["st01_min2_incl_plain"] / max(1, int(clumped.sum())), 4)
    res["peak_mb"] = peak_mb()
    res["seconds"] = {k: round(v, 2) for k, v in T.items()}
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
