"""Moth (Lamp on Bluesky), constants, version 1 (development). Design: socialscope-private docs/drafts/moth-bluesky.md;
owner decisions Dec 3 2026 (section 10). Hash pinned in moth_constants_lock.py. Change only with a dated note in the
design and a new VERSION; never edit a constant in place. FROZEN stays False until the owner freezes Moth; the
held-out window refuses to run until then."""
VERSION = 1
DECIDED_ON = "2026-12-03"
FROZEN = False

# unit windows (UTC days; units are top-level posts created in [from, to))
WINDOWS = {
    "development": ("2026-07-29", "2026-09-01"),   # look-back from Jul 1; replies read up to Sep 2
    "heldout": ("2026-09-01", "2026-10-30"),       # scored once, after freezing; 48 h of replies inside the data
}
DATA_FROM = "2026-07-01"                           # first day of the tiagozip files

# arms (lower-cased text; word edges are "not a letter or digit")
SEARCHABLE = r"hasan\s*piker|hasanabi"
UNSEARCHABLE = r"hass+an\s*pik+er|hasan\s*pikk+er|hassanabi|hasan\s*pyker"   # misspelled first name, surname kept
TAG = r"#\s*(hasan|hassan)"                        # posts with a hashtag naming him: reported apart

FOLLOW_H = 48                                      # replies counted within 48 h of the post
LOOKBACK_DAYS = 28                                 # regular = replied to the poster in the 28 days before the reply
ACTIVITY_BANDS = (0, 5, 20, 100)                   # poster's posts in the 28 days before the unit: 0-4, 5-19, 20-99, 100+
HOUR_BANDS = (0, 6, 12, 18)                        # UTC hour of the post
MIN_ARM = 30                                       # fewer unsearchable units than this: counts only
NBOOT = 10000
SEED = 20261203
