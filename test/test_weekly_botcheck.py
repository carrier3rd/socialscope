"""Tests for scripts/weekly_botcheck (written Nov 30, 2026). Synthetic data only: every account, listing and week
here is made up in a temporary folder. No real Bot Bouncer file and no real panel week is opened.

- the lock (wbc.Guard): which listings may be read on which day, and that a locked record's account is never looked at
- the steps (run_week.run), the later bots and the verdict rules (score_week), end to end on a made-up week
- that the memory-light loader gives screen.shortlist the same shortlist as the stock loader
- the completeness check
"""
import csv, json, os, shutil, sys, tempfile, unittest, zipfile
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SOCIALSCOPE_SALT", "unit-test-salt")   # a throwaway salt; the project salt is never read
os.environ.setdefault("SOCIALSCOPE_REPO", ROOT)
for d in ("scripts", os.path.join("scripts", "weekly_botcheck")):
    sys.path.insert(0, os.path.join(ROOT, d))

import wbc as W  # noqa: E402
import completeness  # noqa: E402
import run_week as R  # noqa: E402
import score_week as S  # noqa: E402
import weekly  # noqa: E402
from socialscope import screen  # noqa: E402

NOON = 12 * 3600
F1, F2 = "docs/forward-test-results.md", "docs/forward-test-2-results.md"


def at(day):
    return W.ts(day) + NOON


def bb_zip(data, folder, first, last, records, made=None):
    """A made-up r/BotBouncer posts pull: records are (name, day, flair). `made` is the day it was pulled
    (default: the day after its last day), stored as the file's time."""
    label = f"{first}_to_{last}"
    d = os.path.join(data, "reddit_pulls", folder, label)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, f"r_BotBouncer_posts_{label}.zip")
    lines = "".join(json.dumps({"id": f"bb{i}", "created_utc": at(day), "link_flair_text": flair,
                                "url": f"https://www.reddit.com/user/{name}", "title": f"Overview for {name}"}) + "\n"
                    for i, (name, day, flair) in enumerate(records))
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("r_BotBouncer_posts.jsonl", lines)
    t = at(made or (date.fromisoformat(last) + timedelta(days=1)).isoformat())
    os.utime(p, (t, t))
    return p


def guard(day, committed=(), cohort=frozenset()):
    return W.Guard(repo="unused", now=at(day), committed=lambda rel: rel in committed, cohort=cohort)


LISTINGS = [("old_bot", "2026-10-20", "banned"), ("old_human", "2026-10-21", "organic"),
            ("nov_bot", "2026-11-10", "banned"), ("dec_bot", "2026-12-05", "banned")]
JANUARY = [("jan_bot", "2027-01-10", "banned"), ("jan_cohort", "2027-01-11", "banned")]
PRE = ["old_bot", "old_human"]


class TestGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = self.tmp.name
        self.files = [bb_zip(d, "bb_pre", "2026-10-01", "2026-11-02", LISTINGS[:2]),
                      bb_zip(d, "bb_nov", "2026-11-03", "2026-11-30", LISTINGS[2:3]),
                      bb_zip(d, "bb_dec", "2026-12-01", "2026-12-31", LISTINGS[3:])]
        self.jan = bb_zip(d, "bb_weekly", "2027-01-01", "2027-01-31", JANUARY)
        self.mixed = bb_zip(d, "bb_all", "2026-10-01", "2026-12-31", LISTINGS)

    def tearDown(self):
        self.tmp.cleanup()

    def names(self, g, january=False):
        """What the guard lets through from every pull it will open."""
        return sorted(u for u, _, _ in g.iter_listings(g.readable(self.files + ([self.jan] if january else []))))

    def test_before_dec1_nothing_from_nov3_on(self):
        self.assertEqual(self.names(guard("2026-11-30")), PRE)

    def test_date_alone_does_not_open_a_lock(self):
        self.assertEqual(self.names(guard("2026-12-05")), PRE)            # Dec 1 has come, results not committed
        self.assertEqual(self.names(guard("2026-11-30", {F1})), PRE)      # results committed before the day

    def test_december_stays_locked_until_jan1_and_results(self):
        self.assertEqual(self.names(guard("2026-12-05", {F1})), ["nov_bot"] + PRE)
        self.assertEqual(self.names(guard("2026-12-31", {F1, F2})), ["nov_bot"] + PRE)       # results before Jan 1
        self.assertEqual(self.names(guard("2027-01-02", {F1})), ["nov_bot"] + PRE)           # Jan 1, results missing
        self.assertEqual(self.names(guard("2027-01-02", {F1, F2})), ["dec_bot", "nov_bot"] + PRE)

    def test_january_cohort_listings_masked_until_march(self):
        g = guard("2027-01-20", {F1, F2}, cohort=frozenset({"jan_cohort"}))
        self.assertEqual(self.names(g, january=True), ["dec_bot", "jan_bot", "nov_bot"] + PRE)
        g = guard("2027-03-02", {F1, F2}, cohort=frozenset({"jan_cohort"}))
        self.assertEqual(len(self.names(g, january=True)), 6)

    def test_missing_cohort_list_stops_the_read(self):
        g = W.Guard(repo="unused", now=at("2027-01-20"), committed=lambda rel: True, cohort=None)
        with self.assertRaises(W.Locked):
            list(g.iter_listings([self.jan]))

    def test_locked_account_is_never_looked_at(self):
        """Second layer: even if a pull that mixes open and locked days were read, a locked record is dropped on
        its time alone. (The first layer, file_ok, refuses such a pull outright; it is switched off here.)"""
        seen, real = [], W.USER_RX

        class Spy:
            def search(self, text):
                seen.append(text)
                return real.search(text)
        g = guard("2026-12-05", {F1})
        g.file_ok = lambda path: None
        W.USER_RX = Spy()
        try:
            got = sorted(u for u, _, _ in g.iter_listings([self.mixed]))
        finally:
            W.USER_RX = real
        self.assertEqual(got, ["nov_bot"] + PRE)
        self.assertTrue(seen)
        self.assertFalse([t for t in seen if "dec_bot" in t])

    def test_file_rules(self):
        d = self.tmp.name
        all_nov, all_dec = self.files[1], self.files[2]
        span = bb_zip(d, "bb_weekly", "2026-11-23", "2026-12-07", LISTINGS)
        nodate = os.path.join(d, "r_BotBouncer_posts_latest.zip")
        shutil.copy(all_nov, nodate)
        opened, real = [], W._bb_records
        W._bb_records = lambda path: opened.append(path) or real(path)
        try:
            for f in (all_nov, nodate, span, self.mixed):          # before Dec 1: anything touching Nov 3 or later
                with self.assertRaises(W.Locked):
                    list(guard("2026-11-30").iter_listings([f]))
            g = guard("2026-12-05", {F1})
            for f in (all_dec, nodate, span, self.mixed):          # in December: anything touching December
                with self.assertRaises(W.Locked):
                    list(g.iter_listings([f]))
            with self.assertRaises(W.Locked):   # a refused file in the list stops the read before any file is opened
                list(g.iter_listings([all_nov, all_dec]))
            self.assertEqual(opened, [])
            self.assertEqual(g.readable(self.files + [span, nodate, self.mixed]), self.files[:2])
            self.assertEqual(sorted(u for u, _, _ in g.iter_listings([all_nov])), ["nov_bot"])
            self.assertEqual(opened, [all_nov])
            g = guard("2027-01-02", {F1, F2})
            self.assertEqual(len(g.readable(self.files + [span, nodate, self.mixed])), 6)
        finally:
            W._bb_records = real

    def test_known_cutoff_and_require_open(self):
        g = guard("2026-12-18", {F1})
        self.assertEqual(g.known_cutoff(W.ts("2026-12-08")), W.ts("2026-12-01"))
        self.assertEqual(g.known_cutoff(W.ts("2026-11-24")), W.ts("2026-11-24"))
        with self.assertRaises(W.Locked):
            g.require_open(W.ts("2026-12-01"), W.ts("2026-12-08"), "later bots")
        g.require_open(W.ts("2026-11-24"), W.ts("2026-12-01"), "later bots")
        g = guard("2027-01-08", {F1, F2})
        self.assertEqual(g.known_cutoff(W.ts("2026-12-29")), W.ts("2026-12-29"))
        g.require_open(W.ts("2026-12-01"), W.ts("2026-12-08"), "later bots")

    def test_a_folder_that_is_not_a_repo_keeps_every_lock_closed(self):
        g = W.Guard(repo=self.tmp.name, now=at("2027-06-01"), cohort=frozenset())
        self.assertTrue(g.is_closed("forward test 1") and g.is_closed("forward test 2"))
        self.assertEqual(self.names(g), PRE)

    def test_whole_last_day(self):
        monday = bb_zip(self.tmp.name, "bb_weekly", "2026-11-09", "2026-11-23", [], made="2026-11-23")
        self.assertFalse(W.bb_whole_before([monday], W.ts("2026-11-24")))      # pulled on its own last day
        self.assertTrue(W.bb_whole_before([monday, self.files[1]], W.ts("2026-11-24")))
        self.assertTrue(W.bb_whole_before([self.files[1]], W.ts("2026-12-01")))
        self.assertFalse(W.bb_whole_before([self.files[0]], W.ts("2026-12-01")))

    def test_bb_days(self):
        files = ["r_BotBouncer_posts_2026-07-01_to_2026-07-03.zip", "r_BotBouncer_posts_2026-07-05_to_2026-07-06.zip"]
        self.assertEqual(W.bb_missing_days(files, date(2026, 7, 8)), ["2026-07-04", "2026-07-07"])
        self.assertEqual(W.bb_days(files)[1], date(2026, 7, 6))


