"""Tests for the brigade alarm rules in scripts/brigade_alarm/brigade_alarm.py.

v2 (registered Nov 5 2026; the default alarm again since the night of Nov 30 2026): outsider accounts above the
NB 99.9th percentile AND >= 5 outsider accounts, with comment spikes from <= 3 accounts as argument flags, and a
Kumar strength score to rank its alarms. Kumar et al. 2018's 1.6x rule also runs after detected cross-links
(kumar_crosslink). The hourly Kumar set (no floor) is kept, labelled, but is not an alarm.
Also: load_week.py closes each zip before deleting it (Windows).
Run from the repo root: python3 -m unittest test.test_brigade_alarm_rule
"""
import json, os, tempfile, unittest

# skip, not error, when the alarm's libraries are missing (brigade_alarm.py imports scipy at the top; Dec 6 2026)
try:
    import numpy as np
    import scipy  # noqa: F401
except ImportError:  # pragma: no cover
    raise unittest.SkipTest("numpy/scipy not installed")

from scripts.brigade_alarm.brigade_alarm import (SUBS, crosslink_check, kumar_alarm, kumar_before, main,
                                                 v2_argument, v2_registered)


class KumarRule(unittest.TestCase):
    def test_worked_examples_match_crosslinks(self):
        # same cases as test_crosslinks_rule: 2->6 yes, 1->3 yes, 1->2 yes, 5->8 no (not more than 8.0), 5->9 yes
        after = [6, 3, 2, 8, 9]; before = [2, 1, 1, 5, 5]
        self.assertEqual(kumar_alarm(after, before).tolist(), [True, True, True, False, True])

    def test_before_zero(self):
        self.assertEqual(kumar_alarm([1, 0], [0, 0]).tolist(), [True, False])

    def test_no_floor(self):
        # one outsider account where 0.5 were expected alarms: the v2 floor of 5 is gone
        self.assertTrue(kumar_alarm([1], [0.5])[0])
        self.assertFalse(kumar_alarm([1], [0.7])[0])

    def test_nan_before_never_alarms(self):
        self.assertFalse(kumar_alarm([100], [np.nan])[0])

    def test_ratio_option(self):
        self.assertFalse(kumar_alarm([6], [2], ratio=3.0)[0])

    def test_before_expected_is_mu(self):
        mu = np.array([0.5, 2.0, 3.0])
        self.assertEqual(kumar_before([9, 9, 9], mu, "expected").tolist(), mu.tolist())

    def test_before_prev_window(self):
        b = kumar_before([4, 2, 0, 6, 10], None, "prev", window=2)
        self.assertTrue(np.isnan(b[0]))          # nothing before the first hour: not evaluated
        self.assertEqual(b[1:].tolist(), [4.0, 3.0, 1.0, 3.0])


class V2Registered(unittest.TestCase):
    def test_floor_of_five(self):
        nb = np.array([True, True, True, False])
        oa = np.array([4, 5, 20, 30])
        self.assertEqual(v2_registered(nb, oa).tolist(), [False, True, True, False])

    def test_argument_flags(self):
        oc_nb = np.array([True, True, True, False])
        oa = np.array([1, 3, 4, 1])
        v2 = np.array([False, False, False, False])
        self.assertEqual(v2_argument(oc_nb, v2, oa).tolist(), [True, True, False, False])
        # an hour that is a v2 alarm is never an argument flag
        self.assertFalse(v2_argument([True], [True], [2])[0])


def make_compact(d, seed=0):
    """Four synthetic weeks (w1-w3 baseline, w4 test) for two subs: A (Asmongold) and D (Destiny).
    40 accounts live in each sub; the other sub's accounts drop in rarely. Test week, sub A:
      hour 100: 20 D accounts (one thread)   -> v2 alarm and Kumar alarm
      hour 50 : 4 D accounts                 -> over the NB cut but under the v2 floor; Kumar alarm
      hour 70 : 1 D account, 30 comments     -> v2 argument flag
    """
    rng = np.random.default_rng(seed)
    A, D = SUBS.index("Asmongold"), SUBS.index("Destiny")
    acc = {A: np.arange(1, 41), D: np.arange(101, 141)}
    other = {A: D, D: A}
    h0 = 480000  # an epoch hour (UTC midnight)
    for wi, w in enumerate(["w1", "w2", "w3", "w4"]):
        start = h0 + wi * 168
        ah, t, link, sub = [], [], [], []

        def add(a, hour, s, lk):
            ah.append(a); t.append(hour * 3600 + int(rng.integers(0, 3600))); sub.append(s); link.append(lk)

        for s in (A, D):
            for h in range(168):
                hr = start + h
                for _ in range(rng.poisson(6)):
                    add(int(rng.choice(acc[s])), hr, s, 1000 + s * 100 + h % 7)
                for _ in range(rng.poisson(0.05)):
                    add(int(rng.choice(acc[other[s]])), hr, s, 1000 + s * 100 + h % 7)
        if w == "w4":
            for a in acc[D][:20]:
                add(int(a), start + 100, A, 9999)
            for a in acc[D][20:24]:
                add(int(a), start + 50, A, 8888)
            for _ in range(30):
                add(int(acc[D][30]), start + 70, A, 7777)
        np.savez(os.path.join(d, f"{w}.npz"), ah=np.array(ah, np.int64), t=np.array(t, np.int64),
                 link=np.array(link, np.int64), sub=np.array(sub, np.int64))
        cov = {SUBS[s]: {"tmin": start * 3600, "tmax": (start + 168) * 3600} for s in (A, D)}
        json.dump({"week": w, "coverage": cov}, open(os.path.join(d, f"{w}_meta.json"), "w"))
    np.save(os.path.join(d, "bb_banned.npy"), np.array([], np.int64))
    return h0 + 3 * 168


