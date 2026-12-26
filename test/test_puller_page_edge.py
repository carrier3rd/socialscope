"""Both Reddit pullers keep every item at a page edge and at the first second of a pull (added Dec 6 2026).

Arctic Shift's `after` and `before` are both exclusive (checked live on Dec 6 2026). Before the fix the pullers
asked from the last second they had written, so items sharing that second but served on the next page were lost
(about 0.05% of comments in a busy subreddit), and so was anything at exactly the pull's first second. The fake
server below answers the way the real one does; with an inclusive fake the old code looked correct."""
import contextlib
import glob
import http.client
import io
import json
import os
import random
import tempfile
import unittest
import urllib.error
import urllib.parse
from unittest import mock

from scripts import reddit_pull
from socialscope import arctic

T0 = 1_780_000_000


def records(n=1200, seed=1):
    """n items, 0-3 seconds apart, so many seconds hold several items; at least two items sit at exactly T0 and
    a block of 60 shares one second. (More than a page of items in one second cannot be paged by time at all;
    that limit is older than this fix and does not happen inside one subreddit.)"""
    rng, t, out = random.Random(seed), T0, []
    for i in range(n):
        if i >= 2:
            t += 0 if 570 <= i < 630 else rng.choice((0, 0, 1, 1, 2, 3))
        out.append({"id": f"c{i}", "created_utc": t, "subreddit": "test"})
    return out


class Exclusive:
    """created_utc > after and < before, at most `size` rows, oldest (or newest) first."""

    def __init__(self, recs, size=100):
        self.recs, self.size, self.calls = recs, size, 0

    def rows(self, after, before, order="asc"):
        self.calls += 1
        hit = [r for r in self.recs if (after is None or r["created_utc"] > after)
               and (before is None or r["created_utc"] < before)]
        return (hit if order == "asc" else hit[::-1])[:self.size]

    def search(self, kind, filt, after, before, order, fields=None, tries=8, limit="auto"):
        return self.rows(after, before, order)

    def fetch(self, kind, sub, after, before, fields, tries=6):
        return self.rows(after, before)


def ids(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line)["id"] for line in fh]


