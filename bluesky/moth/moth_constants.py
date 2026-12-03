"""Moth (Lamp on Bluesky), constants, version 2 (development; v2 Dec 3 2026 adds the poster's prior reply band
to the strata, design section 12; v3 Dec 3 2026 fixes groups at the post's time, design section 13; v4 = v3 FROZEN, Dec 3 2026). Design: socialscope-private docs/drafts/moth-bluesky.md;
owner decisions Dec 3 2026 (section 10). Hash pinned in moth_constants_lock.py. Change only with a dated note in the
design and a new VERSION; never edit a constant in place. FROZEN stays False until the owner freezes Moth; the
held-out window refuses to run until then."""
VERSION = 4
DECIDED_ON = "2026-12-03"
FROZEN = True                                      # owner, Dec 3 2026: "idk freeze it"; v4 = v3 frozen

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
LOOKBACK_DAYS = 28                                 # regular = replied to the poster in the 28 days before the POST (v3)
ACTIVITY_BANDS = (0, 5, 20, 100)                   # poster's posts in the 28 days before the unit: 0-4, 5-19, 20-99, 100+
HOUR_BANDS = (0, 6, 12, 18)                        # UTC hour of the post
PRIOR_REPLY_BANDS = (0, 1, 10, 50, 250)            # v2: replies the poster's posts drew from others in the 28 days before
MIN_ARM = 30                                       # fewer unsearchable units than this in a block (whole arm): counts only
NBOOT = 10000
SEED = 20261203
