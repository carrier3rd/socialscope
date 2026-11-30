"""Kumar et al. 2018's member rule for scripts/crosslinks.py (added Nov 30 2026): the lookback date ranges,
the member table, the 30-day window, the Arctic Shift fields option, and an end-to-end run.
Run from the repo root: python3 -m unittest test.test_crosslinks_members
"""
import csv, gzip, json, os, subprocess, sys, tempfile, unittest, zipfile
from datetime import date, datetime, timezone
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from scripts.crosslinks import kumar_member, load_member_table, lookback_complete
from scripts.member_table import SEALED_TS, SealedData, author_key, build
from scripts.pull_lookback import SEALED, ranges_to_pull
from socialscope import arctic

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SALT = "test-salt-not-real"
DAY = 86400


class Window(unittest.TestCase):
    D = 20000

    def test_edges(self):
        self.assertTrue(kumar_member({self.D - 30}, set(), self.D))
        self.assertFalse(kumar_member({self.D - 31}, set(), self.D))
        self.assertTrue(kumar_member({self.D - 4}, set(), self.D))
        self.assertFalse(kumar_member({self.D - 3}, set(), self.D))   # within 3 days of the link: ignored

    def test_target_comment_excludes(self):
        self.assertFalse(kumar_member({self.D - 10}, {self.D - 20}, self.D))
        self.assertTrue(kumar_member({self.D - 10}, {self.D - 2}, self.D))   # target comment in the ignored days

    def test_lookback_complete(self):
        full = set(range(self.D - 30, self.D - 3))
        self.assertTrue(lookback_complete(full, full, self.D))
        self.assertFalse(lookback_complete(full - {self.D - 15}, full, self.D))


class Ranges(unittest.TestCase):
    def test_merge_and_skip(self):
        s1, s2 = date(2026, 11, 24), date(2026, 12, 1)
        self.assertEqual(ranges_to_pull([s1, s2]), [(date(2026, 10, 25), date(2026, 12, 1))])
        self.assertEqual(ranges_to_pull([s1], [(date(2026, 11, 1), date(2026, 11, 3))]),
                         [(date(2026, 10, 25), date(2026, 11, 1)), (date(2026, 11, 3), date(2026, 11, 24))])

    def test_sealed_never_pulled(self):
        # Nov 3 and Nov 17 lookbacks reach into Oct 6-19; those days are left out with no --skip given.
        got = ranges_to_pull([date(2026, 11, 3), date(2026, 11, 17)])
        self.assertEqual(got, [(date(2026, 10, 4), date(2026, 10, 6)), (date(2026, 10, 20), date(2026, 11, 17))])
        self.assertEqual(SEALED, (date(2026, 10, 6), date(2026, 10, 20)))


class Table(unittest.TestCase):
    def test_build(self):
        with tempfile.TemporaryDirectory() as d:
            salt = os.path.join(d, "salt")
            open(salt, "w").write(SALT + "\n")
            src = os.path.join(d, "r_Src_comments_1970-01-11_to_1970-01-13.jsonl")
            recs = [{"id": "a", "author": "alice", "subreddit": "Src", "created_utc": 10 * DAY + 5},
                    {"id": "b", "author": "alice", "subreddit": "Src", "created_utc": 10 * DAY + 9},
                    {"id": "c", "author": "bob", "subreddit": "dst", "created_utc": 12 * DAY},
                    {"id": "p", "author": "carol", "subreddit": "src", "created_utc": 11 * DAY, "title": "a post"},
                    {"id": "x", "author": "[deleted]", "subreddit": "src", "created_utc": 11 * DAY}]
            open(src, "w").write("\n".join(json.dumps(r) for r in recs))
            out = os.path.join(d, "t.tsv.gz")
            meta = build([src], out, salt)
            rows = gzip.open(out, "rt").read().splitlines()
            self.assertEqual(rows[0], "sub\tauthor_key\tday")
            self.assertEqual(sorted(rows[1:]), sorted([f"src\t{author_key('alice', SALT)}\t10",
                                                       f"dst\t{author_key('bob', SALT)}\t12"]))
            text = gzip.open(out, "rt").read() + open(out + ".meta.json").read()
            for secret in ("alice", "bob", SALT):
                self.assertNotIn(secret, text)
            self.assertEqual(meta["covered_days"], {"dst": [[12, 12]], "src": [[10, 10]]})


