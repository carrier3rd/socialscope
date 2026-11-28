"""Shared paths for the forward-test recovery (Nov 28, 2026). See docs/forward-test-recovery.md.

Everything comes from environment variables, so no machine path is written in the repo:
  FWD_REPO          an export of this repo at commit 829fa6a (the code as it was when the model was frozen)
  FWD_BB_INVENTORY  path to scripts/bb_inventory.py (current version; it only parses Bot Bouncer posts)
  FWD_DATA          the socialscope_data folder (user lists, reddit_pulls/bb_*)
  FWD_HIST          folder with the Nov 2 history zips and *_oldest.json files
  FWD_SALT_FILE     the project salt file. Never printed.
The salt is put in SOCIALSCOPE_SALT for child processes, because socialscope.salt would otherwise create a new
random salt inside an export that has none. PYTHONUTF8 makes Windows read files the way the Linux original did.
"""
import hashlib, os, re, sys

REPO = os.environ["FWD_REPO"].replace("\\", "/")
DATA = os.environ["FWD_DATA"].replace("\\", "/")
HIST = os.environ["FWD_HIST"].replace("\\", "/")
SALT = open(os.environ["FWD_SALT_FILE"]).read().strip()
os.environ["SOCIALSCOPE_SALT"] = SALT
os.environ["PYTHONUTF8"] = "1"
if REPO not in sys.path:
    sys.path.insert(0, REPO)


def H(a):
    return "acct_" + hashlib.sha256((SALT + a).encode()).hexdigest()[:10]


# Bot Bouncer listing pulls that may be read. All end before Nov 3, 2026. Anything else is refused: the forward
# test's outcome is a listing on Nov 3-30, and no file that could hold one is opened by these scripts.
BB_BASE = ["bb_julaug/2026-07-01_to_2026-08-31/r_BotBouncer_posts_2026-07-01_to_2026-08-31.zip",
           "bb_pre_oct20/2026-09-01_to_2026-10-19/r_BotBouncer_posts_2026-09-01_to_2026-10-19.zip",
           "bb_oct20_27/2026-10-20_to_2026-10-27/r_BotBouncer_posts_2026-10-20_to_2026-10-27.zip"]
BB_NOV = "bb_nov/2026-10-28_to_2026-11-02/r_BotBouncer_posts_2026-10-28_to_2026-11-02.zip"
CUTOFF = 1793682000.0   # 2026-11-03 00:00 ET, the forward test's scoring cutoff


def bb_path(rel):
    m = re.search(r"_to_(\d{4}-\d\d-\d\d)\.zip$", rel)
    assert m and m.group(1) < "2026-11-03", "refusing a Bot Bouncer file that ends on or after Nov 3: " + rel
    return os.path.join(DATA, "reddit_pulls", rel).replace("\\", "/")
