"""Wave attribution (keyword study design, section 9.6): every rule, threshold, window, label definition, clustering
setting and seed, VERSION 2 (Dec 1 2026). DATA ONLY: no code runs here.

Version history: v1 (sha256 8a19ccdc..., git fab22a1, never run) -> v2 (owner, Dec 1 2026): September 2026 is the
month and the clustering month (in place of May); t0 is the deep dive's thread-level burst start (the sub-wide
onset is kept as information only); acts and footprint tables are deleted 90 days after the run.

Owner rule (Dec 1 2026): this module and the design's version-1 table are the only places these values live. The
programs take only input paths, output paths and the month; no flag, environment variable or config file changes a
rule. Every program checks this file's sha256 against wave_constants_lock.py before it opens any data and refuses on
a mismatch. A constant is never edited in place: a change is a dated design addendum plus a new VERSION with a new
recorded hash. Every output carries VERSION and the hash.

Items marked [impl] are not in the design's version-1 table: they are the concrete readings the code needed where
the table is silent. They are listed for the owner's dated design entry (they are frozen here like everything else).

Dodge spellings are NOT here (design 6.1): they come from the private terms file, pinned below by its sha256.
"""

VERSION = 2
FROZEN_ON = "2026-12-01"
DESIGN = "docs/drafts/keyword-bot-study-design.md section 9.6 (commits 604f184, beac293) + owner decisions Dec 1 2026"

# ---------------------------------------------------------------- months and locks
CLUSTER_MONTH = "2026-09"                 # sub clusters are built from September 2026 only (owner, Dec 1, v2)
FIRST_MONTH = "2026-09"                   # September first (owner, Dec 1, v2); later months only by a dated decision
DELETE_AFTER_DAYS = 90                    # acts and footprint tables (and the work dir) deleted 90 days after the run
# Locked windows, epoch seconds UTC, [start, end); never read (design 9.6 "Months never read"; brigade locks.py)
SEALED_WINDOWS = (
    ("sealed reserve test window, Oct 6-19 2026 US Eastern", 1791259200, 1792468800),
)
LOCKED_WINDOWS = (
    ("brigade v2 test week, Nov 3-9 2026 US Eastern", 1793682000, 1794286800),
    ("keyword study test windows, Nov 17 2026 00:00 US Eastern onward (December included) until scored",
     1794891600, None),
)
# A month that touches a LOCKED window is refused before any data is opened. A month that touches a SEALED window is
# read with the seal on: records created in the window, and records in threads whose post was created in the window,
# go only to one sealed tar (as kwfilter.py --seal), and the server refuses hours whose 28-day look-back touches it.

# ---------------------------------------------------------------- new to sub (design 7.1)
LOOKBACK_DAYS = 28
LOOKBACK_S = LOOKBACK_DAYS * 86400
SKIP_AUTHORS = ("AutoModerator",)         # plus every author starting "[" (as firstseen.py); such rows keep a = 0

# ---------------------------------------------------------------- expectation and peaks (brigade alarm v2 rule)
MIN_SUB_COMMENTS = 1000                   # a sub gets an expectation only with >= 1,000 comments in the month
EXPECTATION = "level(sub) x profile(sub, hour of day x weekday/weekend), fitted on the month's other days"
# [impl] cells: UTC hour of day 0-23 + 24 x weekend (Saturday, Sunday UTC), as brigade_alarm.cell_of
WEEKEND_DAYS = (5, 6)                     # Monday = 0
# [impl] "fitted on the month's other days": for an hour on day d, the cell mean over the usable hours of the other
#        days (one level per sub makes the alarm's IPF closed-form); NB extra variance alpha by moments on the same
#        other-day hours: alpha = max(0, sum((y - mu)^2 - mu) / sum(mu^2)); alpha = 0 -> Poisson
PEAK_QUANTILE = 0.999                     # above the 99.9% point (y > NB ppf(0.999))
PEAK_MIN_ACCOUNTS = 5                     # and at least 5 distinct outsider accounts
ONSET_MAX_HOURS = 12                      # walk back at most 12 h while outsider accounts > expectation
END_MAX_HOURS = 12                        # walk forward the same way
# [impl] a later peak inside an earlier wave's span (onset..end) joins that wave (counted in "peaks merged"); a later
#        wave's onset walk stops at the earlier wave's end
# [impl] the wave's outsider accounts = distinct accounts with an arrival in the wave's sub from the onset hour to the
#        end hour (all threads); the share of roamers for "search-reachable only" is taken over them (the same share
#        over the wave thread's accounts is recorded beside it)
WAVE_THREAD_MIN_ACCOUNTS = 5              # wave's thread: most distinct outsider accounts in the wave, at least 5
# [impl] tie between threads: the one whose first outsider arrival in the wave is earliest, then lowest thread id
# t0 (v2, owner Dec 1 2026; the brigade deep dive's rule): the earliest time t >= the thread post's created_utc at
# which >= BURST_MIN_ACCOUNTS distinct outsider accounts (new to the sub, 7.1) comment in the wave thread within
# [t, t + BURST_S); t is the burst's first comment; any outsider comment in the month counts. No such burst ->
# "insufficient data" (no burst). The sub-wide walk-back onset is still computed and reported, as information only.
BURST_MIN_ACCOUNTS = 5
BURST_S = 1800

