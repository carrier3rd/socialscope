"""scripts/kwstudy/pote_measures.py (design 9.5: TS1, RS1, P1), on synthetic in-memory rows only."""
import datetime
import importlib.util
import os
import tempfile
import unittest

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "scripts", "kwstudy", "pote_measures.py")

T0 = int(datetime.datetime(2026, 9, 1, tzinfo=datetime.timezone.utc).timestamp())
D, H = 86400, 3600


def load_pm():
    sp = importlib.util.spec_from_file_location("pote_measures_under_test", PATH)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


class World:
    def __init__(self):
        self.s = {k: [] for k in ("posts/trig", "posts/threads", "comments/trig", "comments/parents", "comments/replies")}
        self.n = 0

    def nid(self):
        self.n += 1
        return f"x{self.n}"

    def post(self, sub, title, tags, t, author=None):
        i = self.nid()
        self.s["posts/trig"].append(dict(id=i, subreddit=sub, author=author or "op" + i, created_utc=t, title=title,
                                         selftext="", kw=tags))
        return i

    def reply(self, parent_full, sub, author, t, body=None):
        row = dict(id=self.nid(), subreddit=sub, author=author, created_utc=t, parent_id=parent_full)
        if body is None:
            row["full"] = 0
        else:
            row.update(body=body, full=1)
        self.s["comments/replies"].append(row)

    def src(self, stream):
        return iter(self.s[stream])


class StubIndex:
    label = "stub index (test)"
    coverage_biased = False

    def __init__(self, fn=lambda ah, sub, t: str(ah).startswith("new")):
        self.fn = fn

    def author_hash(self, a):
        return a

    def new_to_sub(self, ah, sub, t):
        return self.fn(ah, sub, t)


@unittest.skipIf(np is None, "numpy not installed")
class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pm = load_pm()
        cls.m1 = cls.pm.m1
        cls.cfg, cls.anchors, _ = cls.m1.load_config(None)


class TestTS1Stats(Base):
    def test_six_statistics_by_hand(self):
        reps = [(60, False), (120, True), (180, False), (240, True), (1000, None)]
        st = self.pm.ts1_stats(0, reps)
        self.assertEqual(st["n_replies"], 5)
        self.assertEqual(st["delay_median"], 180)
        self.assertEqual(st["delay_iqr"], 240 - 120)
        self.assertEqual(st["gap_median"], 60)
        self.assertEqual(st["gap_min"], 60)
        self.assertAlmostEqual(st["gap_share_under_600s"], 0.75)
        g = np.array([60, 60, 60, 760.0])
        self.assertAlmostEqual(st["burstiness"], (g.std() - g.mean()) / (g.std() + g.mean()))
        self.assertEqual(st["outsider_delay_median"], 180)       # outsiders at 120 and 240
        self.assertEqual(st["outsider_delay_iqr"], 60)

    def test_fewer_than_five_is_ineligible(self):
        self.assertIsNone(self.pm.ts1_stats(0, [(i, False) for i in range(1, 5)]))

    def test_outsider_stats_need_two_outsiders(self):
        st = self.pm.ts1_stats(0, [(i * 10, i == 1) for i in range(1, 7)])
        self.assertIsNone(st["outsider_delay_median"])
        self.assertEqual(st["n_outsider"], 1)

    def test_burstiness_edges(self):
        self.assertAlmostEqual(self.pm.burstiness([5, 5, 5, 5]), -1.0)
        self.assertIsNone(self.pm.burstiness([0, 0, 0]))
        self.assertGreater(self.pm.burstiness([1, 1, 1, 1, 1000]), 0.3)


