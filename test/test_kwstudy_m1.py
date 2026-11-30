"""scripts/kwstudy/m1_sep.py after the Nov 30 2026 blind review: one test (or more) per finding, on synthetic
in-memory rows only (no dump data). Finding 1's world is the review's own synthetic September (every reply comes
from an account already active in its sub)."""
import datetime
import importlib.util
import json
import os
import random
import tempfile
import unittest

try:
    import numpy as np  # noqa: F401
except ImportError:  # pragma: no cover
    np = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "scripts", "kwstudy", "m1_sep.py")


def load_m1():
    sp = importlib.util.spec_from_file_location("m1_sep_under_test", PATH)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


T0 = int(datetime.datetime(2026, 9, 1, tzinfo=datetime.timezone.utc).timestamp())
D, H = 86400, 3600


class World:
    """Rows for the five filter streams, with small helpers."""

    def __init__(self):
        self.s = {k: [] for k in ("posts/trig", "posts/threads", "comments/trig", "comments/parents", "comments/replies")}
        self.n = 0

    def nid(self):
        self.n += 1
        return f"x{self.n}"

    def post(self, sub, title, tags, t, author=None, trig=True):
        i = self.nid()
        row = dict(id=i, subreddit=sub, author=author or "op" + i, created_utc=t, title=title, selftext="")
        if trig:
            row["kw"] = tags
        self.s["posts/trig" if trig else "posts/threads"].append(row)
        return i

    def comment(self, sub, body, tags, t, post_id, parent=None, author=None):
        i = self.nid()
        self.s["comments/trig"].append(dict(id=i, subreddit=sub, author=author or "ca" + i, created_utc=t,
                                            link_id="t3_" + post_id, parent_id=parent or "t3_" + post_id,
                                            body=body, kw=tags))
        return i

    def reply(self, parent_full, sub, author, t, body="ok", link=None):
        self.s["comments/replies"].append(dict(id=self.nid(), subreddit=sub, author=author, created_utc=t,
                                               parent_id=parent_full, link_id=link, body=body, full=1))

    def src(self, stream):
        return iter(self.s[stream])


class StubIndex:
    label = "stub index (test)"
    coverage_biased = False

    def __init__(self, fn, size=None):
        self.fn = fn
        if size is not None:
            self.thread_size_at = size

    def author_hash(self, a):
        return a

    def new_to_sub(self, ah, sub, t):
        return self.fn(ah, sub, t)


def review_world():
    """The review's gen.py, in memory: no real outsiders anywhere."""
    random.seed(1)
    w = World()
    rare = [f"rare{i}" for i in range(12)]
    roam = [(f"roam{i}", random.sample(rare, 4)) for i in range(60)]
    lsf = [f"lsf{i}" for i in range(60)]
    p = w.post("livestreamfail", "x", [], T0, author="op0", trig=False)
    for a in lsf:
        w.s["comments/parents"].append(dict(id=w.nid(), subreddit="livestreamfail", author=a, created_utc=T0 + 60,
                                            parent_id="t3_" + p, body="x"))
    for day in range(1, 23):
        t = T0 + day * D
        for k in range(3):
            i = w.post("livestreamfail", "Hasan Piker stream", ["hasan.A_full"], t + k * H)
            for a in random.sample(lsf, 3):
                w.reply("t3_" + i, "livestreamfail", a, t + k * H + 600)
            sub = random.choice(rare)
            i = w.post(sub, "Hasan Piker stream", ["hasan.A_full"], t + k * H)
            regs = [a for a, ss in roam if sub in ss]
            for a in random.sample(regs, min(3, len(regs))):
                w.reply("t3_" + i, sub, a, t + k * H + 600)
        for tags in (["hasan.x_minhaj"], ["hasan.D", "hasan.x_minhaj"]):
            sub = random.choice(rare)
            i = w.post(sub, "Hasan Minhaj special", tags, t + 2 * H)
            regs = [a for a, ss in roam if sub in ss]
            for a in random.sample(regs, 2):
                w.reply("t3_" + i, sub, a, t + 9000)
    return w


@unittest.skipIf(np is None, "numpy not installed")
class M1Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = load_m1()
        cls.cfg, cls.anchors, cls.info = cls.m.load_config(None)

    def run_world(self, w, index, month="2026-09", **kw):
        return self.m.run(w.src, month, self.cfg, self.anchors, index, nboot=200, log=lambda *_: None, **kw)