# ---------------------------------------------------------------- triggers
TRIGGER_WINDOW_S = 12 * 3600              # a trigger counts only in the 12 h before t0
TOL_REDDIT_S = 0                          # Reddit pointer: at or before t0
TOL_CHAT_S = 120                          # chat message: up to 2 min after t0
TOL_TRANSCRIPT_S = 600                    # stream transcript: up to 10 min after t0
TITLE_MATCH_WORDS = 6                     # 6 words in a row, case and punctuation ignored
CHAT_TITLE_MIN_CHATTERS = 3               # a chat title mention needs >= 3 different chatters
# [impl] title words: lower case, apostrophes removed, then runs of [a-z0-9]; a 6-word window is hashed with
#        blake2b-64(" ".join(words), person=TITLE_PERSON) on the pod, so no title text leaves the pod
TITLE_PERSON = b"kwwv-title6"
TITLE_APOSTROPHES = "'’‘`"
TITLE_WORD_RE = r"[a-z0-9]+"
# [impl] titles are hashed on the pod only for threads with >= WAVE_THREAD_MIN_ACCOUNTS comments in the month
#        (a wave's thread needs that many outsider accounts), from this month's posts and the previous month's
TITLE_CHECK_SAMPLE = 50                   # [impl] title matches drawn (SEED) for the hand check
# [impl] a pointer inside the wave thread itself (source thread = target) is not a trigger; the "linking sub" and
#        the trigger-to-t0 delay are those of the earliest qualifying trigger; "active in the linking sub" = any
#        post or comment there in the 28 days before t0 (first-seen index query)
# [impl] a chat title mention is made when the 3rd different chatter's first matching message is written; an
#        address mention by one message; a transcript mention by one segment start; "reactive" = the first such
#        mention (or pointer) falls after t0 + its tolerance
# [impl] stream and chat sources; coverage of a source on a day = any logged interval of that kind on that UTC day
STREAM_SOURCES = ("hasan", "destiny")
STREAM_KINDS = ("live", "chat", "transcript")

# Reddit addresses (all the usual forms); thread id = base-36 post id
LINK_RES = (
    r"(?:https?://)?(?:[a-z0-9-]+\.)?reddit\.com/r/[a-z0-9_]+/comments/([a-z0-9]{4,9})",
    r"(?:https?://)?(?:[a-z0-9-]+\.)?reddit\.com/comments/([a-z0-9]{4,9})",
    r"(?:https?://)?redd\.it/([a-z0-9]{4,9})",
    r"(?<![a-z0-9.])/?r/[a-z0-9_]+/comments/([a-z0-9]{4,9})",   # relative link (markdown)
    r"\bt3_([a-z0-9]{4,9})\b",                                  # bare full name
)
SHARE_LINK_RE = r"(?:https?://)?(?:[a-z0-9-]+\.)?reddit\.com/r/[a-z0-9_]+/s/[a-z0-9]+"   # unresolved, counted
LINK_GATE = ("reddit.com", "redd.it", "/comments/", "t3_")    # cheap byte test before the link regexes
LINK_KIND = {"comment": 1, "post_body": 2, "post_url": 3, "crosspost": 4, "share_unresolved": 8}

# ---------------------------------------------------------------- labels (design 9.6, exact order)
LABELS = ("insufficient data", "link-traced", "stream-traced", "search-reachable only", "untraced")
SPREAD_LABEL = "spread over threads"      # no thread with >= 5 outsider accounts: counted, not labelled
# insufficient data: (v2) t0 within 12 h of the start of the usable data, or no burst; or the hours involved fail
# completeness;
# or the thread hit the comment cap without pre-cap fields (never true here: the pass keeps every row, no cap)
INSUFFICIENT_EDGE_HOURS = 12
# [impl] completeness: an hour fails when the sitewide count of comments in it is below
#        COMPLETENESS_MIN_RATIO x the median of the same hour of the week in the other weeks of the month (counts
#        per hour, never ID gaps; design 13); "hours involved" = from (t0 - TRIGGER_WINDOW_S) to the wave's end hour
COMPLETENESS_MIN_RATIO = 0.5
SEARCH_MIN_ROAMER_SHARE = (1, 2)          # at least half of the wave's outsider accounts are roamers for that name
# [impl] "search-visible name token in the thread's title or body before t0": the thread post's visible bit
#        (step-zero rules below); the post must be in this month's or the previous month's posts file

