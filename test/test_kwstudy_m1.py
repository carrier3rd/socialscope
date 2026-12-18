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

    def post(self, sub, title, tags, t, author=None, trig=True, nc=None):
        i = self.nid()
        row = dict(id=i, subreddit=sub, author=author or "op" + i, created_utc=t, title=title, selftext="")
        if nc is not None:
            row["num_comments"] = nc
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
        # [review3 B-3, Dec 4 2026] the label said "comment search unconfirmed (step zero part 4)" until part 4 was done
        self.assertEqual(arms["vis_on_comment_only"]["label"],
                         "rests on comment search (step zero part 4, confirmed Dec 4 2026)")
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
        self.assertEqual(res["dev_headline"]["value"], res["tables"]["post|hasan|s1"]["mh_similar_sub"])
        self.assertEqual(res["dev_headline"]["same_sub_check"], res["tables"]["post|hasan|s1"]["mh_matched"])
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
        m = self.m
        oct1 = int(datetime.datetime(2026, 10, 1, tzinfo=datetime.timezone.utc).timestamp())
        self.assertTrue(m.touches_seal(oct1 + D))          # Oct 2: follow window reaches Oct 6-9
        self.assertTrue(m.touches_seal(oct1 + 20 * D))     # Oct 21: its replies' 28-day look-back reaches the window
        self.assertTrue(m.touches_seal(m.SEALED[1] + 27 * D))
        self.assertFalse(m.touches_seal(m.SEALED[1] + 28 * D + 1))
        self.assertFalse(m.touches_seal(m.SEALED[0] - m.FOLLOW_H * H - 1))
        self.assertFalse(m.month_has_items("2026-10"))     # no October item is clear of the seal
        self.assertTrue(m.month_has_items("2026-09"))
        self.assertTrue(m.month_has_items("2026-11"))      # items from Nov 17 on

    def test_october_is_look_back_only(self):
        # [review lamp-1] October holds no item, but its trigger rows are read for the mention look-back
        w = World()
        oct1 = int(datetime.datetime(2026, 10, 1, tzinfo=datetime.timezone.utc).timestamp())
        w.post("s", "Hasan Piker clip", ["hasan.A_name"], oct1 + 20 * D)
        res, _ = self.run_world(w, StubIndex(lambda *a: False), month="2026-10")
        self.assertEqual(res["tables"]["post|hasan|s1"]["arms"]["vis_on"], {"threads": 0})
        self.assertIn("look-back only", res["months_read"]["2026-10"])
        w.s["posts/trig"].append(dict(id="sealed", subreddit="s", author="z", created_utc=self.m.SEALED[0] + 5,
                                      title="Hasan Piker", selftext="", kw=["hasan.A_name"]))
        with self.assertRaises(self.m.SealedRowError):                     # a sealed row still stops the run
            self.run_world(w, StubIndex(lambda *a: False), month="2026-10")

    def test_a_sealed_row_stops_the_run(self):
        w = World()
        w.post("s", "Hasan Piker clip", ["hasan.A_name"], self.m.SEALED[0] + 10)   # a stray row in a month that is read
        with self.assertRaises(self.m.SealedRowError):
            self.run_world(w, StubIndex(lambda *a: False), month="2026-09")

    def test_test_period_row_stops_the_run_while_locked(self):
        w = World()
        w.post("s", "Hasan Piker clip", ["hasan.A_name"], self.m.TEST_FROM + 10)
        self.assertFalse(self.m.TEST_LOCK_OPEN)
        with self.assertRaises(self.m.TestRowError):
            self.run_world(w, StubIndex(lambda *a: False), month="2026-09")

    def test_lock_needs_a_committed_predictions_file(self):
        import tempfile, subprocess
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(self.m.test_lock_status(d)[0])                              # no file
            os.makedirs(os.path.join(d, "docs")); os.makedirs(os.path.join(d, "scripts", "kwstudy"))
            f = os.path.join(d, self.m.PREDICTIONS_FILE)
            # [review3 S-3, Dec 4 2026] the file must name the running script by its sha256 (it was just "x")
            open(f, "w").write("x " + self.m.script_sha256() + "\n")
            run = lambda *c: subprocess.run(["git", "-C", d, *c], capture_output=True, check=True)
            run("init", "-q"); run("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "0")
            self.assertFalse(self.m.test_lock_status(d)[0])                              # not committed
            run("add", "."); run("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "p")
            self.assertTrue(self.m.test_lock_status(d)[0])
            open(f, "a").write("y")
            self.assertFalse(self.m.test_lock_status(d)[0])                              # dirty

    def test_sealed_folder_refused(self):
        with self.assertRaises(SystemExit):
            self.m.check_base(os.path.join("data", "2026-10", "sealed", "posts"))


class V3CommentUnit(M1Base):
    """[v3] one counted item per thread, so a busy visible thread does not get more chances than an invisible one."""

    def test_one_counted_item_per_thread(self):
        w = World()
        p = w.post("s", "Hasan Piker stream", ["hasan.A_name"], T0 + D)
        cs = [w.comment("s", "hasan clip", ["hasan.bare", "co.context"], T0 + D + k * H, p) for k in (1, 2, 3)]
        w.reply("t1_" + cs[1], "s", "out1", T0 + D + 2 * H + 60)       # outsider reply to a LATER item only
        w.reply("t1_" + cs[0], "s", "reg", T0 + D + H + 60)
        res, _ = self.run_world(w, StubIndex(lambda ah, sub, t: ah.startswith("out")))
        vis = res["tables"]["comment|hasan|s1"]["arms"]["vis_on"]
        self.assertEqual((vis["threads"], vis["items"], vis["threads_with_outsider_reply_n"]), (1, 3, 0))
        self.assertEqual(vis["replies"], 1)

    def test_busy_visible_threads_no_longer_inflate_the_ratio(self):
        w = World()
        out = set()
        for k in range(40):
            t = T0 + D + k * 600
            # visible: 10 trigger comments; the first gets an outsider in half the threads, later ones always do
            p = w.post("s", "Hasan Piker clip", ["hasan.A_name"], t)
            for j in range(10):
                c = w.comment("s", "hasan clip on stream", ["hasan.bare", "co.context"], t + H + j * 60, p)
                if (j == 0 and k % 2 == 0) or j > 0:
                    a = f"v{k}_{j}"
                    out.add(a)
                    w.reply("t1_" + c, "s", a, t + 2 * H + j * 60)
            # invisible: one trigger comment, outsider in half the threads
            q = w.post("s", "a clip", [], t, trig=False)
            c = w.comment("s", "hasanabi clip", ["hasan.A_handle"], t + H, q)
            if k % 2 == 0:
                a = f"i{k}"
                out.add(a)
                w.reply("t1_" + c, "s", a, t + 2 * H)
        res, _ = self.run_world(w, StubIndex(lambda ah, sub, t: ah in out))
        row = res["tables"]["comment|hasan|s1"]
        self.assertAlmostEqual(row["crude_ratio_vis_on_over_inv_on"]["est"], 1.0, places=3)   # was 2.0 before v3
        self.assertAlmostEqual(row["mh_matched"]["rr_mh"], 1.0, places=3)


class V3ThreadSize(M1Base):
    def test_index_thread_size_enters_the_stratum(self):
        w = World()
        big = set()
        for k in range(4):
            p = w.post("s", "Hasan Piker clip", ["hasan.A_name"], T0 + D + k * H)
            w.comment("s", "hasan clip", ["hasan.bare", "co.context"], T0 + D + k * H + 600, p)
            q = w.post("s", "a clip", [], T0 + D + k * H, trig=False)
            w.comment("s", "hasanabi clip", ["hasan.A_handle"], T0 + D + k * H + 600, q)
            big.add("t3_" + p)                       # visible threads big, invisible small: no overlap
        res, _ = self.run_world(w, StubIndex(lambda *a: False, size=lambda th, t: 120 if th in big else 5))
        mh = res["tables"]["comment|hasan|s1"]["mh_matched"]
        self.assertEqual(mh["strata"], 0)
        res2, _ = self.run_world(w, StubIndex(lambda *a: False, size=lambda th, t: 5))
        mh2 = res2["tables"]["comment|hasan|s1"]["mh_matched"]
        self.assertEqual(mh2["strata"], 1)
        self.assertTrue(mh2["thread_size_matching"].startswith("on"))

    def test_size_proxy_is_a_labelled_sensitivity(self):
        w = World()
        for k in range(4):
            p = w.post("s", "Hasan Piker clip", ["hasan.A_name"], T0 + D + k * H, nc=300)
            w.comment("s", "hasan clip", ["hasan.bare", "co.context"], T0 + D + k * H + 600, p)
            q = w.post("s", "a clip", [], T0 + D + k * H, trig=False, nc=3)
            w.comment("s", "hasanabi clip", ["hasan.A_handle"], T0 + D + k * H + 600, q)
        res, _ = self.run_world(w, StubIndex(lambda *a: False))
        row = res["tables"]["comment|hasan|s1"]
        self.assertEqual(row["mh_matched"]["strata"], 1)                 # same sub, depth and age: matched
        self.assertEqual(row["mh_matched_size_proxy"]["strata"], 0)      # different size bins: not matched
        self.assertEqual(row["arms"]["vis_on"]["size_proxy_bins"], {"200+": 4})
        self.assertIn("not available", row["mh_matched"]["thread_size_matching"])
        self.assertNotIn("mh_matched_size_proxy", res["tables"]["post|hasan|s1"])


class V3BotList(M1Base):
    def test_json_list_and_frozen_sha(self):
        m = self.m
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "bots.json")
            with open(f, "w", encoding="utf-8") as fh:
                json.dump({"rule": "x", "accounts": ["ExampleHelperBot", "templ8"]}, fh)
            names, sha = m.load_bot_list(f)
            self.assertEqual(names, {"examplehelperbot", "templ8"})
            self.assertEqual(len(sha), 64)
            self.assertEqual(m.bot_reason("Templ8", names), "utility_bot")
            self.assertIsNone(m.bot_reason("Abbot", names))
            with self.assertRaises(SystemExit):
                m.main(["--month", "2026-09", "--base", "nowhere", "--private-terms", "missing.json",
                        "--utility-bots", f, "--expect-bots-sha256", "0" * 64])
        with self.assertRaises(SystemExit):        # a frozen sha with no file also stops
            m.main(["--month", "2026-09", "--base", "nowhere", "--private-terms", "missing.json",
                    "--utility-bots", "missing-bots.json", "--expect-bots-sha256", "0" * 64])


class V3Pooling(M1Base):
    def test_two_months_pool_into_one_table_and_match_within_sub(self):
        m = self.m
        aug1 = int(datetime.datetime(2026, 8, 1, tzinfo=datetime.timezone.utc).timestamp())
        wa, ws = World(), World()
        wa.n = 1000                                  # distinct ids across months
        for k in range(3):
            p = wa.post("s", "Hasan Piker clip", ["hasan.A_name"], aug1 + D + k * H)     # visible, August
            wa.reply("t3_" + p, "s", "out", aug1 + D + k * H + 600)
            q = ws.post("s", "hasanabi clip", ["hasan.A_handle"], T0 + D + k * H)        # invisible, September
            ws.reply("t3_" + q, "s", "out" if k == 0 else "reg", T0 + D + k * H + 600)
        stub = StubIndex(lambda ah, sub, t: ah == "out")
        res, _ = m.run_months([("2026-08", wa.src, stub), ("2026-09", ws.src, stub)], self.cfg, self.anchors,
                              nboot=200, log=lambda *_: None)
        row = res["tables"]["post|hasan|s1"]
        self.assertEqual(res["months"], ["2026-08", "2026-09"])
        self.assertEqual(row["arms"]["vis_on"]["threads_by_month"], {"2026-08": 3})
        self.assertEqual(row["arms"]["inv_on"]["threads_by_month"], {"2026-09": 3})
        self.assertEqual(row["mh_matched"]["strata"], 1)                 # same sub across months: one stratum
        self.assertAlmostEqual(row["mh_matched"]["rr_mh"], 3.0, places=3)

    def test_months_option_checks(self):
        with self.assertRaises(SystemExit):
            self.m.main(["--months", "2026-08,2026-08", "--private-terms", "missing.json"])
        with self.assertRaises(SystemExit):
            self.m.main(["--months", "2026-08,2026-09", "--base", "x", "--private-terms", "missing.json"])


class StubActivity:
    label = "stub activity (test)"

    def __init__(self, per_sub):
        self.per_sub = per_sub

    def account_days(self, sub, lo, hi):
        return self.per_sub.get(sub, 0)


class V3SimilarSub(M1Base):
    """[v3] design 8.2 (b4d67bb): primary M1b matching across similar subs; same-sub kept as a check."""
    TOP = ({"a": "politics_news", "b": "politics_news", "c": "games"}, "f" * 64, "provisional (test)")

    def world(self, inv_sub, n=40):
        w = World()
        out = set()
        t0 = T0 + 22 * D                              # Sep 23: window W3 (Sep 22), look-back Aug 25-Sep 21
        for k in range(n):
            t = t0 + k * 60
            p = w.post("a", "Hasan Piker clip", ["hasan.A_name"], t)
            if k % 2 == 0:
                out.add(f"v{k}")
                w.reply("t3_" + p, "a", f"v{k}", t + 600)
            q = w.post(inv_sub, "hasanabi clip", ["hasan.A_handle"], t)
            if k % 4 == 0:
                out.add(f"i{k}")
                w.reply("t3_" + q, inv_sub, f"i{k}", t + 600)
        return w, out

    def run2(self, w, out, activity=None, topics=None):
        aug = World()
        aug.n = 10 ** 6
        return self.m.run_months([("2026-08", aug.src, StubIndex(lambda *a: False)),
                                  ("2026-09", w.src, StubIndex(lambda ah, sub, t: ah in out))],
                                 self.cfg, self.anchors, nboot=200, log=lambda *_: None,
                                 activity=activity, topics=topics)

    def test_similar_subs_match_where_same_sub_cannot(self):
        w, out = self.world("b")
        res, _ = self.run2(w, out, StubActivity({"a": 5000, "b": 6000}), self.TOP)
        row = res["tables"]["post|hasan|s1"]
        self.assertEqual(row["mh_matched"]["strata"], 0)                       # different subs: no same-sub group
        sim = row["mh_similar_sub"]
        self.assertEqual(sim["strata"], 1)
        self.assertAlmostEqual(sim["rr_mh"], 2.0, places=3)
        self.assertEqual((sim["vis_threads"], sim["inv_threads"]), (40, 40))  # visible arm not sampled down
        self.assertEqual(sim["minimum"], {"vis": 300, "inv": 150})
        self.assertIn("PRIMARY", sim["note"])
        self.assertIn("provisional (test)", sim["note"])
        self.assertEqual(res["matching"]["primary"], "mh_similar_sub")
        self.assertEqual(set(sim["by_topic_group"]), {"politics_news"})
        self.assertTrue(row["mh_matched"]["note"].startswith("same-sub check"))

    def test_different_topic_or_band_is_not_matched(self):
        w, out = self.world("c")
        res, _ = self.run2(w, out, StubActivity({"a": 5000, "c": 6000}), self.TOP)
        self.assertEqual(res["tables"]["post|hasan|s1"]["mh_similar_sub"]["strata"], 0)
        w, out = self.world("b")
        res, _ = self.run2(w, out, StubActivity({"a": 5000, "b": 60000}), self.TOP)
        self.assertEqual(res["tables"]["post|hasan|s1"]["mh_similar_sub"]["strata"], 0)

    def test_mentions_set_the_bin(self):
        # 200 tier-A posts in sub a in the look-back: 40 per 1,000 account-days, frequent; sub b stays rare
        w, out = self.world("b")
        for k in range(200):
            w.post("a", "Hasan Piker news", ["hasan.A_name"], T0 + 5 * D + k * 60)
        res, _ = self.run2(w, out, StubActivity({"a": 5000, "b": 6000}), self.TOP)
        self.assertEqual(res["tables"]["post|hasan|s1"]["mh_similar_sub"]["strata"], 0)

    def test_look_back_outside_read_months_is_not_placed(self):
        w, out = self.world("b")
        res, _ = self.run_world(w, StubIndex(lambda ah, sub, t: ah in out),
                                activity=StubActivity({"a": 5000, "b": 6000}), topics=self.TOP)
        sim = res["tables"]["post|hasan|s1"]["mh_similar_sub"]
        self.assertEqual(sim["strata"], 0)
        self.assertEqual(sim["threads_not_placed"], [40, 40])
        self.assertIn("mention look-back outside the read months", res["matching"]["threads_not_placed_reasons"])

    def test_without_topics_similar_sub_is_not_available(self):
        w, out = self.world("b")
        res, _ = self.run2(w, out, StubActivity({"a": 5000, "b": 6000}), None)
        self.assertIn("not available", res["tables"]["post|hasan|s1"]["mh_similar_sub"]["note"])
        self.assertTrue(res["matching"]["primary"].startswith("NONE"))

    def test_same_sub_check_rules(self):
        # same sub for both arms: the check is available (40 >= 30) and agrees, so no low-confidence flag
        w, out = self.world("a")
        res, _ = self.run2(w, out, StubActivity({"a": 5000}), self.TOP)
        row = res["tables"]["post|hasan|s1"]
        self.assertEqual(row["mh_matched"]["check_status"], "available")
        self.assertIs(row["mh_similar_sub"]["low_confidence_same_sub_interval_excludes_estimate"], False)
        w, out = self.world("a", n=20)
        res, _ = self.run2(w, out, StubActivity({"a": 5000}), self.TOP)
        row = res["tables"]["post|hasan|s1"]
        self.assertIn("not available", row["mh_matched"]["check_status"])
        self.assertIsNone(row["mh_similar_sub"]["low_confidence_same_sub_interval_excludes_estimate"])

    def ne2_world(self, reg_inv_every, n=40):
        """Same sub for both arms. Outsiders: visible 1 in 2, invisible 1 in 4 (outsider RR 2). Regulars: every
        visible thread, invisible every reg_inv_every-th thread."""
        w, out = World(), set()
        t0 = T0 + 22 * D
        for k in range(n):
            t = t0 + k * 60
            p = w.post("a", "Hasan Piker clip", ["hasan.A_name"], t)
            q = w.post("a", "hasanabi clip", ["hasan.A_handle"], t)
            w.reply("t3_" + p, "a", f"rv{k}", t + 300)
            if k % reg_inv_every == 0:
                w.reply("t3_" + q, "a", f"ri{k}", t + 300)
            if k % 2 == 0:
                out.add(f"v{k}"); w.reply("t3_" + p, "a", f"v{k}", t + 600)
            if k % 4 == 0:
                out.add(f"i{k}"); w.reply("t3_" + q, "a", f"i{k}", t + 600)
        return w, out

    def test_ne2_regulars_control(self):
        # regulars unaffected by spelling: outsider RR 2, regular RR 1, ratio 2
        w, out = self.ne2_world(1)
        res, _ = self.run2(w, out, StubActivity({"a": 5000}), self.TOP)
        ne = res["tables"]["post|hasan|s1"]["ne2_regulars"]
        self.assertEqual(ne["declared"]["arm"], "inv_accidental")
        arm = ne["arms"]["inv_accidental"]
        self.assertEqual(arm["headline_level"], "same_sub")
        lv = arm["levels"]["same_sub"]
        self.assertAlmostEqual(lv["outsiders"]["rr_mh"], 2.0, places=3)
        self.assertAlmostEqual(lv["regulars"]["rr_mh"], 1.0, places=3)
        self.assertAlmostEqual(lv["outsider_rr_over_regular_rr"]["est"], 2.0, places=3)
        self.assertEqual(res["ne2_headline"]["value"], arm)
        self.assertNotIn("ne2_regulars", res["tables"]["comment|hasan|s1"])        # post unit only
        # regulars hit as hard as outsiders (1 in 2): the spelling costs both alike, ratio 1
        w, out = self.ne2_world(2)
        res, _ = self.run2(w, out, StubActivity({"a": 5000}), self.TOP)
        lv = res["tables"]["post|hasan|s1"]["ne2_regulars"]["arms"]["inv_accidental"]["levels"]["same_sub"]
        self.assertAlmostEqual(lv["outsider_rr_over_regular_rr"]["est"], 1.0, places=3)

    def test_name_checked_arms(self):
        """Dec 3 2026: tier C posts join the arms only when the name check says they are about the person."""
        w, out, nc = World(), set(), {}
        t0 = T0 + 22 * D
        for k in range(40):
            t = t0 + k * 60
            p = w.post("a", "hasan on youtube today", ["hasan.bare", "co.context"], t)       # tier C, visible
            q = w.post("a", "hassan on youtube today", ["hasan.bare", "co.context"], t)      # tier C, misspelled
            x = w.post("a", "my cousin hassan on youtube", ["hasan.bare", "co.context"], t)  # another Hassan
            nc["t3_" + p] = nc["t3_" + q] = "hasan"
            for th in (p, q, x):
                w.reply("t3_" + th, "a", f"r{th}", t + 300)
            if k % 2 == 0:
                out.add(f"v{k}"); w.reply("t3_" + p, "a", f"v{k}", t + 600)
            if k % 4 == 0:
                out.add(f"i{k}"); w.reply("t3_" + q, "a", f"i{k}", t + 600)
            out.add(f"x{k}"); w.reply("t3_" + x, "a", f"x{k}", t + 600)                      # must not count
        aug = World(); aug.n = 10 ** 6
        res, _ = self.m.run_months([("2026-08", aug.src, StubIndex(lambda *a: False)),
                                    ("2026-09", w.src, StubIndex(lambda ah, sub, t: ah in out))],
                                   self.cfg, self.anchors, nboot=200, log=lambda *_: None,
                                   activity=StubActivity({"a": 5000}), topics=self.TOP, name_check=nc)
        row = res["tables"]["post|hasan|s1"]
        lv = row["name_checked"]["arms"]["inv_N_accidental"]["levels"]["same_sub"]
        self.assertEqual((lv["matched_inv_threads"], lv["matched_vis_threads"]), (40, 40))
        self.assertAlmostEqual(lv["outsiders"]["rr_mh"], 2.0, places=3)
        self.assertEqual(row["tier_a_only"]["arms"]["inv_A_accidental"], {"note": "an arm is empty"})
        res2, _ = self.run2(w, out, StubActivity({"a": 5000}), self.TOP)                     # no name check given
        self.assertNotIn("name_checked", res2["tables"]["post|hasan|s1"])

    def test_comment_strict_block(self):
        """Dec 3 2026: tier A comments in threads whose post does not name the person, against accidental spellings."""
        w, out = World(), set()
        t0 = T0 + 22 * D
        for k in range(40):
            t = t0 + k * 600
            p = w.post("a", "weekend thread", [], t, trig=False)
            q = w.post("a", "weekend thread", [], t, trig=False)
            cv = w.comment("a", "Hasan Piker said this", ["hasan.A_name"], t + 60, p)
            ci = w.comment("a", "hasanabi said this", ["hasan.A_handle"], t + 60, q)
            w.reply("t1_" + cv, "a", f"rv{k}", t + 300, link="t3_" + p)
            w.reply("t1_" + ci, "a", f"ri{k}", t + 300, link="t3_" + q)
            if k % 2 == 0:
                out.add(f"v{k}"); w.reply("t1_" + cv, "a", f"v{k}", t + 400, link="t3_" + p)
            if k % 4 == 0:
                out.add(f"i{k}"); w.reply("t1_" + ci, "a", f"i{k}", t + 400, link="t3_" + q)
        res, _ = self.run2(w, out, StubActivity({"a": 5000}), self.TOP)
        blk = res["tables"]["comment|hasan|s1"]["tier_a_only"]
        self.assertEqual(blk["post_named_thread"]["arms"]["inv_A_accidental"], {"note": "an arm is empty"})
        arm = blk["comment_only_thread"]["arms"]["inv_A_accidental"]
        lv = arm["levels"]["same_sub"]
        self.assertEqual((lv["matched_inv_threads"], lv["matched_vis_threads"]), (40, 40))
        self.assertAlmostEqual(lv["outsiders"]["rr_mh"], 2.0, places=3)
        self.assertAlmostEqual(lv["regulars"]["rr_mh"], 1.0, places=3)

    def test_ne2_small_arm_is_counts_only(self):
        w, out = self.ne2_world(1, n=20)
        res, _ = self.run2(w, out, StubActivity({"a": 5000}), self.TOP)
        arm = res["tables"]["post|hasan|s1"]["ne2_regulars"]["arms"]["inv_accidental"]
        self.assertEqual(arm["headline_level"], "none: counts only")
        self.assertNotIn("outsider_rr_over_regular_rr", arm["levels"]["same_sub"])
        self.assertEqual(arm["levels"]["same_sub"]["matched_inv_threads"], 20)

    def ne1_worlds(self):
        """Hasan posts in sub a around Jul 5 2026, 4 visible + 4 invisible a day. Every thread gets a regular reply.
        Outsiders: visible 1 in 2 always; invisible 1 in 2 before, 1 in 4 after (outsider after/before 2, regular 1).
        Replies come 3 days after the post, so June 28-30 posts have theirs in July (the 'next' source only)."""
        E = self.m.NE1_EVENT
        jul1 = int(datetime.datetime(2026, 7, 1, tzinfo=datetime.timezone.utc).timestamp())
        jun, jul, nxt, out = World(), World(), World(), set()
        jul.n, nxt.n = 10 ** 6, 2 * 10 ** 6
        c = 0
        for k in list(range(-15, -1)) + list(range(1, 15)):
            for j in range(4):
                t = E + k * D + 8 * H + j * 60
                w = jun if t < jul1 else jul
                for kind, title in (("v", "Hasan Piker clip"), ("i", "hasanabi clip")):
                    p = w.post("a", title, ["hasan.A_name" if kind == "v" else "hasan.A_handle"], t)
                    tr = t + 3 * D
                    rw = nxt if (w is jun and tr >= jul1) else w
                    rw.reply("t3_" + p, "a", f"r{kind}{c}", tr)
                    if (kind == "v" and c % 2 == 0) or (kind == "i" and c % (2 if k < 0 else 4) == 0):
                        out.add(f"o{kind}{c}"); rw.reply("t3_" + p, "a", f"o{kind}{c}", tr + 60)
                c += 1
        return jun, jul, nxt, out

    def run_ne1(self, with_next):
        jun, jul, nxt, out = self.ne1_worlds()
        ix = lambda: StubIndex(lambda ah, sub, t: ah in out)
        return self.m.run_months([("2026-06", jun.src, ix()), ("2026-07", jul.src, ix())], self.cfg, self.anchors,
                                 nboot=200, log=lambda *_: None,
                                 next_replies={"2026-06": nxt.src} if with_next else None)

    def test_ne1_before_after(self):
        res, _ = self.run_ne1(True)
        ne = res["tables"]["post|hasan|feud8"]["ne1"]
        self.assertEqual(ne["inv_threads_matched"], {"before": 56, "after": 56})
        self.assertAlmostEqual(ne["outsider_after_over_before"], 2.0, places=3)
        self.assertAlmostEqual(ne["regular_after_over_before"], 1.0, places=3)
        self.assertAlmostEqual(ne["outsider_over_regular"], 2.0, places=3)
        self.assertIn("outsider_over_regular", ne["ci_subcluster"])
        self.assertEqual(res["ne1_headline"]["value"], ne)
        self.assertEqual(ne["weekly"]["-1"]["inv"]["threads"], 24)        # Jun 28 - Jul 3 (Jul 4 dropped)
        self.assertNotIn("ne1", res["tables"]["post|hasan|s1"])

    def test_ne1_without_july_replies_is_counts_only(self):
        # without the next month's replies, June posts after Jun 23 UTC have no outcome window and are left out
        res, _ = self.run_ne1(False)
        ne = res["tables"]["post|hasan|feud8"]["ne1"]
        self.assertEqual(ne["inv_threads_matched"]["before"], 28)          # Jun 20-23 + Jul 1-3
        self.assertIn("counts only", ne["note"])
        self.assertNotIn("outsider_over_regular", ne)

    def test_helpers(self):
        m = self.m
        ts = lambda *a: int(datetime.datetime(*a, tzinfo=datetime.timezone.utc).timestamp())
        self.assertEqual(m.window_start(ts(2026, 9, 23)), ts(2026, 9, 22))
        self.assertEqual(m.window_start(ts(2026, 6, 30, 5)), ts(2026, 6, 30))
        self.assertEqual([m.activity_band(x) for x in (999, 1000, 9999, 10000, 99999, 100000, None)],
                         ["<1k", "1k-10k", "1k-10k", "10k-100k", "10k-100k", "100k+", None])
        self.assertEqual(m.mention_bin(2, 500), "rare")
        self.assertEqual(m.mention_bin(0, 50000), "rare")
        self.assertEqual(m.mention_bin(50, 50000), "occasional")
        self.assertEqual(m.mention_bin(500, 50000), "frequent")
        self.assertIsNone(m.mention_bin(3, None))

    def test_topic_table_loading_and_sha(self):
        m = self.m
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "t.json")
            with open(f, "w", encoding="utf-8") as fh:
                json.dump({"status": "provisional", "groups": {"Politics": "politics_news"}}, fh)
            g, sha, st = m.load_topics(f)
            self.assertEqual((g, st, len(sha)), ({"politics": "politics_news"}, "provisional", 64))
            with self.assertRaises(SystemExit):
                m.main(["--month", "2026-09", "--base", "nowhere", "--private-terms", "missing.json",
                        "--topic-groups", f, "--expect-topics-sha256", "0" * 64])
            with open(f, "w", encoding="utf-8") as fh:
                json.dump({"groups": {"x": "cooking"}}, fh)
            with self.assertRaises(SystemExit):
                m.load_topics(f)