class Finding1OutsiderIndex(M1Base):
    def test_fallback_reproduces_the_artifact_and_is_labelled(self):
        res, _ = self.run_world(review_world(), self.m.KeywordRowIndex())
        self.assertTrue(res["outsider_flag"]["coverage_biased"])
        self.assertIn("DO NOT READ", res["outsider_flag"]["status"])
        self.assertEqual(res["tables"]["post|hasan|s1"]["outsider_flag_warning"], "coverage-biased, do not read")
        av = res["s1_avoidance"]["post|hasan"]
        self.assertEqual(av["outsider_replies_in_s1_subs"][0], 0.0)      # the artifact the label warns about
        self.assertGreater(av["regular_replies_in_s1_subs"][0], 0.5)

    def test_true_index_shows_no_outsiders(self):
        res, _ = self.run_world(review_world(), StubIndex(lambda ah, sub, t: False))
        self.assertFalse(res["outsider_flag"]["coverage_biased"])
        self.assertNotIn("outsider_flag_warning", res["tables"]["post|hasan|s1"])
        vis = res["tables"]["post|hasan|s1"]["arms"]["vis_on"]
        self.assertGreater(vis["threads"], 0)
        self.assertEqual(vis["outsider_replies"], 0)
        self.assertIsNone(res["s1_avoidance"]["post|hasan"]["outsider_replies_in_s1_subs"][0])

    def test_index_without_an_answer_is_unknown_not_outsider(self):
        res, _ = self.run_world(review_world(), StubIndex(lambda ah, sub, t: None))
        vis = res["tables"]["post|hasan|s1"]["arms"]["vis_on"]
        self.assertEqual(vis["replies_outsider_unknown"], vis["replies"])
        self.assertEqual(vis["outsider_replies"], 0)

    def test_fallback_uses_a_28_day_lookback(self):
        ix = self.m.KeywordRowIndex()
        ix.observe({"id": "a", "author": "u", "subreddit": "S", "created_utc": 1000}, "t1_")
        h = ix.author_hash("u")
        self.assertFalse(ix.new_to_sub(h, "s", 1000 + 5 * D))
        self.assertTrue(ix.new_to_sub(h, "s", 1000 + 29 * D))
        self.assertTrue(ix.new_to_sub(h, "s", 1000))                       # same second is not "before"

    def test_index_loads_from_a_module_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "ix.py")
            with open(p, "w") as fh:
                fh.write("class I:\n    label='x'\n    def author_hash(self,a): return a\n"
                         "    def new_to_sub(self,ah,sub,t): return None\n"
                         "def open_index(month, lookback_days, sealed):\n    assert lookback_days == 28\n    return I()\n")
            ix = self.m.load_index(p, "2026-09")
            self.assertIsNone(ix.new_to_sub("a", "b", 1))
            with open(p, "w") as fh:
                fh.write("class I:\n    pass\ndef open_index(**k):\n    return I()\n")
            with self.assertRaises(SystemExit):
                self.m.load_index(p, "2026-09")


class Finding2Lookalikes(M1Base):
    def test_lookalike_only_items_are_kept(self):
        res, _ = self.run_world(review_world(), StubIndex(lambda *a: False))
        arms = res["tables"]["post|hasan|s1"]["arms"]
        self.assertEqual(arms["vis_X"]["items"], 44)                       # the first version kept 22 of 44

    def test_tier_order(self):
        m = self.m
        self.assertEqual(m.tier("hasan", ["hasan.A_piker", "hasan.bare", "hasan.x_other"]), "A")
        self.assertEqual(m.tier("hasan", ["hasan.bare", "hasan.x_other", "co.context"]), "X")
        self.assertEqual(m.tier("hasan", ["hasan.bare", "co.context"]), "C")
        self.assertEqual(m.name_prefixes(["hasan.x_other", "co.context", "phr.kaya"]), {"hasan"})


class Finding3OtherWords(M1Base):
    def test_other_words_are_their_own_arm(self):
        self.assertEqual(self.m.classify(self.cfg["destiny"], "dgg chat is melting down"), ("invisible", {"other"}))
        self.assertEqual(self.m.classify(self.cfg["hasan"], "Piker said ..."), ("invisible", {"other"}))
        w = World()
        for k in range(3):
            w.post("s", "dgg chat is melting down", ["destiny.A_dgg"], T0 + D + k * H)
            w.post("s", "destinyfan clip", ["destiny.bare", "co.context"], T0 + D + k * H)
        res, _ = self.run_world(w, StubIndex(lambda *a: False))
        arms = res["tables"]["post|destiny|feud8"]["arms"]
        self.assertEqual(arms["inv_other"]["items"], 3)
        self.assertEqual(arms["inv_on"]["items"], 3)


