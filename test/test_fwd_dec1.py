"""Tests for the Dec 1, 2026 forward-test steps (written Nov 30, 2026, during the Dec 1 rehearsal; synthetic data only).

- reddit_pull.day_bounds: --utc-offset -5 makes --end 2026-12-01 stop at Dec 1 00:00 EST, the default is unchanged.
- score_fwd2.spill_by_account: gives each account exactly the records, in the order, that the old all-in-memory
  loop gave, with the same cutoff count, while never holding more than one flush of lines.
- score_fwd1: the verdict rules of docs/forward-test-deviation-2026-11-28.md, the window edges, and that listings
  dated Dec 1 or later never reach the inventory.
"""
import json, math, os, sys, tempfile, unittest, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SOCIALSCOPE_SALT", "unit-test-salt")   # a throwaway salt; the project salt is never read
os.environ.setdefault("SOCIALSCOPE_REPO", ROOT)
for d in ("scripts", os.path.join("scripts", "fwd2"), os.path.join("scripts", "fwd1")):
    sys.path.insert(0, os.path.join(ROOT, d))

import reddit_pull  # noqa: E402
import score_fwd2  # noqa: E402
import score_fwd1 as S1  # noqa: E402
import sums  # noqa: E402
import fwd2 as F  # noqa: E402


class TestDayBounds(unittest.TestCase):
    def test_winter_offset(self):
        self.assertEqual(reddit_pull.day_bounds("2026-11-03", "2026-12-01", -5), (1793682000.0, 1796101200.0))

    def test_default_unchanged(self):
        self.assertEqual(reddit_pull.day_bounds("2026-11-03", "2026-12-01"), (1793678400.0, 1796097600.0))


