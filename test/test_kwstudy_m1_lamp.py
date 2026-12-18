"""scripts/kwstudy/m1_sep.py after the Lamp freeze review (Dec 3 2026): one test or more per finding
("[review lamp-N]" in the code), on synthetic in-memory rows only. The second review (Dec 3-4 2026, "[review2 Bn]" /
"[review2 Sn]") has its tests at the end."""
import contextlib
import datetime
import hashlib
import io
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from test.test_kwstudy_m1 import D, H, M1Base, ROOT, StubActivity, StubIndex, T0, World, np

sys.path.insert(0, os.path.join(ROOT, "scripts", "kwstudy"))
import score_m1b as S  # noqa: E402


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
            frozen = "# Lamp\n\n> Frozen.\n\ntext\n" + "line\n" * 20 + "the DRAFT box was removed\n"
            # [review3 S-3, Dec 4 2026] a committed placeholder: no DRAFT box, but it does not name this script by
            # its sha256. The lock opened for it before; it must not.
            open(f, "w").write(frozen)
            run("commit", "-q", "-am", "placeholder")
            ok, why = m.test_lock_status(d)
            self.assertFalse(ok); self.assertIn("does not contain this script's sha256", why)
            open(f, "w").write(frozen + "| m1_sep.py | `" + "0" * 64 + "` |\n")     # another script's hash
            run("commit", "-q", "-am", "wrong hash")
            self.assertFalse(m.test_lock_status(d)[0])
            open(f, "w").write(frozen + "| m1_sep.py | `" + m.script_sha256() + "` |\n")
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
    writes the bare, findable name an hour after the counted comment. Nothing here depends on the spelling.
    per_sub=250 is the size at which the review measured 1.96 under the one-sided cut.
    [review2 B3, Dec 4 2026] w.facts counts, per arm ("v" findable, "i" unfindable), the threads where someone later
    writes the name ("later"), those with an outsider reply at all ("out") and those whose outsider reply comes
    before any later findable comment ("out_kept"): what one rule applied to both arms must count."""
    rnd = random.Random(seed)
    w = World()
    w.facts = {k: {"v": 0, "i": 0} for k in ("later", "out", "out_kept")}
    t0 = T0 + 9 * D                                  # Sep 10: window W2 (Sep 8-21), look-back Aug 11 - Sep 7
    for s in range(subs):
        sub = f"s{s}"
        for k in range(per_sub):
            t = t0 + (s * per_sub + k) * 60
            for arm, (body, tag) in (("v", VIS), ("i", INV)):
                p = w.post(sub, "weekend thread", [], t - H, trig=False)
                c = "t1_" + w.comment(sub, body, [tag], t, p)
                later = rnd.random() < 0.5
                if later:
                    w.comment(sub, "what did hasan do now", ["hasan.bare"], t + H, p)
                out = rnd.random() < 0.3
                if out:
                    w.reply(c, sub, f"out{arm}{s}_{k}", t + out_at, link="t3_" + p)
                w.reply(c, sub, f"reg{arm}{s}_{k}", t + reg_at, link="t3_" + p)
                w.facts["later"][arm] += later
                w.facts["out"][arm] += out
                w.facts["out_kept"][arm] += out and not (later and out_at > H)
    return w


class NullRun:
    def run_null(self, w, subs=12, nboot=2000):
        aug = World()
        aug.n = 10 ** 7
        ix = StubIndex(lambda ah, sub, t: ah.startswith("out"))
        top = ({f"s{s}": "politics_news" for s in range(subs)}, "f" * 64, "test")
        res, _ = self.m.run_months([("2026-08", aug.src, ix), ("2026-09", w.src, ix)], self.cfg, self.anchors,
                                   nboot=nboot, log=lambda *_: None,
                                   activity=StubActivity({f"s{s}": 5000 for s in range(subs)}), topics=top)
        return res


CUT_KEYS = ("outsider_replies_exposed_by_earlier_comment_left_out", "regular_replies_exposed_by_earlier_comment_left_out",
            "threads_with_outsider_reply_only_after_the_cut", "threads_with_regular_reply_only_after_the_cut")
ARM_OF = {"v": "vis_A_comment_only", "i": "inv_A_accidental"}


class Review2B3Cut(NullRun, LampBase):
    """[review2 B3] the cut, and the one-sided p for outsiders over regulars.
    [Dec 4 2026] The cut is now the same in both arms (owner decision). The first two tests below used to pin the
    one-sided cut: test_no_effect_world_inflates_the_outsider_ratio_but_not_outsiders_over_regulars asserted an
    outsider ratio above 1.5 with no effect and zero cut replies in the findable arm; it is replaced by the first
    test here. test_a_real_effect_still_shows_in_outsiders_over_regulars keeps its claim on a larger world (the
    40-a-sub world is too small to show a doubling at p < 0.05 once the findable arm is cut as well)."""

    def test_no_effect_world_gives_a_ratio_near_1_with_the_same_cut_in_both_arms(self):
        w = null_world(per_sub=250)                  # the review's size: 1.96 under the one-sided cut
        res = self.run_null(w)
        arms = res["tables"]["comment|hasan|s1"]["arms"]
        for a, name in ARM_OF.items():
            arm = arms[name]
            self.assertEqual(arm["reply_cut"], "on (cut_rule)", name)
            self.assertEqual(arm["threads"], 3000, name)
            # exactly the world's own count: an outsider reply counts when it came before any later findable
            # comment, in the findable arm as in the unfindable one
            self.assertEqual(arm["threads_with_outsider_reply_n"], w.facts["out_kept"][a], name)
            self.assertEqual(arm["outsider_replies_exposed_by_earlier_comment_left_out"],
                             w.facts["out"][a] - w.facts["out_kept"][a], name)
            self.assertEqual(arm["threads_where_the_cut_falls_within_7_days"], w.facts["later"][a], name)
            self.assertEqual(arm["regular_replies_exposed_by_earlier_comment_left_out"], w.facts["later"][a], name)
            self.assertEqual(arm["median_hours_from_item_to_the_cut"], 1.0, name)
            self.assertEqual(arm["threads_with_outsider_reply_only_after_the_cut"],       # one reply a thread
                             arm["outsider_replies_exposed_by_earlier_comment_left_out"], name)
            self.assertGreater(arm["outsider_replies_exposed_by_earlier_comment_left_out"], 300, name)
        blk = res["tables"]["comment|hasan|s1"]["tier_a_only"]
        self.assertEqual(blk["comment_only_thread"]["cut"], "both arms")
        self.assertTrue(blk["post_named_thread"]["cut"].startswith("unfindable arm only"))
        self.assertEqual(res["cut_rule"], self.m.CUT_RULE)
        for level in ("similar_sub", "same_sub"):
            lv = lamp_levels(res)[level]
            self.assertEqual((lv["matched_vis_threads"], lv["matched_inv_threads"]), (3000, 3000), level)
            o, g, rel = lv["outsiders"], lv["regulars"], lv["outsider_rr_over_regular_rr"]
            self.assertTrue(0.85 < o["rr_mh"] < 1.15, (level, o))           # no effect: near 1 (it was 1.96)
            self.assertTrue(o["ci_subcluster"]["lo"] < 1 < o["ci_subcluster"]["hi"], (level, o))
            self.assertGreater(o["p_one_sided_above_1"], 0.05, level)       # and no longer passes the one-number test
            self.assertTrue(0.9 < g["rr_mh"] < 1.1, (level, g))             # regulars: near 1 as well (it was 2.0)
            self.assertTrue(0.85 < rel["est"] < 1.15, (level, rel))
            self.assertGreater(rel["p_one_sided_above_1"], 0.05, level)
            self.assertEqual(rel["p_one_sided_above_1_shown"], round(rel["p_one_sided_above_1"], 5))

    def test_a_real_effect_still_shows_in_both_ratios(self):
        # the same world, but outsiders reply to the findable comment twice as often (60% against 30%)
        rnd = random.Random(3)
        w = null_world(per_sub=250)
        for r in list(w.s["comments/replies"]):
            if r["author"].startswith("outi") and rnd.random() < 0.5:
                w.s["comments/replies"].remove(r)
        lv = lamp_levels(self.run_null(w))["similar_sub"]
        self.assertTrue(1.6 < lv["outsiders"]["rr_mh"] < 2.4, lv["outsiders"])      # the effect, at its true size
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


# The registered command, end to end, on synthetic rows (after the second review's harness e2e.py).
INDEX_MODULE = '''"""Stand-in for the private first-seen index module (test only)."""
import datetime


class I:
    label = "test index"
    coverage_biased = False

    def __init__(self, month):
        self.month = month

    def author_hash(self, a):
        return a

    def new_to_sub(self, ah, sub, t):          # like the real index: an answer only for its own month
        mo = datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m")
        return ah.startswith("out") if mo == self.month else None


def open_index(month, lookback_days, sealed):
    return I(month)


class A:
    label = "test activity (account-days)"

    def account_days(self, sub, lo, hi):
        return 5000


def open_sub_activity(months, sealed):
    return A()
'''
FOLDERS = ("2026-10", "2026-11", "2026-12", "2026-11_decreplies", "2026-12_janreplies")
NEXT_OF = {"2026-11": "2026-11_decreplies", "2026-12": "2026-12_janreplies"}


def lamp_worlds(subs=10, seed=11):
    """Rows for the registered window: in each of 10 subs, one findable and one unfindable tier-A comment a day from
    Nov 17 to Dec 31 2026, each in its own thread whose post does not name the target. A regular replies with
    chance 0.7; an outsider with chance 0.36 (findable) or 0.15 (unfindable). Replies come 15 minutes later, but 3
    days later for items of a month's last two days, so those replies exist only in the next-month folders.
    -> (worlds by folder name, facts for the assertions)."""
    rnd = random.Random(seed)
    W = {}
    for i, name in enumerate(FOLDERS):
        W[name] = World()
        W[name].n = i * 10 ** 6
    for day in range(21, 32):                        # October: look-back rows only (Oct 21-31)
        for k in range(3):
            W["2026-10"].post("s0", "Hasan Piker news", ["hasan.A_name"], ts(2026, 10, day, 12) + k)
    for day in range(1, 17):                         # Nov 1-16: before the item window, look-back for December
        W["2026-11"].post("s0", "Hasan Piker news", ["hasan.A_name"], ts(2026, 11, day, 12))
    facts = {"threads": {"v": 0, "i": 0}, "with_outsider": {"v": 0, "i": 0}, "late_with_outsider": {"v": 0, "i": 0},
             "next_rows": {"2026-11": 0, "2026-12": 0}, "through_dec24": {"v": 0, "i": 0}}
    day0 = ts(2026, 11, 17)
    for j in range(45):                              # Nov 17 - Dec 31
        day = day0 + j * D
        mon = datetime.datetime.fromtimestamp(day, datetime.timezone.utc).strftime("%Y-%m")
        w = W[mon]
        late = datetime.datetime.fromtimestamp(day + 2 * D, datetime.timezone.utc).strftime("%Y-%m") != mon
        for si in range(subs):
            sub = f"s{si}"
            for arm, (body, tag), p_out in (("v", VIS, 0.36), ("i", INV, 0.15)):
                t = day + 12 * H + si * 600 + (0 if arm == "v" else 300)
                p = w.post(sub, "weekend thread", [], t - H, trig=False)
                c = "t1_" + w.comment(sub, body, [tag], t, p)
                when = t + (3 * D if late else 900)
                dest = W[NEXT_OF[mon]] if late else w
                facts["threads"][arm] += 1
                facts["through_dec24"][arm] += day < ts(2026, 12, 25)
                if rnd.random() < 0.7:
                    dest.reply(c, sub, f"reg{arm}{si}_{j}", when, link="t3_" + p)
                    facts["next_rows"][mon] += late
                if rnd.random() < p_out:
                    dest.reply(c, sub, f"out{arm}{si}_{j}", when + 60, link="t3_" + p)
                    facts["next_rows"][mon] += late
                    facts["with_outsider"][arm] += 1
                    facts["late_with_outsider"][arm] += late
    # [review3 B-2, Dec 4 2026] a real next-month folder holds every direct reply of that month to the month's
    # trigger items, from its first day to its last. Two such rows each (to items the run does not keep), so that
    # the folders run from the 1st to the 20th as full ones do; the scorer now refuses a folder that does not start
    # on the 1st or stops before the end of the 7th.
    for mon, (y, mo) in (("2026-11", (2026, 12)), ("2026-12", (2027, 1))):
        for day in (1, 20):
            W[NEXT_OF[mon]].reply("t1_olditem", "s0", "regold", ts(y, mo, day, 6))
    facts["next_rows_to_kept_items"] = dict(facts["next_rows"])
    for mon in facts["next_rows"]:
        facts["next_rows"][mon] += 2
    return W, facts


class LampE2E(LampBase):
    """Runs m1_sep.main() with the arguments of the registered command (or of a fallback) on lamp_worlds()."""

    def lamp_main(self, mode="primary", change=None):
        m = self.m
        tmp = tempfile.mkdtemp(prefix="lamp_e2e_")
        self.addCleanup(__import__("shutil").rmtree, tmp, True)
        root = os.path.join(tmp, "dumps")
        W, facts = lamp_worlds()
        if change:
            change(W)
        by_path = {}
        for name, w in W.items():
            os.makedirs(os.path.join(root, name))
            by_path[os.path.abspath(os.path.join(root, name))] = w
        for name in NEXT_OF.values():
            open(os.path.join(root, name, "SHA256SUMS"), "w").close()

        def put(name, text):
            p = os.path.join(tmp, name)
            with open(p, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
            return p
        paths = {"index": put("fs_index.py", INDEX_MODULE),
                 "terms": put("terms.json", json.dumps({"dodge": {}, "anchor_extra": {}})),
                 "bots": put("bots.json", json.dumps({"accounts": ["somebot"]})),
                 "topics": put("topics.json", json.dumps({"status": "test",
                                                          "groups": {f"s{i}": "politics_news" for i in range(10)}})),
                 "out": os.path.join(tmp, "out")}
        args = ["--months", "2026-10,2026-11,2026-12", "--items-from", "2026-11-17T00:00:00-05:00",
                "--items-to", "2027-01-01", "--out", paths["out"], "--base-root", root,
                "--private-terms", paths["terms"], "--index", paths["index"], "--utility-bots", paths["bots"],
                "--topic-groups", paths["topics"],
                "--next-replies", "2026-11+comments=" + os.path.join(root, "2026-11_decreplies"),
                "--next-replies", "2026-12+comments=" + os.path.join(root, "2026-12_janreplies")]
        if mode == "fallback1":                      # no January data: items through Dec 24
            args[args.index("--items-to") + 1] = "2026-12-25"
            del args[-2:]
        if mode == "fallback2":                      # no December dump: items Nov 17-23
            args[1] = "2026-10,2026-11"
            args[args.index("--items-to") + 1] = "2026-11-24"
            del args[-4:]
        with mock.patch.object(m, "file_source", lambda base: (m.check_base(base), by_path[os.path.abspath(base)].src)[1]), \
                mock.patch.object(m, "test_lock_status", lambda repo=None: (True, "test")), \
                contextlib.redirect_stdout(io.StringIO()):
            m.main(args)
        with open(os.path.join(paths["out"], "m1_results.json"), encoding="utf-8") as fh:
            return json.load(fh), facts, paths


class Review2RunRecord(LampE2E):
    """[review2 B1, B5, S1, nits] what the run records about itself and its inputs, and what it refuses."""

    def test_run_record_index_hash_and_coverage(self):
        m = self.m
        before = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
        res, facts, paths = self.lamp_main()
        run = res["run"]
        started = datetime.datetime.fromisoformat(run["started_utc"])
        self.assertEqual(started.utcoffset(), datetime.timedelta(0))           # [review2 B1] UTC, with its offset
        self.assertTrue(before <= started <= datetime.datetime.now(datetime.timezone.utc))
        self.assertRegex(run["python"], r"^3\.\d+\.\d+")
        self.assertEqual(run["numpy"], np.__version__)
        self.assertRegex(run["git_commit"] or "0" * 40, r"^[0-9a-f]{40}$")
        with open(paths["index"], "rb") as fh:                                 # [review2 B5]
            want = hashlib.sha256(fh.read().replace(b"\r\n", b"\n")).hexdigest()
        self.assertEqual(res["frozen"]["index_module_sha256"], want)
        self.assertEqual(res["frozen"]["script_sha256"], m.script_sha256())
        self.assertEqual(res["params"]["nboot"], 10000)                        # [review2 S10] no --nboot given
        cov = res["data_coverage"]                                             # [review2 S1]
        self.assertEqual({k: (v["item_window_days"], v["lookback_days"]) for k, v in cov["months"].items()},
                         {"2026-10": (0, 11), "2026-11": (14, 30), "2026-12": (31, 28)})
        for v in cov["months"].values():
            self.assertEqual((v["item_window_days_with_no_trigger_row"], v["lookback_days_with_no_trigger_row"]),
                             ([], []))
        self.assertEqual(cov["lookback_days_outside_the_months_read"], 0)
        for mon, nxt in (("2026-11", "2026-12"), ("2026-12", "2027-01")):
            n = cov["next_replies"][mon]
            self.assertGreater(facts["next_rows"][mon], 20)
            self.assertEqual(n["rows"], facts["next_rows"][mon])
            self.assertEqual(n["rows_replying_to_a_kept_item_within_7_days"], facts["next_rows_to_kept_items"][mon])
            self.assertTrue(n["created_utc_min"].startswith(nxt + "-01T") and n["created_utc_max"].startswith(nxt + "-20T"), n)
            self.assertEqual(n["holds_replies_to"], "posts and comments")

    def test_next_month_replies_reach_the_scored_block(self):
        res, facts, _ = self.lamp_main()
        lv = lamp_levels(res)["similar_sub"]
        self.assertEqual((lv["matched_vis_threads"], lv["matched_inv_threads"]), (450, 450))
        self.assertGreater(facts["late_with_outsider"]["i"], 0)                # outcomes that exist only next month
        self.assertGreater(facts["late_with_outsider"]["v"], 0)
        self.assertEqual(lv["outsiders"]["vis_threads_with"], facts["with_outsider"]["v"])
        self.assertEqual(lv["outsiders"]["inv_threads_with"], facts["with_outsider"]["i"])
        arm = res["tables"]["comment|hasan|s1"]["arms"]["inv_A_accidental"]
        self.assertEqual(arm["replies_outsider_unknown"], 0)   # each reply flagged by the index of its own month
        self.assertIn("2027-01 (replies only)", res["outsider_flag"]["source"])
        res, facts, _ = self.lamp_main("fallback1")            # no January folder: Dec 25-31 items are not used
        lv = lamp_levels(res)["similar_sub"]
        self.assertEqual((lv["matched_vis_threads"], lv["matched_inv_threads"]),
                         (facts["through_dec24"]["v"], facts["through_dec24"]["i"]))
        self.assertEqual(facts["through_dec24"]["i"], 380)
        self.assertEqual(sorted(res["data_coverage"]["next_replies"]), ["2026-11"])
        self.assertEqual(res["data_coverage"]["months"]["2026-12"]["item_window_days"], 24)

    def test_empty_january_reply_folder_stops_the_run(self):
        # the second review's e2e_emptyjan.py: this used to run to the end and score as the registered window
        with self.assertRaises(SystemExit) as e:
            self.lamp_main(change=lambda W: W["2026-12_janreplies"].s["comments/replies"].clear())
        self.assertIn("2026-12", str(e.exception))
        self.assertIn("holds no reply row", str(e.exception))

    def test_a_day_without_rows_is_recorded(self):
        def drop_dec_10(W):
            for stream in ("posts/trig", "comments/trig"):
                W["2026-12"].s[stream] = [r for r in W["2026-12"].s[stream]
                                          if not ts(2026, 12, 10) <= r["created_utc"] < ts(2026, 12, 11)]
        res, _, _ = self.lamp_main(change=drop_dec_10)
        dec = res["data_coverage"]["months"]["2026-12"]
        self.assertEqual(dec["item_window_days_with_no_trigger_row"], ["2026-12-10"])
        self.assertEqual(dec["lookback_days_with_no_trigger_row"], ["2026-12-10"])
        self.assertEqual(res["data_coverage"]["months"]["2026-11"]["item_window_days_with_no_trigger_row"], [])

    def test_first_item_day_counts_only_rows_inside_the_window(self):
        # Nov 17 UTC: rows before 05:00 UTC (midnight Eastern) are not in the item window and do not fill the day
        def only_early_rows_on_nov_17(W):
            w = W["2026-11"]
            for stream in ("posts/trig", "comments/trig"):
                w.s[stream] = [r for r in w.s[stream] if not ts(2026, 11, 17) <= r["created_utc"] < ts(2026, 11, 18)]
            w.post("s0", "Hasan Piker news", ["hasan.A_name"], ts(2026, 11, 17, 4))
        res, _, _ = self.lamp_main(change=only_early_rows_on_nov_17)
        nov = res["data_coverage"]["months"]["2026-11"]
        self.assertEqual(nov["item_window_days_with_no_trigger_row"], ["2026-11-17"])
        self.assertEqual(nov["lookback_days_with_no_trigger_row"], [])          # the whole day does hold a row

    def test_item_window_days_helper(self):
        m = self.m
        self.assertEqual(m.item_window_days(m.TEST_FROM, ts(2027, 1, 1))[0], ts(2026, 11, 17) // D)
        self.assertEqual(len(m.item_window_days(m.TEST_FROM, ts(2027, 1, 1))), 45)
        self.assertEqual(m.item_window_days(ts(2026, 10, 1), ts(2026, 11, 1)), [])     # October: every time touches the seal
        self.assertEqual(m.item_window_days(5, 5), [])


class Review2MonthEnd(LampBase):
    """An item near a month's end: its next-month replies count, and the cut still applies. [review2 B3, Dec 4 2026]
    In the findable arm exactly as in the unfindable one."""

    def index(self, month):
        return StubIndex(lambda ah, sub, t: ah.startswith("out") if self.m.month_of(t) == month else None)

    def run2(self, next_folders=True, item=INV, arm="inv_A_accidental"):
        nov, dec, nov_next, dec_next = World(), World(), World(), World()
        dec.n, nov_next.n, dec_next.n = 10 ** 6, 2 * 10 ** 6, 3 * 10 ** 6
        k = {}
        for name, w, t in (("a", nov, ts(2026, 11, 28)), ("b", nov, ts(2026, 11, 28, 1)), ("c", dec, ts(2026, 12, 28))):
            p = w.post("s", f"thread {name}", [], t - H, trig=False)
            k[name] = ("t1_" + w.comment("s", item[0], [item[1]], t, p), p)
        nov.reply(k["a"][0], "s", "reg1", ts(2026, 11, 29))                # thread a: a regular in November,
        nov_next.reply(k["a"][0], "s", "out1", ts(2026, 12, 2))            # an outsider in December
        dec.comment("s", "what did hasan do now", ["hasan.bare"], ts(2026, 12, 1), k["b"][1])   # thread b: the findable
        nov_next.reply(k["b"][0], "s", "out2", ts(2026, 12, 2))            # name on Dec 1, an outsider after it
        dec_next.reply(k["c"][0], "s", "out3", ts(2027, 1, 2))             # thread c: an outsider in January
        nxt = {"2026-11": nov_next.src, "2026-12": dec_next.src} if next_folders else {}
        res, _ = self.go([("2026-11", nov.src, self.index("2026-11")), ("2026-12", dec.src, self.index("2026-12"))],
                         next_replies=nxt, next_comments=("2026-11", "2026-12"), late_index=self.index,
                         items_range=(self.m.TEST_FROM, ts(2027, 1, 1)))
        return res["tables"]["comment|hasan|s1"]["arms"].get(arm)

    def test_item_in_a_months_last_week_in_either_arm(self):
        for item, name in ((INV, "inv_A_accidental"), (VIS, "vis_A_comment_only")):
            arm = self.run2(item=item, arm=name)
            self.assertEqual(arm["threads_by_month"], {"2026-11": 2, "2026-12": 1}, name)
            self.assertEqual(arm["threads_with_outsider_reply_n"], 2, name)    # a (out1, December) and c (out3, January)
            self.assertEqual(arm["replies"], 3, name)                          # reg1, out1, out3; out2 is cut
            self.assertEqual(arm["replies_outsider_unknown"], 0, name)
            self.assertEqual(arm["outsider_replies_exposed_by_earlier_comment_left_out"], 1, name)   # out2, after Dec 1
            self.assertEqual(arm["threads_with_outsider_reply_only_after_the_cut"], 1, name)
            self.assertIsNone(self.run2(next_folders=False, item=item, arm=name), name)   # no folders: no such item


class Review2S8SealAndReplies(LampBase):
    """[review2 S8] a reply dated at or after the lock time has its full 28 days clear of the sealed window."""

    def test_earliest_reply_look_back_starts_an_hour_after_the_seal(self):
        m = self.m
        self.assertEqual(m.TEST_FROM - m.LOOKBACK_DAYS * D - m.SEALED[1], 3600)
        self.assertFalse(m.touches_seal(m.TEST_FROM))
        asked = []

        def like_the_real_index(ah, sub, t):         # its rule: unknown when [t - 28 d, t) meets the seal, to the second
            asked.append(t)
            lo = t - m.LOOKBACK_DAYS * D
            return None if (lo < m.SEALED[1] and t > m.SEALED[0]) else ah.startswith("out")
        w = World()
        p = w.post("s", "weekend thread", [], m.TEST_FROM, trig=False)
        c = "t1_" + w.comment("s", VIS[0], [VIS[1]], m.TEST_FROM, p)           # the first second of the window
        w.reply(c, "s", "out1", m.TEST_FROM)                                   # and a reply in that same second
        res, _ = self.go([("2026-11", w.src, StubIndex(like_the_real_index))], items_range=(m.TEST_FROM, m.NEVER))
        arm = res["tables"]["comment|hasan|s1"]["arms"]["vis_A_comment_only"]
        self.assertEqual((arm["replies"], arm["replies_outsider_unknown"], arm["outsider_replies"]), (1, 0, 1))
        self.assertEqual(asked, [m.TEST_FROM])
        self.assertIsNone(like_the_real_index("out1", "s", m.TEST_FROM - 3601))   # an hour and a second earlier: unknown


class Review2ScoreRealOutput(LampE2E):
    """Real m1_sep.py output, written by main() and read back from its file, through score() with the registered-run
    check ON. The private inputs are stand-ins here, so the scorer's pins for them (and only those) are set to this
    run's own values; the m1_sep.py pin, the settings, the window, the start time and the coverage are checked as
    in a real scoring."""

    def pins(self, res):
        f = res["frozen"]
        return mock.patch.multiple(S, TERMS_SHA256=f["terms_file_sha256"], CFG_SHA256=f["cfg_sha256"],
                                   BOTS_SHA256=f["utility_bots"]["file_sha256"], INDEX_SHA256=f["index_module_sha256"],
                                   TOPICS_SHA256=res["matching"]["topic_table"]["sha256"])

    def test_the_registered_command_scores_end_to_end(self):
        res, facts, _ = self.lamp_main()
        s = S.score(res)                             # with the real pins the stand-in inputs are refused
        self.assertEqual(s["outcome"], "unscorable"); self.assertIn("not the registered run", s["why"])
        with self.pins(res):
            s = S.score(res)
        self.assertEqual(s["window"], "Nov 17 - Dec 31, with January replies")
        self.assertEqual((s["matched_vis_threads"], s["matched_inv_threads"]), (450, 450))
        self.assertEqual(s["outcome"], "hit")        # 36% against 15% outsider threads, regulars alike in both arms
        self.assertEqual(s["hit_rule"], {"outsider_ratio_above_1": True, "outsiders_over_regulars_above_1": True})
        self.assertLess(s["p_one_sided"], 0.05)
        self.assertLess(s["outsiders_over_regulars"]["p_one_sided"], 0.05)
        self.assertGreater(s["regulars"]["p_one_sided"], 0.05)
        self.assertEqual(s["data_read"]["next_month_reply_rows"], facts["next_rows"])
        self.assertEqual(s["run_started_utc"], res["run"]["started_utc"])
        self.assertFalse(s["low_confidence"])
        # [review2 B3, Dec 4 2026] what the cut removed, per arm, beside the verdict (nothing, in this world)
        self.assertEqual(s["cut"]["contrast"], "both arms")
        for name in ARM_OF.values():
            c = s["cut"]["arms"][name]
            self.assertEqual((c["reply_cut"], c["threads"]), ("on (cut_rule)", 450), name)
            self.assertEqual([c[k] for k in CUT_KEYS], [0, 0, 0, 0], name)
            self.assertEqual(c["threads_where_the_cut_falls_within_7_days"], 0, name)
            self.assertEqual(c["items_left_out_thread_already_findable"], 0, name)
            self.assertEqual(c["items_left_out_names_another_listed_name"], 0, name)       # [review3 B-1]
        self.assertEqual(s["data_read"]["next_month_reply_first_and_last_row"],             # [review3 B-2]
                         {"2026-11": ["2026-12-01T06:00:00+00:00", "2026-12-20T06:00:00+00:00"],
                          "2026-12": ["2027-01-01T06:00:00+00:00", "2027-01-20T06:00:00+00:00"]})

    def test_a_january_reply_folder_that_stops_on_jan_2_is_not_scored(self):
        # [review3 B-2, Dec 4 2026] the third review's truncated_january.py: a January dump that stops at the end of
        # Jan 2 (a partial month). m1_sep.py runs to the end on it (the folder holds rows), and until this date the
        # scorer answered "hit" for the full window, with the Dec 30-31 items counted on part of their replies.
        cut, seen = ts(2027, 1, 3), {}

        def chop(W):
            w = W["2026-12_janreplies"]
            seen["before"] = len(w.s["comments/replies"])
            w.s["comments/replies"] = [r for r in w.s["comments/replies"] if r["created_utc"] < cut]
            seen["after"] = len(w.s["comments/replies"])
        res, _, _ = self.lamp_main(change=chop)
        self.assertTrue(0 < seen["after"] < seen["before"], seen)
        self.assertTrue(res["data_coverage"]["next_replies"]["2026-12"]["created_utc_max"].startswith("2027-01-02T"))
        with self.pins(res):
            s = S.score(res)
        self.assertEqual((s["outcome"], s["window"]), ("unscorable", "Nov 17 - Dec 31, with January replies"))
        self.assertIn("reply source for 2026-12 stops at 2027-01-02", s["why"])
        self.assertNotIn("rr_mh", s)
        # the same for a December folder cut short, in the primary window and in fallback 1
        for mode in ("primary", "fallback1"):
            res, _, _ = self.lamp_main(mode, change=lambda W: W["2026-11_decreplies"].s["comments/replies"].__setitem__(
                slice(None), [r for r in W["2026-11_decreplies"].s["comments/replies"] if r["created_utc"] < ts(2026, 12, 7)]))
            res["run"]["started_utc"] = "2027-03-20T00:00:00+00:00"
            with self.pins(res):
                s = S.score(res)
            self.assertEqual(s["outcome"], "unscorable", mode)
            self.assertIn("reply source for 2026-11 stops at 2026-12-0", s["why"], mode)

    def test_a_fallback_run_made_today_is_not_scored(self):
        for mode, name, later, then in (
                ("fallback1", "fallback 1: no January replies, items through Dec 24", "2027-03-15T00:00:00+00:00", "hit"),
                ("fallback2", "fallback 2: no December dump, items Nov 17-23", "2027-02-15T00:00:00+00:00", "unscorable")):
            res, _, _ = self.lamp_main(mode)
            with self.pins(res):
                s = S.score(res)                     # started now, by the clock: before the no-data date
                self.assertEqual((s["outcome"], s["window"]), ("unscorable", name))
                self.assertIn("before the no-data date", s["why"])
                res["run"]["started_utc"] = later    # the same file, had it been started on the date
                s = S.score(res)
                self.assertEqual((s["outcome"], s["window"]), (then, name))
                if then == "unscorable":             # one week of this small world is under the minimum
                    self.assertIn("under the minimum", s["why"])

    def test_a_missing_day_is_not_scored(self):
        def drop_dec_10(W):
            for stream in ("posts/trig", "comments/trig"):
                W["2026-12"].s[stream] = [r for r in W["2026-12"].s[stream]
                                          if not ts(2026, 12, 10) <= r["created_utc"] < ts(2026, 12, 11)]
        res, _, _ = self.lamp_main(change=drop_dec_10)
        with self.pins(res):
            s = S.score(res)
        self.assertEqual(s["outcome"], "unscorable")
        self.assertIn("2026-12-10", s["why"])


class Review2NoEffectWorld(NullRun, LampBase):
    """[review2 B3] the review's no-effect world, scored. Under the first rule (one p) it scored as a hit.
    [Dec 4 2026] With the cut in both arms neither test passes: both worlds are scored on the review's size."""

    def test_no_effect_is_not_a_hit_on_either_test(self):
        res = self.run_null(null_world(per_sub=250), nboot=10000)
        s = S.score(res, check=False)
        self.assertEqual((s["matched_vis_threads"], s["matched_inv_threads"]), (3000, 3000))
        self.assertEqual(s["hit_rule"], {"outsider_ratio_above_1": False, "outsiders_over_regulars_above_1": False})
        self.assertIn(s["outcome"], ("miss", "undetermined"))      # no effect: a miss is the right answer here
        self.assertTrue(0.85 < s["rr_mh"] < 1.15, s["rr_mh"])      # it was above 1.5 under the one-sided cut
        self.assertTrue(0.9 < s["regulars"]["rr_mh"] < 1.1, s["regulars"])
        self.assertEqual(s["cut"]["contrast"], "both arms")

    def test_outsiders_who_reply_later_than_regulars_no_longer_score_a_hit(self):
        # Until Dec 4 2026 this was test_known_limit_outsiders_who_reply_later_than_regulars and asserted a HIT: the
        # outsiders-over-regulars rule is fair only if both kinds of reply are equally likely to come after a later
        # findable comment. Here nothing depends on the spelling, but regulars reply after 30 minutes (before the
        # later comment) and outsiders after 2 hours (after it). The one-sided cut removed outsiders' replies from
        # the unfindable arm only (outsider ratio 1.96, regulars 1.0: a hit). The same cut in both arms removes
        # them from both.
        w = null_world(per_sub=250, reg_at=H // 2)
        res = self.run_null(w, nboot=10000)
        s = S.score(res, check=False)
        self.assertAlmostEqual(s["regulars"]["rr_mh"], 1.0, places=6)
        self.assertTrue(0.85 < s["rr_mh"] < 1.15, s["rr_mh"])
        self.assertEqual(s["hit_rule"], {"outsider_ratio_above_1": False, "outsiders_over_regulars_above_1": False})
        self.assertIn(s["outcome"], ("miss", "undetermined"))
        for a, name in ARM_OF.items():                             # what the run reports, now for both arms
            c = s["cut"]["arms"][name]
            self.assertEqual(c["regular_replies_exposed_by_earlier_comment_left_out"], 0, name)
            self.assertEqual(c["threads_with_outsider_reply_only_after_the_cut"],
                             w.facts["out"][a] - w.facts["out_kept"][a], name)
            self.assertGreater(c["threads_with_outsider_reply_only_after_the_cut"], 300, name)


class Review2B3SameCut(LampBase):
    """[review2 B3, Dec 4 2026] one rule for both arms, thread by thread. The same six threads are built once with a
    findable counted comment and once with an unfindable one; every count must be the same."""

    def world(self, item, full=False):
        w, t = World(), T0 + 9 * D
        k = {}
        for name in "ABCDEF":
            p = w.post("s", f"thread {name}", [], t - H, trig=False)
            if name == "C":                          # C: the thread already carries the findable name
                w.comment("s", "hasan again", ["hasan.bare"], t - 600, p)
            k[name] = ("t1_" + w.comment("s", item[0], [item[1]], t, p), p)
        link = lambda name: "t3_" + k[name][1]
        # A: no other findable comment. In the findable arm the counted comment is the thread's only one.
        w.reply(k["A"][0], "s", "outA", t + 2 * H, link=link("A")); w.reply(k["A"][0], "s", "regA", t + 3 * D, link=link("A"))
        # B: a different, later comment writes the name: the reply before it counts, the reply after it does not
        w.comment("s", "what did hasan do now", ["hasan.bare"], t + H, k["B"][1])
        w.reply(k["B"][0], "s", "regB", t + H // 2, link=link("B")); w.reply(k["B"][0], "s", "outB", t + 2 * H, link=link("B"))
        w.reply(k["C"][0], "s", "outC", t + H, link=link("C"))
        # D: a reply to the counted comment writes the name itself (one comment: a trigger row and a reply row).
        # That reply counts; the reply after it does not.
        rid = w.nid()
        row = dict(id=rid, subreddit="s", author="outD1", created_utc=t + H, link_id=link("D"), parent_id=k["D"][0],
                   body="hasan is wrong")
        w.s["comments/trig"].append(dict(row, kw=["hasan.bare"])); w.s["comments/replies"].append(dict(row, full=1))
        w.reply(k["D"][0], "s", "outD2", t + 2 * H, link=link("D"))
        # E: the counted comment's own row is read twice; it is still one comment
        w.s["comments/trig"].append(dict(next(r for r in w.s["comments/trig"] if "t1_" + r["id"] == k["E"][0])))
        w.reply(k["E"][0], "s", "regE", t + H, link=link("E"))
        # F: another comment writes the name in the very second of the counted comment: not "earlier", so the
        # counted comment stays; it is earlier than the reply, so the reply does not count
        w.comment("s", "hasan lol", ["hasan.bare"], t, k["F"][1])
        w.reply(k["F"][0], "s", "outF", t + H, link=link("F"))
        res, _ = self.m.run(w.src, "2026-09", self.cfg, self.anchors,
                            StubIndex(lambda ah, sub, t_: ah.startswith("out")), nboot=200, log=lambda *_: None)
        return res if full else res["tables"]["comment|hasan|s1"]

    WANT = {"threads": 5,                                           # A, B, D, E, F; C is left out
            "replies": 5,                                           # outA, regA, regB, outD1, regE
            "outsider_replies": 2, "threads_with_outsider_reply_n": 2,              # outA, outD1
            "outsider_replies_exposed_by_earlier_comment_left_out": 3,              # outB, outD2, outF
            "regular_replies_exposed_by_earlier_comment_left_out": 0,
            "threads_with_outsider_reply_only_after_the_cut": 2,                    # B and F (D has outD1)
            "threads_with_regular_reply_only_after_the_cut": 0,
            "threads_where_the_cut_falls_within_7_days": 3,                         # B, D, F
            "median_hours_from_item_to_the_cut": 1.0,                               # after 1 h, 1 h, 0 h
            "reply_cut": "on (cut_rule)"}

    def test_the_same_threads_give_the_same_counts_in_both_arms(self):
        for item, name in ((VIS, "vis_A_comment_only"), (INV, "inv_A_accidental")):
            tb = self.world(item)
            self.assertEqual({k: tb["arms"][name][k] for k in self.WANT}, self.WANT, name)
            self.assertEqual(tb["items_left_out_thread_already_findable"][name],
                             {"items": 1, "threads_with_no_counted_item": 1}, name)     # thread C
            self.assertEqual(tb["tier_a_only"]["comment_only_thread"]["cut"], "both arms")
            # and the scorer copies them beside its verdict (this small world is under the minimum: unscorable)
            s = S.score(self.world(item, full=True), check=False)
            self.assertEqual(s["outcome"], "unscorable")
            self.assertEqual(s["cut"]["arms"][name], dict({k: self.WANT[k] for k in S.CUT_FIELDS},
                                                          items_left_out_thread_already_findable=1,
                                                          items_left_out_names_another_listed_name=0), name)
        self.assertEqual(self.world(INV)["item_drops"]["invisible_item_in_comment_exposed_thread"], 1)
        # findable world: C's counted comment, and the later bare comments of B and D, which are items of
        # vis_*_comment_only arms themselves and come after the thread's first findable comment
        self.assertEqual(self.world(VIS)["item_drops"]["visible_item_in_comment_exposed_thread"], 3)

    def test_the_findable_counted_comment_does_not_cut_its_own_replies(self):
        # the point of "another comment": with the unfindable arm's old test (any findable comment before the
        # reply) every reply to a findable comment would be cut, because the counted comment is one
        arm = self.world(VIS)["arms"]["vis_A_comment_only"]
        self.assertEqual(arm["outsider_replies"], 2)                # outA two hours after it, with nothing else there
        self.assertEqual(arm["replies"], 5)                         # regA three days after it, regE after a double row

    def test_arms_without_the_cut_are_unchanged_and_say_so(self):
        # a findable comment under a post that names the target, and a findable post: the thread is findable from
        # its start, so no cut (CUT_RULE "arms_without_the_cut"); their ratios over a cut arm are labelled one-sided
        w, t = World(), T0 + 9 * D
        p = w.post("s", "Hasan Piker clip", ["hasan.A_name"], t - H)
        c = "t1_" + w.comment("s", VIS[0], [VIS[1]], t, p)
        w.comment("s", "what did hasan do now", ["hasan.bare"], t + H, p)
        w.reply(c, "s", "out1", t + 2 * H, link="t3_" + p)          # after another findable comment: still counted
        w.reply("t3_" + p, "s", "out2", t + 2 * H, link="t3_" + p)
        res, _ = self.m.run(w.src, "2026-09", self.cfg, self.anchors,
                            StubIndex(lambda ah, sub, t_: ah.startswith("out")), nboot=200, log=lambda *_: None)
        for unit, arm in (("comment", "vis_A"), ("comment", "vis_on"), ("post", "vis_on"), ("post", "vis_A")):
            a = res["tables"][f"{unit}|hasan|s1"]["arms"][arm]
            self.assertEqual((a["outsider_replies"], a["outsider_replies_exposed_by_earlier_comment_left_out"]), (1, 0),
                             (unit, arm))
            self.assertTrue(a["reply_cut"].startswith("off"), (unit, arm))
            self.assertEqual(a["threads_where_the_cut_falls_within_7_days"], 0, (unit, arm))
        self.assertTrue(res["tables"]["post|hasan|s1"]["ne2_regulars"]["cut"].startswith("unfindable arm only"))
        self.assertTrue(res["tables"]["post|hasan|s1"]["tier_a_only"]["cut"].startswith("unfindable arm only"))

    def test_pooled_names_a_post_that_carries_another_name_of_the_group(self):
        # the placebo pool only: a findable comment for one pooled name under a post that carries another pooled
        # name. The thread was findable for the group from its start, so the comment is in no comment-only arm of
        # the pool (as an unfindable comment there never was); for its own name alone it still is.
        w, t = World(), T0 + 9 * D
        p = w.post("s", "xqc clip", ["xqc.bare"], t - H)
        c = "t1_" + w.comment("s", "ludwig said this", ["ludwig.bare"], t, p)
        w.reply(c, "s", "out1", t + H, link="t3_" + p)
        res, _ = self.m.run(w.src, "2026-09", self.cfg, self.anchors,
                            StubIndex(lambda ah, sub, t_: ah.startswith("out")), nboot=200, log=lambda *_: None)
        pool, own = res["tables"]["comment|placebo_pool|feud8"], res["tables"]["comment|ludwig|feud8"]
        self.assertEqual(pool["item_drops"]["visible_comment_only_item_in_post_exposed_thread"], 1)
        self.assertNotIn("vis_D_comment_only", pool["arms"])
        self.assertEqual(pool["items_left_out_thread_already_findable"]["vis_D_comment_only"],
                         {"items": 1, "threads_with_no_counted_item": 1})
        # [review3 B-1, Dec 4 2026] Until this date the comment was counted for its own name alone
        # (own["arms"]["vis_D_comment_only"]["outsider_replies"] == 1). Its post carries another listed name, so it
        # is now left out there too, by the other-name rule, exactly as an unfindable comment under that post is.
        self.assertNotIn("vis_D_comment_only", own["arms"])
        self.assertEqual(own["item_drops"]["visible_comment_only_item_visible_for_another_name"], 1)
        self.assertEqual(own["items_left_out_names_another_listed_name"], {"vis_D_comment_only": 1})
        self.assertNotIn("visible_comment_only_item_in_post_exposed_thread", own["item_drops"])


# ---------------------------------------------------------------- third review (Dec 4 2026)
def other_name_world(subs=20, per_sub=600, q=0.75, p_other=0.25, out=(0.08, 0.20), reg=(0.5, 0.6), seed=1):
    """The third review's no-effect world (its null_worlds.py, "other"). One name comment per thread, spelled
    findable with chance q whatever else is true. A quarter of the comments ALSO name another listed streamer (the
    word "destiny"); those draw more replies of both kinds, outsiders most, whatever the spelling of the Hasan
    name. Nothing depends on the spelling. w.facts[arm] = [plain comments, comments that also name destiny]."""
    rnd = random.Random(seed)
    w = World()
    w.facts = {"v": [0, 0], "i": [0, 0]}
    t0 = T0 + 9 * D
    for s in range(subs):
        sub = f"s{s}"
        for k in range(per_sub):
            t = t0 + (s * per_sub + k) * 30
            arm = "v" if rnd.random() < q else "i"
            body, tags = (VIS[0], [VIS[1], "hasan.bare"]) if arm == "v" else (INV[0], [INV[1]])
            other = rnd.random() < p_other
            if other:
                body, tags = body + " about destiny", tags + ["destiny.bare"]
            w.facts[arm][other] += 1
            p = w.post(sub, "weekend thread", [], t - H, trig=False)
            c = "t1_" + w.comment(sub, body, tags, t, p)
            if rnd.random() < out[other]:
                w.reply(c, sub, f"out{s}_{k}", t + 2 * H, link="t3_" + p)
            if rnd.random() < reg[other]:
                w.reply(c, sub, f"reg{s}_{k}", t + H, link="t3_" + p)
    return w


class Review3B1OtherNames(NullRun, LampBase):
    """[review3 B-1, Dec 4 2026] the other-name rule is the same in both arms. Until this date an unfindable comment
    was left out when it, or its thread's post, carried the findable token of another listed name, and a findable
    comment was not. The review's no-effect world then gave an outsider ratio of 1.53 / 1.29 / 1.31 (seeds 1-3) and
    the scorer answered "hit"."""

    def test_no_effect_world_where_naming_another_streamer_draws_outsiders_is_not_a_hit(self):
        w = other_name_world(seed=1)
        res = self.run_null(w, subs=20, nboot=10000)
        s = S.score(res, check=False)
        # each arm holds its plain comments only: the comments that also name destiny are out of BOTH arms
        self.assertEqual((s["matched_vis_threads"], s["matched_inv_threads"]), (w.facts["v"][0], w.facts["i"][0]))
        self.assertGreater(w.facts["v"][1], 2000); self.assertGreater(w.facts["i"][1], 600)
        tb = res["tables"]["comment|hasan|s1"]
        self.assertEqual(tb["item_drops"]["visible_comment_only_item_visible_for_another_name"], w.facts["v"][1])
        self.assertEqual(tb["item_drops"]["invisible_item_visible_for_another_name"], w.facts["i"][1])
        self.assertEqual(tb["items_left_out_names_another_listed_name"]["vis_A_comment_only"], w.facts["v"][1])
        self.assertEqual(tb["items_left_out_names_another_listed_name"]["inv_A_accidental"], w.facts["i"][1])
        for a, name in ARM_OF.items():                             # and the scorer shows them beside the verdict
            self.assertEqual(s["cut"]["arms"][name]["items_left_out_names_another_listed_name"], w.facts[a][1], name)
        self.assertNotIn(s["outcome"], ("hit", "hit_small"))       # it was "hit"
        self.assertEqual(s["hit_rule"], {"outsider_ratio_above_1": False, "outsiders_over_regulars_above_1": False})
        self.assertTrue(0.8 < s["rr_mh"] < 1.2, s["rr_mh"])        # it was 1.53 on this seed
        self.assertTrue(0.9 < s["regulars"]["rr_mh"] < 1.1, s["regulars"])

    def test_the_same_comments_are_left_out_of_both_arms(self):
        # thread by thread: A plain; B the comment also names another listed name; C the thread's post does; D the
        # comment names a placebo name. Built once with a findable and once with an unfindable Hasan comment.
        for item, name, drop in ((VIS, "vis_A_comment_only", "visible_comment_only_item_visible_for_another_name"),
                                 (INV, "inv_A_accidental", "invisible_item_visible_for_another_name")):
            w, t = World(), T0 + 9 * D
            for th, title, extra, tags in (("A", "weekend thread", "", []),
                                           ("B", "weekend thread", " about destiny", ["destiny.bare"]),
                                           ("C", "destiny clip", "", []),
                                           ("D", "weekend thread", " and xqc", ["xqc.bare"])):
                p = w.post("s", title, [], t - H, trig=False)
                c = "t1_" + w.comment("s", item[0] + extra, [item[1]] + tags, t, p)
                w.reply(c, "s", "out" + th, t + H, link="t3_" + p)
            res, _ = self.m.run(w.src, "2026-09", self.cfg, self.anchors,
                                StubIndex(lambda ah, sub, t_: ah.startswith("out")), nboot=200, log=lambda *_: None)
            tb = res["tables"]["comment|hasan|s1"]
            self.assertEqual((tb["arms"][name]["threads"], tb["arms"][name]["outsider_replies"]), (1, 1), name)
            self.assertEqual(tb["item_drops"][drop], 3, name)
            self.assertEqual(tb["items_left_out_names_another_listed_name"][name], 3, name)
            self.assertEqual(tb["items_left_out_thread_already_findable"], {}, name)


if __name__ == "__main__":
    unittest.main()
