"""Tests for the brigade deep dive (scripts/brigade_alarm/deepdive.py) and the locks (scripts/brigade_alarm/locks.py).
Synthetic data only: the trigger, the queue, the lock guard and the verdict rules. No network (Arctic Shift is faked).
Run from the repo root: python -m pytest -q test/test_brigade_deepdive.py
"""
import gzip, json, os, tempfile, unittest, zipfile

# skip, not error, when the libraries are missing (deepdive.py and brigade_alarm.py need numpy and scipy; Dec 6 2026)
try:
    import numpy as np
    import scipy  # noqa: F401
except ImportError:  # pragma: no cover
    raise unittest.SkipTest("numpy/scipy not installed")

from scripts.brigade_alarm import deepdive as DD
LK = DD.locks   # the same module instance the scripts use (they import "locks" from their folder)
from scripts.brigade_alarm.brigade_alarm import main as alarm_main
from test.test_brigade_alarm_rule import make_compact

SECRET = "SecretUser123"          # a username planted in the raw pulls; must never reach a dossier or the queue
WEEK_START = "2024-10-25"         # make_compact's test week (w4) begins 2024-10-25 00:00 UTC


def alarm(threads, ratio=3.0, excess=15.0, sub="Asmongold", hour=480604):
    return dict(sub=sub, hour_utc=hour, hour_iso="2024-10-29T04:00:00", outsider_accounts=25, expected_accounts=5.0,
                strength_ratio=ratio, strength_excess=excess, threads_outsider_accounts=threads)


class Trigger(unittest.TestCase):
    def test_top_and_five_plus(self):
        c = DD.candidates_from_alarm(alarm([["t3_aaa", 12], ["t3_bbb", 5], ["t3_ccc", 4], ["t3_ddd", 2]]))
        self.assertEqual([(p, r) for p, _, r in c], [("aaa", "top thread"), ("bbb", ">= 5 outsider accounts")])

    def test_ties_at_top_all_count(self):
        c = DD.candidates_from_alarm(alarm([["t3_aaa", 3], ["t3_bbb", 3], ["t3_ccc", 2]]))
        self.assertEqual([p for p, _, _ in c], ["aaa", "bbb"])

    def test_top_thread_under_five_still_candidate(self):
        self.assertEqual(len(DD.candidates_from_alarm(alarm([["t3_aaa", 2], ["t3_bbb", 1]]))), 1)

    def test_super_thresholds(self):
        self.assertTrue(DD.is_super(2.0, 10.0))
        self.assertFalse(DD.is_super(1.99, 50))
        self.assertFalse(DD.is_super(5.0, 9.9))
        self.assertIsNone(DD.is_super(None, 12))
        self.assertTrue(DD.is_super(None, 12, expected=0.0))     # ratio undefined over 0 expected: unbounded
        self.assertFalse(DD.is_super(None, 9, expected=0.0))

    def test_old_results_without_thread_counts_refused(self):
        a = alarm([]); del a["threads_outsider_accounts"]
        with self.assertRaises(ValueError):
            DD.candidates_from_alarm(a)


class Verdict(unittest.TestCase):
    ok = {k: "ok" for k in DD.REQUIRED_SEARCHES}

    def L(self, t, where="Destiny", counted=True):
        return dict(kind="comment in tracked-sub pull", where=where, item_id="t1_x", utc=DD.iso(t), t=t, counted=counted)

    def test_before(self):
        self.assertEqual(DD.verdict([self.L(900), self.L(2000)], 1000, self.ok, False, True, 5)[0], DD.BEFORE)

    def test_after_includes_equal(self):
        self.assertEqual(DD.verdict([self.L(1000)], 1000, self.ok, False, True, 20)[0], DD.AFTER)

    def test_uncounted_links_ignored(self):
        self.assertEqual(DD.verdict([self.L(10, counted=False)], 1000, self.ok, False, True)[0], DD.UNTRACED)

    def test_failed_search_means_insufficient(self):
        st = dict(self.ok, arctic_url_links="failed: Throttled")
        self.assertEqual(DD.verdict([], 1000, st, False, True)[0], DD.INSUFFICIENT)

    def test_link_found_even_if_a_search_failed(self):
        st = dict(self.ok, arctic_url_links="failed: Throttled")
        self.assertEqual(DD.verdict([self.L(500)], 1000, st, False, True, 20)[0], DD.BEFORE)

    def test_clipped_before_wave_means_insufficient(self):
        self.assertEqual(DD.verdict([], 1000, self.ok, True, True)[0], DD.INSUFFICIENT)

    def test_no_thread(self):
        self.assertEqual(DD.verdict([self.L(5)], None, self.ok, False, False)[0], DD.INSUFFICIENT)

    def test_no_burst_with_links(self):
        cat, ev = DD.verdict([self.L(900)], None, self.ok, False, True, 4)
        self.assertEqual(cat, DD.INSUFFICIENT)
        self.assertIn("at most 4", ev)

    def test_untraced_needs_no_wave(self):   # a missing burst only blocks before/after
        self.assertEqual(DD.verdict([], None, self.ok, False, True, 0)[0], DD.UNTRACED)


