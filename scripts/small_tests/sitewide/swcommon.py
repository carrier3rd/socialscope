"""Edison sitewide: shared helpers (constants gate, month checks, acts reader, vectorised statistics, 3-core).
Dec 6 2026, development only; not a prediction. Design: docs/drafts/edison-sitewide-design.md.

load_constants() is the gate every program passes before it opens any data: it reads sw_constants.py from THIS
folder, checks its sha256 against sw_constants_lock.py (the lock is read as text, never executed) and refuses on a
mismatch; the very bytes that were hashed are then executed (same rule as scripts/kwstudy/waves/wvcommon.py).

The vectorised statistics reproduce the plain-Python ones in scripts/small_tests exactly in what they flag:
  poisson_sf_vec  - same series as same_second_pairs.poisson_sf; values within 1e-9 (relative) of a cut in use are
                    recomputed with the plain function, so ulp-level differences between numpy's and math's exp/log
                    can never move a value across a cut. Where k <= lam the value is > 1/2 (Ramanujan: for Poisson
                    with integer mean n, P(X >= n) > 1/2, and the tail only grows with lam) and is stored as 1.0:
                    every cut is < 1/2, so no flag changes.
  chi2_stat_rows  - the chi-square statistic summed bin by bin with Python 3.12's compensated (Neumaier) sum()
                    and Python's pow for the square, so the floats are bit-identical to rhythm_reference.py's.
  chi2_tail_flags - p < ALPHA (and p > 1 - ALPHA) through critical values found once with the plain
                    _gammaincc; statistics within 1e-9 (relative) of a critical value use the plain function.
Standard library + numpy. Nothing here prints or writes an account id.
"""
import hashlib
import json
import math
import os
import re
import sys
import types

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SMALL_TESTS = os.path.dirname(HERE)
if SMALL_TESTS not in sys.path:
    sys.path.insert(0, SMALL_TESTS)

from same_second_pairs import poisson_sf  # noqa: E402  (plain-Python reference, imported, never edited)
from rhythm_reference import _gammaincc  # noqa: E402

REFINE_REL = 1e-9


class Refused(SystemExit):
    """A program refused to run (constants hash, month lock, input check). Exit code 2."""
    def __init__(self, msg):
        super().__init__(2)
        self.msg = msg
        print("REFUSED: " + msg, file=sys.stderr, flush=True)


# ---------------------------------------------------------------- constants gate
def load_constants(folder=HERE, const_file="sw_constants.py", lock_file="sw_constants_lock.py"):
    with open(os.path.join(folder, lock_file), encoding="utf-8") as fh:
        lock = fh.read()
    ms = re.findall(r'^EXPECTED_SHA256 = "([0-9a-f]{64})"$', lock, re.M)
    mv = re.findall(r"^VERSION = (\d+)$", lock, re.M)
    if len(ms) != 1 or len(mv) != 1:
        raise Refused(f"{lock_file}: cannot read exactly one EXPECTED_SHA256 and one VERSION")
    path = os.path.join(folder, const_file)
    with open(path, "rb") as fh:
        raw = fh.read()
    have = hashlib.sha256(raw).hexdigest()
    if have != ms[0]:
        raise Refused(f"{const_file} sha256 {have} does not match the recorded {ms[0]} "
                      "(constants are never edited in place: dated design entry + new version)")
    mod = types.ModuleType("sw_constants")
    mod.__file__ = path
    exec(compile(raw, path, "exec"), mod.__dict__)
    if getattr(mod, "VERSION", None) != int(mv[0]):
        raise Refused(f"{const_file} VERSION {getattr(mod, 'VERSION', None)} != lock VERSION {mv[0]}")
    mod.SHA256 = have
    mod.STAMP = {"constants_version": mod.VERSION, "constants_sha256": have}
    return mod