class TestPageEdge(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "out.jsonl")
        self.recs = records()
        self.end = self.recs[-1]["created_utc"] + 1
        self.want = sorted(r["id"] for r in self.recs)
        env = mock.patch.dict(os.environ, {"RUNGUARD_DIR": os.path.join(self.tmp.name, "status")})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("RUNGUARD_DEADLINE", None)
        self.addCleanup(self.tmp.cleanup)
        for target in ("socialscope.arctic.time.sleep", "scripts.reddit_pull.time.sleep"):
            p = mock.patch(target)
            p.start()
            self.addCleanup(p.stop)

    def check(self):
        got = ids(self.path)
        self.assertEqual(len(got), len(set(got)), "an item was written twice")
        self.assertEqual(sorted(got), self.want)

    def test_fixture_is_hard(self):
        # the planted data must really have what the test is about: items at T0 and same-second page edges
        self.assertGreaterEqual(sum(r["created_utc"] == T0 for r in self.recs), 2)
        shared = sum(self.recs[i]["created_utc"] == self.recs[i - 1]["created_utc"] for i in range(1, 1200))
        self.assertGreater(shared, 400)   # over a third of neighbours share a second, so page edges often split one
        self.assertEqual(self.recs[599]["created_utc"], self.recs[600]["created_utc"])

    def test_arctic_asc(self):
        with mock.patch.object(arctic, "_search", Exclusive(self.recs).search):
            n = arctic._page_all("comments", {"subreddit": "test"}, T0, self.end, self.path, pause=0)
        self.assertEqual(n, len(self.recs))
        self.check()

    def test_arctic_desc(self):
        with mock.patch.object(arctic, "_search", Exclusive(self.recs).search):
            arctic._page_all("comments", {"author": "x"}, T0, self.end, self.path, order="desc", pause=0)
        self.check()

    def test_arctic_end_is_exclusive(self):
        with mock.patch.object(arctic, "_search", Exclusive(self.recs).search):
            arctic._page_all("comments", {"subreddit": "test"}, T0, self.end - 1, self.path, pause=0)
        last = self.recs[-1]["created_utc"]
        self.assertEqual(sorted(ids(self.path)), sorted(r["id"] for r in self.recs if r["created_utc"] < last))

    def test_arctic_resume_mid_second(self):
        # an earlier run stopped after 250 items, in the middle of a second
        with open(self.path, "w", encoding="utf-8") as fh:
            for r in self.recs[:250]:
                fh.write(json.dumps(r) + "\n")
        with mock.patch.object(arctic, "_search", Exclusive(self.recs).search):
            arctic._page_all("comments", {"subreddit": "test"}, T0, self.end, self.path, pause=0)
        self.check()

    def test_arctic_busy_server_slices(self):
        # the first two calls are throttled, which switches to 100-item pages and then to time slices
        server, state = Exclusive(self.recs), {"n": 0}

        def flaky(*a, **k):
            state["n"] += 1
            if state["n"] <= 2:
                raise arctic.Throttled("Timeout. Maybe slow down a bit")
            return server.search(*a, **k)
        wide = [dict(r, created_utc=T0 + (r["created_utc"] - T0) * 40) for r in self.recs]   # spans several hours
        server.recs = wide
        with mock.patch.object(arctic, "_search", flaky), mock.patch.object(arctic, "_note", lambda m: None):
            arctic._page_all("comments", {"subreddit": "test"}, T0, wide[-1]["created_utc"] + 1, self.path, pause=0)
        self.check()

    def test_reddit_pull(self):
        with mock.patch.object(reddit_pull, "fetch", Exclusive(self.recs).fetch), mock.patch("builtins.print"):
            n = reddit_pull.pull("comments", "test", T0, self.end, self.path, None, 0)
        self.assertEqual(n, len(self.recs))
        self.check()

    def test_reddit_pull_resume_mid_second(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            for r in self.recs[:250]:
                fh.write(json.dumps(r) + "\n")
        with mock.patch.object(reddit_pull, "fetch", Exclusive(self.recs).fetch), mock.patch("builtins.print"):
            reddit_pull.pull("comments", "test", T0, self.end, self.path, None, 0)
        self.check()


    def _sliced_run(self, refuse):
        """Run reddit_pull.pull against a server that answers 422 (after back-off) whenever refuse(after, before)."""
        import urllib.error
        wide = [dict(r, created_utc=T0 + (r["created_utc"] - T0) * 40) for r in self.recs]   # spans several hours
        server, calls = Exclusive(wide), []

        def fetch(kind, sub, after, before, fields, tries=6):
            calls.append((after, before))
            if refuse(after, before):
                raise urllib.error.HTTPError("u", 422, "Timeout. Maybe slow down a bit", None, None)
            return server.fetch(kind, sub, after, before, fields, tries)
        end = wide[-1]["created_utc"] + 1
        with mock.patch.object(reddit_pull, "fetch", fetch), mock.patch("builtins.print"):
            n = reddit_pull.pull("comments", "test", T0, end, self.path, None, 0)
        return n, end, calls

    def test_reddit_pull_422_slices_near_end(self):
        # the Dec 16 failure: requests running to the end of the window time out once the pull is near it
        near = T0 + (self.recs[-1]["created_utc"] - T0) * 40 - 3600
        n, end, calls = self._sliced_run(lambda a, b: a >= near and b - a > 600)
        self.assertEqual(n, len(self.recs))
        self.check()
        self.assertTrue(any(b < end for _, b in calls), "never sliced")

    def test_reddit_pull_422_slices_everywhere(self):
        n, _, _ = self._sliced_run(lambda a, b: b - a > 900)
        self.assertEqual(n, len(self.recs))
        self.check()

    def test_reddit_pull_422_gives_up_below_min_slice(self):
        import urllib.error
        with self.assertRaises(urllib.error.HTTPError):
            self._sliced_run(lambda a, b: True)

    def test_reddit_pull_other_http_error_not_sliced(self):
        import urllib.error

        def fetch(*a, **k):
            raise urllib.error.HTTPError("u", 500, "boom", None, None)
        with mock.patch.object(reddit_pull, "fetch", fetch), mock.patch("builtins.print"), \
                self.assertRaises(urllib.error.HTTPError):
            reddit_pull.pull("comments", "test", T0, self.end, self.path, None, 0)

    def _urlopen(self, answer, calls):
        """A stand-in for urlopen: answer(after, before) gives the JSON body of a 200 reply."""
        def urlopen(req, timeout=None):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(req.full_url).query)
            after, before = int(q["after"][0]), int(q["before"][0])
            calls.append((after, before))
            return io.BytesIO(json.dumps(answer(after, before)).encode())
        return urlopen

    def test_reddit_pull_busy_in_200_body_slices(self):
        # Dec 25 2026: the same "Timeout" in a 200 body was a BadRequest after the retries and ended the pull
        wide = [dict(r, created_utc=T0 + (r["created_utc"] - T0) * 40) for r in self.recs]
        server, calls, end = Exclusive(wide), [], wide[-1]["created_utc"] + 1

        def answer(a, b):
            if b - a > 900:
                return {"data": None, "error": "Timeout. Maybe slow down a bit"}
            return {"data": server.rows(a, b)}
        with mock.patch("urllib.request.urlopen", self._urlopen(answer, calls)), mock.patch("builtins.print"), \
                mock.patch.dict(reddit_pull.STYLE, {"comments": ("epoch", 100, False)}, clear=True):
            n = reddit_pull.pull("comments", "test", T0, end, self.path, None, 0)
        self.assertEqual(n, len(self.recs))
        self.check()
        self.assertEqual(calls[:6], [(T0 - 1, end)] * 6)      # the back-off came first
        self.assertTrue(any(b < end for _, b in calls), "never sliced")

    def test_reddit_pull_other_error_in_200_body_not_retried(self):
        calls = []
        with mock.patch("urllib.request.urlopen", self._urlopen(lambda a, b: {"error": "no such subreddit"}, calls)), \
                mock.patch.dict(reddit_pull.STYLE, {"comments": ("epoch", 100, False)}, clear=True), \
                self.assertRaises(reddit_pull.BadRequest):
            reddit_pull.pull("comments", "test", T0, self.end, self.path, None, 0)
        self.assertEqual(len(calls), 1)

    def _main(self, pull):
        argv = ["reddit_pull.py", "--subs", "good1", "bad1", "good2", "--kinds", "posts", "--start", "2026-11-01",
                "--end", "2026-11-02", "--out", self.tmp.name]
        out = io.StringIO()
        with mock.patch.object(reddit_pull, "pull", pull), mock.patch("sys.argv", argv), \
                contextlib.redirect_stdout(out):
            rc = reddit_pull.main()
        return rc, out.getvalue(), glob.glob(os.path.join(self.tmp.name, "*", "*.zip"))

    def test_main_failed_sub_exits_1_and_is_listed_last(self):
        # Dec 25 2026: a failed sub was passed over, then "done" and exit 0
        for err in (reddit_pull.BadRequest("no"), urllib.error.URLError("down"), TimeoutError("slow"),
                    http.client.IncompleteRead(b"")):
            with self.subTest(err=type(err).__name__):
                def pull(kind, sub, start, end, path, fields, pause):
                    with open(path, "w", encoding="utf-8") as fh:
                        if sub == "bad1":
                            raise err
                        fh.write("{}\n")
                    return 1
                for z in glob.glob(os.path.join(self.tmp.name, "*", "*.zip")):
                    os.remove(z)
                rc, out, zips = self._main(pull)
                self.assertEqual(rc, 1)
                self.assertEqual(len(zips), 2)                # the subs after the failed one were still pulled
                self.assertEqual(out.splitlines()[-1].strip(), "r/bad1 posts")
                self.assertNotIn("done", out.splitlines())

    def test_main_all_good_exits_0(self):
        def pull(kind, sub, start, end, path, fields, pause):
            open(path, "w").close()
            return 0
        rc, out, zips = self._main(pull)
        self.assertEqual((rc, len(zips), out.splitlines()[-1]), (0, 3, "done"))


if __name__ == "__main__":
    unittest.main()