class Finding4Exposure(M1Base):
    def test_invisible_comment_in_post_exposed_thread_is_dropped(self):
        w = World()
        p = w.post("small", "Hasan Piker banned again", ["hasan.A_name", "hasan.bare"], T0 + D)
        c = w.comment("small", "hasanabi is wild", ["hasan.A_handle"], T0 + D + H, p)
        w.reply("t1_" + c, "small", "newcomer", T0 + D + 2 * H)
        res, _ = self.run_world(w, StubIndex(lambda *a: True))
        row = res["tables"]["comment|hasan|s1"]
        self.assertEqual(row["arms"]["inv_on"]["threads"], 0)
        self.assertEqual(row["item_drops"]["invisible_item_in_post_exposed_thread"], 1)

    def test_visible_comment_without_visible_post_is_comment_only(self):
        w = World()
        p = w.post("small", "a stream", [], T0 + D, trig=False)
        c = w.comment("small", "hasan said this on stream", ["hasan.bare", "co.context"], T0 + D + H, p)
        w.reply("t1_" + c, "small", "newcomer", T0 + D + 2 * H)
        res, _ = self.run_world(w, StubIndex(lambda *a: True))
        arms = res["tables"]["comment|hasan|s1"]["arms"]
        self.assertEqual(arms["vis_on_comment_only"]["threads"], 1)
        self.assertEqual(arms["vis_on_comment_only"]["label"], "comment search unconfirmed (step zero part 4)")
        self.assertEqual(arms["vis_on"]["threads"], 0)

    def test_reply_after_a_visible_comment_leaves_the_invisible_arm(self):
        w = World()
        p = w.post("small", "hasanabi clip", ["hasan.A_handle"], T0 + D)
        w.comment("small", "hasan is live", ["hasan.bare", "co.context"], T0 + D + H, p)
        w.reply("t3_" + p, "small", "early", T0 + D + 30 * 60)              # before the visible comment
        w.reply("t3_" + p, "small", "late", T0 + D + 2 * H)                 # after it
        res, _ = self.run_world(w, StubIndex(lambda *a: True))
        inv = res["tables"]["post|hasan|s1"]["arms"]["inv_on"]
        self.assertEqual(inv["outsider_replies"], 1)
        self.assertEqual(inv["outsider_replies_exposed_by_earlier_comment_left_out"], 1)
        post_version = res["tables"]["post|hasan|s1"]["arms"]["inv_on_post_version"]
        self.assertEqual(post_version["outsider_replies"], 2)


class Finding5Matching(M1Base):
    def test_matched_mh_removes_an_item_type_confound(self):
        w = World()
        out = set()

        def thread(visible, depth, has_out, k):
            t = T0 + D + k * 600
            if visible:
                p = w.post("s", "Hasan Piker clip", ["hasan.A_name"], t)
                body, tags = "hasan clip on stream", ["hasan.bare", "co.context"]
            else:
                p = w.post("s", "a clip", [], t, trig=False)
                body, tags = "hasanabi clip", ["hasan.A_handle"]
            parent = None if depth == "top" else "t1_zz" + str(k)
            c = w.comment("s", body, tags, t + 2 * H, p, parent=parent)
            a = f"r{k}"
            if has_out:
                out.add(a)
            w.reply("t1_" + c, "s", a, t + 3 * H)

        k = 0
        for visible, depth, n, n_out in ((1, "top", 20, 10), (1, "deep", 20, 2), (0, "top", 4, 2), (0, "deep", 36, 4)):
            for j in range(n):
                thread(visible, depth, j < n_out, k); k += 1
        res, _ = self.run_world(w, StubIndex(lambda ah, sub, t: ah in out))
        row = res["tables"]["comment|hasan|s1"]
        self.assertAlmostEqual(row["crude_ratio_vis_on_over_inv_on"]["est"], 2.0, places=3)
        self.assertGreater(row["mh_matched"]["rr_mh"], 0.8)
        self.assertLess(row["mh_matched"]["rr_mh"], 1.2)
        self.assertEqual(row["mh_matched"]["strata"], 2)


