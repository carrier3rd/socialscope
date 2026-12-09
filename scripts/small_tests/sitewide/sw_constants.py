"""Edison sitewide (ST-13 v3 + v4c, ST-01 SEC + MIN2 over one month of all Reddit comments): every study rule,
threshold, window, seed and planted scenario, VERSION 1 (Dec 6 2026). DATA ONLY: no code runs here.

STATUS: DRAFT for development. Nothing here is frozen as a prediction; any output made under this version is
description / development, not a test result, until a predictions file names this file's sha256.
Design and the open decisions: docs/drafts/edison-sitewide-design.md.

Rules (as wave_constants.py): this module and the design draft are the only places these values live. Programs take
only input paths, output paths and the month; no flag, environment variable or config file changes a rule. Every
program checks this file's sha256 against sw_constants_lock.py before it opens any data and refuses on a mismatch.
A constant is never edited in place: a change is a dated design entry plus a new VERSION with a new recorded hash.
Engineering sizes that cannot change a result (chunk sizes, bucket counts) live in the code, not here.

Values marked [E1] are the Edison 1 values (frozen at commit c1decf9), copied so a test can check they still agree
with the plain-Python scripts in scripts/small_tests/. Values marked [SW] are new for the sitewide scale.
"""

VERSION = 7                               # 2: V4E_BLOCK_S added (design section 15, Dec 6 2026)
                                          # 3: V4F_/V4G_/V4H_/V4R_ added (design section 17, Dec 7 2026)
                                          # 4: V4I_ added (design section 18, Dec 7 2026)
                                          # 5: V31_ added (design section 19A, Dec 8 2026)
                                          # 6: V31_FALLBACK_RULE (design 19D, Dec 8 2026)
                                          # 7: V31_FROZEN_MONTHS = ("2026-05",) (design 19E, Dec 9 2026)
DRAFTED_ON = "2026-12-06"
UNIT = "comments"                         # posts (acts rows with FLAGS post bit) are dropped; so are rows with a == 0
DESIGN = "docs/drafts/edison-sitewide-design.md"

# ---------------------------------------------------------------- input (Fault Line acts tables)
ACTS_POST_BIT = 1                         # acts fl bit 0 = post (wave_constants FLAGS["post"])
SKIP_AUTHOR_HASH = 0                      # a == 0: "[deleted]"-style names and AutoModerator (as the pod pass)

# ---------------------------------------------------------------- scope [SW]
# Co-posting is counted only between two comments in the SAME subreddit (acts column s). Edison 1 pooled 18
# subreddits into one scope; sitewide, every second holds ~100+ comments, so one pooled scope would hit the
# very-busy cap almost everywhere and make the test empty (design section 3).
SCOPE = "subreddit"

# ---------------------------------------------------------------- ST-13 v3: same second, 3-core [E1]
V3_EDGE_P = 0.001                         # same_second_pairs.EDGE_P
CORE_K = 3                                # same_second_pairs.CORE_K
V3_MAX_ACCOUNTS_PER_SECOND = 50           # a (scope, second) with more distinct accounts adds no pair
V3_CHANCE_BLOCK_S = 60                    # lambda = sum over shared (scope, minute) of nA * nB / 60
# [SW] lossless pre-filter: a pair that shared ONE second has lambda >= 1/60, so P >= 1 - exp(-1/60) = 0.0165 >
# V3_EDGE_P; such a pair can never be an edge and is dropped before lambda is computed (asserted in the code).
V3_PREFILTER_MIN_OBS = 2
V3_NULLS = (("minute", 1),)               # seconds re-drawn within the minute, seed 1 (as same_second_pairs.main)

