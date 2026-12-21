"""Regent bug list 2026-12-20, lines B8 and B10 (written Dec 21 2026).

B8: weekly.py's main() must write a STATUS.txt line when a step stops with sys.exit("<reason>") or crashes.
B10: load_bb.py must keep the zips it reads and must skip Bot Bouncer listings created inside the Bot Bouncer lock.
"""
import io, json, os, subprocess, sys, tempfile, unittest, zipfile
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SOCIALSCOPE_REPO", ROOT)   # else common.py puts ~/socialscope (an old clone) on sys.path
sys.path.insert(0, os.path.join(ROOT, "scripts", "weekly_botcheck"))
sys.path.insert(0, ROOT)
try:
    import numpy as np
    import weekly
except ImportError:  # pragma: no cover
    raise unittest.SkipTest("numpy not installed")

from socialscope.arctic import to_ts


class TestWeeklyStatusOnStop(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.status = os.path.join(self.tmp.name, "weekly_botcheck", "STATUS.txt")
        self.p = [mock.patch.object(weekly.C, "DATA", self.tmp.name),
                  mock.patch.object(weekly, "standing_weeks", lambda today: [])]
        for p in self.p:
            p.start()

    def tearDown(self):
        for p in self.p:
            p.stop()
        self.tmp.cleanup()

    def lines(self):
        with open(self.status, encoding="utf-8") as fh:
            return fh.read().splitlines()

    def test_sys_exit_reason_is_logged_with_rc4(self):
        def stop(weeks):
            sys.exit("no readable Bot Bouncer pull covers 3 day(s) before 2026-12-01")
        with mock.patch.object(weekly, "work", stop), mock.patch.object(sys, "argv", ["weekly.py"]):
            rc = weekly.main()
        self.assertEqual(rc, 4)
        last = self.lines()[-1]
        self.assertIn("rc=4 stopped: no readable Bot Bouncer pull", last)

    def test_crash_is_logged_then_raised(self):
        def boom(weeks):
            raise ValueError("secret detail not logged")
        with mock.patch.object(weekly, "work", boom), mock.patch.object(sys, "argv", ["weekly.py"]):
            with self.assertRaises(ValueError):
                weekly.main()
        last = self.lines()[-1]
        self.assertIn("rc=1 crashed: ValueError", last)
        self.assertNotIn("secret", last)

    def test_integer_exit_passes_through(self):
        def quit0(weeks):
            sys.exit(0)
        with mock.patch.object(weekly, "work", quit0), mock.patch.object(sys, "argv", ["weekly.py"]):
            with self.assertRaises(SystemExit):
                weekly.main()

    def test_normal_run_still_logs(self):
        with mock.patch.object(weekly, "work", lambda weeks: (0, "nothing to do")), \
                mock.patch.object(sys, "argv", ["weekly.py"]):
            self.assertEqual(weekly.main(), 0)
        self.assertIn("rc=0 nothing to do", self.lines()[-1])


class TestLoadBB(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = self.tmp.name
        self.salt = os.path.join(d, "salt")
        open(self.salt, "wb").write(b"testsalt")
        self.zip = os.path.join(d, "r_BotBouncer_posts_2026-11-20_to_2026-12-10.zip")
        recs = [
            {"title": "Overview for nov_bot", "link_flair_text": "Banned", "created_utc": to_ts("2026-11-20") + 3600},
            {"title": "Overview for dec_bot", "link_flair_text": "Banned", "created_utc": to_ts("2026-12-05") + 3600},
            {"title": "Overview for edge_bot", "link_flair_text": "Banned", "created_utc": to_ts("2026-12-01")},
            {"title": "Overview for last_nov", "link_flair_text": "Banned", "created_utc": to_ts("2026-12-01") - 1},
            {"title": "Overview for no_time", "link_flair_text": "Banned"},
        ]
        with zipfile.ZipFile(self.zip, "w") as zf:
            zf.writestr("posts.jsonl", "\n".join(json.dumps(r) for r in recs) + "\n")
        self.out = os.path.join(d, "bb_banned.npy")

    def tearDown(self):
        self.tmp.cleanup()

    def test_keeps_zip_and_skips_locked_listings(self):
        r = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "scripts", "brigade_alarm", "load_bb.py"),
                            self.out, self.salt, self.zip], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(self.zip), "load_bb.py deleted its input zip")
        banned = np.load(self.out)
        self.assertEqual(len(banned), 2)                     # nov_bot and last_nov; Dec 1 00:00 ET on is locked
        self.assertIn("locked skipped: 2", r.stdout)
        self.assertIn("no time: 1", r.stdout)
        for name in ("nov_bot", "dec_bot", "edge_bot", "last_nov"):
            self.assertNotIn(name, r.stdout + r.stderr)      # names are never printed


if __name__ == "__main__":
    unittest.main()
