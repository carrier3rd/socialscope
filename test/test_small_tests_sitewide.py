"""Edison sitewide (scripts/small_tests/sitewide), on synthetic data only. Dec 6 2026.

The numpy versions must flag exactly what the plain-Python Edison 1 functions flag (imported, never edited):
  ST-13 v3   sw_pairs.v3_flag_cores      == same_second_pairs.flag_cores
  ST-13 v4c  sw_pairs.v4_pair_table/core == same_window_calib.pair_table/core (pairs, counts, P, cores per cut)
  ST-01      sw_rhythm.sec_flags         == st01_rhythm.flags "SEC"
             sw_rhythm.min2_flags        == st01_min_session.min2 (same random offsets)
on random rows with planted operations and shuffled copies, plus edge cases (empty day, one account, ties at the
window edge and at the busy cap, day boundaries between files) and the sitewide machinery (day streaming, bucket
spill, the exact planted-run delta, the driver end to end with no account key in its output).
Skips cleanly when numpy is missing; the .npz.zst reader test also needs zstandard.
"""
import json
import os
import random
import shutil
import sys
import tempfile
import unittest

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None
try:
    import zstandard  # noqa: F401
except ImportError:  # pragma: no cover
    zstandard = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SMALL = os.path.join(ROOT, "scripts", "small_tests")
SW = os.path.join(SMALL, "sitewide")
T0 = 1785542400          # 2026-08-01 00:00 UTC (synthetic times only)
DAY = 86400


def mods():
    for p in (SW, SMALL):
        if p not in sys.path:
            sys.path.insert(0, p)
    import swcommon, sw_pairs, sw_rhythm, sw_run  # noqa: E401
    import same_second_pairs, same_window_calib, st01_rhythm, st01_min_session, rhythm_reference  # noqa: E401
    return swcommon, sw_pairs, sw_rhythm, sw_run, same_second_pairs, same_window_calib, st01_rhythm, \
        st01_min_session, rhythm_reference


def background(seed, n_acc=700, days=3, bursts=5, burst_rows=600):
    """Heavy-tailed accounts at random times plus a few live-thread bursts (so the busy caps are reached)."""
    rnd = random.Random(seed)
    names = [f"acct{i:04d}" for i in range(n_acc)]
    rows = []
    for nm in names:
        for _ in range(min(int(rnd.paretovariate(1.2) * 5), 400)):
            rows.append((nm, T0 + rnd.randrange(days * DAY)))
    for _ in range(bursts):
        t = T0 + rnd.randrange(days * DAY)
        for _ in range(burst_rows):
            rows.append((rnd.choice(names[:200]), t + rnd.randrange(300)))
    return rows


def to_arrays(rows):
    """(name, t) rows sorted by (t, name) -> dense ids in name order (so 'lower id' means the same in both)."""
    rows = sorted(rows, key=lambda r: (r[1], r[0]))
    ids = sorted({u for u, _ in rows})
    idx = {u: i for i, u in enumerate(ids)}
    u = np.array([idx[x] for x, _ in rows], np.int64)
    t = np.array([x for _, x in rows], np.int64)
    return rows, ids, u, t