class Sealed(unittest.TestCase):
    """Owner's decision, Nov 30 2026: nothing posted Oct 6-19 2026 is read for membership."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.salt = os.path.join(self.tmp.name, "salt")
        open(self.salt, "w").write(SALT)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, recs):
        p = os.path.join(self.tmp.name, name)
        open(p, "w").write("\n".join(json.dumps(r) for r in recs))
        return p

    def test_sealed_file_refused_unopened(self):
        missing = os.path.join(self.tmp.name, "r_Destiny_comments_2026-10-13_to_2026-10-19.zip")   # never created
        with self.assertRaises(SealedData):
            build([missing], os.path.join(self.tmp.name, "t.tsv.gz"), self.salt)

    def test_undated_or_bad_names_refused_unopened(self):
        # Monthly dumps and other names without a parseable range are refused before opening (PC fix, Nov 30 2026).
        out = os.path.join(self.tmp.name, "t.tsv.gz")
        for name in ("RC_2026-10.zst", "misc.jsonl", "r_s_comments_2026-11-03.jsonl",
                     "r_s_comments_2026-11-09_to_2026-11-03.jsonl", "r_s_comments_2026-02-30_to_2026-03-02.jsonl"):
            with self.assertRaises(SealedData, msg=name):
                build([os.path.join(self.tmp.name, name)], out, self.salt)   # never created: not opened
        # A good file does not rescue a bad one in the same build.
        good = self.write("r_s_comments_2026-11-03_to_2026-11-09.jsonl",
                          [{"id": "a", "author": "u", "subreddit": "s", "created_utc": SEALED_TS[1] + 30 * DAY}])
        with self.assertRaises(SealedData):
            build([good, os.path.join(self.tmp.name, "RC_2026-11.zst")], out, self.salt)
        self.assertFalse(os.path.exists(out))
        build([good], out, self.salt)
        self.assertTrue(os.path.exists(out))

    def test_sealed_item_stops_build(self):
        # The name is dated outside the window, but the record inside it is not: the build still stops.
        p = self.write("r_s_comments_2026-11-03_to_2026-11-09.jsonl",
                       [{"id": "a", "author": "u", "subreddit": "s", "created_utc": SEALED_TS[0] + 60}])
        out = os.path.join(self.tmp.name, "t.tsv.gz")
        with self.assertRaises(SealedData):
            build([p], out, self.salt)
        self.assertFalse(os.path.exists(out))

    def test_edges_and_coverage(self):
        # Last second before the seal and first second after it are read; the UTC days touching it never count
        # as covered, so a Nov 3 link is lookback_short and a Nov 24 link with full data is not.
        recs = [{"id": "a", "author": "u", "subreddit": "s", "created_utc": SEALED_TS[0] - 1},
                {"id": "b", "author": "u", "subreddit": "s", "created_utc": SEALED_TS[1]}]
        recs += [{"id": f"f{k}", "author": "f", "subreddit": "s", "created_utc": SEALED_TS[0] - 40 * DAY + k * DAY + 7 * 3600}
                 for k in range(100) if not SEALED_TS[0] - 2 * DAY <= SEALED_TS[0] - 40 * DAY + k * DAY + 7 * 3600 < SEALED_TS[1] + 2 * DAY]
        out = os.path.join(self.tmp.name, "t.tsv.gz")
        build([self.write("r_s_comments_2026-08-27_to_2026-10-05.jsonl", [r for r in recs if r["created_utc"] < SEALED_TS[0]]),
               self.write("r_s_comments_2026-10-20_to_2026-12-31.jsonl", [r for r in recs if r["created_utc"] >= SEALED_TS[1]])],
              out, self.salt)
        _, covered = load_member_table(out)
        cov = covered["s"]
        self.assertFalse(any(d in cov for d in range(SEALED_TS[0] // DAY, SEALED_TS[1] // DAY + 1)))
        nov3, nov24 = int(datetime(2026, 11, 3, 12, tzinfo=timezone.utc).timestamp()) // DAY, \
            int(datetime(2026, 11, 24, 12, tzinfo=timezone.utc).timestamp()) // DAY
        self.assertFalse(lookback_complete(cov, cov, nov3))
        self.assertTrue(lookback_complete(cov, cov, nov24))


class Fields(unittest.TestCase):
    def test_pull_passes_fields(self):
        seen = []
        t0 = arctic.to_ts("2026-11-03")
        recs = [{"id": f"c{i}", "created_utc": t0 + i * 60, "subreddit": "test"} for i in range(5)]
        def fake(kind, filt, after, before, order, fields=None, tries=8, limit="auto"):
            seen.append(fields)
            return [r for r in recs if after <= r["created_utc"] < before][:100]
        with tempfile.TemporaryDirectory() as d, mock.patch.object(arctic, "_search", fake), \
                mock.patch.dict(os.environ, {"RUNGUARD_DIR": os.path.join(d, "status")}):
            made = arctic.pull_subreddits(["test"], "2026-11-03", "2026-11-04", kinds=("comments",), out_dir=d,
                                          fields="id,author,subreddit,created_utc")
            self.assertEqual(len(zipfile.ZipFile(made[0]).read(zipfile.ZipFile(made[0]).namelist()[0]).splitlines()), 5)
        self.assertTrue(seen and all(f == "id,author,subreddit,created_utc" for f in seen))


class EndToEnd(unittest.TestCase):
    """r/src links a thread in r/dst. m1..m3 commented in r/src 10 days before; 'both' commented in r/src and
    r/dst; 'late' commented in r/src only 2 days before (inside the ignored days). m1 comments before the link;
    m2, m3, both and late after. Kumar members: m1, m2, m3, so 1 before and 2 after."""

    def test_run(self):
        L = 20000 * DAY + 12 * 3600
        with tempfile.TemporaryDirectory() as d:
            salt = os.path.join(d, "salt")
            open(salt, "w").write(SALT)
            look = os.path.join(d, "r_x_comments_2024-09-01_to_2024-10-04.jsonl")   # dated names: member_table
            week = os.path.join(d, "r_x_comments_2024-10-03_to_2024-10-05.jsonl")  # refuses undated ones
            lk = [{"id": f"f{s}{k}", "author": "filler", "subreddit": s, "created_utc": L - k * DAY}
                  for s in ("src", "dst") for k in range(1, 33)]   # every day covered in both subs
            lk += [{"id": f"m{u}", "author": u, "subreddit": "src", "created_utc": L - 10 * DAY}
                   for u in ("m1", "m2", "m3", "both")]
            lk += [{"id": "bd", "author": "both", "subreddit": "dst", "created_utc": L - 9 * DAY},
                   {"id": "lt", "author": "late", "subreddit": "src", "created_utc": L - 2 * DAY}]
            open(look, "w").write("\n".join(json.dumps(r) for r in lk))
            wk = [{"id": "aaaaa", "subreddit": "dst", "author": "op", "created_utc": L - 7200, "title": "target", "selftext": ""},
                  {"id": "ccccc", "subreddit": "src", "author": "linker", "created_utc": L, "title": "look", "selftext": "",
                   "url": "https://www.reddit.com/r/dst/comments/aaaaa/target/"}]
            wk += [{"id": f"w{i}", "subreddit": "dst", "author": u, "created_utc": t, "link_id": "t3_aaaaa", "body": "hi"}
                   for i, (u, t) in enumerate([("m1", L - 3600), ("m2", L + 60), ("m3", L + 120), ("both", L + 180),
                                               ("late", L + 240)])]
            open(week, "w").write("\n".join(json.dumps(r) for r in wk))
            table = os.path.join(d, "t.tsv.gz")
            build([look, week], table, salt)
            out = os.path.join(d, "out")
            res = subprocess.run([sys.executable, "scripts/crosslinks.py", week, "-o", out, "--member-table", table,
                                  "--salt", salt], cwd=ROOT, check=True, capture_output=True, text=True)
            self.assertNotIn(SALT, res.stdout + res.stderr)
            self.assertIn("Kumar's 30-day rule", res.stdout)
            (row,) = list(csv.DictReader(open(os.path.join(out, "crosslinks.csv"), encoding="utf-8")))
        self.assertEqual((row["members_before"], row["members_after"]), ("1", "2"))
        self.assertEqual((row["member_rule"], row["lookback_short"], row["mobilized"]), ("kumar", "False", "True"))


if __name__ == "__main__":
    unittest.main()
