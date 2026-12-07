"""Edison sitewide ST-13: same-second (v3) and within-W (v4c) co-posting pairs in numpy, in bounded memory.
Dec 6 2026, development only; not a prediction. Design: docs/drafts/edison-sitewide-design.md.

Rows are (g, t, u): g = scope (dense subreddit index sitewide; one value reproduces Edison 1's pooled scope),
t = created_utc, u = dense account index (0 .. n_accounts - 1; planted accounts get indices above the real ones).
Every function works on rows sorted by (g, t, u); within one (g, t) the order is by account, so a result never
depends on the order rows were read in.

What each piece reproduces (tests: test/test_small_tests_sitewide.py):
  second_pair_keys + lam_minute -> same_second_pairs.flag_cores (v3): a pair's count is the number of distinct
      (scope, second) cells in which both posted, cells with more than V3_MAX_ACCOUNTS_PER_SECOND accounts add
      nothing; lambda = sum over shared (scope, minute) of nA * nB / 60 (integer sum, then / 60).
  window_pair_keys + lam_hour -> same_window_calib.pair_table (v4c): a pair's count is the number of comment pairs
      (i, k), k before i in (g, t, u) order, same scope, t_i - t_k <= W, different accounts, from comments i with at
      most V4_MAX_IN_WINDOW earlier comments of the scope within W; lambda per (scope, hour), summed over the lower
      account's cells in ascending order exactly as the plain loop does.
Sitewide pieces:
  DayStream   - feeds one UTC day at a time; v4c carries the last W seconds of the previous days so windows across
                midnight are counted once (days must be strictly later than the rows before them).
  PairSpill   - per-day unique pair keys, split by the lower account's index range into bucket files; reduce()
                adds each bucket over the month and keeps pairs with count >= the minimum. No pair dictionary
                for the whole month is ever held.
  Profiles    - (account, scope, block) counts for the candidate accounts only; lambda is computed per chunk of
                pairs from these.
"""
import os

import numpy as np

from swcommon import poisson_sf_vec, kcore, component_sizes

PAIR_CHUNK = 20_000_000      # engineering: pair events materialised at once (memory ~ 16 bytes x this)
LAMBDA_CHUNK = 5_000_000     # engineering: expanded (pair, cell) rows at once in the lambda step


def pair_key(lo, hi):
    return (np.asarray(lo, np.uint64) << np.uint64(32)) | np.asarray(hi, np.uint64)


def split_key(key):
    key = np.asarray(key, np.uint64)
    return (key >> np.uint64(32)).astype(np.int64), (key & np.uint64(0xFFFFFFFF)).astype(np.int64)


def sort_rows(g, t, u):
    o = np.lexsort((u, t, g))
    return np.asarray(g, np.int64)[o], np.asarray(t, np.int64)[o], np.asarray(u, np.int64)[o], o


def _expand(counts):
    """For per-row pair counts -> (row index repeated, 0-based offset within the row)."""
    tot = int(counts.sum())
    rows = np.repeat(np.arange(counts.size), counts)
    starts = np.cumsum(counts) - counts
    off = np.arange(tot) - np.repeat(starts, counts)
    return rows, off


def _chunks(counts, limit=PAIR_CHUNK):
    """Split rows into consecutive ranges whose pair counts sum to about `limit`."""
    cs = np.cumsum(counts)
    start = 0
    while start < counts.size:
        base = cs[start - 1] if start else 0
        end = int(np.searchsorted(cs, base + limit, side="right"))
        end = max(end, start + 1)
        yield start, min(end, counts.size)
        start = end


