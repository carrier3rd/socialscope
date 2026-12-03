"""Fault Line on Bluesky, version 1: every constant (owner rule: hard-coded, one hash-checked module).
Design: socialscope-private docs/drafts/fault-line-bluesky.md, sections 7 (v1), 9 (v2), 11 (v3) and 12 (v4: the replication window), Dec 2-3 2026. Description only.
Changing anything here = a dated design addendum + a new VERSION + a new pin in fl_constants_lock.py."""
VERSION = 4
FROZEN_ON = "2026-12-02"                # v1-v3 the same day; v2 = section 9 (quote path tracing), v3 = section 11 (likes)
DATA = "tiagozip/bluesky posts, 2026-09 and 2026-10 (Data from tiago.zip/datasets)"
LANDFALL_FROM = "2026-09-29"      # target top-level posts created [from, to) UTC are landfalls
LANDFALL_TO = "2026-10-24"        # replies to later posts spill into the partial November file
# v4: named windows, chosen on the command line by NAME only (--window). "main" is the window above; "replication"
# (section 12) applies the same rules to an earlier, non-overlapping window. Each: landfalls [from, to), month files.
WINDOWS = {
    "main": (LANDFALL_FROM, LANDFALL_TO, ("2026-09", "2026-10")),
    "replication": ("2026-07-29", "2026-09-29", ("2026-07", "2026-08", "2026-09")),
}
LOOKBACK_DAYS = 28                # outsider = no reply to any post of that target in the 28 days before
FOLLOW_H = 48                     # arrivals counted in the first 48 hours after the post
PEAK_QUANTILE = 0.999             # a wave hour: outsider accounts above this point of a negative binomial fitted (method
PEAK_MIN_ACCOUNTS = 5             #   of moments) to the account's other landfalls at the same post-age hour; and >= 5
MIN_ACCOUNT_LANDFALLS = 3         # an account with fewer landfalls in the window gets no expectation (no waves)
LATE_HOUR = 2                     # onset at post-age hour >= 2 = "late" (a second wave, not the first rush)
QUOTE_WINDOW_S = 7200             # quote-traced: a quote of the post created in the 2 h before the wave's first arrival
LABELS = ("quote-traced", "untraced")     # v1 labels (kept for comparison)
PATH_WINDOW_S = 12 * 3600         # v2: a quote reply (or the quote itself) by the arriving account in the 12 h before
PATH_MIN_SHARE = 0.10             # v2: quote-path-traced when >= 10% of the onset-hour outsider arrivals came that way
LABELS_V2 = ("quote-path-traced", "quote-nearby", "untraced")
CONTROLS_PER_WAVE = 2             # v2 baseline: non-wave landfalls of the same account, same post-age hour
PATH_USES_LIKES = True            # v3: a like of the quote (public API getLikes, createdAt) also counts as a path
SEED = 20261202
MIN_CELL = 5                      # counts under 5 are reported as "under 5"
SIDES = ("progressive", "government_right")
