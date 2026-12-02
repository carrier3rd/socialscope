"""Sub clusters, version 2 (keyword study design 9.6), on synthetic data only. Dec 2 2026.

Unit tests for each piece (constants gate, the likeness operator against a dense matrix, spherical k-means,
silhouette against brute force, the adjusted Rand index against known values) and an end-to-end synthetic world with
planted structure (42 groups of 6 subs inside 6 larger communities, two hub subs everyone uses, crawler accounts,
single-sub accounts, small subs): the planted groups must come back, the run must be byte-for-byte repeatable, the
candidate table must be refused by the wave programs, and no account may reach any output.
"""
import json, os, shutil, subprocess, sys, tempfile, unittest

try:
    import numpy as np
    import scipy  # noqa: F401
    import zstandard
except ImportError:  # pragma: no cover
    np = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WAVES = os.path.join(ROOT, "scripts", "kwstudy", "waves")
D = 86400
AUG0, SEP0, OCT0 = 1785542400, 1788220800, 1790812800
GROUPS, PER_GROUP, SUPERS = 42, 6, 6            # 42 groups: 7 in each of 6 larger communities (group % 6)


def mods():
    sys.path.insert(0, WAVES)
    import wvcommon, wv_clusters, wv_clusters2, wv_clusters2_a5  # noqa: E401
    return wvcommon, wv_clusters, wv_clusters2, wv_clusters2_a5