# ---------------------------------------------------------------- months
def month_bounds(month):
    import calendar
    if len(month) != 7 or month[4] != "-":
        raise Refused(f"month must be YYYY-MM, got {month!r}")
    y, m = int(month[:4]), int(month[5:7])
    if not 1 <= m <= 12:
        raise Refused(f"month must be YYYY-MM, got {month!r}")
    return calendar.timegm((y, m, 1, 0, 0, 0)), calendar.timegm((y + (m == 12), m % 12 + 1, 1, 0, 0, 0))


def _overlaps(a0, a1, b0, b1):
    return a0 < (float("inf") if b1 is None else b1) and b0 < a1


def check_month(C, month):
    """Refuse a month touching a sealed or locked window. -> "development only" reasons (may be empty)."""
    t0, t1 = month_bounds(month)
    for why, a, b in tuple(C.SEALED_WINDOWS) + tuple(C.LOCKED_WINDOWS):
        if _overlaps(t0, t1, a, b):
            raise Refused(f"month {month} touches a sealed or locked window: {why}")
    return [why for why, a, b in C.DEV_ONLY_WINDOWS if _overlaps(t0, t1, a, b)]


# ---------------------------------------------------------------- acts tables
def read_acts(path, C, m0, m1):
    """One acts/YYYY-MM-DD.npz.zst (or a plain .npz, synthetic tests) -> (t i64, a u8, s u8): comments only, known
    authors only, created in [m0, m1). Uses scripts/kwstudy/waves/wvcommon.read_cols (needs zstandard)."""
    if path.endswith(".npz.zst"):
        waves = os.path.join(os.path.dirname(SMALL_TESTS), "kwstudy", "waves")
        if waves not in sys.path:
            sys.path.insert(0, waves)
        import wvcommon  # noqa: E402  (imports zstandard)
        d = wvcommon.read_cols(path)
    else:
        with np.load(path, allow_pickle=False) as z:
            d = {k: z[k] for k in z.files}
    t = d["t"].astype(np.int64)
    keep = (d["a"] != C.SKIP_AUTHOR_HASH) & (t >= m0) & (t < m1)
    if "fl" in d:
        keep &= (d["fl"] & C.ACTS_POST_BIT) == 0
    return t[keep], d["a"][keep].astype(np.uint64), d["s"][keep].astype(np.uint64)


# ---------------------------------------------------------------- Poisson tail, vectorised
_LGAMMA = np.array([math.lgamma(i + 1) for i in range(4096)])


def _lgamma1(k):
    """math.lgamma(k + 1) for an int64 array (the same doubles math gives)."""
    global _LGAMMA
    m = int(k.max()) if k.size else 0
    if m >= len(_LGAMMA):
        _LGAMMA = np.array([math.lgamma(i + 1) for i in range(max(m + 1, 2 * len(_LGAMMA)))])
    return _LGAMMA[k]


def poisson_sf_vec(k, lam, cuts):
    """P(X >= k | lam) for arrays; flags against every value in `cuts` equal the plain poisson_sf's."""
    k = np.asarray(k, np.int64)
    lam = np.asarray(lam, np.float64)
    cuts = tuple(float(c) for c in cuts)
    assert all(c < 0.5 for c in cuts), "the k <= lam shortcut needs every cut below 1/2"
    out = np.ones(k.shape, np.float64)
    out[(lam <= 0) & (k > 0)] = 0.0
    idx = np.flatnonzero((lam > 0) & (k > 0) & (k > lam))
    if idx.size:
        kk, ll = k[idx], lam[idx]
        term = np.exp(-ll + kk * np.log(ll) - _lgamma1(kk))
        total = np.zeros(idx.size)
        i = kk.copy()
        act = np.flatnonzero(term > 0.0)
        while act.size:
            total[act] += term[act]
            i[act] += 1
            term[act] *= ll[act] / i[act]
            stop = (term[act] <= 0.0) | ((i[act] > ll[act]) & (term[act] < total[act] * 1e-17))
            act = act[~stop]
        out[idx] = np.minimum(1.0, total)
    near = np.zeros(k.shape, bool)
    for c in cuts:
        near |= np.abs(out - c) <= REFINE_REL * c
    for j in np.flatnonzero(near):
        out[j] = poisson_sf(int(k[j]), float(lam[j]))
    return out