# ---------------------------------------------------------------- ST-13 v4c: within W seconds [E1]
V4_W = 10                                 # window, seconds (|tA - tB| <= W)
V4_BLOCK_S = 3600                         # chance: every comment's second uniform within its clock hour
V4_MIN_OBS = 3                            # a pair needs >= 3 comment pairs within W
V4_MAX_IN_WINDOW = 50                     # a comment with > 50 earlier comments of its scope within W adds no pair
V4_CUT_GRID = tuple(10.0 ** -k for k in range(3, 21))   # 1e-3 .. 1e-20
V4_CUT_RULE = "loosest cut in V4_CUT_GRID at which every null run flags 0 accounts"
V4_NULLS = (("minute", 1), ("minute", 2), ("minute", 3), ("hour", 1), ("hour", 2), ("hour", 3))
# [SW v2, design section 15] v4e: v4c with the chance block at one minute (v4c failed on the development week:
# its minute copies flag down to 1e-12). Every other v4c constant, copy, cut rule and scenario is shared.
# Development only until a predictions file freezes it.
V4E_BLOCK_S = 60
# [SW v3, design section 17, Dec 7 2026] three DEVELOPMENT-ONLY 10-second redesigns, written before any of them
# runs. Shared with v4c: subreddit scope, V4_MIN_OBS comment pairs, V4_MAX_IN_WINDOW busy cap (counted within the
# variant's own window), CORE_K core, V4_SCENARIOS / PLANT_SEEDS and the planting code. Every shuffled copy
# recomputes its own profiles and statistics from its own rows. Nothing here is in the frozen June predictions.
# v4f, jitter window: chance block 30 s, window_probs(V4F_W, V4F_BLOCK_S); cut grid and rule as v4c, over nine copies.
V4F_W = 5
V4F_BLOCK_S = 30
V4F_CUT_GRID = V4_CUT_GRID
V4F_NULLS = V4_NULLS + (("jitter", 1), ("jitter", 2), ("jitter", 3))   # jitter: seconds re-drawn within 30 s
# v4g, whole-series alignment (DeBot): s = m_AB / min(n_A, n_B) over the subreddits where the pair co-posted;
# an edge needs min(n_A, n_B) >= V4G_MIN_ACTIVITIES and s >= cut. Grid strict to loose; cut rule over V4_NULLS.
V4G_W = 10
V4G_MIN_ACTIVITIES = 10
V4G_CUT_GRID = (0.95, 0.90, 0.85, 0.80, 0.75, 0.70, 0.65, 0.60, 0.55, 0.50, 0.45, 0.40, 0.35, 0.30)
# v4h, disparity-filter backbone: alpha_ij = min over both ends of (1 - w_ij / s_i) ** (k_i - 1) (degree 1 -> 1);
# an edge is kept if alpha_ij < cut. Grid strict = smaller; cut rule over V4_NULLS.
V4H_W = 10
V4H_CUT_GRID = tuple(10.0 ** -k for k in range(1, 11))   # 1e-1 .. 1e-10
V4R_CUT_RULE = "loosest cut in the variant's grid at which every one of its null runs flags 0 accounts"
# pass criteria (section 17), each variant judged on its own; all three must hold
V4R_PASS_RECALL = (("small_exact", 0.80), ("medium_jitter5", 0.50))   # mean planted recall over PLANT_SEEDS, >=
V4R_PASS_SHARE_RATIO = 1.5                # real flags' share <= 1.5 x the share of all accounts in candidate pairs
V4R_MEGA_THREAD = 1000                    # threads with >= this many comments in the period
# [SW v4, design section 18, Dec 7 2026] v4i, a DEVELOPMENT-ONLY group-level 10-second test on a full month,
# written before it runs. Pairs as v4c (subreddit scope, W = 10 s, busy cap 50); chance per pair from (subreddit,
# minute) profiles (lam_hour's formula, window_probs(V4I_W, V4I_BLOCK_S)), each data set from its own rows; an edge
# needs obs >= V4I_MIN_OBS and obs >= V4I_LAMBDA_RATIO x lambda; groups = connected components of the CORE_K-core;
# a component of more than V4I_GIANT accounts is reported and never flagged; p_G = Poisson upper tail of
# X_G = sum obs given Lambda_G = sum lambda over the group's edges; flagged = members of groups with p_G < cut.
V4I_W = 10
V4I_MAX_IN_WINDOW = 50
V4I_BLOCK_S = 60
V4I_MIN_OBS = 2
V4I_LAMBDA_RATIO = 2
V4I_GIANT = 500
V4I_CUT_GRID = tuple(10.0 ** -k for k in range(3, 61, 3))   # 1e-3, 1e-6, ..., 1e-60
V4I_CUT_RULE = "loosest cut in V4I_CUT_GRID at which every one of the nine null runs flags 0 accounts"
V4I_JITTER_BLOCK_S = 30
V4I_NULLS = (("minute", 1), ("minute", 2), ("minute", 3), ("hour", 1), ("hour", 2), ("hour", 3),
             ("jitter", 1), ("jitter", 2), ("jitter", 3))   # jitter: seconds re-drawn within V4I_JITTER_BLOCK_S
