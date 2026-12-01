"""pull_user_histories: a throttled oldest-item lookup is retried (bounded) and never cached as None, so a rerun asks
again (Argon review 1.4, Nov 30 2026). Made-up account names only."""
import json
import os
import tempfile
import unittest
from unittest import mock

from socialscope import arctic

T_POST, T_COMMENT = 1_500_000_000.0, 1_400_000_000.0


class Server:
    """Fake _search. History pages are empty (the test is about the oldest-item lookup, limit=1).
    busy[kind] = how many oldest-item calls for that kind raise Throttled before it answers."""

    def __init__(self, busy=None, items=True, bad=False):
        self.busy, self.items, self.bad, self.oldest_calls = dict(busy or {}), items, bad, 0

    def __call__(self, kind, filt, after, before, order, fields=None, tries=8, limit="auto"):
        if limit != 1:
            return []
        self.oldest_calls += 1
        if self.busy.get(kind, 0) > 0:
            self.busy[kind] -= 1
            raise arctic.Throttled("Timeout. Maybe slow down a bit")
        if self.bad:
            raise arctic.BadRequest("400: bad request")
        if not self.items:
            return []
        return [{"id": "x", "created_utc": T_POST if kind == "posts" else T_COMMENT}]


class TestOldestThrottle(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = os.path.join(self.tmp.name, "h")
        self.env = mock.patch.dict(os.environ, {"RUNGUARD_DIR": os.path.join(self.tmp.name, "status")})
        self.env.start()
        os.environ.pop("RUNGUARD_DEADLINE", None)
        self.sleeps = []

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def pull(self, server):
        with mock.patch.object(arctic, "_search", server), \
                mock.patch.object(arctic.time, "sleep", self.sleeps.append):
            arctic.pull_user_histories(["fakeuser"], out_dir=self.out, name="t")
        p = os.path.join(self.out, "t_oldest.json")
        return json.load(open(p)) if os.path.exists(p) else {}

    def test_short_throttle_is_retried(self):
        old = self.pull(Server(busy={"posts": 1, "comments": 2}))
        self.assertEqual(old, {"fakeuser": T_COMMENT})
        self.assertEqual(self.sleeps.count(arctic.OLDEST_RETRY_WAITS[0]), 2)

    def test_lasting_throttle_not_cached_then_rerun_fills_it(self):
        n = len(arctic.OLDEST_RETRY_WAITS) + 1
        old = self.pull(Server(busy={"posts": n, "comments": n}))
        self.assertNotIn("fakeuser", old)          # not cached as None
        old = self.pull(Server())                  # the rerun asks again
        self.assertEqual(old, {"fakeuser": T_COMMENT})

    def test_partial_throttle_not_cached(self):
        # posts answer, comments stay busy: caching the posts time alone would make the account look too young
        n = len(arctic.OLDEST_RETRY_WAITS) + 1
        old = self.pull(Server(busy={"comments": n}))
        self.assertNotIn("fakeuser", old)
        self.assertEqual(self.pull(Server()), {"fakeuser": T_COMMENT})

    def test_no_items_is_cached_as_none_once(self):
        self.assertEqual(self.pull(Server(items=False)), {"fakeuser": None})
        again = Server()
        self.assertEqual(self.pull(again), {"fakeuser": None})   # a real "no items" is final
        self.assertEqual(again.oldest_calls, 0)

    def test_bad_request_is_final(self):
        self.assertEqual(self.pull(Server(bad=True)), {"fakeuser": None})
        self.assertEqual(self.sleeps, [])


if __name__ == "__main__":
    unittest.main()