class Burst(unittest.TestCase):
    """Thread-level wave start (Dec 1 2026): earliest t >= created with >= 5 distinct outsider accounts in [t, t+30 min)."""
    SUB = 0

    def td(self, rows):   # rows: (t, account, home); home 0 = the post's own sub (insider), -1 = no home
        rows = sorted(rows)
        return dict(t=np.array([r[0] for r in rows], np.int64), acc=np.array([r[1] for r in rows], np.int64),
                    home=np.array([r[2] for r in rows], np.int64), sub_code=self.SUB)

    def test_burst_found(self):
        rows = [(100, 1, 3), (5000, 2, 3), (6000, 3, 3), (6100, 4, 3), (6200, 5, 3), (6300, 6, 3), (6400, 6, 3)]
        self.assertEqual(DD.wave_start(self.td(rows), 0), (5000, 5))

    def test_no_burst(self):
        rows = [(i * 2000, i, 3) for i in range(10)]                     # one outsider per 33 minutes
        self.assertEqual(DD.wave_start(self.td(rows), 0), (None, 1))

    def test_insiders_and_no_home_do_not_count(self):
        rows = [(10 * i, i, h) for i, h in enumerate([3, 3, 3, 3, 0, -1, 0])]
        self.assertEqual(DD.wave_start(self.td(rows), 0), (None, 4))

    def test_repeat_account_counts_once(self):
        rows = [(10, 1, 3), (20, 1, 3), (30, 2, 3), (40, 3, 3), (50, 4, 3)]
        self.assertEqual(DD.wave_start(self.td(rows), 0)[0], None)

    def test_four_vs_five(self):
        four = [(1000 + i, i, 3) for i in range(4)]
        self.assertEqual(DD.wave_start(self.td(four), 0), (None, 4))
        self.assertEqual(DD.wave_start(self.td(four + [(1100, 9, 3)]), 0), (1000, 5))

    def test_exact_30_minute_edge(self):
        base = [(1000 + i, i, 3) for i in range(4)]
        self.assertEqual(DD.wave_start(self.td(base + [(1000 + 1800, 9, 3)]), 0), (None, 4))  # t+1800 is outside
        self.assertEqual(DD.wave_start(self.td(base + [(1000 + 1799, 9, 3)]), 0)[0], 1000)   # just inside

    def test_never_before_creation(self):
        rows = [(100 + i, i, 3) for i in range(5)] + [(9000 + i, 10 + i, 3) for i in range(5)]
        self.assertEqual(DD.wave_start(self.td(rows), 0)[0], 100)
        self.assertEqual(DD.wave_start(self.td(rows), 102)[0], 9000)     # comments before creation are ignored

    def test_only_fixed_categories(self):
        self.assertEqual(set(DD.VERDICTS), {DD.BEFORE, DD.AFTER, DD.UNTRACED, DD.INSUFFICIENT})


