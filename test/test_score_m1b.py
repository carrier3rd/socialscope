"""score_m1b.py: the four outcomes and the low-confidence flag, on hand-made result blocks."""
import os, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts", "kwstudy"))
import score_m1b as S  # noqa: E402


def res(sim_n=100, rr=1.5, lo=1.1, hi=2.0, p=0.01, same=None):
    lv = {"similar_sub": {"matched_inv_threads": sim_n, "matched_vis_threads": 1000,
                          "outsiders": {"rr_mh": rr, "ci_subcluster": {"lo": lo, "hi": hi}, "p_one_sided_above_1": p}}}
    if same:
        lv["same_sub"] = same
    return {"tables": {"comment|hasan|s1": {"tier_a_only": {"comment_only_thread": {"arms": {
        "inv_A_accidental": {"levels": lv}}}}}}}


class Score(unittest.TestCase):
    def test_hit(self):
        self.assertEqual(S.score(res())["outcome"], "hit")

    def test_miss_needs_upper_below_r0(self):
        self.assertEqual(S.score(res(rr=0.9, lo=0.7, hi=1.2, p=0.8))["outcome"], "miss")
        self.assertEqual(S.score(res(rr=1.0, lo=0.8, hi=1.3, p=0.5))["outcome"], "undetermined")

    def test_unscorable(self):
        self.assertEqual(S.score(res(sim_n=29))["outcome"], "unscorable")
        self.assertEqual(S.score({"tables": {}})["outcome"], "unscorable")

    def test_low_confidence(self):
        same = {"matched_inv_threads": 40, "outsiders": {"rr_mh": 3.0, "ci_subcluster": {"lo": 2.0, "hi": 4.0}}}
        self.assertTrue(S.score(res(same=same))["low_confidence"])
        same["outsiders"]["ci_subcluster"] = {"lo": 1.2, "hi": 4.0}
        self.assertFalse(S.score(res(same=same))["low_confidence"])
        few = {"matched_inv_threads": 10, "outsiders": {"rr_mh": 3.0, "ci_subcluster": {"lo": 2.0, "hi": 4.0}}}
        self.assertFalse(S.score(res(same=few))["low_confidence"])


if __name__ == "__main__":
    unittest.main()