class V3ArgonReview(M1Base):
    """[v3] fixes from the Argon review (public 6167df7): 1.2, 1.3, 4.3."""

    def test_tier_b_two_primary_bare_names(self):
        m = self.m
        self.assertEqual(m.tier("hasan", ["hasan.bare", "destiny.bare"]), "B")
        self.assertEqual(m.tier("destiny", ["hasan.bare", "destiny.bare"]), "B")
        self.assertEqual(m.tier("destiny", ["hasan.bare", "destiny.bare", "destiny.x_game"]), "X")
        self.assertEqual(m.tier("hasan", ["hasan.bare", "destiny.bare", "destiny.x_game"]), "D")
        self.assertEqual(m.tier("hasan", ["hasan.bare", "destiny.A_dgg"]), "D")       # B needs both bare names
        self.assertEqual(m.tier("ethan", ["ethan.bare", "hasan.bare"]), "D")          # only the two primaries

    def test_tier_b_items_are_on_topic(self):
        w = World()
        p = w.post("s", "hasan vs destiny tonight", ["hasan.bare", "destiny.bare"], T0 + D)
        res, _ = self.run_world(w, StubIndex(lambda *a: False))
        self.assertEqual(res["tables"]["post|hasan|s1"]["arms"]["vis_on"]["threads"], 1)

    def test_bare_name_under_a_tier_b_parent_is_c(self):
        w = World()
        p = w.post("s", "a thread", [], T0 + D, trig=False)
        c1 = w.comment("s", "hasan and destiny both said it", ["hasan.bare", "destiny.bare"], T0 + D + H, p)
        w.comment("s", "hasan was right", ["hasan.bare"], T0 + D + 2 * H, p, parent="t1_" + c1)
        res, _ = self.run_world(w, StubIndex(lambda *a: False))
        self.assertEqual(res["item_classes"].get("comment|hasan|visible|C"), 1)
        self.assertEqual(res["item_classes"].get("comment|hasan|visible|B"), 1)

    def test_context_parent_without_a_classifiable_form_still_upgrades(self):
        w = World()
        p = w.post("s", "a thread", [], T0 + D, trig=False)
        # the parent's A tag comes from a link only: URL text is removed, so it has no form and no arm
        c1 = w.comment("s", "see https://example.com/hasanabi", ["hasan.A_handle"], T0 + D + H, p)
        w.comment("s", "hasan was right", ["hasan.bare"], T0 + D + 2 * H, p, parent="t1_" + c1)
        res, _ = self.run_world(w, StubIndex(lambda *a: False))
        self.assertEqual(res["item_classes"].get("comment|hasan|visible|C"), 1)

    def test_classify_scans_every_token(self):
        c = self.cfg["hasan"]
        self.assertEqual(self.m.classify(c, "hasanabi said hasan"), ("visible", {"glued"}))
        self.assertEqual(self.m.classify(c, "hasan said hasanabi"), ("visible", {"glued"}))
        # an untested form keeps the item out of the invisible arm, on purpose (it might be findable)
        self.assertEqual(self.m.classify(c, "hasans and hasanabi")[0], "ambiguous")

    def test_account_mentions_stay_out_of_the_forms_file(self):
        w = World()
        w.post("s", "ask u/hasanfan123 about hasanabi", ["hasan.A_handle"], T0 + D)
        res, forms = self.run_world(w, StubIndex(lambda *a: False))
        f = json.dumps(self.m.forms_table(forms))
        self.assertIn("hasanabi", f)
        self.assertNotIn("hasanfan123", f)


if __name__ == "__main__":
    unittest.main()
