"""Tests for the brigade alarm rules in scripts/brigade_alarm/brigade_alarm.py.

kumar (default since Nov 30 2026, owner decision): outsider accounts > 1.6 x before, no minimum count, the
Kumar et al. 2018 rule that scripts/crosslinks.py uses. v2 (registered Nov 5 2026): outsider accounts above the
NB 99.9th percentile AND >= 5 outsider accounts, with comment spikes from <= 3 accounts as argument flags.
Run from the repo root: python3 -m unittest test.test_brigade_alarm_rule
"""
import json, os, tempfile, unittest

import numpy as np

from scripts.brigade_alarm.brigade_alarm import (SUBS, kumar_alarm, kumar_before, main, v2_argument,
                                                 v2_registered)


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
        main([comp, out, "--test-week", "w4", "--exclude-weeks", ""])
        cls.R = json.load(open(os.path.join(out, "results_w4_baseline_total_exnone.json")))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def hours(self, rows):
        return {d["hour_utc"] - self.start for d in rows if d["sub"] == "Asmongold"}

    def test_default_rule_is_kumar(self):
        self.assertEqual(self.R["alarm_rule"], "kumar")
        self.assertEqual(self.R["alarms"], self.R["rules"]["kumar"]["alarms"])

    def test_all_rules_reported(self):
        self.assertEqual(set(self.R["rules"]), {"v1", "v2", "kumar"})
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


if __name__ == "__main__":
    unittest.main()