class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        comp = os.path.join(cls.tmp.name, "compact"); out = os.path.join(cls.tmp.name, "out")
        os.makedirs(comp)
        cls.start = make_compact(comp)
        cls.links = os.path.join(cls.tmp.name, "crosslinks.csv")
        with open(cls.links, "w", newline="", encoding="utf-8") as fh:
            fh.write("from,to,thread,link_utc,mobilized\n")
            fh.write(f"Destiny,Asmongold,t3_7pf,{(cls.start + 100) * 3600 + 60},True\n")   # the brigade hour
            fh.write(f"somewhere,Asmongold,t3_x,{(cls.start + 100) * 3600},True\n")       # untracked source
            fh.write(f"Destiny,Asmongold,t3_y,{(cls.start + 2) * 3600},False\n")          # window runs off the start
        main([comp, out, "--test-week", "w4", "--exclude-weeks", "", "--crosslinks", cls.links])
        cls.R = json.load(open(os.path.join(out, "results_w4_baseline_total_exnone.json")))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def hours(self, rows):
        return {d["hour_utc"] - self.start for d in rows if d["sub"] == "Asmongold"}

    def test_default_rule_is_v2(self):
        self.assertEqual(self.R["alarm_rule"], "v2")
        self.assertEqual(self.R["alarms"], self.R["rules"]["v2"]["alarms"])

    def test_hourly_kumar_labelled_not_alarm(self):
        self.assertIn("NOT AN ALARM", self.R["rules"]["kumar"]["rule"])

    def test_all_rules_reported(self):
        self.assertEqual(set(self.R["rules"]), {"v1", "v2", "kumar", "kumar_crosslink"})
        self.assertIn("false_alarm_lowo_kumar_rule", self.R)
        self.assertIn("false_alarm_lowo_v2_rule", self.R)

    def test_brigade_hour_in_both(self):
        self.assertIn(100, self.hours(self.R["rules"]["v2"]["alarms"]))
        self.assertIn(100, self.hours(self.R["rules"]["kumar"]["alarms"]))

    def test_v2_floor_applied(self):
        # review finding 2.3: the registered floor of 5 accounts must hold for every v2 alarm
        for d in self.R["rules"]["v2"]["alarms"]:
            self.assertIn("oa", d["triggered"])
            self.assertGreaterEqual(d["outsider_accounts"], 5)
        h50 = [d for d in self.R["alarms_nb"] if d["sub"] == "Asmongold" and d["hour_utc"] - self.start == 50]
        self.assertTrue(h50 and "oa" in h50[0]["triggered"])        # over the NB cut ...
        self.assertNotIn(50, self.hours(self.R["rules"]["v2"]["alarms"]))  # ... but under the floor
        self.assertIn(50, self.hours(self.R["rules"]["kumar"]["alarms"]))  # Kumar has no floor

    def test_argument_flag(self):
        self.assertIn(70, self.hours(self.R["rules"]["v2"]["argument_flags"]))
        for d in self.R["rules"]["v2"]["argument_flags"]:
            self.assertLessEqual(d["outsider_accounts"], 3)
            self.assertNotIn("v2", d["rules"])

    def test_kumar_rows_meet_rule(self):
        for d in self.R["rules"]["kumar"]["alarms"]:
            self.assertGreater(d["outsider_accounts"], 1.6 * d["kumar_before"] - 0.01)

    def test_v1_alarms_unchanged_fields(self):
        for d in self.R["alarms_nb"]:
            self.assertNotIn("rules", d)
            self.assertNotIn("kumar_before", d)
            self.assertNotIn("strength_excess", d)

    def test_v2_strength_ranking(self):
        v2 = self.R["rules"]["v2"]
        ranked = v2["ranked_by_strength"]
        self.assertEqual(len(ranked), v2["n_alarms"])
        self.assertEqual([x["rank"] for x in ranked], list(range(1, len(ranked) + 1)))
        ex = [x["strength_excess"] for x in ranked]
        self.assertEqual(ex, sorted(ex, reverse=True))
        for x in ranked:
            self.assertAlmostEqual(x["strength_excess"], x["outsider_accounts"] - x["expected_accounts"], delta=0.11)
        top = ranked[0]
        self.assertEqual((top["sub"], top["outsider_accounts"]), ("Asmongold", 20))   # the brigade hour ranks first

    def test_crosslink_check_end_to_end(self):
        cl = self.R["rules"]["kumar_crosslink"]
        self.assertEqual(cl["skipped"], {"source_not_tracked": 1})
        self.assertEqual(cl["n_links"], 2)
        brig = [d for d in cl["links"] if d["thread"] == "t3_7pf"][0]
        self.assertGreaterEqual(brig["members_after"], 20)
        self.assertTrue(brig["mobilized"])
        self.assertFalse(brig["window_short"])
        early = [d for d in cl["links"] if d["thread"] == "t3_y"][0]
        self.assertTrue(early["window_short"])


