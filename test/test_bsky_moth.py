"""Moth (bluesky/moth/moth_run.py): pure steps on synthetic data only."""
import os, re, sys, unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "bluesky", "moth"))
import moth_run as M  # noqa: E402
import moth_constants as C  # noqa: E402

H, D = 3600, 86400
B, E = r"(^|[^a-z0-9])", r"([^a-z0-9]|$)"


class Steps(unittest.TestCase):
    def test_constants_pin_and_not_frozen(self):
        self.assertEqual(len(M.check_constants()), 64)
        self.assertTrue(C.FROZEN)                      # v4, Dec 3 2026

    def test_heldout_refused_until_frozen(self):
        orig = C.FROZEN
        try:
            C.FROZEN = False
            with self.assertRaises(SystemExit):
                M.main(["--data", ".", "--out", os.path.join(ROOT, "nonexistent_moth_out"), "--window", "heldout"])
        finally:
            C.FROZEN = orig
        self.assertFalse(os.path.exists(os.path.join(ROOT, "nonexistent_moth_out")))

    def test_arm_patterns(self):
        vis = lambda s: bool(re.search(B + "(" + C.SEARCHABLE + ")" + E, s))
        inv = lambda s: bool(re.search(B + "(" + C.UNSEARCHABLE + ")" + E, s))
        self.assertTrue(vis("hasan piker said") and vis("@hasanabi") and vis("hasanpiker"))
        self.assertFalse(vis("hassan piker said") or vis("hasan pikers"))
        self.assertTrue(inv("hassan piker") and inv("hasssan piker") and inv("hasan pikker") and inv("hassanabi"))
        self.assertFalse(inv("hasan piker") or inv("maggie hassan") or inv("piker"))

    def test_outcomes(self):
        t = 100 * D
        units = {"u": ("P", t)}
        reps = [("P", "u", t + 10),                 # the poster: ignored
                ("r", "u", t + H),                  # replied to P 10 days before: regular
                ("f", "u", t + H),                  # follows P, no recent reply: neither
                ("late", "u", t + 49 * H),          # outside 48 h
                ("o", "x", t + H)]                  # another post
        hist = {("r", "P"): [t - 10 * D]}
        self.assertEqual(M.outcomes(units, reps, hist, {("f", "P"): t - D}), {"u": (False, True)})
        reps.append(("s", "u", t + 2 * H))         # stranger
        hist[("old", "P")] = [t - 30 * D]
        reps.append(("old", "u", t + 3 * H))       # last reply to P 30 days ago: outsider
        self.assertEqual(M.outcomes(units, reps, hist, {}), {"u": (True, True)})
        # v3 (review finding 1): groups are fixed at the post's time
        units = {"u": ("P", t)}
        twice = [("A", "u", t + H), ("A", "u", t + 2 * H)]
        self.assertEqual(M.outcomes(units, twice, {("A", "P"): [t + H, t + 2 * H]}, {}), {"u": (True, False)})
        self.assertEqual(M.outcomes(units, [("B", "u", t + 2 * H)], {("B", "P"): [t + H, t + 2 * H]}, {}),
                         {"u": (True, False)})
        self.assertEqual(M.outcomes(units, [("F", "u", t + 2 * H)], {}, {("F", "P"): t + H}), {"u": (True, False)})

    def test_mh_and_boot(self):
        rows = []
        for k in range(200):
            p = f"p{k}"
            st = (k % 2, 0, 0)
            rows.append((p, st, "vis", int(k % 2 == 0), 1))
            rows.append((p, st, "inv", int(k % 4 == 0), 1))
        rr, used = M.mh_rr([(r[1], r[2], r[3]) for r in rows])
        self.assertEqual(used, 2)
        self.assertAlmostEqual(rr, 2.0)
        d = M.mh_boot(rows, 400, 1)
        self.assertEqual(len(d["out"]), 400)
        self.assertTrue(np.all(d["reg"][np.isfinite(d["reg"])] == 1.0))
        c = M.ci(d["out"])
        self.assertTrue(c["lo"] <= 2.0 <= c["hi"])

    def test_stratum(self):
        t = M.epoch("2026-08-03") + 13 * H              # a Monday, 13:00 UTC
        self.assertEqual(M.stratum(t, 0), (0, 0, 2))
        self.assertEqual(M.stratum(t, 150), (3, 0, 2))
        self.assertEqual(M.stratum(t, 150, 0), (3, 0, 2, 0))
        self.assertEqual(M.stratum(t, 150, 60), (3, 0, 2, 3))


if __name__ == "__main__":
    unittest.main()
