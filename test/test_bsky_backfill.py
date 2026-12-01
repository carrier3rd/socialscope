"""Bluesky backfill (bluesky/collect/backfill.py): the window guard, on synthetic records, and resume. No network."""
import gzip
import io
import json
import os
import tempfile
import unittest
import urllib.error
import urllib.parse
from pathlib import Path

from bluesky.collect import backfill as bf
import bsky_common as bc  # the collectors put bluesky/collect on sys.path

POST = "app.bsky.feed.post"
LIKE = "app.bsky.feed.like"
A = "did:plc:" + "a" * 24
GONE = "did:plc:" + "g" * 24
TAKEN = "did:plc:" + "k" * 24


def tid(iso, clock=0):
    return bc.tid_from_us(bc.iso_to_us(iso), clock)


def rec(did, coll, key, created, text="x"):
    return {"uri": f"at://{did}/{coll}/{key}", "cid": "c" + key, "value": {"createdAt": created, "text": text}}


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeNet:
    """plc.directory + one PDS. honest=False ignores the listRecords cursor (sends window records too)."""

    def __init__(self, repos, honest=True, page=3):
        self.repos, self.honest, self.page = repos, honest, page
        self.calls = 0
        self.first_done = set()

    def __call__(self, req, timeout=None):
        self.calls += 1
        u = urllib.parse.urlparse(req.full_url)
        q = dict(urllib.parse.parse_qsl(u.query))
        if u.netloc == "plc.example":
            did = u.path.lstrip("/")
            if did == GONE:
                raise urllib.error.HTTPError(req.full_url, 410, "gone", {}, None)
            body = {"service": [{"id": "#atproto_pds", "serviceEndpoint": "https://pds.example"}]}
        elif u.path.endswith("getRepoStatus"):
            body = {"did": q["did"], "active": q["did"] != TAKEN, "status": "takendown" if q["did"] == TAKEN else None}
        else:
            recs = sorted(self.repos.get(q["repo"], {}).get(q["collection"], []),
                          key=lambda r: r["uri"].rsplit("/", 1)[1], reverse=True)
            cur = q.get("cursor")
            if self.honest and cur:
                recs = [r for r in recs if r["uri"].rsplit("/", 1)[1] < cur]
            elif cur and (q["repo"], q["collection"]) in self.first_done:      # dishonest only on the first page
                recs = [r for r in recs if r["uri"].rsplit("/", 1)[1] < cur]
            self.first_done.add((q["repo"], q["collection"]))
            out = recs[:self.page]
            body = {"records": out}
            if len(recs) > self.page:
                body["cursor"] = out[-1]["uri"].rsplit("/", 1)[1]
        return FakeResp(json.dumps(body).encode())


CFG = {"collect": {"user_agent": "t", "plc": "https://plc.example", "rate": {"plc": 0, "pds": 0}}}


def repos():
    keep = [rec(A, POST, tid("2026-11-26T23:59:59Z"), "2026-11-26T23:59:59Z", "keep1"),
            rec(A, POST, tid("2026-09-01T00:00:00Z"), "2026-09-01T00:00:00Z", "keep2"),
            rec(A, POST, tid("2026-06-01T00:00:00Z"), "2026-06-01T00:00:00Z", "keep3"),
            rec(A, POST, tid("2026-07-01T00:00:00Z"), "2026-07-01T00:00:00Z", "keep4")]
    window = [rec(A, POST, tid("2026-11-27T00:00:00Z"), "2026-11-27T00:00:00Z", "WINDOW_AT_CUTOFF"),
              rec(A, POST, tid("2026-11-28T10:00:00Z"), "2026-11-20T10:00:00Z", "WINDOW_BACKDATED"),
              rec(A, POST, tid("2026-11-20T10:00:00Z"), "2026-11-29T10:00:00Z", "WINDOW_FUTURE_CREATED"),
              rec(A, POST, tid("2026-12-05T00:00:00Z"), "2026-12-05T00:00:00Z", "WINDOW_LATE")]
    early = [rec(A, POST, tid("2026-05-31T23:59:59Z"), "2026-05-31T23:59:59Z", "EARLY1"),
             rec(A, POST, tid("2026-03-01T00:00:00Z"), "2026-03-01T00:00:00Z", "EARLY2")]
    likes = [rec(A, LIKE, tid("2026-10-01T00:00:00Z"), "2026-10-01T00:00:00Z", "like1"),
             rec(A, LIKE, tid("2026-11-30T00:00:00Z"), "2026-11-30T00:00:00Z", "WINDOW_LIKE")]
    return {A: {POST: keep + window + early, LIKE: likes}}


def read_all(root):
    out = []
    for p in Path(root).rglob("*"):
        if p.is_file():
            raw = p.read_bytes()
            if p.suffix == ".gz":
                raw = gzip.decompress(raw)
            out.append((p, raw.decode("utf-8", "replace")))
    return out


class GuardTest(unittest.TestCase):
    def test_selftest(self):
        self.assertEqual(bf.selftest(), 0)

    def test_backdated_created_with_window_key_is_dropped(self):
        r = rec(A, POST, tid("2026-11-28T00:00:00Z"), "2026-01-01T00:00:00Z")
        self.assertFalse(bf.keep(r))

    def test_both_sides(self):
        self.assertTrue(bf.keep(rec(A, POST, tid("2026-11-26T23:59:59.999Z"), "2026-11-26T23:59:59.999Z")))
        self.assertFalse(bf.keep(rec(A, POST, tid("2026-11-27T00:00:00Z"), "2026-11-26T23:59:59Z")))
        self.assertFalse(bf.keep(rec(A, POST, tid("2026-11-26T00:00:00Z"), "2026-11-27T00:00:00Z")))
        self.assertFalse(bf.keep(rec(A, POST, tid("2026-11-26T00:00:00Z"), "2026-11-26T19:00:00-05:00")))