# ---------------------------------------------------------------- roamers and home clusters
ROAMER_MIN_OTHER_CLUSTERS = 3             # arrivals in >= 3 fine clusters other than the home cluster, in the month
ROAMER_MIN_NAMED_SHARE = (2, 3)           # >= two thirds of those arrivals in threads where the name was written
# [impl] arrival = an account's first comment in a thread, the account being new to that sub (7.1) at that moment;
#        "name already written" = the name's search-visible token in the thread post or an earlier comment of the
#        thread (strictly earlier time); unclustered subs count as no cluster
# [impl] home cluster: fine cluster holding the most of the account's items (posts + comments) in the month,
#        with >= HOME_MIN_ITEMS items and that cluster >= HOME_MIN_SHARE of them (the brigade alarm's home rule);
#        otherwise "too little history" (< HOME_MIN_ITEMS) or "no home" (spread); ties -> lowest cluster number
HOME_MIN_ITEMS = 5
HOME_MIN_SHARE = (2, 5)

# ---------------------------------------------------------------- per-wave timing (TS1 folded in, design beac293)
TIMING_STATS = ("delay_median_s", "delay_iqr_s", "gap_median_s", "gap_min_s", "gap_share_under_600s", "burstiness")
GAP_SHORT_S = 600
# delay = thread post time to each outsider arrival in the wave; gaps between consecutive outsider arrivals;
# burstiness = (s - m) / (s + m), m = mean gap, s = population standard deviation of the gaps
# [impl] IQR = numpy percentile 75 - 25 (linear); statistics need >= 2 arrivals (gaps) and a known post time

MATCHED_THREADS_PER_WAVE = 10            # [impl] deletion/removal: up to 10 same-sub threads with no wave, nearest
                                          #        in comments in the month (ties: lower thread id)
BUSIEST_TOP_SHARE = (1, 100)              # busiest-thread flag: top 1% of the sub's threads by comments in the month
# [impl] rank by comment count, ceil(1% of the sub's threads), ties at the cut all flagged

# ---------------------------------------------------------------- clustering (May 2026 only)
CLUSTER_MIN_ACCOUNTS = 200
ATTACH_MIN_ACCOUNTS = 30
LIKENESS = "cosine between account-day vectors"   # account-day = an account active in the sub on a UTC day
LINKAGE = "average"                               # distance = 1 - cosine
FINE_CUT_RANGE = (10, 40)                         # best average silhouette, smaller number on a tie
COARSE_CUT = 6
# [impl] subs ordered by lower-case name; equal distances resolved by the lower index (deterministic NN-chain);
#        silhouette of a singleton cluster = 0; a small sub sharing no account-day with any clustered sub is
#        "unclustered"; cluster numbers ordered by each cluster's first sub in name order
SEED = 20261201                                   # the only random draws are the hand-check samples

# ---------------------------------------------------------------- reporting
MIN_CELL = 5                                      # below 5 accounts: "under 5"
NAME_GROUP_ORDER = ("target", "placebo", "wrong-person", "no listed name")   # [impl] thread post precedence
ACCOUNT_TYPES = ("roamer for a target", "roamer for a placebo name", "home cluster elsewhere",
                 "too little history", "first seen in the look-back", "other")
# [impl] account types are flags, not exclusive (an account can be in several); "first seen in the look-back" = the
#        account's first row anywhere in the two index months is at or after the arrival's look-back start; "home
#        cluster elsewhere" = a home cluster that is not the wave sub's fine cluster

