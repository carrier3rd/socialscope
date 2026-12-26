"""Wave attribution (keyword study design 9.6), server side, on synthetic data only. Dec 1 2026.

One test (or more) per rule: constants-hash refusal for every program; lock and seal refusals; expectation, peak,
onset and end walks, merging; the "before" tolerances; each label and their precedence; the roamer rule and the home
cluster; clustering determinism (and agreement with scipy's average linkage); the TS1 timing statistics; the
completeness check; the stream exporter keeping no names or text; and an end-to-end synthetic May with one wave of
each label, checking that no account hash reaches any output.
The pod pass (kwwaves.py) has its own synthetic test in the private repo (runpod/kwstudy/kwwaves_test.py).
"""
import gc, gzip, json, os, shutil, sqlite3, subprocess, sys, tempfile, time, unittest

try:
    import numpy as np
    import scipy  # noqa: F401
    import zstandard  # noqa: F401
except ImportError:  # pragma: no cover
    np = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WAVES = os.path.join(ROOT, "scripts", "kwstudy", "waves")
PROGRAMS = ["wv_stage.py", "wv_outsiders.py", "wv_waves.py", "wv_clusters.py", "wv_attribute.py", "wv_streams.py"]
H, D = 3600, 86400
APR0, MAY0, JUN0 = 1775001600, 1777593600, 1780272000
AUG0, SEP0, OCT0 = 1785542400, 1788220800, 1790812800


def mods():
    sys.path.insert(0, WAVES)
    import wvcommon, wv_waves, wv_attribute, wv_clusters, wv_streams, wv_stage, wv_outsiders  # noqa: E401
    return wvcommon, wv_waves, wv_attribute, wv_clusters, wv_streams, wv_stage, wv_outsiders