class Onset(unittest.TestCase):
    H = 1000

    def rec(self, lb):
        return dict(hour_utc=self.H, lookback_hours=[[self.H - k, oa, ex] for k, oa, ex in lb])

    def test_unbroken_run(self):
        # H-1 and H-2 above, H-3 not, H-4 above again: onset = H-2
        r = self.rec([(4, 9, 2.0), (3, 2, 2.0), (2, 5, 2.0), (1, 6, 2.0)])
        self.assertEqual(DD.wave_onset(r), self.H - 2)

    def test_equal_is_not_above(self):
        self.assertEqual(DD.wave_onset(self.rec([(1, 2, 2.0)])), self.H)

    def test_at_most_twelve_hours(self):
        self.assertEqual(DD.wave_onset(self.rec([(k, 9, 1.0) for k in range(14, 0, -1)])), self.H - 12)

    def test_gap_ends_run(self):
        self.assertEqual(DD.wave_onset(self.rec([(3, 9, 1.0), (1, 9, 1.0)])), self.H - 1)

    def test_no_lookback(self):
        self.assertIsNone(DD.wave_onset(dict(hour_utc=self.H)))


class Locks(unittest.TestCase):
    def test_week_names(self):
        self.assertEqual(LK.week_window("oct27")[0], LK.to_ts("2026-10-27"))
        self.assertEqual(LK.week_window("jan05")[0], LK.to_ts("2027-01-05"))
        self.assertEqual(LK.week_window("2026-09-08")[1], LK.to_ts("2026-09-15"))
        self.assertIsNone(LK.week_window("w4"))

    def test_locked_weeks(self):
        # nov03 moved to the open list Dec 17 2026: the owner unlocked the brigade v2 test week for its score of record.
        for w in ("oct13", "oct06", "nov17", "nov24", "dec01", "dec08", "oct05"):   # oct05 runs into Oct 6
            with self.assertRaises(LK.Locked, msg=w):
                LK.require_open(*LK.week_window(w), w)
        for w in ("aug18", "sep08", "sep22", "oct20", "oct27", "nov03", "nov10"):
            LK.require_open(*LK.week_window(w), w)

    def test_clip(self):
        # was Nov 1-4 against the brigade v2 test week; that lock was opened Dec 17 2026, so the sealed reserve is used
        parts, hit = LK.clip(LK.to_ts("2026-10-04"), LK.to_ts("2026-10-08"))
        self.assertEqual(parts, [(LK.to_ts("2026-10-04"), LK.to_ts("2026-10-06"))])
        self.assertEqual([l.name for l in hit], ["sealed reserve"])
        self.assertEqual(LK.clip(LK.to_ts("2026-11-01"), LK.to_ts("2026-11-04"))[1], [])   # unlocked Dec 17 2026
        parts, _ = LK.clip(LK.to_ts("2026-10-05"), LK.to_ts("2026-10-21"))
        self.assertEqual(parts, [(LK.to_ts("2026-10-05"), LK.to_ts("2026-10-06")), (LK.to_ts("2026-10-20"), LK.to_ts("2026-10-21"))])

    def test_file_ok(self):
        self.assertTrue(LK.file_ok("r_Destiny_comments_2026-10-27_to_2026-11-02.zip"))
        self.assertTrue(LK.file_ok("r_Destiny_comments_2026-11-03_to_2026-11-09.zip"))    # unlocked Dec 17 2026
        self.assertFalse(LK.file_ok("r_Destiny_comments_2026-10-13_to_2026-10-19.zip"))
        self.assertFalse(LK.file_ok("r_Destiny_comments_2026-11-10_to_2026-11-17.zip"))   # last day locked
        self.assertFalse(LK.file_ok("r_Destiny_comments.zip"))                              # no dates

    def test_unlock_flag(self):
        l = LK.Lock("x", "2026-11-03", "2026-11-10", "test", unlocked=True)
        self.assertEqual(LK.closed(LK.to_ts("2026-11-04"), LK.to_ts("2026-11-05"), (l,)), [])