# ---------------------------------------------------------------- names and search tokens (step zero, design 22)
TARGETS = ("hasan", "destiny", "ethan", "pakman", "profdave", "asmon", "hutch", "lonerbox")
PLACEBOS = ("ludwig", "xqc", "pokimane", "atrioc")
NAMES = TARGETS + PLACEBOS
# token bitmask, 4 bits per name in NAMES order: +0 visible to search, +1 invisible spelling (glued, misspelt,
# dodge, split), +2 other word for the same person, +3 wrong-person match (hasan/destiny only)
TOK_BITS = {"visible": 0, "invisible": 1, "other": 2, "wrong": 3}
# visible token and invisible forms per name (identical to scripts/kwstudy/m1_sep.py CFG_RAW as of Nov 30 2026)
TOKEN_CFG = {
    "hasan":    {"v": "hasan", "misspell": r"^(?:hass+an|hasaan|hassaan)$", "other": r"^(?:piker|pikers|pikerchu)$"},
    "destiny":  {"v": "destiny", "other": r"^(?:dgg|bonnell?|omniliberal)$"},
    "ethan":    {"v": "ethan", "other": r"^(?:h3h3\w*|h3pod\w*|teddyfresh)$"},
    "pakman":   {"v": "pakman", "glue_any": True},
    "profdave": {"v": "dave", "other": r"^farina$", "glued_re": r"^(?:prof|professor)dave\w*$|^davefarina\w*$"},
    "asmon":    {"v": "asmongold", "other": r"^(?:asmon|asmons|asmond|asmondgold|zackrawrr)$"},
    "hutch":    {"v": "hutch", "glued_skip": r"^hutchins"},
    "lonerbox": {"v": "lonerbox", "misspell": r"^lonrbox$", "phrase": r"\blone?r\s+box\b"},
    "ludwig":   {"v": "ludwig", "other": r"^ahgren$"},
    "xqc":      {"v": "xqc", "other": r"^lengyel$"},
    "pokimane": {"v": "pokimane", "other": r"^(?:poki|imane)$"},
    "atrioc":   {"v": "atrioc"},
}
TOKEN_RE = r"[A-Za-z0-9]+"
CAMEL_RE = r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|[0-9]+"
# visible beats ambiguous beats invisible (m1_sep.classify); plural (name+s/es) and camelCase glue are ambiguous:
# no bit is set for an ambiguous-only text
# private terms file {"dodge": {name: regex}, ...}: the dodge regexes are added as kind "dodge" (invisible bit)
PRIVATE_TERMS_SHA256 = "4c1fa2b8325dac1426a7f2602f80973bce9da4e1d5a5adc54d732b2448110a41"
# wrong-person (tier X of scripts/context_mismatch/kw.py): every bare mention of the name is an excluded one
WRONG_PERSON = {
    "hasan": {
        "bare": r"\bhas+an\b",
        "after": r"^\W{0,2}(minhaj|nasrallah|rouhani|ali\b|al[- ]|ibn\b|diab|sheikh|mohamed|muhammad|akbar|"
                 r"abdullah|yusuf|sabbah|fayyad|fardan|wardak|kodmani|ershad|mahmud|mahmoud|rowhani)",
        "before": r"\b(mehdi|maggie|sen\.?|senator|mk|minister|imam|sheikh|president|gov\.?|governor)\s+$",
        "strong": r"\bhasan[\s_-]*abi\b|\bhasan[\s_]*piker\b|\bpiker\b|\bhasanabi\w*",
    },
    "destiny": {
        "bare": r"\bdestiny\b",
        "before": r"(\b(my|our|your|his|her|their|its|own|whose|manifest|date with|shared|common|national|"
                  r"historic|historical|future|divine|ultimate|true|final|collective|economic|political)\s+)$",
        "after": r"^(\s*(2|ii|1\b|child|'s child|’s child|the game|of (the|a|our|their|this|his|her|mankind|"
                 r"humanity|nations?|people|the world)\b|raid|strike|guardian|bungie|grimoire|exotic|crucible|vanguard))",
        "game": r"\b(bungie|destiny ?2|guardians?|raids?|exotics?|crucible|lightfall|final shape|vault of glass|"
                r"warlock|titan|hunter class|xur)\b",
        "streamerish": r"\b(hasan|dgg|bonnell|steven|stream\w*|debat\w*)\b",
        "strong": r"\bdgg\b|\bdestiny\.gg\b|\bdestiny\s*gg\b|\bbonnell?\b",
    },
}
QUOTE_LINE_RE = r"^\s*(>|&gt;).*$"        # quoted lines are removed before matching (kw.own_text)

# ---------------------------------------------------------------- row flags (acts table)
FLAGS = {"post": 1, "toplevel": 2, "author_gone": 4, "body_deleted": 8, "body_removed": 16,
         "meta_deleted": 32, "meta_removed": 64, "deleted_later": 128, "mod_distinguished": 256}
# self-deleted = body_deleted or meta_deleted or deleted_later; removed = body_removed or meta_removed (posts also:
# removed_by_category not deleted)  [impl]: "[deleted]" body = self-deleted; "[removed]" = moderator/admin removal;
# Arctic Shift _meta.removal_type containing "delet" = self, any other value = removal
