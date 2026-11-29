"""Owner-decision features (bluesky/features/extra.py, Nov 28 2026) on planted data: domain matching against a
made-up rating table, the langs-mismatch rule with a stand-in detector (and with Lingua when it is installed), and
the anchor cut. No network, no real accounts, not the real rating file."""
import datetime as dt
import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "bluesky"))
from features import extra  # noqa: E402

try:
    import duckdb  # noqa: F401
    import pyarrow as pa
    import pyarrow.parquet as pq
except ImportError:
    pa = None
try:
    import lingua  # noqa: F401
except ImportError:
    lingua = None

RATINGS = {"good.example": 0.9, "bad.example": 0.2, "mixed.example": 0.8, "mixed.example/opinion": 0.3,
           "sub.bad.example": 0.7}


class Conf:
    def __init__(self, lang, value):
        self.language, self.value = lang, value


class Lang:
    def __init__(self, code):
        self.iso_code_639_1 = type("C", (), {"name": code.upper()})()


class FakeDetector:
    """Says 'de' with high confidence for texts containing 'Hallo', 'en' otherwise; unsure for 'hmm'."""
    def compute_language_confidence_values(self, t):
        if "hmm" in t:
            return [Conf(Lang("en"), 0.5)]
        return [Conf(Lang("de" if "Hallo" in t else "en"), 0.97)]


class TestDomains(unittest.TestCase):
    def test_matching(self):
        self.assertEqual(extra.rating_of("https://www.bad.example/a/b?x=1", RATINGS), 0.2)
        self.assertEqual(extra.rating_of("http://news.bad.example/x", RATINGS), 0.2)        # parent domain
        self.assertEqual(extra.rating_of("https://sub.bad.example/x", RATINGS), 0.7)        # longest bare entry
        self.assertEqual(extra.rating_of("https://mixed.example/opinion/piece", RATINGS), 0.3)   # path entry wins
        self.assertEqual(extra.rating_of("https://mixed.example/opinionated", RATINGS), 0.8)     # not a path match
        self.assertEqual(extra.rating_of("mixed.example", RATINGS), 0.8)
        self.assertIsNone(extra.rating_of("https://unrated.example", RATINGS))
        self.assertIsNone(extra.rating_of(None, RATINGS))
        self.assertTrue(extra.is_lowcred("https://bad.example:443/", RATINGS))
        self.assertFalse(extra.is_lowcred("https://good.example/", RATINGS))
        self.assertFalse(extra.is_lowcred("https://unrated.example/", RATINGS))

    def test_frozen_file_only(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "domain_pc1.csv"
            p.write_text("domain,pc1\nbad.example,0.2\nWWW.Good.example,0.9\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                extra.load_ratings(p)
            r = extra.load_ratings(p, sha=hashlib.sha256(p.read_bytes()).hexdigest())
            self.assertEqual(r["bad.example"], 0.2)
        self.assertEqual(extra.LOWCRED_PC1_BELOW, 0.5)
        self.assertEqual(len(extra.LIN_SHA256), 64)

    def test_follower_counts_forbidden_follow_activity_allowed(self):
        for c in ("followers_count", "bs_followers_count", "bs_follows_count", "followersCount",
                  "bs_follower_following_ratio", "replies_to_higher_follower_share"):
            self.assertTrue(extra.forbidden(c), c)
        for c in ("bs_follows_given", "bs_max_follows_per_hour", "bs_share_follows_in_bursts", "bs_likes_given"):
            self.assertFalse(extra.forbidden(c), c)


class TestLangs(unittest.TestCase):
    def test_rule(self):
        det = FakeDetector()
        long_en = "This is a fairly ordinary English sentence about the weather"
        self.assertEqual(extra.langs_verdict(long_en, ["en-US"], det), "match")
        self.assertEqual(extra.langs_verdict(long_en, ["de"], det), "mismatch")
        self.assertEqual(extra.langs_verdict("Hallo " + long_en, ["en"], det), "mismatch")
        self.assertEqual(extra.langs_verdict("hmm " + long_en, ["de"], det), "unsure")
        self.assertIsNone(extra.langs_verdict("short one", ["en"], det))                    # under 30 characters
        self.assertIsNone(extra.langs_verdict(long_en, [], det))                            # nothing declared
        self.assertIsNone(extra.langs_verdict("https://x.example/a-very-long-link-that-is-not-text @someone.bsky.social",
                                              ["en"], det))                                 # nothing left after cleaning

    @unittest.skipIf(lingua is None, "lingua-language-detector not installed")
    def test_lingua(self):
        det = extra.detector()
        text = "Das ist ein ganz gewöhnlicher deutscher Satz über das Wetter in der Stadt heute."
        self.assertEqual(extra.langs_verdict(text, ["en"], det), "mismatch")
        self.assertEqual(extra.langs_verdict(text, ["de-DE"], det), "match")


def ts(us):
    return dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc) + dt.timedelta(microseconds=us)


@unittest.skipIf(pa is None, "pyarrow/duckdb not installed")
class TestBuild(unittest.TestCase):
    def test_cut_at_anchor(self):
        DAY = 86_400_000_000
        T = 1_790_000_000_000_000
        a, b = "did:plc:fakeuser0000000000000001", "did:plc:fakeuser0000000000000002"
        en = "This is a fairly ordinary English sentence about the weather"
        rows = [
            (a, T - 3 * DAY, en, ["de"], ["https://bad.example/x"]),          # low-cred, mismatch
            (a, T - 2 * DAY, en, ["en"], ["https://good.example/x"]),
            (a, T - 1 * DAY, "tiny", ["en"], []),                              # not eligible for langs
            (a, T + 1 * DAY, en, ["de"], ["https://bad.example/y"]),           # after the anchor: ignored
            (b, T + 1 * DAY, en, ["de"], ["https://bad.example/y"]),           # b has nothing before its anchor
        ]
        with tempfile.TemporaryDirectory() as d:
            tables = Path(d) / "processed" / "tables"
            tables.mkdir(parents=True)
            L = pa.list_(pa.string())
            pq.write_table(pa.Table.from_pylist(
                [{"did": x, "created_at": ts(t), "text": s, "langs": lg, "facet_links": ln} for x, t, s, lg, ln in rows],
                schema=pa.schema([("did", pa.string()), ("created_at", pa.timestamp("us", tz="UTC")),
                                  ("text", pa.string()), ("langs", L), ("facet_links", L)])), tables / "posts.parquet")
            out = extra.build(d, {a: T, b: T}, ratings=RATINGS, det=FakeDetector())
        self.assertAlmostEqual(out[a]["lowcred_link_share"], 1 / 3)
        self.assertAlmostEqual(out[a]["langs_mismatch_share"], 1 / 2)
        self.assertEqual(out[a]["langs_eligible"], 2)
        self.assertIsNone(out[b]["lowcred_link_share"])
        self.assertIsNone(out[b]["langs_mismatch_share"])
        self.assertEqual(extra.build(d, {a: T}, which=()), {})


if __name__ == "__main__":
    unittest.main()
