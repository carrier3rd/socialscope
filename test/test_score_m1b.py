"""score_m1b.py: the outcomes, the minimum sizes, the registered-run check and the low-confidence flag, on
hand-made result blocks. "[review lamp-N]" = the independent review before the freeze (Dec 3 2026); "[review2 Bn]" /
"[review2 Sn]" = the second review (Dec 3-4 2026). Real m1_sep.py output is scored in test_kwstudy_m1_lamp.py."""
import datetime, hashlib, os, re, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts", "kwstudy"))
import score_m1b as S  # noqa: E402


def res(sim_n=200, vis_n=1000, rr=1.5, lo=1.1, hi=2.0, p=0.01, same=None, vis_with=80, inv_with=10,
        p_rel=0.01, p_reg=0.4, started="2027-02-10T12:00:00+00:00"):
    """A results file as the registered run (primary window) writes it; p_rel = the one-sided p of outsiders over
    regulars, p_reg = of the regulars' own ratio [review2 B3]."""
    lv = {"similar_sub": {"matched_inv_threads": sim_n, "matched_vis_threads": vis_n,
                          "outsiders": {"rr_mh": rr, "ci_subcluster": {"lo": lo, "hi": hi}, "p_one_sided_above_1": p,
                                        "vis_threads_with": vis_with, "inv_threads_with": inv_with},
                          "regulars": {"rr_mh": 1.05, "ci_subcluster": {"lo": 0.9, "hi": 1.2},
                                       "p_one_sided_above_1": p_reg},
                          "outsider_rr_over_regular_rr": {"est": None if rr is None else round(rr / 1.05, 4),
                                                          "ci": {"lo": 1.05, "hi": 1.9},
                                                          "p_one_sided_above_1": p_rel}}}
    if same:
        lv["same_sub"] = same
    day = lambda n: {"item_window_days": n, "item_window_days_with_no_trigger_row": [], "lookback_days": 28,
                     "lookback_days_with_no_trigger_row": []}
    return {"tables": {"comment|hasan|s1": {"tier_a_only": {"comment_only_thread": {"arms": {
        "inv_A_accidental": {"levels": lv}}}}}},
        "months": list(S.MONTHS),
        "params": {"nboot": 10000, "seed": 20260930,
                   "next_replies_months": {"posts": [], "comments": ["2026-11", "2026-12"]}},
        "matching": {"primary": "mh_similar_sub", "topic_table": {"sha256": S.TOPICS_SHA256},
                     "items_range_utc": ["2026-11-17T05:00:00+00:00", "2027-01-01T00:00:00+00:00"]},
        "outsider_flag": {"coverage_biased": False},
        "run": {"started_utc": started},
        "data_coverage": {"months": {"2026-10": day(0), "2026-11": day(14), "2026-12": day(31)},
                          # [review3 B-2] first and last row time of each next-month folder, as m1_sep.py records them
                          "next_replies": {"2026-11": {"rows": 4000, "created_utc_min": "2026-12-01T00:00:07+00:00",
                                                       "created_utc_max": "2026-12-31T23:58:00+00:00"},
                                           "2026-12": {"rows": 3500, "created_utc_min": "2027-01-01T00:00:02+00:00",
                                                       "created_utc_max": "2027-01-31T23:59:59+00:00"}}},
        "frozen": {"script_sha256": S.M1_SEP_SHA256, "index_module_sha256": S.INDEX_SHA256,
                   "terms_file_sha256": S.TERMS_SHA256, "cfg_sha256": S.CFG_SHA256,
                   "utility_bots": {"file_sha256": S.BOTS_SHA256}}}