class CrosslinkCheck(unittest.TestCase):
    """One sub (Asmongold), 30 covered hours; outsiders with home Destiny or Hasan_Piker."""
    D, HP = SUBS.index("Destiny"), SUBS.index("Hasan_Piker")

    def row(self, comments):
        idx, home, ah = (np.array(x) for x in zip(*comments)) if comments else (np.array([], int),) * 3
        return dict(sub=SUBS.index("Asmongold"), hours=np.arange(1000, 1030), idx=idx, home=home, ah=ah)

    def link(self, src, hour):
        return dict(src=src, dst="Asmongold", thread="t3_a", link_utc=hour * 3600 + 5)

    def test_counts_only_source_members(self):
        D, HP = self.D, self.HP
        # link at hour index 15. before (3-14): Destiny accounts 1, 2; after (15-26): Destiny 1-4, two Hasan_Piker
        c = [(5, D, 1), (6, D, 2), (6, D, 2), (15, D, 1), (16, D, 2), (17, D, 3), (18, D, 4), (16, HP, 50), (17, HP, 51)]
        d = crosslink_check([self.row(c)], [self.link("Destiny", 1015)], window=12)["links"][0]
        self.assertEqual((d["members_before"], d["members_after"]), (2, 4))   # distinct accounts, Destiny homes only
        self.assertTrue(d["mobilized"])                                        # 4 > 3.2
        d = crosslink_check([self.row(c)], [self.link("Hasan_Piker", 1015)], window=12)["links"][0]
        self.assertEqual((d["members_before"], d["members_after"]), (0, 2))
        self.assertTrue(d["before_zero"] and d["mobilized"])

    def test_not_mobilized_at_bar(self):
        D = self.D
        c = [(10, D, 1), (11, D, 2), (12, D, 3), (13, D, 4), (14, D, 5),
             (15, D, 1), (16, D, 2), (17, D, 3), (18, D, 4), (19, D, 5), (20, D, 6), (21, D, 7), (22, D, 8)]
        d = crosslink_check([self.row(c)], [self.link("Destiny", 1015)], window=12)["links"][0]
        self.assertEqual((d["members_before"], d["members_after"]), (5, 8))
        self.assertFalse(d["mobilized"])                                       # 8 is not more than 8.0

    def test_skips(self):
        out = crosslink_check([self.row([])], [self.link("Destiny", 2000), dict(src="Destiny", dst="ukraine",
                              thread="t3_b", link_utc=1010 * 3600)])
        self.assertEqual(out["skipped"], {"outside_covered_hours": 1, "target_not_in_test_week": 1})


class LoadWeekClosesZip(unittest.TestCase):
    """load_week.py deletes each staged zip after reading it. On Windows it failed (file in use) because the
    ZipFile stayed open; it must be closed first (fixed Nov 30 2026)."""
    def test_zip_closed_and_deleted(self):
        import zipfile
        from scripts.brigade_alarm.load_week import main as load_week
        with tempfile.TemporaryDirectory() as d:
            staged = os.path.join(d, "staged"); out = os.path.join(d, "out"); os.makedirs(staged); os.makedirs(out)
            lines = [json.dumps(dict(author=f"user{i}", subreddit="Destiny", id=f"c{i}", created_utc=1700000000 + i,
                                     link_id="t3_abc")) for i in range(5)]
            zp = os.path.join(staged, "r_Destiny_comments_2026-11-03.zip")
            with zipfile.ZipFile(zp, "w") as z:
                z.writestr("r_Destiny_comments.jsonl", "\n".join(lines) + "\n")
            salt = os.path.join(d, "salt")
            with open(salt, "wb") as fh:
                fh.write(b"testsalt")
            load_week(["wk", staged, out, salt])
            self.assertFalse(os.path.exists(zp))
            with np.load(os.path.join(out, "wk.npz")) as z:
                self.assertEqual(len(z["ah"]), 5)
            with open(os.path.join(out, "wk_meta.json")) as fh:
                self.assertEqual(json.load(fh)["coverage"]["Destiny"]["n"], 5)


if __name__ == "__main__":
    unittest.main()
