"""Normalize cut-off (owner decision W28, Dec 21 2026): tables hold only records made before 2026-12-18 00:00 UTC;
deletes and account deletions are honored whenever they arrive (privacy; the evaluation's registered rule)."""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from test_bsky_normalize import fk, tp, pq, gz_lines, account, CFG  # noqa: E402

CUT = tp.CUTOFF_US
SEC = 1_000_000


def hist(did, rkey, created):
    rec = {"text": rkey, "createdAt": created} if created else {"text": rkey}
    return json.dumps({"uri": f"at://{did}/app.bsky.feed.post/{rkey}", "cid": "x", "value": rec})


class Constant(unittest.TestCase):
    def test_cutoff_is_the_registered_window_end(self):
        import yaml
        cfg = yaml.safe_load(open(os.path.join(REPO, "bluesky", "config", "targets.yaml"), encoding="utf-8"))
        end = cfg["window"]["end"]
        end = end if isinstance(end, dt.date) else dt.date.fromisoformat(str(end))
        want = int(dt.datetime(end.year, end.month, end.day, tzinfo=dt.timezone.utc).timestamp()) * SEC
        self.assertEqual(CUT, want)
        self.assertEqual(str(end), "2026-12-18")
        self.assertEqual(tp.cutoff_us(cfg), CUT)                              # what main() and the snapshot use

    def test_cutoff_follows_the_config_given(self):
        self.assertEqual(tp.cutoff_us({}), CUT)                               # no window: the constant
        self.assertEqual(tp.cutoff_us({"window": {"end": "2027-03-01"}}),
                         int(dt.datetime(2027, 3, 1, tzinfo=dt.timezone.utc).timestamp()) * SEC)
        self.assertEqual(tp.cutoff_us({"window": {"end": dt.date(2027, 3, 1)}}), tp.cutoff_us({"window": {"end": "2027-03-01"}}))


@unittest.skipIf(pq is None, "pyarrow/duckdb not installed")
class CutOff(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name) / "bluesky"
        self.raw = self.data / "raw"

    def tearDown(self):
        self.tmp.cleanup()

    def table(self, name):
        return pq.read_table(self.data / "processed" / "tables" / f"{name}.parquet").to_pylist()

    def test_cutoff(self):
        a, b, c, d = fk.did(1), fk.did(2), fk.did(3), fk.did(4)
        tgt = fk.post_uri(fk.TARGET, "3kcuttgt0aaaa")
        before = [
            fk.commit(a, tp.POST, {"text": "kept", "createdAt": "2026-12-17T23:00:00Z"}, t=CUT - 10 * SEC,
                      rkey="3kcutkeep1aaa"),
            fk.commit(a, tp.POST, {"text": "seen late", "createdAt": "2026-12-17T23:00:00Z"}, t=CUT,
                      rkey="3kcutlate1aaa"),                                  # in a pre-cut-off file, seen at the cut-off
            fk.like(b, tgt, t=CUT - 5 * SEC, rkey="3kcutlike1aaa"),
            fk.like(b, tgt, t=CUT + 1, rkey="3kcutlike2aaa"),
            fk.commit(c, tp.POST, {"text": "deleted after", "createdAt": "2026-12-17T22:00:00Z"}, t=CUT - 20 * SEC,
                      rkey="3kcutdel1aaaa"),
            fk.commit(d, tp.POST, {"text": "account gone after", "createdAt": "2026-12-17T22:00:00Z"},
                      t=CUT - 30 * SEC, rkey="3kcutgone1aaa"),
        ]
        gz_lines(self.raw / "jetstream" / "2026-12-17T23.jsonl.gz", before)
        after = [
            fk.delete(c, tp.POST, t=CUT + 60 * SEC, rkey="3kcutdel1aaaa"),
            account(d, "deleted", False, CUT + 70 * SEC),
            fk.commit(a, tp.POST, {"text": "after", "createdAt": "2026-12-18T00:01:00Z"}, t=CUT + 80 * SEC,
                      rkey="3kcutaftr1aaa"),
        ]
        gz_lines(self.raw / "jetstream" / "2026-12-18T00.jsonl.gz", after)
        gz_lines(self.raw / "histories" / a[-2:] / (a.replace(":", "_") + ".jsonl.gz"), [
            hist(a, "3kcuthbef1aaa", "2026-12-17T23:59:59.999999Z"),
            hist(a, "3kcuthaft1aaa", "2026-12-18T00:00:00Z"),
            hist(a, "3kcuthnot1aaa", None)])
        staged = tp.stage_all(self.data, log=lambda *x: None)
        out = tp.build_tables(self.data, CFG, log=lambda *x: None)
        self.assertEqual(staged["jetstream"]["lines"], len(before) + len(after))   # every hour is staged
        rk = {p["uri"].rsplit("/", 1)[1] for p in self.table("posts")}
        # kept: made before the cut-off. Gone: seen at/after it, created after it, deleted after it, account deleted
        self.assertEqual(rk, {"3kcutkeep1aaa", "3kcuthbef1aaa", "3kcuthnot1aaa"})
        likes = {i["uri"].rsplit("/", 1)[1] for i in self.table("interactions")}
        self.assertEqual(likes, {"3kcutlike1aaa"})
        self.assertEqual(out["in"]["deleted_records"], 1)
        self.assertEqual(out["in"]["deleted_accounts"], 1)
        self.assertEqual(out["in"]["snapshot_posts_without_time_kept"], 1)
        self.assertEqual(out["cutoff"], "2026-12-18T00:00:00Z")
        status = {x["did"]: x["status"] for x in self.table("accounts")}
        self.assertEqual(status.get(d, "deleted"), "deleted")                 # deleted after the cut-off: honored

    def test_late_records_left_out_late_deletes_applied(self):
        """An hour after the cut-off: its records stay out of the tables, its delete and account deletion apply."""
        a, c, d = fk.did(1), fk.did(3), fk.did(4)
        gz_lines(self.raw / "jetstream" / "2026-12-17T23.jsonl.gz",
                 [fk.commit(a, tp.POST, {"text": "kept"}, t=CUT - SEC, rkey="3kcutkeep2aaa"),
                  fk.commit(c, tp.POST, {"text": "deleted late"}, t=CUT - 2 * SEC, rkey="3kcutdel2aaaa"),
                  fk.commit(d, tp.POST, {"text": "account gone late"}, t=CUT - 3 * SEC, rkey="3kcutgone2aaa")])
        late = self.raw / "jetstream" / "2026-12-18T05.jsonl.gz"
        t5 = CUT + 5 * 3600 * SEC
        gz_lines(late, [fk.commit(a, tp.POST, {"text": "late"}, t=t5, rkey="3kcutlate2aaa"),
                        fk.delete(c, tp.POST, t=t5 + 1, rkey="3kcutdel2aaaa"),
                        account(d, "deleted", False, t5 + 2)])
        tp.stage_jetstream(late, self.data / "processed" / "staging" / "jetstream" / "2026-12-18T05")
        tp.stage_all(self.data, log=lambda *x: None)
        tp.build_tables(self.data, CFG, log=lambda *x: None)
        rk = {p["uri"].rsplit("/", 1)[1] for p in self.table("posts")}
        self.assertEqual(rk, {"3kcutkeep2aaa"})               # late post out; late delete and deletion applied


if __name__ == "__main__":
    unittest.main()
