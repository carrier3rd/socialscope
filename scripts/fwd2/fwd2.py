"""Shared constants for the second forward test (docs/forward-test-2-predictions.md, written Nov 28, 2026).

Paths come from scripts/repull_run/common.py (SOCIALSCOPE_REPO, SOCIALSCOPE_DATA, the project salt). Everything that
holds usernames stays under <data>/forward_test_2/ and is never committed. Nothing here prints a username.
"""
import hashlib, os, sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "repull_run"))
import common as C  # noqa: E402  (also puts the repo on sys.path)

DIR = os.path.join(C.DATA, "forward_test_2")
HIST = os.path.join(DIR, "histories")
USERS = os.path.join(DIR, "users_to_pull_fwd2.txt")        # private: the draw, in draw order
EXCLUDED = os.path.join(DIR, "listed_before_dec1_private.txt")   # private: written on Dec 1 by exclude_listed.py
MODEL = os.path.join(C.REPO, "site", "public", "lookup", "model.json")
MODEL_SHA256 = "ed30f5b1a21a67b74ef0c96a1e20267e0b90117a50f3fbb385882a9ec449335d"

ET = timezone(timedelta(hours=-5))                          # EST for every date used here (DST ended Nov 1)
WEEK_DIR = os.path.join(C.DATA, "reddit_pulls", "nov17")    # the panel week the cohort is drawn from
WEEK_START = datetime(2026, 11, 17, tzinfo=ET).timestamp()
WEEK_END = datetime(2026, 11, 24, tzinfo=ET).timestamp()
DATA_END = "2026-11-28"                                     # histories end here (Eastern, exclusive)
DATA_CUTOFF = datetime(2026, 11, 28, tzinfo=ET).timestamp()
OUTCOME_START = datetime(2026, 12, 1, tzinfo=ET).timestamp()
OUTCOME_END = datetime(2027, 1, 1, tzinfo=ET).timestamp()
OLD_TEST_START = datetime(2026, 11, 3, tzinfo=ET).timestamp()   # the first forward test's outcome window starts here
SEED = 20261128
N_DRAW = 2100
N_COHORT = 2000
NOT_ACCOUNTS = ("[deleted]", "AutoModerator")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def read_users():
    return [l.strip() for l in open(USERS, encoding="utf-8") if l.strip()]