@unittest.skipIf(np is None, "numpy/scipy/zstandard not installed")
class Rules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.W, cls.WV, cls.AT, cls.CL, cls.ST, _, _ = mods()
        cls.C = cls.W.load_constants()

    # ---- constants
    def test_constants_match_design_table(self):
        C = self.C
        self.assertEqual((C.BURST_MIN_ACCOUNTS, C.BURST_S, C.DELETE_AFTER_DAYS), (5, 1800, 90))
        self.assertEqual((C.VERSION, C.LOOKBACK_DAYS, C.MIN_SUB_COMMENTS, C.PEAK_MIN_ACCOUNTS, C.PEAK_QUANTILE), (2, 28, 1000, 5, 0.999))
        self.assertEqual((C.ONSET_MAX_HOURS, C.END_MAX_HOURS, C.WAVE_THREAD_MIN_ACCOUNTS, C.TRIGGER_WINDOW_S), (12, 12, 5, 43200))
        self.assertEqual((C.TOL_REDDIT_S, C.TOL_CHAT_S, C.TOL_TRANSCRIPT_S, C.TITLE_MATCH_WORDS, C.CHAT_TITLE_MIN_CHATTERS), (0, 120, 600, 6, 3))
        self.assertEqual(C.LABELS, ("insufficient data", "link-traced", "stream-traced", "search-reachable only", "untraced"))
        self.assertEqual((C.SEARCH_MIN_ROAMER_SHARE, C.ROAMER_MIN_OTHER_CLUSTERS, C.ROAMER_MIN_NAMED_SHARE), ((1, 2), 3, (2, 3)))
        self.assertEqual((C.BUSIEST_TOP_SHARE, C.CLUSTER_MIN_ACCOUNTS, C.ATTACH_MIN_ACCOUNTS, C.FINE_CUT_RANGE, C.COARSE_CUT),
                         ((1, 100), 200, 30, (10, 40), 6))
        self.assertEqual((C.CLUSTER_MONTH, C.MIN_CELL, C.GAP_SHORT_S, C.LINKAGE), ("2026-09", 5, 600, "average"))
        self.assertEqual(C.TIMING_STATS, ("delay_median_s", "delay_iqr_s", "gap_median_s", "gap_min_s", "gap_share_under_600s", "burstiness"))
        self.assertIsInstance(C.SEED, int)

    def test_constants_module_is_data_only_and_carries_no_dodge_spelling(self):
        src = open(os.path.join(WAVES, "wave_constants.py"), encoding="utf-8").read()
        self.assertNotIn("def ", src)
        self.assertNotIn("import ", src)
        for c in self.C.TOKEN_CFG.values():
            self.assertNotIn("dodge", c)            # dodge spellings come only from the private terms file

    def _copy(self, tamper):
        d = tempfile.mkdtemp()
        for f in os.listdir(WAVES):
            if f.endswith(".py"):
                shutil.copy(os.path.join(WAVES, f), d)
        if tamper:
            p = os.path.join(d, "wave_constants.py")
            with open(p, "rb") as fh:
                b = fh.read()
            with open(p, "wb") as fh:
                fh.write(b.replace(b"MIN_CELL = 5", b"MIN_CELL = 3"))
        return d

    def _run(self, d, prog, *args):
        return subprocess.run([sys.executable, "-I", os.path.join(d, prog), *args], capture_output=True, text=True)

    def test_every_program_refuses_tampered_constants(self):
        d = self._copy(True)
        try:
            for prog in PROGRAMS:
                nargs = {"wv_stage.py": 2, "wv_outsiders.py": 3, "wv_waves.py": 1, "wv_clusters.py": 2,
                         "wv_attribute.py": 7, "wv_streams.py": 0}[prog]
                args = (["hasan", "nope", "nope"] if prog == "wv_streams.py" else ["nope"] * nargs) + ["2026-05"]
                r = self._run(d, prog, *args)
                self.assertEqual(r.returncode, 2, prog + r.stderr)
                self.assertIn("does not match the recorded", r.stderr, prog)
        finally:
            shutil.rmtree(d)

    def test_every_program_refuses_locked_months_before_reading(self):
        d = self._copy(False)
        try:
            for month in ("2026-11", "2026-12", "2027-03"):
                for prog in PROGRAMS:
                    nargs = {"wv_stage.py": 2, "wv_outsiders.py": 3, "wv_waves.py": 1, "wv_clusters.py": 2,
                             "wv_attribute.py": 7, "wv_streams.py": 0}[prog]
                    args = (["hasan", "nope", "nope"] if prog == "wv_streams.py" else ["does_not_exist"] * nargs) + [month]
                    r = self._run(d, prog, *args)
                    self.assertEqual(r.returncode, 2, prog + month + r.stderr)
                    self.assertTrue("locked window" in r.stderr or "clusters are built from" in r.stderr, prog + r.stderr)
        finally:
            shutil.rmtree(d)

    def test_programs_take_no_flags(self):
        d = self._copy(False)
        try:
            r = self._run(d, "wv_waves.py", "work", "2026-05", "--peak-min", "3")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("usage", r.stdout + r.stderr)
        finally:
            shutil.rmtree(d)

    def test_seal_and_locks(self):
        W, C = self.W, self.C
        self.assertEqual(W.check_month(C, "2026-05"), [])
        self.assertEqual(W.check_month(C, "2026-10"), [(1791259200, 1792468800)])
        with self.assertRaises(W.Refused):
            W.check_month(C, "2026-11")
        with self.assertRaises(W.Refused):
            W.check_span(C, 1791259200 - 10, 1791259200 + 10, "x")
        # October: an hour is usable only if neither it nor its 28-day look-back touches Oct 6-19; so only the
        # hours before the seal starts (Oct 1 to Oct 6 03:00 UTC) are usable in October
        hours, ok = self.WV.usable_hours(C, "2026-10", W.month_bounds("2026-09")[0])
        t = hours * 3600
        self.assertTrue(ok[t < 1791259200].all())
        self.assertFalse(ok[t >= 1791259200].any())
        # May with April indexed: every hour usable; without April, only from May 29
        hours, ok = self.WV.usable_hours(C, "2026-05", APR0)
        self.assertTrue(ok.all())
        hours, ok = self.WV.usable_hours(C, "2026-05", MAY0)
        self.assertEqual(int(hours[ok][0]) * 3600, MAY0 + 28 * D)

    # ---- expectation, peaks, onset and end
    def test_expectation_is_leave_one_day_out(self):
        C = self.C
        hours = np.arange(MAY0 // H, MAY0 // H + 31 * 24)
        y = np.zeros(len(hours)); y[24 * 3 + 5] = 31.0          # one big hour on day 3
        ok = np.ones(len(hours), bool)
        mu, alpha = self.WV.expectation(C, y, hours, ok)
        self.assertEqual(mu[24 * 3 + 5], 0.0)                     # its own day is left out
        same_cell = self.W.cell_of(hours, C) == self.W.cell_of(hours[24 * 3 + 5:24 * 3 + 6], C)[0]
        others = np.flatnonzero(same_cell); others = others[others != 24 * 3 + 5]
        self.assertTrue(np.allclose(mu[others], 31.0 / (same_cell.sum() - 1)))

    def test_peak_needs_five_accounts_and_the_999_point(self):
        C = self.C
        n = 48
        y = np.zeros(n); mu = np.full(n, 0.2); ok = np.ones(n, bool)
        mu[30:32] = 10.0
        q, _ = self.WV.ppf_sf(C, mu, np.zeros(n), 5)
        self.assertTrue(q[0] < 4 and q[30] > 5)
        y[10] = 4                  # above the 99.9% point but under the 5-account floor
        y[20] = 5                  # peak
        y[30] = q[30]              # at the 99.9% point: not above it
        y[31] = q[31] + 1          # above it: peak
        y[29] = 0
        ws, _ = self.WV.find_waves(C, y, mu, q, ok)
        self.assertEqual([p for _, p, _ in ws], [20, 31])
        q_nb, _ = self.WV.ppf_sf(C, mu, np.full(n, 0.5), 5)
        self.assertTrue((q_nb >= q).all())     # extra variance raises the cut

    def test_onset_and_end_walks(self):
        C = self.C
        n = 80
        mu = np.full(n, 1.0); ok = np.ones(n, bool); q = np.full(n, 6.0)
        y = np.zeros(n)
        y[25:40] = 2.0                         # above expectation from 25; peak at 40; run back stops at 12 h
        y[40] = 9
        y[41:44] = 2.0; y[44] = 1.0            # 1.0 is not above 1.0 -> end at 43
        ws, _ = self.WV.find_waves(C, y, mu, q, ok)
        self.assertEqual(ws, [(28, 40, 43)])
        ok2 = ok.copy(); ok2[35] = False       # an unusable hour ends the walk
        ws, _ = self.WV.find_waves(C, y, mu, q, ok2)
        self.assertEqual(ws[0][0], 36)

    def test_peaks_inside_a_wave_merge_and_next_onset_starts_after(self):
        C = self.C
        n = 80
        mu = np.full(n, 1.0); ok = np.ones(n, bool); q = np.full(n, 6.0); y = np.zeros(n)
        y[10] = 9; y[11] = 2; y[12] = 9; y[13:16] = 2; y[16] = 0
        y[17] = 2; y[18] = 9
        ws, merged = self.WV.find_waves(C, y, mu, q, ok)
        self.assertEqual(merged, 1)
        self.assertEqual(ws, [(10, 10, 15), (17, 18, 18)])
        y2 = y.copy(); y2[16] = 2                 # continuous: 18 is inside the first wave's span (end 22)
        ws, merged = self.WV.find_waves(C, y2, mu, q, ok)
        self.assertEqual(len(ws), 1)

    # ---- before, labels, roamers, home cluster
    def test_before_tolerances(self):
        C, b = self.C, self.AT.before
        t0 = 1_000_000
        self.assertTrue(b(C, t0 - 43200, t0, 0)); self.assertFalse(b(C, t0 - 43201, t0, 0))
        self.assertTrue(b(C, t0, t0, C.TOL_REDDIT_S)); self.assertFalse(b(C, t0 + 1, t0, C.TOL_REDDIT_S))
        self.assertTrue(b(C, t0 + 120, t0, C.TOL_CHAT_S)); self.assertFalse(b(C, t0 + 121, t0, C.TOL_CHAT_S))
        self.assertTrue(b(C, t0 + 600, t0, C.TOL_TRANSCRIPT_S)); self.assertFalse(b(C, t0 + 601, t0, C.TOL_TRANSCRIPT_S))

    def test_label_precedence(self):
        f = self.AT.choose_label
        self.assertEqual(f(True, True, 1, 1, [0]), 0)
        self.assertEqual(f(False, False, 1, 1, [0]), 0)
        self.assertEqual(f(False, True, 1, 1, [0]), 1)
        self.assertEqual(f(False, True, None, 1, [0]), 2)
        self.assertEqual(f(False, True, None, None, [0]), 3)
        self.assertEqual(f(False, True, None, None, []), 4)

    def test_thread_level_burst_start(self):
        C, f = self.C, self.AT.wave_start
        # 5 distinct accounts within 30 min starting at 1000; an earlier lone comment at 100 does not start it
        t = [100, 1000, 1200, 1500, 2000, 2700]
        self.assertEqual(f(C, t, [9, 1, 2, 3, 4, 5], None), (1000, 5))
        # a comment at exactly t + 1800 is outside the window
        self.assertIsNone(f(C, [0, 10, 20, 30, 1800], [1, 2, 3, 4, 5], None)[0])
        self.assertEqual(f(C, [0, 10, 20, 30, 1799], [1, 2, 3, 4, 5], None)[0], 0)
        # repeat comments by one account count once
        r = f(C, [0, 1, 2, 3, 4, 5, 6], [1, 1, 2, 2, 3, 3, 4], None)
        self.assertEqual(r, (None, 4))
        # never before the post's creation
        self.assertEqual(f(C, [0, 10, 20, 30, 40, 100, 110, 120, 130, 140], list(range(10)), 50)[0], 100)
        # no burst -> no t0, and the wave is "insufficient data" (design 0360acf)
        self.assertIsNone(f(C, [0, 1000, 2000, 3000, 4000, 5000], [1, 2, 3, 4, 5, 6], None)[0])
        self.assertEqual(self.AT.choose_label(True, True, 1, None, []), 0)

    def test_roamer_rule(self):
        C, f = self.C, self.AT.roamer_flags
        K = len(C.NAMES)

        def named(rows):
            m = np.zeros((len(rows), K), bool)
            for i, r in enumerate(rows):
                m[i, 0] = r
            return m
        # 3 other clusters, all named -> roamer for name 0 only
        r = f(C, [2, 3, 4], named([1, 1, 1]), 1)
        self.assertTrue(r[0]); self.assertFalse(r[1:].any())
        self.assertFalse(f(C, [2, 3, 3], named([1, 1, 1]), 1)[0])              # only 2 other clusters
        self.assertFalse(f(C, [1, 2, 3], named([1, 1, 1]), 1)[0])              # home cluster does not count
        self.assertFalse(f(C, [0, 2, 3], named([1, 1, 1]), 1)[0])              # unclustered sub does not count
        self.assertTrue(f(C, [2, 3, 4], named([1, 1, 0]), 1)[0])               # exactly 2/3
        self.assertFalse(f(C, [2, 3, 4, 5, 6], named([1, 1, 1, 0, 0]), 1)[0])  # 3/5 < 2/3
        self.assertTrue(f(C, [1, 1, 2, 3, 4], named([0, 0, 1, 1, 1]), 1)[0])   # home arrivals leave the denominator
        self.assertTrue(f(C, [2, 3, 4], named([1, 1, 1]), 0)[0])               # no home: every cluster counts

    def test_home_cluster(self):
        C, f = self.C, self.AT.home_cluster
        self.assertEqual(f(C, [3, 4], [3, 1]), 0)                 # 4 items: too little history
        self.assertEqual(f(C, [3, 4, 5], [2, 2, 1]), 3)           # 2/5 exactly; tie -> lower number
        self.assertEqual(f(C, [3, 4, 5, 6], [3, 3, 2, 2]), 0)     # 3/10 < 2/5
        self.assertEqual(f(C, [0, 7], [10, 1]), 0)                # mostly unclustered subs

    def test_timing_statistics(self):
        C = self.C
        s = self.AT.timing_stats(C, [100, 200, 400, 1400], 0)
        self.assertEqual(s["delay_median_s"], 300.0)
        self.assertEqual(s["delay_iqr_s"], float(np.percentile([100, 200, 400, 1400], 75) - np.percentile([100, 200, 400, 1400], 25)))
        g = np.array([100.0, 200.0, 1000.0])
        self.assertEqual((s["gap_median_s"], s["gap_min_s"]), (200.0, 100.0))
        self.assertAlmostEqual(s["gap_share_under_600s"], 2 / 3)
        self.assertAlmostEqual(s["burstiness"], (g.std() - g.mean()) / (g.std() + g.mean()))
        self.assertIsNone(self.AT.timing_stats(C, [5], None)["gap_median_s"])

    def test_completeness(self):
        C = self.C
        hc = np.full(31 * 24, 100)
        hc[200] = 49; hc[201] = 50
        ok = self.AT.completeness_ok(C, hc, MAY0)
        self.assertFalse(ok[200]); self.assertTrue(ok[201]); self.assertTrue(ok[0])

    def test_busiest_flag(self):
        thr = {"s": np.array([1] * 150 + [2] * 3, "<u8"), "comments": np.array(list(range(150)) + [5, 5, 1])}
        f = self.AT.busiest_flags(self.C, thr)
        self.assertEqual(f[:150].sum(), 2)          # ceil(1.5) = 2 of 150
        self.assertTrue(f[149] and f[148])
        self.assertEqual(f[150:].tolist(), [True, True, False])   # 1 of 3, ties at the cut flagged

    def test_cells_under_five(self):
        self.assertEqual([self.W.cell(n, self.C) for n in (0, 4, 5)], ["under 5", "under 5", 5])

    # ---- clustering
    def test_nn_chain_matches_scipy_average_linkage(self):
        from scipy.cluster.hierarchy import linkage, fcluster
        rng = np.random.default_rng(7)
        X = np.concatenate([rng.normal(c, 0.3, (12, 3)) for c in range(5)])
        from scipy.spatial.distance import pdist
        d = pdist(X).astype(np.float32)
        Z = self.CL.nn_chain_average(d.copy(), len(X))
        Zs = linkage(d.astype(np.float64), "average")
        for k in (2, 5, 9):
            a = self.CL.cut(Z, len(X), k)
            b = fcluster(Zs, k, "maxclust")
            pa = {tuple(np.flatnonzero(a == c)) for c in np.unique(a)}
            pb = {tuple(np.flatnonzero(b == c)) for c in np.unique(b)}
            self.assertEqual(pa, pb)
        self.assertTrue(np.allclose(np.sort(Z[:, 2]), np.sort(Zs[:, 2]), atol=1e-5))


# ---------------------------------------------------------------- synthetic world
class World:
    """Synthetic April + May 2026: 50 subs in 5 communities; regular accounts in their community; a few visitors;
    and six injected waves (link, stream, search, untraced, edge, spread)."""

    def __init__(self, W):
        self.W = W
        self.rng = np.random.default_rng(20261201)
        self.subs = [f"wsub{i:02d}" for i in range(50)]
        self.sh = {n: W.sub_hash(n) for n in self.subs}
        self.rows = []         # (t, a, s, th, fl, tok)
        self.links = []        # (t, s, th, a, tgt, kind)
        self.posts = {}        # th -> (t, s, a, tok, title)
        self.nth = 36 ** 6          # realistic 7-character base-36 thread ids
        self.used = set()
        self.acc = []
        for j in range(3500):
            a = self.new_account()
            comm = j % 5
            home = [comm * 10 + int(x) for x in self.rng.choice(10, 4, replace=False)]
            self.acc.append((a, comm, home))
        self.threads = {i: [] for i in range(50)}

    def new_account(self):
        while True:
            a = int(self.rng.integers(1, 2 ** 63)) * 2 + int(self.rng.integers(0, 2))
            if a not in self.used:
                self.used.add(a); return a

    def post(self, si, t, a, tok=0, title="a plain title for this one thread"):
        self.nth += 1
        th = self.nth
        self.posts[th] = (t, si, a, tok, title)
        self.rows.append((t, a, self.sh[self.subs[si]], th, 1, tok))
        self.threads[si].append((t, th))
        return th

    def comment(self, si, t, a, th, tok=0):
        self.rows.append((t, a, self.sh[self.subs[si]], th, 2, tok))

    def background(self, t0, days):
        rng = self.rng
        for d in range(days):
            day0 = t0 + d * D
            for si in range(50):
                for _ in range(3):
                    a = self.acc[rng.integers(len(self.acc))]
                    while si not in a[2]:
                        a = self.acc[rng.integers(len(self.acc))]
                    self.post(si, day0 + int(rng.integers(0, D)), a[0])
            for a, comm, home in self.acc:
                if rng.random() < 0.55:
                    for _ in range(int(rng.integers(1, 3))):
                        si = int(rng.choice(home)) if rng.random() > 0.01 else int(rng.integers(50))
                        cand = [th for tt, th in self.threads[si] if tt < day0 + D]
                        if not cand:
                            continue
                        th = cand[-1 - int(rng.integers(min(5, len(cand))))]
                        self.comment(si, max(day0 + int(rng.integers(0, D)), self.posts[th][0] + 60), a, th)

    def outsiders(self, comm, n):
        return [self.new_account() for _ in range(n)]


def build(tmp):
    W, WV, AT, CL, ST, STG, OUT = mods()
    C = W.load_constants()
    w = World(W)
    w.background(AUG0, 31)
    w.background(SEP0, 30)
    hasan_vis = 1 << (4 * C.NAMES.index("hasan") + C.TOK_BITS["visible"])
    rng = w.rng
    waves = {}
    # link-traced: wsub05, May 10 15:00, pointer from wsub20 at 13:30
    t = SEP0 + 9 * D + 15 * H
    th = w.post(5, t - 5 * H, w.acc[0][0]); waves["link"] = th
    for a in w.outsiders(2, 25):
        w.comment(5, t + int(rng.integers(0, 3000)), a, th)
    w.links.append((t - 90 * 60, w.sh["wsub20"], w.threads[20][-1][1], w.acc[2][0], th, 1))
    w.links.append((t + 600, w.sh["wsub21"], w.threads[21][-1][1], w.acc[3][0], th, 1))           # later, ignored
    # stream-traced: wsub15, May 12 20:00, title said by 3 chatters at 19:20, plus a pointer AFTER t0 (reactive)
    t = SEP0 + 11 * D + 20 * H
    title = "breaking news about the river bridge collapse downtown tonight"
    th = w.post(15, t - 3 * H, w.acc[5][0], title=title); waves["stream"] = th
    arr = sorted(t + int(x) for x in rng.integers(0, 3000, 25))
    for a, ta in zip(w.outsiders(0, 25), arr):
        w.comment(15, ta, a, th)
    w.links.append((t + 4 * H, w.sh["wsub30"], w.threads[30][-1][1], w.acc[7][0], th, 1))
    w.stream = dict(title=title, t=t - 40 * 60, t0_first=arr[0])
    # search-reachable only: wsub25 (community 2), May 20 18:00, title names hasan; arrivals are roamers
    roamers = [a for a, comm, home in w.acc if comm == 0][:20]
    named_threads = []
    for si in (12, 32, 42):
        nt = w.post(si, SEP0 + 3 * D, w.acc[1][0], tok=hasan_vis)
        named_threads.append((si, nt))
    for k, a in enumerate(roamers):
        for j, (si, nt) in enumerate(named_threads):
            w.comment(si, SEP0 + 4 * D + (k * 3 + j) * H + 7, a, nt)
    t = SEP0 + 19 * D + 18 * H
    th = w.post(25, t - 2 * H, w.acc[4][0], tok=hasan_vis); waves["search"] = th
    for a in roamers:
        w.comment(25, t + int(rng.integers(0, 3000)), a, th)
    # untraced: wsub35, May 22 06:00
    t = SEP0 + 21 * D + 6 * H
    th = w.post(35, t - 2 * H, w.acc[6][0]); waves["untraced"] = th
    w.untraced_t = t
    for a in w.outsiders(0, 25):
        w.comment(35, t + int(rng.integers(0, 3000)), a, th)
    # insufficient (edge): wsub45, May 1 05:00
    t = SEP0 + 5 * H
    th = w.post(45, t - 2 * H, w.acc[8][0]); waves["edge"] = th
    for a in w.outsiders(0, 25):
        w.comment(45, t + int(rng.integers(0, 3000)), a, th)
    # no burst: 25 outsiders in one thread, 12 minutes apart (never 5 within 30 minutes) -> wave, no t0
    t = SEP0 + 26 * D + 2 * H
    th = w.post(40, t - 2 * H, w.acc[9][0]); waves["noburst"] = th
    for i, a in enumerate(w.outsiders(1, 25)):
        w.comment(40, t + i * 720, a, th)
    # spread over threads: wsub08, May 25 12:00, 25 outsiders in 25 different threads
    t = SEP0 + 24 * D + 12 * H
    old = [x for tt, x in w.threads[8] if tt < t - H][-25:]
    for a, x in zip(w.outsiders(1, 25), old):
        w.comment(8, t + int(rng.integers(0, 3000)), a, x)
    w.spread_sub = "wsub08"

    rows = np.array(w.rows, dtype=[("t", "<u4"), ("a", "<u8"), ("s", "<u8"), ("th", "<u8"), ("fl", "<u2"), ("tok", "<u8")])
    # pass dir (May rows only)
    pdir = os.path.join(tmp, "pass")
    may = rows[(rows["t"] >= SEP0) & (rows["t"] < OCT0)]
    day = may["t"] // D
    for d in np.unique(day):
        r = may[day == d]
        o = np.lexsort((r["t"], r["th"], r["s"]))
        W.write_cols(os.path.join(pdir, "acts", time.strftime("%Y-%m-%d", time.gmtime(int(d) * D)) + ".npz.zst"),
                     {k: r[k][o] for k in ("t", "a", "s", "th", "fl", "tok")}, C)
    L = np.array(w.links, dtype=[("t", "<u4"), ("s", "<u8"), ("th", "<u8"), ("a", "<u8"), ("tgt", "<u8"), ("kind", "<u1")])
    L = np.concatenate([L, np.array([(SEP0 + 100, w.sh["wsub01"], 5, 7, 0, 8)], dtype=L.dtype)])
    W.write_cols(os.path.join(pdir, "links", "2026-05-01.npz.zst"), {k: L[k] for k in L.dtype.names}, C)
    pth = [th for th, p in w.posts.items() if SEP0 <= p[0] < OCT0]
    sh = [W.title_hashes(C, w.posts[th][4]) for th in pth]
    W.write_cols(os.path.join(pdir, "threads", "cur.npz.zst"), {
        "th": np.array(pth, "<u8"), "t": np.array([w.posts[x][0] for x in pth], "<u4"),
        "s": np.array([w.sh[w.subs[w.posts[x][1]]] for x in pth], "<u8"), "a": np.array([w.posts[x][2] for x in pth], "<u8"),
        "tok": np.array([w.posts[x][3] for x in pth], "<u8"), "fl": np.ones(len(pth), "<u2"),
        "sh_n": np.array([len(x) for x in sh], "<u2"), "sh": np.array([h for x in sh for h in x], "<u8")}, C)
    W.save_json(os.path.join(pdir, "manifest.json"), {"month": "2026-09", "complete_kinds": {"comments": True, "posts": True, "prevposts": True},
                                                       "salt_check": "feedfacefeedface"}, C)
    # first-seen indexes (April, May) from the same rows
    for name, lo, hi in (("fs08", AUG0, SEP0), ("fs09", SEP0, OCT0)):
        r = rows[(rows["t"] >= lo) & (rows["t"] < hi)]
        dd = r["t"] // D
        o = np.lexsort((r["t"], dd, r["s"], r["a"]))
        r, dd = r[o], dd[o]
        g = np.ones(len(r), bool); g[1:] = (r["a"][1:] != r["a"][:-1]) | (r["s"][1:] != r["s"][:-1]) | (dd[1:] != dd[:-1])
        idx = np.flatnonzero(g)
        a, s = r["a"][idx], r["s"][idx]
        t0 = np.minimum.reduceat(r["t"], idx); t1 = np.maximum.reduceat(r["t"], idx)
        b = a >> np.uint64(58)
        for k in range(64):
            m = b == k
            W.write_fsx(os.path.join(tmp, name, "firstseen", f"b{k:02d}.fsx.zst"), a[m], s[m], t0[m], t1[m])
        import zstandard
        body = "".join(f"{W.sub_hash(n):016x}\t{n}\n" for n in w.subs).encode()
        open(os.path.join(tmp, name, "firstseen", "subs.tsv.zst"), "wb").write(zstandard.ZstdCompressor().compress(body))
        json.dump({"salt_check": "feedfacefeedface", "complete_kinds": {"posts": True, "comments": True}},
                  open(os.path.join(tmp, name, "manifest.json"), "w"))
    # streams: hasan chat with the title from 3 chatters, 40 min before the wave; coverage for May
    B = ST.Builder(C)
    for i, who in enumerate(("chatter_one", "chatter_two", "chatter_three")):
        B.add_chat(w.stream["t"] + 60 * i, who, "LOL " + w.stream["title"] + " omg")
    B.add_chat(w.untraced_t + 2 * H, "chatter_four", f"https://redd.it/{np.base_repr(waves['untraced'], 36).lower()}")
    B.cov["chat"].append([SEP0, OCT0])
    B.write(os.path.join(tmp, "streams", "hasan"))
    return w, waves


@unittest.skipIf(np is None, "numpy/scipy/zstandard not installed")
class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        W, WV, AT, CL, ST, STG, OUT = mods()
        cls.W, cls.C = W, W.load_constants()
        cls.world, cls.waves = build(cls.tmp)
        t = cls.tmp
        CL.main([os.path.join(t, "fs09"), os.path.join(t, "clusters"), "2026-09"])
        STG.main([os.path.join(t, "pass"), os.path.join(t, "work"), "2026-09"])
        OUT.main([os.path.join(t, "work"), os.path.join(t, "fs08"), os.path.join(t, "fs09"), "2026-09"])
        WV.main([os.path.join(t, "work"), "2026-09"])
        # the synthetic world has no name-check answers: run it as version 2 (the real September file is pinned)
        cls._real_name_check = AT.load_name_check
        AT.load_name_check = lambda NG, work, month: ({}, None)
        AT.main([os.path.join(t, "work"), os.path.join(t, "pass"), os.path.join(t, "clusters"), os.path.join(t, "streams"),
                 os.path.join(t, "fs08"), os.path.join(t, "fs09"), os.path.join(t, "out"), "2026-09"])
        cls.detail = json.load(open(os.path.join(t, "out", "waves_detail_PRIVATE.json")))
        cls.report = json.load(open(os.path.join(t, "out", "report.json")))
        cls.CL, cls.OUT, cls.AT = CL, OUT, AT

    @classmethod
    def tearDownClass(cls):
        sys.modules['wv_attribute'].load_name_check = cls._real_name_check
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_outsiders_rerun_without_stage_is_refused(self):
        # review finding 5: buckets are gone after a finished run; a rerun of this step alone must refuse, not read
        # them as empty and overwrite good outputs
        t = self.tmp
        before = open(os.path.join(t, "work", "outsiders.json"), "rb").read()
        with self.assertRaises(SystemExit):
            self.OUT.main([os.path.join(t, "work"), os.path.join(t, "fs08"), os.path.join(t, "fs09"), "2026-09"])
        self.assertEqual(open(os.path.join(t, "work", "outsiders.json"), "rb").read(), before)

    def test_attribute_refuses_inputs_from_another_month(self):
        # review finding 3: first-seen folders swapped (or another pass) are refused before anything is written
        t = self.tmp
        with self.assertRaises(SystemExit):
            self.AT.main([os.path.join(t, "work"), os.path.join(t, "pass"), os.path.join(t, "clusters"),
                          os.path.join(t, "streams"), os.path.join(t, "fs09"), os.path.join(t, "fs08"),
                          os.path.join(t, "out_swapped"), "2026-09"])
        self.assertFalse(os.path.exists(os.path.join(t, "out_swapped", "report.json")))

    def wave(self, key):
        th = np.base_repr(self.waves[key], 36).lower()
        r = [x for x in self.detail["waves"] if x.get("thread") == th]
        self.assertEqual(len(r), 1, f"{key}: {r}")
        return r[0]

    def test_each_label(self):
        self.assertEqual(self.wave("link")["label"], "link-traced")
        self.assertEqual(self.wave("stream")["label"], "stream-traced")
        self.assertEqual(self.wave("search")["label"], "search-reachable only")
        self.assertEqual(self.wave("search")["search_name"], "hasan")
        self.assertEqual(self.wave("untraced")["label"], "untraced")
        self.assertEqual(self.wave("edge")["label"], "insufficient data")
        nb = self.wave("noburst")
        self.assertEqual(nb["label"], "insufficient data")
        self.assertIsNone(nb["t0"])
        self.assertIn("no-burst", nb["insufficient_why"])

    def test_trigger_details(self):
        lk = self.wave("link")
        self.assertEqual(lk["delay_s"], lk["t0"] - lk["link_t"])
        self.assertTrue(5000 <= lk["delay_s"] <= 5400 + 3000)
        self.assertEqual(lk["linking_sub"], "wsub20")
        st = self.wave("stream")
        self.assertTrue(st["link_reactive"])           # the pointer after t0 is recorded, does not count
        self.assertFalse(self.wave("untraced")["stream_not_covered"])
        self.assertTrue(self.wave("untraced")["stream_reactive"])

    def test_spread_wave_not_labelled(self):
        sp = [x for x in self.detail["waves"] if x["sub"] == "wsub08" and x["thread"] is None]
        self.assertTrue(sp)
        self.assertGreaterEqual(self.report["waves"]["spread over threads"], 1)

    def test_timing_statistics_present(self):
        tm = self.wave("untraced")["timing"]
        self.assertTrue(tm["delay_median_s"] > 0 and tm["gap_min_s"] >= 0 and -1 <= tm["burstiness"] <= 1)

    def test_report_is_aggregate_with_chance_and_placebo(self):
        r = self.report
        self.assertIn("expected_chance_peak_hours_model", r["waves"])
        self.assertIn("expected_chance_peak_hours_1_in_1000", r["waves"])
        for row in r["by_label_and_name_group"].values():
            self.assertIn("target", row); self.assertIn("placebo", row)
        self.assertEqual(r["_stamp"]["constants_version"], 2)

    def test_no_account_hash_in_any_output(self):
        accs = {a for a, _, _ in self.world.acc} | {int(x) for x in np.unique(np.array([r[1] for r in self.world.rows], "<u8"))}
        blob = ""
        for f in os.listdir(os.path.join(self.tmp, "out")):
            blob += open(os.path.join(self.tmp, "out", f), encoding="utf-8").read()
        for a in list(accs)[:20000]:
            self.assertNotIn(str(a), blob)
            self.assertNotIn(f"{a:016x}", blob)

    def test_cluster_table_frozen_and_deterministic(self):
        t = self.tmp
        with self.assertRaises(SystemExit):
            self.CL.main([os.path.join(t, "fs09"), os.path.join(t, "clusters"), "2026-09"])   # never rebuilt
        with self.assertRaises(SystemExit):
            self.CL.main([os.path.join(t, "fs09"), os.path.join(t, "clusters_jun"), "2026-10"])  # May only
        self.CL.main([os.path.join(t, "fs09"), os.path.join(t, "clusters2"), "2026-09"])
        a = self.W.read_cols(os.path.join(t, "clusters", "clusters.npz.zst"))
        b = self.W.read_cols(os.path.join(t, "clusters2", "clusters.npz.zst"))
        for k in a:
            self.assertTrue(np.array_equal(a[k], b[k]), k)
        meta = json.load(open(os.path.join(t, "clusters", "clusters.json")))
        self.assertTrue(10 <= meta["fine_k"] <= 40)
        # tampering with the frozen table is refused
        p = os.path.join(t, "clusters2", "clusters.npz.zst")
        open(p, "ab").write(b"x")
        with self.assertRaises(SystemExit):
            self.CL.load_frozen(self.C, os.path.join(t, "clusters2"))

    def test_outputs_refuse_other_constants(self):
        p = os.path.join(self.tmp, "work", "waves.json")
        d = json.load(open(p))
        d["_stamp"]["constants_version"] = 0
        q = os.path.join(self.tmp, "w_other.json")
        json.dump(d, open(q, "w"))
        with self.assertRaises(SystemExit):
            self.W.load_json(q, self.C)


@unittest.skipIf(np is None, "numpy/scipy/zstandard not installed")
class StreamsExport(unittest.TestCase):
    def test_hasan_archive_export_keeps_no_names_or_text(self):
        W, _, _, _, ST, _, _ = mods()
        C = W.load_constants()
        tmp = tempfile.mkdtemp()
        try:
            db = os.path.join(tmp, "archive.db")
            con = sqlite3.connect(db)
            con.executescript("""create table videos(id text, stream_start_unix integer, duration integer);
                create table turns(video_id text, start real, text text);
                create table chat(video_id text, t real, author text, text text, kind text);
                create table live_msgs(ts_ms integer, author text, text text, kind text);
                create table sessions(start_ms integer, end_ms integer);""")
            st = MAY0 + 3 * D
            con.execute("insert into videos values ('v1', ?, 7200)", (st,))
            con.execute("insert into turns values ('v1', 30.0, 'we are reading the zebra quokka secret thread title now ok')")
            con.execute("insert into chat values ('v1', 40.0, 'SecretChatterName', 'look reddit.com/comments/abc12 zebra', 'msg')")
            con.commit(); con.close()
            ST.export_hasan(C, db, os.path.join(tmp, "s", "hasan"), MAY0 - D, JUN0 + D)
            L = ST.load(C, os.path.join(tmp, "s"))["hasan"]
            self.assertEqual(L["chat"]["addr"].tolist(), [int("abc12", 36)])
            self.assertEqual(L["live"]["start"].tolist(), [st])
            self.assertEqual(len(L["transcript"]["t"]), 1)
            blob = b""
            import zstandard
            for f in os.listdir(os.path.join(tmp, "s", "hasan")):
                b = open(os.path.join(tmp, "s", "hasan", f), "rb").read()
                blob += zstandard.ZstdDecompressor().decompress(b, max_output_size=1 << 26) if f.endswith(".zst") else b
            for s in (b"SecretChatterName", b"secretchattername", b"quokka", b"zebra"):
                self.assertNotIn(s, blob)
            dg = os.path.join(tmp, "dgg"); os.makedirs(dg)
            with gzip.open(os.path.join(dg, "2026-05-04.jsonl.gz"), "wt") as fh:
                fh.write(json.dumps({"ts": (MAY0 + 3 * D + 50) * 1000, "u": "abcd", "nick": "DggNick", "text": "hello zebra"}) + "\n")
            ST.export_dgg(C, dg, os.path.join(tmp, "s", "destiny"), MAY0 - D, JUN0 + D)
            b = open(os.path.join(tmp, "s", "destiny", "chat.npz.zst"), "rb").read()
            raw = zstandard.ZstdDecompressor().decompress(b, max_output_size=1 << 26)
            self.assertNotIn(b"DggNick", raw); self.assertNotIn(b"zebra", raw)
        finally:
            # Dec 25 2026: export_hasan leaves its sqlite connection open; only the garbage collector closes it, and
            # Windows cannot delete the open archive.db, so this passed or failed with the collector's timing.
            gc.collect()
            shutil.rmtree(tmp)


@unittest.skipIf(np is None, "numpy/scipy/zstandard not installed")   # wv_attribute imports zstandard (Dec 6 2026)
class NameGroupsV2(unittest.TestCase):
    """Name groups version 2 (owner decision Dec 3 2026): a bare ambiguous token alone is not "target"."""

    def test_groups(self):
        import importlib
        sys.path.insert(0, os.path.join(ROOT, "scripts", "kwstudy", "waves"))
        A = importlib.import_module("wv_attribute")
        C = A.W.load_constants()
        NG = A.load_name_groups()
        bit = lambda name, kind: 1 << (4 * C.NAMES.index(name) + C.TOK_BITS[kind])
        g = lambda tok: A.name_group(C, tok, NG)
        self.assertEqual(g(bit("profdave", "visible")), "bare name only")          # "Dave Filoni"
        self.assertEqual(g(bit("destiny", "visible")), "bare name only")           # the game
        self.assertEqual(g(bit("hasan", "visible")), "bare name only")
        self.assertEqual(g(bit("hasan", "visible") | bit("hasan", "other")), "target")       # "Hasan Piker"
        self.assertEqual(g(bit("destiny", "invisible")), "target")                 # a glued handle
        self.assertEqual(g(bit("hasan", "visible") | bit("destiny", "visible")), "target")   # tier B
        self.assertEqual(g(bit("pakman", "visible")), "target")                    # a distinctive token
        self.assertEqual(g(bit("xqc", "visible")), "placebo")
        self.assertEqual(g(bit("ludwig", "visible")), "bare name only")
        self.assertEqual(g(bit("xqc", "visible") | bit("profdave", "visible")), "placebo")
        self.assertEqual(g(bit("hasan", "wrong")), "wrong-person")
        self.assertEqual(g(0), "no listed name")
        self.assertEqual(NG.ORDER, ("target", "placebo", "bare name only", "wrong-person", "no listed name"))

    def test_name_check_v3(self):
        """Version 3: the name check moves a bare-name thread to a person's group, and nothing else."""
        import importlib, tempfile, hashlib, json
        sys.path.insert(0, os.path.join(ROOT, "scripts", "kwstudy", "waves"))
        A = importlib.import_module("wv_attribute")
        C = A.W.load_constants()
        NG = A.load_name_groups()
        self.assertEqual(NG.VERSION, 3)
        bit = lambda name, kind: 1 << (4 * C.NAMES.index(name) + C.TOK_BITS[kind])
        g = lambda tok, about: A.name_group(C, tok, NG, about)
        self.assertEqual(g(bit("destiny", "visible"), "destiny"), "target")
        self.assertEqual(g(bit("ludwig", "visible"), "ludwig"), "placebo")
        self.assertEqual(g(bit("destiny", "visible"), "none"), "bare name only")
        self.assertEqual(g(bit("destiny", "visible"), "unsure"), "bare name only")
        self.assertEqual(g(bit("destiny", "visible"), None), "bare name only")
        self.assertEqual(g(bit("hasan", "other"), "none"), "target")                # the check never removes
        self.assertEqual(g(bit("hasan", "wrong"), "hasan"), "wrong-person")
        self.assertEqual(g(0, "hasan"), "no listed name")

        class Fake:
            VERSION = 3; NAME_CHECK_FILE = "name_check_{month}.jsonl"; NAME_CHECK_SHA256 = {}
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(A.load_name_check(Fake, d, "2026-09"), ({}, None))     # no pinned month: version 2
            body = (json.dumps({"id": "1w5g67l", "about": "ethan", "why": "x"}) + chr(10)).encode()
            open(os.path.join(d, "name_check_2026-09.jsonl"), "wb").write(body)
            Fake.NAME_CHECK_SHA256 = {"2026-09": hashlib.sha256(body).hexdigest()}
            got, meta = A.load_name_check(Fake, d, "2026-09")
            self.assertEqual(got, {int("1w5g67l", 36): "ethan"}); self.assertEqual(meta["answers"], 1)
            Fake.NAME_CHECK_SHA256 = {"2026-09": "0" * 64}
            with self.assertRaises(SystemExit):
                A.load_name_check(Fake, d, "2026-09")
            os.remove(os.path.join(d, "name_check_2026-09.jsonl"))
            with self.assertRaises(SystemExit):
                A.load_name_check(Fake, d, "2026-09")

if __name__ == "__main__":
    unittest.main()
