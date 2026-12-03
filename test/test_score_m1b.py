"""score_m1b.py: the outcomes, the minimum sizes, the registered-run check and the low-confidence flag, on
hand-made result blocks. "[review lamp-N]" = the independent review before the freeze (Dec 3 2026)."""
import datetime, hashlib, os, re, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts", "kwstudy"))
import score_m1b as S  # noqa: E402


def res(sim_n=200, vis_n=1000, rr=1.5, lo=1.1, hi=2.0, p=0.01, same=None, vis_with=80, inv_with=10):
    lv = {"similar_sub": {"matched_inv_threads": sim_n, "matched_vis_threads": vis_n,
                          "outsiders": {"rr_mh": rr, "ci_subcluster": {"lo": lo, "hi": hi}, "p_one_sided_above_1": p,
                                        "vis_threads_with": vis_with, "inv_threads_with": inv_with}}}
    if same:
        lv["same_sub"] = same
    return {"tables": {"comment|hasan|s1": {"tier_a_only": {"comment_only_thread": {"arms": {
        "inv_A_accidental": {"levels": lv}}}}}},
        "months": list(S.MONTHS),
        "params": {"nboot": 10000, "seed": 20260930,
                   "next_replies_months": {"posts": [], "comments": ["2026-11", "2026-12"]}},
        "matching": {"primary": "mh_similar_sub", "topic_table": {"sha256": S.TOPICS_SHA256},
                     "items_range_utc": ["2026-11-17T05:00:00+00:00", "2027-01-01T00:00:00+00:00"]},
        "outsider_flag": {"coverage_biased": False},
        "frozen": {"script_sha256": S.M1_SEP_SHA256, "terms_file_sha256": S.TERMS_SHA256, "cfg_sha256": S.CFG_SHA256,
                   "utility_bots": {"file_sha256": S.BOTS_SHA256}}}


def lf_sha(*path):
    with open(os.path.join(ROOT, *path), "rb") as fh:
        return hashlib.sha256(fh.read().replace(b"\r\n", b"\n")).hexdigest()