# ---------------------------------------------------------------- chi-square, vectorised
def chi2_stat_rows(counts, n):
    """counts (m, bins) int64, n (m,) -> chi-square statistic per row, bit-identical to
    sum((counts.get(b, 0) - n / bins) ** 2 / (n / bins) for b in range(bins)) under Python 3.12."""
    counts = np.asarray(counts, np.int64)
    m, bins = counts.shape
    e = np.asarray(n, np.int64) / bins
    two = np.full(m, 2.0)
    f = np.zeros(m)
    c = np.zeros(m)
    for b in range(bins):
        x = np.power(counts[:, b] - e, two) / e
        t = f + x
        c += np.where(np.abs(f) >= np.abs(x), (f - t) + x, (x - t) + f)
        f = t
    fix = (c != 0) & np.isfinite(c)
    f[fix] += c[fix]
    return f


_CRIT = {}


def _crit(bins, p_target):
    """Smallest-ish stat where _gammaincc((bins-1)/2, stat/2) crosses p_target (bisection on the plain function)."""
    key = (bins, p_target)
    if key not in _CRIT:
        a = (bins - 1) / 2
        lo, hi = 0.0, 10.0 * bins + 200.0
        for _ in range(200):
            mid = (lo + hi) / 2
            if _gammaincc(a, mid / 2) < p_target:
                hi = mid
            else:
                lo = mid
        _CRIT[key] = (lo + hi) / 2
    return _CRIT[key]


def chi2_tail_flags(stat, bins, alpha):
    """-> (clumped: p < alpha, too_even: p > 1 - alpha) for statistics computed with `bins` bins; p is the plain
    _gammaincc((bins - 1) / 2, stat / 2). Exact: values near a critical value use the plain function."""
    stat = np.asarray(stat, np.float64)
    hi = _crit(bins, alpha)            # p < alpha  <=> stat > hi (p falls as stat grows)
    lo = _crit(bins, 1 - alpha)        # p > 1 - alpha <=> stat < lo
    clumped = stat > hi
    even = stat < lo
    a = (bins - 1) / 2
    for crit, arr, test in ((hi, clumped, lambda p: p < alpha), (lo, even, lambda p: p > 1 - alpha)):
        for j in np.flatnonzero(np.abs(stat - crit) <= max(REFINE_REL * crit, 1e-12)):
            arr[j] = test(_gammaincc(a, float(stat[j]) / 2))
    return clumped, even


# ---------------------------------------------------------------- graph: k-core and components
def kcore(lo, hi, k):
    """Undirected edges (lo[i], hi[i]), no duplicates or self loops -> (sorted node ids in the k-core, its edge mask)."""
    lo = np.asarray(lo, np.int64)
    hi = np.asarray(hi, np.int64)
    if lo.size == 0:
        return np.empty(0, np.int64), np.zeros(0, bool)
    nodes, inv = np.unique(np.concatenate([lo, hi]), return_inverse=True)
    ea, eb = inv[:lo.size], inv[lo.size:]
    alive = np.ones(lo.size, bool)
    n = nodes.size
    while True:
        deg = np.bincount(ea[alive], minlength=n) + np.bincount(eb[alive], minlength=n)
        bad = deg < k
        kill = alive & (bad[ea] | bad[eb])
        if not kill.any():
            break
        alive &= ~kill
    return nodes[deg >= k], alive


def component_sizes(lo, hi):
    """Connected component sizes (descending) of the graph given by the edges."""
    lo = np.asarray(lo, np.int64)
    hi = np.asarray(hi, np.int64)
    if lo.size == 0:
        return []
    nodes, inv = np.unique(np.concatenate([lo, hi]), return_inverse=True)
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
    return sorted(np.bincount(lab)[np.bincount(lab) > 0].tolist(), reverse=True)


def save_json(path, obj, C):
    obj = dict(obj)
    obj["_stamp"] = C.STAMP
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True, default=_jdefault)
    os.replace(path + ".tmp", path)


def _jdefault(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))