class AlarmGuard(unittest.TestCase):
    """brigade_alarm.py refuses a compact dir holding a locked week before it opens any .npz."""

    def run_alarm(self, files, test_week="w4"):
        with tempfile.TemporaryDirectory() as d:
            comp = os.path.join(d, "compact"); os.makedirs(comp)
            make_compact(comp)
            for name, meta in files.items():
                with open(os.path.join(comp, name + ".npz"), "wb") as fh:
                    fh.write(b"not an npz: opening it would fail")
                with open(os.path.join(comp, name + "_meta.json"), "w") as fh:
                    json.dump(meta, fh)
            alarm_main([comp, os.path.join(d, "out"), "--test-week", test_week, "--exclude-weeks", ""])

    def test_locked_week_name(self):
        with self.assertRaises(LK.Locked):
            self.run_alarm({"oct13": {"week": "oct13", "coverage": {}}})   # was nov03 (unlocked Dec 17 2026)

    def test_locked_time_range_under_neutral_name(self):
        t = int(LK.to_ts("2026-10-08"))
        with self.assertRaises(LK.Locked):
            self.run_alarm({"w9": {"week": "w9", "coverage": {"Destiny": {"tmin": t, "tmax": t + 3600}}}})

    def test_undated_week_refused(self):
        with self.assertRaises(LK.Locked):
            self.run_alarm({"w9": {"week": "w9", "coverage": {}}})

    def test_locked_test_week_flag(self):
        with self.assertRaises(LK.Locked):
            self.run_alarm({}, test_week="oct13")   # was nov03 (unlocked Dec 17 2026)


def write_zip(path, rows):
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr(os.path.basename(path)[:-4] + ".jsonl", "\n".join(json.dumps(r) for r in rows) + "\n")


class FakeArctic:
    def __init__(self, fail=False, crossposts=()):
        self.fail, self.crossposts, self.calls = fail, list(crossposts), []

    def __call__(self, endpoint, params):
        self.calls.append((endpoint, dict(params)))
        if self.fail and endpoint == "posts/search":
            raise RuntimeError("server busy")
        if endpoint == "posts/ids":
            return [dict(id=params["ids"], subreddit="Asmongold", created_utc=1729810000, title="Synthetic post",
                         url="https://example.com/clip/123456", num_comments=50, author=SECRET)]
        if "crosspost_parent_id" in params:
            return [p for p in self.crossposts if params["after"] <= p["created_utc"] < params["before"]]
        return []