class TestExceedance(Base):
    def test_all_greater_is_one(self):
        a = [(("s1", 1), "s1", 10 + i) for i in range(5)] + [(("s2", 1), "s2", 10 + i) for i in range(5)]
        b = [(("s1", 1), "s1", i) for i in range(5)] + [(("s2", 1), "s2", i) for i in range(5)]
        r = self.pm.matched_exceedance(a, b, nboot=200)
        self.assertEqual(r["p_a_exceeds_b"], 1.0)
        self.assertEqual(r["ci95_subs"], [1.0, 1.0])

    def test_ties_count_half_and_unmatched_groups_ignored(self):
        a = [(("s1",), "s1", 3)] * 4 + [(("s9",), "s9", 100)]          # s9 has no b thread: ignored
        b = [(("s1",), "s1", 3)] * 2
        r = self.pm.matched_exceedance(a, b, nboot=50)
        self.assertEqual(r["p_a_exceeds_b"], 0.5)
        self.assertEqual(r["groups"], 1)
        self.assertEqual(r["a_threads_matched"], 4)

    def test_group_weights(self):
        # g1: n1=1, n0=1, p=1 (w=0.5); g2: n1=2, n0=2, p=0 (w=1) -> (0.5*1 + 1*0) / 1.5
        a = [("g1", "s1", 5), ("g2", "s2", 0), ("g2", "s2", 0)]
        b = [("g1", "s1", 1), ("g2", "s2", 9), ("g2", "s2", 9)]
        r = self.pm.matched_exceedance(a, b, nboot=0)
        self.assertAlmostEqual(r["p_a_exceeds_b"], round(0.5 / 1.5, 4))

    def test_bootstrap_matches_estimate_when_one_sub(self):
        a = [("g", "s", v) for v in (1, 2, 3)]
        b = [("g", "s", v) for v in (2, 2)]
        r = self.pm.matched_exceedance(a, b, nboot=100)
        self.assertEqual(r["ci95_subs"][0], r["p_a_exceeds_b"])
        self.assertEqual(r["ci95_subs"][1], r["p_a_exceeds_b"])

    def test_compare_counts_only_below_minimum(self):
        th = [dict(gkey="g", sub="s", x=1.0)] * 29
        out = self.pm.compare(th, th * 2, ["x"], "t", 10)
        self.assertIn("counts only", out["note"])
        self.assertNotIn("x", out)

    def test_minimum_applies_after_matching(self):
        a = [dict(gkey=("s", k), sub="s", x=1.0) for k in range(40)]
        b = [dict(gkey=("s", k), sub="s", x=0.0) for k in range(10)] +             [dict(gkey=("t", k), sub="t", x=0.0) for k in range(30)]          # 30 b threads have no a partner
        out = self.pm.compare(a, b, ["x"], "t", 10)
        self.assertIn("counts only", out["x"]["note"])
        self.assertEqual(out["x"]["b_threads_matched"], 10)
        self.assertNotIn("p_a_exceeds_b", out["x"])


class TestCleaning(Base):
    def test_quotes_links_markup_and_names(self):
        c = self.pm.Cleaner(self.cfg, self.anchors)
        txt = ("> quoted line about hasan\n**Hasan Piker** said [this](https://x.com/a) on hasanabi stream, "
               "see https://example.com &amp; Ludwig too, also xQc_fan")
        out = c.clean(txt)
        self.assertNotIn("quoted", out)
        self.assertNotIn("http", out)
        self.assertNotIn("*", out)
        for nm in ("hasan", "piker", "ludwig", "hasanabi"):
            self.assertNotIn(nm, out.lower())
        self.assertIn("this", out)                       # link text kept, url gone
        self.assertIn("NAME", out)

    def test_word_count(self):
        self.assertEqual(self.pm.n_words("NAME is a - very good : person"), 6)


class TestSimilarity(Base):
    def test_sim_stats(self):
        st = self.pm.sim_stats([0.1, 0.2, 0.9, 0.95])
        self.assertAlmostEqual(st["sim_share_above_cut"], 0.5)
        self.assertAlmostEqual(st["sim_median"], 0.55)

    def test_pair_sims_and_group_medians(self):
        E = np.array([[1, 0], [1, 0], [0, 1], [0, 1.0]])
        self.assertEqual(sorted(self.pm.pair_sims(E).tolist()), [0, 0, 0, 0, 1, 1])
        o, r = self.pm.group_pair_medians(E, [True, True, False, False])
        self.assertEqual((o, r), (1.0, 1.0))
        self.assertIsNone(self.pm.group_pair_medians(E, [True, False, False, False]))

    def test_sub_baseline_uses_different_threads(self):
        vec = {"a1": np.array([1.0, 0]), "a2": np.array([1.0, 0]), "b1": np.array([0, 1.0]), "b2": np.array([0, 1.0])}
        st = self.pm.sub_baseline([["a1", "a2"], ["b1", "b2"]], vec.__getitem__, self.pm.rng_for("t"), 300)
        self.assertEqual(st["sim_median"], 0.0)         # only cross-thread pairs, which are orthogonal
        self.assertIsNone(self.pm.sub_baseline([["a1", "a2"]], vec.__getitem__, self.pm.rng_for("t")))


