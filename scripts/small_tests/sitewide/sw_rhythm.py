"""Edison sitewide ST-01: SEC and MIN2 per account in numpy. Dec 6 2026, development only; not a prediction.
Design: docs/drafts/edison-sitewide-design.md.

Input: rows (acc, t) with acc = 0 .. m-1 a local account index. Every account's statistic is computed with
bincount per (account, bin) and the vectorised chi-square of swcommon, so the flags equal the plain-Python ones:
  SEC  = st01_rhythm.flags "SEC": two_sided(chi2_uniform_p([t % 60 for t in ts], 60))
  MIN  plain (MIN2 step 1) = chi2_uniform_p([t % 3600 for t in ts], 3600) < ALPHA
  MIN2 = st01_min_session.min2: plain MIN clumped AND the statistic beats all N_SHIFTS session-shifted copies.
The session-shift permutation runs only for accounts that pass the plain MIN test. Its random offsets come from a
callable (account, number of sessions) -> int array (N_SHIFTS, sessions): tests pass offsets drawn from Python's
random exactly as min2() would; the sitewide run uses numpy PCG64 seeded by (NULL_SEED, account hash), so a result
does not depend on the order accounts are read in.

Order-free re-draws for the chance copies: mix64(account hash, t, duplicate rank, seed), a splitmix64 hash, picks
the new second (or minute) of every comment, and the one offset of every session.
"""
import numpy as np

from swcommon import chi2_stat_rows, chi2_tail_flags

SHIFT_CELLS = 20_000_000     # engineering: (shift, comment) cells materialised at once in MIN2