class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = cls.tmp.name
        cls.comp = os.path.join(d, "compact"); os.makedirs(cls.comp)
        cls.start = make_compact(cls.comp)                 # epoch hour of w4's start; brigade hour = start + 100
        out = os.path.join(d, "out")
        alarm_main([cls.comp, out, "--test-week", "w4", "--exclude-weeks", ""])
        cls.results = os.path.join(out, "results_w4_baseline_total_exnone.json")
        cls.R = json.load(open(cls.results))
        cls.queue = os.path.join(d, "dd", "queue.jsonl")
        cls.info = DD.enqueue(cls.results, cls.queue, week_start=WEEK_START)
        cls.H = (cls.start + 100) * 3600

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def entry(self):
        return next(e for e in DD.read_queue(self.queue) if e["post_id"] == "7pr")

    def pulls(self, name, rows):
        p = os.path.join(self.tmp.name, name); os.makedirs(p, exist_ok=True)
        write_zip(os.path.join(p, "r_Destiny_comments_2024-10-25_to_2024-10-31.zip"), rows)
        return p

    def comment(self, t, body, link_id="t3_zzz", sub="Destiny", cid="c1"):
        return dict(id=cid, author=SECRET, body=body, created_utc=t, link_id=link_id, subreddit=sub)

    # --- trigger + queue on real alarm output ---
    def test_alarm_rows_carry_thread_counts(self):
        row = next(a for a in self.R["rules"]["v2"]["alarms"] if a["hour_utc"] == self.start + 100)
        self.assertEqual(row["threads_outsider_accounts"][0], ["t3_7pr", 20])

    def test_queue_entry(self):
        e = self.entry()
        self.assertEqual((e["sub"], e["week"], e["status"], e["source"]), ("Asmongold", "w4", "queued", "v2 alarm"))
        self.assertTrue(e["super"])
        self.assertTrue(set(e) <= DD.QUEUE_KEYS)
        self.assertEqual(e["alarm_hour"], self.R["rules"]["v2"]["alarms"][0]["hour_iso"])

    def test_enqueue_is_idempotent(self):
        before = DD.read_queue(self.queue)
        DD.enqueue(self.results, self.queue, week_start=WEEK_START)
        self.assertEqual(DD.read_queue(self.queue), before)

    def test_queue_refuses_extra_keys(self):
        with self.assertRaises(ValueError):
            DD.write_queue(os.path.join(self.tmp.name, "q2.jsonl"), [dict(post_id="x", author="someone")])

    # --- guard on the queue ---
    def test_enqueue_locked_week_refused_before_opening(self):
        missing = os.path.join(self.tmp.name, "results_oct13_baseline_total_exaug25.json")   # does not exist; was nov03 (unlocked Dec 17 2026)
        with self.assertRaises(LK.Locked):
            DD.enqueue(missing, os.path.join(self.tmp.name, "q3.jsonl"))

    def test_enqueue_undated_week_refused(self):
        with self.assertRaises(LK.Locked):
            DD.enqueue(self.results, os.path.join(self.tmp.name, "q4.jsonl"))

    def test_as_locked_and_run_refuses(self):
        R = dict(self.R, test_week="oct13")   # was nov03 (unlocked Dec 17 2026)
        p = os.path.join(self.tmp.name, "results_oct13_baseline_total_exaug25.json")
        json.dump(R, open(p, "w"))
        q = os.path.join(self.tmp.name, "q5.jsonl")
        info = DD.enqueue(p, q, as_locked=True)
        self.assertEqual(info["status"], "locked")
        e = DD.read_queue(q)[0]
        self.assertEqual(e["status"], "locked")
        with self.assertRaises(LK.Locked):
            DD.deep_dive(e, self.tmp.name, compact=self.comp, fetch=FakeArctic(), pause=0)
        e["status"] = "queued"                         # even if someone flips the status, the week is still locked
        with self.assertRaises(LK.Locked):
            DD.deep_dive(e, self.tmp.name, compact=self.comp, fetch=FakeArctic(), pause=0)

    # --- deep dive ---
    def dive(self, name, rows, fetch=None, **kw):
        root = os.path.join(self.tmp.name, name)
        cat, ev = DD.deep_dive(self.entry(), root, compact=self.comp, pulls=[self.pulls(name + "_pulls", rows)],
                               fetch=fetch or FakeArctic(), pause=0, bluesky=None, **kw)
        return cat, ev, os.path.join(root, "7pr")

    def ws(self):
        return DD.wave_start(DD.thread_comments(self.comp, self.entry()), 1729810000)[0]

    def test_link_before_wave(self):
        rows = [self.comment(self.ws() - 1800, "lol look https://www.reddit.com/r/Asmongold/comments/7pr/title/", cid="a1"),
                self.comment(self.H + 60, "7pr mentioned inside the thread", link_id="t3_7pr", sub="Asmongold", cid="a2"),
                self.comment(self.ws() - 3600, "unrelated 7prx and x7pr", cid="a3")]
        cat, ev, d = self.dive("before", rows)
        self.assertEqual(cat, DD.BEFORE, ev)
        links = json.load(open(os.path.join(d, "links.json")))
        self.assertEqual(len(links["links"]), 1)                       # token match only; thread-internal apart
        self.assertEqual(links["comments_inside_thread_mentioning_it"], 1)
        for f in os.listdir(d):
            self.assertNotIn(SECRET, open(os.path.join(d, f), encoding="utf-8").read(), f)
        s = open(os.path.join(d, "summary.md"), encoding="utf-8").read()
        for part in ("Wave start (thread)", "first alarm hour", "Sub-wide rise, not used for the verdict", "## Thread timeline", "## Where the outsiders came from", "## Traced links", "## Manual searches",
                     "Destiny", '"7pr"'):
            self.assertIn(part, s)
        self.assertTrue(os.path.exists(os.path.join(d, "timeline.csv")))
        self.assertTrue(os.path.exists(os.path.join(d, "arrivals.csv")))

    def test_link_after_wave(self):
        cat, ev, _ = self.dive("after", [self.comment(self.H + 2 * 3600, "https://redd.it/7pr")])
        self.assertEqual(cat, DD.AFTER, ev)

    def test_crosspost_counts(self):
        fa = FakeArctic(crossposts=[dict(id="xp1", subreddit="Destiny", created_utc=self.ws() - 600)])
        cat, ev, _ = self.dive("xpost", [], fetch=fa)
        self.assertEqual(cat, DD.BEFORE, ev)
        self.assertTrue(any(e == "posts/search" and "url" in p for e, p in fa.calls))

    def test_same_sub_link_not_counted(self):
        cat, _, _ = self.dive("samesub", [self.comment(self.H - 600, "https://redd.it/7pr", sub="Asmongold")])
        self.assertEqual(cat, DD.UNTRACED)

    def test_untraced(self):
        self.assertEqual(self.dive("none", [])[0], DD.UNTRACED)

    def test_failed_search_insufficient(self):
        self.assertEqual(self.dive("fail", [], fetch=FakeArctic(fail=True))[0], DD.INSUFFICIENT)

    def test_no_compact_insufficient(self):
        root = os.path.join(self.tmp.name, "nocompact")
        cat, _ = DD.deep_dive(self.entry(), root, compact=None, fetch=FakeArctic(), pause=0)
        self.assertEqual(cat, DD.INSUFFICIENT)

    def test_alarm_rows_carry_lookback(self):
        row = next(a for a in self.R["rules"]["v2"]["alarms"] if a["hour_utc"] == self.start + 100)
        self.assertEqual([h for h, _, _ in row["lookback_hours"]], list(range(self.start + 88, self.start + 100)))
        for d in self.R["alarms_nb"]:
            self.assertNotIn("lookback_hours", d)

    def test_wave_start_in_brigade_hour(self):
        ws, n = DD.wave_start(DD.thread_comments(self.comp, self.entry()), 1729810000)
        self.assertTrue(self.H <= ws < self.H + 3600)
        self.assertGreaterEqual(n, 5)

    def test_small_wave_links_insufficient(self):
        # the 4-account thread (8888, hour 50) is not a v2 alarm; queue it by hand from the results file
        q = os.path.join(self.tmp.name, "q_small.jsonl")
        DD.add_manual(q, "6uw", "Asmongold", DD.iso((self.start + 50) * 3600)[:-1], "w4", week_start=WEEK_START,
                      results=self.results)
        e = DD.read_queue(q)[0]
        self.assertIsNotNone(e["alarm_hours"][0]["lookback_hours"])
        p = self.pulls("small_pulls", [self.comment((self.start + 50) * 3600 - 5000, "https://redd.it/6uw")])
        cat, ev = DD.deep_dive(e, os.path.join(self.tmp.name, "small"), compact=self.comp, pulls=[p],
                               fetch=FakeArctic(), pause=0)
        self.assertEqual(cat, DD.INSUFFICIENT, ev)
        self.assertIn("fewer than 5", ev)   # 4 accounts in that hour: no 30-minute burst of 5
        self.assertEqual(len(json.load(open(os.path.join(self.tmp.name, "small", "6uw", "links.json")))["links"]), 1)


