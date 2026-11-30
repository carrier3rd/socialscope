"""Tests for the mobilization rule in scripts/crosslinks.py, which follows Kumar, Hamilton, Leskovec &
Jurafsky (2018): mobilized when after > 1.6 x before, with no +1, no minimum count and no scaling by
the link's own controls. Run from the repo root: python3 -m unittest test.test_crosslinks_rule
"""
import csv, json, os, subprocess, sys, tempfile, unittest

from scripts.crosslinks import kumar_rule

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class WorkedExamples(unittest.TestCase):
    def test_2_before_6_after(self):
        # 6/2 = 3.0 > 1.6: mobilized. The rule used until Nov 30 2026 said no
        # ((6+1)/(2+1) = 2.33 under 1.6 x 1.6 = 2.56 with controls that grew 1.6x).
        self.assertTrue(kumar_rule(2, 6))

    def test_1_before_3_after(self):
        # 3/1 = 3.0 > 1.6: mobilized. The old rule said no with grown controls (4/2 = 2.0 < 2.56).
        self.assertTrue(kumar_rule(1, 3))

    def test_before_zero(self):
        # 0 before and any after counts (an unbounded rise); 0 and 0 does not.
        self.assertTrue(kumar_rule(0, 1))
        self.assertFalse(kumar_rule(0, 0))

    def test_no_minimum_count(self):
        self.assertTrue(kumar_rule(1, 2))   # one member comment to two counts, as in the paper

    def test_bar_is_strict(self):
        self.assertFalse(kumar_rule(5, 8))  # 8 is exactly 1.6 x 5, not more
        self.assertTrue(kumar_rule(5, 9))

    def test_ratio_option(self):
        self.assertFalse(kumar_rule(2, 6, ratio=3.0))


class EndToEnd(unittest.TestCase):
    """r/src links a thread in r/dst. Four source members (3 comments each in r/src, none in r/dst)
    comment once before the link and twice after: 2 > 1.6 x 1, mobilized, though under the old
    rule's floor of 3."""

    def run_script(self):
        L = 1_700_000_000
        recs = [{"id": "aaaaa", "subreddit": "dst", "author": "op", "created_utc": L - 7200, "title": "target", "selftext": ""},
                {"id": "bbbbb", "subreddit": "dst", "author": "op2", "created_utc": L - 9000, "title": "control", "selftext": ""},
                {"id": "ccccc", "subreddit": "src", "author": "linker", "created_utc": L, "title": "look",
                 "selftext": "", "url": "https://www.reddit.com/r/dst/comments/aaaaa/target/"}]
        n = 0
        def c(sub, author, t, link):
            nonlocal n; n += 1
            recs.append({"id": f"c{n}", "subreddit": sub, "author": author, "created_utc": t, "link_id": link, "body": "hello"})
        for u in ("m1", "m2", "m3"):
            for k in range(3):
                c("src", u, L - 86400 - k, "t3_zzzzz")
        c("dst", "m1", L - 3600, "t3_aaaaa")
        c("dst", "m2", L + 3600, "t3_aaaaa")
        c("dst", "m3", L + 3700, "t3_aaaaa")
        c("dst", "regular", L + 3800, "t3_aaaaa")
        c("dst", "other", L - 3000, "t3_bbbbb")  # the control has one comment before, as the target does
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "dump.jsonl")
            with open(src, "w") as fh:
                fh.write("\n".join(json.dumps(r) for r in recs))
            out = os.path.join(d, "out")
            subprocess.run([sys.executable, "scripts/crosslinks.py", src, "-o", out],
                           cwd=ROOT, check=True, capture_output=True)
            with open(os.path.join(out, "crosslinks.csv"), encoding="utf-8") as fh:
                return list(csv.DictReader(fh))

    def test_small_mobilization_counts(self):
        (row,) = self.run_script()
        self.assertEqual((row["members_before"], row["members_after"]), ("1", "2"))
        self.assertEqual((row["mobilized"], row["before_zero"], row["thread_ratio"]), ("True", "False", "2.0"))
        self.assertEqual(row["control_threads"], "1")


if __name__ == "__main__":
    unittest.main()