V4I_PASS_RECALL = (("small_exact", 0.80), ("medium_jitter5", 0.50))   # mean planted recall over PLANT_SEEDS, >=
V4I_PASS_SHARE_RATIO = 1.5                # real flags' share <= 1.5 x the share of all accounts in candidate edges
V4I_MEGA_THREAD = 1000                    # threads with >= this many comments in the month
# [SW v5, design section 19A, Dec 8 2026] v3.1, the upgrades for the next scoring month, written before any v3.1 code
# exists or any data is read. v3 itself is unchanged (same second, subreddit scope, V3_MAX_ACCOUNTS_PER_SECOND,
# CORE_K core); V3_PREFILTER_MIN_OBS (2 shared seconds) is a rule at every grid value (design 19A notes). Nothing
# here is in the frozen June predictions; a v3.1 predictions file must freeze this version before a scoring month.
# 1. nine shuffled copies: seconds re-drawn within the minute (sw_run.null_rows), seeds 1-9; minute seed 1 = June's
V31_NULLS = (("minute", 1), ("minute", 2), ("minute", 3), ("minute", 4), ("minute", 5), ("minute", 6),
             ("minute", 7), ("minute", 8), ("minute", 9))
# 2. per-pair edge p grid (loose to strict); flags at t = the CORE_K-core of edges with p < t. Decoy FDR(t) = mean
# copy flags / real flags (unique accounts). FDR cut = the loosest grid value with real flags >= 1 and FDR <= line.
V31_EDGE_P_GRID = (5e-2, 2e-2, 1e-2, 5e-3, 2e-3, 1e-3, 1e-4, 1e-5, 1e-6, 1e-8, 1e-10)
V31_FDR_LINE = 0.10
V31_FDR_RULE = "loosest value in V31_EDGE_P_GRID with real flags >= 1 and decoy FDR <= V31_FDR_LINE"
# [version 6, design 19D, Dec 8 2026] if no grid value meets V31_FDR_RULE, the cut falls back to this rule (else no cut)
V31_FALLBACK_RULE = "loosest value in V31_EDGE_P_GRID at which every one of the nine copies flags 0 accounts"
V31_JUNE_EDGE_P = 0.001                   # the June rule (= V3_EDGE_P), also reported for continuity
# 3. harder planted operations: lag events (first member at the event time, each other member a uniform whole
# number of seconds later in [1, L]; L in the jitter field). Seeds: SeedSequence([PLANT_SEED_BASE + seed, index in
# V31_LAG_SCENARIOS, 0, 0, V31_LAG_SEED_TAG]); the other scenarios are June's v3 runs unchanged.
V31_LAG_SCENARIOS = (
    ("medium_lag3", 1, 30, 80, "lag", 3),
    ("medium_lag60", 1, 30, 80, "lag", 60),
    ("medium_lag300", 1, 30, 80, "lag", 300),
)
V31_LAG_SEED_TAG = 1
V31_U6_SCENARIOS = ("small_exact", "medium_exact", "sparse_exact", "medium_jitter5", "medium_lag3", "medium_lag60",
                    "medium_lag300", "cross_sub_exact")   # U6: mean recall over these x PLANT_SEEDS at the FDR cut
# 4. robustness grid: chance block (seconds) x core k, each point at its own FDR cut; (60, 3) is v3.1 itself.
V31_GRID_BLOCKS_S = (30, 60, 120)
V31_GRID_CORE_K = (2, 3, 4)
V31_MAIN_POINT = (60, 3)
V31_P1 = (("small_exact", 0.80), ("medium_exact", 0.80))   # mean recall over PLANT_SEEDS, >=
V31_P2 = (("sparse_exact", 0.60),)
# months a v3.1 run may read besides development-only months: only months frozen by a v3.1 predictions file
V31_FROZEN_MONTHS = ("2026-05",)          # [version 7, design 19E, Dec 9 2026] May 2026, frozen by the v3.1 predictions file
# 5. dump gap audit: an hour is a flagged outage if missing / (present + missing) > max(floor, mult x the month's
# median hourly missing share), or if present < ratio x the median present count of the same UTC hour of week.
V31_GAP_MISSING_FLOOR = 0.05
V31_GAP_MEDIAN_MULT = 3
V31_GAP_HOUR_OF_WEEK_RATIO = 0.5

