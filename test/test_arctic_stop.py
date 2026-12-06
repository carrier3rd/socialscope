"""arctic.stop_reason(): a pull asked to stop (time budget or planned shutdown) stops between pages, keeps every
page it wrote, and a rerun continues without duplicates (added Nov 28 2026)."""
import json
import os
import tempfile
import time
import unittest
import zipfile
from unittest import mock

from socialscope import arctic

START, END = "2026-11-03", "2026-11-04"


def fake_records(n=250):
    t0 = arctic.to_ts(START)
    return [{"id": f"p{i}", "created_utc": t0 + i * 60, "subreddit": "test"} for i in range(n)]


class FakeServer:
    """Answers _search like Arctic Shift: up to 100 records in (after, before), oldest first (both bounds exclusive, as checked live Dec 6 2026)."""

    def __init__(self, records, on_call=None):
        self.records, self.calls, self.on_call = records, 0, on_call

    def __call__(self, kind, filt, after, before, order, fields=None, tries=8, limit="auto"):
        self.calls += 1
        if self.on_call:
            self.on_call(self.calls)
        rows = [r for r in self.records if (after is None or r["created_utc"] > after)
                and (before is None or r["created_utc"] < before)]
        return rows[:100]


class TestStop(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = mock.patch.dict(os.environ, {"RUNGUARD_DIR": os.path.join(self.tmp.name, "status")})
        self.env.start()
        os.environ.pop("RUNGUARD_DEADLINE", None)

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def test_no_signal_no_stop(self):
        self.assertIsNone(arctic.stop_reason())

    def test_deadline_and_request_file(self):
        os.environ["RUNGUARD_DEADLINE"] = str(time.time() - 1)
        self.assertEqual(arctic.stop_reason(), "time budget used up")
        os.environ["RUNGUARD_DEADLINE"] = str(time.time() + 3600)
        self.assertIsNone(arctic.stop_reason())
        d = os.environ["RUNGUARD_DIR"]
        os.makedirs(d)
        with open(os.path.join(d, "stop-request.json"), "w") as f:
            json.dump({"reason": "update", "until_ts": time.time() + 600}, f)
        self.assertEqual(arctic.stop_reason(), "planned shutdown: update")
        with open(os.path.join(d, "stop-request.json"), "w") as f:      # lapsed
            json.dump({"reason": "update", "until_ts": time.time() - 1}, f)
        self.assertIsNone(arctic.stop_reason())

    def test_stops_between_pages_and_resumes(self):
        recs = fake_records()
        out = os.path.join(self.tmp.name, "pulls")

        def stop_after_two(n):
            if n == 2:                               # the budget runs out while the second page is fetched
                os.environ["RUNGUARD_DEADLINE"] = str(time.time() - 1)

        with mock.patch.object(arctic, "_search", FakeServer(recs, stop_after_two)), \
                mock.patch.object(arctic.time, "sleep", lambda s: None):
            made = arctic.pull_subreddits(["test"], START, END, kinds=("posts",), out_dir=out)
        self.assertEqual(made, [])
        folder = os.path.join(out, f"{START}_to_{START}")
        jl = os.path.join(folder, f"r_test_posts_{START}_to_{START}.jsonl")
        lines = open(jl, encoding="utf-8").read().splitlines()
        got = [json.loads(x)["id"] for x in lines]   # both pages whole (the second repeats the edge second, so
        self.assertEqual(got, [r["id"] for r in recs[:len(got)]])   # 99 new), nothing after the stop
        self.assertEqual(len(got), 199)
        os.environ.pop("RUNGUARD_DEADLINE")
        with mock.patch.object(arctic, "_search", FakeServer(recs)), \
                mock.patch.object(arctic.time, "sleep", lambda s: None):
            made = arctic.pull_subreddits(["test"], START, END, kinds=("posts",), out_dir=out)
        self.assertEqual(len(made), 1)
        self.assertFalse(os.path.exists(jl))
        with zipfile.ZipFile(made[0]) as z:
            ids = [json.loads(x)["id"] for x in z.read(z.namelist()[0]).decode().splitlines()]
        self.assertEqual(ids, [r["id"] for r in recs])   # every record once, in order

    def test_not_started_when_stop_requested(self):
        d = os.environ["RUNGUARD_DIR"]
        os.makedirs(d)
        with open(os.path.join(d, "stop-request.json"), "w") as f:
            json.dump({"reason": "reboot", "until_ts": time.time() + 600}, f)
        out = os.path.join(self.tmp.name, "pulls")
        server = FakeServer(fake_records())
        with mock.patch.object(arctic, "_search", server):
            self.assertEqual(arctic.pull_subreddits(["test"], START, END, kinds=("posts",), out_dir=out), [])
        self.assertEqual(server.calls, 0)
        self.assertFalse(os.path.exists(out))


if __name__ == "__main__":
    unittest.main()
