"""Tests for the forward-test lock in scripts/botfinds/weekly_check.py (written Nov 30, 2026). Synthetic data only:
every account, listing, tracker row and pull here is made up in a temporary folder. No real Bot Bouncer file,
tracker or candidate list is opened.

- before the lock opens, a December listing leaves the owner's tracker (and the candidates file) as it was, whether
  it sits in a pull that reaches into December (that file is never opened) or in a pull named for November only
  (the record is dropped on its date)
- a listing outside the locked windows updates the tracker as before
- after the lock opens (Jan 1, 2027 and the results file committed) December listings are read, the drawn
  accounts' January-February listings are dropped until Mar 1, and a missing drawn list stops the check unwritten
- stdout carries no account names
"""
import contextlib, csv, io, json, os, shutil, sys, tempfile, unittest, zipfile
from datetime import date, datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SOCIALSCOPE_SALT", "unit-test-salt")   # a throwaway salt; the project salt is never read
os.environ.setdefault("SOCIALSCOPE_REPO", ROOT)
for d in ("scripts", os.path.join("scripts", "weekly_botcheck"), os.path.join("scripts", "botfinds")):
    sys.path.insert(0, os.path.join(ROOT, d))

import wbc as W  # noqa: E402
import weekly_check as WC  # noqa: E402
from review_merge import TRACK_COLS, write  # noqa: E402

NOON = 12 * 3600
F1, F2 = "docs/forward-test-results.md", "docs/forward-test-2-results.md"
CHECKED = "2026-11-30 11:30"


def at(day):
    return W.ts(day) + NOON


def bb_zip(data, folder, first, last, records):
    """A made-up r/BotBouncer posts pull named for days first..last; records are (name, day, flair)."""
    label = f"{first}_to_{last}"
    d = os.path.join(data, "reddit_pulls", folder, label)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, f"r_BotBouncer_posts_{label}.zip")
    lines = "".join(json.dumps({"id": f"{folder}{i}", "created_utc": at(day), "link_flair_text": flair,
                                "url": f"https://www.reddit.com/user/{name}", "title": f"Overview for {name}",
                                "permalink": f"/r/BotBouncer/comments/{folder}{i}/overview_for_{name}/"}) + "\n"
                    for i, (name, day, flair) in enumerate(records))
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("r_BotBouncer_posts.jsonl", lines)
    return p


def row(name, status="submitted", **kw):
    r = {c: "" for c in TRACK_COLS}
    r.update(account=f"acct_{name}", username=name, status=status, decided_utc="2026-10-01",
             submitted_utc="2026-10-02", bb_checked_utc=CHECKED, **kw)
    return r


NAMES = ["sub_old", "sub_nov", "sub_late_nov", "sub_dec", "sub_dec2", "drawn_sub", "other_sub", "cand_dec", "cand_nov"]