# ---------------------------------------------------------------- v3: same (scope, second)
def second_pair_keys(g, t, u, max_accounts, presorted=False):
    """-> pair keys (u8, lo << 32 | hi), one per (pair, cell); cells with > max_accounts distinct accounts skipped.
    Also returns the number of comments in skipped cells."""
    if not presorted:
        g, t, u, _ = sort_rows(g, t, u)
    if t.size == 0:
        return np.empty(0, np.uint64), 0
    first = np.ones(t.size, bool)
    first[1:] = (g[1:] != g[:-1]) | (t[1:] != t[:-1]) | (u[1:] != u[:-1])
    dup_skipped_cells = 0
    gg, tt, uu = g[first], t[first], u[first]          # distinct (g, t, u)
    cell = np.ones(tt.size, bool)
    cell[1:] = (gg[1:] != gg[:-1]) | (tt[1:] != tt[:-1])
    starts = np.flatnonzero(cell)
    size = np.diff(np.append(starts, tt.size))
    cell_of = np.cumsum(cell) - 1
    rank = np.arange(tt.size) - starts[cell_of]
    sz = size[cell_of]
    big = sz > max_accounts
    if big.any():
        cid = np.flatnonzero(size > max_accounts)
        # comments (not distinct accounts) in skipped cells, for the diagnostics
        ck = (g << 32) | t
        bigkeys = (gg[starts[cid]] << 32) | tt[starts[cid]]
        dup_skipped_cells = int(np.isin(ck, bigkeys).sum())
    npair = np.where(big, 0, sz - 1 - rank)
    out = []
    for a, b in _chunks(npair):
        r, off = _expand(npair[a:b])
        src = r + a
        dst = src + 1 + off
        out.append(pair_key(uu[src], uu[dst]))
    keys = np.concatenate(out) if out else np.empty(0, np.uint64)
    return keys, dup_skipped_cells


# ---------------------------------------------------------------- v4c: within W seconds, same scope
def window_pair_keys(g, t, u, w, max_in_window, is_new=None, presorted=False):
    """-> pair keys, one per comment pair within w (see module doc), and the number of comments i (new ones only)
    skipped because more than max_in_window earlier comments of their scope were within w."""
    if not presorted:
        g, t, u, o = sort_rows(g, t, u)
        if is_new is not None:
            is_new = np.asarray(is_new, bool)[o]
    if t.size == 0:
        return np.empty(0, np.uint64), 0
    c = (g << 32) | t
    low = (g << 32) | np.maximum(t - w, 0)
    j = np.searchsorted(c, low, side="left")
    cnt = np.arange(t.size) - j
    use = cnt <= max_in_window
    if is_new is not None:
        skipped = int((~use & is_new).sum())
        use &= is_new
    else:
        skipped = int((~use).sum())
    npair = np.where(use, cnt, 0)
    out = []
    for a, b in _chunks(npair):
        r, off = _expand(npair[a:b])
        src = r + a
        dst = src - 1 - off
        us, ud = u[src], u[dst]
        keep = us != ud
        us, ud = us[keep], ud[keep]
        out.append(pair_key(np.minimum(us, ud), np.maximum(us, ud)))
    keys = np.concatenate(out) if out else np.empty(0, np.uint64)
    return keys, skipped


def count_keys(keys):
    """-> (unique keys, counts int64)."""
    if keys.size == 0:
        return np.empty(0, np.uint64), np.empty(0, np.int64)
    k, c = np.unique(keys, return_counts=True)
    return k, c.astype(np.int64)


def merge_counts(keys_list, counts_list):
    """Add (key, count) parts -> unique keys and summed counts."""
    if not keys_list:
        return np.empty(0, np.uint64), np.empty(0, np.int64)
    k = np.concatenate(keys_list)
    c = np.concatenate(counts_list)
    o = np.argsort(k, kind="stable")
    k, c = k[o], c[o]
    if k.size == 0:
        return k, c.astype(np.int64)
    st = np.ones(k.size, bool)
    st[1:] = k[1:] != k[:-1]
    idx = np.flatnonzero(st)
    return k[idx], np.add.reduceat(c.astype(np.int64), idx)