# ---------------------------------------------------------------- ST-13 planted operations
# (name, operations, accounts, events per 7 days, mode, jitter seconds) [E1]: same_second_pairs.SCENARIOS (v3) and
# same_window_pairs.SCENARIOS (v4c). Events are scaled by days / 7 (Edison 1 scaled by number of weeks).
V3_SCENARIOS = (
    ("small_exact", 1, 10, 30, "exact", 0),
    ("medium_exact", 1, 30, 80, "exact", 0),
    ("sparse_exact", 1, 10, 10, "exact", 0),
    ("medium_jitter5", 1, 30, 80, "jitter", 5),
)
V4_SCENARIOS = V3_SCENARIOS + (
    ("medium_jitter10", 1, 30, 80, "jitter", 10),
    ("medium_jitter30", 1, 30, 80, "jitter", 30),
)
# [SW] planted operations with a known blind spot, reported and never used to choose anything: each event's 2-4
# accounts post in DIFFERENT subreddits in the same second (subreddit scope cannot see it; expected recall 0).
CROSS_SUB_SCENARIOS = (("cross_sub_exact", 1, 30, 80, "cross", 0),)
PLANT_SEEDS = (1, 2, 3)
PLANT_SEED_BASE = 100                     # run seed = PLANT_SEED_BASE + seed [E1]
PLANT_OFFSET_H = 0                        # events on weekdays 09:00-17:59 at UTC + PLANT_OFFSET_H [E1]
PLANT_OFFICE_HOURS = (9, 18)
DAYS_PER_EVENT_UNIT = 7
# [SW] where a planted operation posts: PLANT_HOME_SUBS distinct subreddits drawn with probability proportional to
# their comments in the month, among subreddits with >= PLANT_MIN_SUB_COMMENTS comments. Each event happens in one
# home subreddit (uniform), at the time of a real comment in that subreddit; solo comments likewise.
PLANT_HOME_SUBS = 3
PLANT_MIN_SUB_COMMENTS = 1000

# ---------------------------------------------------------------- ST-01 SEC and MIN2 [E1]
MIN_POSTS = 30                            # accounts with >= 30 comments in the month are tested
FINE_BINS_AT = 300                        # 60 bins at or above this many comments, else 6
ALPHA = 0.001                             # SEC two-sided (p < ALPHA or p > 1 - ALPHA); MIN2 step 1 clumped side
SESSION_GAP_S = 1800                      # MIN2 sessions: runs of comments with gaps <= 30 minutes
N_SHIFTS = 999                            # MIN2 session-shifted copies; flag only if beaten by none of them
SHIFT_RANGE = (-1800, 1800)               # each session moved by a uniform whole-second offset in [lo, hi)
NULL_SEED = 7                             # MIN2 permutation seed (st01_min_session.NULL_SEED)
RHYTHM_NULL_SEEDS = {"sec_redrawn": 1, "min_redrawn": 1, "min2_minutes_redrawn": 1, "min2_sessions_shifted": 2}
RHYTHM_SIZE = 20                          # planted accounts per scenario run
RHYTHM_SCENARIOS = ("sched_exact", "sched_quarter", "sched_every15")
# [SW] random numbers per account come from numpy's PCG64 seeded by (seed, account hash), so a result does not
# depend on the order accounts are read in (Edison 1 used one Python stream across accounts in load order).

# ---------------------------------------------------------------- months [SW]
# Epoch seconds UTC, [start, end). The sealed window is wave_constants.py's (VERSION 2). The lock is the owner's
# brief for this design (Dec 6 2026): everything from Nov 3 2026 00:00 US Eastern on (it covers wave_constants'
# brigade v2 test week, Nov 3-9, and the keyword study windows from Nov 17, plus the days between them).
SEALED_WINDOWS = (
    ("sealed reserve test window, Oct 6-19 2026 US Eastern", 1791259200, 1792468800),
)
LOCKED_WINDOWS = (
    ("Nov 3 2026 00:00 US Eastern onward: brigade v2 test week, keyword study test windows, until scored",
     1793682000, None),
)
# A month touching a sealed or locked window is refused before any data is opened (this program has no seal mode).
# Months already read sitewide by another Edison test: usable for development only, never for scoring.
DEV_ONLY_WINDOWS = (
    ("September 2026, read sitewide by ST-04 (and the Fault Line waves pass)", 1788220800, 1790812800),
)
