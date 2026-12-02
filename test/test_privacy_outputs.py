"""Privacy checks on two output paths fixed Nov 30 2026 after an outside review (Argon 4.1 and 2.1):
- claims.spread wrote plain usernames to matches.csv even with reveal="none"; now only with reveal="all", and
  claims.accounts gives the same levels from the hashed file as from the named one.
- analyze.py --reveal bots named every high-tier account; now it names only Bot Bouncer-banned (--known-bots) ones.
All data here is made up. Run from the repo root: python -m pytest -q test/test_privacy_outputs.py
"""
import csv, importlib.util, json, os, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from socialscope import claims  # noqa: E402

NAMES = ["FakeUserAlpha", "FakeUserBravo", "FakeUserCharlie"]


def _write_inputs(d):
    """Posts and comments: Alpha asserts claim c1 three times and claim c2 once, Bravo once, Charlie once
    (disputed in a reply that uses a correction word)."""
    rows = [{"id": "p1", "title": "Thread about the event", "selftext": "", "author": "FakeUserCharlie",
             "subreddit": "test", "created_utc": 1000, "score": 5}]
    t = 2000
    for i, (a, body) in enumerate([("FakeUserAlpha", "the moon is made of cheese says report"),
                                   ("FakeUserAlpha", "again, the moon is made of cheese"),
                                   ("FakeUserAlpha", "the moon is made of cheese, everyone knows"),
                                   ("FakeUserAlpha", "water is dry, that is settled"),
                                   ("FakeUserBravo", "the moon is made of cheese apparently"),
                                   ("FakeUserCharlie", "water is dry according to my teacher")]):
        rows.append({"id": f"c{i}", "body": body, "author": a, "subreddit": "test", "created_utc": t + i * 100,
                     "score": 1, "link_id": "t3_p1", "parent_id": "t3_p1"})
    rows.append({"id": "r1", "body": "that's false, it is rock", "author": "FakeUserBravo", "subreddit": "test",
                 "created_utc": 2050, "score": 3, "link_id": "t3_p1", "parent_id": "t1_c0"})
    p = os.path.join(d, "in.jsonl")
    with open(p, "w", encoding="utf-8") as fh:
        fh.write("".join(json.dumps(r) + "\n" for r in rows))
    c = os.path.join(d, "claims.csv")
    with open(c, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "claim", "pattern", "rating", "direction"])
        w.writerow(["c1", "moon cheese", r"moon is made of cheese", "false", "x"])
        w.writerow(["c2", "dry water", r"water is dry", "false", "x"])
    return p, c


def _levels(path):
    with open(path, encoding="utf-8") as fh:
        return sorted((r["level"], r["false_or_misleading_claims"], r["items"], r["repeated_after_correction"])
                      for r in csv.DictReader(fh))


class ClaimsMatchesAreHashed(unittest.TestCase):
    def test_no_plain_names_unless_reveal_all(self):
        with tempfile.TemporaryDirectory() as d:
            inp, cl = _write_inputs(d)
            hashed, named = os.path.join(d, "h"), os.path.join(d, "n")
            claims.spread(inp, cl, out_dir=hashed, reveal="none", salt="test-salt")
            claims.spread(inp, cl, out_dir=named, reveal="all", salt="test-salt")
            text = open(os.path.join(hashed, "matches.csv"), encoding="utf-8").read()
            self.assertNotIn("author", text.splitlines()[0].split(","))
            for n in NAMES:
                self.assertNotIn(n, text)
            self.assertIn("author", open(os.path.join(named, "matches.csv"), encoding="utf-8").readline())
            # spread.csv (the per-claim numbers) is identical either way
            self.assertEqual(open(os.path.join(hashed, "spread.csv"), encoding="utf-8").read(),
                             open(os.path.join(named, "spread.csv"), encoding="utf-8").read())
            # account levels from the hashed file match the named file
            claims.accounts(os.path.join(hashed, "matches.csv"), out_dir=hashed)
            claims.accounts(os.path.join(named, "matches.csv"), out_dir=named, salt="test-salt")
            lh, ln = _levels(os.path.join(hashed, "accounts.csv")), _levels(os.path.join(named, "accounts.csv"))
            self.assertEqual(lh, ln)
            self.assertEqual(len(lh), 3)
            acc = open(os.path.join(hashed, "accounts.csv"), encoding="utf-8").read()
            for n in NAMES:
                self.assertNotIn(n, acc)
            # review finding 6: from the NAMED matches.csv, a name-free accounts.csv still has no plain name, and its
            # hashed ids are the same as the hashed run's
            acc_n = open(os.path.join(named, "accounts.csv"), encoding="utf-8").read()
            for n in NAMES:
                self.assertNotIn(n, acc_n)
            ids = lambda p: sorted(r["account"] for r in csv.DictReader(open(p, encoding="utf-8")))
            self.assertEqual(ids(os.path.join(named, "accounts.csv")), ids(os.path.join(hashed, "accounts.csv")))


def _load_analyze():
    try:
        spec = importlib.util.spec_from_file_location("analyze_under_test", os.path.join(ROOT, "scripts", "analyze.py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m
    except ImportError as e:   # networkx / scikit-learn missing
        raise unittest.SkipTest(f"analyze.py dependencies missing: {e}")


class AnalyzeRevealBots(unittest.TestCase):
    def test_bots_names_only_bot_bouncer_banned(self):
        A = _load_analyze()
        ids = A.Ids("test-salt", "bots")
        self.assertEqual(ids.show("FakeUserAlpha", True), "FakeUserAlpha")
        self.assertTrue(ids.show("FakeUserBravo", False).startswith("acct_"))
        self.assertTrue(ids.show("FakeUserBravo").startswith("acct_"))
        none, all_ = A.Ids("test-salt", "none"), A.Ids("test-salt", "all")
        self.assertTrue(none.show("FakeUserAlpha", True).startswith("acct_"))
        self.assertEqual(all_.show("FakeUserBravo"), "FakeUserBravo")

    def test_high_tier_is_hashed_in_every_output(self):
        A = _load_analyze()
        accounts = {"FakeUserAlpha": {"tier": "high", "known_bot": ""}, "FakeUserBravo": {"tier": "", "known_bot": "yes"}}
        rows = [{"author": a, "created": 100 + i, "platform": "reddit", "community": "test", "text": "same words here"}
                for i, a in enumerate(["FakeUserAlpha", "FakeUserBravo"])]
        ids = A.Ids("test-salt", "bots")
        narr, _ = A.narratives(rows, {0: 0, 1: 0}, accounts, ids)
        self.assertTrue(narr[0]["first_author"].startswith("acct_"))      # high tier, not listed
        rows[0]["created"], rows[1]["created"] = 200, 100   # Bravo posts first
        narr, _ = A.narratives(rows, {0: 0, 1: 0}, accounts, ids)
        self.assertEqual(narr[0]["first_author"], "FakeUserBravo")         # Bot Bouncer-banned


if __name__ == "__main__":
    unittest.main()