@unittest.skipIf(np is None, "numpy not installed")
class Constants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, cls.SP, cls.SR, cls.RUN, cls.SSP, cls.SWC, cls.ST1, cls.MIN2, cls.RR = mods()
        cls.C = cls.S.load_constants()

    def test_values_equal_edison1(self):
        C = self.C
        import same_window_pairs as SWP
        self.assertEqual((C.V3_EDGE_P, C.CORE_K), (self.SSP.EDGE_P, self.SSP.CORE_K))
        self.assertEqual(C.V4_MAX_IN_WINDOW, SWP.MAX_IN_WINDOW)
        self.assertEqual(C.V3_MAX_ACCOUNTS_PER_SECOND, 50)
        self.assertEqual((C.V4_MIN_OBS, tuple(C.V4_CUT_GRID), tuple(C.V4_NULLS)),
                         (self.SWC.MIN_OBS, tuple(self.SWC.CUT_GRID), tuple(self.SWC.NULLS)))
        self.assertEqual(C.V4_BLOCK_S, self.SWC.BLOCK_S)
        self.assertEqual(tuple(C.V3_SCENARIOS), tuple(self.SSP.SCENARIOS))
        self.assertEqual(tuple(C.V4_SCENARIOS), tuple(SWP.SCENARIOS))
        self.assertEqual((C.MIN_POSTS, C.ALPHA, C.RHYTHM_SIZE, tuple(C.PLANT_SEEDS)),
                         (self.ST1.MIN_POSTS, self.ST1.ALPHA, self.ST1.SIZE, tuple(self.ST1.SEEDS)))
        self.assertEqual((C.FINE_BINS_AT, C.SESSION_GAP_S, C.N_SHIFTS, C.NULL_SEED),
                         (self.RR.FINE_BINS_AT, self.MIN2.SESSION_GAP_S, self.MIN2.N_SHIFTS, self.MIN2.NULL_SEED))
        self.assertEqual(self.SP.window_probs(10, 3600), self.SWC._probs(10))
        self.assertEqual(C.SCOPE, "subreddit")

    def test_constants_module_is_data_only(self):
        with open(os.path.join(SW, "sw_constants.py"), encoding="utf-8") as fh:
            src = fh.read()
        self.assertNotIn("def ", src)
        self.assertNotIn("import ", src)

    def test_edited_constants_are_refused(self):
        d = tempfile.mkdtemp()
        try:
            for f in ("sw_constants.py", "sw_constants_lock.py"):
                shutil.copy(os.path.join(SW, f), d)
            self.S.load_constants(d)                      # unchanged copy loads
            p = os.path.join(d, "sw_constants.py")
            with open(p, encoding="utf-8") as fh:
                src = fh.read().replace("V4_W = 10", "V4_W = 11")
            with open(p, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(src)
            with self.assertRaises(SystemExit):
                self.S.load_constants(d)
        finally:
            shutil.rmtree(d)

    def test_locked_and_sealed_months_refused(self):
        for m in ("2026-10", "2026-11", "2026-12", "2027-01"):
            with self.assertRaises(SystemExit):
                self.S.check_month(self.C, m)
        self.assertEqual(self.S.check_month(self.C, "2026-06"), [])
        self.assertEqual(len(self.S.check_month(self.C, "2026-09")), 1)    # development only

    def test_driver_refuses_locked_month_before_reading(self):
        with self.assertRaises(SystemExit):
            self.RUN.main(["/nonexistent", "/nonexistent", "/nonexistent/x.json", "2026-11"])


@unittest.skipIf(np is None, "numpy not installed")
class Statistics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, cls.SP, cls.SR, cls.RUN, cls.SSP, cls.SWC, cls.ST1, cls.MIN2, cls.RR = mods()
        cls.C = cls.S.load_constants()

    def test_poisson_vector_matches_plain(self):
        rnd = random.Random(3)
        ks, ls = [], []
        for _ in range(4000):
            k = rnd.randint(0, 60)
            lam = rnd.choice([0.0, 1e-6, 1e-3, 0.03, 0.5, 2.0, 10.0, 50.0, 800.0]) * rnd.uniform(0.2, 2.0)
            ks.append(k); ls.append(lam)
        ks += [1, 2, 3, 1000, 5]; ls += [1 / 60, 2 / 60, 0.0, 900.0, 5.0]
        cuts = (self.C.V3_EDGE_P,) + tuple(self.C.V4_CUT_GRID)
        p = self.S.poisson_sf_vec(ks, ls, cuts)
        for k, lam, v in zip(ks, ls, p):
            ref = self.SSP.poisson_sf(k, lam)
            if k > lam or lam <= 0 or k <= 0:
                self.assertTrue(v == ref or abs(v - ref) <= 1e-12 * max(ref, 1e-300), (k, lam, v, ref))
            else:
                self.assertGreater(ref, 0.5)
            for c in cuts:
                self.assertEqual(v < c, ref < c, (k, lam, c))

    def test_one_shared_second_can_never_be_a_v3_edge(self):
        self.assertGreater(self.SSP.poisson_sf(1, 1 / 60), self.C.V3_EDGE_P)

    def test_chi2_bit_identical_and_tails_exact(self):
        rnd = random.Random(4)
        for bins in (6, 60):
            rows = []
            for _ in range(500):
                n = rnd.randint(30, 299) if bins == 6 else rnd.randint(300, 900)   # Edison's bin rule
                skew = rnd.random()
                vals = [rnd.randrange(bins) if rnd.random() > skew * 0.3 else 0 for _ in range(n)]
                rows.append(np.bincount(vals, minlength=bins))
            cnt = np.array(rows)
            n = cnt.sum(1)
            stat = self.S.chi2_stat_rows(cnt, n)
            for row, nn, s in zip(cnt, n, stat):
                # the plain function itself, on times that land in these bins (period 3600)
                ts = [b * (3600 // bins) for b in range(bins) for _ in range(int(row[b]))]
                self.assertEqual(s, self.MIN2.chi2_stat(ts))
            c, ev = self.S.chi2_tail_flags(stat, bins, self.C.ALPHA)
            for s, cc, ee in zip(stat, c, ev):
                p = self.RR._gammaincc((bins - 1) / 2, s / 2)
                self.assertEqual((cc, ee), (p < self.C.ALPHA, p > 1 - self.C.ALPHA))
            # right at the critical values
            for target in (self.C.ALPHA, 1 - self.C.ALPHA):
                cr = self.S._crit(bins, target)
                xs = np.array([cr * (1 + d) for d in (-1e-12, -1e-15, 0.0, 1e-15, 1e-12)])
                c, ev = self.S.chi2_tail_flags(xs, bins, self.C.ALPHA)
                for x, cc, ee in zip(xs, c, ev):
                    p = self.RR._gammaincc((bins - 1) / 2, x / 2)
                    self.assertEqual((cc, ee), (p < self.C.ALPHA, p > 1 - self.C.ALPHA))

    def test_kcore_and_components(self):
        # a 4-clique (3-core), a pendant on it, and a separate triangle (not a 3-core)
        lo = np.array([0, 0, 0, 1, 1, 2, 3, 10, 10, 11])
        hi = np.array([1, 2, 3, 2, 3, 3, 4, 11, 12, 12])
        nodes, alive = self.S.kcore(lo, hi, 3)
        self.assertEqual(nodes.tolist(), [0, 1, 2, 3])
        self.assertEqual(self.S.component_sizes(lo, hi), [5, 3])
        self.assertEqual(self.S.kcore(np.array([], np.int64), np.array([], np.int64), 3)[0].size, 0)


@unittest.skipIf(np is None, "numpy not installed")
class SameAsPlainPython(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, cls.SP, cls.SR, cls.RUN, cls.SSP, cls.SWC, cls.ST1, cls.MIN2, cls.RR = mods()
        cls.C = cls.S.load_constants()

    def _v3_same(self, rows):
        rows, ids, u, t = to_arrays(rows)
        f, comps = self.SSP.flag_cores(rows)
        nodes, comps2, _ = self.SP.v3_flag_cores(np.zeros(u.size, np.int64), t, u, self.C)
        self.assertEqual({ids[i] for i in nodes}, f)
        self.assertEqual(comps2, comps)
        return f

    def _v4_same(self, rows, w=10):
        rows, ids, u, t = to_arrays(rows)
        idx = {x: i for i, x in enumerate(ids)}
        tab, seen = self.SWC.pair_table([(idx[x], tt) for x, tt in rows], w)
        lo, hi, obs, P, seen2 = self.SP.v4_pair_table(np.zeros(u.size, np.int64), t, u, self.C, w=w)
        self.assertEqual(seen2, seen)
        mine = {(int(a), int(b)): (int(o), float(p)) for a, b, o, p in zip(lo, hi, obs, P)}
        self.assertEqual(set(mine), set(tab))
        for k, (o, p) in tab.items():
            self.assertEqual(mine[k][0], o)
            if p <= 0.5:
                self.assertEqual(mine[k][1], p)
        flagged_any = 0
        for cut in self.C.V4_CUT_GRID:
            fo, co = self.SWC.core(tab, cut)
            fn, cn = self.SP.v4_core(lo, hi, P, cut, self.C.CORE_K)
            self.assertEqual(set(fn.tolist()), fo)
            self.assertEqual(cn, co)
            flagged_any += len(fo)
        return flagged_any

    def test_v3_planted_and_shuffled(self):
        rows = background(11)
        times = [t for _, t in rows]
        hits = 0
        for i, (name, n_ops, size, ev, mode, jit) in enumerate(self.C.V3_SCENARIOS):
            for seed in (1, 2):
                allrows, names = self.SSP.plant(rows, random.Random(100 + seed), n_ops, size, ev, mode, jit, name, times)
                hits += len(self._v3_same(allrows) & names)
        self.assertGreater(hits, 0)             # the planted groups are found (by both)
        rnd = random.Random(1)
        self._v3_same([(u, t - t % 60 + rnd.randrange(60)) for u, t in rows])

    def test_v4c_planted_and_shuffled(self):
        rows = background(12)
        times = [t for _, t in rows]
        for name, n_ops, size, ev, mode, jit in self.C.V4_SCENARIOS[:5]:
            allrows, _ = self.SSP.plant(rows, random.Random(101), n_ops, size, ev, mode, jit, name, times)
            self._v4_same(allrows)
        for blk, seed in ((60, 1), (3600, 2)):
            rnd = random.Random(seed)
            self._v4_same([(u, t - t % blk + rnd.randrange(blk)) for u, t in rows])
        self._v4_same(rows, w=0)
        self._v4_same(rows, w=30)

    def test_v4c_ties_at_window_edge_and_cap(self):
        rows = []
        for k in range(4):                     # A and B exactly W apart, W + 1 apart, and at the same second
            base = T0 + k * 1000
            rows += [("A", base), ("B", base + 10), ("C", base + 11), ("D", base + 11), ("E", base)]
        base = T0 + 9000                        # a window with exactly 50 earlier comments, then one with 51
        rows += [(f"x{j:02d}", base) for j in range(50)] + [("y", base + 5)] + [("z", base + 5)]
        rows += [("A", base + 40), ("B", base + 40), ("A", base + 41), ("B", base + 41), ("C", base + 41)]
        self._v4_same(rows)
        self._v3_same(rows)
        rows2 = [(f"x{j:02d}", T0 + 7) for j in range(51)] + [(f"x{j:02d}", T0 + 8) for j in range(50)]
        self._v3_same(rows2)

    def test_one_account_and_empty(self):
        rows = [("solo", T0 + i) for i in range(100)]
        self.assertEqual(self._v3_same(rows), set())
        self.assertEqual(self._v4_same(rows), 0)
        e = np.empty(0, np.int64)
        nodes, comps, n = self.SP.v3_flag_cores(e, e, e, self.C)
        self.assertEqual((nodes.size, comps, n), (0, [], 0))
        lo, hi, obs, P, n = self.SP.v4_pair_table(e, e, e, self.C)
        self.assertEqual((lo.size, n), (0, 0))

    def test_sec_and_min2_same_as_plain(self):
        C = self.C
        rnd = random.Random(21)
        t0, t1 = T0, T0 + 21 * DAY
        accts = {}
        counts = [rnd.randint(30, 700) for _ in range(200)]
        for name in ("sched_exact", "sched_quarter", "office_keller"):
            accts.update(self.ST1.plant(random.Random(101), name, counts, t0, t1))
        accts.update(self.MIN2.plant_every15(random.Random(102), counts, t0, t1))
        for i in range(60):                     # ordinary and bursty accounts
            n = rnd.randint(25, 500)
            ts = []
            while len(ts) < n:
                s = rnd.randrange(t0, t1)
                for _ in range(rnd.randint(1, 15)):
                    ts.append(s + rnd.randrange(600))
            accts[f"r{i}"] = ts[:n]
        names = list(accts)
        acc = np.concatenate([np.full(len(accts[k]), i) for i, k in enumerate(names)])
        t = np.concatenate([np.array(accts[k], np.int64) for k in names])
        sec = self.SR.sec_flags(acc, t, len(names), C)
        for i, k in enumerate(names):
            ts = accts[k]
            ref = len(ts) >= C.MIN_POSTS and "SEC" in self.ST1.flags(ts)
            self.assertEqual(bool(sec[i]), ref, k)

        def offsets_for(a, nsess):
            r = random.Random(1000 + a)
            return [[r.randrange(*C.SHIFT_RANGE) for _ in range(nsess)] for _ in range(C.N_SHIFTS)]
        m2, plain = self.SR.min2_flags(acc, t, len(names), C, offsets_for)
        flagged = 0
        for i, k in enumerate(names):
            ts = accts[k]
            if len(ts) < C.MIN_POSTS:
                self.assertFalse(m2[i])
                continue
            ref_plain = self.RR.chi2_uniform_p([x % 3600 for x in ts], 3600) < C.ALPHA
            self.assertEqual(bool(plain[i]), ref_plain, k)
            ref = self.MIN2.min2(ts, random.Random(1000 + i))
            self.assertEqual(bool(m2[i]), ref, k)
            flagged += ref
        self.assertGreater(flagged, 0)
        self.assertGreater(int(plain.sum()), flagged - 1)

    def test_dup_rank_and_independent_redraws(self):
        """dup_rank counts repeats within runs of equal rows (it returned all zeros before Dec 7 2026), so an
        account's comments in one second get separate re-drawn times."""
        a = np.array([1, 1, 1, 2, 2, 3, 3, 3, 3])
        b = np.array([5, 5, 6, 6, 6, 7, 7, 8, 8])
        self.assertEqual(self.SR.dup_rank(a).tolist(), [0, 1, 2, 0, 1, 0, 1, 2, 3])
        self.assertEqual(self.SR.dup_rank(a, b).tolist(), [0, 1, 0, 0, 1, 0, 1, 0, 1])
        self.assertEqual(self.SR.dup_rank(np.array([4])).tolist(), [0])
        t = np.full(40, 1780272000 + 7, np.int64)
        h = np.full(40, 12345, np.uint64)
        r = self.SR.redraw(t, 60, h, self.SR.dup_rank(t), 1)
        self.assertGreater(np.unique(r).size, 15)          # 40 independent draws over 60 seconds
        self.assertTrue(np.all(r // 60 == t // 60))

    def test_rhythm_edge_cases(self):
        C = self.C
        e = np.empty(0, np.int64)
        self.assertEqual(self.SR.sec_flags(e, e, 0, C).size, 0)
        m2, pl = self.SR.min2_flags(e, e, 0, C, lambda a, n: None)
        self.assertEqual((m2.size, pl.size), (0, 0))
        acc = np.zeros(29, np.int64)            # one account under MIN_POSTS, perfectly clumped
        t = T0 + np.arange(29) * 3600
        self.assertFalse(self.SR.sec_flags(acc, t, 1, C)[0])
        self.assertFalse(self.SR.min2_flags(acc, t, 1, C, lambda a, n: None)[0][0])


@unittest.skipIf(np is None, "numpy not installed")
class Sitewide(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, cls.SP, cls.SR, cls.RUN, cls.SSP, cls.SWC, cls.ST1, cls.MIN2, cls.RR = mods()
        cls.C = cls.S.load_constants()

    def _rows(self, seed=5, n=20000, days=4, n_acc=600, n_sub=7):
        rng = np.random.default_rng(seed)
        t = T0 + rng.integers(0, days * DAY, n)
        g = rng.choice(n_sub, n, p=np.arange(n_sub, 0, -1) / np.arange(n_sub, 0, -1).sum())
        u = (rng.pareto(1.1, n) * 30).astype(np.int64) % n_acc
        # midnight crossings: pairs 1-9 s apart across every day boundary
        for d in range(1, days):
            b = T0 + d * DAY
            t = np.concatenate([t, [b - 3, b - 1, b + 2, b + 6, b - 10, b]])
            g = np.concatenate([g, [0, 0, 0, 0, 1, 1]])
            u = np.concatenate([u, [1, 2, 1, 2, 3, 4]])
        return g.astype(np.int64), t.astype(np.int64), u.astype(np.int64)

    def test_day_stream_equals_whole_array(self):
        g, t, u = self._rows()
        for kind, w, cap, fn in (("v4", 10, 50, lambda: self.SP.window_pair_keys(g, t, u, 10, 50)[0]),
                                 ("v3", 0, 50, lambda: self.SP.second_pair_keys(g, t, u, 50)[0]),
                                 ("v4", 30, 5, lambda: self.SP.window_pair_keys(g, t, u, 30, 5)[0])):
            ds = self.SP.DayStream(kind, w, cap)
            parts = []
            day = t // DAY
            for d in range(int(day.min()), int(day.max()) + 2):   # includes an empty trailing day
                m = day == d
                if d == int(day.min()) + 2:                        # an empty day in the middle of the stream
                    parts.append(ds.feed(g[m][:0], t[m][:0], u[m][:0]))
                parts.append(ds.feed(g[m], t[m], u[m]))
            a = self.SP.count_keys(np.concatenate(parts))
            b = self.SP.count_keys(fn())
            self.assertTrue(np.array_equal(a[0], b[0]) and np.array_equal(a[1], b[1]), kind)

    def test_day_stream_refuses_out_of_order_days(self):
        ds = self.SP.DayStream("v4", 10, 50)
        ds.feed(np.array([0]), np.array([T0 + 100]), np.array([1]))
        with self.assertRaises(ValueError):
            ds.feed(np.array([0]), np.array([T0 + 100]), np.array([2]))

    def test_scope_separates_subreddits(self):
        t = np.array([T0, T0, T0 + 1, T0 + 1])
        u = np.array([1, 2, 1, 2])
        self.assertEqual(self.SP.window_pair_keys(np.array([0, 1, 0, 1]), t, u, 10, 50)[0].size, 0)
        self.assertEqual(self.SP.window_pair_keys(np.array([0, 0, 0, 0]), t, u, 10, 50)[0].size, 4)
        self.assertEqual(self.SP.second_pair_keys(np.array([0, 1, 0, 1]), t, u, 50)[0].size, 0)

    def test_spill_reduce_equals_in_memory(self):
        g, t, u = self._rows(seed=6)
        d = tempfile.mkdtemp()
        try:
            sp = self.SP.PairSpill(d, 600, n_buckets=8)
            ds = self.SP.DayStream("v4", 10, 50)
            day = t // DAY
            for x in np.unique(day):
                m = day == x
                sp.add(ds.feed(g[m], t[m], u[m]))
            lo, hi, obs, seen = sp.reduce(3)
            k, c = self.SP.count_keys(self.SP.window_pair_keys(g, t, u, 10, 50)[0])
            self.assertEqual(seen, k.size)
            m = c >= 3
            got = self.SP.pair_key(lo, hi)
            o = np.argsort(got)
            self.assertTrue(np.array_equal(got[o], k[m]) and np.array_equal(obs[o], c[m]))
            self.assertEqual([f for f in os.listdir(d) if f.endswith(".bin")], [])
        finally:
            shutil.rmtree(d)

    def test_scoped_lambda_matches_plain_per_subreddit(self):
        """With one scope per subreddit, lambda is the plain lambda of each subreddit's own cells, summed."""
        g, t, u = self._rows(seed=8, n=6000, n_acc=120, n_sub=3)
        keys, _ = self.SP.window_pair_keys(g, t, u, 10, 50)
        k, obs = self.SP.count_keys(keys)
        lo, hi = self.SP.split_key(k)
        for block in (3600, 60):                  # v4c (hour) and v4e (minute, design section 15)
            P = self.SP._profiles(g, t, u, block, None, np.unique(np.concatenate([lo, hi])))
            ps, pa = self.SP.window_probs(10, block)
            lam = self.SP.lam_hour(P, lo, hi, ps, pa)
            nb = 5 * DAY // block
            for j in random.Random(1).sample(range(lo.size), 200):
                a, b = int(lo[j]), int(hi[j])
                ref = 0.0
                for s in range(3):
                    ha = np.bincount(t[(g == s) & (u == a)] // block - T0 // block, minlength=nb)
                    hb = np.bincount(t[(g == s) & (u == b)] // block - T0 // block, minlength=nb)
                    hb = np.concatenate([[0], hb, [0]])
                    ref += float(sum(ha[h] * (hb[h + 1] * ps + (hb[h] + hb[h + 2]) * pa)
                                     for h in np.flatnonzero(ha)))
                self.assertAlmostEqual(lam[j], ref, delta=1e-12 * max(ref, 1), msg=block)

    def _write_month(self, d, rng, days=6):
        """Synthetic acts day files (plain .npz): 12 subreddits, 1,500 accounts, posts and a == 0 rows mixed in."""
        os.makedirs(os.path.join(d, "acts"))
        hashes = rng.integers(1, 2**63, 1500, dtype=np.int64).astype(np.uint64)
        subs = rng.integers(1, 2**63, 12, dtype=np.int64).astype(np.uint64)
        T6 = 1780272000                          # 2026-06-01 (a month no lock covers)
        for dd in range(days):
            n = 9000
            t = T6 + dd * DAY + rng.integers(0, DAY, n)
            a = hashes[(rng.pareto(1.0, n) * 40).astype(np.int64) % 1500]
            s = subs[rng.choice(12, n, p=np.arange(12, 0, -1) / 78)]
            fl = np.where(rng.random(n) < 0.05, 1, 0).astype(np.uint16)
            a[rng.random(n) < 0.03] = 0
            o = np.lexsort((t, s))
            np.savez(os.path.join(d, "acts", time_name(T6 + dd * DAY) + ".npz"),
                     t=t[o].astype(np.uint32), a=a[o], s=s[o], th=np.zeros(n, np.uint64), fl=fl[o])
        return hashes, subs

    def test_driver_end_to_end_no_keys_in_output(self):
        rng = np.random.default_rng(9)
        d = tempfile.mkdtemp()
        try:
            hashes, subs = self._write_month(d, rng)
            out = os.path.join(d, "out.json")
            res = self.RUN.main([d, os.path.join(d, "work"), out, "2026-06"])
            self.assertEqual(res["days"], 6)
            self.assertEqual(res["development_only_because"], [])
            self.assertIn(res["v4c"]["chosen_cut"], list(self.C.V4_CUT_GRID) + [None])
            self.assertEqual(res["v4c"]["chance_block_s"], 3600)
            self.assertNotIn("v4e", res)                 # taken out of the run Dec 7 2026
            self.assertTrue(all("v4e" not in p for p in res["planted"]))
            for p in res["planted"]:                     # exact counts beside the rounded recall
                e = p.get("edge_p") or p["1e-03"]
                self.assertAlmostEqual(e["recall"], round(e["planted_flagged"] / p["planted_accounts"], 3))
            self.assertTrue(res["planted"])
            st = res["st01"]
            self.assertIn("SEC", st["real"])
            self.assertEqual(len(st["planted"]), 9)
            exact = [p for p in st["planted"] if p["scenario"] == "sched_exact"]
            self.assertTrue(all(p["sec_recall"] == 1.0 for p in exact))
            v3 = [p for p in res["planted"] if p["test"] == "v3" and p["scenario"] == "small_exact"]
            self.assertGreaterEqual(sum(p["edge_p"]["recall"] for p in v3) / 3, 0.5, v3)
            cross = [p for p in res["planted"] if p["scenario"] == "cross_sub_exact"]
            self.assertTrue(all(p.get("edge_p", p.get("1e-03", {})).get("recall", 0) == 0.0 for p in cross), cross)
            with open(out, encoding="utf-8") as fh:
                text = fh.read()
            for h in list(hashes[:200]) + list(subs):
                self.assertNotIn(str(int(h)), text)
                self.assertNotIn(format(int(h), "x"), text)
            # a rerun reuses the finished stages and gives the same numbers
            res2 = self.RUN.main([d, os.path.join(d, "work"), os.path.join(d, "out2.json"), "2026-06"])
            for k in ("v3", "v4c", "planted"):
                self.assertEqual(json.dumps(res2[k], sort_keys=True), json.dumps(res[k], sort_keys=True))
            self.assertEqual(res2["st01"], res["st01"])
        finally:
            shutil.rmtree(d)

    def test_plant_delta_equals_full_recount(self):
        """The planted-run shortcut (recount only the home subreddits) equals counting everything again."""
        rng = np.random.default_rng(3)
        g, t, u = self._rows(seed=4, n=15000, days=3, n_acc=400, n_sub=6)
        n_real = 400
        # planted: 10 accounts co-posting in subreddits 0 and 2, plus pushing one busy window over the cap
        gp, tp, up = [], [], []
        for e in range(40):
            tt = int(T0 + rng.integers(0, 3 * DAY))
            sg = int(rng.choice([0, 2]))
            for m in rng.choice(10, 3, replace=False):
                gp.append(sg); tp.append(tt); up.append(n_real + int(m))
        busy = int(t[g == 0][100])
        for j in range(60):
            gp.append(0); tp.append(busy); up.append(n_real + 10 + j % 5)
        gp, tp, up = (np.array(x, np.int64) for x in (gp, tp, up))
        G, T, U = np.concatenate([g, gp]), np.concatenate([t, tp]), np.concatenate([u, up])
        for test, cap, w, mn in (("v3", 50, 0, 2), ("v4", 50, 10, 3)):
            f = ((lambda a, b, c: self.SP.second_pair_keys(a, b, c, cap)[0]) if test == "v3"
                 else (lambda a, b, c: self.SP.window_pair_keys(a, b, c, w, cap)[0]))
            kr, cr = self.SP.count_keys(f(g, t, u))
            ka, ca = self.SP.count_keys(f(G, T, U))
            H = np.isin(g, [0, 2])
            kh, ch = self.SP.count_keys(f(g[H], t[H], u[H]))
            HP = np.isin(G, [0, 2])
            khp, chp = self.SP.count_keys(f(G[HP], T[HP], U[HP]))
            real_c = cr[cr >= mn]
            real_k = kr[cr >= mn]

            def look(k, c, q):
                pos = np.minimum(np.searchsorted(k, q), k.size - 1)
                return np.where(k[pos] == q, c[pos], 0)
            new = real_c - look(kh, ch, real_k) + look(khp, chp, real_k)
            self.assertTrue(np.array_equal(new, look(ka, ca, real_k)), test)
            pl = self.SP.split_key(khp)[1] >= n_real
            full_pl = self.SP.split_key(ka)[1] >= n_real
            self.assertTrue(np.array_equal(khp[pl], ka[full_pl]) and np.array_equal(chp[pl], ca[full_pl]))
            # real pairs below the minimum never reach it once planted comments are added
            low = cr < mn
            self.assertTrue((look(ka, ca, kr[low]) < mn).all())

    @unittest.skipIf(zstandard is None, "zstandard not installed")
    def test_reads_acts_zst_format(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts", "kwstudy", "waves"))
        import wvcommon as W
        d = tempfile.mkdtemp()
        try:
            C = type("C", (), {"STAMP": {"constants_version": 2, "constants_sha256": "x"}})
            p = os.path.join(d, "2026-06-01.npz.zst")
            W.write_cols(p, {"t": np.array([1780272000, 1780272001, 1780272002, 1780272003], np.uint32),
                             "a": np.array([5, 0, 6, 7], np.uint64), "s": np.array([9, 9, 9, 9], np.uint64),
                             "th": np.zeros(4, np.uint64), "fl": np.array([0, 0, 1, 0], np.uint16)}, C)
            t, a, s = self.S.read_acts(p, self.C, 1780272000, 1780272003)
            self.assertEqual(t.tolist(), [1780272000])     # a == 0, post and out-of-month rows dropped
        finally:
            shutil.rmtree(d)


@unittest.skipIf(np is None, "numpy not installed")
class Redesign(unittest.TestCase):
    """Design section 17 (Dec 7 2026): v4f (jitter window), v4g (alignment), v4h (disparity backbone)."""

    @classmethod
    def setUpClass(cls):
        cls.S, cls.SP, cls.SR, cls.RUN, cls.SSP, cls.SWC, cls.ST1, cls.MIN2, cls.RR = mods()
        import sw_v4redesign
        cls.R = sw_v4redesign
        cls.C = cls.S.load_constants()

    def test_constants_v3(self):
        C = self.C
        self.assertEqual(C.VERSION, 3)
        self.assertEqual((C.V4F_W, C.V4F_BLOCK_S, C.V4G_W, C.V4H_W, C.V4G_MIN_ACTIVITIES), (5, 30, 10, 10, 10))
        self.assertEqual(tuple(C.V4F_NULLS), tuple(C.V4_NULLS) + (("jitter", 1), ("jitter", 2), ("jitter", 3)))
        self.assertEqual(tuple(C.V4F_CUT_GRID), tuple(C.V4_CUT_GRID))
        self.assertEqual(len(C.V4G_CUT_GRID), 14)
        self.assertEqual([round(c * 100) for c in C.V4G_CUT_GRID], list(range(95, 29, -5)))
        self.assertEqual(len(C.V4H_CUT_GRID), 10)
        self.assertAlmostEqual(C.V4H_CUT_GRID[0], 0.1)
        self.assertAlmostEqual(C.V4H_CUT_GRID[-1], 1e-10)

    def _days(self, g, t, u):
        day = t // DAY
        out = []
        for di, d in enumerate(np.unique(day)):
            m = day == d
            ids = (np.int64(di) << np.int64(40)) | np.arange(int(m.sum()), dtype=np.int64)
            out.append((int(d), g[m], t[m], u[m], ids))
        return out

    def _rows(self, seed, n=8000, days=3, n_acc=150, n_sub=4):
        rng = np.random.default_rng(seed)
        t = T0 + rng.integers(0, days * DAY, n)
        g = rng.choice(n_sub, n)
        u = (rng.pareto(1.1, n) * 10).astype(np.int64) % n_acc
        # a co-posting group so that every statistic has edges
        for e in range(60):
            tt = int(T0 + rng.integers(0, days * DAY))
            sg = int(rng.integers(n_sub))
            for m in rng.choice(6, 3, replace=False):
                t = np.append(t, tt + int(rng.integers(0, 3)))
                g = np.append(g, sg)
                u = np.append(u, n_acc - 1 - int(m))
        return g.astype(np.int64), t.astype(np.int64), u.astype(np.int64)

    def test_window_probs_5_30_by_brute_force(self):
        same = sum(abs(a - b) <= 5 for a in range(30) for b in range(30)) / 900
        adj = sum(abs(a - (b + 30)) <= 5 for a in range(30) for b in range(30)) / 900
        ps, pa = self.SP.window_probs(5, 30)
        self.assertAlmostEqual(ps, same, places=15)
        self.assertAlmostEqual(pa, adj, places=15)

    def test_v4f_lambda_by_brute_force(self):
        """lam = expected comment pairs within 5 s if every comment were uniform in its own 30-s block."""
        g, t, u = self._rows(1, n=3000, n_acc=60, n_sub=3)
        cand = self.R.pass1(self.C, self._days(g, t, u), 60, tempfile.mkdtemp(), True, False)
        lo, hi = cand["w5_lo"], cand["w5_hi"]
        self.assertGreater(lo.size, 5)
        P = self.SP._profiles(g, t, u, 30, None, np.unique(np.concatenate([lo, hi])))
        ps, pa = self.SP.window_probs(5, 30)
        lam = self.SP.lam_hour(P, lo, hi, ps, pa)
        for j in range(min(lo.size, 40)):
            a, b = int(lo[j]), int(hi[j])
            ref = 0.0
            for s in range(3):
                ba = t[(g == s) & (u == a)] // 30
                bb = t[(g == s) & (u == b)] // 30
                for x in ba:
                    for y in bb:
                        ref += ps if x == y else (pa if abs(int(x) - int(y)) == 1 else 0.0)
            self.assertAlmostEqual(lam[j], ref, delta=1e-12 * max(ref, 1))

    def test_event_stream_equals_window_pair_keys(self):
        g, t, u = self._rows(2)
        for w in (5, 10):
            es = self.R.EventStream(w, 50)
            parts = [es.feed(gg, tt, uu, ii) for _, gg, tt, uu, ii in self._days(g, t, u)]
            ev = self.R._cat_events(parts)
            a = self.SP.count_keys(self.SP.pair_key(ev[0], ev[1]))
            b = self.SP.count_keys(self.SP.window_pair_keys(g, t, u, w, 50)[0])
            self.assertTrue(np.array_equal(a[0], b[0]) and np.array_equal(a[1], b[1]), w)
            self.assertTrue((ev[0] < ev[1]).all())

    def test_shuffle_rows_equals_null_rows(self):
        g, t, u = self._rows(3, n=2000)
        cen = {"hashes": np.arange(1, 200, dtype=np.uint64) * np.uint64(7919),
               "subs": np.arange(1, 10, dtype=np.uint64) * np.uint64(104729)}
        ids = np.arange(t.size, dtype=np.int64)
        for kind in ("minute", "hour"):
            a = self.RUN.null_rows(g, t, u, cen, kind, 2)
            b = self.R.shuffle_rows(self.C, g, t, u, ids, cen, kind, 2)
            for x, y in zip(a, b[:3]):
                self.assertTrue(np.array_equal(x, y), kind)
        G, T, U, I = self.R.shuffle_rows(self.C, g, t, u, ids, cen, "jitter", 1)
        self.assertTrue(np.array_equal(T // 30, t[I] // 30))          # each comment stays in its 30-s block
        self.assertTrue(np.array_equal(U, u[I]) and np.array_equal(G, g[I]))
        self.assertFalse(np.array_equal(T, t[I]))

    def test_v4g_alignment_by_brute_force(self):
        """m = distinct comments of an account with a comment of the other within W (same subreddit); n = its
        comments in the subreddits where the pair co-posted."""
        g, t, u = self._rows(4, n=2500, n_acc=60, n_sub=3)
        days = self._days(g, t, u)
        cand = self.R.pass1(self.C, days, 60, tempfile.mkdtemp(), False, True)
        self.assertEqual(int(cand["w10_meta"][2]), 0)          # no busy-cap skips, so the brute force needs no cap
        st = self.R.pass2(self.C, days, 60, 3, T0, T0 + 4 * DAY, cand)
        agg = st["w10_agg"]
        lo, hi = cand["w10_lo"], cand["w10_hi"]
        self.assertGreater(lo.size, 5)
        for j in range(lo.size):
            a, b = int(lo[j]), int(hi[j])
            ia = np.flatnonzero(u == a)
            ib = np.flatnonzero(u == b)
            obs, ma, mb, subs = 0, set(), set(), set()
            for i in ia:
                for k in ib:
                    if g[i] == g[k] and abs(int(t[i]) - int(t[k])) <= 10:
                        obs += 1
                        ma.add(i); mb.add(k); subs.add(int(g[i]))
            na = int(np.isin(g[ia], list(subs)).sum())
            nb = int(np.isin(g[ib], list(subs)).sum())
            self.assertEqual((int(agg["obs"][j]), int(agg["m_lo"][j]), int(agg["m_hi"][j]), int(agg["n_lo"][j]),
                              int(agg["n_hi"][j])), (obs, len(ma), len(mb), na, nb))
            m, mn = self.R.v4g_parts(agg["m_lo"][j:j + 1], agg["m_hi"][j:j + 1], agg["n_lo"][j:j + 1],
                                     agg["n_hi"][j:j + 1])
            want_m = len(ma) if na < nb else (len(mb) if nb < na else max(len(ma), len(mb)))
            self.assertEqual((int(m[0]), int(mn[0])), (want_m, min(na, nb)))

    def test_v4g_cut_is_exact_and_needs_ten(self):
        st = {"lo": np.array([0, 1, 2]), "hi": np.array([1, 2, 0]), "m": np.array([3, 3, 9]),
              "mn": np.array([10, 10, 9])}
        self.assertEqual(self.R.edge_mask(self.C, "v4g", st, 0.30).tolist(), [True, True, False])
        self.assertEqual(self.R.edge_mask(self.C, "v4g", st, 0.35).tolist(), [False, False, False])

    def test_v4h_alpha_formula(self):
        lo = np.array([0, 0, 0, 1, 3])
        hi = np.array([1, 2, 3, 2, 4])
        w = np.array([10, 3, 5, 4, 7])
        alpha = self.R.v4h_alpha(lo, hi, w)
        s = {0: 18, 1: 14, 2: 7, 3: 12, 4: 7}
        k = {0: 3, 1: 2, 2: 2, 3: 2, 4: 1}

        def end(i, ww):
            return 1.0 if k[i] == 1 else (1 - ww / s[i]) ** (k[i] - 1)
        for j in range(5):
            ref = min(end(int(lo[j]), w[j]), end(int(hi[j]), w[j]))
            self.assertAlmostEqual(alpha[j], ref, places=15)
        self.assertEqual(alpha[4], min(1.0, (1 - 7 / 12) ** 1))       # node 4 has degree 1 -> its end gives 1
        self.assertEqual(self.R.v4h_alpha(np.array([0]), np.array([1]), np.array([5])).tolist(), [1.0])

    def test_copies_recompute_their_own_profiles(self):
        g, t, u = self._rows(5, n=4000, n_acc=80, n_sub=3)
        cen = {"hashes": np.arange(1, 81, dtype=np.uint64) * np.uint64(7919),
               "subs": np.arange(1, 4, dtype=np.uint64) * np.uint64(104729)}
        copy = []
        for d, gg, tt, uu, ii in self._days(g, t, u):
            G, T, U, I = self.R.shuffle_rows(self.C, gg, tt, uu, ii, cen, "hour", 1)
            copy.append((d, G, T, U, I))
        cand = self.R.pass1(self.C, copy, 80, tempfile.mkdtemp(), True, True)
        st = self.R.pass2(self.C, copy, 80, 3, T0, T0 + 4 * DAY, cand, keep_profiles=True)
        G, T, U = (np.concatenate([c[i] for c in copy]) for i in (1, 2, 3))
        lo, hi, obs = cand["w5_lo"], cand["w5_hi"], cand["w5_obs"]
        own = self.SP._profiles(G, T, U, 30, 80, np.unique(np.concatenate([lo, hi])))
        ps, pa = self.SP.window_probs(5, 30)
        p_own = self.SP.poisson_sf_vec(obs, self.SP.lam_hour(own, lo, hi, ps, pa), self.C.V4F_CUT_GRID)
        self.assertTrue(np.array_equal(st["v4f"]["p"], p_own))
        real = self.SP._profiles(g, t, u, 30, 80, np.unique(np.concatenate([lo, hi])))
        self.assertFalse(np.array_equal(self.SP.lam_hour(real, lo, hi, ps, pa), self.SP.lam_hour(own, lo, hi, ps, pa)))
        # v4g's n comes from the copy's own (account, subreddit) counts and its own events
        agg = st["w10_agg"]
        j = 0
        a, b = int(cand["w10_lo"][j]), int(cand["w10_hi"][j])
        subs = {int(G[i]) for i in np.flatnonzero(U == a) for k in np.flatnonzero(U == b)
                if G[i] == G[k] and abs(int(T[i]) - int(T[k])) <= 10}
        self.assertEqual(int(agg["n_lo"][j]), int(np.isin(G[U == a], list(subs)).sum()))

    def test_cut_rule_order(self):
        R = self.R
        self.assertEqual(R.choose_cut((1e-3, 1e-4, 1e-5), True, {"a": [3, 0, 0], "b": [1, 1, 0]}), 1e-5)
        self.assertEqual(R.choose_cut((0.9, 0.8, 0.7), False, {"a": [0, 0, 2]}), 0.8)
        self.assertIsNone(R.choose_cut((0.9, 0.8), False, {"a": [1, 1]}))
        self.assertEqual(R.one_looser((1e-3, 1e-4, 1e-5), True, 1e-4), 1e-3)
        self.assertEqual(R.one_looser((0.9, 0.8, 0.7), False, 0.8), 0.7)
        self.assertIsNone(R.one_looser((0.9, 0.8, 0.7), False, 0.7))

    def test_plant_eval_equals_full_recount(self):
        """The planted-run shortcut (recount only the home subreddits) equals computing everything again, for all
        three statistics (v4f P, v4g m / n, v4h alpha on the whole graph) and their flags at every cut."""
        C, R = self.C, self.R
        g, t, u = self._rows(6, n=12000, n_acc=200, n_sub=5)
        n_real = 200
        rng = np.random.default_rng(7)
        gp, tp, up = [], [], []
        for e in range(45):
            tt = int(T0 + rng.integers(0, 3 * DAY))
            sg = int(rng.choice([0, 2]))
            for m in rng.choice(10, 3, replace=False):
                gp.append(sg); tp.append(tt + int(rng.integers(0, 2))); up.append(n_real + int(m))
        busy = int(t[g == 0][50])                       # push one window over the busy cap
        for j in range(60):
            gp.append(0); tp.append(busy); up.append(n_real + 10 + j % 5)
        gp, tp, up = (np.array(x, np.int64) for x in (gp, tp, up))
        n_all = n_real + 15
        m0, m1 = T0, T0 + 4 * DAY
        days = self._days(g, t, u)
        cand = R.pass1(C, days, n_real, tempfile.mkdtemp(), True, True)
        st = R.pass2(C, days, n_real, 5, m0, m1, cand, keep_profiles=True)
        real = dict(cand)
        real.update(st)
        H = np.isin(g, [0, 2])
        hd = [(d, gg[np.isin(gg, [0, 2])], tt[np.isin(gg, [0, 2])], uu[np.isin(gg, [0, 2])], ii[np.isin(gg, [0, 2])])
              for d, gg, tt, uu, ii in days]
        self.assertTrue(H.any())
        ev = R.plant_eval(C, hd, (gp, tp, up), n_real, n_all, 5, m0, m1, real)
        G, T, U = np.concatenate([g, gp]), np.concatenate([t, tp]), np.concatenate([u, up])
        fdays = self._days(G, T, U)
        fc = R.pass1(C, fdays, n_all, tempfile.mkdtemp(), True, True)
        fs = R.pass2(C, fdays, n_all, 5, m0, m1, fc)
        self.assertTrue((fc["w10_hi"] >= n_real).any())

        def by_key(d, fields):
            k = self.SP.pair_key(d["lo"], d["hi"])
            o = np.argsort(k)
            return k[o], {f: np.asarray(d[f])[o] for f in fields}
        for vn, fields in (("v4f", ("p",)), ("v4g", ("m", "mn")), ("v4h", ("alpha",))):
            k1, a1 = by_key(ev[vn], fields)
            k2, a2 = by_key(fs[vn], fields)
            self.assertTrue(np.array_equal(k1, k2), vn)
            for f in fields:
                self.assertTrue(np.array_equal(a1[f], a2[f]), (vn, f))
            for cut in R.variants(C)[vn][1]:
                n1, _ = R.flagged(C, vn, ev[vn], cut)
                n2, _ = R.flagged(C, vn, fs[vn], cut)
                self.assertTrue(np.array_equal(n1, n2), (vn, cut))

    def test_driver_end_to_end_dev_month_no_keys(self):
        rng = np.random.default_rng(11)
        d = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(d, "acts"))
            hashes = rng.integers(1, 2**63, 1200, dtype=np.int64).astype(np.uint64)
            subs = rng.integers(1, 2**63, 10, dtype=np.int64).astype(np.uint64)
            T9 = 1788220800 + 7 * DAY                       # 2026-09-08 (development-only month)
            for dd in range(3):
                n = 8000
                t = T9 + dd * DAY + rng.integers(0, DAY, n)
                a = hashes[(rng.pareto(1.0, n) * 40).astype(np.int64) % 1200]
                s = subs[rng.choice(10, n, p=np.arange(10, 0, -1) / 55)]
                th = rng.integers(1, 30, n).astype(np.uint64)
                fl = np.where(rng.random(n) < 0.05, 1, 0).astype(np.uint16)
                o = np.lexsort((t, s))
                np.savez(os.path.join(d, "acts", time_name(T9 + dd * DAY) + ".npz"),
                         t=t[o].astype(np.uint32), a=a[o], s=s[o], th=th[o], fl=fl[o])
            out = os.path.join(d, "out", "out.json")
            res = self.R.main([d, os.path.join(d, "work"), out, "2026-09"])
            self.assertEqual(res["days"], 3)
            self.assertTrue(os.path.exists(os.path.join(d, "out", "STATUS.txt")))
            for vn in ("v4f", "v4g", "v4h"):
                v = res[vn]
                self.assertEqual(len(v["flags_by_grid"]), 1 + (9 if vn == "v4f" else 6))
                self.assertEqual(len(v["planted"]), 21)          # 6 scenarios + cross_sub_exact, 3 seeds
                for p in v["planted"]:
                    self.assertEqual(len(p["planted_flagged_by_grid"]), len(v["grid"]))
                self.assertIn(vn, res["verdict"])
                self.assertIn("pass", res["verdict"][vn])
            self.assertIn("memory", res)
            with open(out, encoding="utf-8") as fh:
                text = fh.read()
            for h in list(hashes[:200]) + list(subs):
                self.assertNotIn(str(int(h)), text)
                self.assertNotIn(format(int(h), "x"), text)
            res2 = self.R.main([d, os.path.join(d, "work"), os.path.join(d, "out", "out2.json"), "2026-09"])
            for k in ("v4f", "v4g", "v4h", "verdict", "criterion3_counts"):
                self.assertEqual(json.dumps(res2[k], sort_keys=True), json.dumps(res[k], sort_keys=True))
            with self.assertRaises(SystemExit):                  # never on a scoring month
                self.R.main([d, os.path.join(d, "work2"), os.path.join(d, "x.json"), "2026-06"])
        finally:
            shutil.rmtree(d)


def time_name(t):
    import time
    return time.strftime("%Y-%m-%d", time.gmtime(t))


if __name__ == "__main__":
    unittest.main()
