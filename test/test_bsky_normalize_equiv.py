"""A1 (Dec 21 2026): the faster build_tables gives exactly the tables and counts of the version before it.

The reference is to_parquet.py as of public commit c37eba0, read with `git show` (no copy kept in the repo). Both
build from the same staged files: the test fixture of test_bsky_normalize plus a random raw hour with replayed
copies, deletes before and after rewrites, an interaction copy on each side of its delete, and deleted accounts.
"""
import importlib.util
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import test_bsky_normalize as tn  # noqa: E402
from test_bsky_normalize import fk, tp, pq, gz_lines, account, CFG  # noqa: E402

REF = "c37eba0"


def load_reference():
    try:
        src = subprocess.run(["git", "-C", REPO, "show", f"{REF}:bluesky/normalize/to_parquet.py"],
                             capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    d = tempfile.mkdtemp()
    p = os.path.join(d, "to_parquet_ref.py")
    with open(p, "wb") as fh:
        fh.write(src)
    spec = importlib.util.spec_from_file_location("to_parquet_ref", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


REFMOD = load_reference() if pq is not None else None


def rows(path):
    out = []
    for r in pq.read_table(path).to_pylist():
        out.append(json.dumps(r, sort_keys=True, default=str))
    return sorted(out)


@unittest.skipIf(pq is None or REFMOD is None, "duckdb/pyarrow or git reference not available")
class Equivalence(tn.TestNormalize):
    def random_hour(self, seed):
        rnd = random.Random(seed)
        lines = []
        dids = [fk.did(100 + i) for i in range(8)]
        gone = set(rnd.sample(dids, 2))
        t = fk.T0 + 2 * tn.HOUR + 1
        for i in range(600):
            a = rnd.choice(dids)
            rk = f"3kr{rnd.randrange(10):04d}aaaa"
            kind = rnd.random()
            t += rnd.randrange(1, 50)
            if kind < 0.35:
                rec = {"text": f"t{i}", "createdAt": "2026-11-18T13:00:00Z"}
                line = fk.commit(a, tp.POST, rec, t=t, rkey=rk)
                lines.append(line)
                if rnd.random() < 0.3:                                       # a copy from the other host
                    lines.append(line.replace(f'"time_us": {t}', f'"time_us": {t + 3}'))
            elif kind < 0.65:
                tgt = fk.post_uri(rnd.choice([fk.TARGET, fk.TARGET2]), f"3kt{rnd.randrange(5):04d}aaaa")
                lines.append(fk.like(a, tgt, t=t, rkey=rk))
                if rnd.random() < 0.3:
                    lines.append(fk.like(a, tgt, t=t + 200, rkey=rk))         # a later copy, maybe after a delete
            elif kind < 0.85:
                coll = rnd.choice([tp.POST, "app.bsky.feed.like"])
                lines.append(fk.delete(a, coll, t=t, rkey=rk))
            else:
                lines.append(fk.graph(a, "follow", rnd.choice([fk.TARGET, fk.TARGET2]), t=t))
        # edge cases on purpose, on an account that is never deleted
        e = fk.did(99)
        tgt = fk.post_uri(fk.TARGET, "3kedge000aaaa")
        t += 1000
        lines += [fk.like(e, tgt, t=t, rkey="3kedgelike1aa"),                  # copy before its delete
                  fk.delete(e, "app.bsky.feed.like", t=t + 10, rkey="3kedgelike1aa"),
                  fk.like(e, fk.post_uri(fk.TARGET2, "3kedge001aaaa"), t=t + 20, rkey="3kedgelike1aa"),  # after it
                  fk.commit(e, tp.POST, {"text": "same us", "createdAt": "2026-11-18T13:00:00Z"}, t=t + 30,
                            rkey="3kedgepost1aa"),
                  fk.delete(e, tp.POST, t=t + 30, rkey="3kedgepost1aa"),       # delete at the same microsecond
                  fk.commit(e, tp.POST, {"text": "v1", "createdAt": "2026-11-18T13:00:00Z"}, t=t + 40,
                            rkey="3kedgepost2aa"),
                  fk.commit(e, tp.POST, {"text": "v2", "createdAt": "2026-11-18T13:00:01Z"}, t=t + 50,
                            rkey="3kedgepost2aa")]                               # newest copy wins
        for g in gone:
            lines.append(account(g, "deleted", False, t + 1000))
        gz_lines(self.raw / "jetstream" / "2026-11-18T13.jsonl.gz", lines)

    def test_same_tables_and_counts_as_reference(self):
        for seed in (1, 2, 3):
            with self.subTest(seed=seed):
                self.tmp.cleanup()
                self.tmp = tempfile.TemporaryDirectory()
                from pathlib import Path
                self.data = Path(self.tmp.name) / "bluesky"
                self.raw = self.data / "raw"
                self.write_fixture()
                self.random_hour(seed)
                tp.stage_all(self.data, log=lambda *a: None)
                tables = self.data / "processed" / "tables"
                ref = REFMOD.build_tables(self.data, CFG, log=lambda *a: None)
                ref_rows = {n: rows(tables / f"{n}.parquet") for n in
                            ("posts", "interactions", "accounts", "labels", "plc_ops")}
                new = tp.build_tables(self.data, CFG, log=lambda *a: None)
                for n, want in ref_rows.items():
                    self.assertEqual(rows(tables / f"{n}.parquet"), want, n)
                self.assertEqual({k: new["in"][k] for k in ref["in"]}, ref["in"])   # new keys (cut-off) may be added
                for n in ref_rows:
                    self.assertEqual(new[n], ref[n])
                self.assertGreater(ref["in"]["interactions_with_a_delete"], 0)
                self.assertGreater(ref["in"]["posts_with_a_delete"], 0)
                self.assertEqual(set(new["phase_seconds"]) >= {"load", "p_agg", "i_agg", "counts"}, True)

    # the parent's own tests run in test_bsky_normalize; do not run them twice here
    test_tables_dedupe_and_apply_deletes = None
    test_open_hour_is_skipped_and_reruns_only_stage_changes = None
    test_time_parsing = None


class Threads(unittest.TestCase):
    def test_threads_env(self):
        from unittest import mock
        for val, want in (("2", 2), (" 4 ", 4), ("64", 64)):
            with mock.patch.dict(os.environ, {"BSKY_NORMALIZE_THREADS": val}):
                self.assertEqual(tp._threads(), want)
        for bad in ("0", "-1", "two", "2.5", "65", ""):
            with mock.patch.dict(os.environ, {"BSKY_NORMALIZE_THREADS": bad}):
                with self.assertRaises(SystemExit) as e:
                    tp._threads()
                self.assertIn("BSKY_NORMALIZE_THREADS", str(e.exception))
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("BSKY_NORMALIZE_THREADS", None)
            self.assertEqual(tp._threads(), 2)


if __name__ == "__main__":
    unittest.main()