class Finding6OtherNames(M1Base):
    def test_item_visible_for_another_name_leaves_the_invisible_arm(self):
        w = World()
        w.post("s", "dgg says Hasan lost", ["destiny.A_dgg", "hasan.bare"], T0 + D)
        w.post("s", "destinyfan clip", ["destiny.bare", "co.context"], T0 + D)
        res, _ = self.run_world(w, StubIndex(lambda *a: False))
        row = res["tables"]["post|destiny|feud8"]
        self.assertEqual(row["item_drops"]["invisible_item_visible_for_another_name"], 1)
        self.assertEqual(row["arms"]["inv_on"]["items"], 1)


class Finding7Intervals(M1Base):
    def test_nonfinite_draws_make_the_upper_limit_unbounded(self):
        d = [1.0] * 95 + [float("inf")] * 5
        self.assertEqual(self.m.ci_ratio(d)["hi"], "unbounded")
        self.assertEqual(self.m.ci_ratio([1.0] * 99 + [float("inf")])["hi"], 1.0)

    def test_review_example_3_of_200_against_6_of_200(self):
        m = self.m
        v = [1] * 6 + [0] * 194
        u = [1] * 3 + [0] * 197
        bv = m.boot_means(v, m.rng_for("a"), 4000)
        bu = m.boot_means(u, m.rng_for("b"), 4000)
        self.assertEqual(m.ci_ratio(m.ratio_draws(bv, bu))["hi"], "unbounded")

    def test_zero_invisible_arm_reports_3_over_n(self):
        w = World()
        for k in range(10):
            p = w.post("s", "Hasan Piker clip", ["hasan.A_name"], T0 + D + k * H)
            w.reply("t3_" + p, "s", "out", T0 + D + k * H + 600)
            q = w.post("s", "hasanabi clip", ["hasan.A_handle"], T0 + D + k * H)
            w.reply("t3_" + q, "s", "reg", T0 + D + k * H + 600)
        res, _ = self.run_world(w, StubIndex(lambda ah, sub, t: ah == "out"))
        row = res["tables"]["post|hasan|s1"]
        self.assertIsNone(row["crude_ratio_vis_on_over_inv_on"]["est"])
        self.assertEqual(row["arms"]["inv_on"]["zero_arm_upper_bound_3_over_n"], 0.3)
        self.assertEqual(row["crude_ratio_vis_on_over_inv_on"]["ci"]["hi"], "unbounded")

    def test_unit_is_the_thread(self):
        w = World()
        p = w.post("s", "Hasan Piker clip", ["hasan.A_name"], T0 + D)
        for a in ("o1", "o2", "o3"):
            w.reply("t3_" + p, "s", a, T0 + D + 600)
        res, _ = self.run_world(w, StubIndex(lambda *a: True))
        vis = res["tables"]["post|hasan|s1"]["arms"]["vis_on"]
        self.assertEqual((vis["threads"], vis["threads_with_outsider_reply_n"], vis["outsider_replies"]), (1, 1, 3))
        self.assertEqual(vis["top_account_share_of_outsider_replies"], round(1 / 3, 4))


class Finding8Naming(M1Base):
    def test_anchors_never_contain_the_bare_token(self):
        for nm, bare in (("hasan", "Hasan said"), ("destiny", "Destiny said"), ("ethan", "Ethan said"),
                         ("ludwig", "Ludwig said"), ("profdave", "Dave said")):
            self.assertIsNone(self.anchors[nm].search(bare), nm)
        self.assertIsNotNone(self.anchors["hasan"].search("hasanabi said"))

    def test_bare_mentions_go_in_their_own_count(self):
        w = World()
        p = w.post("s", "Hasan Piker clip", ["hasan.A_name"], T0 + D)
        w.reply("t3_" + p, "s", "o1", T0 + D + 600, body="Hasan is right")
        w.reply("t3_" + p, "s", "o2", T0 + D + 700, body="hasanabi is right")
        res, _ = self.run_world(w, StubIndex(lambda *a: True))
        vis = res["tables"]["post|hasan|s1"]["arms"]["vis_on"]
        self.assertEqual(vis["outsider_replies_naming_target_unambiguous"], 1)
        self.assertEqual(vis["outsider_replies_bare_token_only"], 1)


class Finding9Freeze(M1Base):
    def test_headline_declared_and_fingerprints(self):
        res, _ = self.run_world(review_world(), StubIndex(lambda *a: False))
        self.assertEqual(res["dev_headline"]["table"], "post|hasan|s1")
        self.assertEqual(res["dev_headline"]["value"], res["tables"]["post|hasan|s1"]["mh_matched"])
        self.assertEqual(len(self.info["cfg_sha256"]), 64)
        self.assertNotIn("lb14", json.dumps(res))                          # the second window is gone

    def test_wrong_frozen_sha_stops_before_reading(self):
        with self.assertRaises(SystemExit):
            self.m.main(["--month", "2026-09", "--base", "nowhere", "--private-terms", "missing.json",
                         "--expect-cfg-sha256", "0" * 64])