class TestWeek(unittest.TestCase):
    def test_tuesday_only(self):
        with self.assertRaises(ValueError):
            W.Week("2026-11-23")
        w = W.Week("2026-11-24", data="x")
        self.assertEqual(w.label, "2026-11-24_to_2026-11-30")
        self.assertEqual(w.t1 - w.t0, 7 * 86400)
        self.assertTrue(w.pull_dir.replace("\\", "/").endswith("reddit_pulls/nov24/2026-11-24_to_2026-11-30"))

    def test_last_complete_week(self):
        self.assertEqual(W.last_complete_week(date(2026, 12, 3)), date(2026, 11, 24))    # Thursday
        self.assertEqual(W.last_complete_week(date(2026, 12, 4)), date(2026, 11, 24))    # Friday
        self.assertEqual(W.last_complete_week(date(2026, 12, 9)), date(2026, 11, 24))    # Wednesday
        self.assertEqual(W.last_complete_week(date(2026, 12, 10)), date(2026, 12, 1))


class TestVerdicts(unittest.TestCase):
    def test_parts(self):
        agg = {"a": 10, "k": 3, "n": 20, "none": None}
        self.assertEqual(S.score_part({"value": "a", "min": 10, "max": 10}, agg)[0], "hit")       # both ends inside
        self.assertEqual(S.score_part({"value": "a", "min": 11}, agg)[0], "miss")
        self.assertEqual(S.score_part({"value": "none", "max": 3}, agg)[0], "unscorable")
        self.assertEqual(S.score_part({"value": "later_active", "max": 3}, agg)[0], "deferred")
        self.assertEqual(S.score_part({"k": "k", "n": "n", "min": 0.15, "max": 0.15}, agg)[0], "hit")
        self.assertEqual(S.score_part({"k": "k", "n": "n", "max": 0.1}, agg)[0], "miss")
        self.assertEqual(S.score_part({"k": "k", "n": "n", "max": 0.1, "min_n": 21}, agg)[0], "unscorable")

    def test_prediction(self):
        agg = {"a": 10, "k": 3, "n": 20}
        hit, miss = {"value": "a", "min": 5}, {"value": "a", "max": 5}
        few, later = {"k": "k", "n": "n", "min_n": 50}, {"value": "later_n", "min": 1}
        v = lambda *parts: S.score_prediction({"parts": list(parts)}, agg)[0]
        self.assertEqual(v(hit), "hit")
        self.assertEqual(v(miss), "miss")
        self.assertEqual(v(hit, miss), "partial")
        self.assertEqual(v(hit, hit), "hit")
        self.assertEqual(v(few), "unscorable")
        self.assertEqual(v(hit, few), "hit")
        self.assertEqual(v(hit, later), "deferred")

    def test_pooled(self):
        pool = {"id": "P1", "k": "later_strict", "n": "later_n", "min": 0.1, "max": 0.5, "reach_n": 20}
        w1 = {"week_start": "2026-11-24", "aggregates": {"later_strict": 2, "later_n": 12}, "pooled": {}}
        r = S.score_pooled(pool, {"later_strict": 1, "later_n": 5}, [w1], "2026-11-24", "2026-12-01")
        self.assertEqual((r["verdict"], r.get("waiting")), ("deferred", None))       # 17 so far
        r = S.score_pooled(pool, {"later_strict": 1, "later_n": 9}, [w1], "2026-11-24", "2026-12-01")
        self.assertEqual(r["verdict"], "hit")                                        # 3/21
        r = S.score_pooled(pool, {"later_strict": 1, "later_n": 9}, [w1], "2026-11-24", "2026-12-08")
        self.assertTrue(r.get("waiting"))                                            # the Dec 1 week is missing
        r = S.score_pooled(pool, {}, [w1], "2026-11-24", "2026-12-01")
        self.assertTrue(r.get("waiting"))                                            # this week's later bots not in
        w1["pooled"] = {"P1": {"verdict": "miss"}}
        r = S.score_pooled(pool, {"later_strict": 9, "later_n": 9}, [w1], "2026-11-24", "2026-12-01")
        self.assertEqual(r["verdict"], "scored earlier")


def row(name, group, strict=0, gate=0, age=1000.0, status="ok"):
    return {"account": "acct_x", "username": name, "group": group, "reasons": "", "status": status, "strict": strict,
            "line2": strict, "line5": strict, "gate": gate, "age_days": age}