def fallback(n, **kw):
    """The same file as fallback 1 or 2 writes it (started after its no-data date unless said otherwise)."""
    kw.setdefault("started", "2027-03-20T12:00:00+00:00")
    r = res(**kw)
    if n == 1:
        r["matching"]["items_range_utc"][1] = "2026-12-25T00:00:00+00:00"
        r["params"]["next_replies_months"]["comments"] = ["2026-11"]
        r["data_coverage"]["months"]["2026-12"]["item_window_days"] = 24
        del r["data_coverage"]["next_replies"]["2026-12"]
    else:
        r["months"] = ["2026-10", "2026-11"]
        r["matching"]["items_range_utc"][1] = "2026-11-24T00:00:00+00:00"
        r["params"]["next_replies_months"]["comments"] = []
        r["data_coverage"] = {"months": {k: dict(v) for k, v in r["data_coverage"]["months"].items() if k != "2026-12"},
                              "next_replies": {}}
        r["data_coverage"]["months"]["2026-11"]["item_window_days"] = 7
    return r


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
        s = S.score(res(same=same))                  # [review2 nit] unbounded at both ends says nothing: it used to
        self.assertFalse(s["low_confidence"])        # count as "excludes 1.5" and flag low confidence
        self.assertIn("cannot be made", s["same_sub"]["note"])
        self.assertNotIn("low_confidence_why", s)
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
        s = S.score(res(sim_n=150, vis_n=300, vis_with=24, same=same, **z))
        self.assertTrue(s["low_confidence"])                                   # 1.6 < 4
        self.assertEqual(s["low_confidence_why"], ["the same-sub interval lies wholly below the stated bound"])

    def test_zero_event_and_regulars(self):                        # [review2 B3]
        z = dict(rr=None, lo=1.4, hi="unbounded", p=0.0, inv_with=0, sim_n=150, vis_n=300, vis_with=24, p_rel=1.0)
        s = S.score(res(p_reg=0.4, **z))
        self.assertEqual((s["outcome"], s["low_confidence"]), ("hit", False))  # the Fisher path, as before
        s = S.score(res(p_reg=0.01, **z))            # regulars favour the findable arm too: the Fisher test cannot
        self.assertEqual((s["outcome"], s["low_confidence"]), ("hit", True))   # tell that apart, so low confidence
        self.assertIn("regulars", s["low_confidence_why"][0])
        self.assertFalse(S.score(res(p_reg=0.05, **z))["low_confidence"])      # 0.05 is not below 0.05
        s = S.score(res(p_reg=None, **z))
        self.assertEqual(s["outcome"], "unscorable"); self.assertIn("regulars", s["why"])
        same = {"matched_inv_threads": 40, "outsiders": {"rr_mh": 1.2, "ci_subcluster": {"lo": 0.9, "hi": 1.6}}}
        self.assertEqual(len(S.score(res(p_reg=0.01, same=same, **z))["low_confidence_why"]), 2)   # both reasons

    def test_hit_needs_outsiders_and_outsiders_over_regulars(self):    # [review2 B3]
        s = S.score(res(p=0.01, p_rel=0.2))          # the outsider ratio alone passes: before review 2, a hit
        self.assertEqual(s["outcome"], "undetermined")
        self.assertEqual(s["hit_rule"], {"outsider_ratio_above_1": True, "outsiders_over_regulars_above_1": False})
        self.assertEqual(s["outsiders_over_regulars"]["p_one_sided"], 0.2)
        self.assertEqual(S.score(res(p=0.2, p_rel=0.01))["outcome"], "undetermined")     # the other alone: no
        self.assertEqual(S.score(res(p=0.0499, p_rel=0.0499))["outcome"], "hit")
        self.assertEqual(S.score(res(p=0.01, p_rel=0.05))["outcome"], "undetermined")    # 0.05 is not below 0.05
        # miss and "hit, smaller than 1.25" stay on the outsider ratio's interval
        self.assertEqual(S.score(res(rr=1.1, lo=1.02, hi=1.2, p=0.01, p_rel=0.2))["outcome"], "miss")
        self.assertEqual(S.score(res(rr=1.1, lo=1.02, hi=1.2, p=0.01, p_rel=0.01))["outcome"], "hit_small")

    def test_a_missing_p_is_unscorable_not_a_miss(self):           # [review2 nits, B3]
        s = S.score(res(rr=1.0, lo=0.8, hi=1.2, p=None))           # this used to read "not a hit" and score a miss
        self.assertEqual(s["outcome"], "unscorable"); self.assertIn("one-sided p for the outsider ratio", s["why"])
        for bad in ("0.01", True, float("nan"), -0.1, 1.5):
            self.assertEqual(S.score(res(p=bad))["outcome"], "unscorable", bad)
            self.assertEqual(S.score(res(p_rel=bad))["outcome"], "unscorable", bad)
        s = S.score(res(p_rel=None))
        self.assertEqual(s["outcome"], "unscorable"); self.assertIn("outsiders-over-regulars", s["why"])
        r = res()
        del r["tables"]["comment|hasan|s1"]["tier_a_only"]["comment_only_thread"]["arms"]["inv_A_accidental"][
            "levels"]["similar_sub"]["outsider_rr_over_regular_rr"]
        s = S.score(r)
        self.assertEqual(s["outcome"], "unscorable"); self.assertIn("outsiders-over-regulars", s["why"])
        self.assertEqual(S.score(res(hi=None))["outcome"], "unscorable")       # no upper end: cannot tell a miss
        self.assertEqual(S.score(res(p=0, p_rel=0))["outcome"], "hit")         # 0 is a p-value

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
        self.assertIn("index module", bad(("frozen", "index_module_sha256"), "0" * 64))     # [review2 B5]
        self.assertIn("index module", bad(("frozen", "index_module_sha256"), None))         # no --index at all
        self.assertIn("terms", bad(("frozen", "terms_file_sha256"), None))
        self.assertIn("utility-bot", bad(("frozen", "utility_bots"), "no list given: suffix fallback"))
        self.assertIn("topic", bad(("matching", "topic_table", "sha256"), "0" * 64))
        self.assertIn("months", bad(("months",), ["2026-11", "2026-12"]))
        self.assertIn("months", bad(("months",), ["2026-10", "2026-11"]))        # fallback 2's months, primary window
        self.assertIn("item range", bad(("matching", "items_range_utc"),
                                        ["2026-11-17T00:00:00+00:00", "2027-01-01T00:00:00+00:00"]))
        self.assertIn("item range", bad(("matching", "items_range_utc"), None))
        self.assertIn("item range", bad(("params", "next_replies_months", "comments"), ["2026-11"]))  # range says Dec 31
        s = S.score(fallback(1))                                   # the documented fallback is accepted
        self.assertEqual((s["outcome"], s["window"]), ("hit", "fallback 1: no January replies, items through Dec 24"))
        s = S.score(fallback(2, sim_n=160, vis_n=400))             # fallback 2: October and November only
        self.assertEqual((s["outcome"], s["window"]), ("hit", "fallback 2: no December dump, items Nov 17-23"))
        self.assertEqual(S.score({})["outcome"], "unscorable")

    def test_a_fallback_is_scored_only_from_its_no_data_date(self):    # [review2 B1]
        self.assertEqual((S.NOV_DUMP_BY[:10], S.DEC_DUMP_BY[:10], S.JAN_DATA_BY[:10]),
                         ("2027-01-15", "2027-02-15", "2027-03-15"))
        f1, f2 = "fallback 1: no January replies, items through Dec 24", "fallback 2: no December dump, items Nov 17-23"
        for n, name, first, early in ((1, f1, "2027-03-15T00:00:00+00:00", "2027-03-14T23:59:59+00:00"),
                                      (2, f2, "2027-02-15T00:00:00+00:00", "2027-02-14T23:59:59+00:00")):
            s = S.score(fallback(n, started=early))
            self.assertEqual((s["outcome"], s["window"]), ("unscorable", name), n)
            self.assertIn("before the no-data date", s["why"])
            self.assertNotIn("rr_mh", s)                           # stopped before reading the number
            self.assertEqual(S.score(fallback(n, started=first))["outcome"], "hit", n)     # the first second allowed
            self.assertEqual(S.score(fallback(n, started="2026-12-20T00:00:00+00:00"))["outcome"], "unscorable", n)
        # the same instant written with another offset counts by the instant, not by the text
        self.assertEqual(S.score(fallback(1, started="2027-03-14T20:00:00-05:00"))["outcome"], "hit")
        self.assertEqual(S.score(fallback(1, started="2027-03-15T01:00:00+02:00"))["outcome"], "unscorable")
        # fallback 2's date does not open fallback 1
        self.assertEqual(S.score(fallback(1, started="2027-02-20T00:00:00+00:00"))["outcome"], "unscorable")
        self.assertEqual(S.score(res(started="2026-12-20T00:00:00+00:00"))["outcome"], "hit")   # primary: any time
        for bad in (None, "", "2027-03-20T00:00:00", "soon", 20270320):                   # no start time: not scored
            for r in (res(started=bad), fallback(1, started=bad)):
                s = S.score(r)
                self.assertEqual(s["outcome"], "unscorable", bad); self.assertIn("start time", s["why"])
        r = res(); del r["run"]
        self.assertEqual(S.score(r)["outcome"], "unscorable")

    def test_empty_reply_source_or_empty_item_day_is_unscorable(self):  # [review2 S1]
        s = S.score(res())
        self.assertEqual(s["data_read"]["next_month_reply_rows"], {"2026-11": 4000, "2026-12": 3500})

        def bad(change, text):
            r = res()
            change(r["data_coverage"])
            s = S.score(r)
            self.assertEqual(s["outcome"], "unscorable", text)
            self.assertIn(text, s["why"])
            self.assertEqual(s["window"], "Nov 17 - Dec 31, with January replies")
            self.assertNotIn("rr_mh", s)
        bad(lambda c: c["next_replies"]["2026-12"].update(rows=0), "reply source for 2026-12")   # the empty January folder
        bad(lambda c: c["next_replies"].pop("2026-12"), "reply source for 2026-12")
        bad(lambda c: c["next_replies"]["2026-11"].update(rows=None), "reply source for 2026-11")
        bad(lambda c: c["next_replies"]["2026-11"].update(rows=True), "reply source for 2026-11")
        bad(lambda c: c["months"]["2026-12"].update(item_window_days_with_no_trigger_row=["2026-12-10"]),
            "no trigger row")
        bad(lambda c: c["months"]["2026-12"].pop("item_window_days_with_no_trigger_row"), "no trigger row")
        bad(lambda c: c["months"]["2026-12"].update(item_window_days=30), "days in the item window")
        bad(lambda c: c["months"].pop("2026-11"), "days in the item window")
        r = res(); del r["data_coverage"]
        self.assertEqual(S.score(r)["outcome"], "unscorable")
        r = fallback(1)                              # fallback 1 does not need a January source, only December's
        self.assertEqual(S.score(r)["outcome"], "hit")
        r["data_coverage"]["next_replies"]["2026-11"]["rows"] = 0
        self.assertEqual(S.score(r)["outcome"], "unscorable")
        r = res()                                    # an empty look-back day is shown beside the verdict, not refused
        r["data_coverage"]["months"]["2026-10"]["lookback_days_with_no_trigger_row"] = ["2026-10-25"]
        s = S.score(r)
        self.assertEqual(s["outcome"], "hit")
        self.assertEqual(s["data_read"]["lookback_days_with_no_trigger_row"]["2026-10"], ["2026-10-25"])

    def test_a_refused_run_is_told_apart_from_a_scored_unscorable(self):   # [review3 S-2, Dec 4 2026]
        refused = [res(), res(), fallback(1, started="2027-03-01T00:00:00+00:00"), res(), res(), {}]
        refused[0]["frozen"]["script_sha256"] = "0" * 64
        refused[1]["months"] = ["2026-11", "2026-12"]
        refused[3]["data_coverage"]["next_replies"]["2026-12"]["created_utc_max"] = "2027-01-02T00:00:00+00:00"
        refused[4]["data_coverage"]["months"]["2026-12"]["item_window_days_with_no_trigger_row"] = ["2026-12-10"]
        for r in refused:
            s = S.score(r)
            self.assertEqual((s["outcome"], s["refused_before_scoring"]), ("unscorable", True), s["why"])
            self.assertRegex(s["why"], r"^(not the registered run|not scored): ")
            self.assertNotIn("matched_inv_threads", s)
        s = S.score(res(sim_n=149))                                # scored, and under the minimum: a final verdict
        self.assertEqual((s["outcome"], s["refused_before_scoring"]), ("unscorable", False))
        self.assertNotRegex(s["why"], r"^(not the registered run|not scored)")
        self.assertFalse(S.score(res())["refused_before_scoring"])
        self.assertNotIn("refused_before_scoring", S.score(res(), check=False))

    def test_a_next_month_reply_source_cut_short_is_unscorable(self):  # [review3 B-2, Dec 4 2026]
        def why(month, **times):
            r = res()
            r["data_coverage"]["next_replies"][month].update(times)
            s = S.score(r)
            if s["outcome"] != "unscorable":
                return None
            self.assertEqual(s["window"], "Nov 17 - Dec 31, with January replies")
            self.assertNotIn("rr_mh", s)                           # stopped before reading the number
            return s["why"]
        # the review's case: the January dump stops on Jan 2 (it scored as the full window before this check)
        self.assertIn("reply source for 2026-12 stops at 2027-01-02", why("2026-12", created_utc_max="2027-01-02T23:59:59+00:00"))
        # the last counted second is the last second of the 7th day: a folder must reach past it
        self.assertIn("stops at", why("2026-12", created_utc_max="2027-01-07T23:59:59+00:00"))
        self.assertIsNone(why("2026-12", created_utc_max="2027-01-08T00:00:00+00:00"))
        self.assertIn("stops at", why("2026-11", created_utc_max="2026-12-06T12:00:00+00:00"))
        self.assertIsNone(why("2026-11", created_utc_max="2026-12-08T00:00:00+00:00"))
        # it must start on the next month's first day: a folder that starts late, or holds another month's rows
        self.assertIn("starts at", why("2026-12", created_utc_min="2027-01-02T00:00:00+00:00"))
        self.assertIn("starts at", why("2026-12", created_utc_min="2026-12-31T23:59:59+00:00"))
        self.assertIn("starts at", why("2026-11", created_utc_min="2027-01-01T00:00:00+00:00"))
        self.assertIsNone(why("2026-12", created_utc_min="2027-01-01T23:59:59+00:00"))
        self.assertIsNone(why("2026-12", created_utc_min="2026-12-31T19:00:00-05:00"))    # the same instant as Jan 1 00:00 UTC
        for bad in (None, "", "2027-01-01T00:00:00", 1798761600, True):                  # no readable time: not scored
            self.assertIn("first and last row", why("2026-12", created_utc_min=bad), bad)
            self.assertIn("first and last row", why("2026-11", created_utc_max=bad), bad)
        r = res(); del r["data_coverage"]["next_replies"]["2026-11"]["created_utc_max"]
        self.assertIn("first and last row", S.score(r)["why"])
        s = S.score(res())                                         # a full folder is accepted, and its times are shown
        self.assertEqual(s["outcome"], "hit")
        self.assertEqual(s["data_read"]["next_month_reply_first_and_last_row"]["2026-12"],
                         ["2027-01-01T00:00:02+00:00", "2027-01-31T23:59:59+00:00"])
        r = fallback(1)                                            # fallback 1 reads December's folder only
        self.assertEqual(S.score(r)["outcome"], "hit")
        r["data_coverage"]["next_replies"]["2026-11"]["created_utc_max"] = "2026-12-03T00:00:00+00:00"
        self.assertIn("stops at", S.score(r)["why"])
        self.assertEqual(S.next_month_start("2026-11").isoformat(), "2026-12-01T00:00:00+00:00")
        self.assertEqual(S.next_month_start("2026-12").isoformat(), "2027-01-01T00:00:00+00:00")

    def test_pinned_hashes_match_the_files(self):                  # [review lamp-8]
        self.assertEqual(S.M1_SEP_SHA256, lf_sha("scripts", "kwstudy", "m1_sep.py"))
        draft = os.path.join(ROOT, "docs", "drafts", "keyword-hunt-predictions-DRAFT.md")
        frozen = os.path.join(ROOT, "docs", "keyword-hunt-predictions.md")
        for f in (draft, frozen):
            if os.path.exists(f):
                with open(f, encoding="utf-8") as fh:
                    text = fh.read()
                for h in (S.M1_SEP_SHA256, lf_sha("scripts", "kwstudy", "score_m1b.py"), S.TERMS_SHA256,
                          S.CFG_SHA256, S.BOTS_SHA256, S.TOPICS_SHA256, S.INDEX_SHA256):
                    self.assertIn(h, text, os.path.basename(f))
                self.assertEqual(set(re.findall(r"--expect-script-sha256 (\w+)", text)), {S.M1_SEP_SHA256})
                # [review2] the no-data dates are in the text; no private machine path is; both commands use -I
                for day in (S.NOV_DUMP_BY, S.DEC_DUMP_BY, S.JAN_DATA_BY):
                    self.assertIn(day[:10], text, os.path.basename(f))
                self.assertIsNone(re.search(r"[A-Za-z]:\\Users|/home/|/Users/", text), os.path.basename(f))
                self.assertIn(r"python -I scripts\kwstudy\m1_sep.py", text)
                self.assertIn(r"python -I scripts\kwstudy\score_m1b.py", text)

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