class Score(unittest.TestCase):
    def test_hit(self):
        s = S.score(res())
        self.assertEqual((s["outcome"], s["outcome_text"]), ("hit", "hit"))
        self.assertEqual(s["window"], "Nov 17 - Dec 31, with January replies")

    def test_miss_needs_upper_below_r0(self):
        self.assertEqual(S.score(res(rr=0.9, lo=0.7, hi=1.2, p=0.8))["outcome"], "miss")
        self.assertEqual(S.score(res(rr=1.0, lo=0.8, hi=1.3, p=0.5))["outcome"], "undetermined")

    def test_unscorable(self):
        self.assertEqual(S.score({"tables": {}}, check=False)["outcome"], "unscorable")
        self.assertEqual(S.score({"tables": {}})["outcome"], "unscorable")

    def test_minimum_is_150_invisible_and_300_visible(self):       # [review lamp-3]
        self.assertEqual((S.MIN_INV, S.MIN_VIS), (150, 300))
        self.assertEqual(S.score(res(sim_n=149))["outcome"], "unscorable")
        self.assertEqual(S.score(res(sim_n=150, vis_n=299))["outcome"], "unscorable")
        self.assertIn("150 matched invisible and 300 matched visible", S.score(res(vis_n=299))["why"])
        self.assertEqual(S.score(res(sim_n=150, vis_n=300))["outcome"], "hit")

    def test_unbounded_ends_are_infinity(self):                    # [review lamp-4]
        s = S.score(res(rr=1.1, lo=0.8, hi="unbounded", p=0.3))    # the old code raised TypeError here
        self.assertEqual(s["outcome"], "undetermined")
        self.assertEqual(s["ci95"], [0.8, "unbounded"])
        same = {"matched_inv_threads": 40, "outsiders": {"rr_mh": 3.0, "ci_subcluster": {"lo": 1.2, "hi": "unbounded"}}}
        self.assertFalse(S.score(res(same=same))["low_confidence"])            # 1.5 is inside [1.2, inf)
        same["outsiders"]["ci_subcluster"]["lo"] = 2.0
        self.assertTrue(S.score(res(same=same))["low_confidence"])
        same["outsiders"]["ci_subcluster"] = {"lo": "unbounded", "hi": "unbounded"}
        self.assertTrue(S.score(res(same=same))["low_confidence"])             # [inf, inf] excludes 1.5
        same["outsiders"]["rr_mh"] = None                                      # no finite same-sub ratio: no check
        s = S.score(res(same=same))
        self.assertFalse(s["low_confidence"]); self.assertIn("cannot be made", s["same_sub"])

    def test_zero_event_invisible_arm(self):                       # [review lamp-5]
        z = dict(rr=None, lo=1.4, hi="unbounded", p=0.0, inv_with=0)
        s = S.score(res(sim_n=150, vis_n=300, vis_with=24, **z))   # 24/300 against 0/150: p about (2/3)^24
        self.assertEqual(s["outcome"], "hit")
        self.assertIsNone(s["rr_mh"])
        ze = s["zero_event"]
        self.assertEqual(ze["inv_rate_upper_bound_3_over_n"], 0.02)
        self.assertEqual(ze["ratio_at_least"], 4.0)                # 0.08 / 0.02
        self.assertLess(ze["fisher_p_one_sided"], 1e-4)
        self.assertNotIn("inf", repr(s).lower().replace("unbounded", ""))      # never an infinite ratio
        s = S.score(res(sim_n=150, vis_n=300, vis_with=3, **z))    # 3/300 against 0/150: the bootstrap p of 0 is
        self.assertEqual(s["outcome"], "undetermined")             # not enough; Fisher p is about 0.30
        self.assertAlmostEqual(s["zero_event"]["fisher_p_one_sided"], 0.295, places=2)
        self.assertEqual(S.score(res(vis_with=0, **z))["outcome"], "undetermined")   # no event anywhere: p = 1
        self.assertEqual(S.fisher_zero(0, 300, 150), 1.0)
        self.assertEqual(S.score(res(rr=None, inv_with=4))["outcome"], "unscorable")  # no ratio, but events: broken
        same = {"matched_inv_threads": 40, "outsiders": {"rr_mh": 1.2, "ci_subcluster": {"lo": 0.9, "hi": 1.6}}}
        self.assertTrue(S.score(res(sim_n=150, vis_n=300, vis_with=24, same=same, **z))["low_confidence"])  # 1.6 < 4

    def test_hit_and_miss_together_is_hit_small(self):             # [review lamp-6]
        s = S.score(res(rr=1.1, lo=1.02, hi=1.2, p=0.01))
        self.assertEqual((s["outcome"], s["outcome_text"]), ("hit_small", "hit, smaller than 1.25"))
        self.assertEqual(S.score(res(rr=1.1, lo=1.02, hi=1.25, p=0.01))["outcome"], "hit")   # 1.25 is not below 1.25
        self.assertEqual(S.score(res(rr=1.1, lo=0.99, hi=1.2, p=0.05))["outcome"], "miss")   # p = 0.05 is not a hit

    def test_only_the_registered_run_is_scored(self):              # [review lamp-7]
        def bad(path, value):
            r = res()
            d = r
            for k in path[:-1]:
                d = d[k]
            d[path[-1]] = value
            s = S.score(r)
            self.assertEqual(s["outcome"], "unscorable", path)
            self.assertIn("not the registered run", s["why"])
            self.assertNotIn("rr_mh", s)                           # stopped before reading the number
            return s["why"]
        self.assertIn("nboot", bad(("params", "nboot"), 2000))
        self.assertIn("seed", bad(("params", "seed"), 1))
        self.assertIn("primary", bad(("matching", "primary"), "NONE: similar-sub not available: no topic table"))
        self.assertIn("coverage-biased", bad(("outsider_flag", "coverage_biased"), True))
        self.assertIn("coverage-biased", bad(("outsider_flag", "coverage_biased"), None))
        self.assertIn("m1_sep.py", bad(("frozen", "script_sha256"), "0" * 64))
        self.assertIn("terms", bad(("frozen", "terms_file_sha256"), None))
        self.assertIn("utility-bot", bad(("frozen", "utility_bots"), "no list given: suffix fallback"))
        self.assertIn("topic", bad(("matching", "topic_table", "sha256"), "0" * 64))
        self.assertIn("months", bad(("months",), ["2026-11", "2026-12"]))
        self.assertIn("months", bad(("months",), ["2026-10", "2026-11"]))        # fallback 2's months, primary window
        self.assertIn("item range", bad(("matching", "items_range_utc"),
                                        ["2026-11-17T00:00:00+00:00", "2027-01-01T00:00:00+00:00"]))
        self.assertIn("item range", bad(("matching", "items_range_utc"), None))
        self.assertIn("item range", bad(("params", "next_replies_months", "comments"), ["2026-11"]))  # range says Dec 31
        r = res()                                                  # the documented fallback is accepted
        r["matching"]["items_range_utc"][1] = "2026-12-25T00:00:00+00:00"
        r["params"]["next_replies_months"]["comments"] = ["2026-11"]
        s = S.score(r)
        self.assertEqual((s["outcome"], s["window"]), ("hit", "fallback 1: no January replies, items through Dec 24"))
        r = res(sim_n=160, vis_n=400)                              # fallback 2: October and November only
        r["months"] = ["2026-10", "2026-11"]
        r["matching"]["items_range_utc"][1] = "2026-11-24T00:00:00+00:00"
        r["params"]["next_replies_months"]["comments"] = []
        s = S.score(r)
        self.assertEqual((s["outcome"], s["window"]), ("hit", "fallback 2: no December dump, items Nov 17-23"))
        self.assertEqual(S.score({})["outcome"], "unscorable")

    def test_pinned_hashes_match_the_files(self):                  # [review lamp-8]
        self.assertEqual(S.M1_SEP_SHA256, lf_sha("scripts", "kwstudy", "m1_sep.py"))
        draft = os.path.join(ROOT, "docs", "drafts", "keyword-hunt-predictions-DRAFT.md")
        frozen = os.path.join(ROOT, "docs", "keyword-hunt-predictions.md")
        for f in (draft, frozen):
            if os.path.exists(f):
                with open(f, encoding="utf-8") as fh:
                    text = fh.read()
                for h in (S.M1_SEP_SHA256, lf_sha("scripts", "kwstudy", "score_m1b.py"), S.TERMS_SHA256,
                          S.CFG_SHA256, S.BOTS_SHA256, S.TOPICS_SHA256):
                    self.assertIn(h, text, os.path.basename(f))
                self.assertEqual(set(re.findall(r"--expect-script-sha256 (\w+)", text)), {S.M1_SEP_SHA256})

    def test_item_window_constant_is_the_lock_time(self):          # [review lamp-11]
        self.assertEqual(datetime.datetime.fromisoformat(S.ITEMS_FROM).timestamp(), 1794891600)

    def test_low_confidence(self):
        same = {"matched_inv_threads": 40, "outsiders": {"rr_mh": 3.0, "ci_subcluster": {"lo": 2.0, "hi": 4.0}}}
        self.assertTrue(S.score(res(same=same))["low_confidence"])
        same["outsiders"]["ci_subcluster"] = {"lo": 1.2, "hi": 4.0}
        self.assertFalse(S.score(res(same=same))["low_confidence"])
        few = {"matched_inv_threads": 10, "outsiders": {"rr_mh": 3.0, "ci_subcluster": {"lo": 2.0, "hi": 4.0}}}
        self.assertFalse(S.score(res(same=few))["low_confidence"])


if __name__ == "__main__":
    unittest.main()