def mix64(*parts):
    """splitmix64 over the xor of the parts (uint64 arrays or ints) -> uint64 array."""
    x = np.zeros(np.broadcast(*[np.asarray(p) for p in parts]).shape, np.uint64)
    for i, p in enumerate(parts):
        with np.errstate(over="ignore"):
            x ^= (np.asarray(p).astype(np.uint64) + np.uint64(0x9E3779B97F4A7C15 * (i + 1) % (1 << 64)))
            x = x + np.uint64(0x9E3779B97F4A7C15)
            x = (x ^ (x >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
            x = (x ^ (x >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
            x = x ^ (x >> np.uint64(31))
    return x


def dup_rank(*cols):
    """Rank of each row among rows with identical values in all cols (rows must be sorted by those cols)."""
    n = len(cols[0])
    if n == 0:
        return np.empty(0, np.int64)
    # Fixed Dec 7 2026 (pre-freeze review): this was np.ones, so every row counted as a new run and every rank was
    # 0; an account's comments sharing one second were then moved together in the shuffled copies.
    new = np.zeros(n, bool)
    new[0] = True
    for c in cols:
        new[1:] |= c[1:] != c[:-1]
    starts = np.flatnonzero(new)
    return np.arange(n) - np.repeat(starts, np.diff(np.append(starts, n)))


def redraw(t, block, h, rank, seed):
    """New whole-second time uniform within t's block of `block` seconds, from the hash of (h, t, rank, seed)."""
    t = np.asarray(t, np.int64)
    r = (mix64(h, t, rank, seed) % np.uint64(block)).astype(np.int64)
    return t - t % block + r


def _bins_for(n, C):
    return np.where(n >= C.FINE_BINS_AT, 60, 6)


def _stats(acc, vals, period, n, C):
    """chi-square statistic per account of vals (0 <= vals < period) with Edison's bin rule; -> stat, bins."""
    m = n.size
    bins = _bins_for(n, C)
    stat = np.full(m, np.nan)
    for nb in (6, 60):
        sel = bins[acc] == nb
        if not sel.any():
            continue
        width = period // nb
        cnt = np.bincount(acc[sel] * nb + vals[sel] // width, minlength=m * nb).reshape(m, nb)
        rows = np.flatnonzero(bins == nb)
        stat[rows] = chi2_stat_rows(cnt[rows], n[rows])
    return stat, bins


def _tails(stat, bins, C):
    clumped = np.zeros(stat.size, bool)
    even = np.zeros(stat.size, bool)
    for nb in (6, 60):
        r = np.flatnonzero(bins == nb)
        if r.size:
            c, e = chi2_tail_flags(stat[r], nb, C.ALPHA)
            clumped[r], even[r] = c, e
    return clumped, even


def sec_flags(acc, t, m, C):
    """-> bool per account: SEC two-sided flag (accounts with < MIN_POSTS comments are False)."""
    acc = np.asarray(acc, np.int64)
    t = np.asarray(t, np.int64)
    n = np.bincount(acc, minlength=m)
    stat, bins = _stats(acc, t % 60, 60, n, C)
    c, e = _tails(stat, bins, C)
    return (c | e) & (n >= C.MIN_POSTS)


def min_plain(acc, t, m, C):
    """-> (clumped bool per account, statistic per account, n per account) for the minute-of-hour test."""
    acc = np.asarray(acc, np.int64)
    t = np.asarray(t, np.int64)
    n = np.bincount(acc, minlength=m)
    stat, bins = _stats(acc, t % 3600, 3600, n, C)
    c, _ = _tails(stat, bins, C)
    return c & (n >= C.MIN_POSTS), stat, n


def sessions_of(ts, C):
    """Sorted times -> session index per comment (new session after a gap > SESSION_GAP_S)."""
    s = np.zeros(ts.size, np.int64)
    if ts.size > 1:
        s[1:] = np.cumsum(np.diff(ts) > C.SESSION_GAP_S)
    return s


def beats_all_shifts(ts, obs, offsets, C):
    """ts sorted; offsets (S, sessions). True when every shifted copy's statistic is < obs (min2's loop)."""
    n = ts.size
    nb = 60 if n >= C.FINE_BINS_AT else 6
    width = 3600 // nb
    sess = sessions_of(ts, C)
    step = max(1, SHIFT_CELLS // max(n, 1))
    for a in range(0, offsets.shape[0], step):
        off = offsets[a:a + step]
        s = off.shape[0]
        sh = ts[None, :] + off[:, sess]
        b = (sh % 3600) // width
        cnt = np.bincount((np.arange(s)[:, None] * nb + b).ravel(), minlength=s * nb).reshape(s, nb)
        st = chi2_stat_rows(cnt, np.full(s, n))
        if (st >= obs).any():
            return False
    return True


def min2_flags(acc, t, m, C, offsets_for):
    """-> (MIN2 bool per account, plain-clumped bool per account). offsets_for(account, n_sessions) -> offsets."""
    acc = np.asarray(acc, np.int64)
    t = np.asarray(t, np.int64)
    clumped, stat, n = min_plain(acc, t, m, C)
    out = np.zeros(m, bool)
    cand = np.flatnonzero(clumped)
    if cand.size:
        o = np.lexsort((t, acc))
        acc_s, t_s = acc[o], t[o]
        starts = np.searchsorted(acc_s, cand, side="left")
        stops = np.searchsorted(acc_s, cand, side="right")
        for a, s0, s1 in zip(cand, starts, stops):
            ts = t_s[s0:s1]
            nsess = int(sessions_of(ts, C)[-1]) + 1
            out[a] = beats_all_shifts(ts, stat[a], np.asarray(offsets_for(int(a), nsess), np.int64), C)
    return out, clumped


def numpy_offsets(hashes, C):
    """offsets_for for the sitewide run: PCG64 seeded by (NULL_SEED, account hash)."""
    lo, hi = C.SHIFT_RANGE

    def f(a, nsess):
        h = int(hashes[a])
        rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence([C.NULL_SEED, h >> 32, h & 0xFFFFFFFF])))
        return rng.integers(lo, hi, size=(C.N_SHIFTS, nsess))
    return f


def shift_sessions_once(acc, t, hashes, seed, C):
    """Chance copy 'sessions shifted': rows sorted by (acc, t); each session moved by one offset in SHIFT_RANGE
    from mix64(account hash, session's first time, seed). -> new times (same row order)."""
    acc = np.asarray(acc, np.int64)
    t = np.asarray(t, np.int64)
    if t.size == 0:
        return t
    new = np.ones(t.size, bool)
    new[1:] = (acc[1:] != acc[:-1]) | (np.diff(t) > C.SESSION_GAP_S)
    sid = np.cumsum(new) - 1
    first_t = t[new]
    lo, hi = C.SHIFT_RANGE
    off = (mix64(np.asarray(hashes)[acc[new]], first_t, seed) % np.uint64(hi - lo)).astype(np.int64) + lo
    return t + off[sid]


def rhythm_counts(acc, t, m, hashes, C, offsets_for=None):
    """All ST-01 numbers for one set of accounts (rows sorted by (acc, t)); aggregate counts only."""
    elig = np.bincount(np.asarray(acc, np.int64), minlength=m) >= C.MIN_POSTS
    offsets_for = offsets_for or numpy_offsets(hashes, C)
    sec = sec_flags(acc, t, m, C)
    m2, plain = min2_flags(acc, t, m, C, offsets_for)
    return {"accounts_eligible": int(elig.sum()), "SEC": int(sec.sum()), "plain_min_clumped": int(plain.sum()),
            "MIN2": int(m2.sum())}