# ---------------------------------------------------------------- streaming over days
class DayStream:
    """Feed one shard (UTC day) of rows at a time; returns that shard's pair keys. kind 'v3' or 'v4'.
    Shards must come in time order with every row strictly later than all rows fed before (UTC day files are)."""

    def __init__(self, kind, w=0, cap=50):
        self.kind, self.w, self.cap = kind, w, cap
        self.tail = (np.empty(0, np.int64),) * 3
        self.last_t = None
        self.skipped = 0
        self.rows = 0

    def feed(self, g, t, u):
        g, t, u = (np.asarray(x, np.int64) for x in (g, t, u))
        if t.size == 0:
            return np.empty(0, np.uint64)
        if self.last_t is not None and int(t.min()) <= self.last_t:
            raise ValueError("shards must be strictly later than the rows before them")
        self.rows += t.size
        if self.kind == "v3":
            keys, sk = second_pair_keys(g, t, u, self.cap)
            self.last_t = int(t.max())
            self.skipped += sk
            return keys
        tg, tt, tu = self.tail
        G = np.concatenate([tg, g])
        T = np.concatenate([tt, t])
        U = np.concatenate([tu, u])
        new = np.concatenate([np.zeros(tt.size, bool), np.ones(t.size, bool)])
        G, T, U, o = sort_rows(G, T, U)
        new = new[o]
        keys, sk = window_pair_keys(G, T, U, self.w, self.cap, is_new=new, presorted=True)
        self.skipped += sk
        self.last_t = int(t.max())
        keep = T >= self.last_t - self.w
        self.tail = (G[keep], T[keep], U[keep])
        return keys


class PairSpill:
    """Per-day unique (key, count) parts appended to bucket files by the lower account's index range; reduce()
    sums each bucket over the month and keeps pairs with count >= min_obs. Bucket edges follow the distribution of
    the lower of two random indices (1 - sqrt(1 - q)), so buckets are about equal in size."""

    def __init__(self, folder, n_accounts, n_buckets=64):
        self.folder = folder
        os.makedirs(folder, exist_ok=True)
        for f in os.listdir(folder):
            if f.endswith(".bin"):
                os.remove(os.path.join(folder, f))
        q = np.arange(1, n_buckets) / n_buckets
        edges = np.unique(np.floor(n_accounts * (1 - np.sqrt(1 - q))).astype(np.int64))
        self.edge_keys = pair_key(edges, np.zeros(edges.size, np.int64))
        self.n_buckets = self.edge_keys.size + 1
        self.events = 0
        self.written = 0

    def add(self, keys):
        self.events += int(keys.size)
        k, c = count_keys(keys)
        if k.size == 0:
            return
        self.written += int(k.size)
        cuts = np.searchsorted(k, self.edge_keys, side="left")
        bounds = np.concatenate([[0], cuts, [k.size]])
        for b in range(self.n_buckets):
            a, z = int(bounds[b]), int(bounds[b + 1])
            if z > a:
                with open(os.path.join(self.folder, f"k{b:03d}.bin"), "ab") as fh:
                    fh.write(k[a:z].astype("<u8").tobytes())
                with open(os.path.join(self.folder, f"c{b:03d}.bin"), "ab") as fh:
                    fh.write(c[a:z].astype("<u4").tobytes())

    def reduce(self, min_obs, delete=True):
        """-> (lo, hi, obs) for pairs with obs >= min_obs, and the number of distinct pairs seen."""
        los, his, obs = [], [], []
        seen = 0
        for b in range(self.n_buckets):
            kp = os.path.join(self.folder, f"k{b:03d}.bin")
            cp = os.path.join(self.folder, f"c{b:03d}.bin")
            if not os.path.exists(kp):
                continue
            k = np.fromfile(kp, "<u8")
            c = np.fromfile(cp, "<u4").astype(np.int64)
            k, c = merge_counts([k], [c])
            seen += int(k.size)
            m = c >= min_obs
            lo, hi = split_key(k[m])
            los.append(lo)
            his.append(hi)
            obs.append(c[m])
            if delete:
                os.remove(kp)
                os.remove(cp)
        cat = (lambda x: np.concatenate(x) if x else np.empty(0, np.int64))
        return cat(los), cat(his), cat(obs), seen


