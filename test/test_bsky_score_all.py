"""The one-command scorer (bluesky/evaluate/score_all.py), its dated snapshot (snapshot.py) and prediction 8
(score_takedowns.py), on planted data. No network, no real accounts, no real data: every DID is made up.

  TestGuard      the date guard: a range that touches the test window is refused without --final, and --final is
                 refused before the labels-settle date (window end + 7 days)
  TestVerdicts   each scorecard line's verdict on planted inputs, hit and miss (and partial / not testable)
  TestTakedowns  prediction 8's two readings
  TestSnapshot   label state at the snapshot time
  TestWorlds     two planted worlds through the whole pipeline (staged Jetstream hours, histories, PLC logs, labels):
                 one scored with --final rules where the planted patterns make the lines hit, one run as a
                 development range where they miss, with planted window rows that must never be read
"""
import datetime as dt
import gzip
import json
import os
import pickle
import random
import sys
import tempfile
import unittest
from pathlib import Path

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "bluesky", "evaluate"))
sys.path.insert(0, os.path.join(REPO, "bluesky"))
sys.path.insert(0, os.path.join(REPO, "test"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bsky_common_guard import own_common  # noqa: E402  (two modules are named `common`)
with own_common():
    try:
        import duckdb
        import pyarrow  # noqa: F401
        import score_all as sa
        import score_takedowns as s8
        import score_window as sw
        import snapshot
        import to_parquet as tp
    except ImportError:
        sa = None
try:
    import numpy as np
    import sklearn  # noqa: F401
    import score_transfer as st
    import test_bsky_score_transfer as tst
except ImportError:
    st = None

DAY, HOUR, MIN = 86_400_000_000, 3_600_000_000, 60_000_000
R0 = int(dt.datetime(2027, 2, 8, tzinfo=dt.timezone.utc).timestamp()) * 1_000_000      # a made-up 21-day range
R1 = R0 + 21 * DAY                                                                      # 2027-03-01
P0, P1, G0, G1 = (f"did:plc:faketarget{i:014d}" for i in range(4))
MOD, SKY = "did:plc:fakemodlabeler0000000", "did:plc:fakeskywatch00000000"
POST = "app.bsky.feed.post"
SKY_VALS = ["suspect-inauthentic", "platform-manipulation", "follow-farming", "bulk-following", "amplifier",
            "engagement-abuse", "inauthentic-fundraising", "spam"]


def cfg(window_start_us):
    d = dt.datetime.fromtimestamp(window_start_us / 1e6, dt.timezone.utc).date()
    return {"window": {"start": d.isoformat(), "end": (d + dt.timedelta(days=21)).isoformat()},
            "sides": {"progressive": [{"did": P0}, {"did": P1}], "government_right": [{"did": G0}, {"did": G1}]},
            "calibration": {"labelers": {
                "bluesky_mod": {"did": MOD, "keep_vals": ["spam", "impersonation", "!takedown"]},
                "skywatch": {"did": SKY, "keep_vals": SKY_VALS, "keep_prefixes": ["repetitive-domain-spam-"]}}}}


def who(pool, n):
    return f"did:plc:fake{pool}{n:019d}"


def iso(us):
    return (dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc) + dt.timedelta(microseconds=us)).strftime(
        "%Y-%m-%dT%H:%M:%S.%fZ")


def uri(did, rkey):
    return f"at://{did}/{POST}/{rkey}"


class World:
    """A made-up live data folder: raw Jetstream hours (staged with normalize's own code), histories, PLC logs,
    label replays, a thread file, the pull ledger."""

    def __init__(self, root):
        self.data = Path(root) / "bluesky"
        self.lines = {}
        self.n = 0
        self.labels = {"bluesky_mod": [], "skywatch": []}
        self.index = []

    def _add(self, did, t, body):
        hour = dt.datetime.fromtimestamp(t / 1e6, dt.timezone.utc).strftime("%Y-%m-%dT%H")
        self.lines.setdefault(hour, []).append(json.dumps({"did": did, "time_us": t, **body}))

    def _rkey(self):
        self.n += 1
        return f"3kfake{self.n:07d}"

    def post(self, did, t, parent=None, root=None, rkey=None):
        rec = {"$type": POST, "text": "some synthetic words about nothing in particular", "createdAt": iso(t)}
        if parent:
            rec["reply"] = {"root": {"uri": root or parent}, "parent": {"uri": parent}}
        rkey = rkey or self._rkey()
        self._add(did, t, {"kind": "commit", "commit": {"operation": "create", "collection": POST, "rkey": rkey,
                                                        "record": rec}})
        return uri(did, rkey)

    def like(self, did, t, subject):
        self._add(did, t, {"kind": "commit", "commit": {
            "operation": "create", "collection": "app.bsky.feed.like", "rkey": self._rkey(),
            "record": {"subject": {"uri": subject}, "createdAt": iso(t)}}})

    def block(self, did, t, target):
        self._add(did, t, {"kind": "commit", "commit": {
            "operation": "create", "collection": "app.bsky.graph.block", "rkey": self._rkey(),
            "record": {"subject": target, "createdAt": iso(t)}}})

    def delete(self, did, t, rkey):
        self._add(did, t, {"kind": "commit", "commit": {"operation": "delete", "collection": POST, "rkey": rkey}})

    def account(self, did, t, status):
        self._add(did, t, {"kind": "account", "account": {"active": status is None, "status": status}})

    def label(self, labeler, subject, val, t, neg=False):
        src = MOD if labeler == "bluesky_mod" else SKY
        self.labels[labeler].append({"seq": len(self.labels[labeler]) + 1, "src": src, "uri": subject, "val": val,
                                     "neg": neg, "cts": iso(t)})

    def history(self, did, fetched, records=None, gone=False):
        d = self.data / "raw" / "histories" / did[-2:]
        d.mkdir(parents=True, exist_ok=True)
        key = did.replace(":", "_")
        if records:
            with gzip.open(d / f"{key}.jsonl.gz", "wt", encoding="utf-8") as f:
                for r in records:
                    f.write(json.dumps(r) + "\n")
        meta = {"gone": True, "pages": 1} if gone else {"gone": False, "pages": 1, "anchor_us": fetched}
        (d / f"{key}.done.json").write_text(json.dumps({**meta, "fetched": iso(fetched)}))

    def records(self, did, n, start_us, target=P0, all_replies=False):
        out = []
        for i in range(n):
            v = {"$type": POST, "text": f"post number {i} about things and other things", "createdAt": iso(start_us + i * 7 * HOUR)}
            if i % 2 or all_replies:
                v["reply"] = {"root": {"uri": uri(target, f"root{i}")}, "parent": {"uri": uri(target, f"root{i}")}}
            out.append({"uri": uri(did, f"k{i:05d}"), "cid": "x", "value": v})
        return out

    def plc(self, did, ops):
        d = self.data / "raw" / "plc" / did[-2:]
        d.mkdir(parents=True, exist_ok=True)
        log = [{"did": did, "createdAt": iso(t), "nullified": False,
                "operation": {"type": "plc_operation", "rotationKeys": ["k1"], "alsoKnownAs": [f"at://{h}"],
                              "services": {"atproto_pds": {"endpoint": "https://pds.example"}}}} for t, h in ops]
        (d / (did.replace(":", "_") + ".json")).write_text(json.dumps(log))

    def thread(self, root_did, rkey, fetched, repliers, t):
        root = uri(root_did, rkey)
        node = {"post": {"uri": root, "author": {"did": root_did}, "indexedAt": iso(t),
                         "record": {"$type": POST, "text": "root", "createdAt": iso(t)}},
                "replies": [{"post": {"uri": uri(d, f"thr{i}"), "author": {"did": d}, "indexedAt": iso(t + MIN),
                                      "record": {"$type": POST, "text": "a reply", "createdAt": iso(t + MIN),
                                                 "reply": {"root": {"uri": root}, "parent": {"uri": root}}}},
                             "replies": []} for i, d in enumerate(repliers)]}
        p = self.data / "raw" / "threads" / root_did.replace(":", "_") / f"{rkey}.json.gz"
        p.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(p, "wt", encoding="utf-8") as f:
            json.dump({"thread": node}, f)
        self.index.append({"uri": root, "fetched": iso(fetched)})

    def flush(self, replay_saved, counts):
        for hour, lines in self.lines.items():
            p = self.data / "raw" / "jetstream" / f"{hour}.jsonl.gz"
            p.parent.mkdir(parents=True, exist_ok=True)
            with gzip.open(p, "wt", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
            tp.stage_jetstream(p, self.data / "processed" / "staging" / "jetstream" / hour)
        for name, rows in self.labels.items():
            d = self.data / "raw" / "labels" / name
            d.mkdir(parents=True, exist_ok=True)
            with gzip.open(d / "labels.jsonl.gz", "wt", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r) + "\n")
            (d / "cursor.json").write_text(json.dumps({"seq": len(rows), "saved": iso(replay_saved)}))
        (self.data / "raw" / "labels" / "skywatch" / "counts.json").write_text(json.dumps(counts))
        if self.index:
            with open(self.data / "raw" / "threads" / "index.jsonl", "w", encoding="utf-8") as f:
                for j in self.index:
                    f.write(json.dumps(j) + "\n")


def plant_common(w, labeled_prog, labeled_gov):
    """1,000 progressive and 400 government/right repliers in threads of 200 to 400 replies; the first labeled_prog
    progressive repliers are Tier A (spam), the first labeled_gov government ones Tier B (amplifier), all with a
    history; 40 unlabeled repliers with a history. Returns the four big progressive thread roots and their times."""
    U, V = [who("u", i) for i in range(1000)], [who("v", i) for i in range(400)]
    big_t = [R0 + d * DAY + 10 * HOUR for d in (8, 10, 12, 14)]
    big = [w.post(P0, t, rkey=f"3kfakebig{i:04d}") for i, t in enumerate(big_t)]
    for i in range(36):                                   # P0's other posts: no replies, so the four are its top 10%
        w.post(P0, R0 + 2 * DAY + 3 * HOUR + i * MIN)
    gov_t = [R0 + 9 * DAY + 10 * HOUR, R0 + 11 * DAY + 10 * HOUR]
    gov = [w.post(G0, t, rkey=f"3kfakegov{i:04d}") for i, t in enumerate(gov_t)]
    for i, d in enumerate(U):
        w.post(d, big_t[i % 4] + 30 * MIN + i, parent=big[i % 4])
    for i, d in enumerate(V):
        w.post(d, gov_t[i % 2] + 30 * MIN + i, parent=gov[i % 2], rkey=f"3kfakevrep{i:03d}")
    for d in U[:labeled_prog]:
        w.label("bluesky_mod", d, "spam", R0 + 15 * DAY)
    for d in V[:labeled_gov]:
        w.label("skywatch", d, "amplifier", R0 + 15 * DAY)
    for i, d in enumerate(U[:labeled_prog] + V[:labeled_gov] + U[100:140]):      # the first labeled is reply-only
        w.history(d, R0 + 20 * DAY, w.records(d, 60, R0 - 100 * DAY, all_replies=i == 0))
    return U, V, big, big_t


def world_hits(root):
    """Planted so that lines 1 to 3, 5, 7, 8 and 10 hit. Scored as a window (--final rules)."""
    w = World(root)
    snap = R1 + 7 * DAY
    U, V, big, big_t = plant_common(w, labeled_prog=10, labeled_gov=2)
    # 8: five taken down (label, then the pull finds nothing), five deactivated; one of those still has a history
    for d in U[10:15]:
        w.label("bluesky_mod", d, "!takedown", R0 + 14 * DAY)
        w.history(d, R0 + 15 * DAY, gone=True)
    for d in U[20:25]:
        w.account(d, R0 + 15 * DAY + 2 * HOUR, "deactivated")
    for d in U[20:24]:
        w.history(d, R0 + 16 * DAY, gone=True)
    w.history(U[24], R0 + 16 * DAY, w.records(U[24], 20, R0 - 50 * DAY))
    # 5: twelve accounts silent for 300 days, a handle change 3 or more days before they resume, 11 thread replies
    for d in U[200:212]:
        w.history(d, R0 + 20 * DAY, [{"uri": uri(d, "old00001"), "cid": "x", "value": {
            "$type": POST, "text": "an old post from long ago", "createdAt": iso(R0 - 300 * DAY)}}])
        w.plc(d, [(R0 - 400 * DAY, "old.bsky.social"), (R0 + 5 * DAY, "new.example"), (snap + DAY, "later.example")])
        for k in range(10):
            w.post(d, big_t[3] + HOUR + k * MIN, parent=big[3])
    # 2: five alarm hours on P0, four of them two hours after a big post; no labeled blocker anywhere
    alarm_h = [t + 2 * HOUR for t in big_t] + [R0 + 18 * DAY + 3 * HOUR]
    for a, t in enumerate(alarm_h):
        for k in range(40):
            w.block(who("w", a * 40 + k), t + k * MIN, P0)
    for a in range(10):
        for k in range(3):
            w.block(who("x", a * 3 + k), R0 + (8 + a) * DAY + 20 * HOUR + k * MIN, P0)
    # 3: sixty accounts that like the same eight posts by three targets, among 100 ordinary likers
    rnd = random.Random(4)
    tposts = [uri((P0, P1, G0, G1)[i % 4], f"3kfakelp{i:05d}") for i in range(40)]
    for a in range(60):
        for p in tposts[:8]:
            w.like(who("l", a), R0 + 9 * DAY + 5 * HOUR + a, p)
    for a in range(60, 160):
        for p in rnd.sample(tposts, rnd.randint(5, 12)):
            w.like(who("l", a), R0 + 9 * DAY + 6 * HOUR + a, p)
    # after the label cutoff: none of this may change the label state at the cutoff
    w.label("bluesky_mod", U[50], "spam", snap + DAY)                    # a new label: not counted
    w.label("bluesky_mod", U[0], "spam", snap + 2 * DAY, neg=True)       # a removal: U[0] still counts
    # after the cutoff, a delete of one government reply: honored by default
    w.delete(V[399], snap + DAY, "3kfakevrep399")
    w.flush(replay_saved=R0, counts={"spam": {"2027-01": 40}, "maga-trump": {"2027-03": 60, "2027-04": 5000},
                                     "neg:spam": {"2027-02": 7}})
    return w


def world_misses(root):
    """Planted so that the same lines miss. Run as a development range: the test window starts at R1, and rows
    planted inside it must never be read."""
    w = World(root)
    U, V, big, big_t = plant_common(w, labeled_prog=2, labeled_gov=4)
    for d in U[20:25]:                                                   # 8: two of five have nothing
        w.account(d, R0 + 15 * DAY + 2 * HOUR, "deactivated")
    for d in U[20:22]:
        w.history(d, R0 + 16 * DAY, gone=True)
    for d in U[22:25]:
        w.history(d, R0 + 16 * DAY, w.records(d, 20, R0 - 50 * DAY))
    t = R0 + 18 * DAY + 3 * HOUR                                         # 2: one alarm, far from any big post,
    for k in range(40):                                                  #    ten of its forty blockers labeled
        w.block(who("w", k), t + k * MIN, P0)
    for k in range(10):
        w.label("skywatch", who("w", k), "amplifier", R0 + DAY)
    for a in range(10):
        for k in range(3):
            w.block(who("x", a * 3 + k), R0 + (8 + a) * DAY + 20 * HOUR + k * MIN, P0)
    w.thread(P0, "3kfakebig0000", R0 + 9 * DAY, [who("q", 0)], big_t[0])  # fetched before the window: read
    # ---- inside the test window (it starts at R1): every one of these must be left unread
    inside = R1 + 5 * HOUR
    for i in range(300):
        d = who("z", i)
        w.post(d, inside + i, parent=uri(G0, "3kfakegov0000"))
        w.label("bluesky_mod", d, "spam", R0 + DAY)                     # labeled before the window, replies inside it
    w.history(who("u", 300), R1 + DAY, w.records(who("u", 300), 20, R0 - 50 * DAY))
    w.thread(P0, "3kfakebig0001", R1 + DAY, [who("q", 1)], big_t[1])
    w.label("bluesky_mod", U[60], "spam", R1 + HOUR)
    w.flush(replay_saved=R0, counts={"spam": {"2027-01": 70}, "maga-trump": {"2027-02": 30, "2027-03": 5000},
                                     "tankie": {"": 999}})
    return w


def fake_models(folder):
    """A small model (a) and model (b), fitted on a synthetic re-pull set (as test_bsky_score_transfer does)."""
    res, fitted = st.reddit_score(tst.fake_repull(seed=2, n=(30, 120, 10, 40)), boot=5, log=lambda *a: None)
    st.save_model_b(fitted, Path(folder) / "model_shared_b.pkl")
    with open(Path(folder) / "model_shared_b.pkl", "rb") as f:
        Pb = pickle.load(f)
    full = fitted["fit"]["full"]
    Pa = {"model": full["model"], "num": tst.NUM, "pwk": tst.PWK, "names": fitted["names"], "ok": full["cols"],
          "threshold_5pct": full["thr"][0.05]}
    return {"P": Pa, "Pb": Pb, "oof_full": full["oof"][fitted["trc"]].tolist()}


# --------------------------------------------------------------------------------------------------- the guard

@unittest.skipIf(sa is None, "pyarrow/duckdb not installed")
class TestGuard(unittest.TestCase):
    """The real config: window Nov 27 to Dec 18 2026 (exclusive), labels settle Dec 25 2026."""

    def setUp(self):
        self.cfg = sa.cm.bc.load_config()
        self.day = sa.cm.day_us

    def refused(self, *a):
        with self.assertRaises(SystemExit) as e:
            sa.check_range(self.cfg, *a)
        self.assertIn("refused", str(e.exception))
        return str(e.exception)

    def test_window_dates(self):
        self.assertEqual(sa.window_us(self.cfg), (self.day("2026-11-27"), self.day("2026-12-18")))
        self.assertEqual(sa.settle_us(self.cfg), self.day("2026-12-25"))

    def test_dev_range_before_the_window_is_allowed(self):
        self.assertEqual(sa.check_range(self.cfg, self.day("2026-11-19"), self.day("2026-11-27"), False,
                                        self.day("2026-11-30")), "dev")

    def test_dev_refuses_any_range_that_reaches_the_window(self):
        late = self.day("2027-06-01")                                    # even long after the window
        for now in (self.day("2026-11-30"), late):
            self.refused(self.day("2026-11-19"), self.day("2026-11-28"), False, now)      # one window day
            self.refused(self.day("2026-11-27"), self.day("2026-12-18"), False, now)      # the window itself
            self.refused(self.day("2026-12-01"), self.day("2026-12-05"), False, now)      # inside it
            self.refused(self.day("2026-11-01"), self.day("2027-01-01"), False, now)      # around it
            self.refused(self.day("2026-12-18"), self.day("2026-12-25"), False, now)      # after it: the copy of
            #                                                             the tables up to that day holds the window

    def test_final_refuses_before_the_settle_date(self):
        ws, we = sa.window_us(self.cfg)
        for now in (self.day("2026-11-30"), self.day("2026-12-18"), self.day("2026-12-25") - 1):
            self.assertIn("2026-12-25", self.refused(ws, we, True, now))
        self.assertEqual(sa.check_range(self.cfg, ws, we, True, self.day("2026-12-25")), "final")

    def test_final_is_the_window_only(self):
        self.refused(self.day("2026-11-19"), self.day("2026-11-27"), True, self.day("2027-01-01"))
        self.refused(self.day("2026-11-27"), self.day("2026-12-11"), True, self.day("2027-01-01"))

    def test_command_line_refuses_before_any_data_is_opened(self):
        nowhere = os.path.join(tempfile.gettempdir(), "no-such-folder-for-score-all")
        for argv, now in ((["--final"], self.day("2026-11-30")),
                          (["--final"], self.day("2026-12-24")),
                          (["--dev", "--end", "2026-11-28"], self.day("2026-11-30")),
                          (["--dev", "--start", "2026-12-01", "--end", "2026-12-02"], self.day("2027-01-05")),
                          (["--final", "--start", "2026-11-28"], self.day("2027-01-05"))):
            with self.assertRaises(SystemExit) as e:
                sa.main(argv + ["--data", nowhere, "--work", nowhere], now_us=now)
            self.assertIn("refused", str(e.exception))
        self.assertFalse(os.path.exists(nowhere))

    def test_run_itself_refuses(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(SystemExit) as e:
                sa.run(Path(d) / "data", Path(d) / "work", self.cfg, self.day("2026-11-27"), self.day("2026-12-18"),
                       final=False, now_us=self.day("2026-11-30"))
            self.assertIn("refused", str(e.exception))
            with self.assertRaises(SystemExit):
                sa.run(Path(d) / "data", Path(d) / "work", self.cfg, self.day("2026-11-27"), self.day("2026-12-18"),
                       final=True, now_us=self.day("2026-12-24"))
            self.assertFalse((Path(d) / "work").exists())

    def test_block_surge_split_is_week_1_for_the_window(self):
        ws, we = sa.window_us(self.cfg)
        self.assertEqual(sa.alarm_start(ws, we), ws + 7 * DAY)


# --------------------------------------------------------------------------------------------------- verdicts

def p1(n_prog, k_prog, n_gov, k_gov):
    groups = {"progressive": {f"p{i}" for i in range(n_prog)}, "government_right": {f"g{i}" for i in range(n_gov)}}
    labeled = {f"p{i}" for i in range(k_prog)} | {f"g{i}" for i in range(k_gov)}
    return sw.prediction_1(groups, labeled, random.Random(1))


@unittest.skipIf(sa is None, "pyarrow/duckdb not installed")
class TestVerdicts(unittest.TestCase):
    def test_1_side(self):
        self.assertEqual(sa.line_1({"p1": p1(1000, 10, 1000, 5)})[0], "hit")           # 1.0% vs 0.5%, ratio 2
        self.assertEqual(sa.line_1({"p1": p1(1000, 30, 1000, 5)})[0], "partial")       # direction; 3.0% out of range
        self.assertEqual(sa.line_1({"p1": p1(1000, 10, 1000, 1)})[0], "partial")       # direction; ratio 10
        self.assertEqual(sa.line_1({"p1": p1(1000, 5, 1000, 0)})[0], "partial")        # direction; no ratio
        self.assertEqual(sa.line_1({"p1": p1(1000, 5, 1000, 10)})[0], "miss")
        self.assertEqual(sa.line_1({"p1": p1(1000, 5, 1000, 5)})[0], "miss")           # equal is not higher
        self.assertEqual(sa.line_1({"p1": p1(1000, 5, 0, 0)})[0], "not testable")

    def test_1_thread_size_is_direction_only(self):
        k = "p1_threads_20_to_500"
        self.assertEqual(sa.line_1_size({k: p1(1000, 30, 1000, 5)})[0], "hit")
        self.assertEqual(sa.line_1_size({k: p1(1000, 5, 1000, 10)})[0], "miss")
        self.assertEqual(sa.line_1_size({k: p1(1000, 10, 0, 0)})[0], "not testable")

    def p2(self, alarms, organic, sa_, so):
        diff = None if sa_ is None or so is None else sa_ - so
        return {"p2": {"2a": {"alarms": alarms, "hit": 3 <= alarms <= 25},
                       "2b": {"organic": organic, "share": organic / alarms if alarms else None,
                              "hit": (organic / alarms >= 0.7) if alarms else None},
                       "2c": {"labeled_share_alarm_hours": sa_, "labeled_share_other_hours": so, "difference": diff,
                              "blockers_alarm_hours": 50 if sa_ is not None else 0, "blockers_other_hours": 80,
                              "hit": (diff < 0.01) if diff is not None else None}}}

    def test_2(self):
        w = self.p2(10, 7, 0.020, 0.015)
        self.assertEqual([sa.line_2a(w)[0], sa.line_2b(w)[0], sa.line_2c(w)[0]], ["hit", "hit", "hit"])
        w = self.p2(26, 18, 0.04, 0.02)                                   # 26 alarms; 69%; 2 points higher
        self.assertEqual([sa.line_2a(w)[0], sa.line_2b(w)[0], sa.line_2c(w)[0]], ["miss", "miss", "miss"])
        self.assertEqual(sa.line_2a(self.p2(2, 2, 0.0, 0.0))[0], "miss")
        self.assertEqual(sa.line_2c(self.p2(5, 5, 0.01, 0.05))[0], "hit")  # lower in alarm hours
        w = self.p2(0, 0, None, None)                                     # no alarms: 2a misses, the rest has no share
        self.assertEqual([sa.line_2a(w)[0], sa.line_2b(w)[0], sa.line_2c(w)[0]], ["miss", "not testable", "not testable"])

    def test_3(self):
        w = {"p3": sw.prediction_3({"groups": 2, "largest_group": 64})}
        self.assertEqual([sa.line_3a(w)[0], sa.line_3b(w)[0]], ["hit", "hit"])
        w = {"p3": sw.prediction_3({"groups": 0, "largest_group": 0})}     # none found: 3b true by default
        self.assertEqual([sa.line_3a(w)[0], sa.line_3b(w)[0]], ["miss", "hit"])
        w = {"p3": sw.prediction_3({"groups": 1, "largest_group": 2000})}
        self.assertEqual([sa.line_3a(w)[0], sa.line_3b(w)[0]], ["hit", "miss"])

    def test_5(self):
        everyone = {f"a{i}" for i in range(5000)}

        def w(n):
            return {"p5": sw.prediction_5([{"did": f"a{i}"} for i in range(n)], everyone)}
        self.assertEqual(sa.line_5(w(40))[0], "hit")                       # 40 accounts, 0.8%
        self.assertEqual(sa.line_5(w(60))[0], "partial")                   # in 10-99 but 1.2%
        self.assertEqual(sa.line_5(w(3))[0], "partial")                    # under 1% but not 10-99
        self.assertEqual(sa.line_5(w(120))[0], "miss")                     # 2.4% and over 99
        self.assertEqual(sa.line_5({"p5": sw.prediction_5([], set())})[0], "not testable")

    def test_7(self):
        def w(n):
            return {"p7": {"tier_a_with_history": n, "range_hit": 10 <= n <= 150, "under_30": n < 30}}
        self.assertEqual([sa.line_7(w(n))[0] for n in (9, 10, 29, 150, 151)], ["miss", "hit", "hit", "hit", "miss"])
        self.assertIn("under 30", sa.line_7(w(12))[1])

    def test_8(self):
        for share, v in ((0.80, "hit"), (0.95, "hit"), (0.799, "miss"), (None, "not testable")):
            self.assertEqual(s8.verdict(share), v)

    def test_10(self):
        vals, pre = sa.sl.WHITELIST_AT_START
        hit = {**sa.sl.score({"spam": {"2026-11": 40}, "tankie": {"2026-11": 60}}, "2026-12", vals, pre), "through_month": "2026-12"}
        miss = {**sa.sl.score({"spam": {"2026-11": 50}, "tankie": {"2026-11": 50}}, "2026-12", vals, pre), "through_month": "2026-12"}
        none = {**sa.sl.score({}, "2026-12", vals, pre), "through_month": "2026-12"}
        self.assertEqual([sa.line_10(x)[0] for x in (hit, miss, none)], ["hit", "miss", "not testable"])

    def test_a_failed_step_is_not_scored(self):
        card = sa.scorecard({}, {"window": "ValueError at x.py:1"})
        self.assertEqual([c["line"] for c in card], list(sa.LINES))
        self.assertTrue(all(c["verdict"] == "not scored" for c in card))
        self.assertIn("| 10 |", sa.markdown(card, "head"))


@unittest.skipIf(sa is None or st is None, "numpy/scikit-learn/duckdb/pyarrow not installed")
class TestTransferVerdicts(unittest.TestCase):
    def scored(self, ro_scores, rest_scores, b_shift):
        rnd = random.Random(3)
        pos = [f"p{i}" for i in range(80)]
        ctl = [f"c{i}" for i in range(300)]
        scores, ronly = {}, {}
        for i, d in enumerate(pos):
            ronly[d] = i < 40
            scores[d] = ((ro_scores if i < 40 else rest_scores)(rnd), rnd.uniform(0.0, 0.6) + b_shift)
        for d in ctl:
            scores[d] = (rnd.uniform(0.0, 0.5), rnd.uniform(0.0, 0.6))
        return st.bluesky_score(pos, ctl, scores, ronly, False, set(), 0.2, [rnd.uniform(0, 0.2) for _ in range(500)],
                                boot=50)

    def test_4a_and_9(self):
        # reply-only positives under the 5% line, the rest above it; (a) weak, (b) a little better: 4a hit, 9 hit
        t = self.scored(lambda r: r.uniform(0.0, 0.19), lambda r: r.uniform(0.45, 0.5), 0.12)
        self.assertEqual(sa.line_4a(t)[0], "hit")
        self.assertTrue(0.50 <= t["9"]["auc_a"] <= 0.65 and 0.58 <= t["9"]["auc_b"] <= 0.75, t["9"])
        self.assertEqual(sa.line_9(t)[0], "hit")
        # reply-only positives caught MORE often; (a) separates far better than its range, (b) is worse than (a)
        t = self.scored(lambda r: 0.9, lambda r: r.uniform(0.0, 0.5), -0.3)
        self.assertEqual(sa.line_4a(t)[0], "miss")
        self.assertEqual(sa.line_9(t)[0], "miss")
        # lower for reply-only, but by less than 10 points (50% against 55%): partial
        pos = [f"p{i}" for i in range(80)]
        scores = {d: ((0.9 if (i < 20 or 40 <= i < 62) else 0.1), 0.5) for i, d in enumerate(pos)}
        scores["c1"] = (0.3, 0.3)
        t = st.bluesky_score(pos, ["c1"], scores, {d: i < 40 for i, d in enumerate(pos)}, False, set(), 0.2,
                             [0.1, 0.2], boot=5)
        self.assertAlmostEqual(t["4a"]["rest_minus_reply_only"], 0.05)
        self.assertEqual(sa.line_4a(t)[0], "partial")
        # no reply-only positives at all: nothing to compare
        t = st.bluesky_score(["p1", "p2"], ["c1"], {"p1": (0.5, 0.5), "p2": (0.1, 0.2), "c1": (0.2, 0.1)},
                             {"p1": False, "p2": False}, False, set(), 0.2, [0.1, 0.2], boot=5)
        self.assertEqual(sa.line_4a(t)[0], "not testable")
        t = st.bluesky_score([], ["c1"], {"c1": (0.2, 0.1)}, {}, False, set(), 0.2, [0.1, 0.2], boot=5)
        self.assertEqual(sa.line_9(t)[0], "not testable")

    def test_4b(self):
        rnd = np.random.default_rng(7)
        n = 400
        y = np.arange(n) < 100
        cols = list(st.SHARED_B) + ["bs_median_reply_minutes", "bs_share_replies_under_10min", "bs_likes_given"]
        for planted, verdict in (("bs_median_reply_minutes", "hit"), ("bs_likes_given", "miss")):
            X = rnd.normal(size=(n, len(cols)))
            X[:, cols.index(planted)] += np.where(y, -3.0, 0.0)
            t = {"positives": 100, "controls": 300, "4b": st.importance_4b(X, y, cols)}
            self.assertEqual(sa.line_4b(t)[0], verdict)
        # a feature nobody has a value for (it used to stop the fit) changes nothing: importance 0, same winner
        X = rnd.normal(size=(n, len(cols)))
        X[:, cols.index("bs_median_reply_minutes")] += np.where(y, -3.0, 0.0)
        before = st.importance_4b(X, y, cols)
        Xn = np.c_[X, np.full(n, np.nan)]
        after = st.importance_4b(Xn, y, cols + ["bs_never_filled"])
        self.assertEqual(after["top_new_feature"], "bs_median_reply_minutes")
        self.assertEqual(dict(after["ranking_new"])["bs_never_filled"], 0.0)
        self.assertEqual(dict(before["ranking_new"]), {k: v for k, v in after["ranking_new"] if k != "bs_never_filled"})
        t = {"positives": 3, "controls": 300, "4b": {"testable": False, "reason": "fewer than 5 positives or controls"}}
        self.assertEqual(sa.line_4b(t)[0], "not testable")


# --------------------------------------------------------------------------------------------------- prediction 8

@unittest.skipIf(sa is None, "pyarrow/duckdb not installed")
class TestTakedowns(unittest.TestCase):
    def test_two_readings(self):
        event = {"a": 100, "b": 100, "c": 100, "d": 100, "e": 100}
        tries = {"a": [(150, True)],                       # tried after: nothing
                 "b": [(50, False), (150, True)],          # had a history before, nothing after
                 "c": [(50, False)],                       # a history from before, never tried after
                 "d": [(150, False)],                      # still retrievable after
                 "e": [(120, True), (160, False)]}         # came back: the newest attempt counts
        out = s8.tally(set(event), event, tries)
        self.assertEqual(out["after_event"], {"tested": 4, "nothing": 2, "untested": 1, "share": 0.5})
        self.assertEqual(out["on_disk"], {"counted": 5, "nothing": 1, "share": 0.2})
        self.assertEqual(s8.tally(set(), {}, {})["after_event"]["share"], None)

    def test_one_pull_recorded_twice(self):
        out = s8.tally({"a"}, {"a": 100}, {"a": [(150, True), (150, True)]})
        self.assertEqual(out["after_event"]["nothing"], 1)


# --------------------------------------------------------------------------------------------------- label state

@unittest.skipIf(sa is None, "pyarrow/duckdb not installed")
class TestSnapshot(unittest.TestCase):
    def test_label_state_at_the_snapshot_time(self):
        with tempfile.TemporaryDirectory() as d:
            w = World(d)
            a, b, c, e = (who("u", i) for i in range(4))
            w.label("bluesky_mod", a, "spam", R0)
            w.label("bluesky_mod", a, "spam", R1 + DAY, neg=True)          # removed after the snapshot: stands
            w.label("bluesky_mod", b, "spam", R0)
            w.label("bluesky_mod", b, "spam", R0 + DAY, neg=True)          # removed before it: gone
            w.label("bluesky_mod", c, "spam", R1 + DAY)                    # made after it: not there
            w.label("bluesky_mod", uri(e, "x"), "spam", R0)                # a post label: not an account's
            w.label("bluesky_mod", who("u", 9), "spam", R0)                # an account not in the tables
            w.flush(R0, {})
            rows, n = snapshot.labels_at(w.data, R1, {a, b, c, e})
            got = {(r["uri_or_did"], r["neg"]) for r in rows}
            self.assertEqual(got, {(a, False), (b, True)})
            self.assertEqual(n["events_kept"], 3)

    def test_a_live_data_folder_is_never_cleared(self):
        with tempfile.TemporaryDirectory() as d:
            live = Path(d) / "bluesky"
            (live / "raw" / "jetstream").mkdir(parents=True)
            with self.assertRaises(ValueError):
                snapshot.clear(live)
            with self.assertRaises(ValueError):
                snapshot.build(live, live / "inside", {}, R1)


# --------------------------------------------------------------------------------------------------- whole pipeline

@unittest.skipIf(sa is None or st is None, "numpy/scikit-learn/duckdb/pyarrow not installed")
class TestWorlds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.models = fake_models(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def verdicts(self, out):
        return {c["line"]: c["verdict"] for c in out["scorecard"]}

    def test_final_run_on_the_world_planted_to_hit(self):
        w = world_hits(self.root / "hits")
        c = cfg(R0)                                                       # the window is the planted range
        work = self.root / "hits_work"
        snap = R1 + 7 * DAY
        run = lambda now, **k: sa.run(w.data, work, c, R0, R1, final=True, now_us=now, models=self.models,   # noqa: E731
                                      boot=40, use_extra=False, log=lambda *a, **kk: None, **k)
        with self.assertRaises(SystemExit) as e:                          # the day before the labels settle
            run(snap - 1)
        self.assertIn("refused", str(e.exception))
        with self.assertRaises(SystemExit) as e:                          # settled, but the replays are older
            run(snap + 3 * DAY)
        self.assertIn("label replay", str(e.exception))
        for name in ("bluesky_mod", "skywatch"):
            (w.data / "raw" / "labels" / name / "cursor.json").write_text(json.dumps({"seq": 1, "saved": iso(snap + 3 * DAY)}))
        out = run(snap + 3 * DAY + HOUR)
        self.assertEqual(out["errors"], {})
        self.assertEqual(out["mode"], "final")
        d = out["details"]
        win = d["window"]
        self.assertEqual(win["in_thread_repliers"], {"progressive": 1000, "government_right": 399})   # one deleted
        self.assertEqual(win["p1"]["labeled"], {"progressive": 15, "government_right": 2})  # U[0] stands, U[50] is not
        self.assertEqual(win["p1_threads_20_to_500"]["repliers"], {"progressive": 1000, "government_right": 399})
        self.assertEqual(win["p2"]["2a"]["alarms"], 5)
        self.assertEqual(win["p2"]["2b"]["organic"], 4)
        self.assertEqual(win["p3"]["3a"]["groups"], 1)
        self.assertEqual(win["p5"]["matched"], 12)
        self.assertEqual(win["p7"]["tier_a_with_history"], 10)
        self.assertEqual(win["inactive_unlabeled_in_thread"], 5)
        p8 = d["takedowns"]
        self.assertEqual((p8["accounts"], p8["through_takedown"], p8["stopped_resolving"]), (10, 5, 5))
        self.assertEqual(p8["after_event"], {"tested": 10, "nothing": 9, "untested": 0, "share": 0.9})
        self.assertEqual(d["labels"]["label_events"], 100)                 # 2027-04 is after the cutoff month
        t = d["transfer"]
        self.assertEqual(t["positives"], 12)                               # 10 Tier A + 2 Tier B with a history
        self.assertGreaterEqual(t["controls"], 40)
        self.assertEqual(t["counts"]["feature_errors"], 0)
        self.assertIn("not reported", t["tier_a_only"])                    # 10 Tier A with a history: under 30
        self.assertTrue(t["4b"]["testable"])
        v = self.verdicts(out)
        for line in ("1", "1, thread size", "2a", "2b", "2c", "3a", "3b", "5", "7", "8", "10"):
            self.assertEqual(v[line], "hit", line)
        for line in ("4a", "4b", "9"):
            self.assertIn(v[line], ("hit", "partial", "miss"), line)
        self.assertEqual(list(v), list(sa.LINES))
        man = out["snapshot"]
        self.assertTrue(man["deletes_through_now"])
        self.assertEqual(man["jetstream_hours_deletes_only"], 1)
        self.assertEqual(man["plc_operations_after_snapshot"], 12)
        # what is written: the scorecard, counts only; the private copy of the tables is gone
        text = (work / "scorecard_final.json").read_text(encoding="utf-8")
        md = (work / "scorecard_final.md").read_text(encoding="utf-8")
        self.assertNotIn("did:", text)
        self.assertNotIn("did:", md)
        self.assertEqual(md.count("\n| "), 15)                              # the header row and 14 lines
        self.assertFalse((work / "snapshot" / "processed").exists())
        self.assertTrue((work / "private" / "dormant_hijack_final.json").exists())
        self.assertEqual(t["reply_only_positives"], 1)
        # the same world with deletes read only up to the cutoff (--deletes-at-cutoff): the deleted reply is back
        snapshot.build(w.data, work / "snapshot", c, snap, deletes_through_now=False, log=lambda *a, **k: None)
        con = sw.cm.connect(work / "snapshot")
        sw.cm.register_targets(con, c)
        self.assertEqual(len(sw.in_thread_repliers(con, work / "snapshot", R0, R1)["government_right"]), 400)
        con.close()
        snapshot.clear(work / "snapshot")

    def test_dev_run_on_the_world_planted_to_miss_never_reads_the_window(self):
        w = world_misses(self.root / "misses")
        c = cfg(R1)                                                       # the test window starts where the range ends
        work = self.root / "misses_work"
        kw = dict(models=self.models, boot=40, use_extra=False, log=lambda *a, **k: None)
        for end in (R1 + DAY, R1 + 21 * DAY, R1 + 40 * DAY):               # into, over and past the window: refused
            with self.assertRaises(SystemExit) as e:
                sa.run(w.data, work, c, R0, end, now_us=R1 + 400 * DAY, **kw)
            self.assertIn("refused", str(e.exception))
        self.assertFalse(work.exists())
        out = sa.run(w.data, work, c, R0, R1, now_us=R1 + 2 * DAY, keep_snapshot=True, **kw)
        self.assertEqual(out["errors"], {})
        self.assertEqual(out["mode"], "dev")
        self.assertIn("not results", out["note"])
        self.assertTrue(out["warnings"])                                  # the replays are older than the snapshot
        man = out["snapshot"]
        self.assertFalse(man["deletes_through_now"])
        self.assertEqual(man["jetstream_hours_deletes_only"], 0)
        self.assertEqual(man["history_pulls_after_snapshot"], 1)
        self.assertEqual((man["thread_files"], man["thread_files_after_snapshot"]), (1, 1))
        win = out["details"]["window"]
        # 1,000 repliers + the one in the thread file fetched before the window; none of the 300 planted inside it
        self.assertEqual(win["in_thread_repliers"], {"progressive": 1001, "government_right": 400})
        self.assertEqual(win["p1"]["labeled"], {"progressive": 2, "government_right": 4})
        self.assertEqual(win["p2"]["2a"]["alarms"], 1)
        self.assertEqual(win["p2"]["2b"]["organic"], 0)
        self.assertAlmostEqual(win["p2"]["2c"]["labeled_share_alarm_hours"], 0.25)
        self.assertEqual(out["details"]["takedowns"]["after_event"]["share"], 0.4)
        self.assertEqual(out["details"]["labels"]["label_events"], 100)    # 2027-03 and the undated events are left out
        self.assertEqual(out["details"]["transfer"]["positives"], 6)
        v = self.verdicts(out)
        expect = {"1": "miss", "1, thread size": "miss", "2a": "miss", "2b": "miss", "2c": "miss", "3a": "miss",
                  "3b": "hit", "5": "partial", "7": "miss", "8": "miss", "10": "miss"}
        self.assertEqual({k: v[k] for k in expect}, expect)
        self.assertIn("NOT RESULTS", (work / "scorecard_dev.md").read_text(encoding="utf-8"))
        self.assertFalse((work / "private").exists())
        # the kept snapshot holds no row recorded in the window, and no account that only appears there
        tables = work / "snapshot" / "processed" / "tables"
        con = duckdb.connect()
        z = con.execute(f"SELECT count(*) FROM read_parquet('{(tables / 'posts.parquet').as_posix()}') "
                        "WHERE did LIKE 'did:plc:fakez%' OR did LIKE 'did:plc:fakeq0000000000000000001'").fetchone()[0]
        late = con.execute(f"SELECT count(*) FROM read_parquet('{(tables / 'labels.parquet').as_posix()}') "
                           f"WHERE epoch_us(cts) >= {R1}").fetchone()[0]
        con.close()
        self.assertEqual((z, late), (0, 0))
        self.assertFalse(list((work / "snapshot" / "processed" / "staging" / "jetstream").glob("2027-03-*")))
        self.assertFalse((work / "snapshot" / "raw" / "histories" / who("u", 300)[-2:]
                          / (who("u", 300).replace(":", "_") + ".jsonl.gz")).exists())
        # a stopped run's snapshot is reused only for the same instant and the same delete rule
        snap = work / "snapshot"
        self.assertTrue(sa.get_snapshot(w.data, snap, c, R1, False, reuse=True)["reused"])
        (snap / "marker").write_text("x")
        self.assertNotIn("reused", sa.get_snapshot(w.data, snap, c, R1 - DAY, False, reuse=True))    # another instant
        self.assertEqual(snapshot.check(snap, R1 - DAY)["labels"][:10], "2027-02-23")
        snapshot.clear(snap)
        self.assertFalse((snap / "processed").exists())
        self.assertTrue((w.data / "processed" / "staging" / "jetstream").exists())    # the source is untouched


if __name__ == "__main__":
    unittest.main()
