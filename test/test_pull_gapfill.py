"""pull_gapfill.py finds exactly what a pre-fix pull lost and never changes the original zip (added Dec 6 2026)."""
import hashlib
import json
import os
import tempfile
import unittest
import zipfile
from unittest import mock

from scripts import pull_gapfill
from test.test_puller_page_edge import Exclusive

NAME = "r_test_comments_2026-07-01_to_2026-07-02"


class TestGapfill(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.src, self.out = os.path.join(self.tmp.name, "src"), os.path.join(self.tmp.name, "out")
        os.makedirs(self.src)
        os.makedirs(self.out)
        self.start, self.end, _ = pull_gapfill.bounds("2026-07-01", "2026-07-02", -4)
        # 600 comments 0-2 s apart from the first second on; two at exactly the first second
        t, self.recs = self.start, []
        for i in range(600):
            t += 0 if i < 2 else (0, 1, 2)[i % 3]
            self.recs.append({"id": f"c{i}", "author": "a", "created_utc": t, "body": "x"})
        # pull_gapfill imports reddit_pull by its bare name, a different module object from scripts.reddit_pull:
        # patch the one it uses, and make any unpatched request fail loudly instead of reaching the network
        p = mock.patch.object(pull_gapfill.reddit_pull, "_get", side_effect=AssertionError("network call in a test"))
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(pull_gapfill.reddit_pull.time, "sleep")
        p.start()
        self.addCleanup(p.stop)

    def old_pull(self):
        """What the pre-fix puller saved: it asked from `after` itself, which the server treats as exclusive."""
        got, after = [], self.start
        server = Exclusive(self.recs)
        while True:
            page = server.rows(after, self.end)
            got += page
            if len(page) < 100:
                return got
            after = page[-1]["created_utc"]

    def write_zip(self, recs):
        z = os.path.join(self.src, NAME + ".zip")
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr(NAME + ".jsonl", "".join(json.dumps(r) + "\n" for r in recs))
        return z

    def test_finds_what_the_old_puller_lost(self):
        old = self.old_pull()
        lost = {r["id"] for r in self.recs} - {r["id"] for r in old}
        self.assertIn("c0", lost)                 # first second
        self.assertGreater(len(lost), 3)          # plus page-edge losses: the fixture really shows the bug
        z = self.write_zip(old)
        before = hashlib.sha256(open(z, "rb").read()).hexdigest()
        with mock.patch.object(pull_gapfill.reddit_pull, "fetch", Exclusive(self.recs).fetch), mock.patch("builtins.print"):
            row = pull_gapfill.gapfill_one(z, self.out, -4, 0)
        with open(os.path.join(self.out, NAME + ".gapfill.jsonl"), encoding="utf-8") as fh:
            added = [json.loads(line) for line in fh]
        self.assertEqual({r["id"] for r in added}, lost)
        self.assertEqual(row["added"], len(lost))
        self.assertEqual(row["added_first_second"], 2)
        self.assertEqual(row["added_same_second_as_original"], len(lost) - 2)
        self.assertEqual(row["added_other"], 0)
        self.assertEqual(row["original_not_listed_now"], 0)
        self.assertEqual(hashlib.sha256(open(z, "rb").read()).hexdigest(), before)
        self.assertEqual(os.listdir(self.src), [NAME + ".zip"])

    def test_late_arrivals_and_deletions_are_counted_apart(self):
        old = self.old_pull()
        old.append({"id": "gone", "author": "a", "created_utc": self.start + 50, "body": "x"})   # deleted since
        late = {"id": "late", "author": "a", "created_utc": self.end - 5, "body": "x"}            # ingested since
        z = self.write_zip(old)
        with mock.patch.object(pull_gapfill.reddit_pull, "fetch", Exclusive(self.recs + [late]).fetch), mock.patch("builtins.print"):
            row = pull_gapfill.gapfill_one(z, self.out, -4, 0)
        self.assertEqual(row["added_other"], 1)
        self.assertEqual(row["original_not_listed_now"], 1)

    def test_wrong_offset_is_refused(self):
        z = self.write_zip(self.old_pull())
        with self.assertRaisesRegex(ValueError, "utc-offset"):
            pull_gapfill.gapfill_one(z, self.out, -5, 0)


if __name__ == "__main__":
    unittest.main()
