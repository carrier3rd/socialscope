"""Fault Line on Bluesky, version 1: every constant (owner rule: hard-coded, one hash-checked module).
Design: socialscope-private docs/drafts/fault-line-bluesky.md, section 7 (Dec 2 2026). Description only.
Changing anything here = a dated design addendum + a new VERSION + a new pin in fl_constants_lock.py."""
VERSION = 1
FROZEN_ON = "2026-12-02"
DATA = "tiagozip/bluesky posts, 2026-09 and 2026-10 (Data from tiago.zip/datasets)"
LANDFALL_FROM = "2026-09-29"      # target top-level posts created [from, to) UTC are landfalls
LANDFALL_TO = "2026-10-24"        # replies to later posts spill into the partial November file
LOOKBACK_DAYS = 28                # outsider = no reply to any post of that target in the 28 days before
FOLLOW_H = 48                     # arrivals counted in the first 48 hours after the post
PEAK_QUANTILE = 0.999             # a wave hour: outsider accounts above this point of a negative binomial fitted (method
PEAK_MIN_ACCOUNTS = 5             #   of moments) to the account's other landfalls at the same post-age hour; and >= 5
MIN_ACCOUNT_LANDFALLS = 3         # an account with fewer landfalls in the window gets no expectation (no waves)
LATE_HOUR = 2                     # onset at post-age hour >= 2 = "late" (a second wave, not the first rush)
QUOTE_WINDOW_S = 7200             # quote-traced: a quote of the post created in the 2 h before the wave's first arrival
LABELS = ("quote-traced", "untraced")
MIN_CELL = 5                      # counts under 5 are reported as "under 5"
SIDES = ("progressive", "government_right")