def build_world(nthreads=40):
    """Visible threads: 6 replies bunched 30 s apart, outsiders, identical long texts. Invisible threads (glued
    handle): 6 replies an hour apart, regulars, varied texts. Spread over 4 non-feud subs."""
    w = World()
    subs = ["newsa", "newsb", "newsc", "newsd"]
    for k in range(nthreads):
        sub = subs[k % 4]
        t = T0 + D + k * 1800
        p = w.post(sub, "Hasan Piker stream today", ["hasan.A_name", "hasan.bare"], t)
        for j in range(6):
            w.reply("t3_" + p, sub, f"new{k}_{j}", t + 600 + 30 * j,
                    body="the same long talking point about the stream and the dog again and again")
        p = w.post(sub, "hasanabi stream today", ["hasan.A_handle"], t + 60)
        for j in range(6):
            w.reply("t3_" + p, sub, f"reg{k}_{j}", t + 60 + 3600 * (j + 1),
                    body=f"reply number {j} in thread {k} talks about {'cats dogs birds fish trees'.split()[j % 5]} "
                         f"and other things entirely")
    return w


class FakeEmb:
    """Deterministic bag-of-words embedding (no model download in tests)."""

    def __init__(self, texts):
        vocab = sorted({w for t in texts.values() for w in t.lower().split()})
        ix = {v: k for k, v in enumerate(vocab)}
        self.vecs = {}
        for k, t in texts.items():
            v = np.zeros(len(vocab))
            for wd in t.lower().split():
                v[ix[wd]] += 1
            self.vecs[k] = v / np.linalg.norm(v)