class TestBotfindsLock(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="botfinds_lock_")
        self.data = os.path.join(self.tmp, "data")
        self.bf = os.path.join(self.data, "botfinds")
        os.makedirs(self.bf)
        self.glob = os.path.join(self.data, "reddit_pulls", "bb_*", "*", "r_BotBouncer_posts_*.zip")
        bb_zip(self.data, "bb_oct", "2026-10-01", "2026-10-31", [("sub_old", "2026-10-15", "pending")])
        bb_zip(self.data, "bb_weekly", "2026-11-01", "2026-11-02",
               [("sub_nov", "2026-11-01", "banned"), ("cand_nov", "2026-11-02", "banned")])
        bb_zip(self.data, "bb_weekly", "2026-11-16", "2026-11-30", [("sub_late_nov", "2026-11-20", "banned")])
        # A Monday pull of December: it starts in November and reaches into December.
        self.mixed = bb_zip(self.data, "bb_weekly", "2026-11-23", "2026-12-07",
                            [("sub_dec", "2026-12-03", "banned"), ("sub_old", "2026-11-25", "banned"),
                             ("cand_dec", "2026-12-04", "banned")])
        # Named for November days only, but holding a December record: dropped on its date alone.
        bb_zip(self.data, "bb_misc", "2026-11-10", "2026-11-12", [("sub_dec2", "2026-12-04", "banned")])
        self.track = {r["account"]: r for r in (
            row("sub_old", "pending"), row("sub_nov"), row("sub_late_nov"), row("sub_dec"), row("sub_dec2"),
            row("drawn_sub"), row("other_sub"))}
        self.write_tracker(self.track)
        self.cand = [{"account": "acct_cand_dec", "username": "cand_dec", "score": "0.9", "bb_flair_now": ""},
                     {"account": "acct_cand_nov", "username": "cand_nov", "score": "0.8", "bb_flair_now": ""}]
        write(os.path.join(self.bf, "candidates_private.csv"), list(self.cand[0]), self.cand)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_tracker(self, track):
        write(os.path.join(self.bf, "tracker.csv"), TRACK_COLS, list(track.values()))

    def jan_pull(self):
        bb_zip(self.data, "bb_weekly", "2027-01-04", "2027-01-10",
               [("drawn_sub", "2027-01-06", "banned"), ("other_sub", "2027-01-06", "banned")])

    def run_check(self, day, committed=(), cohort=frozenset()):
        g = W.Guard(repo="unused", now=at(day), committed=lambda rel: rel in committed, cohort=cohort)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = WC.main(guard=g, bb_glob=self.glob, bf=self.bf)
        text = out.getvalue()
        for n in NAMES:
            self.assertNotIn(n, text)                       # counts only on stdout
        return rc, text

    def tracker(self):
        return {r["username"]: r for r in csv.DictReader(open(os.path.join(self.bf, "tracker.csv"), encoding="utf-8"))}

    def cands(self):
        return {r["username"]: r for r in
                csv.DictReader(open(os.path.join(self.bf, "candidates_private.csv"), encoding="utf-8"))}

    def before(self, name):
        return self.track[f"acct_{name}"]

    # --- before the lock opens ---------------------------------------------------------------------------------
    def test_december_listing_leaves_tracker_unchanged(self):
        for day, done in (("2026-12-07", {F1}),            # the next Monday run
                          ("2026-12-28", {F1}),
                          ("2027-01-02", {F1}),            # Jan 1 has come but test 2's results are not committed
                          ("2026-12-31", {F1, F2})):       # results committed, Jan 1 not come
            with self.subTest(day=day):
                self.write_tracker(self.track)
                rc, text = self.run_check(day, done)
                self.assertEqual(rc, 0)
                t = self.tracker()
                self.assertEqual(t["sub_dec"], self.before("sub_dec"))       # Dec listing, in a Dec pull: unchanged
                self.assertEqual(t["sub_dec2"], self.before("sub_dec2"))     # Dec listing, in a Nov-named pull
                self.assertIn("locked: forward test 2", text)
                self.assertEqual(self.cands()["cand_dec"]["bb_flair_now"], "")

    def test_december_pull_is_never_opened(self):
        opened = []
        real = W._bb_records

        def spy(path):
            opened.append(os.path.normpath(path))
            return real(path)
        W._bb_records = spy
        try:
            self.run_check("2026-12-07", {F1})
        finally:
            W._bb_records = real
        self.assertNotIn(os.path.normpath(self.mixed), opened)
        self.assertEqual(len(opened), 4)

    def test_recheck_date_not_moved_while_locked(self):
        self.run_check("2026-12-07", {F1})
        self.assertTrue(all(r["bb_checked_utc"] == CHECKED for r in self.tracker().values()))

    def test_listing_outside_the_lock_updates_normally(self):
        self.run_check("2026-12-07", {F1})                   # test 1's results are in: Nov 3-30 is open
        t = self.tracker()
        for n in ("sub_nov", "sub_late_nov"):
            self.assertEqual(t[n]["status"], "banned")
            self.assertEqual(t[n]["bb_flair"], "banned")
            self.assertEqual(t[n]["banned_since"], "2026-12-07")
            self.assertTrue(t[n]["bb_link"].startswith("https://www.reddit.com/r/BotBouncer/comments/"))
        self.assertEqual(t["sub_nov"]["bb_listed_utc"], "2026-11-01")
        self.assertEqual(t["sub_late_nov"]["bb_listed_utc"], "2026-11-20")
        # sub_old's Nov 25 listing is in the unopened December pull; its October listing is the latest readable.
        self.assertEqual((t["sub_old"]["status"], t["sub_old"]["bb_listed_utc"]), ("pending", "2026-10-15"))
        self.assertEqual(self.cands()["cand_nov"]["bb_flair_now"], "banned")

    def test_before_nov3_listing_updates_while_test1_locked(self):
        self.run_check("2026-11-30")                         # today: test 1's window still locked
        t = self.tracker()
        self.assertEqual((t["sub_nov"]["status"], t["sub_nov"]["bb_listed_utc"]), ("banned", "2026-11-01"))
        self.assertEqual(t["sub_late_nov"], self.before("sub_late_nov"))   # Nov 20: test 1's outcome, locked

    def test_stamps_recheck_date_when_nothing_is_locked(self):
        rc, _ = self.run_check("2026-11-01")                 # before any locked window has begun
        self.assertEqual(rc, 0)
        t = self.tracker()
        self.assertEqual((t["sub_old"]["status"], t["sub_old"]["bb_listed_utc"]), ("pending", "2026-10-15"))
        stamp = datetime.fromtimestamp(at("2026-11-01"), timezone.utc).strftime("%Y-%m-%d %H:%M")
        self.assertNotEqual(stamp, CHECKED)
        self.assertTrue(all(r["bb_checked_utc"] == stamp for r in t.values()))

    def test_never_goes_back_to_an_older_listing(self):
        self.track["acct_sub_old"].update(status="banned", bb_flair="banned", bb_listed_utc="2026-11-25",
                                          banned_since="2026-11-30")
        self.write_tracker(self.track)
        rc, text = self.run_check("2026-12-07", {F1})       # only the Oct 15 "pending" listing is readable
        self.assertEqual(self.tracker()["sub_old"], self.before("sub_old"))
        self.assertIn("kept a newer listing: 1", text)

    def test_december_needs_no_drawn_list(self):
        rc, _ = self.run_check("2026-12-07", {F1}, cohort=None)
        self.assertEqual(rc, 0)

    # --- after the lock opens ----------------------------------------------------------------------------------
    def test_after_lock_opens(self):
        self.jan_pull()
        rc, text = self.run_check("2027-01-12", {F1, F2}, cohort=frozenset({"drawn_sub"}))
        self.assertEqual(rc, 0)
        self.assertNotIn("locked:", text)
        t = self.tracker()
        for n, listed in (("sub_dec", "2026-12-03"), ("sub_dec2", "2026-12-04"), ("sub_old", "2026-11-25"),
                          ("other_sub", "2027-01-06")):
            self.assertEqual((t[n]["status"], t[n]["bb_listed_utc"]), ("banned", listed), n)
        self.assertEqual(t["drawn_sub"]["status"], "submitted")          # a drawn account's January listing: dropped
        self.assertEqual(t["drawn_sub"]["bb_flair"], "")
        self.assertEqual(t["sub_dec"]["bb_checked_utc"], datetime.fromtimestamp(at("2027-01-12"), timezone.utc)
                         .strftime("%Y-%m-%d %H:%M"))
        self.assertEqual(self.cands()["cand_dec"]["bb_flair_now"], "banned")

    def test_drawn_listing_read_from_march(self):
        self.jan_pull()
        self.run_check("2027-03-02", {F1, F2}, cohort=frozenset({"drawn_sub"}))
        self.assertEqual(self.tracker()["drawn_sub"]["status"], "banned")

    def test_missing_drawn_list_stops_unwritten(self):
        self.jan_pull()
        paths = [os.path.join(self.bf, f) for f in ("tracker.csv", "candidates_private.csv")]
        before = [open(p, "rb").read() for p in paths]
        rc, text = self.run_check("2027-01-12", {F1, F2}, cohort=None)
        self.assertEqual(rc, 2)
        self.assertIn("stopped, nothing written", text)
        self.assertIn("drawn list", text)
        self.assertEqual([open(p, "rb").read() for p in paths], before)


if __name__ == "__main__":
    unittest.main()