class TestSpill(unittest.TestCase):
    def test_same_records_as_in_memory(self):
        users = ["alice", "Bob", "carol", "nohist"]
        recs = []
        for i in range(500):
            u = ["alice", "Bob", "carol", "stranger"][i % 4]
            t = F.DATA_CUTOFF - 86400 * (i % 30) + (86400 * 3 if i % 37 == 0 else 0)   # some at/after the cutoff
            recs.append({"id": f"x{i}", "author": u, "created_utc": t, "body": "é " * (i % 5), "n": i})
        with tempfile.TemporaryDirectory() as d:
            zp, jp = os.path.join(d, "posts.zip"), os.path.join(d, "comments.jsonl")
            with zipfile.ZipFile(zp, "w") as z:
                z.writestr("p.jsonl", "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs[:250]) + "{broken")
            with open(jp, "w", encoding="utf-8") as fh:
                fh.write("".join(json.dumps(r) + "\n" for r in recs[250:]))
            # the loop score_fwd2.py had before Nov 30
            import common as C
            by, late0 = {}, 0
            for p in (zp, jp):
                for r in C.iter_jsonl(p):
                    if r.get("author") in set(users):
                        if float(r.get("created_utc") or 0) >= F.DATA_CUTOFF:
                            late0 += 1
                            continue
                        by.setdefault(r["author"], []).append(r)
            tmp = os.path.join(d, "spill")
            os.makedirs(tmp)
            late, records_of = score_fwd2.spill_by_account([zp, jp], users, tmp, flush_bytes=500)
            self.assertEqual(late, late0)
            self.assertGreater(late, 0)
            for u in users:
                self.assertEqual(records_of(u), by.get(u, []))
            self.assertFalse(any(u in n for n in os.listdir(tmp) for u in users))   # no username in a file name


class TestFwd1Rules(unittest.TestCase):
    def test_p1(self):
        self.assertEqual([S1.verdict_p1(n) for n in (9, 10, 60, 61)], ["miss", "hit", "hit", "miss"])

    def test_p2(self):
        self.assertTrue(S1.verdict_p2(0, 42, 0, 1958)[0].startswith("unscorable"))
        self.assertEqual(S1.verdict_p2(0, 42, 3, 1958)[0], "missed")
        v, r = S1.verdict_p2(2, 42, 0, 1958)
        self.assertTrue(v.startswith("held") and r == math.inf)
        self.assertEqual(S1.verdict_p2(1, 42, 4, 1958)[0], "held")      # (1/42)/(4/1958) = 11.7
        self.assertEqual(S1.verdict_p2(1, 42, 5, 1958)[0], "missed")    # 9.3

    def test_p3(self):
        self.assertTrue(S1.verdict_p3(2, 4).startswith("too few"))
        self.assertEqual(S1.verdict_p3(2, 5), "held")     # 40%
        self.assertEqual(S1.verdict_p3(1, 5), "missed")   # 20%
        self.assertEqual(S1.verdict_p3(7, 20), "held")    # 35% exactly
        self.assertEqual(S1.verdict_p3(13, 20), "held")   # 65% exactly

    def test_wilson(self):
        lo, hi = S1.wilson(5, 100)
        self.assertAlmostEqual(lo, 0.0215, places=3)
        self.assertAlmostEqual(hi, 0.1118, places=3)
        self.assertIsNone(S1.wilson(0, 0))

    def test_window_and_dec1_not_read(self):
        day = 86400
        recs = [{"url": f"https://reddit.com/user/d{i}", "link_flair_text": "Pending", "created_utc": S1.WIN_START + i * day + 60}
                for i in range(28)]
        recs.append({"url": "https://reddit.com/user/early", "link_flair_text": "Banned", "created_utc": S1.WIN_START - 1})
        recs.append({"url": "https://reddit.com/user/d0", "link_flair_text": "Banned", "created_utc": S1.WIN_END})
        recs.append({"url": "https://reddit.com/user/d1", "link_flair_text": "Banned", "created_utc": S1.WIN_END - 1})
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "bb.jsonl")
            with open(p, "w") as fh:
                fh.write("".join(json.dumps(r) + "\n" for r in recs))
            keep, c = S1.read_window([p])
            self.assertEqual(c["dec1_or_later_ignored_not_read"], 1)
            self.assertEqual(c["before_nov3_skipped"], 1)
            latest, _ = S1.bi.build_inventory(keep)
            self.assertEqual(latest["d0"][1], "pending")   # the Dec 1 banned listing is not seen
            self.assertEqual(latest["d1"][1], "banned")    # Nov 30 23:59:59 EST is inside
            self.assertNotIn("early", latest)
            with open(p, "w") as fh:
                fh.write("".join(json.dumps(r) + "\n" for r in recs[1:]))
            with self.assertRaises(SystemExit):
                S1.read_window([p])                        # Nov 3 has no listing
            with open(p, "w") as fh:                       # every day, but nothing in the final hour (finding 5)
                fh.write("".join(json.dumps(r) + "\n" for r in recs[:-1]))
            with self.assertRaises(SystemExit):
                S1.read_window([p])


class TestSums(unittest.TestCase):
    def test_write_then_check(self):
        with tempfile.TemporaryDirectory() as d:
            for n in sums.FROZEN:
                open(os.path.join(d, n), "w").write(n)
            sums.write(d, sums.FROZEN)
            self.assertEqual(sums.check(d), 0)
            raw = open(os.path.join(d, "SHA256SUMS.txt"), "rb").read()
            self.assertEqual(raw.count(bytes([10])), 3)
            self.assertNotIn(bytes([13]), raw)
            open(os.path.join(d, "cohort_private.txt"), "w").write("changed")
            self.assertEqual(sums.check(d), 1)


class TestPullRetry(unittest.TestCase):
    def _run(self, errors):
        import io, urllib.error
        from unittest import mock
        calls = []

        class Resp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def fake(req, timeout=None):
            calls.append(1)
            if errors:
                code, body = errors.pop(0)
                raise urllib.error.HTTPError("u", code, "x", {}, io.BytesIO(body.encode()))
            return Resp(json.dumps({"data": [{"id": "a"}]}).encode())
        with mock.patch.object(reddit_pull.urllib.request, "urlopen", fake), mock.patch.object(reddit_pull.time, "sleep"):
            return reddit_pull._get("http://x"), len(calls)

    def test_busy_422_is_retried(self):
        self.assertEqual(self._run([(422, '{"error":"Timeout. Maybe slow down a bit"}')]), ([{"id": "a"}], 2))

    def test_other_422_still_stops(self):
        with self.assertRaises(reddit_pull.BadRequest):
            self._run([(422, '{"error":"bad parameter"}')])


class TestFwd1Spellings(unittest.TestCase):
    def test_lowercase_list_joins_through_history_spelling(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "h.jsonl")
            recs = [{"author": "MixedCase_1", "created_utc": S1.CUTOFF - 5}, {"author": "lower_2", "created_utc": S1.CUTOFF},
                    {"author": "Late_3", "created_utc": S1.CUTOFF + 1}, {"author": "Stranger", "created_utc": 1}]
            open(p, "w").write("".join(json.dumps(r) + "\n" for r in recs))
            sp = S1.spellings(["mixedcase_1", "lower_2", "late_3"], [p])
            self.assertEqual(sp, {"mixedcase_1": "MixedCase_1", "lower_2": "lower_2"})   # after the cutoff: not used
            open(p, "a").write(json.dumps({"author": "MIXEDcase_1", "created_utc": 1}) + "\n")
            with self.assertRaises(SystemExit):
                S1.spellings(["mixedcase_1"], [p])


if __name__ == "__main__":
    unittest.main()
