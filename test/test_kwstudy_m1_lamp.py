"""scripts/kwstudy/m1_sep.py after the Lamp freeze review (Dec 3 2026): one test or more per finding
("[review lamp-N]" in the code), on synthetic in-memory rows only. The second review (Dec 3-4 2026, "[review2 Bn]" /
"[review2 Sn]") has its tests at the end."""
import datetime
import os
import random
import subprocess
import tempfile
import unittest

from test.test_kwstudy_m1 import D, H, M1Base, StubActivity, StubIndex, T0, World, np


def ts(y, mo, d, h=0):
    return int(datetime.datetime(y, mo, d, h, tzinfo=datetime.timezone.utc).timestamp())


class LampBase(M1Base):
    TOP = ({"a": "politics_news", "b": "politics_news"}, "f" * 64, "test")

    def setUp(self):
        self.m.TEST_LOCK_OPEN = True                 # rows from Nov 17 on are read in these tests
        self.addCleanup(setattr, self.m, "TEST_LOCK_OPEN", False)

    def go(self, parts, **kw):
        return self.m.run_months(parts, self.cfg, self.anchors, nboot=200, log=lambda *_: None, **kw)


class Lamp1LookBack(LampBase):
    """[review lamp-1] October is read for the mention look-back only."""

    def worlds(self):
        octo, nov, out = World(), World(), set()
        nov.n = 10 ** 6
        for k in range(200):                         # sub a: 200 tier-A mentions on Oct 25, so "frequent"
            octo.post("a", "Hasan Piker news", ["hasan.A_name"], ts(2026, 10, 25) + k * 60)
        t0 = ts(2026, 11, 18)                        # window Nov 17 (UTC): look-back Oct 20 - Nov 16
        for k in range(40):
            for sub, title, tag in (("a", "Hasan Piker clip", "hasan.A_name"), ("b", "hasanabi clip", "hasan.A_handle")):
                p = nov.post(sub, title, [tag], t0 + k * 60)
                if k % 2 == 0:
                    out.add(f"{sub}{k}"); nov.reply("t3_" + p, sub, f"{sub}{k}", t0 + k * 60 + 600)
        return octo, nov, out

    def run2(self, with_october=True):
        octo, nov, out = self.worlds()
        parts = [("2026-10", octo.src, None)] if with_october else []
        parts.append(("2026-11", nov.src, StubIndex(lambda ah, sub, t: ah in out)))
        return self.go(parts, activity=StubActivity({"a": 5000, "b": 5000}), topics=self.TOP,
                       items_range=(self.m.TEST_FROM, self.m.NEVER))

    def test_look_back_month_places_threads_and_makes_no_items(self):
        m = self.m
        real = m.SEALED
        m.SEALED = (real[0], ts(2026, 10, 20))       # a seal that ends on a UTC day edge: Oct 20 is a whole clear day
        self.addCleanup(setattr, m, "SEALED", real)
        self.assertFalse(m.month_has_items("2026-10"))
        res, _ = self.run2()
        self.assertIn("look-back only: 200 trigger rows", res["months_read"]["2026-10"])
        arms = res["tables"]["post|hasan|s1"]["arms"]
        self.assertEqual(arms["vis_on"]["threads_by_month"], {"2026-11": 40})       # no October item
        sim = res["tables"]["post|hasan|s1"]["mh_similar_sub"]
        self.assertEqual(sim["threads_not_placed"], [0, 0])                         # every thread is placed
        self.assertEqual(sim["strata"], 0)           # and October's mentions count: a is frequent, b rare, no match
        self.assertEqual(res["matching"]["threads_not_placed_reasons"], {})
        res, _ = self.run2(with_october=False)       # without October the look-back is missing, as before
        self.assertEqual(res["tables"]["post|hasan|s1"]["mh_similar_sub"]["threads_not_placed"], [40, 40])
        self.assertIn("mention look-back outside the read months", res["matching"]["threads_not_placed_reasons"])

    def test_a_look_back_day_in_the_seal_is_never_known(self):
        # the guard itself: a window whose look-back holds a sealed day is not placed, whatever was read
        m = self.m
        self.addCleanup(m.SHORT_LOOKBACK.update, dict(m.SHORT_LOOKBACK))
        m.SHORT_LOOKBACK.clear()                     # as if the Nov 17 window still looked back 28 days
        res, _ = self.run2()
        self.assertEqual(res["tables"]["post|hasan|s1"]["mh_similar_sub"]["threads_not_placed"], [40, 40])
        self.assertEqual(list(res["matching"]["threads_not_placed_reasons"]), ["look-back touches the sealed window"])

    def test_with_the_real_seal_the_nov_17_window_looks_back_27_days(self):
        # the real seal ends Oct 20 04:00 UTC (midnight US Eastern), four hours into the 28th day back from the
        # window that starts Nov 17 UTC. Owner decision Dec 3 2026: that window alone looks back 27 days.
        m = self.m
        self.assertFalse(m.day_clear_of_seal(ts(2026, 10, 20) // D))
        self.assertTrue(m.day_clear_of_seal(ts(2026, 10, 21) // D))
        nov17 = m.window_start(m.TEST_FROM)
        self.assertEqual(nov17, ts(2026, 11, 17))
        self.assertEqual(m.window_lookback(nov17), (ts(2026, 10, 21) // D, nov17 // D, 28 / 27))
        for ws in (ts(2026, 12, 1), ts(2026, 12, 15), ts(2026, 12, 29), ts(2026, 9, 22), nov17 - 14 * D):
            self.assertEqual(m.window_start(ws), ws)
            self.assertEqual(m.window_lookback(ws), (ws // D - 28, ws // D, 1.0))    # every other window: 28 days
        res, _ = self.run2()
        sim = res["tables"]["post|hasan|s1"]["mh_similar_sub"]
        self.assertEqual(sim["threads_not_placed"], [0, 0])                         # placed, with the real seal
        self.assertEqual(sim["strata"], 0)           # October's mentions count: a is frequent, b rare, no match
        self.assertEqual(res["matching"]["threads_not_placed_reasons"], {})
        self.assertEqual(res["params"]["short_lookback_windows"],
                         {"2026-11-17T00:00:00+00:00": "27 days, counts scaled by 28/27"})
        res, _ = self.run2(with_october=False)       # without October the look-back is still missing
        self.assertEqual(res["tables"]["post|hasan|s1"]["mh_similar_sub"]["threads_not_placed"], [40, 40])

    def test_27_day_counts_are_scaled_to_28_days_and_the_seal_is_not_asked_for(self):
        m = self.m
        asked = []

        class Activity:
            label = "recording stub"

            def account_days(self, sub, lo, hi):
                asked.append((lo, hi))
                if lo < m.SEALED[1] and hi > m.SEALED[0]:
                    return None                      # as the real source: a range touching the seal is not covered
                return {"a": 970, "b": 1200}[sub]    # 970 * 28/27 = 1,006: the same band as 1,200

        octo, nov, out = self.worlds()
        octo.s["posts/trig"].clear()                 # no October mentions: both subs rare
        res, _ = self.go([("2026-10", octo.src, None), ("2026-11", nov.src, StubIndex(lambda ah, sub, t: ah in out))],
                         activity=Activity(), topics=self.TOP, items_range=(m.TEST_FROM, m.NEVER))
        self.assertEqual(set(asked), {(ts(2026, 10, 21), ts(2026, 11, 17))})
        sim = res["tables"]["post|hasan|s1"]["mh_similar_sub"]
        self.assertEqual((sim["strata"], sim["vis_threads"], sim["inv_threads"]), (1, 40, 40))
        self.assertEqual(m.activity_band(970), "<1k")                               # unscaled they would not match

    def test_a_december_window_still_needs_all_28_days(self):
        # window Dec 1: look-back Nov 3-30. With November read it is placed; the 28-day sum is not scaled.
        m = self.m
        nov, dec, out, asked = World(), World(), set(), []
        dec.n = 10 ** 6

        class Activity:
            label = "recording stub"

            def account_days(self, sub, lo, hi):
                asked.append((lo, hi)); return 970

        for k in range(5):
            dec.post("a", "Hasan Piker clip", ["hasan.A_name"], ts(2026, 12, 2) + k)
            dec.post("b", "hasanabi clip", ["hasan.A_handle"], ts(2026, 12, 2) + k)
        ix = StubIndex(lambda *a: False)
        res, _ = self.go([("2026-11", nov.src, ix), ("2026-12", dec.src, ix)], activity=Activity(), topics=self.TOP)
        self.assertEqual(set(asked), {(ts(2026, 11, 3), ts(2026, 12, 1))})
        sim = res["tables"]["post|hasan|s1"]["mh_similar_sub"]
        self.assertEqual((sim["strata"], sim["threads_not_placed"]), (1, [0, 0]))
        res, _ = self.go([("2026-12", dec.src, ix)], activity=Activity(), topics=self.TOP)   # no November: not placed
        self.assertEqual(res["tables"]["post|hasan|s1"]["mh_similar_sub"]["threads_not_placed"], [5, 5])

    def test_look_back_counts_follow_the_item_rule(self):
        m = self.m
        w = World()
        t = ts(2026, 10, 25)
        p = w.post("a", "Hasan Piker clip", ["hasan.A_name"], t)                   # tier A
        w.comment("a", "hasan again", ["hasan.bare"], t + 60, p)                   # bare under a tier A post: C
        q = w.post("a", "weekend thread", [], t, trig=False)
        w.comment("a", "hasan who", ["hasan.bare"], t + 60, q)                     # bare alone: D, not a mention
        w.comment("a", "Hasan Minhaj", ["hasan.bare", "hasan.x_minhaj"], t + 60, p)  # lookalike: X, not a mention
        w.post("a", "Hasan Piker late", ["hasan.A_name"], ts(2026, 10, 20, 5))     # read, but its day touches the seal
        import collections
        mentions = collections.Counter()
        n, known = m.read_lookback_mentions(w.src, "2026-10", self.cfg, mentions)
        self.assertEqual(n, 5)
        self.assertEqual(mentions[("a", "hasan", t // D)], 2)
        oct1 = ts(2026, 10, 1) // D
        self.assertEqual(sorted(d - oct1 + 1 for d in known), [1, 2, 3, 4, 5] + list(range(21, 32)))

    def test_look_back_month_keeps_the_test_lock(self):
        w = World()
        w.post("a", "Hasan Piker clip", ["hasan.A_name"], self.m.TEST_FROM + 10)
        self.m.TEST_LOCK_OPEN = False
        with self.assertRaises(self.m.TestRowError):
            self.go([("2026-10", w.src, None)])


class Lamp2NextMonthReplies(LampBase):
    """[review lamp-2] comment items in a month's last 7 days, with the next month's replies."""

    def worlds(self):
        nov, dec, nov_next, dec_next = World(), World(), World(), World()
        dec.n, nov_next.n, dec_next.n = 10 ** 6, 2 * 10 ** 6, 3 * 10 ** 6
        k = {}
        for name, w, t in (("mid_nov", nov, ts(2026, 11, 19)), ("late_nov", nov, ts(2026, 11, 28)),
                           ("mid_dec", dec, ts(2026, 12, 10)), ("late_dec", dec, ts(2026, 12, 28))):
            p = w.post("a", f"thread {name}", [], t - H, trig=False)
            k[name] = "t1_" + w.comment("a", "Hasan Piker said this", ["hasan.A_name"], t, p)
        nov.reply(k["mid_nov"], "a", "reg1", ts(2026, 11, 20))
        nov.reply(k["late_nov"], "a", "reg2", ts(2026, 11, 29))           # November part of the follow window
        nov_next.reply(k["late_nov"], "a", "out1", ts(2026, 12, 2))       # December part
        nov_next.reply(k["late_nov"], "a", "out9", ts(2026, 12, 6))       # after the 7 days: never counted
        dec.reply(k["mid_dec"], "a", "reg3", ts(2026, 12, 11))
        dup = dict(nov_next.s["comments/replies"][0])
        dec.s["comments/replies"].append(dup)                             # the same reply in a second stream
        dec_next.reply(k["late_dec"], "a", "out2", ts(2027, 1, 2))        # January reply to a December item
        return nov, dec, nov_next, dec_next

    def index(self, month):
        """Like the real index: answers only for replies dated in its own month, else None (unknown)."""
        return StubIndex(lambda ah, sub, t: ah.startswith("out") if self.m.month_of(t) == month else None)

    def run2(self, jan_replies=True, jan_index=True, comments=("2026-11", "2026-12")):
        nov, dec, nov_next, dec_next = self.worlds()
        nxt = {"2026-11": nov_next.src}
        if jan_replies:
            nxt["2026-12"] = dec_next.src
        res, _ = self.go([("2026-11", nov.src, self.index("2026-11")), ("2026-12", dec.src, self.index("2026-12"))],
                         next_replies=nxt, next_comments=comments, late_index=self.index if jan_index else None,
                         items_range=(self.m.TEST_FROM, ts(2027, 1, 1)))
        return res, res["tables"]["comment|hasan|s1"]["arms"]["vis_on_comment_only"]

    def test_one_run_over_two_months_and_january_replies(self):
        res, arm = self.run2()
        self.assertEqual(arm["threads_by_month"], {"2026-11": 2, "2026-12": 2})
        self.assertEqual(arm["replies"], 5)                    # reg1, reg2 + out1 (two months, once), reg3, out2
        self.assertEqual(arm["replies_outsider_unknown"], 0)   # each reply flagged by its own month's index
        self.assertEqual(arm["threads_with_outsider_reply_n"], 2)          # late_nov (out1) and late_dec (out2)
        self.assertEqual(res["params"]["next_replies_months"]["comments"], ["2026-11", "2026-12"])
        self.assertIn("2027-01 (replies only)", res["outsider_flag"]["source"])

    def test_items_past_the_supplied_replies_are_dropped(self):
        _, arm = self.run2(jan_replies=False)                  # no January replies: Dec 25-31 items are out
        self.assertEqual(arm["threads_by_month"], {"2026-11": 2, "2026-12": 1})
        self.assertEqual(arm["threads_with_outsider_reply_n"], 1)
        res, arm = self.run2(jan_index=False)                  # replies but no index for January: out, not unknown
        self.assertEqual(arm["threads_by_month"], {"2026-11": 2, "2026-12": 1})
        self.assertEqual(res["months_read"]["2026-12"]["items_dropped_follow_month_has_no_index"], 1)
        _, arm = self.run2(comments=())                        # folders that hold replies to posts only (NE1 form)
        self.assertEqual(arm["threads_by_month"], {"2026-11": 1, "2026-12": 1})


class Lamp8ScriptHash(LampBase):
    def test_hash_reads_crlf_as_lf(self):
        m = self.m
        with tempfile.TemporaryDirectory() as d:
            lf, crlf = os.path.join(d, "lf.py"), os.path.join(d, "crlf.py")
            open(lf, "wb").write(b"a = 1\nb = 2\n"); open(crlf, "wb").write(b"a = 1\r\nb = 2\r\n")
            self.assertEqual(m.script_sha256(lf), m.script_sha256(crlf))
            self.assertEqual(m.script_sha256(lf), m.sha256_bytes(b"a = 1\nb = 2\n"))

    def test_wrong_script_sha_stops_the_run(self):
        with self.assertRaises(SystemExit) as e:
            self.m.main(["--month", "2026-09", "--base", "nowhere", "--private-terms", "missing.json",
                         "--expect-script-sha256", "0" * 64])
        self.assertIn("script sha256", str(e.exception))

    def test_gitattributes_pin_lf(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        out = subprocess.run(["git", "-C", root, "check-attr", "eol", "--", "scripts/kwstudy/m1_sep.py",
                              "scripts/kwstudy/score_m1b.py", "docs/keyword-hunt-predictions.md"],
                             capture_output=True, text=True).stdout
        self.assertEqual(out.count("eol: lf"), 3, out)


class Lamp9Lock(LampBase):
    def test_lock_refuses_a_committed_draft(self):
        m = self.m
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "docs")); os.makedirs(os.path.join(d, "scripts", "kwstudy"))
            f = os.path.join(d, m.PREDICTIONS_FILE)
            run = lambda *c: subprocess.run(["git", "-C", d, "-c", "user.name=t", "-c", "user.email=t@t", *c],
                                            capture_output=True, check=True)
            run("init", "-q")
            open(f, "w").write("# Lamp\n\n> **Status: DRAFT** not frozen\n\ntext\n")
            run("add", "."); run("commit", "-q", "-m", "draft")
            ok, why = m.test_lock_status(d)
            self.assertFalse(ok); self.assertIn("DRAFT", why)
            open(f, "w").write("# Lamp\n\n> Frozen.\n\ntext\n" + "line\n" * 20 + "the DRAFT box was removed\n")
            run("commit", "-q", "-am", "frozen")
            self.assertTrue(m.test_lock_status(d)[0])           # the word far below line 15 does not matter


class Lamp11Nits(LampBase):
    def test_item_window_starts_at_midnight_eastern(self):
        m = self.m
        self.assertEqual(m.parse_when("2026-11-17T00:00:00-05:00"), m.TEST_FROM)
        self.assertEqual(m.parse_when("2026-11-17"), m.TEST_FROM - 5 * H)          # a bare day is still 00:00 UTC
        self.assertEqual(m.parse_when("2027-01-01"), ts(2027, 1, 1))
        with self.assertRaises(SystemExit):
            m.parse_when("2026-11-17T00:00:00")

    def test_p_counts_zero_over_zero_as_not_above_1_and_is_unrounded(self):
        # 3 subs. Sub a: 1 visible thread with an outsider, 2 invisible without. Subs b, c: no event in either arm.
        # A resample without sub a is 0/0; one with it is x/0. Share without a = (2/3)^3 = 8/27.
        w, t0 = World(), ts(2026, 9, 10)
        for sub in "abc":
            p = w.post(sub, "Hasan Piker clip", ["hasan.A_name"], t0)
            if sub == "a":
                w.reply("t3_" + p, sub, "out", t0 + 600)
            for j in range(2):
                w.post(sub, "hasanabi clip", ["hasan.A_handle"], t0 + 60 + j)
        res, _ = self.m.run(w.src, "2026-09", self.cfg, self.anchors, StubIndex(lambda ah, sub, t: ah == "out"),
                            nboot=10000, log=lambda *_: None)
        row = res["tables"]["post|hasan|s1"]["mh_matched"]
        self.assertIsNone(row["rr_mh"])
        p = row["p_one_sided_above_1"]
        self.assertAlmostEqual(p, 8 / 27, delta=0.02)          # the old rule gave 0: every draw counted as above 1
        self.assertEqual(p, round(p * 10000) / 10000)          # k / 10,000, not rounded further
        self.assertEqual(row["p_one_sided_above_1_shown"], round(p, 5))


# ---------------------------------------------------------------- second review (Dec 3-4 2026)
LAMP_PATH = ("tables", "comment|hasan|s1", "tier_a_only", "comment_only_thread", "arms", "inv_A_accidental", "levels")
VIS, INV = ("Hasan Piker said this", "hasan.A_name"), ("hasanabi said this", "hasan.A_handle")


def lamp_levels(res):
    for k in LAMP_PATH:
        res = res[k]
    return res


def null_world(subs=12, per_sub=40, out_at=2 * H, reg_at=2 * H, seed=7):
    """The second review's no-effect world (harness null_bias.py), spread over several subs: both arms get an
    outsider reply with the same chance (30%) and always a regular reply; in half the threads of BOTH arms someone
    writes the bare, findable name an hour after the counted comment. Nothing here depends on the spelling."""
    rnd = random.Random(seed)
    w = World()
    t0 = T0 + 9 * D                                  # Sep 10: window W2 (Sep 8-21), look-back Aug 11 - Sep 7
    for s in range(subs):
        sub = f"s{s}"
        for k in range(per_sub):
            t = t0 + (s * per_sub + k) * 60
            for arm, (body, tag) in (("v", VIS), ("i", INV)):
                p = w.post(sub, "weekend thread", [], t - H, trig=False)
                c = "t1_" + w.comment(sub, body, [tag], t, p)
                if rnd.random() < 0.5:
                    w.comment(sub, "what did hasan do now", ["hasan.bare"], t + H, p)
                if rnd.random() < 0.3:
                    w.reply(c, sub, f"out{arm}{s}_{k}", t + out_at, link="t3_" + p)
                w.reply(c, sub, f"reg{arm}{s}_{k}", t + reg_at, link="t3_" + p)
    return w


class Review2B3Cut(LampBase):
    """[review2 B3] the cut on the unfindable arm, and the one-sided p for outsiders over regulars."""

    def run_null(self, w, subs=12, nboot=2000):
        aug = World()
        aug.n = 10 ** 7
        ix = StubIndex(lambda ah, sub, t: ah.startswith("out"))
        top = ({f"s{s}": "politics_news" for s in range(subs)}, "f" * 64, "test")
        res, _ = self.m.run_months([("2026-08", aug.src, ix), ("2026-09", w.src, ix)], self.cfg, self.anchors,
                                   nboot=nboot, log=lambda *_: None,
                                   activity=StubActivity({f"s{s}": 5000 for s in range(subs)}), topics=top)
        return res

    def test_no_effect_world_inflates_the_outsider_ratio_but_not_outsiders_over_regulars(self):
        res = self.run_null(null_world())
        for level in ("similar_sub", "same_sub"):
            lv = lamp_levels(res)[level]
            self.assertEqual((lv["matched_vis_threads"], lv["matched_inv_threads"]), (480, 480), level)
            o, g, rel = lv["outsiders"], lv["regulars"], lv["outsider_rr_over_regular_rr"]
            self.assertGreater(o["rr_mh"], 1.5, level)          # no effect, yet the outsider ratio is near 2 ...
            self.assertLess(o["p_one_sided_above_1"], 0.05, level)   # ... and passes the old one-number test
            self.assertGreater(g["rr_mh"], 1.5, level)          # the cut removes regulars' replies just the same
            self.assertTrue(0.75 < rel["est"] < 1.3, (level, rel))
            self.assertGreater(rel["p_one_sided_above_1"], 0.05, level)     # outsiders relative to regulars: no
            self.assertEqual(rel["p_one_sided_above_1_shown"], round(rel["p_one_sided_above_1"], 5))
        inv = res["tables"]["comment|hasan|s1"]["arms"]["inv_A_accidental"]
        vis = res["tables"]["comment|hasan|s1"]["arms"]["vis_A_comment_only"]
        self.assertGreater(inv["outsider_replies_exposed_by_earlier_comment_left_out"], 30)
        self.assertGreater(inv["regular_replies_exposed_by_earlier_comment_left_out"], 150)   # the cut, counted
        self.assertEqual(inv["threads_with_regular_reply_only_after_the_cut"],
                         inv["regular_replies_exposed_by_earlier_comment_left_out"])          # one reply a thread
        self.assertEqual(inv["threads_with_outsider_reply_only_after_the_cut"],
                         inv["outsider_replies_exposed_by_earlier_comment_left_out"])
        for k in ("outsider_replies_exposed_by_earlier_comment_left_out",
                  "regular_replies_exposed_by_earlier_comment_left_out",
                  "threads_with_outsider_reply_only_after_the_cut", "threads_with_regular_reply_only_after_the_cut"):
            self.assertEqual(vis[k], 0, k)                      # the findable arm has no cut

    def test_a_real_effect_still_shows_in_outsiders_over_regulars(self):
        # the same world, but outsiders reply to the findable comment twice as often (60% against 30%)
        rnd = random.Random(3)
        w = null_world()
        for r in list(w.s["comments/replies"]):
            if r["author"].startswith("outi") and rnd.random() < 0.5:
                w.s["comments/replies"].remove(r)
        lv = lamp_levels(self.run_null(w))["similar_sub"]
        self.assertLess(lv["outsiders"]["p_one_sided_above_1"], 0.05)
        self.assertGreater(lv["outsider_rr_over_regular_rr"]["est"], 1.5)
        self.assertLess(lv["outsider_rr_over_regular_rr"]["p_one_sided_above_1"], 0.05)

    def test_p_for_outsiders_over_regulars_counts_a_resample_without_a_finite_ratio_as_not_above_1(self):
        # 3 subs, same-sub strata, 30 threads an arm in each. Outsider replies: findable arm in every sub, unfindable
        # arm in sub a only. Regular replies: every thread. A resample without sub a has an outsider ratio of x/0:
        # the outsider p counts it as above 1 (as before), the ratio of ratios is not finite and counts as NOT
        # above 1. Share of resamples without a: (2/3)^3 = 8/27.
        w, t0 = World(), T0 + 9 * D
        for si, sub in enumerate("abc"):
            for k in range(30):
                t = t0 + (si * 30 + k) * 60
                for arm, (body, tag) in (("v", VIS), ("i", INV)):
                    p = w.post(sub, "weekend thread", [], t - H, trig=False)
                    c = "t1_" + w.comment(sub, body, [tag], t, p)
                    w.reply(c, sub, f"reg{arm}{sub}{k}", t + 600, link="t3_" + p)
                    if (arm == "v" and k < 12) or (arm == "i" and sub == "a" and k < 3):
                        w.reply(c, sub, f"out{arm}{sub}{k}", t + 900, link="t3_" + p)
        res, _ = self.m.run(w.src, "2026-09", self.cfg, self.anchors,
                            StubIndex(lambda ah, sub, t: ah.startswith("out")), nboot=10000, log=lambda *_: None)
        lv = lamp_levels(res)["same_sub"]
        self.assertEqual((lv["matched_vis_threads"], lv["matched_inv_threads"]), (90, 90))
        self.assertAlmostEqual(lv["regulars"]["rr_mh"], 1.0, places=6)
        self.assertEqual(lv["outsiders"]["p_one_sided_above_1"], 0.0)          # x/0 counts as above 1 there
        rel = lv["outsider_rr_over_regular_rr"]
        self.assertAlmostEqual(rel["ci"]["nonfinite_share"], 8 / 27, delta=0.02)
        self.assertAlmostEqual(rel["p_one_sided_above_1"], 8 / 27, delta=0.02)  # the stricter convention
        self.assertEqual(rel["p_one_sided_above_1"], round(rel["p_one_sided_above_1"] * 10000) / 10000)  # unrounded


class Review2Small(LampBase):
    def test_default_resamples_and_label(self):                 # [review2 S9, S10]
        m = self.m
        self.assertEqual(m.NBOOT, 10000)
        w = World()
        w.post("a", "Hasan Piker clip", ["hasan.A_name"], T0 + 9 * D)
        res, _ = m.run(w.src, "2026-09", self.cfg, self.anchors, StubIndex(lambda *a: False), log=lambda *_: None)
        self.assertEqual(res["params"]["nboot"], 10000)         # the default, with no nboot given
        self.assertNotIn("DEVELOPMENT", res["label"])
        self.assertIn("score_m1b.py", res["label"])


if __name__ == "__main__":
    unittest.main()