class Finding10Privacy(M1Base):
    def test_forms_are_not_in_the_results(self):
        w = World()
        w.post("s", "hasanabi clip", ["hasan.A_handle"], T0 + D)
        res, forms = self.run_world(w, StubIndex(lambda *a: False))
        self.assertNotIn("hasanabi", json.dumps(res))
        self.assertIn("hasanabi", json.dumps(self.m.forms_table(forms)))


class Finding11EmptyArms(M1Base):
    def test_no_placebo_items_does_not_crash(self):
        w = World()
        w.post("s", "Hasan Piker clip", ["hasan.A_name"], T0 + D)
        res, _ = self.run_world(w, StubIndex(lambda *a: False))
        self.assertEqual(res["tables"]["post|placebo_pool|feud8"]["arms"]["vis_on"], {"threads": 0})
        self.assertEqual(res["tables"]["post|placebo_pool|feud8"]["crude_ratio_vis_on_over_inv_on"]["note"], "an arm is empty")


class Finding12Small(M1Base):
    def test_bot_list(self):
        m = self.m
        self.assertEqual(m.bot_reason("Abbot", None), "bot_suffix_fallback")
        self.assertIsNone(m.bot_reason("Abbot", {"examplebot"}))
        self.assertEqual(m.bot_reason("ExampleBot", {"examplebot"}), "utility_bot")
        self.assertEqual(m.bot_reason("[deleted]", set()), "deleted")

    def test_drops_reported_per_arm(self):
        w = World()
        p = w.post("s", "Hasan Piker clip", ["hasan.A_name"], T0 + D)
        w.reply("t3_" + p, "s", "AutoModerator", T0 + D + 600)
        w.reply("t3_" + p, "s", "x", T0 + D + 700, body="[removed]")
        res, _ = self.run_world(w, StubIndex(lambda *a: True))
        drops = res["tables"]["post|hasan|s1"]["arms"]["vis_on"]["reply_drops"]
        self.assertEqual(drops, {"automoderator": 1, "removed_body": 1})

    def test_dave_glue(self):
        c = self.cfg["profdave"]
        self.assertIsNone(self.m.classify(c, "Davenport is a town")[0])
        self.assertEqual(self.m.classify(c, "professordave video"), ("invisible", {"glued"}))

    def test_stable_seeds(self):
        a = self.m.rng_for("post|hasan|s1").integers(0, 1000, 5)
        b = self.m.rng_for("post|hasan|s1").integers(0, 1000, 5)
        self.assertEqual(list(a), list(b))


class MonthAndSeal(M1Base):
    def test_month_bounds(self):
        t0, item_end, t1 = self.m.month_bounds("2026-09")
        self.assertEqual(datetime.datetime.fromtimestamp(item_end, datetime.timezone.utc).day, 24)
        self.assertEqual(datetime.datetime.fromtimestamp(t1, datetime.timezone.utc).month, 10)

    def test_items_near_the_sealed_window_are_left_out(self):
        w = World()
        oct1 = int(datetime.datetime(2026, 10, 1, tzinfo=datetime.timezone.utc).timestamp())
        w.post("s", "Hasan Piker clip", ["hasan.A_name"], oct1 + D)        # Oct 2: follow window reaches Oct 6-9
        w.post("s", "Hasan Piker clip", ["hasan.A_name"], oct1 + 20 * D)   # Oct 21: after the window
        res, _ = self.run_world(w, StubIndex(lambda *a: False), month="2026-10")
        self.assertEqual(res["tables"]["post|hasan|s1"]["arms"]["vis_on"]["items"], 1)

    def test_a_sealed_row_stops_the_run(self):
        w = World()
        w.post("s", "Hasan Piker clip", ["hasan.A_name"], self.m.SEALED[0] + 10)
        with self.assertRaises(self.m.SealedRowError):
            self.run_world(w, StubIndex(lambda *a: False), month="2026-10")

    def test_sealed_folder_refused(self):
        with self.assertRaises(SystemExit):
            self.m.check_base(os.path.join("data", "2026-10", "sealed", "posts"))


if __name__ == "__main__":
    unittest.main()