class TestAggregate(unittest.TestCase):
    def test_counts_review_and_hold(self):
        rows = [row("K1", "known_bot", 1, 1, 3000), row("K2", "known_bot", 0, 0, 2000), row("K3", "known_bot", 1, 0, 100),
                row("C1", "control", 1), row("C2", "control"), row("C3", "control", status="no items"),
                row("S1", "shortlist", 1, 1), row("S2", "shortlist", 1, 1), row("S3", "shortlist", 1, 1), row("S4", "shortlist")]
        authors = {r["username"].lower() for r in rows} | {"k4", "x"}
        agg, review, held = R.aggregate(rows, authors, {"k1", "k2", "k3", "k4", "gone"}, {"k1", "k2", "k3", "k4", "s1"},
                                        frozenset({"s2", "c1"}), True)
        self.assertEqual((agg["authors_week"], agg["known_active"]), (12, 4))
        self.assertEqual((agg["known_bot_n"], agg["known_bot_strict"], agg["known_bot_gate"]), (3, 2, 1))
        self.assertEqual((agg["control_n"], agg["control_strict"], agg["control_not_scored"]), (2, 1, 1))
        self.assertEqual(agg["ratio_shortlist_control_strict"], 1.5)
        self.assertEqual((agg["known_aged_n"], agg["known_aged_strict"], agg["known_young_n"], agg["known_young_strict"]),
                         (2, 1, 1, 1))
        self.assertEqual(agg["known_flagged_older"], 0)                      # medians: 1,550 days against 2,000 days
        self.assertEqual((agg["review_n"], agg["review_held_for_forward_test_2"]), (2, 1))   # S1 is listed
        self.assertEqual([r["username"] for r in review], ["S3"])
        self.assertEqual([r["username"] for r in held], ["S2"])
        agg, review, held = R.aggregate(rows, authors, set(), set(), frozenset({"s2"}), False)   # after the hold ends
        self.assertEqual((len(review), len(held)), (3, 0))

    def test_ratio_over_zero_is_none(self):
        agg, _, _ = R.aggregate([row("C1", "control"), row("S1", "shortlist", 1)], {"c1", "s1"}, set(), set(),
                                frozenset(), True)
        self.assertIsNone(agg["ratio_shortlist_control_strict"])


# ---------------------------------------------------------------------------------------------------------------
# A made-up panel week
# ---------------------------------------------------------------------------------------------------------------
PEOPLE = [f"Person_{i:03d}" for i in range(400)]
KNOWN = ["Kbot_A", "Kbot_B", "Kbot_C"]
EXTRA = ["Nov_Listed", "LaterBot_One", "Dec_Listed", "Cohort_Acct"]
WORDS = "stream chat clip game take honestly wild funny point context watched edit drama video people think".split()


def make_week(data, start, drop=None, dup=False):
    week = W.Week(start, data)
    os.makedirs(week.pull_dir, exist_ok=True)
    names = PEOPLE + KNOWN + EXTRA
    recs = {(s, k): [] for s in W.SUBS for k in W.KINDS}
    n = 0
    for h in range(168):                                    # something every hour, in every sub
        for si, sub in enumerate(W.SUBS):
            for j in range(2):
                a = names[(h * 7 + si * 13 + j * 101) % len(names)]
                n += 1
                base = {"id": f"i{n}", "author": a, "author_fullname": "t2_" + format(1000 + names.index(a), "x"),
                        "subreddit": sub, "created_utc": week.t0 + h * 3600 + 60 * si + j, "score": 1 if n % 9 else -3}
                if j == 0:
                    recs[(sub, "comments")].append(dict(base, link_id="t3_x", parent_id="t3_x",
                                                        body=" ".join(WORDS[(n + q) % len(WORDS)] for q in range(12))))
                elif h % 12 == 0:
                    recs[(sub, "posts")].append(dict(base, title="a post about " + WORDS[n % len(WORDS)], selftext=""))
    for (sub, kind), rs in recs.items():
        if drop == (sub, kind):
            continue
        if dup and kind == "comments" and sub == "Destiny":
            rs = rs + rs[:3]
        with zipfile.ZipFile(os.path.join(week.pull_dir, f"r_{sub}_{kind}_{week.label}.zip"), "w") as z:
            z.writestr("x.jsonl", "".join(json.dumps(r) + "\n" for r in rs))
    return week