class BlueskyScan(unittest.TestCase):
    def test_only_open_hours_are_opened(self):
        with tempfile.TemporaryDirectory() as d:
            ok_t = int(LK.to_ts("2026-11-16")) + 3600           # Nov 16, open
            bad_t = int(LK.to_ts("2026-11-18")) + 3600          # Nov 18, locked (keyword study)
            from datetime import datetime, timezone
            def name(t):
                return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H") + ".jsonl.gz"
            ev = dict(did="did:plc:secretperson", time_us=ok_t * 1_000_000 + 5,
                      commit=dict(collection="app.bsky.feed.post", rkey="3abc", record=dict(text="see redd.it/1xab12c")))
            with gzip.open(os.path.join(d, name(ok_t)), "wt", encoding="utf-8") as fh:
                fh.write(json.dumps(ev) + "\n")
            with open(os.path.join(d, name(bad_t)), "wb") as fh:   # not gzip: opening it would raise
                fh.write(b"garbage")
            links, st = DD.scan_bluesky("1xab12c", "Destiny", [(ok_t, bad_t + 3600)], d)
            self.assertEqual(len(links), 1)
            self.assertTrue(st.startswith("ok"))
            self.assertNotIn("secretperson", json.dumps(links))


if __name__ == "__main__":
    unittest.main()
