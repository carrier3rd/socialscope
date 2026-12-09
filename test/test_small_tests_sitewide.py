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
        self.assertGreaterEqual(C.VERSION, 3)        # Dec 7 2026: was == 3; version 4 adds V4I_ (section 18) only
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



@unittest.skipIf(np is None, "numpy not installed")
class V4I(unittest.TestCase):
    """Design section 18 (Dec 7 2026): v4i, the group-level 10-second test."""

    @classmethod
    def setUpClass(cls):
        cls.S, cls.SP, cls.SR, cls.RUN, cls.SSP, cls.SWC, cls.ST1, cls.MIN2, cls.RR = mods()
        import sw_v4i
        cls.V = sw_v4i
        cls.C = cls.S.load_constants()

    def _days(self, g, t, u):
        day = t // DAY
        return [(int(d), g[day == d], t[day == d], u[day == d]) for d in np.unique(day)]

    def _rows(self, seed, n=4000, days=3, n_acc=80, n_sub=3):
        """Random rows, many of them in the minutes around midnight (so day boundaries matter)."""
        rng = np.random.default_rng(seed)
        t = T0 + rng.integers(0, days * DAY, n)
        k = n // 3
        t[:k] = T0 + DAY * rng.integers(1, days, k) + rng.integers(-90, 90, k)
        g = rng.choice(n_sub, n)
        u = (rng.pareto(1.1, n) * 10).astype(np.int64) % n_acc
        return g.astype(np.int64), t.astype(np.int64), u.astype(np.int64)

    def test_constants_v4(self):
        C = self.C
        self.assertGreaterEqual(C.VERSION, 4)        # 5 since Dec 8 2026 (V31_ added; V4I_ unchanged)
        self.assertEqual((C.V4I_W, C.V4I_MAX_IN_WINDOW, C.V4I_BLOCK_S, C.V4I_MIN_OBS, C.V4I_LAMBDA_RATIO, C.V4I_GIANT),
                         (10, 50, 60, 2, 2, 500))
        self.assertEqual(len(C.V4I_CUT_GRID), 20)
        for k, c in zip(range(3, 61, 3), C.V4I_CUT_GRID):
            self.assertEqual(c, 10.0 ** -k)
        self.assertEqual(tuple(C.V4I_NULLS), tuple(C.V4F_NULLS))
        self.assertEqual(C.V4I_JITTER_BLOCK_S, C.V4F_BLOCK_S)
        self.assertEqual(tuple(C.V4I_PASS_RECALL), (("small_exact", 0.80), ("medium_jitter5", 0.50)))
        self.assertEqual((C.V4I_PASS_SHARE_RATIO, C.V4I_MEGA_THREAD), (C.V4R_PASS_SHARE_RATIO, C.V4R_MEGA_THREAD))
        self.assertEqual(self.V.lam_coefs(C), (1150, 55, 3600))
        self.assertAlmostEqual(self.SP.window_probs(10, 60)[0], 0.3194, places=4)

    def test_window_probs_10_60_by_brute_force(self):
        same = sum(abs(a - b) <= 10 for a in range(60) for b in range(60))
        adj = sum(abs(a - (b + 60)) <= 10 for a in range(60) for b in range(60))
        self.assertEqual((same, adj, 3600), self.V.lam_coefs(self.C))

    def test_shuffle_rows(self):
        g, t, u = self._rows(3, n=2000)
        cen = {"hashes": np.arange(1, 200, dtype=np.uint64) * np.uint64(7919),
               "subs": np.arange(1, 10, dtype=np.uint64) * np.uint64(104729)}
        for kind in ("minute", "hour"):
            a = self.RUN.null_rows(g, t, u, cen, kind, 2)
            b = self.V.shuffle_rows(self.C, g, t, u, cen, kind, 2)
            for x, y in zip(a, b):
                self.assertTrue(np.array_equal(x, y), kind)
        G, T, U = self.V.shuffle_rows(self.C, g, t, u, cen, "jitter", 1)
        G0, T0_, U0, _ = self.SP.sort_rows(g, t, u)
        self.assertTrue(np.array_equal(np.sort(T // 30), np.sort(t // 30)))
        self.assertFalse(np.array_equal(np.sort(T), np.sort(t)))

    def test_obs_and_lambda_by_brute_force(self):
        """obs = v4c's comment-pair count; S0 / S1 = comment pairs of the two accounts in the same subreddit in the
        same / an adjacent minute, summed day by day across midnight."""
        C, V = self.C, self.V
        g, t, u = self._rows(1)
        n_acc, n_sub = 80, 3
        acct_n = np.bincount(u, minlength=n_acc)
        days = self._days(g, t, u)
        self.assertGreater(len(days), 2)
        cand = V.pass1(C, days, n_acc, tempfile.mkdtemp())
        k, c = self.SP.count_keys(self.SP.window_pair_keys(g, t, u, 10, 50)[0])
        m = c >= 2
        self.assertTrue(np.array_equal(self.SP.pair_key(cand["lo"], cand["hi"]), k[m]))
        self.assertTrue(np.array_equal(cand["obs"], c[m]))
        self.assertEqual(int(cand["meta"][4]), int((c >= 3).sum()))
        lo, hi = cand["lo"], cand["hi"]
        self.assertGreater(lo.size, 20)
        S0, S1 = V.pair_sums(C, days, n_acc, n_sub, T0, T0 + 4 * DAY, lo, hi, acct_n)
        crossed = 0
        for j in range(lo.size):
            a, b = int(lo[j]), int(hi[j])
            s0 = s1 = 0
            for s in range(n_sub):
                ba = t[(g == s) & (u == a)] // 60
                bb = t[(g == s) & (u == b)] // 60
                d = np.abs(ba[:, None] - bb[None, :])
                s0 += int((d == 0).sum())
                s1 += int((d == 1).sum())
                crossed += int(((d == 1) & ((np.minimum(ba[:, None], bb[None, :]) + 1) % 1440 == 0)).sum())
            self.assertEqual((int(S0[j]), int(S1[j])), (s0, s1), j)
        self.assertGreater(crossed, 0)                  # some adjacent-minute pairs straddle midnight
        # the same as lam_hour's float formula with 60-s blocks on a month-wide profile
        P = self.SP._profiles(g, t, u, 60, n_acc, np.unique(np.concatenate([lo, hi])))
        ref = self.SP.lam_hour(P, lo, hi, *self.SP.window_probs(10, 60))
        self.assertTrue(np.allclose(V.lam_float(C, S0, S1), ref, rtol=1e-12, atol=0))

    def test_day_files_sharing_a_minute_refused(self):
        C, V = self.C, self.V
        g = np.array([0, 0, 0, 0]); u = np.array([0, 1, 0, 1])
        t = np.array([T0 + 10, T0 + 12, T0 + 30, T0 + 31])
        days = [(0, g[:2], t[:2], u[:2]), (1, g[2:], t[2:], u[2:])]
        with self.assertRaises(ValueError):
            V.pair_sums(C, days, 2, 1, T0, T0 + DAY, np.array([0]), np.array([1]), np.array([2, 2]))

    def test_edge_rule_exact(self):
        V, C = self.V, self.C
        # obs 4, S0 1, S1 110: lambda = (1150 + 6050) / 3600 = 2 exactly, so obs = 2 lambda is an edge
        obs = np.array([4, 4, 1, 2, 2, 3])
        S0 = np.array([1, 1, 0, 0, 3, 2])
        S1 = np.array([110, 111, 0, 1, 0, 0])
        self.assertEqual(V.edge_mask(C, obs, S0, S1).tolist(), [True, False, False, True, True, True])
        self.assertEqual(V.lam_float(C, S0[:1], S1[:1]).tolist(), [2.0])
        # obs 2 with lambda just above 1 is not an edge: S0 3 -> lambda 0.958 (edge), S0 4 -> 1.278 (no)
        self.assertEqual(V.edge_mask(C, np.array([2, 2]), np.array([3, 4]), np.array([0, 0])).tolist(), [True, False])

    def test_component_labels_match_component_sizes(self):
        rng = np.random.default_rng(5)
        for _ in range(5):
            e = rng.integers(0, 300, (400, 2))
            e = e[e[:, 0] != e[:, 1]]
            k = np.unique(np.minimum(e[:, 0], e[:, 1]) * 1000 + np.maximum(e[:, 0], e[:, 1]))
            lo, hi = k // 1000, k % 1000
            nodes, lab = self.V.component_labels(lo, hi)
            self.assertEqual(sorted(np.bincount(lab).tolist(), reverse=True), self.S.component_sizes(lo, hi))
            self.assertTrue(np.array_equal(nodes, np.unique(np.concatenate([lo, hi]))))
            # both ends of every edge share a label
            self.assertTrue(np.array_equal(lab[np.searchsorted(nodes, lo)], lab[np.searchsorted(nodes, hi)]))

    def test_core_components_giant_and_group_statistic(self):
        V, C = self.V, self.C
        E = []
        for a in range(4):                       # group A: a 4-clique (in the 3-core) with a pendant tail
            for b in range(a + 1, 4):
                E.append((a, b, 5, 1, 2))
        E.append((3, 4, 9, 0, 1))                # pendant: degree 1, dropped by the 3-core
        E.append((4, 5, 9, 0, 1))
        for a in range(10, 15):                  # group B: a 5-clique with weak counts (p near 1)
            for b in range(a + 1, 15):
                E.append((a, b, 2, 3, 0))
        n = 501                                  # group C: 501 accounts, each linked to the next 2 (degree 4)
        for i in range(n):
            for d in (1, 2):
                a, b = 100 + i, 100 + (i + d) % n
                E.append((min(a, b), max(a, b), 50, 0, 1))
        E = np.array(sorted(set(E)), np.int64)
        gr = V.groups(C, E[:, 0], E[:, 1], E[:, 2], E[:, 3], E[:, 4])
        self.assertEqual(sorted(gr["size"].tolist()), [4, 5, 501])
        self.assertEqual(int(gr["giant"].sum()), 1)
        self.assertNotIn(4, gr["nodes"].tolist())
        gA = gr["lab"][np.searchsorted(gr["nodes"], 0)]
        self.assertEqual(int(gr["X"][gA]), 30)
        lamA = (1150 * 6 + 55 * 12) / 3600
        self.assertAlmostEqual(float(gr["lam"][gA]), lamA, places=12)
        self.assertEqual(float(gr["p"][gA]), self.SSP.poisson_sf(30, lamA))
        gB = gr["lab"][np.searchsorted(gr["nodes"], 10)]
        self.assertEqual(int(gr["X"][gB]), 20)
        gC = gr["lab"][np.searchsorted(gr["nodes"], 100)]
        self.assertTrue(gr["giant"][gC])
        self.assertEqual(float(gr["p"][gC]), 1.0)            # never computed, never flagged
        for cut in C.V4I_CUT_GRID:
            f = V.flagged_accounts(C, gr, cut)
            self.assertFalse((f >= 100).any())
            self.assertEqual(set(f.tolist()) & set(range(10, 15)), set())
        self.assertEqual(sorted(V.flagged_accounts(C, gr, 1e-6).tolist()), [0, 1, 2, 3])
        s = V.group_summary(C, gr)
        self.assertEqual((s["giant_groups"], s["giant_sizes"], s["accounts_in_giants"]), (1, [501], 501))
        self.assertEqual(s["flagged_by_grid"][1], 4)
        # 500 accounts is not giant
        E2 = []
        for i in range(500):
            for d in (1, 2):
                a, b = i, (i + d) % 500
                E2.append((min(a, b), max(a, b), 50, 0, 1))
        E2 = np.array(sorted(set(E2)), np.int64)
        gr2 = V.groups(C, E2[:, 0], E2[:, 1], E2[:, 2], E2[:, 3], E2[:, 4])
        self.assertFalse(gr2["giant"].any())
        self.assertEqual(V.flagged_accounts(C, gr2, 1e-60).size, 500)

    def _crowd(self, seed, n_crowd, per_min, stretches, heavy=False, group=True, days=7):
        """One busy subreddit with no sub-minute structure: `stretches` busy 10-minute stretches a day with
        `per_min` comments a minute at uniform seconds, by n_crowd accounts (uniform, or heavy-tailed if `heavy`).
        If `group`: a rotating planted group of 10 (accounts n_crowd ..), 30 events a week of 2-4 members in the same
        second at the time of a crowd comment, plus as many solo comments, as the planting code does."""
        rng = np.random.default_rng(seed)
        t, u = [], []
        for d in range(days):
            for b in range(stretches):
                m0 = T0 + d * DAY + int(rng.integers(0, 1430)) * 60
                for mi in range(10):
                    t += (m0 + mi * 60 + rng.integers(0, 60, per_min)).tolist()
                    u += ((rng.pareto(1.0, per_min) * 20).astype(np.int64).clip(0, n_crowd - 1) if heavy
                          else rng.integers(0, n_crowd, per_min)).tolist()
        t, u = np.array(t, np.int64), np.array(u, np.int64)
        crowd_t = t.copy()
        if group:
            T, U = [], []
            for e in range(int(round(30 * days / 7))):
                tt = int(crowd_t[rng.integers(crowd_t.size)])
                for m in rng.choice(10, int(rng.integers(2, 5)), replace=False):
                    T.append(tt); U.append(n_crowd + int(m))
            per = len(T) // 10
            for i in range(10):
                for _ in range(per):
                    T.append(int(crowd_t[rng.integers(crowd_t.size)])); U.append(n_crowd + i)
            t, u = np.concatenate([t, T]), np.concatenate([u, U])
        return np.zeros(t.size, np.int64), t, u

    def _run(self, g, t, u, n_acc):
        C, V = self.C, self.V
        days = self._days(g, t, u)
        e = V.dataset_edges(C, lambda: iter(days), n_acc, 1, T0, T0 + 8 * DAY, np.bincount(u, minlength=n_acc),
                            tempfile.mkdtemp())
        return e, V.groups(C, e["lo"], e["hi"], e["obs"], e["S0"], e["S1"])

    def _copies_flags(self, g, t, u, n_acc):
        """Flags per grid value of the nine shuffled copies (each recomputes everything from its own rows)."""
        cen = {"hashes": np.arange(1, n_acc + 1, dtype=np.uint64) * np.uint64(7919),
               "subs": np.array([104729], np.uint64)}
        out = {}
        for kind, seed in self.C.V4I_NULLS:
            G, T, U = (np.concatenate(x) for x in zip(*[self.V.shuffle_rows(self.C, a, b, c, cen, kind, seed)
                                                        for _, a, b, c in self._days(g, t, u)]))
            _, gr = self._run(G, T, U, n_acc)
            out[(kind, seed)] = [self.V.flagged_accounts(self.C, gr, c).size for c in self.C.V4I_CUT_GRID]
        return out

    def test_rotating_group_flagged_crowd_not(self):
        """A busy single-thread crowd with no sub-minute structure is not flagged; a rotating planted group posting
        in it is, at the cut its nine copies choose. (Chance 4-account groups in such a crowd reach p ~ 1e-4 through
        the obs >= 2 lambda selection: seeds 3 and 5; never below 1e-6.)"""
        C, V = self.C, self.V
        for seed in (3, 4, 5):
            g, t, u = self._crowd(seed, 3000, 20, 20, group=False)
            e, gr = self._run(g, t, u, 3000)
            self.assertGreater(int(e["meta"][5]), 200)          # the crowd makes pairs with obs >= 2
            for cut in C.V4I_CUT_GRID[1:]:
                self.assertEqual(V.flagged_accounts(C, gr, cut).size, 0, (seed, cut))
            if seed == 4:
                self.assertEqual(V.flagged_accounts(C, gr, 1e-3).size, 0)
        g, t, u = self._crowd(4, 3000, 20, 20, group=True)
        cut = V.choose_cut(C, {str(k): v for k, v in self._copies_flags(g, t, u, 3010).items()})
        self.assertIsNotNone(cut)                                # 1e-9 here: the 30-s copies keep some of the
        self.assertGreaterEqual(cut, 1e-15)                      # group's co-posting, a weak check (section 17)
        e, gr = self._run(g, t, u, 3010)
        f = V.flagged_accounts(C, gr, cut)
        self.assertEqual(int((f >= 3000).sum()), 10)
        self.assertEqual(int((f < 3000).sum()), 0)
        self.assertEqual(V.flagged_accounts(C, gr, 1e-15).size, 10)

    def test_known_blind_spots_dense_crowds(self):
        """Stated by design section 18 and shown here, not fixed: (1) a dense crowd of regulars (under 500 accounts)
        forms one chance group whose edges were selected for obs >= 2 lambda, so X_G is far above Lambda_G: it is
        flagged at every cut, and so are its shuffled copies (the cut rule then finds no cut); (2) in a crowd big
        enough to form a giant component, a planted group joins the giant and is never flagged."""
        C, V = self.C, self.V
        g, t, u = self._crowd(21, 400, 30, 40, heavy=True, group=False)
        _, gr = self._run(g, t, u, 400)
        self.assertGreater(V.flagged_accounts(C, gr, C.V4I_CUT_GRID[-1]).size, 300)
        cen = {"hashes": np.arange(1, 401, dtype=np.uint64) * np.uint64(7919), "subs": np.array([104729], np.uint64)}
        G, T, U = (np.concatenate(x) for x in zip(*[V.shuffle_rows(C, a, b, c, cen, "minute", 1)
                                                    for _, a, b, c in self._days(g, t, u)]))
        _, grc = self._run(G, T, U, 400)
        self.assertGreater(V.flagged_accounts(C, grc, C.V4I_CUT_GRID[-1]).size, 300)
        g, t, u = self._crowd(3, 2000, 20, 40, group=True)
        _, gr = self._run(g, t, u, 2010)
        pl = gr["nodes"] >= 2000
        self.assertEqual(int(pl.sum()), 10)
        self.assertTrue(gr["giant"][gr["lab"][pl]].all())
        self.assertEqual(V.flagged_accounts(C, gr, 1e-3).size, 0)

    def test_copies_recompute_their_own_lambda(self):
        C, V = self.C, self.V
        g, t, u = self._rows(7)
        cen = {"hashes": np.arange(1, 81, dtype=np.uint64) * np.uint64(7919),
               "subs": np.arange(1, 4, dtype=np.uint64) * np.uint64(104729)}
        copy = []
        for d, gg, tt, uu in self._days(g, t, u):
            copy.append((d,) + V.shuffle_rows(C, gg, tt, uu, cen, "hour", 1))
        acct_n = np.bincount(u, minlength=80)
        e = V.dataset_edges(C, lambda: iter(copy), 80, 3, T0, T0 + 4 * DAY, acct_n, tempfile.mkdtemp())
        G, T, U = (np.concatenate([c[i] for c in copy]) for i in (1, 2, 3))
        P = self.SP._profiles(G, T, U, 60, 80, np.unique(np.concatenate([e["lo"], e["hi"]])))
        own = self.SP.lam_hour(P, e["lo"], e["hi"], *self.SP.window_probs(10, 60))
        self.assertTrue(np.allclose(V.lam_float(C, e["S0"], e["S1"]), own, rtol=1e-12, atol=0))
        Pr = self.SP._profiles(g, t, u, 60, 80, np.unique(np.concatenate([e["lo"], e["hi"]])))
        self.assertFalse(np.allclose(self.SP.lam_hour(Pr, e["lo"], e["hi"], *self.SP.window_probs(10, 60)), own))

    def test_cut_rule_and_fdr(self):
        C, V = self.C, self.V
        z = [0] * 20
        nf = {"a": [5, 3] + [0] * 18, "b": [7, 0] + [0] * 18}
        self.assertEqual(V.choose_cut(C, nf), 1e-9)
        self.assertEqual(V.choose_cut(C, {"a": z}), 1e-3)
        self.assertIsNone(V.choose_cut(C, {"a": [1] * 20}))
        f = V.decoy_fdr([12, 0] + [0] * 18, nf)
        self.assertEqual((f[0]["mean_copy_flags"], f[0]["fdr"]), (6.0, 0.5))
        self.assertIsNone(f[1]["fdr"])

    def test_plant_eval_equals_full_recount(self):
        """The planted-run shortcut (recount only the home subreddits) equals computing everything again."""
        C, V = self.C, self.V
        rng = np.random.default_rng(8)
        g, t, u = self._rows(9, n=12000, n_acc=200, n_sub=5)
        n_real, n_all, n_sub = 200, 215, 5
        gp, tp, up = [], [], []
        for e in range(60):
            tt = int(t[rng.integers(t.size)])
            sg = int(rng.choice([0, 2]))
            for m in rng.choice(10, 3, replace=False):
                gp.append(sg); tp.append(tt + int(rng.integers(0, 2))); up.append(n_real + int(m))
        busy = int(np.sort(t[g == 0])[50])                  # push one window over the busy cap
        for j in range(60):
            gp.append(0); tp.append(busy); up.append(n_real + 10 + j % 5)
        gp, tp, up = (np.array(x, np.int64) for x in (gp, tp, up))
        m0, m1 = T0, T0 + 4 * DAY
        acct_n = np.bincount(u, minlength=n_real)
        days = self._days(g, t, u)
        real = V.dataset_edges(C, lambda: iter(days), n_real, n_sub, m0, m1, acct_n, tempfile.mkdtemp())
        hd = [(d, gg[np.isin(gg, [0, 2])], tt[np.isin(gg, [0, 2])], uu[np.isin(gg, [0, 2])]) for d, gg, tt, uu in days]
        ev = V.plant_eval(C, hd, (gp, tp, up), n_real, n_all, n_sub, m0, m1, real)
        G, T, U = np.concatenate([g, gp]), np.concatenate([t, tp]), np.concatenate([u, up])
        fdays = self._days(G, T, U)
        full = V.dataset_edges(C, lambda: iter(fdays), n_all, n_sub, m0, m1, np.bincount(U, minlength=n_all),
                               tempfile.mkdtemp())
        self.assertTrue((full["hi"] >= n_real).any())
        k1 = self.SP.pair_key(ev["lo"], ev["hi"])
        o = np.argsort(k1)
        self.assertTrue(np.array_equal(k1[o], self.SP.pair_key(full["lo"], full["hi"])))
        for f in ("obs", "S0", "S1"):
            self.assertTrue(np.array_equal(np.asarray(ev[f])[o], full[f]), f)
        s1 = V.plant_summary(C, ev, n_real)
        gr = V.groups(C, full["lo"], full["hi"], full["obs"], full["S0"], full["S1"])
        for i, cut in enumerate(C.V4I_CUT_GRID):
            nodes = V.flagged_accounts(C, gr, cut)
            self.assertEqual(s1["planted_flagged_by_grid"][i], int((nodes >= n_real).sum()))
            self.assertEqual(s1["real_flagged_by_grid"][i], int((nodes < n_real).sum()))
        self.assertGreater(s1["planted_flagged_by_grid"][0], 0)

    def test_driver_end_to_end_dev_month_no_keys(self):
        rng = np.random.default_rng(12)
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
            res = self.V.main([d, os.path.join(d, "work"), out, "2026-09"])
            self.assertEqual(res["days"], 3)
            self.assertTrue(os.path.exists(os.path.join(d, "out", "STATUS.txt")))
            self.assertEqual(len(res["datasets"]), 10)
            self.assertEqual(len(res["planted"]), 21)            # 6 scenarios + cross_sub_exact, 3 seeds
            for p in res["planted"]:
                self.assertEqual(len(p["planted_flagged_by_grid"]), 20)
            self.assertEqual(len(res["decoy_fdr_by_grid"]), 20)
            self.assertIn("pass", res["verdict"])
            self.assertIn("memory", res)
            with open(out, encoding="utf-8") as fh:
                text = fh.read()
            for h in list(hashes[:200]) + list(subs):
                self.assertNotIn(str(int(h)), text)
                self.assertNotIn(format(int(h), "x"), text)
            res2 = self.V.main([d, os.path.join(d, "work"), os.path.join(d, "out", "out2.json"), "2026-09"])
            for k in ("datasets", "planted", "verdict", "criterion3_counts", "chosen_cut", "decoy_fdr_by_grid"):
                self.assertEqual(json.dumps(res2[k], sort_keys=True), json.dumps(res[k], sort_keys=True))
            with self.assertRaises(SystemExit):                  # never on a scoring month
                self.V.main([d, os.path.join(d, "work2"), os.path.join(d, "x.json"), "2026-06"])
        finally:
            shutil.rmtree(d)

@unittest.skipIf(np is None, "numpy not installed")
class V31Constants(unittest.TestCase):
    """Design section 19A (Dec 8 2026): constants version 5 adds V31_ and changes nothing else."""

    @classmethod
    def setUpClass(cls):
        cls.S = mods()[0]
        cls.C = cls.S.load_constants()

    def test_constants_v5(self):
        C = self.C
        self.assertGreaterEqual(C.VERSION, 6)   # 6: V31_FALLBACK_RULE (design 19D); 7 (Dec 9 2026): V31_FROZEN_MONTHS
        self.assertEqual(tuple(C.V31_NULLS), tuple(("minute", s) for s in range(1, 10)))
        self.assertEqual(tuple(C.V31_EDGE_P_GRID), (5e-2, 2e-2, 1e-2, 5e-3, 2e-3, 1e-3, 1e-4, 1e-5, 1e-6, 1e-8, 1e-10))
        self.assertEqual(list(C.V31_EDGE_P_GRID), sorted(C.V31_EDGE_P_GRID, reverse=True))
        self.assertEqual((C.V31_FDR_LINE, C.V31_JUNE_EDGE_P), (0.10, C.V3_EDGE_P))
        self.assertEqual(tuple(C.V31_LAG_SCENARIOS), (("medium_lag3", 1, 30, 80, "lag", 3),
                                                      ("medium_lag60", 1, 30, 80, "lag", 60),
                                                      ("medium_lag300", 1, 30, 80, "lag", 300)))
        self.assertEqual(tuple(C.V31_U6_SCENARIOS), ("small_exact", "medium_exact", "sparse_exact", "medium_jitter5",
                                                     "medium_lag3", "medium_lag60", "medium_lag300", "cross_sub_exact"))
        named = {s[0] for s in tuple(C.V3_SCENARIOS) + tuple(C.CROSS_SUB_SCENARIOS) + tuple(C.V31_LAG_SCENARIOS)}
        self.assertEqual(named, set(C.V31_U6_SCENARIOS))
        self.assertEqual((tuple(C.V31_GRID_BLOCKS_S), tuple(C.V31_GRID_CORE_K), tuple(C.V31_MAIN_POINT)),
                         ((30, 60, 120), (2, 3, 4), (60, 3)))
        self.assertEqual((tuple(C.V31_P1), tuple(C.V31_P2)),
                         ((("small_exact", 0.80), ("medium_exact", 0.80)), (("sparse_exact", 0.60),)))
        self.assertEqual(tuple(C.V31_FROZEN_MONTHS), ("2026-05",))   # design 19E, Dec 9 2026 (was ())
        self.assertEqual((C.V31_GAP_MISSING_FLOOR, C.V31_GAP_MEDIAN_MULT, C.V31_GAP_HOUR_OF_WEEK_RATIO), (0.05, 3, 0.5))
        for b in C.V31_GRID_BLOCKS_S:
            self.assertEqual(DAY % b, 0)                    # no chance block crosses a day file

    def test_earlier_constants_unchanged(self):
        """Every name of constants version 4 (commit d4edc2f) keeps its value; only VERSION and V31_* are new."""
        import subprocess
        try:
            old_src = subprocess.run(["git", "show", "d4edc2f:scripts/small_tests/sitewide/sw_constants.py"],
                                     cwd=ROOT, capture_output=True, check=True).stdout
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("git history not available")
        old = {}
        exec(compile(old_src, "old_constants", "exec"), old)
        new = {k: v for k, v in vars(self.C).items() if not k.startswith("__")}
        for k, v in old.items():
            if k.startswith("__") or k == "VERSION":
                continue
            self.assertEqual(new[k], v, k)
        added = set(new) - set(old) - {"SHA256", "STAMP"}
        self.assertTrue(added and all(k.startswith("V31_") for k in added), added)
        self.assertEqual(old["VERSION"], 4)


@unittest.skipIf(np is None, "numpy not installed")
class V31(unittest.TestCase):
    """Design section 19A (Dec 8 2026): v3.1 (nine minute copies, edge-p grid with a decoy-FDR cut, lag plants, 3 x 3
    robustness grid). sw_run.py (frozen for June) must give the same numbers where the two overlap."""

    @classmethod
    def setUpClass(cls):
        cls.S, cls.SP, cls.SR, cls.RUN, cls.SSP, cls.SWC, cls.ST1, cls.MIN2, cls.RR = mods()
        import sw_v31
        cls.V = sw_v31
        cls.C = cls.S.load_constants()

    def _days(self, g, t, u):
        day = t // DAY
        return [(int(d), g[day == d], t[day == d], u[day == d]) for d in np.unique(day)]

    def _rows(self, seed, n=6000, days=3, n_acc=120, n_sub=4, events=150, busy=False):
        """Random rows plus same-second co-posting by accounts 0-9 (2-3 per event), some at half-minute and
        two-minute edges, and (if busy) 45 accounts sharing two seconds in subreddit 0."""
        rng = np.random.default_rng(seed)
        t = T0 + rng.integers(0, days * DAY, n)
        g = rng.choice(n_sub, n)
        u = 10 + (rng.pareto(1.1, n) * 10).astype(np.int64) % (n_acc - 10)
        G, T, U = [g], [t], [u]
        for e in range(events):
            tt = int(T0 + rng.integers(0, days * DAY))
            if e % 3 == 0:
                tt -= tt % 120 - 119 if e % 2 else tt % 30 - 29    # the last second of a 2-minute / 30-s block
            mem = rng.choice(10, int(rng.integers(2, 4)), replace=False)
            G.append(np.full(mem.size, int(rng.integers(n_sub)))); T.append(np.full(mem.size, tt)); U.append(mem)
        if busy:
            for tt in (T0 + 5000, T0 + 9000):
                G.append(np.zeros(45, np.int64)); T.append(np.full(45, tt)); U.append(np.arange(20, 65))
        return tuple(np.concatenate(x).astype(np.int64) for x in (G, T, U))

    def _table(self, g, t, u, n_acc, n_sub, m1_days=4):
        days = self._days(g, t, u)
        return self.V.dataset_table(self.C, lambda: iter(days), n_acc, n_sub, T0, T0 + m1_days * DAY,
                                    np.bincount(u, minlength=n_acc), tempfile.mkdtemp())

    # ------------------------------------------------------------ planted rows
    def _plant_inputs(self, seed=1):
        rng = np.random.default_rng(seed)
        times = {s: np.sort(T0 + rng.integers(0, 30 * DAY, 400)).astype(np.int64) for s in range(6)}
        return times, np.arange(6), np.array([0, 2, 4])

    def test_plant_rows_byte_identical_to_sw_run(self):
        """Every existing scenario (v3, v4 and cross) and seed: the same rows, dtypes and random-stream state."""
        C = self.C
        times, elig, home = self._plant_inputs()
        n = 0
        for scen in tuple(C.V4_SCENARIOS) + tuple(C.CROSS_SUB_SCENARIOS):
            for seed in C.PLANT_SEEDS:
                for m1 in (T0 + 30 * DAY, T0 + 20 * DAY):
                    r1 = np.random.Generator(np.random.PCG64(np.random.SeedSequence([100 + seed, 7])))
                    r2 = np.random.Generator(np.random.PCG64(np.random.SeedSequence([100 + seed, 7])))
                    a = self.RUN.plant_rows(C, r1, scen, home, elig, times, 30, 1000, T0, m1)
                    b = self.V.plant_rows(C, r2, scen, home, elig, times, 30, 1000, T0, m1)
                    for x, y in zip(a[:3], b[:3]):
                        self.assertEqual(x.dtype, y.dtype)
                        self.assertEqual(x.tobytes(), y.tobytes(), scen)
                    self.assertEqual(a[3], b[3])
                    self.assertEqual(r1.bit_generator.state, r2.bit_generator.state)
                    n += 1
        self.assertEqual(n, 7 * 3 * 2)

    def test_lag_mode(self):
        C = self.C
        times, elig, home = self._plant_inputs(2)
        for scen in C.V31_LAG_SCENARIOS:
            L = scen[5]
            rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence([101, 0, 0, 0, 1])))
            G, T, U, n_after, ev_t, ev_k = self.V.plant_rows(C, rng, scen, home, elig, times, 30, 1000,
                                                             T0 - 10 * DAY, T0 + 60 * DAY)
            self.assertEqual(n_after, 1030)
            self.assertEqual(ev_t.size, round(80 * 30 / 7))
            off, delays = 0, []
            for t0, k in zip(ev_t.tolist(), ev_k.tolist()):
                self.assertTrue(2 <= k <= 4)
                self.assertEqual(int(T[off]), t0)                       # the first member at the event time
                d = T[off + 1:off + k] - t0
                self.assertTrue(((d >= 1) & (d <= L)).all(), (L, d))
                self.assertEqual(len(set(G[off:off + k].tolist())), 1)  # one home subreddit
                self.assertIn(int(G[off]), home.tolist())
                self.assertEqual(len(set(U[off:off + k].tolist())), k)  # distinct members
                delays += d.tolist()
                off += k
            self.assertEqual((min(delays), max(delays)), (1, L) if L <= 60 else (min(delays), max(delays)))
            self.assertLess(abs(np.mean(delays) - (L + 1) / 2), 0.15 * L + 0.5)
            self.assertEqual(G.size - off, off // 30 * 30)               # solo comments as in plant_rows
            # office hours, weekdays
            self.assertTrue(all((x // DAY + 3) % 7 < 5 and 9 <= (x % DAY) // 3600 < 18 for x in ev_t.tolist()))

    def test_plant_runs_v31_reuse_june_runs(self):
        C = self.C
        rng = np.random.default_rng(4)
        cen = {"hashes": np.arange(1, 500, dtype=np.uint64), "subs": np.arange(1, 40, dtype=np.uint64),
               "sub_n": rng.integers(200, 5000, 39)}
        runs, elig = self.V.plant_runs_v31(C, cen)
        base, elig0 = self.RUN.plant_runs_spec(C, cen)
        base = [r for r in base if r["test"] == "v3"]
        self.assertTrue(np.array_equal(elig, elig0))
        self.assertEqual(len(runs), 24)
        self.assertEqual(len(base), 15)
        for a, b in zip(runs[:15], base):
            self.assertEqual((a["scenario"], a["seed"]), (b["scenario"], b["seed"]))
            self.assertTrue(np.array_equal(a["home"], b["home"]))
            self.assertEqual(a["rng"].bit_generator.state, b["rng"].bit_generator.state)
        self.assertEqual([r["scenario"][0] for r in runs[15:]], [s[0] for s in C.V31_LAG_SCENARIOS for _ in range(3)])
        firsts = [r["rng"].integers(1 << 62) for r in runs]
        self.assertEqual(len(set(firsts)), 24)                         # every run its own stream
        for r in runs[15:]:
            self.assertEqual(r["home"].size, C.PLANT_HOME_SUBS)
            self.assertTrue(np.isin(r["home"], elig).all())

    # ------------------------------------------------------------ pairs and chance
    def test_pass1_and_block_sums_by_brute_force(self):
        C, V, SP = self.C, self.V, self.SP
        g, t, u = self._rows(1)
        n_acc, n_sub = 120, 4
        tab = self._table(g, t, u, n_acc, n_sub)
        k, c = SP.count_keys(SP.second_pair_keys(g, t, u, 50)[0])
        m = c >= 2
        self.assertTrue(np.array_equal(SP.pair_key(tab["lo"], tab["hi"]), k[m]))
        self.assertTrue(np.array_equal(tab["obs"], c[m]))
        self.assertEqual(int(tab["meta"][0]), k.size)
        self.assertGreater(tab["lo"].size, 20)
        for b in C.V31_GRID_BLOCKS_S:
            S = tab[f"S0_{b}"]
            for j in range(tab["lo"].size):
                a, bb = int(tab["lo"][j]), int(tab["hi"][j])
                ref = 0
                for s in range(n_sub):
                    ba = t[(g == s) & (u == a)] // b
                    bq = t[(g == s) & (u == bb)] // b
                    ref += int((ba[:, None] == bq[None, :]).sum())
                self.assertEqual(int(S[j]), ref, (b, j))
        # at 60 s, lambda is June's lam_minute, to the last bit
        P3 = SP._profiles(g, t, u, 60, n_acc, np.unique(np.concatenate([tab["lo"], tab["hi"]])))
        self.assertTrue(np.array_equal(tab["S0_60"] / 60, SP.lam_minute(P3, tab["lo"], tab["hi"])))
        self.assertFalse(np.array_equal(tab["S0_30"], tab["S0_60"]))
        self.assertFalse(np.array_equal(tab["S0_120"], tab["S0_60"]))

    def test_repeated_block_across_day_files_refused(self):
        g = np.array([0, 0, 0, 0]); u = np.array([0, 1, 0, 1])
        t = np.array([T0 + 10, T0 + 10, T0 + 20, T0 + 20])
        days = [(0, g[:2], t[:2], u[:2]), (1, g[2:], t[2:], u[2:])]
        with self.assertRaises(ValueError):
            self.V.block_sums(self.C, days, 2, 1, T0, T0 + DAY, np.array([0]), np.array([1]), np.array([2, 2]))

    def test_main_point_equals_june_v3(self):
        """(60 s, k 3) at edge p 1e-3 flags exactly what June's v3 flags, on real rows and on a minute copy."""
        C, V = self.C, self.V
        gi = list(C.V31_EDGE_P_GRID).index(1e-3)
        for seed in (1, 2):
            g, t, u = self._rows(seed, events=120)
            cen = {"hashes": np.arange(1, 121, dtype=np.uint64) * np.uint64(7919),
                   "subs": np.arange(1, 5, dtype=np.uint64) * np.uint64(104729)}
            copy = [(d,) + self.RUN.null_rows(a, b, c, cen, "minute", 1) for d, a, b, c in self._days(g, t, u)]
            G, T, U = (np.concatenate([x[i] for x in copy]) for i in (1, 2, 3))
            for rows in ((g, t, u), (G, T, U)):
                sc = V.score_table(C, self._table(*rows, 120, 4), groups=True)
                nodes, comps, _ = self.SP.v3_flag_cores(*rows, C, 120)
                self.assertEqual(sc["b60_k3"]["flagged"][gi], nodes.size)
                self.assertEqual(sc["b60_k3"]["groups"][gi], comps[:10])
            sc = V.score_table(C, self._table(g, t, u, 120, 4))
            self.assertGreater(sc["b60_k3"]["flagged"][gi], 0)
            for pk, r in sc.items():                                 # flags only shrink as t gets stricter
                self.assertEqual(r["flagged"], sorted(r["flagged"], reverse=True), pk)
            for b in C.V31_GRID_BLOCKS_S:                            # a 2-core holds a 3-core holds a 4-core
                for i in range(len(C.V31_EDGE_P_GRID)):
                    f = [sc[f"b{b}_k{k}"]["flagged"][i] for k in (2, 3, 4)]
                    self.assertEqual(f, sorted(f, reverse=True))

    def test_fdr_cut_rule_exact(self):
        C, V = self.C, self.V
        z = [0] * 11

        def copies(sums):
            return [list(sums)] + [z] * 8
        real = [100, 50, 20, 10, 5, 4, 1, 1, 0, 0, 0]
        rows = V.fdr_rows(C, real, copies([91, 45, 18, 0, 0, 0, 0, 0, 0, 0, 0]))
        self.assertEqual([r["qualifies"] for r in rows],
                         [False, True, True, True, True, True, True, True, False, False, False])
        self.assertEqual(rows[1]["fdr"], 0.1)                        # exactly on the line qualifies
        self.assertEqual(V.fdr_cut(rows), 2e-2)
        self.assertIsNone(rows[8]["fdr"])
        rows = V.fdr_rows(C, real, copies([91, 46, 19, 9, 5, 4, 1, 1, 0, 0, 0]))
        self.assertEqual([r["qualifies"] for r in rows][:4], [False, False, False, True])
        self.assertEqual(V.fdr_cut(rows), 5e-3)
        self.assertIsNone(V.fdr_cut(V.fdr_rows(C, z, copies(z))))   # real 0 everywhere: no cut
        self.assertIsNone(V.fdr_cut(V.fdr_rows(C, [1] * 11, copies([1] * 11))))
        # design 19D fallback: no FDR cut -> loosest value where every copy flags 0; else none
        self.assertEqual(V.cut_rule(V.fdr_rows(C, z, copies([3, 1, 0] + [0] * 8))), (1e-2, "fallback_all_copies_0"))
        self.assertEqual(V.cut_rule(V.fdr_rows(C, real, copies([91, 45, 18] + [0] * 8))), (2e-2, "fdr"))
        self.assertEqual(V.cut_rule(V.fdr_rows(C, [1] * 11, copies([1] * 11))), (None, "none"))

    def test_plant_eval_equals_full_recount(self):
        """The planted-run shortcut (home subreddits only) equals computing everything again, including real pairs
        that fall below 2 when planted accounts push a second over the 50-account cap."""
        C, V, SP = self.C, self.V, self.SP
        rng = np.random.default_rng(8)
        g, t, u = self._rows(9, n=9000, n_acc=200, n_sub=5, busy=True)
        n_real, n_all, n_sub = 200, 215, 5
        gp, tp, up = [], [], []
        for e in range(60):
            tt = int(t[rng.integers(t.size)])
            sg = int(rng.choice([0, 2]))
            for m in rng.choice(10, 3, replace=False):
                gp.append(sg); tp.append(tt + (int(rng.integers(1, 4)) if e % 4 == 0 else 0)); up.append(n_real + int(m))
        for j in range(10):                                         # 45 + 10 accounts > 50: the busy second drops
            gp.append(0); tp.append(T0 + 5000); up.append(n_real + 5 + j)
        gp, tp, up = (np.array(x, np.int64) for x in (gp, tp, up))
        real = self._table(g, t, u, n_real, n_sub)
        days = self._days(g, t, u)
        H = np.isin(np.arange(n_sub), [0, 2])
        hd = [(d, gg[H[gg]], tt[H[gg]], uu[H[gg]]) for d, gg, tt, uu in days]
        ev = V.plant_eval(C, hd, (gp, tp, up), n_real, n_all, n_sub, T0, T0 + 4 * DAY, real)
        G, T, U = np.concatenate([g, gp]), np.concatenate([t, tp]), np.concatenate([u, up])
        full = self._table(G, T, U, n_all, n_sub)
        self.assertTrue((full["hi"] >= n_real).any())
        k1 = SP.pair_key(ev["lo"], ev["hi"])
        o = np.argsort(k1)
        self.assertTrue(np.array_equal(k1[o], SP.pair_key(full["lo"], full["hi"])))
        for f in ["obs"] + [f"S0_{b}" for b in C.V31_GRID_BLOCKS_S]:
            self.assertTrue(np.array_equal(np.asarray(ev[f])[o], full[f]), f)
        busy = (real["lo"] >= 20) & (real["hi"] < 65) & (real["lo"] < 65)
        self.assertGreater(int(busy.sum()), 500)                    # the busy pairs were real candidates ...
        kf = set(SP.pair_key(full["lo"], full["hi"]).tolist())
        self.assertLess(sum(int(x) in kf for x in SP.pair_key(real["lo"][busy], real["hi"][busy])), 50)  # ... and fell
        s1 = V.score_table(C, ev, n_real=n_real)
        s2 = V.score_table(C, full, n_real=n_real)
        self.assertEqual(s1, s2)
        self.assertGreater(s1["b60_k3"]["planted"][0], 0)

    # ------------------------------------------------------------ driver
    def _write_month(self, d, rng, start, days=6, n_acc=1500, n_sub=12, group=True):
        os.makedirs(os.path.join(d, "acts"))
        hashes = rng.integers(1, 2**63, n_acc + 8, dtype=np.int64).astype(np.uint64)
        subs = rng.integers(1, 2**63, n_sub, dtype=np.int64).astype(np.uint64)
        for dd in range(days):
            n = 9000
            t = start + dd * DAY + rng.integers(0, DAY, n)
            a = hashes[(rng.pareto(1.0, n) * 40).astype(np.int64) % n_acc]
            s = subs[rng.choice(n_sub, n, p=np.arange(n_sub, 0, -1) / np.arange(n_sub, 0, -1).sum())]
            fl = np.where(rng.random(n) < 0.05, 1, 0).astype(np.uint16)
            a[rng.random(n) < 0.03] = 0
            if group:                                   # a real group: accounts 1500-1507 co-post in one second
                ev_t = start + dd * DAY + rng.integers(0, DAY, 8)
                for tt in ev_t:
                    mem = hashes[n_acc - 8 + rng.choice(8, 3, replace=False)]
                    t = np.concatenate([t, np.full(3, tt)]); a = np.concatenate([a, mem])
                    s = np.concatenate([s, np.full(3, subs[0])]); fl = np.concatenate([fl, np.zeros(3, np.uint16)])
                n = t.size
            o = np.lexsort((t, s))
            np.savez(os.path.join(d, "acts", time_name(start + dd * DAY) + ".npz"),
                     t=t[o].astype(np.uint32), a=a[o], s=s[o], th=np.zeros(n, np.uint64), fl=fl[o])
        return hashes, subs

    def test_driver_end_to_end_matches_sw_run(self):
        C = self.C
        rng = np.random.default_rng(9)
        d = tempfile.mkdtemp()
        try:
            T9 = 1788220800                                            # 2026-09-01 (development-only month)
            hashes, subs = self._write_month(d, rng, T9)
            ref = self.RUN.main([d, os.path.join(d, "work_run"), os.path.join(d, "run.json"), "2026-09"])
            out = os.path.join(d, "out", "out.json")
            res = self.V.main([d, os.path.join(d, "work"), out, "2026-09"])
            self.assertTrue(os.path.exists(os.path.join(d, "out", "STATUS.txt")))
            self.assertEqual(len(res["datasets"]), 10)
            self.assertEqual(len(res["planted"]), 24)
            self.assertEqual(len(res["robustness_points"]), 9)
            gi = list(C.V31_EDGE_P_GRID).index(1e-3)
            main = res["robustness_points"]["b60_k3"]["by_edge_p"][gi]
            # the same numbers as the frozen June driver where they overlap
            self.assertEqual(main["real_flagged"], ref["v3"]["real"]["accounts_flagged"])
            self.assertEqual(main["copies_flagged"][0], ref["v3"]["null_minute_1"]["accounts_flagged"])
            for name in ("real", "null_minute_1"):
                self.assertEqual(res["datasets"][name]["pairs_kept_min_obs"], ref["v3"][name]["pairs_kept_prefilter"])
                self.assertEqual(res["datasets"][name]["pairs_with_any_shared_second"],
                                 ref["v3"][name]["pairs_with_any_shared_second"])
            old = [p for p in ref["planted"] if p["test"] == "v3"]
            self.assertEqual(len(old), 15)
            for p in old:
                q = [x for x in res["planted"] if (x["scenario"], x["seed"]) == (p["scenario"], p["seed"])]
                self.assertEqual(len(q), 1)
                q = q[0]
                self.assertEqual((q["planted_accounts"], q["planted_comments"]),
                                 (p["planted_accounts"], p["planted_comments"]))
                self.assertEqual(q["points"]["b60_k3"]["planted"][gi], p["edge_p"]["planted_flagged"], p["scenario"])
                self.assertEqual(q["points"]["b60_k3"]["real"][gi], p["edge_p"]["real_flagged"], p["scenario"])
            se = [x for x in res["planted"] if x["scenario"] == "small_exact"]
            self.assertTrue(all(x["points"]["b60_k3"]["planted"][gi] > 0 for x in se))
            self.assertEqual(res["v31"]["june_rule"]["recall"]["small_exact"]["per_seed_flagged"],
                             [x["points"]["b60_k3"]["planted"][gi] for x in se])
            lag = [x for x in res["planted"] if x["scenario"].startswith("medium_lag")]
            self.assertEqual(len(lag), 9)
            self.assertTrue(all(x["events"] == round(80 * 6 / 7) for x in lag))
            self.assertEqual(sorted(res["v31"]["recall_by_edge_p"]), sorted(C.V31_U6_SCENARIOS))
            self.assertIn(res["robustness"]["points_hit"], range(10))
            self.assertEqual(res["gap_audit"], "not given")
            # the real group is flagged and the copies are not: a cut exists and the at-cut numbers are filled in
            self.assertGreaterEqual(main["real_flagged"], 8)
            self.assertEqual(main["copies_flagged"], [0] * 9)
            cut = res["v31"]["fdr_cut"]
            self.assertIn(cut, C.V31_EDGE_P_GRID)
            self.assertGreaterEqual(cut, 1e-3)
            pt = res["robustness_points"]["b60_k3"]
            self.assertEqual(pt["fdr_cut"], cut)
            ci = list(C.V31_EDGE_P_GRID).index(cut)
            self.assertTrue(pt["by_edge_p"][ci]["qualifies"])
            self.assertTrue(all(not r["qualifies"] for r in pt["by_edge_p"][:ci]))
            self.assertEqual(res["v31"]["U2_real_flagged_at_fdr_cut"], pt["by_edge_p"][ci]["real_flagged"])
            self.assertEqual(res["v31"]["U6_runs"], 24)
            from fractions import Fraction
            u6 = sum(Fraction(x["points"]["b60_k3"]["planted"][ci], x["planted_accounts"]) for x in res["planted"]) / 24
            self.assertEqual(res["v31"]["U6_mean_recall_exact"], f"{u6.numerator}/{u6.denominator}")
            rec = pt["at_fdr_cut"]["recall"]
            for line_set, key in ((C.V31_P1, "P1"), (C.V31_P2, "P2")):
                want = all(Fraction(rec[s]["mean_recall_exact"]) >= Fraction(str(v)) for s, v in line_set)
                self.assertEqual(pt[key], want)
            self.assertEqual(pt["hit"], pt["P1"] and pt["P2"])
            self.assertEqual(res["robustness"]["points_hit"],
                             sum(1 for x in res["robustness_points"].values() if x["hit"]))
            with open(out, encoding="utf-8") as fh:
                text = fh.read()
            for h in list(hashes[:200]) + list(subs):
                self.assertNotIn(str(int(h)), text)
                self.assertNotIn(format(int(h), "x"), text)
            # a rerun reuses the cached stages and gives the same numbers
            res2 = self.V.main([d, os.path.join(d, "work"), os.path.join(d, "out", "out2.json"), "2026-09"])
            for k in ("datasets", "robustness_points", "robustness", "v31", "planted"):
                self.assertEqual(json.dumps(res2[k], sort_keys=True), json.dumps(res[k], sort_keys=True))
            # gap audit given: every hour flagged -> every event hour counted
            hrs = [{"hour_start_utc": T9 + 3600 * h} for h in range(30 * 24)]
            gp = os.path.join(d, "gap.json")
            with open(gp, "w", encoding="utf-8") as fh:
                json.dump({"month": "2026-09", "flagged_hours": hrs}, fh)
            res3 = self.V.main([d, os.path.join(d, "work"), os.path.join(d, "out", "out3.json"), "2026-09", gp])
            ga = res3["gap_audit"]["planted_events_in_flagged_hours"]
            self.assertEqual(len(ga), 24)
            self.assertTrue(all(x["event_hours_flagged"] > 0 for x in ga))
            with open(gp, "w", encoding="utf-8") as fh:
                json.dump({"month": "2026-08", "flagged_hours": hrs}, fh)
            with self.assertRaises(SystemExit):                       # an audit of another month
                self.V.main([d, os.path.join(d, "work"), os.path.join(d, "out", "out4.json"), "2026-09", gp])
            for m in ("2026-06", "2026-04", "2026-11"):               # not development-only, not frozen (Dec 9: 2026-05 -> 2026-04, May is frozen in v7)
                with self.assertRaises(SystemExit):
                    self.V.main([d, os.path.join(d, "work_x"), os.path.join(d, "x.json"), m])
            self.assertFalse(os.path.exists(os.path.join(d, "work_x")))
        finally:
            shutil.rmtree(d)


try:
    import orjson  # noqa: F401
except ImportError:  # pragma: no cover
    orjson = None


@unittest.skipIf(np is None or zstandard is None or orjson is None, "numpy, zstandard or orjson not installed")
class GapAudit(unittest.TestCase):
    """Design section 19A item 5 (Dec 8 2026): sw_gap_audit.py on a fake monthly comments file, checked against a
    plain-Python count; resume after a killed run; the worker pool gives the same numbers; no author in the output."""

    M0 = 1780272000                                   # 2026-06-01 00:00 UTC (synthetic times only)

    @classmethod
    def setUpClass(cls):
        mods()
        import sw_gap_audit
        cls.A = sw_gap_audit
        cls.d = tempfile.mkdtemp()
        cls.src, cls.rows, cls.extra = cls._write_dump(os.path.join(cls.d, "RC_2026-06.zst"))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d)

    @classmethod
    def _write_dump(cls, path):
        """30 days x 24 hours; IDs rise with time from just below a chunk edge. Hour 100 loses 40% of its IDs,
        hour 200 has 10 comments, hour 300 none, hours 400-401 lose exactly 4% (under the 5% floor); about 1% lost elsewhere.
        Plus repeated lines, lines from outside the month, bad lines and a nested "id" key."""
        import zstandard as Z
        rnd = random.Random(11)
        nid = (3 << 24) - 700
        rows, lines = [], []
        for h in range(720):
            n = {200: 10, 300: 0, 400: 50, 401: 50}.get(h, 40 + rnd.randrange(20))
            drop = {100: 0.4}.get(h, 0.01)
            for j in range(n):
                t = cls.M0 + 3600 * h + j * 3600 // max(n, 1)
                if h in (400, 401):
                    keep = j not in (10, 30)                # exactly 2 of 50 missing: 4%
                elif h == 100 and 5 <= j < 13:
                    keep = False                            # the month's longest gap: 8 IDs
                else:
                    keep = j == 0 or rnd.random() >= drop   # an hour's first ID is never dropped
                if keep:
                    rows.append((nid, t))
                nid += 1
        def b36(x):
            s = ""
            while x:
                x, r = divmod(x, 36)
                s = "0123456789abcdefghijklmnopqrstuvwxyz"[r] + s
            return s
        for i, t in rows:
            d = {"author": "SomeUserName123", "subreddit": "examplesub", "body": 'he said "id":"zz" here',
                 "created_utc": t, "id": b36(i), "media_metadata": {"abc": {"id": "zzzzzzz", "e": "Image"}}}
            if i % 7 == 0:
                d["created_utc"] = str(t)              # string times occur in dumps
            lines.append(json.dumps(d))
        for i, t in rows[5000:5005]:                   # repeated lines
            lines.append(json.dumps({"id": b36(i), "created_utc": t, "author": "SomeUserName123"}))
        lines.append(json.dumps({"id": b36(10 ** 9), "created_utc": cls.M0 - 5, "author": "SomeUserName123"}))
        lines.append(json.dumps({"id": b36(1), "created_utc": cls.M0 + 30 * DAY, "author": "SomeUserName123"}))
        lines += ["not json", json.dumps({"created_utc": cls.M0 + 10}), json.dumps({"id": "a_b", "created_utc": 1})]
        raw = ("\n".join(lines) + "\n").encode("utf-8")
        with open(path, "wb") as fh:
            fh.write(Z.ZstdCompressor(level=3).compress(raw))
        return path, rows, {"dups": 5, "outside": 2, "bad": 3}

    def _expected(self):
        """Plain-Python reference for every hourly number and flag."""
        import datetime
        import statistics
        from fractions import Fraction
        first = {}
        for i, t in self.rows:
            first.setdefault(i, t)
        ids = sorted(first)
        hour = {i: (first[i] - self.M0) // 3600 for i in ids}
        present = [0] * 720
        missing = [0] * 720
        for i in ids:
            present[hour[i]] += 1
        for a, b in zip(ids, ids[1:]):
            missing[hour[a]] += b - a - 1
        shares = [Fraction(missing[h], present[h] + missing[h]) if present[h] + missing[h] else None
                  for h in range(720)]
        thr = max(Fraction(1, 20), 3 * statistics.median([s for s in shares if s is not None]))
        how = [datetime.datetime.fromtimestamp(self.M0 + 3600 * h, datetime.timezone.utc) for h in range(720)]
        how = [x.weekday() * 24 + x.hour for x in how]
        flags = []
        for h in range(720):
            same = [present[k] for k in range(720) if how[k] == how[h]]
            fm = shares[h] is not None and shares[h] > thr
            fc = present[h] < Fraction(1, 2) * statistics.median(same)
            flags.append((fm, fc))
        return present, missing, flags, how

    def _run(self, name, **kw):
        out = os.path.join(self.d, name, "out.json")
        res = self.A.audit(self.src, os.path.join(self.d, name, "work"), out, "2026-06", **kw)
        with open(out, encoding="utf-8") as fh:
            return res, fh.read()

    def test_counts_and_flags_equal_plain_count(self):
        res, text = self._run("plain")
        present, missing, flags, how = self._expected()
        self.assertEqual([h["present"] for h in res["hours"]], present)
        self.assertEqual([h["missing"] for h in res["hours"]], missing)
        self.assertEqual([(h["flag_missing_share"], h["flag_low_count"]) for h in res["hours"]], flags)
        self.assertEqual([h["hour_of_week"] for h in res["hours"]], how)
        self.assertEqual((res["repeated_ids"], res["comments_outside_month"], res["bad_lines"]),
                         (self.extra["dups"], self.extra["outside"], self.extra["bad"]))
        self.assertEqual(res["lines"], len(self.rows) + 5 + 2 + 3)
        by_h = {}
        for i, t in self.rows:
            by_h.setdefault((t - self.M0) // 3600, []).append(i)
        for h in (0, 100, 719):
            self.assertEqual((res["hours"][h]["id_min"], res["hours"][h]["id_max"]), (min(by_h[h]), max(by_h[h])))
        self.assertIsNone(res["hours"][300]["id_min"])
        f = {h["hour_start_utc"] for h in res["flagged_hours"]}
        self.assertIn(self.M0 + 3600 * 100, f)                     # 40% missing
        self.assertIn(self.M0 + 3600 * 200, f)                     # 10 comments
        self.assertIn(self.M0 + 3600 * 300, f)                     # none at all
        self.assertTrue(res["hours"][100]["flag_missing_share"] and not res["hours"][100]["flag_low_count"])
        self.assertTrue(res["hours"][200]["flag_low_count"] and not res["hours"][200]["flag_missing_share"])
        self.assertFalse(res["hours"][400]["flagged"] or res["hours"][401]["flagged"])   # under the 5% floor
        self.assertEqual(res["flagged_hour_count"], sum(1 for a, b in flags if a or b))
        inflag = sum(p for p, (a, b) in zip(present, flags) if a or b)
        self.assertEqual(res["comments_in_flagged_hours"], inflag)
        self.assertEqual(res["U5_share_exact"], str(__import__("fractions").Fraction(inflag, sum(present))))
        self.assertAlmostEqual(res["missing_share_overall"], sum(missing) / (sum(missing) + sum(present)), places=6)
        gl = []                                                    # exact top ten: size desc, lower ID asc
        srt = sorted({i for i, _ in self.rows})
        hr = {}
        for i, t in self.rows:
            hr.setdefault(i, (t - self.M0) // 3600)
        for a, b in zip(srt, srt[1:]):
            if b - a > 1:
                gl.append((-(b - a - 1), a))
        gl = sorted(gl)[:10]
        self.assertEqual([(g["size"], g["after_id"], g["hour_start_utc"]) for g in res["largest_gaps"]],
                         [(-s, a, self.M0 + 3600 * hr[a]) for s, a in gl])
        self.assertGreaterEqual(res["largest_gaps"][0]["size"], 8)
        self.assertEqual(res["largest_gaps"][0]["hour_start_utc"], self.M0 + 3600 * 100)
        self.assertEqual(res["comments_present"], len({i for i, _ in self.rows}))
        for s in ("SomeUserName123", "examplesub", "Image", "zzzzzzz"):
            self.assertNotIn(s, text)
        self.assertEqual(res["fields_read"], ["id", "created_utc"])
        self.assertTrue(os.path.exists(os.path.join(self.d, "plain", "STATUS.txt")))

    def test_resume_after_kill_gives_same_numbers(self):
        ref, _ = self._run("ref", block=1 << 14)
        with self.assertRaises(self.A._Stop):
            self._run("kill", block=1 << 14, ckpt=1 << 16, _stop_after=3)
        work = os.path.join(self.d, "kill", "work")
        with open(os.path.join(work, "state.json"), encoding="utf-8") as fh:
            s = json.load(fh)
        self.assertFalse(s["done"])
        self.assertGreater(s["consumed"], 0)
        self.assertEqual([f for f in os.listdir(work) if f.startswith("ckpt_")], [s["dir"]])
        res, _ = self._run("kill", block=1 << 14, ckpt=1 << 16)
        for k in ("hours", "flagged_hours", "repeated_ids", "lines", "bad_lines", "comments_outside_month",
                  "U5_share_exact", "largest_gaps"):
            self.assertEqual(res[k], ref[k], k)
        res2, _ = self._run("kill", block=1 << 14)                   # done: only the summary is redone
        self.assertEqual(res2["hours"], ref["hours"])

    def test_worker_pool_same_numbers(self):
        ref, _ = self._run("ref2")
        res, _ = self._run("pool", workers=2, block=1 << 15)
        for k in ("hours", "repeated_ids", "lines", "bad_lines", "comments_outside_month"):
            self.assertEqual(res[k], ref[k], k)

    def test_hour_of_week_and_locked_month(self):
        self.assertEqual(self.A.hour_of_week(0), 3 * 24)            # 1970-01-01 00:00 was a Thursday
        self.assertEqual(self.A.hour_of_week(1780272000 // 3600), 0)  # 2026-06-01 00:00 was a Monday
        with self.assertRaises(SystemExit):
            self.A.audit(self.src, os.path.join(self.d, "x"), os.path.join(self.d, "x.json"), "2026-11")


def time_name(t):
    import time
    return time.strftime("%Y-%m-%d", time.gmtime(t))


if __name__ == "__main__":
    unittest.main()
