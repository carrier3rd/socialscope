"""Kumar check scorer (scripts/small_tests/kumar_check_score.py) on made-up run outputs. Dec 6 2026."""
import json, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "small_tests"))
import kumar_check_score as S  # noqa: E402


def write(R, F, flag, acc, v4c_cut, v4c_flag, st02_cut=1e-3):
    d = R / F
    (d / "v4c").mkdir(parents=True)
    (d / "v3.json").write_text(json.dumps({"accounts": acc, "v3_real_only": {"accounts_flagged": flag,
                                                                              "group_sizes_top10": [flag] if flag else []}}))
    grid = [{"cut": c, "real": {"flagged": v4c_flag.get(c, 0), "groups": [v4c_flag[c]] if v4c_flag.get(c) else []}}
            for c in (1e-2, 1e-3, 1e-4, 1e-5)]
    (d / "v4c" / "sweep.json").write_text(json.dumps({"chosen_cut": v4c_cut, "grid": grid}))
    (d / "v4c" / "meta.json").write_text(json.dumps({"accounts": acc}))
    (d / "st01.json").write_text(json.dumps({"accounts_eligible": acc // 10, "real": {"SEC": 0}}))
    (d / "min2.json").write_text(json.dumps({"accounts_eligible": acc // 10, "real_min2": 0}))
    (d / "st02.json").write_text(json.dumps({"chosen_cut": st02_cut, "grid": [{"cut": 1e-3, "real": {"flagged": 0,
                                                                                                      "groups": []}}]}))


class T(unittest.TestCase):
    def test_fisher_matches_review_numbers(self):
        self.assertAlmostEqual(S.fisher_greater(7, 2500, 0, 2500), 0.00778, places=5)
        self.assertAlmostEqual(S.fisher_greater(2, 200, 0, 200), 0.2494, places=4)
        self.assertEqual(S.fisher_greater(0, 10, 0, 10), 1.0)

    def test_miss_needs_both(self):
        big_sig = S.line({"flagged": 60, "accounts": 2500}, {"flagged": 30, "accounts": 2500}, False)
        self.assertEqual(big_sig["result"], "MISS")
        small_sig = S.line({"flagged": 7, "accounts": 2500}, {"flagged": 0, "accounts": 2500}, False)
        self.assertEqual(small_sig["result"], "HIT")          # p < 0.01 but only 0.28 pp
        big_noise = S.line({"flagged": 2, "accounts": 200}, {"flagged": 0, "accounts": 200}, False)
        self.assertEqual(big_noise["result"], "HIT")          # 1 pp but p = 0.25

    def test_margin_boundary_exact(self):
        # 11/1000 - 1/1000 is exactly 1 pp; float subtraction gives 0.00999... (second review, Dec 6 2026)
        r = S.line({"flagged": 11, "accounts": 1000}, {"flagged": 1, "accounts": 1000}, False)
        self.assertLess(r["fisher_p"], 0.01)
        self.assertEqual(r["result"], "MISS")

    def test_groups_counted_once(self):
        r = S.line({"flagged": 8, "accounts": 500, "sizes": [4, 4], "listed_max": 10},
                   {"flagged": 0, "accounts": 500, "sizes": [], "listed_max": 10}, True)
        self.assertEqual(r["units_m"], [2, 494])
        self.assertEqual(r["result"], "HIT")
        self.assertEqual(S.groups(30, [6, 5, 5, 4, 4], 5), 5 + 2)   # 6 left over, smallest listed 4 -> 2 more

    def test_end_to_end_shared_cut(self):
        with tempfile.TemporaryDirectory() as t:
            R = Path(t)
            write(R, "H_mob", 0, 3000, 1e-4, {1e-3: 40})   # mob picked a stricter cut
            write(R, "H_ctl", 0, 3000, 1e-3, {1e-3: 4})
            write(R, "C_mob", 0, 2500, 1e-3, {})
            write(R, "C_ctl", 0, 2500, None, {})
            S.main(R)
            sc = json.loads((R / "score.json").read_text())
            self.assertEqual(sc["K3"]["shared_cut"], 1e-4)       # scored at the stricter cut for both
            self.assertEqual(sc["K3"]["result"], "HIT")
            self.assertEqual(sc["K4"]["result"], "not scorable")
            self.assertEqual(sc["K9"]["result"], "MISS")
            self.assertEqual(sc["K1"]["result"], "HIT")
            self.assertEqual(sc["beside_ST02_v2"]["H"]["result"], "HIT")


if __name__ == "__main__":
    unittest.main()
