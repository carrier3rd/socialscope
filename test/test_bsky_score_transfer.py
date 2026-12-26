"""Transfer scorer (bluesky/evaluate/score_transfer.py) and the prediction 10 count (score_labels.py) on planted data.

Reddit side: a synthetic re-pull feature set where only a subreddit-group input separates the classes, so dropping
the subreddit group must cost recall and dropping the score group must not. Bluesky side: planted scores, a planted
latency feature, and a small end-to-end world (tables + histories) run through the real feature code. No network,
no real accounts, no real data."""
import datetime as dt
import gzip
import json
import math
import os
import pickle
import random
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "bluesky", "evaluate"))
sys.path.insert(0, os.path.join(REPO, "bluesky"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bsky_common_guard import own_common  # noqa: E402  (two modules are named `common`)
with own_common():
    try:
        import numpy as np
        import sklearn  # noqa: F401
        import duckdb  # noqa: F401
        import pyarrow as pa
        import pyarrow.parquet as pq
        import score_transfer as st
        import score_labels as sl
    except ImportError:
        st = None

EARLY = dt.datetime(2026, 12, 24, 23, 59, tzinfo=dt.timezone.utc).timestamp()     # the last minute the guards must hold
NUM = ["bot_score", "items", "comments", "subs", "longest_gap_days", "interval_cv", "share_gaps_under_60s", "farm_share",
       "self_repeat", "ai_style_share", "top_sub_share", "sub_spread", "threads_revisited", "top_level_share", "words_median",
       "words_cv", "quoted_share", "ai_vocab_share", "md_share", "sentence_cv", "state_media_links", "political_early",
       "political_late"]
PWK = ["distinct_subs_per_item", "earlier_items", "link_share_change", "longest_silence_before_window",
       "median_length_ratio", "new_subreddit_share", "posting_rate_ratio", "removed_share", "score_median_change",
       "short_comment_share", "window_items"]


def fake_repull(seed=1, n=(50, 250, 50, 200)):
    """train_pos, train_ctl, test_pos, test_ctl; pw_new_subreddit_share separates, everything else is noise."""
    rnd = random.Random(seed)
    rows = []
    for grp, k in zip(("train_pos", "train_ctl", "test_pos", "test_ctl"), n):
        pos = grp.endswith("pos")
        for _ in range(k):
            r = {"group": grp, "n_cut": rnd.randint(5, 500), "hist_age": rnd.uniform(10, 900),
                 "true_age": rnd.uniform(10, 2000), "sh": rnd.random() < 0.1, "sb": rnd.random() < 0.1,
                 "primary": rnd.random() < 0.2}
            for c in NUM:
                r[c] = rnd.gauss(0, 1)
            for c in PWK:
                r["pw_" + c] = rnd.gauss(0, 1)
            r["pw_new_subreddit_share"] = rnd.gauss(3.0 if pos else 0.0, 1.0)
            rows.append(r)
    return {"num": NUM, "pwk": PWK, "rows": rows}


@unittest.skipIf(st is None, "numpy/scikit-learn/duckdb/pyarrow not installed")
class TestVerdicts(unittest.TestCase):
    def test_6a(self):
        self.assertEqual(st.verdict_6a(0.46, 0.62)["verdict"], "hit")            # 46%, 74%
        self.assertEqual(st.verdict_6a(0.554, 0.62)["verdict"], "hit")           # rounds to 55 and 89
        self.assertEqual(st.verdict_6a(0.58, 0.62)["verdict"], "partial")        # keeps most, above range
        self.assertEqual(st.verdict_6a(0.30, 0.62)["verdict"], "miss")           # 48% of full
        self.assertEqual(st.verdict_6a(0.40, 0.70)["verdict"], "partial")        # 40% in range, 57% ratio is not

    def test_6b(self):
        self.assertEqual(st.verdict_6b(0.05, 0.02), {"spec": "hit", "counter": "miss",
                                                     "counter_sub_at_least_8_points": False,
                                                     "counter_sub_at_least_twice_score": False})
        v = st.verdict_6b(0.03, 0.10)
        self.assertEqual((v["spec"], v["counter"]), ("miss", "hit"))
        v = st.verdict_6b(0.06, 0.09)                                             # 9 points, not twice
        self.assertEqual((v["spec"], v["counter"]), ("miss", "partial"))
        v = st.verdict_6b(-0.01, 0.0)                                              # 0 >= -0.02: one part
        self.assertEqual(v["counter"], "partial")

    def test_groups_frozen(self):
        self.assertEqual(len(st.SHARED_B), 26)
        self.assertEqual(set(st.SCORE_GROUP), {"pw_score_median_change", "bot_score"})
        self.assertEqual(len(st.SUBREDDIT_GROUP), 12)
        self.assertIn("bot_score", st.SUBREDDIT_GROUP)
        self.assertFalse(set(st.SHARED_B) & set(st.shared.MASKED))


@unittest.skipIf(st is None, "numpy/scikit-learn/duckdb/pyarrow not installed")
class TestReddit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res, cls.fitted = st.reddit_score(fake_repull(), boot=60, log=lambda *a: None)

    def test_planted_subreddit_loss(self):
        r = self.res
        self.assertGreater(r["point"]["full"]["recall_1pct"], 0.6)
        self.assertLess(r["point"]["shared_b"]["recall_1pct"], 0.3)          # the separating input is not shared
        self.assertGreater(r["6b"]["loss_subreddit"], 0.3)
        self.assertLess(abs(r["6b"]["loss_score"]), 0.25)
        self.assertEqual(r["6b"]["spec"], "miss")
        self.assertEqual(r["6b"]["counter"], "hit")
        self.assertEqual(r["6a"]["verdict"], "miss")
        lo, hi = r["recall_1pct_ci95"]["full"]
        self.assertTrue(lo <= r["point"]["full"]["recall_1pct"] <= hi)
        self.assertEqual(len(r["columns"]["shared_b"]), 26)
        self.assertEqual(len(r["columns"]["no_subreddit"]), 39 - 12)
        self.assertEqual(len(r["columns"]["no_score"]), 39 - 2)
        self.assertEqual(r["groups"], {"test_pos": 50, "test_ctl": 200, "train_pos": 50, "train_ctl": 250})

    def test_model_b_saved(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "model_shared_b.pkl"
            sha = st.save_model_b(self.fitted, p)
            self.assertEqual(sha, st.sha256(p))
            with open(p, "rb") as f:
                Pb = pickle.load(f)
            self.assertEqual(sorted(Pb["col_names"]), sorted(st.SHARED_B))
            self.assertEqual(len(Pb["oof_train_ctl"]), 250)
            self.assertTrue((Path(d) / "transfer_oof_full.json").exists())


@unittest.skipIf(st is None, "numpy/scikit-learn/duckdb/pyarrow not installed")
class TestBlueskyScoring(unittest.TestCase):
    def test_4a_and_9_planted(self):
        rnd = random.Random(3)
        pos = [f"p{i}" for i in range(80)]
        ctl = [f"c{i}" for i in range(300)]
        scores, ronly = {}, {}
        for i, d in enumerate(pos):
            ro = i < 40
            ronly[d] = ro
            # (a): reply-only positives sit below the 5% line, the rest above; (b) separates better than (a)
            scores[d] = (0.01 if ro else 0.9, rnd.uniform(0.4, 1.0))
        for d in ctl:
            scores[d] = (rnd.uniform(0.0, 0.5), rnd.uniform(0.0, 0.6))
        oof = [rnd.uniform(0, 0.2) for _ in range(500)]
        out = st.bluesky_score(pos, ctl, scores, ronly, False, set(), 0.2, oof, boot=100)
        self.assertEqual(out["4a"]["recall_5pct_reply_only"], 0.0)
        self.assertEqual(out["4a"]["recall_5pct_rest"], 1.0)
        self.assertEqual(out["4a"]["verdict"], "hit")
        self.assertGreater(out["9"]["auc_b"], out["9"]["auc_a"])
        self.assertTrue(out["9"]["parts"]["b_above_a"])
        self.assertIn("not reported", out["tier_a_only"])
        lo, hi = out["9"]["ci95"]["a"]
        self.assertTrue(lo <= out["9"]["auc_a"] <= hi)

    def test_auc_matches_sklearn(self):
        from sklearn.metrics import roc_auc_score
        rnd = random.Random(5)
        p = [rnd.random() for _ in range(30)] + [0.5] * 5
        n = [rnd.random() * 0.8 for _ in range(50)] + [0.5] * 5
        self.assertAlmostEqual(st.auc(p, n), roc_auc_score([1] * len(p) + [0] * len(n), p + n))

    def test_4b_planted_latency(self):
        rnd = np.random.default_rng(7)
        n = 400
        y = np.arange(n) < 100
        cols = list(st.SHARED_B) + ["bs_median_reply_minutes", "bs_share_replies_under_10min", "bs_likes_given",
                                    "lowcred_link_share"]
        X = rnd.normal(size=(n, len(cols)))
        X[:, cols.index("bs_median_reply_minutes")] += np.where(y, -3.0, 0.0)   # bots reply fast
        out = st.importance_4b(X, y, cols)
        self.assertTrue(out["testable"])
        self.assertEqual(out["top_new_feature"], "bs_median_reply_minutes")
        self.assertTrue(out["hit"])
        self.assertEqual(out["new_features"], 4)
        self.assertFalse(st.importance_4b(X[:8], y[:8], cols)["testable"])


@unittest.skipIf(st is None, "numpy/scikit-learn/duckdb/pyarrow not installed")
class TestGuards(unittest.TestCase):
    def run_main(self, mod, args):
        old = sys.argv
        sys.argv = [mod.__name__ + ".py"] + args
        try:
            # Dec 25 2026: the clock is fixed, else from that day on the guard is open and main() goes to the real data
            with mock.patch("time.time", lambda: EARLY), self.assertRaises(SystemExit) as e:
                mod.main()
            return str(e.exception)
        finally:
            sys.argv = old

    def test_transfer_window_refuses_early(self):
        self.assertIn("7 days after", self.run_main(st, ["--window"]))

    def test_labels_window_refuses_early(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "bluesky" / "raw" / "labels" / "skywatch"
            root.mkdir(parents=True)
            (root / "counts.json").write_text('{"spam": {"2026-11": 3}}')
            old = os.environ.get("SOCIALSCOPE_DATA")
            os.environ["SOCIALSCOPE_DATA"] = d
            try:
                self.assertIn("7 days after", self.run_main(sl, ["--window"]))
            finally:
                if old is None:
                    del os.environ["SOCIALSCOPE_DATA"]
                else:
                    os.environ["SOCIALSCOPE_DATA"] = old


@unittest.skipIf(st is None, "numpy/scikit-learn/duckdb/pyarrow not installed")
class TestLabelCount(unittest.TestCase):
    def test_planted_counts(self):
        vals, pre = sl.WHITELIST_AT_START
        counts = {"spam": {"2026-10": 10, "2027-01": 99},             # January is after the cutoff month: out
                  "amplifier": {"2026-12": 5},
                  "repetitive-domain-spam-example": {"2025-05": 5},
                  "maga-trump": {"2026-11": 30},
                  "tankie": {"2026-12": 10, "": 2},                  # no cts: counted
                  "neg:spam": {"2026-11": 4}, "neg:maga-trump": {"2026-11": 1}}
        out = sl.score(counts, "2026-12", vals, pre)
        self.assertEqual(out["label_events"], 62)
        self.assertEqual(out["whitelisted_events"], 20)
        self.assertEqual(out["other_events"], 42)
        self.assertAlmostEqual(out["share_outside_whitelist"], 42 / 62)
        self.assertEqual(out["negation_events"], 5)
        self.assertTrue(out["hit"])
        self.assertFalse(sl.score({"spam": {"2026-11": 3}, "tankie": {"2026-11": 3}}, "2026-12", vals, pre)["hit"])


# ------------------------------------------------------------------------- a small end-to-end Bluesky world

DAY, HOUR = 86_400_000_000, 3_600_000_000
T0 = 1_790_000_000_000_000 // DAY * DAY          # a fake "window start"
TGT = "did:plc:faketarget000000000000"
MOD, SKY = "did:plc:fakemodlabeler0000000", "did:plc:fakeskywatch00000000"
CFG = {"sides": {"progressive": [{"did": TGT}], "government_right": []},
       "calibration": {"labelers": {"bluesky_mod": {"did": MOD, "keep_vals": ["spam"]},
                                    "skywatch": {"did": SKY, "keep_vals": ["amplifier"]}}}}


def user(n):
    return f"did:plc:fakeuser{n:016d}"


def ts(us):
    return dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc) + dt.timedelta(microseconds=us)


def iso(us):
    return ts(us).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def history_records(did, n, start_us, reply_every=2):
    out = []
    for i in range(n):
        t = start_us + i * 7 * HOUR
        v = {"$type": "app.bsky.feed.post", "text": f"post number {i} about things and other things", "createdAt": iso(t)}
        if i % reply_every:
            v["reply"] = {"root": {"uri": f"at://{TGT}/app.bsky.feed.post/root{i}"},
                          "parent": {"uri": f"at://{TGT}/app.bsky.feed.post/root{i}"}}
        out.append({"uri": f"at://{did}/app.bsky.feed.post/k{i:05d}", "cid": "x", "value": v})
    return out


@unittest.skipIf(st is None, "numpy/scikit-learn/duckdb/pyarrow not installed")
class TestEndToEnd(unittest.TestCase):
    def test_world(self):
        res, fitted = st.reddit_score(fake_repull(seed=2, n=(30, 120, 10, 40)), boot=5, log=lambda *a: None)
        with tempfile.TemporaryDirectory() as d:
            data = Path(d) / "bluesky"
            tables = data / "processed" / "tables"
            tables.mkdir(parents=True)
            sha = st.save_model_b(fitted, Path(d) / "model_shared_b.pkl")
            with open(Path(d) / "model_shared_b.pkl", "rb") as f:
                Pb = pickle.load(f)
            full = fitted["fit"]["full"]
            Pa = {"model": full["model"], "num": NUM, "pwk": PWK, "names": fitted["names"], "ok": full["cols"],
                  "threshold_5pct": full["thr"][0.05]}
            self.assertTrue(sha)
            L = pa.list_(pa.string())
            T = pa.timestamp("us", tz="UTC")
            posts, labels, plc, accounts = [], [], [], []
            rnd = random.Random(9)
            # users 0-5 labeled (0-2 spam, 3-5 amplifier), 6-29 unlabeled; 29 inactive; 30 replies but has no history
            for u in range(31):
                posts.append({"uri": f"at://{user(u)}/app.bsky.feed.post/w{u}", "did": user(u), "created_at": ts(T0 + HOUR),
                              "indexed_at": ts(T0 + HOUR), "text": "a reply in the window", "langs": ["en"],
                              "reply_parent": f"at://{TGT}/app.bsky.feed.post/top", "reply_root": f"at://{TGT}/app.bsky.feed.post/top",
                              "facet_links": [], "sources": ["jetstream"]})
                accounts.append({"did": user(u), "status": "deactivated" if u == 29 else "active"})
                plc.append({"did": user(u), "op_type": "create", "handle": f"h{u}", "pds": "https://bsky.social",
                            "rotation_keys_changed": False, "created_at": ts(T0 - 400 * DAY), "nullified": False})
            for u in range(3):
                labels.append({"src": MOD, "uri_or_did": user(u), "val": "spam", "neg": False, "cts": ts(T0 - 60 * DAY), "exp": None})
            for u in range(3, 6):
                labels.append({"src": SKY, "uri_or_did": user(u), "val": "amplifier", "neg": False, "cts": ts(T0 - 30 * DAY), "exp": None})
            pq.write_table(pa.Table.from_pylist(posts, schema=pa.schema([
                ("uri", pa.string()), ("did", pa.string()), ("created_at", T), ("indexed_at", T), ("text", pa.string()),
                ("langs", L), ("reply_parent", pa.string()), ("reply_root", pa.string()), ("facet_links", L),
                ("sources", L)])), tables / "posts.parquet")
            pq.write_table(pa.Table.from_pylist(labels, schema=pa.schema([
                ("src", pa.string()), ("uri_or_did", pa.string()), ("val", pa.string()), ("neg", pa.bool_()),
                ("cts", T), ("exp", T)])), tables / "labels.parquet")
            pq.write_table(pa.Table.from_pylist(accounts, schema=pa.schema([("did", pa.string()), ("status", pa.string())])),
                           tables / "accounts.parquet")
            pq.write_table(pa.Table.from_pylist(plc, schema=pa.schema([
                ("did", pa.string()), ("op_type", pa.string()), ("handle", pa.string()), ("pds", pa.string()),
                ("rotation_keys_changed", pa.bool_()), ("created_at", T), ("nullified", pa.bool_())])), tables / "plc_ops.parquet")
            hroot = data / "raw" / "histories" / "aa"
            hroot.mkdir(parents=True)
            for u in range(30):
                stem = user(u).replace(":", "_")
                recs = history_records(user(u), 60 + rnd.randint(0, 40), T0 - 200 * DAY, reply_every=20 if u in (0, 1) else 2)
                with gzip.open(hroot / f"{stem}.jsonl.gz", "wt", encoding="utf-8") as f:
                    for r in recs:
                        f.write(json.dumps(r) + "\n")
                (hroot / f"{stem}.done.json").write_text(json.dumps({"anchor_us": T0 - 10 * DAY}))
            pop = st.bluesky_population(data, CFG, T0, T0 + 21 * DAY, T0 + 28 * DAY, T0)
            c = pop["counts"]
            self.assertEqual(c["in_thread_repliers"], 31)
            self.assertEqual(c["labeled_in_thread"], 6)
            self.assertEqual(c["tier_a_in_thread_with_history"], 3)
            self.assertEqual(c["labeled_with_history"], 6)
            self.assertEqual(c["unlabeled_active_with_history"], 23)            # 6-28; 29 inactive, 30 no history
            rows, cut, ronly, n = st.bluesky_features(data, CFG, pop)
            self.assertEqual(n["feature_errors"], 0)
            self.assertEqual(n["positives_featured"], 6)
            self.assertEqual(n["controls_featured"], 23)
            self.assertEqual(n["controls_matched"], 23)
            # positives are cut at their first label (before the history pull), never after it
            self.assertEqual(cut[user(0)], T0 - 60 * DAY)
            self.assertEqual(cut[user(3)], T0 - 30 * DAY)
            self.assertTrue(all(cut[d] in (T0 - 60 * DAY, T0 - 30 * DAY) for d in cut))   # matched from positives
            self.assertTrue(ronly[user(0)] and ronly[user(1)])                  # 95% replies
            self.assertFalse(ronly[user(2)])                                    # half replies
            scores = st.score_rows(rows, Pa, Pb)
            self.assertEqual(len(scores), 29)
            self.assertTrue(all(0 <= x <= 1 and 0 <= z <= 1 for x, z in scores.values()))


@unittest.skipIf(st is None, "numpy/scikit-learn/duckdb/pyarrow not installed")
class TestVerifyModel(unittest.TestCase):
    def test_sha_mismatch_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "model_repull.pkl"
            p.write_bytes(pickle.dumps({"model": None}))
            with self.assertRaises(SystemExit):
                st.load_model_a(p)


if __name__ == "__main__":
    unittest.main()