def make_index(W, folder, lo, seed):
    """A month of first-seen index with planted structure. -> (sub names, set of account ids)."""
    rng = np.random.default_rng(seed)
    subs = [f"g{g:02d}s{i}" for g in range(GROUPS) for i in range(PER_GROUP)] + ["hub_a", "hub_b"]
    small = [f"small{g:02d}" for g in range(8)] + ["tiny0", "tiny1"]
    names = subs + small
    sh = np.array([W.sub_hash(x) for x in names], np.uint64)
    nsub = GROUPS * PER_GROUP
    A, S, T = [], [], []
    used = set()

    def new_account():
        while True:
            a = int(rng.integers(1, 2 ** 63)) * 2 + int(rng.integers(0, 2))
            if a not in used:
                used.add(a); return a

    def add(a, sub_idx, days):
        for d in days:
            for j in sub_idx:
                A.append(a); S.append(int(sh[j])); T.append(lo + int(d) * D + int(rng.integers(0, D)))
    for j in range(25200):                              # regular accounts
        a = new_account(); g = j % GROUPS
        own = g * PER_GROUP + rng.choice(PER_GROUP, int(rng.integers(2, 6)), replace=False)
        idx = list(own)
        if rng.random() < 0.3:                          # one sub of another group in the same larger community
            g2 = (g + SUPERS * int(rng.integers(1, GROUPS // SUPERS + 1))) % GROUPS
            idx.append(g2 * PER_GROUP + int(rng.integers(PER_GROUP)))
        if rng.random() < 0.05:
            idx.append(int(rng.integers(nsub)))
        if rng.random() < 0.6:
            idx.append(nsub)                            # hub_a
        if rng.random() < 0.4:
            idx.append(nsub + 1)                        # hub_b
        if g < 8 and j < GROUPS * 60:                   # small subs: 60 accounts each, from groups 0..7
            idx.append(nsub + 2 + g)
        add(a, sorted(set(int(x) for x in idx)), rng.choice(28, int(rng.integers(1, 3)), replace=False))
    for j in range(600):                                # single-sub accounts
        add(new_account(), [int(rng.integers(nsub))], [int(rng.integers(28))])
    for j in range(30):                                 # crawlers: 150 subs each
        add(new_account(), [int(x) for x in rng.choice(nsub, 150, replace=False)], [int(rng.integers(28))])
    for t in range(2):                                  # tiny subs: 10 accounts each
        for j in range(10):
            add(new_account(), [nsub + 10 + t, int(rng.integers(nsub))], [int(rng.integers(28))])
    a, s, t = np.array(A, np.uint64), np.array(S, np.uint64), np.array(T, np.int64)
    dd = t // D
    o = np.lexsort((t, dd, s, a))
    a, s, t, dd = a[o], s[o], t[o], dd[o]
    g = np.ones(len(a), bool); g[1:] = (a[1:] != a[:-1]) | (s[1:] != s[:-1]) | (dd[1:] != dd[:-1])
    idx = np.flatnonzero(g)
    a2, s2 = a[idx], s[idx]
    t0 = np.minimum.reduceat(t, idx).astype(np.uint32); t1 = np.maximum.reduceat(t, idx).astype(np.uint32)
    b = a2 >> np.uint64(58)
    for k in range(64):
        m = b == k
        W.write_fsx(os.path.join(folder, "firstseen", f"b{k:02d}.fsx.zst"), a2[m], s2[m], t0[m], t1[m])
    body = "".join(f"{int(h):016x}\t{n}\n" for h, n in zip(sh, names)).encode()
    open(os.path.join(folder, "firstseen", "subs.tsv.zst"), "wb").write(zstandard.ZstdCompressor().compress(body))
    json.dump({"salt_check": "feedfacefeedface", "complete_kinds": {"posts": True, "comments": True}},
              open(os.path.join(folder, "manifest.json"), "w"))
    return names, used


@unittest.skipIf(np is None, "numpy/scipy/zstandard not installed")
class Pieces(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.W, cls.CL, cls.CL2, cls.A5 = mods()
        cls.K = cls.CL2.load_constants2()

    def test_constants_match_design(self):
        K = self.K
        self.assertEqual((K.VERSION, K.BUILD_MONTH, K.STABILITY_MONTH, K.ACCOUNT_WEIGHT), (2, "2026-09", "2026-08", "1/(k-1)"))
        self.assertEqual((K.ENTER_MIN_ACCOUNTS, K.ATTACH_MIN_ACCOUNTS, K.ACCOUNT_MIN_SUBS, K.ACCOUNT_MAX_SUBS), (200, 30, 2, 100))
        self.assertEqual((K.DIMS, K.FINE_K, K.COARSE_K, K.KM_RESTARTS, K.KM_COARSE_RESTARTS), (100, 40, 6, 20, 1000))
        self.assertEqual((K.A1_MAX_LARGEST_SHARE, K.A2_SAMPLE, K.A2_MIN_SILHOUETTE, K.A3_MIN_ARI, K.A4_MIN_ARI), ((15, 100), 20000, 0.05, 0.5, 0.4))
        self.assertEqual((K.A5_DRAWS, K.A5_TOP, K.A5_RANDOM, K.A5_MIN_MARGIN_POINTS), (20, 5, 5, 20))
        self.assertEqual(K.KSCAN, (10, 20, 30, 40, 50, 60, 70, 80, 90, 100))
        self.assertEqual(K.BUILD_MONTH, self.W.load_constants().CLUSTER_MONTH)

    def test_constants_module_is_data_only(self):
        src = open(os.path.join(WAVES, "cluster2_constants.py"), encoding="utf-8").read()
        self.assertNotIn("def ", src)
        self.assertNotIn("import ", src)

    def test_refuses_tampered_constants_before_reading(self):
        d = tempfile.mkdtemp()
        try:
            for f in os.listdir(WAVES):
                if f.endswith(".py"):
                    shutil.copy(os.path.join(WAVES, f), d)
            p = os.path.join(d, "cluster2_constants.py")
            b = open(p, "rb").read()
            self.assertIn(b"FINE_K = 40", b)
            open(p, "wb").write(b.replace(b"FINE_K = 40", b"FINE_K = 12"))
            for prog, n in (("wv_clusters2.py", 4), ("wv_clusters2_a5.py", 3)):
                r = subprocess.run([sys.executable, "-I", os.path.join(d, prog)] + [os.path.join(d, "nope")] * n,
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertIn("REFUSED", r.stderr)
                self.assertIn("cluster2_constants.py sha256", r.stderr)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_tampered_constants_never_execute(self):
        d = tempfile.mkdtemp()
        try:
            for f in os.listdir(WAVES):
                if f.endswith(".py"):
                    shutil.copy(os.path.join(WAVES, f), d)
            marker = os.path.join(d, "RAN")
            for cf in ("cluster2_constants.py", "wave_constants.py"):
                p = os.path.join(d, cf)
                b = open(p, "rb").read()
                open(p, "wb").write(b + ("\nopen(%r, 'w').write('x')\n" % marker).encode())
                r = subprocess.run([sys.executable, "-I", os.path.join(d, "wv_clusters2.py")] + [os.path.join(d, "nope")] * 4,
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertFalse(os.path.exists(marker), cf)
                open(p, "wb").write(b)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_programs_take_no_flags(self):
        for prog in ("wv_clusters2.py", "wv_clusters2_a5.py"):
            src = open(os.path.join(WAVES, prog), encoding="utf-8").read()
            for bad in ("argparse", "os.environ", "getenv", "optparse"):
                self.assertNotIn(bad, src)

    def test_likeness_operator_matches_dense(self):
        from scipy import sparse
        rng = np.random.default_rng(5)
        n, m = 150, 900
        rows, cols = [], []
        for i in range(m):
            for j in rng.choice(n, int(rng.integers(2, 9)), replace=False):
                rows.append(i); cols.append(int(j))
        X = sparse.csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(m, n))
        Xd = X.toarray()
        Cm = Xd.T @ np.diag(1.0 / (Xd.sum(axis=1) - 1.0)) @ Xd                  # account weight 1/(k-1)
        np.fill_diagonal(Cm, 0.0)
        r = Cm.sum(axis=1); tau = r.mean()
        w = 1 / np.sqrt(r + tau)
        L = w[:, None] * Cm * w[None, :]
        mv, r2, tau2 = self.CL2.likeness_operator(X)
        self.assertTrue(np.allclose(r, r2)); self.assertAlmostEqual(tau, tau2)
        v = rng.standard_normal(n)
        self.assertTrue(np.allclose(mv(v), L @ v))
        U, has, vals, _, _ = self.CL2.embed(X, self.K, self.CL2.Progress(), "t")
        top = np.sort(np.linalg.eigvalsh(L))[::-1][:self.K.DIMS]
        self.assertTrue(np.allclose(vals, top, atol=1e-5))
        self.assertTrue(has.all())
        self.assertTrue(np.allclose((U * U).sum(axis=1), 1.0))
        # same vectors as the dense eigenvectors, up to a rotation inside the 100 dimensions: equal cosines
        evals, evecs = np.linalg.eigh(L)
        P = evecs[:, np.argsort(-evals)[:self.K.DIMS]]
        P = P * np.sqrt(np.clip(np.sort(evals)[::-1][:self.K.DIMS], 0, None))[None, :]
        Pn = P / np.linalg.norm(P, axis=1)[:, None]
        self.assertTrue(np.allclose(U @ U.T, Pn @ Pn.T, atol=1e-4))

    def test_rows_without_overlap_have_no_vector(self):
        from scipy import sparse
        rng = np.random.default_rng(6)
        n, m = 160, 800
        rows, cols = [], []
        for i in range(m):
            for j in rng.choice(n - 3, int(rng.integers(2, 7)), replace=False):   # the last 3 subs get no account
                rows.append(i); cols.append(int(j))
        X = sparse.csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(m, n))
        U, has, _, _, _ = self.CL2.embed(X, self.K, self.CL2.Progress(), "t")
        self.assertEqual(has[-3:].tolist(), [False] * 3)
        self.assertTrue(has[:-3].all())
        self.assertTrue((U[-3:] == 0).all())

    def _planted(self, seed, k=7, per=30, d=12, noise=0.15):
        rng = np.random.default_rng(seed)
        cen = rng.standard_normal((k, d)); cen /= np.linalg.norm(cen, axis=1)[:, None]
        truth = np.repeat(np.arange(k), per)
        U = cen[truth] + noise * rng.standard_normal((k * per, d))
        U /= np.linalg.norm(U, axis=1)[:, None]
        o = rng.permutation(len(U))
        return U[o], truth[o]

    def test_skmeans_recovers_planted_clusters_and_repeats(self):
        U, truth = self._planted(1)
        lab, cen, obj, kept = self.CL2.skmeans(U, 7, self.K, self.K.STREAM_KM_FINE, 20)
        self.assertEqual(self.CL2.adjusted_rand(lab, truth), 1.0)
        self.assertTrue(np.allclose(np.linalg.norm(cen, axis=1), 1.0))
        lab2, cen2, obj2, kept2 = self.CL2.skmeans(U, 7, self.K, self.K.STREAM_KM_FINE, 20)
        self.assertTrue(np.array_equal(lab, lab2)); self.assertEqual((obj, kept), (obj2, kept2))
        self.assertAlmostEqual(obj, float((1 - (U * cen[lab]).sum(axis=1)).sum()))
        # the kept restart has the lowest objective of the 20
        objs = [self.CL2.skmeans(U, 7, self.K, self.K.STREAM_KM_FINE, r + 1)[2] for r in range(3)]
        self.assertTrue(objs[0] >= objs[1] >= objs[2] >= obj)

    def test_skmeans_edge_cases(self):
        U, _ = self._planted(2, k=3, per=4)
        lab, _, obj, _ = self.CL2.skmeans(U, len(U), self.K, self.K.STREAM_KM_FINE, 2)      # one point per cluster
        self.assertEqual(sorted(lab.tolist()), list(range(len(U))))
        self.assertAlmostEqual(obj, 0.0)
        dup = np.repeat(U[:2], 5, axis=0)                                                    # 2 distinct points, k = 4
        lab, _, _, _ = self.CL2.skmeans(dup, 4, self.K, self.K.STREAM_KM_FINE, 2)
        self.assertEqual(len(set(lab.tolist())), 4)                                          # no empty cluster
        with self.assertRaises(SystemExit):
            self.CL2.skmeans(U[:3], 4, self.K, self.K.STREAM_KM_FINE, 1)

    def test_skmeans_weights(self):
        U, truth = self._planted(3, k=4, per=10)
        w = np.ones(len(U)); w[truth == 0] = 3.0
        lab, cen, obj, _ = self.CL2.skmeans(U, 4, self.K, self.K.STREAM_KM_COARSE, 20, weights=w)
        self.assertEqual(self.CL2.adjusted_rand(lab, truth), 1.0)
        self.assertAlmostEqual(obj, float((w * (1 - (U * cen[lab]).sum(axis=1))).sum()))

    def test_renumber_by_first_member(self):
        lab, new_of = self.CL2.renumber(np.array([2, 2, 0, 1, 0, 2]))
        self.assertEqual(lab.tolist(), [0, 0, 1, 2, 1, 0])
        self.assertEqual(new_of.tolist(), [1, 2, 0])

    def test_silhouette_matches_brute_force(self):
        rng = np.random.default_rng(4)
        U = rng.standard_normal((31, 6)); U /= np.linalg.norm(U, axis=1)[:, None]
        lab = np.array([0] * 10 + [1] * 12 + [2] * 8 + [7])                # the last point is alone in its cluster
        Dm = 1 - U @ U.T
        s = []
        for i in range(31):
            own = (lab == lab[i])
            if own.sum() == 1:
                s.append(0.0); continue
            a = Dm[i, own].sum() / (own.sum() - 1)
            b = min(Dm[i, lab == c].mean() for c in set(lab.tolist()) if c != lab[i])
            s.append((b - a) / max(a, b))
        self.assertAlmostEqual(self.CL2.silhouette(U, lab, chunk=7), float(np.mean(s)), places=10)
        self.assertEqual(self.CL2.silhouette(U, np.zeros(31, int)), 0.0)

    def test_adjusted_rand_known_values(self):
        ari = self.CL2.adjusted_rand
        self.assertAlmostEqual(ari([0, 0, 1, 2], [0, 0, 1, 1]), 4 / 7)
        self.assertAlmostEqual(ari([0, 0, 1, 1], [0, 1, 0, 1]), -0.5)
        self.assertEqual(ari([0, 0, 1, 1, 2], [5, 5, 9, 9, 1]), 1.0)
        self.assertEqual(ari([0, 0, 0], [0, 0, 0]), 1.0)
        rng = np.random.default_rng(8)
        self.assertLess(abs(ari(rng.integers(0, 10, 20000), rng.integers(0, 10, 20000))), 0.01)

    def test_ratings_reader(self):
        d = tempfile.mkdtemp()
        try:
            items = {"01": {}, "02": {}, "03": {}}
            p = os.path.join(d, "r.txt")
            open(p, "w").write("notes first\n1 yes\n02: NO\n 3) yes \n")
            self.assertEqual(self.A5.read_ratings(p, items), {"01": True, "02": False, "03": True})
            for bad in ("1 yes\n2 no\n", "1 yes\n1 no\n2 no\n3 no\n", "1 yes\n2 no\n3 no\n9 yes\n"):
                open(p, "w").write(bad)
                with self.assertRaises(SystemExit):
                    self.A5.read_ratings(p, items)
        finally:
            shutil.rmtree(d, ignore_errors=True)


@unittest.skipIf(np is None, "numpy/scipy/zstandard not installed")
class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.W, cls.CL, cls.CL2, cls.A5 = mods()
        cls.C, cls.K = cls.W.load_constants(), cls.CL2.load_constants2()
        t = cls.tmp = tempfile.mkdtemp()
        cls.names, acc9 = make_index(cls.W, os.path.join(t, "fs09"), SEP0, 20261202)
        _, acc8 = make_index(cls.W, os.path.join(t, "fs08"), AUG0, 20261203)
        cls.accounts = acc9 | acc8
        cls.CL.main([os.path.join(t, "fs09"), os.path.join(t, "v1"), "2026-09"])
        for o in ("out", "out_again"):
            cls.CL2.main([os.path.join(t, "fs09"), os.path.join(t, "fs08"), os.path.join(t, "v1"), os.path.join(t, o)])
        cls.out = os.path.join(t, "out")
        cls.tab = cls.W.read_cols(os.path.join(cls.out, "clusters.npz.zst"))
        cls.acc = json.load(open(os.path.join(cls.out, "acceptance.json")))
        cls.meta = json.load(open(os.path.join(cls.out, "clusters.json")))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _truth(self):
        name = self.tab["name"].tolist()
        grp = np.array([int(x[1:3]) if x.startswith("g") else -1 for x in name])
        return name, grp

    def test_planted_groups_come_back(self):
        name, grp = self._truth()
        m = grp >= 0
        self.assertEqual(int(m.sum()), GROUPS * PER_GROUP)
        self.assertTrue((self.tab["role"][m] == "clustered").all())
        self.assertGreaterEqual(self.CL2.adjusted_rand(self.tab["fine"][m], grp[m]), 0.9)
        self.assertGreaterEqual(self.CL2.adjusted_rand(self.tab["coarse"][m], grp[m] % SUPERS), 0.8)
        self.assertEqual(sorted(set(self.tab["fine"][self.tab["role"] == "clustered"].tolist())), list(range(1, 41)))
        self.assertEqual(sorted(set(self.tab["coarse"][self.tab["role"] == "clustered"].tolist())), list(range(1, 7)))

    def test_cluster_numbers_follow_name_order(self):
        cl = self.tab["role"] == "clustered"
        fine = self.tab["fine"][cl]
        firsts = [int(np.flatnonzero(fine == c)[0]) for c in range(1, 41)]
        self.assertEqual(firsts, sorted(firsts))
        self.assertEqual(self.tab["name"][cl].tolist(), sorted(self.tab["name"][cl].tolist()))

    def test_small_and_tiny_subs(self):
        name = self.tab["name"].tolist()
        for g in range(8):
            i = name.index(f"small{g:02d}")
            self.assertEqual(self.tab["role"][i], "attached")
            home = [j for j, x in enumerate(name) if x.startswith(f"g{g:02d}s")]
            self.assertIn(int(self.tab["fine"][i]), set(self.tab["fine"][home].tolist()))
        self.assertNotIn("tiny0", name)
        self.assertEqual(self.meta["subs_under_30"], 2)

    def test_table_has_version_1_columns_and_is_refused_by_wave_programs(self):
        v1 = self.W.read_cols(os.path.join(self.tmp, "v1", "clusters.npz.zst"))
        self.assertEqual(sorted(self.tab), sorted(v1))
        self.assertEqual(self.tab["sub_hash"].tolist(), v1["sub_hash"].tolist())
        with self.assertRaises(SystemExit):
            self.W.read_cols(os.path.join(self.out, "clusters.npz.zst"), self.C)
        with self.assertRaises(SystemExit):
            self.CL.load_frozen(self.C, self.out)
        self.assertIn("candidate", self.meta["status"])

    def test_wave_programs_read_only_the_adopted_table(self):
        h = self.W.file_sha256(os.path.join(self.out, "clusters.npz.zst"))
        tab, meta = self.CL.load_frozen(self.C, self.out, adopted_v2=h)
        self.assertEqual(tab["fine"].tolist(), self.tab["fine"].tolist())
        with self.assertRaises(SystemExit):
            self.CL.load_frozen(self.C, self.out, adopted_v2="0" * 64)
        v1, _ = self.CL.load_frozen(self.C, os.path.join(self.tmp, "v1"))
        self.assertEqual(v1["sub_hash"].tolist(), self.tab["sub_hash"].tolist())

    def test_acceptance_record(self):
        a = self.acc
        self.assertTrue(a["A1_balance"]["pass"])
        self.assertLessEqual(a["A1_balance"]["share"], 0.15)
        self.assertEqual(a["A1_balance"]["subs_with_vector"], GROUPS * PER_GROUP + 2)
        self.assertGreaterEqual(a["A3_split_half"]["ari"], 0.8)
        self.assertGreaterEqual(a["A4_month"]["ari"], 0.8)
        self.assertTrue(a["A3_split_half"]["pass"] and a["A4_month"]["pass"])
        self.assertEqual(sum(a["A3_split_half"]["accounts_per_half"]), self.meta["accounts_used"])
        self.assertEqual(self.meta["accounts_left_out"][3], 30)                # the crawlers
        self.assertGreaterEqual(self.meta["accounts_left_out"][1], 600)        # single-sub accounts
        self.assertEqual(a["A2_separation"]["sample"], GROUPS * PER_GROUP + 2)
        self.assertGreater(a["A2_separation"]["silhouette_v2"], 0.3)
        self.assertEqual(a["A2_separation"]["pass"], a["A2_separation"]["silhouette_v2"] >= 0.05 and
                         a["A2_separation"]["silhouette_v2"] > a["A2_separation"]["silhouette_v1_same_vectors"])
        scan = a["reported_only_silhouette_by_cluster_count"]
        self.assertEqual(sorted(scan, key=int), [str(k) for k in self.K.KSCAN])
        self.assertEqual(max(scan, key=scan.get), "40")                        # the count nearest the 42 planted groups
        self.assertEqual(len(a["eigenvalues"]), 100)
        self.assertEqual(a["A1_to_A4_all_pass"], all(a[k]["pass"] for k in ("A1_balance", "A2_separation", "A3_split_half", "A4_month")))

    def test_two_runs_are_identical(self):
        again = os.path.join(self.tmp, "out_again")
        for f in ("FROZEN.sha256", "a5_sheet.txt", "a5_key_DO_NOT_OPEN.json", "vectors.npy"):
            self.assertEqual(open(os.path.join(self.out, f), "rb").read(), open(os.path.join(again, f), "rb").read(), f)
        a, b = self.acc, json.load(open(os.path.join(again, "acceptance.json")))
        a = {k: v for k, v in a.items() if k != "seconds"}; b = {k: v for k, v in b.items() if k != "seconds"}
        self.assertEqual(a, b)

    def test_never_overwrites(self):
        with self.assertRaises(SystemExit):
            self.CL2.main([os.path.join(self.tmp, "fs09"), os.path.join(self.tmp, "fs08"), os.path.join(self.tmp, "v1"), self.out])

    def test_no_account_in_any_output(self):
        ids = set(self.accounts)
        for col in ("sub_hash", "accounts", "account_days"):
            self.assertFalse(ids & set(int(x) for x in self.tab[col].tolist()))
        blob = b""
        for f in os.listdir(self.out):
            if not f.endswith((".zst", ".npy")):
                blob += open(os.path.join(self.out, f), "rb").read()
        some = list(ids)[:3000]
        for a in some:
            self.assertNotIn(str(a).encode(), blob)
            self.assertNotIn(f"{a:016x}".encode(), blob)

    def test_face_sheet_and_scoring(self):
        sheet = open(os.path.join(self.out, "a5_sheet.txt"), encoding="utf-8").read()
        key = json.load(open(os.path.join(self.out, "a5_key_DO_NOT_OPEN.json")))["items"]
        lines = [x for x in sheet.splitlines() if x[:2].isdigit()]
        self.assertEqual(len(lines), len(key))
        self.assertNotIn("v1", sheet); self.assertNotIn("v2", sheet)
        for v in ("v1", "v2"):
            self.assertEqual(sum(x["draws"] for x in key.values() if x["version"] == v), 20)
        for ln in lines:
            shown = ln.split(": ", 1)[1].split(", ")
            self.assertLessEqual(len(shown), 10)
            self.assertEqual(shown, sorted(shown))
        d = tempfile.mkdtemp()
        try:
            o2 = os.path.join(d, "o"); shutil.copytree(self.out, o2)
            yes2 = os.path.join(d, "a.txt"); mixed = os.path.join(d, "b.txt")
            open(yes2, "w").write("".join(f"{k} {'yes' if x['version'] == 'v2' else 'no'}\n" for k, x in key.items()))
            open(mixed, "w").write("".join(f"{k} yes\n" for k in key))
            self.A5.main([o2, yes2, mixed])
            fin = json.load(open(os.path.join(o2, "acceptance_final.json")))
            r1, r2 = fin["A5_face_check"]["raters"]
            self.assertEqual((r1["yes_share_v2"], r1["yes_share_v1"], r1["margin_points"], r1["pass"]), (1.0, 0.0, 100.0, True))
            self.assertEqual((r2["yes_share_v2"], r2["yes_share_v1"], r2["margin_points"], r2["pass"]), (1.0, 1.0, 0.0, False))
            self.assertFalse(fin["A5_face_check"]["pass"]); self.assertFalse(fin["all_pass"])
            self.assertIn("version 1 stays", fin["verdict"])
            with self.assertRaises(SystemExit):
                self.A5.main([o2, yes2, mixed])                                 # scored once
            o3 = os.path.join(d, "o3"); shutil.copytree(self.out, o3)
            with self.assertRaises(SystemExit):
                self.A5.main([o3, yes2, yes2])                                   # one rater twice: refused
            yes2b = os.path.join(d, "a2.txt")
            open(yes2b, "w").write(open(yes2).read())
            with self.assertRaises(SystemExit):
                self.A5.main([o3, yes2, yes2b])                                  # identical copy: refused
            open(yes2b, "w").write("rater two\n" + open(yes2).read())
            self.A5.main([o3, yes2, yes2b])
            fin = json.load(open(os.path.join(o3, "acceptance_final.json")))
            self.assertTrue(fin["A5_face_check"]["pass"])
            self.assertEqual(fin["all_pass"], fin["A1_to_A4_all_pass"])
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