class PullTest(unittest.TestCase):
    def run_pull(self, net, did=A, colls=(POST, LIKE), stop=lambda: None, prog=None):
        tmp = self.tmp
        gap = bf.Gap(0)
        gap.opener = lambda req, timeout=None: net(req, timeout)
        p = bf.Puller(CFG, tmp, list(colls), max_pages=50, gap=gap)
        return p, p.pull(did, prog if prog is not None else {}, stop)

    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.tmp = Path(self._t.name)

    def tearDown(self):
        self._t.cleanup()

    def check_files(self, prog):
        files = read_all(self.tmp)
        blob = "\n".join(t for _, t in files)
        for bad in ("WINDOW", "EARLY"):
            self.assertNotIn(bad, blob)
        for good in ("keep1", "keep2", "keep3", "keep4", "like1"):
            self.assertIn(good, blob)
        self.assertEqual(prog["status"], "fetched")
        self.assertEqual(prog["collections"][POST]["kept"], 4)
        self.assertEqual(prog["collections"][LIKE]["kept"], 1)

    def test_honest_server(self):
        _, prog = self.run_pull(FakeNet(repos()))
        self.check_files(prog)

    def test_server_ignoring_cursor(self):
        """A server that sends window records anyway: the guard drops them in memory; one total per account."""
        _, prog = self.run_pull(FakeNet(repos(), honest=False))
        self.check_files(prog)
        self.assertGreaterEqual(prog["dropped_total"], 5)

    def test_resume_after_stop_and_torn_write(self):
        n = {"i": 0}

        def stop():
            n["i"] += 1
            return "stop" if n["i"] == 2 else None
        p, prog = None, {}
        with self.assertRaises(bf.StopNow):
            p, prog = self.run_pull(FakeNet(repos()), stop=stop, prog=prog)
        out_dir, prog_path = bf.Puller(CFG, self.tmp, [POST], 1, bf.Gap(0)).paths(A)
        saved = json.loads(prog_path.read_text())
        part = out_dir / f"{POST}.jsonl.part"
        with open(part, "ab") as f:                    # a torn write after the last progress save
            f.write(b'{"half a line')
        _, prog = self.run_pull(FakeNet(repos()), prog=saved)
        self.check_files(prog)
        lines = gzip.decompress((out_dir / f"{POST}.jsonl.gz").read_bytes()).decode().splitlines()
        self.assertEqual(len(lines), 4)
        self.assertEqual(len({json.loads(x)["uri"] for x in lines}), 4)

    def test_likes_in_progress_are_kept_and_stopped(self):
        """Owner, Nov 30: likes are skipped from then on; an account half-way through its likes keeps those pages."""
        n = {"i": 0}

        def stop():
            n["i"] += 1
            return "stop" if n["i"] == 2 else None
        r = repos()
        r[A][LIKE].append(rec(A, LIKE, tid("2026-09-15T00:00:00Z"), "2026-09-15T00:00:00Z", "like2"))
        with self.assertRaises(bf.StopNow):
            self.run_pull(FakeNet(r, page=1), colls=(LIKE, POST), stop=stop)
        out_dir, prog_path = bf.Puller(CFG, self.tmp, [POST], 1, bf.Gap(0)).paths(A)
        saved = json.loads(prog_path.read_text())
        self.assertFalse(saved["collections"][LIKE]["done"])
        _, prog = self.run_pull(FakeNet(r), colls=(POST,), prog=saved)
        self.assertTrue(prog["collections"][LIKE]["stopped"])
        self.assertFalse((out_dir / f"{LIKE}.jsonl.part").exists())
        self.assertIn("like1", gzip.decompress((out_dir / f"{LIKE}.jsonl.gz").read_bytes()).decode())
        self.assertEqual(prog["collections"][POST]["kept"], 4)

    def test_inactive(self):
        _, prog = self.run_pull(FakeNet({}), did=GONE)
        self.assertEqual(prog["status"], "gone")
        _, prog = self.run_pull(FakeNet({}), did=TAKEN)
        self.assertEqual(prog["status"], "takendown")
        self.assertFalse((self.tmp / "accounts").exists())


class SummaryTest(unittest.TestCase):
    def test_counts_only(self):
        with tempfile.TemporaryDirectory() as t:
            accounts = [{"did": A, "tier": "x"}, {"did": GONE, "tier": "x"}]
            gap = bf.Gap(0)
            net = FakeNet(repos())
            gap.opener = lambda req, timeout=None: net(req, timeout)
            p = bf.Puller(CFG, t, [POST], 50, gap)
            p.pull(A, {}, lambda: None)
            s = bf.summarize(accounts, t, [POST])
            self.assertEqual(s["x"]["fetched"], 1)
            self.assertEqual(s["x"]["pending"], 1)
            self.assertEqual(s["x"]["records_kept"], 4)
            self.assertNotIn("did:", json.dumps(s))
            self.assertNotIn("dropped", json.dumps(s))


if __name__ == "__main__":
    unittest.main()