# ---------------------------------------------------------------- chance: per-account (scope, block) profiles
class Profiles:
    """Counts per (account, scope, block) with block = t // block_s - base, for the accounts in `want` only
    (a bool array over account indices, or None for all). Built by add() per shard, then finish()."""

    def __init__(self, block_s, n_accounts, n_scopes, base_block, n_blocks, want=None):
        self.block_s, self.base = block_s, base_block
        self.bb = max(1, int(n_blocks + 2).bit_length())
        self.gb = max(1, int(n_scopes).bit_length())
        ub = max(1, int(n_accounts).bit_length())
        if ub + self.gb + self.bb > 63:
            raise ValueError("profile key does not fit in 63 bits")
        self.want = want
        self.parts_k, self.parts_c = [], []
        self.key = self.cnt = None

    def _key(self, u, g, blk):
        return ((np.asarray(u, np.int64) << (self.gb + self.bb)) | (np.asarray(g, np.int64) << self.bb)
                | (np.asarray(blk, np.int64) + 1))          # +1: block -1 is a valid lookup that never matches

    def add(self, g, t, u):
        g, t, u = (np.asarray(x, np.int64) for x in (g, t, u))
        if self.want is not None:
            m = self.want[u]
            g, t, u = g[m], t[m], u[m]
        k, c = count_keys(self._key(u, g, t // self.block_s - self.base).astype(np.uint64))
        self.parts_k.append(k)
        self.parts_c.append(c)

    def finish(self):
        # Dec 7 2026 (pre-freeze review): same result as merge_counts(parts), with the parts freed as soon as they
        # are concatenated and one sorted copy at a time, to lower the peak at month scale.
        k = np.concatenate(self.parts_k) if self.parts_k else np.empty(0, np.uint64)
        self.parts_k = []
        c = np.concatenate(self.parts_c) if self.parts_c else np.empty(0, np.int64)
        self.parts_c = []
        o = np.argsort(k, kind="stable")
        k = k[o]
        c = c[o]
        del o
        if k.size:
            st = np.ones(k.size, bool)
            st[1:] = k[1:] != k[:-1]
            idx = np.flatnonzero(st)
            del st
            k = k[idx]
            c = np.add.reduceat(c.astype(np.int64, copy=False), idx)
        self.key, self.cnt = k.astype(np.int64), c.astype(np.int64, copy=False)
        return self

    def lookup(self, keys):
        pos = np.searchsorted(self.key, keys)
        pos = np.minimum(pos, max(self.key.size - 1, 0))
        if self.key.size == 0:
            return np.zeros(np.shape(keys), np.int64)
        return np.where(self.key[pos] == keys, self.cnt[pos], 0)

    def cells_of(self, u):
        """-> (start, stop) of each account's cells in the sorted table."""
        u = np.asarray(u, np.int64)
        sh = self.gb + self.bb
        return np.searchsorted(self.key, u << sh), np.searchsorted(self.key, (u + 1) << sh)


def lam_minute(P, lo, hi):
    """v3 chance per pair: sum over shared (scope, minute) of nA * nB, then / 60 (P built with block_s = 60)."""
    out = np.zeros(len(lo), np.float64)
    if len(lo) == 0:
        return out
    s0, s1 = P.cells_of(lo)
    s0b, s1b = P.cells_of(hi)
    # iterate over the account with fewer cells (an integer sum: order cannot change it)
    swap = (s1b - s0b) < (s1 - s0)
    a_s0 = np.where(swap, s0b, s0)
    a_n = np.where(swap, s1b - s0b, s1 - s0)
    other = np.where(swap, lo, hi)
    tot = np.zeros(len(lo), np.int64)
    for a, b in _chunks(a_n, LAMBDA_CHUNK):
        r, off = _expand(a_n[a:b])
        pi = r + a
        ci = a_s0[pi] + off
        key = P.key[ci]
        low = key & ((1 << (P.gb + P.bb)) - 1)
        nb = P.lookup((other[pi] << (P.gb + P.bb)) | low)
        # integer products summed in float64: exact while a pair's sum stays below 2**53
        tot[a:b] += np.rint(np.bincount(pi - a, weights=P.cnt[ci] * nb, minlength=b - a)).astype(np.int64)
    return tot / 60


def lam_hour(P, lo, hi, p_same, p_adj):
    """v4c chance per pair, summed over the LOWER account's (scope, hour) cells in ascending order with the same
    float operations as same_window_calib.pair_table, so the doubles are identical."""
    out = np.zeros(len(lo), np.float64)
    if len(lo) == 0:
        return out
    s0, s1 = P.cells_of(lo)
    n = s1 - s0
    hi = np.asarray(hi, np.int64)
    for a, b in _chunks(n, LAMBDA_CHUNK):
        r, off = _expand(n[a:b])
        pi = r + a
        ci = s0[pi] + off
        key = P.key[ci]
        na = P.cnt[ci]
        low = key & ((1 << (P.gb + P.bb)) - 1)
        base = hi[pi] << (P.gb + P.bb)
        nb0 = P.lookup(base | low)
        nbm = P.lookup(base | (low - 1))          # block - 1 (block 0 maps to key +1 - 1 = no match below 1)
        nbp = P.lookup(base | (low + 1))
        # na * (nb_h * p_same + (nb_{h-1} + nb_{h+1}) * p_adj), as the plain loop
        term = na * (nb0 * p_same + (nbm + nbp) * p_adj)
        out[a:b] += np.bincount(pi - a, weights=term, minlength=b - a)
    return out


# ---------------------------------------------------------------- whole-array flaggers (small data, tests)
def v3_flag_cores(g, t, u, C, n_accounts=None):
    """ST-13 v3 on arrays -> (flagged account indices, component sizes, pairs with any shared second)."""
    g, t, u = (np.asarray(x, np.int64) for x in (g, t, u))
    keys, _ = second_pair_keys(g, t, u, C.V3_MAX_ACCOUNTS_PER_SECOND)
    k, obs = count_keys(keys)
    m = obs >= C.V3_PREFILTER_MIN_OBS
    lo, hi = split_key(k[m])
    lo_e, hi_e = v3_edges(lo, hi, obs[m], g, t, u, C, n_accounts)
    nodes, alive = kcore(lo_e, hi_e, C.CORE_K)
    return nodes, component_sizes(lo_e[alive], hi_e[alive]), int(k.size)


def v3_edges(lo, hi, obs, g, t, u, C, n_accounts=None, profiles=None):
    assert 1 - np.exp(-1 / C.V3_CHANCE_BLOCK_S) > C.V3_EDGE_P and C.V3_PREFILTER_MIN_OBS == 2
    if profiles is None:
        profiles = _profiles(g, t, u, C.V3_CHANCE_BLOCK_S, n_accounts, np.unique(np.concatenate([lo, hi])))
    lam = lam_minute(profiles, lo, hi)
    p = poisson_sf_vec(obs, lam, (C.V3_EDGE_P,))
    e = p < C.V3_EDGE_P
    return lo[e], hi[e]


def _profiles(g, t, u, block_s, n_accounts, accounts):
    n_accounts = int(max(u.max(initial=0), accounts.max(initial=0)) + 1) if n_accounts is None else n_accounts
    want = np.zeros(n_accounts, bool)
    want[accounts] = True
    b0 = int(t.min()) // block_s if t.size else 0
    nb = (int(t.max()) // block_s - b0 + 1) if t.size else 1
    P = Profiles(block_s, n_accounts, int(g.max(initial=0)) + 1, b0, nb, want)
    P.add(g, t, u)
    return P.finish()


def window_probs(w, b):
    """same_window_hour._probs: exact for two whole-second times uniform in blocks of b seconds."""
    same = (b * (2 * w + 1) - w * (w + 1)) / (b * b)
    adj = (w * (w + 1) / 2) / (b * b)
    return same, adj


def v4_pair_table(g, t, u, C, n_accounts=None, w=None):
    """ST-13 v4c step 1 on arrays -> (lo, hi, obs, P) for pairs with obs >= V4_MIN_OBS, pairs seen."""
    w = C.V4_W if w is None else w
    g, t, u = (np.asarray(x, np.int64) for x in (g, t, u))
    keys, _ = window_pair_keys(g, t, u, w, C.V4_MAX_IN_WINDOW)
    k, obs = count_keys(keys)
    m = obs >= C.V4_MIN_OBS
    lo, hi = split_key(k[m])
    P = v4_pvalues(lo, hi, obs[m], C, _profiles(g, t, u, C.V4_BLOCK_S, n_accounts,
                                                  np.unique(np.concatenate([lo, hi]))), w)
    return lo, hi, obs[m], P, int(k.size)


def v4_pvalues(lo, hi, obs, C, profiles, w=None):
    w = C.V4_W if w is None else w
    ps, pa = window_probs(w, C.V4_BLOCK_S)
    lam = lam_hour(profiles, lo, hi, ps, pa)
    return poisson_sf_vec(obs, lam, C.V4_CUT_GRID)


def v4_core(lo, hi, P, cut, k):
    e = P < cut
    nodes, alive = kcore(lo[e], hi[e], k)
    return nodes, component_sizes(lo[e][alive], hi[e][alive])