def fake_pull(users, end=None, max_items=None, out_dir=None, name=None, oldest=True, fail=()):
    """Stands in for arctic.pull_user_histories: writes the same files, a small made-up history per account."""
    parts = os.path.join(out_dir, "_parts")
    os.makedirs(parts, exist_ok=True)
    op = os.path.join(out_dir, f"{name}_oldest.json")
    old = json.load(open(op)) if os.path.exists(op) else {}
    t_end = W.ts(end)
    for u in users:
        if u in fail:
            continue
        seed = sum(map(ord, u))
        for kind in W.KINDS:
            with open(os.path.join(parts, f"{u}_{kind}.jsonl"), "w", encoding="utf-8") as fh:
                for i in range(15 + seed % 10):
                    r = {"id": f"{kind[0]}{seed}_{i}", "author": u, "subreddit": ["Destiny", "pics", "nfl"][(seed + i) % 3],
                         "created_utc": t_end - 3600 - i * 86400 * (1 + seed % 5), "score": 2}
                    if kind == "posts":
                        r.update(title="post " + WORDS[(seed + i) % len(WORDS)], selftext="")
                    else:
                        r.update(body=" ".join(WORDS[(seed + i + q) % len(WORDS)] for q in range(9)),
                                 link_id="t3_x", parent_id="t3_x")
                    fh.write(json.dumps(r) + "\n")
            open(os.path.join(parts, f"{u}_{kind}.jsonl.done"), "w").close()
        old[u] = t_end - 86400 * (400 + seed)
    json.dump(old, open(op, "w"))


SPEC = {"name": "Weekly bot check", "document": "docs/weekly-botcheck-design.md",
        "results": "docs/botchecks/{week}-results.md", "weeks": {"from": "2026-11-24"}, "model_sha256": W.MODEL_SHA256,
        "predictions": [
            {"id": "1", "text": "known bots active", "parts": [{"value": "known_active", "min": 1, "max": 10}]},
            {"id": "2", "text": "controls at the strict line",
             "parts": [{"k": "control_strict", "n": "control_n", "max": 1.0}]},
            {"id": "3", "text": "later bots active", "parts": [{"value": "later_active", "min": 0, "max": 5}]}],
        "pooled": [{"id": "P1", "text": "later bots at the strict line, pooled", "k": "later_strict", "n": "later_n",
                    "max": 1.0, "reach_n": 1}]}
REL = "docs/weekly-botcheck-predictions.json"


class TestEndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        self.data, self.repo = os.path.join(t, "data"), os.path.join(t, "repo")
        os.makedirs(os.path.join(self.repo, "docs"))
        os.makedirs(os.path.join(self.repo, "site", "public", "lookup"))
        shutil.copy(os.path.join(ROOT, "site", "public", "lookup", "model.json"),
                    os.path.join(self.repo, "site", "public", "lookup"))
        json.dump(SPEC, open(os.path.join(self.repo, REL), "w"))
        open(os.path.join(self.repo, SPEC["document"]), "w").write("design\n")
        self.week = make_week(self.data, "2026-11-24")
        pre = [(k.lower(), "2026-10-15", "banned") for k in KNOWN]
        pre += [("person_005", "2026-10-16", "organic"), ("never_active", "2026-10-17", "banned")]
        bb_zip(self.data, "bb_pre_oct20", "2026-07-01", "2026-11-02", pre)
        bb_zip(self.data, "bb_nov", "2026-11-03", "2026-11-30",
               [("Nov_Listed", "2026-11-10", "banned"), ("LATERBOT_ONE", "2026-11-25", "pending")])
        self.committed = lambda rel: True
        self.pulled = []

    def bb_pull(self, records):
        """Stands in for score_week.pull_week_listings: the week's own listings, pulled when asked."""
        def pull(week):
            self.pulled.append(week.label)
            return bb_zip(self.data, "bb_botcheck", week.start.isoformat(), week.label[-10:], records)
        return pull

    def tearDown(self):
        self.tmp.cleanup()

    def g(self, day, done=(F1,), cohort=frozenset({"cohort_acct"})):
        return W.Guard(repo=self.repo, now=at(day), committed=lambda rel: rel in done, cohort=cohort)

    def run1(self, day="2026-12-04", **kw):
        return R.run(self.week, REL, repo=self.repo, guard=self.g(day, **kw), pull=fake_pull, committed=self.committed)

    def test_refused_before_dec1_and_nothing_written(self):
        with self.assertRaises(W.Locked):
            self.run1("2026-11-30", done=())
        with self.assertRaises(W.Locked):
            self.run1("2026-12-02", done=())                      # Dec 1 has come but test 1 is not scored
        self.assertFalse(os.path.exists(self.week.work))
        with self.assertRaises(W.Locked):
            weekly.work([self.week], repo=self.repo, guard=self.g("2026-11-30", done=()), pull=fake_pull,
                        committed=self.committed)
        self.week.mark("score")                                   # even with part 1 somehow marked done
        with self.assertRaises(W.Locked):
            S.score(self.week, REL, repo=self.repo, guard=self.g("2026-11-30", done=()), pull=fake_pull)

    def test_refused_without_committed_predictions(self):
        g = self.g("2026-12-04")
        with self.assertRaises(SystemExit):
            R.run(self.week, REL, repo=self.repo, guard=g, pull=fake_pull, committed=lambda rel: False)
        with self.assertRaises(SystemExit):                       # the design document alone uncommitted
            R.run(self.week, REL, repo=self.repo, guard=g, pull=fake_pull, committed=lambda rel: rel == REL)
        with self.assertRaises(SystemExit):                       # the standing spec does not cover Nov 17-23
            R.run(W.Week("2026-11-17", self.data), REL, repo=self.repo, guard=g, pull=fake_pull, committed=self.committed)
        with self.assertRaises(SystemExit):                       # a real folder that is not a git repo: not committed
            R.run(self.week, REL, repo=self.repo, guard=g, pull=fake_pull)
        self.assertFalse(os.path.exists(self.week.work))

    def test_incomplete_pull_stops_before_any_account_is_read(self):
        os.remove(os.path.join(self.week.pull_dir, f"r_dsa_posts_{self.week.label}.zip"))
        self.assertTrue(self.run1().startswith("stopped"))
        self.assertFalse(os.path.exists(self.week.path("known_private.txt")))

    def test_whole_run_then_later_bots_then_write_once(self):
        self.assertEqual(self.run1(), "done")
        st = self.week.state()
        for step in ("manifest", "completeness", "known", "shortlist", "histories", "score"):
            self.assertIn(step, st)
        self.assertEqual(st["known"]["known_cutoff"], "2026-11-24")
        agg = json.load(open(self.week.path("aggregates.json")))
        self.assertEqual(agg["authors_week"], len(PEOPLE + KNOWN + EXTRA))
        self.assertEqual(agg["known_active"], 4)                  # the three October bots and the Nov 10 one
        self.assertEqual(agg["known_bot_n"], 4)
        self.assertEqual(agg["shortlist_n"], agg["control_n"])
        self.assertGreater(agg["shortlist_n"], 0)
        groups = list(csv.DictReader(open(self.week.path("shortlist", "groups.csv"))))
        self.assertEqual(sorted(r["username"] for r in groups if r["group"] == "known_bot"), sorted(KNOWN + ["Nov_Listed"]))
        self.assertEqual(self.run1(), "done")                     # a rerun does nothing new
        self.assertEqual(self.week.state(), st)

        # part 2 on Dec 4: the week's listings are open, but 13 days have not passed since the week's start
        week_listings = self.bb_pull([("laterbot_one", "2026-11-25", "banned"), ("person_010", "2026-11-26", "banned"),
                                      ("person_011", "2026-11-27", "organic")])
        go = lambda day, stamp: S.score(self.week, REL, repo=self.repo, guard=self.g(day), pull=fake_pull,
                                        now_text=stamp, bb_pull=week_listings)
        res, note = go("2026-12-04", "t1")
        self.assertEqual([res["predictions"][i]["verdict"] for i in "123"], ["hit", "hit", "deferred"])
        self.assertIn("on or after 2026-12-07", note)
        self.assertTrue(res["pooled"]["P1"].get("waiting"))
        self.assertEqual(self.pulled, [])

        # Dec 11: the week's listings are pulled. A Monday pull that also holds December days is on disk and
        # must stay unopened.
        mixed = bb_zip(self.data, "bb_weekly", "2026-11-23", "2026-12-07",
                       [("Dec_Listed", "2026-12-03", "banned"), ("person_012", "2026-11-28", "banned")])
        opened, real = [], W._bb_records
        W._bb_records = lambda path: opened.append(path) or real(path)
        agg["known_active"] = 999                                 # tamper: a recorded verdict must not move
        json.dump(agg, open(self.week.path("aggregates.json"), "w"))
        try:
            res, note = go("2026-12-11", "t2")
        finally:
            W._bb_records = real
        self.assertEqual(self.pulled, [self.week.label])
        self.assertNotIn(mixed, opened)
        self.assertEqual([res["predictions"][i]["verdict"] for i in "123"], ["hit", "hit", "hit"])
        self.assertEqual(res["predictions"]["1"]["scored_at"], "t1")
        self.assertEqual(res["predictions"]["3"]["scored_at"], "t2")
        a = res["aggregates"]
        self.assertEqual(a["later_active"], 2)                    # LaterBot_One and Person_010
        self.assertEqual(a["later_n"], 2)
        self.assertEqual(res["pooled"]["P1"]["verdict"], "hit")
        later = list(csv.DictReader(open(self.week.path("later_scored_private.csv"))))
        self.assertIn("LaterBot_One", [r["username"] for r in later])      # spelled as Reddit spells it, so it scores
        self.assertTrue(all(r["status"] == "ok" for r in later))
        self.assertEqual(self.week.state()["results"]["deferred"], 0)
        go("2026-12-12", "t3")                                    # a third run pulls nothing again
        self.assertEqual(self.pulled, [self.week.label])

        # nothing public names an account
        pub = self.week.path("public")
        files = sorted(os.listdir(pub))
        self.assertEqual(files, ["2026-11-24-results.md", "result.json"])
        text = "".join(open(os.path.join(pub, f), encoding="utf-8").read() for f in files)
        text += open(self.week.path("state.json")).read() + open(self.week.path("completeness.json")).read()
        for name in PEOPLE + KNOWN + EXTRA:
            self.assertNotIn(name.lower(), text.lower())
        self.assertIn("**Hit**", open(os.path.join(pub, files[0]), encoding="utf-8").read())

    def test_december_week_uses_dec1_cutoff_and_defers_later_bots(self):
        week = make_week(self.data, "2026-12-08")
        mixed = bb_zip(self.data, "bb_weekly", "2026-11-30", "2026-12-21", [("person_020", "2026-12-03", "banned")])
        pull = self.bb_pull([("person_021", "2026-12-09", "banned")])
        go = lambda day, **kw: S.score(week, REL, repo=self.repo, guard=self.g(day, **kw), pull=fake_pull, bb_pull=pull)
        self.assertEqual(R.run(week, REL, repo=self.repo, guard=self.g("2026-12-18"), pull=fake_pull,
                               committed=self.committed), "done")
        self.assertEqual(week.state()["known"]["known_cutoff"], "2026-12-01")
        self.assertEqual(json.load(open(week.path("aggregates.json")))["known_active"], 4)
        self.assertNotIn("person_020", R.read_names(week.path("listed_private.txt")))    # listed Dec 3: locked
        res, note = go("2026-12-30")
        self.assertEqual(res["predictions"]["3"]["verdict"], "deferred")
        self.assertIn("forward test 2", note)
        res, note = go("2027-01-02")                                                    # its results not committed
        self.assertEqual(res["predictions"]["3"]["verdict"], "deferred")
        self.assertEqual(self.pulled, [])                                               # and nothing was pulled
        self.assertFalse(os.path.exists(week.path("later_scored_private.csv")))
        res, note = go("2027-01-02", done=(F1, F2))
        self.assertEqual(self.pulled, [week.label])
        self.assertEqual(res["predictions"]["3"]["verdict"], "hit")
        self.assertEqual(res["aggregates"]["later_active"], 1)                          # person_021
        self.assertTrue(os.path.exists(mixed))

    def test_known_step_needs_whole_coverage(self):
        os.remove(os.path.join(self.data, "reddit_pulls", "bb_nov", "2026-11-03_to_2026-11-30",
                               "r_BotBouncer_posts_2026-11-03_to_2026-11-30.zip"))
        with self.assertRaises(SystemExit):                       # Nov 3-23 not covered by any readable pull
            self.run1()
        bb_zip(self.data, "bb_weekly", "2026-11-03", "2026-11-23", [], made="2026-11-23")
        with self.assertRaises(SystemExit):                       # covered, but Nov 23 may be cut short
            self.run1()
        self.assertNotIn("known", self.week.state())

    def test_unfinished_histories_stop_the_run(self):
        bad = lambda us, **kw: fake_pull(us, fail=("Kbot_A",), **kw)
        g = self.g("2026-12-04")
        res = R.run(self.week, REL, repo=self.repo, guard=g, pull=bad, committed=self.committed)
        self.assertTrue(res.startswith("stopped: 1 of"))
        self.assertNotIn("score", self.week.state())
        res = R.run(self.week, REL, repo=self.repo, guard=g, pull=bad, committed=self.committed, finalize=True)
        self.assertEqual(res, "done")
        agg = json.load(open(self.week.path("aggregates.json")))
        self.assertEqual((agg["known_bot_n"], agg["known_bot_not_scored"]), (3, 1))

    def test_spec_change_after_start_is_refused(self):
        self.assertEqual(self.run1(), "done")
        res, _ = S.score(self.week, REL.replace("/", "\\"), repo=self.repo, guard=self.g("2026-12-04"), pull=fake_pull)
        self.assertEqual(res["spec"], REL)                        # either slash names the same spec
        json.dump(dict(SPEC, name="changed"), open(os.path.join(self.repo, REL), "w"))
        with self.assertRaises(SystemExit):
            S.score(self.week, REL, repo=self.repo, guard=self.g("2026-12-11"), pull=fake_pull)

    def test_weekly_entry_point(self):
        weeks = weekly.standing_weeks(date(2026, 12, 11), self.data)
        self.assertEqual([w.start.isoformat() for w in weeks], ["2026-11-24", "2026-12-01"])
        rc, line = weekly.work(weeks, repo=self.repo, guard=self.g("2026-12-11"), pull=fake_pull,
                               committed=self.committed, bb_pull=self.bb_pull([]))
        self.assertEqual(rc, 0)
        self.assertIn("2026-11-24: part 1 done", line)
        self.assertIn("2026-12-01: no pull yet", line)
        self.assertIn("results", self.week.state())