class TestEndToEnd(Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.w = build_world()
        cls.D = cls.pm.load([("2026-09", cls.w.src, StubIndex())], cls.cfg, botlist=set(), log=lambda *a: None)

    def test_arms(self):
        arms, _ = self.pm.arms_for(self.D, ["hasan"], "post")
        self.assertEqual(len(arms["vis_on"]), 40)
        self.assertEqual(len(arms["inv_on"]), 40)

    def test_ts1_tables(self):
        res = self.pm.ts1_tables(self.D, nboot=100, log=lambda *a: None)
        row = res["ts1|post|hasan"]
        self.assertEqual(row["arms"]["vis_on"]["eligible_share"], 1.0)
        cmp_ = row["vis_on_vs_inv_on"]
        self.assertEqual(cmp_["gap_median"]["p_a_exceeds_b"], 0.0)          # visible gaps are shorter
        self.assertEqual(cmp_["gap_share_under_600s"]["p_a_exceeds_b"], 1.0)
        self.assertIsNotNone(cmp_["gap_median"]["ci95_subs"])
        # outsider-only delays: visible threads have 6 outsiders, invisible none
        self.assertEqual(row["arms"]["vis_on"]["eligible_threads_with_outsider_stats"], 40)
        self.assertEqual(row["arms"]["inv_on"]["eligible_threads_with_outsider_stats"], 0)
        # placebo pool is empty: counts only
        self.assertIn("note", row["vis_on_target_vs_placebo_pool"])

    def test_ts1_keeps_id_only_rows_and_drops_bots_and_self(self):
        w = World()
        p = w.post("newsa", "Hasan Piker", ["hasan.A_name", "hasan.bare"], T0 + D, author="op")
        for j in range(4):
            w.reply("t3_" + p, "newsa", f"r{j}", T0 + D + 100 * (j + 1))       # id-only rows
        w.reply("t3_" + p, "newsa", "AutoModerator", T0 + D + 1, body="rules")
        w.reply("t3_" + p, "newsa", "op", T0 + D + 2, body="self reply")
        D_ = self.pm.load([("2026-09", w.src, StubIndex())], self.cfg, botlist=set(), log=lambda *a: None)
        key = "t3_" + p
        self.assertEqual(len(D_.replies[key]), 4)
        w.reply("t3_" + p, "newsa", "[deleted]", T0 + D + 900, body="[deleted]")   # kept for timing
        D_ = self.pm.load([("2026-09", w.src, StubIndex())], self.cfg, botlist=set(), log=lambda *a: None)
        self.assertEqual(len(D_.replies[key]), 5)
        self.assertIsNone([r for r in D_.replies[key] if r["why"] == "deleted"][0]["out"])

    def test_rs1(self):
        cl = self.pm.Cleaner(self.cfg, self.anchors)
        sel, texts, cov = self.pm.rs1_select(self.D, cl, log=lambda *a: None)
        self.assertEqual(cov[("post", "hasan", "vis_on")]["eligible_threads"], 40)
        fe = FakeEmb(texts)
        rec = self.pm.rs1_thread_records(self.D, sel, fe.vecs.__getitem__)
        base = self.pm.rs1_add_baselines(rec, sel, fe.vecs.__getitem__, self.D)
        self.assertEqual(set(base), {"newsa", "newsb", "newsc", "newsd"})
        res = self.pm.rs1_tables(self.D, sel, rec, cov, nboot=100, log=lambda *a: None)
        row = res["rs1|post|hasan"]
        self.assertEqual(row["vis_on_vs_inv_on"]["sim_median"]["p_a_exceeds_b"], 1.0)
        self.assertEqual(row["vis_on_vs_inv_on"]["diff_sim_median"]["p_a_exceeds_b"], 1.0)
        self.assertEqual(row["arms"]["vis_on"]["share_of_direct_replies_with_usable_text"], 1.0)
        self.assertEqual(row["arms"]["vis_on"]["distributions"]["sim_share_above_cut"]["p50"], 1.0)

    def test_rs1_eligibility_rules(self):
        w = World()
        p = w.post("newsa", "Hasan Piker", ["hasan.A_name", "hasan.bare"], T0 + D)
        long = "this reply has enough words to be scored by the measure here"
        for j in range(4):
            w.reply("t3_" + p, "newsa", f"a{j}", T0 + D + 10 * (j + 1), body=long + f" {j}")
        w.reply("t3_" + p, "newsa", "a0", T0 + D + 100, body=long + " again")         # second reply of a0
        w.reply("t3_" + p, "newsa", "a5", T0 + D + 110, body="too short")
        w.reply("t3_" + p, "newsa", "a6", T0 + D + 120)                              # id-only
        w.reply("t3_" + p, "newsa", "a7", T0 + D + 130, body="[removed]")
        D_ = self.pm.load([("2026-09", w.src, StubIndex())], self.cfg, botlist=set(), log=lambda *a: None)
        sel, texts, cov = self.pm.rs1_select(D_, self.pm.Cleaner(self.cfg, self.anchors), log=lambda *a: None)
        c = cov[("post", "hasan", "vis_on")]
        self.assertEqual(sel, {})                        # only 4 usable accounts
        self.assertEqual(c["usable"], 4)
        self.assertEqual(c["not_first_reply_of_account"], 1)
        self.assertEqual(c["under_8_words"], 1)
        self.assertEqual(c["no_text_id_only_row"], 1)
        self.assertEqual(c["removed_or_deleted"], 1)

    def test_rs1_cap_at_50(self):
        w = World()
        p = w.post("newsa", "Hasan Piker", ["hasan.A_name", "hasan.bare"], T0 + D)
        for j in range(70):
            w.reply("t3_" + p, "newsa", f"a{j}", T0 + D + j + 1, body=f"reply {j} has enough words to be scored here ok")
        D_ = self.pm.load([("2026-09", w.src, StubIndex())], self.cfg, botlist=set(), log=lambda *a: None)
        sel, _, _ = self.pm.rs1_select(D_, self.pm.Cleaner(self.cfg, self.anchors), log=lambda *a: None)
        self.assertEqual(len(sel["t3_" + p]), 50)
        sel2, _, _ = self.pm.rs1_select(D_, self.pm.Cleaner(self.cfg, self.anchors), log=lambda *a: None)
        self.assertEqual(sel, sel2)                      # frozen seed


def p1_world(n_posters=40, target_rate=1.0, ctrl_rate=0.5, placebo_rate=0.5, extra=0):
    """Post rows as the kwp1 pass writes them (ah already an int here) and top-level comments."""
    posts, comments = [], []
    n = 0
    t = T0 + 2 * D

    def add(poster, sub, kind, outsider, k):
        nonlocal n
        n += 1
        pid = f"p{n}"
        if kind == "target":
            kw, vis = ["hasan.A_name", "hasan.bare"], ["hasan"]
        elif kind == "placebo":
            kw, vis = ["xqc.A"], ["xqc"]
        else:
            kw, vis = [], []
        posts.append(dict(id=pid, created_utc=t + k * 600, subreddit=sub, ah=poster, kw=kw, vis=vis))
        comments.append(dict(created_utc=t + k * 600 + 60, subreddit=sub, link_id="t3_" + pid,
                             ah=("new" if outsider else "reg") + pid))
    for i in range(n_posters):
        for k in range(3 + extra):
            add(f"tp{i}", f"sub{i % 7}", "target", k < round(target_rate * (3 + extra)), k)
        for k in range(4):
            add(f"tp{i}", f"sub{i % 7}", "control", k < round(ctrl_rate * 4), 10 + k)
        for k in range(4):
            add(f"pp{i}", f"sub{i % 7}", "placebo", k < round(placebo_rate * 4), k)
        for k in range(4):
            add(f"pp{i}", f"sub{i % 7}", "control", k < round(ctrl_rate * 4), 10 + k)
    return posts, comments


class TestP1(Base):
    def test_kind(self):
        self.assertEqual(self.pm.p1_kind(dict(kw=[], vis=[])), ("control", None))
        self.assertEqual(self.pm.p1_kind(dict(kw=["hasan.A_name", "hasan.bare"], vis=["hasan"])), ("target", "hasan"))
        self.assertEqual(self.pm.p1_kind(dict(kw=["xqc.A"], vis=["xqc"])), ("placebo", "xqc"))
        # a bare first name alone (tier D) is neither a target post nor a control post
        self.assertEqual(self.pm.p1_kind(dict(kw=["ethan.bare"], vis=["ethan"]))[0], None)
        self.assertEqual(self.pm.p1_kind(dict(kw=["destiny.bare_steven"], vis=[]))[0], None)

    def test_ratio_and_placebo_contrast(self):
        posts, comments = p1_world()
        recs, drops = self.pm.p1_posts(posts, comments, StubIndex())
        res = self.pm.run_p1(recs, nboot=200)
        h = res["targets"]["hasan"]["same_sub"]
        self.assertEqual(h["rr_mh"], 2.0)               # all naming posts vs half the control posts
        self.assertEqual(h["placebo_rr_mh"], 1.0)
        self.assertEqual(h["target_over_placebo"], 2.0)
        self.assertEqual(res["targets"]["hasan"]["counts"]["posters"], 40)
        self.assertIn("not available", res["any_sub_by_sub_group"])
        self.assertIn("counts only", res["targets"]["destiny"]["same_sub"]["note"])

    def test_cap_five_per_kind(self):
        posts, comments = p1_world(extra=5)              # 8 naming posts per poster
        recs, _ = self.pm.p1_posts(posts, comments, StubIndex())
        sel = self.pm.p1_select(recs, "target", "hasan")
        per = {}
        for r, arm in sel:
            per.setdefault((r["poster"], arm), 0)
            per[(r["poster"], arm)] += 1
        self.assertEqual(max(per.values()), 5)

    def test_window_rule(self):
        posts = [dict(id="a", created_utc=T0 + D, subreddit="s", ah="x", kw=["hasan.A_name"], vis=["hasan"]),
                 dict(id="b", created_utc=T0 + 20 * D, subreddit="s", ah="x", kw=[], vis=[])]
        recs, _ = self.pm.p1_posts(posts, [], StubIndex())
        self.assertNotEqual(recs[0]["window"], recs[1]["window"])
        self.assertEqual(self.pm.p1_select(recs, "target", "hasan"), [])

    def test_drops_and_self_comments(self):
        posts = [dict(id="a", created_utc=T0 + D, subreddit="destiny", ah="x", kw=[], vis=[]),
                 dict(id="b", created_utc=T0 + D, subreddit="s", ah=None, kw=[], vis=[]),
                 dict(id="c", created_utc=T0 + D, subreddit="s", ah="x", kw=[], vis=[], distinguished="moderator"),
                 dict(id="d", created_utc=T0 + D, subreddit="s", ah="newx", kw=[], vis=[])]
        comments = [dict(created_utc=T0 + D + 5, subreddit="s", link_id="t3_d", ah="newx")]   # the poster's own
        recs, drops = self.pm.p1_posts(posts, comments, StubIndex())
        self.assertEqual(drops["feud_sub"], 1)
        self.assertEqual(drops["deleted_author"], 1)
        self.assertEqual(drops["mod_distinguished"], 1)
        self.assertEqual(len(recs), 1)
        self.assertFalse(recs[0]["outsider"])

    def test_pooled_months_each_with_its_own_index(self):
        jul0 = int(datetime.datetime(2026, 7, 1, tzinfo=datetime.timezone.utc).timestamp())
        aug0 = int(datetime.datetime(2026, 8, 1, tzinfo=datetime.timezone.utc).timestamp())
        posts = {"2026-07": [], "2026-08": []}
        comments = {"2026-07": [], "2026-08": []}

        def add(m, pid, poster, t, kind, commenter):
            kw, vis = ((["hasan.A_name", "hasan.bare"], ["hasan"]) if kind == "target" else ([], []))
            posts[m].append(dict(id=pid, created_utc=t, subreddit="s", ah=poster, kw=kw, vis=vis))
            comments[m].append(dict(created_utc=t + 60, subreddit="s", link_id="t3_" + pid, ah=commenter))
        # alice: target and control in one July window; carol: the same in August (windows start Jun 2 + 14k days)
        w_jul = jul0 + 15 * D
        add("2026-07", "a1", "alice", w_jul, "target", "new1")
        add("2026-07", "a2", "alice", w_jul + D, "control", "new2")
        add("2026-08", "c1", "carol", aug0 + 12 * D, "target", "new5")
        add("2026-08", "c2", "carol", aug0 + 13 * D, "control", "new6")
        add("2026-07", "late", "alice", aug0 - 2 * D, "target", "new3")     # follow window leaves July: out
        add("2026-07", "b1", "bob", w_jul, "control", "new4")               # bob never names anyone: not kept
        opened = []

        class Ix(StubIndex):
            def __init__(self, m):
                super().__init__(lambda ah, sub, t: True if m == "2026-07" else None)
                self.label = "stub " + m
        recs, drops, info = self.pm.p1_pooled(["2026-07", "2026-08"], lambda m: iter(posts[m]),
                                              lambda m: iter(comments[m]),
                                              lambda m: opened.append(m) or Ix(m), log=lambda *a: None)
        self.assertEqual(opened, ["2026-07", "2026-08"])
        ids = {r["id"]: r for r in recs}
        self.assertEqual(set(ids), {"t3_a1", "t3_a2", "t3_c1", "t3_c2"})
        self.assertEqual(info["2026-07"]["post_drops_all_posters"]["outside_item_range"], 1)
        self.assertTrue(ids["t3_a1"]["outsider"] and ids["t3_a2"]["outsider"])     # July index: new
        self.assertFalse(ids["t3_c1"]["outsider"])                                  # August index: unknown
        self.assertEqual(ids["t3_c1"]["unknown"], 1)
        sel = self.pm.p1_select(recs, "target", "hasan")
        self.assertEqual(sorted((r["id"], a) for r, a in sel), [("t3_a1", 1), ("t3_a2", 0), ("t3_c1", 1), ("t3_c2", 0)])
        self.assertEqual(info["2026-08"]["index"], "stub 2026-08")

    def test_pooled_matches_single_folder_logic(self):
        posts, comments = p1_world()
        recs1, _ = self.pm.p1_posts(posts, comments, StubIndex())
        recs2, _, _ = self.pm.p1_pooled(["2026-09"], lambda m: iter(posts), lambda m: iter(comments),
                                        lambda m: StubIndex(), log=lambda *a: None)
        r1 = self.pm.run_p1(recs1, nboot=50)["targets"]["hasan"]["same_sub"]
        r2 = self.pm.run_p1(recs2, nboot=50)["targets"]["hasan"]["same_sub"]
        self.assertEqual(r1["rr_mh"], r2["rr_mh"])
        self.assertEqual(r2["target_over_placebo"], 2.0)

    def test_pooled_cli_needs_base_root(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(SystemExit) as se:
                self.pm.main(["--measure", "p1", "--months", "2026-07,2026-08", "--out", d,
                              "--private-terms", os.path.join(d, "none.json")])
            self.assertEqual(se.exception.code, 2)

    def test_missing_input_fails_clearly(self):
        with self.assertRaises(self.pm.P1InputMissing) as cm:
            self.pm.p1_from_folder(None, StubIndex())
        self.assertIn("control posts", str(cm.exception))
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(self.pm.P1InputMissing) as cm:
                self.pm.p1_from_folder(d, StubIndex())
            self.assertIn("p1", str(cm.exception))
            with self.assertRaises(SystemExit) as se:
                self.pm.main(["--measure", "p1", "--out", d, "--private-terms", os.path.join(d, "none.json")])
            self.assertEqual(se.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