class TestShortlistParity(unittest.TestCase):
    def test_slim_loader_gives_the_same_shortlist(self):
        with tempfile.TemporaryDirectory() as t:
            week = make_week(t, "2026-11-24")
            old = screen._known, screen.load_reddit, sys.stdout
            screen._known = lambda a, b: {"kbot_a"}
            sys.stdout = open(os.devnull, "w")
            try:
                screen.shortlist(week.zips(), out_dir=os.path.join(t, "stock"), known_bots="x", max_shortlist=5)
                screen.load_reddit = W.slim_load_reddit
                screen.shortlist(week.zips(), out_dir=os.path.join(t, "slim"), known_bots="x", max_shortlist=5)
            finally:
                sys.stdout.close()
                screen._known, screen.load_reddit, sys.stdout = old
            for f in ("groups.csv", "users_to_pull.txt", "summary.md"):
                a, b = (open(os.path.join(t, d, f), encoding="utf-8").read() for d in ("stock", "slim"))
                self.assertEqual(a, b)
            groups = open(os.path.join(t, "slim", "groups.csv")).read()
            self.assertEqual((groups.count(",shortlist,"), groups.count(",control,"), groups.count(",known_bot,")), (5, 5, 1))


class TestCompleteness(unittest.TestCase):
    def test_whole_week(self):
        with tempfile.TemporaryDirectory() as t:
            out = completeness.check(make_week(t, "2026-11-24"))
            self.assertTrue(out["ok"])
            self.assertEqual((out["zips"], out["kinds"]["comments"]["records"]), (36, 168 * 18))
            self.assertEqual(out["kinds"]["comments"]["duplicate_ids"], 0)
            self.assertNotIn("Person_", json.dumps(out))

    def test_week_edges_are_eastern_midnights_and_clock_change_weeks_fit(self):
        w = W.Week("2026-11-17", data="x")
        self.assertEqual((w.t0, w.t1), (1794891600.0, 1795496400.0))          # Nov 17 and Nov 24, 05:00 UTC (EST)
        self.assertEqual(round((W.Week("2027-03-09", data="x").t1 - W.Week("2027-03-09", data="x").t0) / 3600), 167)
        with tempfile.TemporaryDirectory() as t:
            week = make_week(t, "2027-03-09")              # the clocks go forward on Mar 14, 2027: a 167-hour week
            out = completeness.check(week)
            self.assertEqual((out["hours_in_week"], out["kinds"]["comments"]["outside_week"]), (167, 18))
        with tempfile.TemporaryDirectory() as t:
            out = completeness.check(make_week(t, "2026-11-24"))
            self.assertEqual((out["first_record"], out["week_starts"]), ("2026-11-24 00:00 ET", "2026-11-24 00:00 ET"))
            self.assertEqual(out["last_record"], "2026-11-30 23:17 ET")

    def test_missing_file_duplicates_and_leftovers(self):
        with tempfile.TemporaryDirectory() as t:
            week = make_week(t, "2026-11-24", drop=("ukraine", "posts"), dup=True)
            out = completeness.check(week)
            self.assertFalse(out["ok"])
            self.assertEqual(out["missing"], [f"r_ukraine_posts_{week.label}.zip"])
            self.assertEqual(out["kinds"]["comments"]["duplicate_ids"], 3)
        with tempfile.TemporaryDirectory() as t:
            week = make_week(t, "2026-11-24")
            open(os.path.join(week.pull_dir, "r_dsa_posts_x.jsonl"), "w").close()
            self.assertFalse(completeness.check(week)["ok"])

    def test_record_outside_the_week(self):
        with tempfile.TemporaryDirectory() as t:
            week = make_week(t, "2026-11-24")
            p = os.path.join(week.pull_dir, f"r_dsa_comments_{week.label}.zip")
            with zipfile.ZipFile(p, "a") as z:
                z.writestr("late.jsonl", json.dumps({"id": "zz", "author": "[deleted]", "created_utc": week.t1 + 5}) + "\n")
            out = completeness.check(week)
            self.assertEqual((out["kinds"]["comments"]["outside_week"], out["kinds"]["comments"]["deleted_author"]), (1, 1))
            self.assertFalse(out["ok"])


if __name__ == "__main__":
    unittest.main()
