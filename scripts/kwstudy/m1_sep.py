"""M1 literal-string contrast on the sitewide keyword filter output. (The file keeps its first name; the months are
parameters, --month YYYY-MM or --months.) [review2 S9, Dec 3-4 2026] This line used to say "DEVELOPMENT look, not a
registered test". The same script makes the development looks and the registered M1b ("Lamp") run; whether a
results file is the registered run is decided by score_m1b.py, not here.

Reads the kwfilter output for the month (read-only):
    ~/socialscope_data/dumps/kwstudy/<month>/          (or --base / $KW_BASE)
Writes aggregates only (no usernames, no texts, no per-account rows) to
    ~/socialscope_data/kwstudy_results/<month>/m1/     (or --out / $KW_OUT)
    m1_results.json        aggregates. PRIVATE AS IS: it names subs and carries small counts; quote from it only
                           after checking each number, never commit it whole to the public repo.
    m1_forms_PRIVATE.json  the raw invisible word forms seen (dodge spellings, glued handles; a glued handle can be
                           an account name). Never commit or quote it publicly.

Revised Nov 30 2026 after an independent blind review of the first version (commit fa98581). What each finding
changed is marked "[review N]" in the code. The September numbers made with the first version are superseded.

Version 3 (Nov 30 2026, night; owner-approved fixes after the September v2 look):
  * Comment unit: ONE counted item per thread (the thread's earliest item in the arm). v2 counted replies to every
    trigger item in a thread, so a visible comment thread (~12 trigger comments) had ~10x the chances of an
    invisible one (~1.1). Posts are unchanged. Other trigger items in the thread are description only.
  * Thread size: the true size at item time is not in the filter output and the first-seen index has no thread
    data, so the main stratum keeps size "na" unless an index provides thread_size_at. Comment tables add
    mh_matched_size_proxy, a LABELLED sensitivity that uses the thread post's num_comments as stored in the dump
    (collected after posting, lag unknown; can include replies to the counted item, so it is partly an outcome).
    Counting earlier kept rows in the thread was rejected: the filter keeps keyword rows, so it is biased by arm.
  * Utility bots: --utility-bots FILE (private JSON {"accounts": [...]}, socialscope-private
    scripts/kwstudy/utility_bots.json) and --expect-bots-sha256. No bot names in this repo.
  * Pooling: --months YYYY-MM,... reads each month's filter folder under --base-root and opens that month's index
    in turn; all items go into one set of tables, strata stay within sub (no month term).
  * Seal: an item is out when [t - 28 d, t + 7 d) touches Oct 6-19 (its follow window or its replies' look-back),
    so no October 2026 item qualifies and October is not read at all until the seal opens.
  * Matching (design 8.2 as of public b4d67bb): PRIMARY = mh_similar_sub, MH over groups of sub group x item type x
    thread age x thread size, sub group = mention-rate bin (7.1) x activity band x topic group, from the 28 days
    before the 14-day design window of the thread's first counted reply; interval by resampling whole subs;
    minimum 300 visible / 150 invisible. CHECK = mh_matched (same sub), "not available" under 30 matched invisible
    threads; low_confidence when its interval excludes the similar-sub estimate. Inputs: --topic-groups FILE
    (+ --expect-topics-sha256; the table is private) and the index module's open_sub_activity(). The server's
    activity source counts ACCOUNT-DAYS (distinct accounts posting in the sub that day), a labelled proxy for the
    design's comment counts; it is also the mention-rate denominator. Threads whose look-back leaves the read
    months are not placed (counted). --items-from/--items-to limit item days (pooled E3-W3).
  * Argon review (public 6167df7): tier B (kw.py v2: bare "hasan" and bare "destiny" in one text) is on-topic and
    a B text is a context for tier C; a context parent counts even if it carries no arm; classify() scans every
    token; account mentions (u/name) never enter the forms file. Known limits, not fixed here: (a) for posts the
    item-type, age and size terms are constant ("post", "post", size at posting), so post strata reduce to the sub
    (same-sub) or the sub group (similar-sub); (b) a month's replies come only from that month's filter output, so
    items in a month's last 7 days are never used (about 23% of item days) and replies more than 7 days after the
    item are not counted; the design dates windows by the reply, which this item-dated contrast does not do.

What it does, per name (8 targets, 4 placebo names):
  * Classifies each trigger item's own text (posts: title + selftext; comments: body) by Reddit-search visibility
    of the name's token, using the step-zero rules (Nov 30 2026, post search): case-insensitive, any
    non-alphanumeric character splits words (possessives, `_` and `-` split), no fuzzy, no substring. Forms step
    zero did not test (plural name+s, camelCase glue) are AMBIGUOUS and left out of every arm.
  * Exposure is judged per reply, at reply time, on the thread [review 4]: exposed by the post (the thread's post
    names the token; post search, confirmed by step zero), exposed by an earlier comment only (comment search;
    confirmed by step zero part 4 on Dec 4 2026, until then marked UNCONFIRMED here), or unexposed.
  * Arms (design 8.2), on-topic = tier A or C (C includes a bare form under a tier A post or parent):
      vis_on               own text visible, thread post visible (post-exposed; the confirmed version)
      vis_on_comment_only  own text visible, post not visible (rests on comment search: step zero part 4). Since Dec 4
                           2026 [review2 B3] under the same cut as the invisible arms (CUT_RULE): not counted when
                           the thread already carried the token, and its replies stop counting once another
                           comment carries it. Since the third review (B-1, Dec 4 2026) also not counted
                           when the item or its post is visible for another listed name, as inv_on [review 6].
      vis_X / vis_D        wrong-person (lookalike flag) / bare form alone, same exposure split
      inv_on               HEADLINE invisible arm: glued handles, misspellings, dodge spellings (and the split
                           form "loner box") only [review 3]; post not visible; not visible for any other name in
                           the item or its post [review 6]. Only replies unexposed by any route count.
      inv_other            "other words for the same person" (surname, community name, brand), its own arm
  * Outcome unit: the THREAD with at least one outsider reply (design 16) [review 7]; items, replies and accounts
    are reported as description. Replies: direct replies within 7 days, by other accounts; dropped and counted
    per arm: [deleted], AutoModerator, a utility-bot list, mod-distinguished, removed bodies, self-replies.
  * OUTSIDER = new to the sub: no post or comment in that sub in the 28 days before the reply (design 7.1). The
    answer comes from a pluggable index [review 1]: --index FILE.py, a module with
        open_index(month, lookback_days, sealed) -> object with
            author_hash(author) -> hashable          (the index's own salted hash)
            new_to_sub(author_hash, sub, t) -> bool | None   (None = not covered; such replies are left out)
            label (str), coverage_biased (bool)
            optional: thread_size_at(thread_id, t) -> int | None     (comment count before t; matching)
                      baseline_outsider_share(sub, day) -> float|None (all replies in that sub and UTC day)
    Without --index the old keyword-row version is used as a LABELLED FALLBACK: it sees an account's activity
    only next to keyword items, so it calls regulars of keyword-sparse subs "new" (the review's synthetic world:
    57% "outsiders" in sparse subs, 0% in a dense one, with no real outsiders). Every output made with it is
    marked "coverage-biased, do not read".
  * Ratios: crude thread-level ratio (thread bootstrap) and a matched Mantel-Haenszel ratio within strata of
    sub x item type x thread age x thread size [review 5] (sub-cluster bootstrap). When more than 2.5% of draws
    are not finite the upper limit is "unbounded"; a zero arm reports its 3/n upper bound [review 7].
  * One development headline, declared here before this version's output was read [review 9]: the matched MH
    ratio, post unit, Hasan, S1 exclusions, vis_on over inv_on. Everything else is exploratory.

Lamp freeze review (Dec 3 2026; independent review of the M1b test before the freeze). Marked "[review lamp-N]":
  1. A month that can hold no item (October 2026) is read for the 28-day mention look-back only: its trigger rows
     go into the mention counts, no item is made, every guard stays. A look-back day that touches the sealed window
     stays unknown. Owner decision Dec 3 2026 (evening): the design window that starts Nov 17 2026, and only that
     one, looks back 27 days (Oct 21 - Nov 16 UTC), because its 28th day (Oct 20 UTC) touches the seal; its
     activity and mention counts are scaled by 28/27 before binning (window_lookback).
  2. Comment items in a month's last 7 days are used when the next month's replies to them are supplied
     (--next-replies MONTH+comments=FOLDER). A reply dated in a later month is flagged by THAT month's index; an
     item whose follow window runs into a month with no index is dropped, never counted on part of its replies.
  8. The script's own sha256 (CRLF read as LF) is checked at the start against --expect-script-sha256.
  9. The test lock also refuses a predictions file that still carries the DRAFT box.
  11. The one-sided p counts a 0/0 resample as "at or below 1" and is stored unrounded; --items-from/--items-to
      take an exact time with its offset.

Lamp freeze review 2 (Dec 3-4 2026; second independent review, fresh clone). Marked "[review2 Bn]" / "[review2 Sn]":
  B1. The run's UTC start time is written to results["run"]; score_m1b.py refuses a fallback window started before
      its no-data date. The commit, Python and numpy versions are recorded beside it.
  B3. Replies to an unfindable-arm item stop counting once a findable token appears in a later comment of the
      thread (thread_records), and an unfindable item under an earlier findable comment is dropped (arm_members).
      Until Dec 4 2026 the findable arm had no such cut, so with no real effect the outsider ratio was above 1
      (the review's synthetic world: 1.96; regulars 2.01). First answer (Dec 3-4): the scored hit also needs
      outsiders RELATIVE TO regulars: outsider_rr_over_regular_rr gets its own one-sided p (ne2_block). That
      holds only if outsiders and regulars reply at the same times, so it is kept as a second guard and is no
      longer the fix.
      THE FIX (owner decision Dec 4 2026: "apply the same cut to both arms"; see CUT_RULE): in the comment unit
      the findable arms in threads whose post does not carry the name (vis_*_comment_only, the M1b findable arm
      vis_A_comment_only among them) now follow the same two rules as the unfindable arms. An item is left out
      when its thread already carried the findable name before it, and replies to a counted item stop counting
      once ANOTHER comment in the thread carries the findable name. The counted findable item never triggers its
      own cut. What the cut removes (items, replies, threads) and how soon it falls are counted per arm as
      description. Not changed: findable arms whose thread post carries the name (every post-unit findable arm,
      and comments under a post that names the target) and inv_on_post_version have no cut; a ratio of an uncut
      findable arm over an unfindable arm is still cut on one side only and is labelled so.
  B5. The --index module file is hashed (sha256, CRLF read as LF) before it is loaded, and the hash is written to
      results["frozen"]; score_m1b.py checks it.
  S1. A --next-replies folder with no reply row stops the run. results["data_coverage"] records, per next-month
      folder, the rows read and their first and last time, and per month read the days of the item window and of
      the look-back that have no trigger row; score_m1b.py refuses an empty reply source or an empty item day.
  S9. The label and the log no longer call every run a development look.
  S10. NBOOT, the default of --nboot, is 10,000 (it was 2,000; the registered run needs 10,000).

Lamp freeze review 3 (Dec 4 2026; third independent review, fresh clones). Marked "[review3 X-n]":
  B-1. The other-name rule ([review 6]: an item is left out when it, or its thread's post, carries the findable
       token of a listed name outside its group) was applied to the unfindable arms only. It now applies to the
       findable comment-only arms (vis_*_comment_only, vis_A_comment_only among them) in the same way
       (arm_members). What it leaves out is counted per arm (items_left_out_names_another_listed_name). Not
       changed: findable arms whose thread post carries the name (description only) have no such rule; dodge
       spellings are left out of the accidental unfindable arms only, on purpose: a dodge is one of the ways a
       comment is unfindable, and a findable comment is findable whatever else it holds.
  B-3. Step zero part 4 (comment search) was done by hand on Dec 4 2026: the comment-only arms are no longer
       labelled "unconfirmed".
  S-3. The test lock also needs the committed predictions file to contain this script's own sha256
       (test_lock_status).

Sealed window: Oct 6-19 2026 (US Eastern) is never read. The script refuses a base path inside a sealed/ or
_stage/ folder, stops if any input row falls in the window, and leaves out items whose 7-day follow window
touches it. Usernames exist only in memory, hashed, and are never written.
"""
import argparse, bisect, collections, datetime, glob, hashlib, importlib.util, io, json, math, os, re, secrets, sys
import time, zlib
import numpy as np

SEED = 20260930
NBOOT = 10000                       # [review2 S10] was 2000 until Dec 3-4 2026; the registered run uses 10,000
FOLLOW_H = 168                      # replies counted within 7 days of the item
LOOKBACK_DAYS = 28                  # design 7.1 "new to sub"
# sealed reserve window (owner decision Nov 30 2026): 2026-10-06 00:00 to 2026-10-20 00:00 US Eastern (EDT, UTC-4),
# the same epoch bounds as the filter's 2026-10 run
SEALED = (1791259200, 1792468800)
# test lock (design 14, item 9; built Dec 3 2026): no record dated 2026-11-17 00:00 US Eastern (EST, UTC-5) or later is
# read until docs/keyword-hunt-predictions.md is committed with no uncommitted change to it or to this folder.
TEST_FROM = 1794891600
PREDICTIONS_FILE = "docs/keyword-hunt-predictions.md"
TEST_LOCK_OPEN = False              # set only by main(), from test_lock_status()

S1_EXCL = {"destiny", "asmongold", "livestreamfail", "h3h3productions"}
FEUD = S1_EXCL | {"hasan_piker", "leftoversh3", "dggsnark", "fearand"}

TARGETS = ["hasan", "destiny", "ethan", "pakman", "profdave", "asmon", "hutch", "lonerbox"]
PLACEBOS = ["ludwig", "xqc", "pokimane", "atrioc"]
NAMES = TARGETS + PLACEBOS

# name -> visible token and regexes on the lower-cased alnum token for each invisible kind
#   glued  : token contains the visible token but is not it (and is not an ambiguous plural/camelCase form);
#            glue_any: anywhere in the token; glued_re: only tokens matching this regex; glued_skip: never these
#   other kinds: token (or, for "phrase", the whole text) matches
#   Dodge spellings / nicknames are NOT in this public file (design 6.1 keeps them in the private keyword file).
#   They are loaded at run time from the private terms file: {"dodge": {name: regex}, "anchor_extra": {name: regex}}.
CFG_RAW = {
    "hasan":    dict(v="hasan", misspell=r"^(?:hass+an|hasaan|hassaan)$", other=r"^(?:piker|pikers|pikerchu)$"),
    "destiny":  dict(v="destiny", other=r"^(?:dgg|bonnell?|omniliberal)$"),
    "ethan":    dict(v="ethan", other=r"^(?:h3h3\w*|h3pod\w*|teddyfresh)$"),
    "pakman":   dict(v="pakman", glue_any=True),
    # [review 12] "dave" glued anywhere caught ordinary words (Davenport); only the handle forms count as glued
    "profdave": dict(v="dave", other=r"^farina$", glued_re=r"^(?:prof|professor)dave\w*$|^davefarina\w*$"),
    "asmon":    dict(v="asmongold", other=r"^(?:asmon|asmons|asmond|asmondgold|zackrawrr)$"),
    "hutch":    dict(v="hutch", glued_skip=r"^hutchins"),
    "lonerbox": dict(v="lonerbox", misspell=r"^lonrbox$", phrase=r"\blone?r\s+box\b"),
    "ludwig":   dict(v="ludwig", other=r"^ahgren$"),
    "xqc":      dict(v="xqc", other=r"^lengyel$"),
    "pokimane": dict(v="pokimane", other=r"^(?:poki|imane)$"),
    "atrioc":   dict(v="atrioc"),
}
# [review 3] the headline invisible arm: spellings of the name the bare-token search cannot find (design 8.2 and
# the step-zero consequence in section 22). "split" is lonerbox's "loner box", a spelling of the same handle.
# "other" (a different word for the same person) is insider vocabulary and is reported as its own arm.
HEADLINE_KINDS = {"glued", "misspell", "dodge", "split"}
NEVER = 1 << 62
SIZE_PROXY_NOTE = ("PROXY, sensitivity only: the thread post's num_comments as stored in the monthly dump (collected "
                   "some time after posting, lag unknown), not the size at item time; it can include replies to the "
                   "counted item itself, so it is partly an outcome")

# [review2 B3, Dec 4 2026] The cut, one rule for both arms (owner decision Dec 4 2026). Before this date only the
# unfindable arms had it: the findable arm kept every reply, so a world with no effect gave an outsider ratio near
# 2. Written into every results file as results["cut_rule"].
CUT_RULE = {
    "rule": "A thread becomes findable when a comment in it carries the findable name. (1) An item is left out "
            "when, before it was written, its thread already carried the findable name of a name in its group: in "
            "the thread's post, or in another comment. (2) Replies to a counted item stop counting once another "
            "comment in the thread, not the counted item itself, carries that name: a reply is left out when such "
            "a comment is dated before it.",
    "arms_with_the_cut": "every unfindable arm (inv_*) but inv_on_post_version; and, in the comment unit, the "
                         "findable arms in threads whose post does not carry the name (vis_on_comment_only, "
                         "vis_X_comment_only, vis_D_comment_only, vis_A_comment_only)",
    "arms_without_the_cut": "findable arms whose thread post carries the name (vis_on, vis_A, vis_N, vis_X, vis_D: "
                            "every post-unit findable arm, and comments under a post that names the target): the "
                            "thread is findable from its start; inv_on_post_version (counts every reply, valid "
                            "only if comment search does not match); the excluded_sub_* arms (description)",
    "contrast_cut_on_both_sides": "comment unit, tier_a_only.comment_only_thread (vis_A_comment_only over "
                                  "inv_A_accidental): M1b and its regulars comparison",
    "contrasts_cut_on_one_side": "every other ratio of a findable over an unfindable arm (all post-unit tables, "
                                 "NE1, NE2 on posts, name_checked, the comment unit's vis_on over inv_on and "
                                 "tier_a_only.post_named_thread). With no real effect such a ratio is above 1, for "
                                 "outsiders and for regulars: description only, never the size of an effect",
    "seen_from": "comments in the filter's trigger stream (comments/trig); a findable comment that stream does "
                 "not hold is not known",
}
CUT_BOTH, CUT_ONE = "both arms", "unfindable arm only: above 1 with no real effect (see cut_rule)"

# [review 8] anchors = the filter's tier-A patterns (runpod/kwstudy/kwfilter.py, private repo, tags NAME.A*),
# minus private nicknames, used to ask whether a REPLY names the target unambiguously. No anchor contains its
# name's bare token (the first version's Hasan entry did); bare-token mentions are recorded in a separate bit.
ANCHOR_RAW = {
    "hasan": r"\bhasan[\s_-]*(?:piker|abi)\b|\bhasanabi\w*|\bhasanthehun\b|\bpiker\b|\bpikerchu\b",
    "destiny": r"\bdgg\b|\bdestiny\.?\s?gg\b|\bbonnell?\b|\bomni\s?liberal\b|\bdestinyhq\w*",
    "ethan": r"\bethan\s+klein\b|\bh3h3\w*|\bh3\s*pod(?:cast)?\b|\bhila\s+klein\b|\bteddy\s*fresh\b",
    "pakman": r"pakman",
    "profdave": r"\bprofessor\s*dave\b|\bdave\s+farina\b|\bprofessordave\w*",
    "asmon": r"\basmon\w*|\bzackrawrr\b",
    "hutch": r"\bhutchpol\b",
    "lonerbox": r"\blone?r\s?box\b",
    "ludwig": r"\bahgren\b",
    "xqc": r"\bxqc\w*|\bfelix\s+lengyel\b",
    "pokimane": r"\bpokimane\b|\bimane\s+anys\b",
    "atrioc": r"\batrioc\w*|\bbrandon\s+ewing\b",
}

# [review 9] the single development headline, fixed before this version's output was read
DEV_HEADLINE = {"table": "post|hasan|s1",
                "statistic": "mh_similar_sub (vis_on over inv_on, threads with an outsider reply, matched across similar "
                             "subs, design 8.2 as of b4d67bb); mh_matched (same sub) is the reported check",
                "note": "declared Nov 30 2026 (night), before any similar-sub or pooled output was read. September 2026 "
                        "same-sub output was read, so September is not clean for the same-sub check; every other "
                        "number is exploratory."}

# NE2 (owner go Dec 2 2026; design 9.5 "NE2"): regular commenters as a built-in control for M1b. Post unit only,
# DESCRIPTION, no verdict. Regular outcome = the thread post drew at least one direct reply within 7 days from an
# account NOT new to the sub (new_to_sub False; unknown left out). Per arm and matching level: the outsider MH ratio,
# the regular MH ratio (same groups, same sub resampling draws) and outsider ratio / regular ratio. Above 1 = the
# spelling costs outsiders more than regulars. Arms: inv_accidental (glued, misspelt, split; no dodge spelling) is
# NE2's own; inv_on (M1b's pooled arm) for comparison; dodge spellings apart, never pooled into NE2's arm.
# Levels: same sub (L2) and M1b's similar subs (L3); the same-poster level of the draft (L1) is dropped (September
# had 21 subs holding both spellings at all). Headline level = same sub if it has NE2_MIN_INV matched invisible
# threads, else similar subs if it has; else counts only.
NE2_MIN_INV = 30
NE2_ARMS = ("inv_accidental", "inv_on", "inv_on:dodge")
NE2_HEADLINE = {"table": "post|hasan|s1", "arm": "inv_accidental",
                "statistic": "outsider MH ratio / regular MH ratio, vis_on over inv_accidental, at the headline level",
                "note": "declared Dec 2 2026 before any regular-commenter number was computed; the outsider half is "
                        "M1b's development contrast and has been read; description only, counts in no scorecard"}

# NE1 (owner go Dec 2 2026; design 9.5 "NE1"): before and after FIRST PUBLICITY of the S1 string,
# Jul 5 2026. DESCRIPTION, no verdict. Post unit, Hasan outside the eight feud subs, vis_on against NE2's accidental
# arm, matched within the same sub (the similar-sub groups need May mention counts, which were never filtered).
# Estimate: (outsider RR after / before) / (regular RR after / before), MH within sub, subs resampled jointly over
# both periods and both outcomes. June posts need the July replies pass (dumps\kwstudy\2026-06_julreplies).
NE1_EVENT = 1783224000                       # 2026-07-05 00:00 US Eastern (EDT)
NE1_BEFORE = (NE1_EVENT - 15 * 86400, NE1_EVENT - 86400)    # Jun 20 - Jul 3 (Jul 4 and Jul 5 dropped)
NE1_AFTER = (NE1_EVENT + 86400, NE1_EVENT + 15 * 86400)     # Jul 6 - Jul 19 (stops before the Jul 20 switch)
NE1_PLOT_WEEKS = range(-4, 3)                # 7-day bins from the event day; week -1 is the reference
NE1_MIN_INV = 30                             # invisible threads in EACH period for any ratio; counts only below
NE1_AVOID = (1783224000, 1784520000, 1785988800, 1789963200)   # Jul 5, Jul 20, Aug 6, Sep 21 (00:00 ET)
NE1_TABLES = ("post|hasan|feud8", "post|placebo_pool|feud8")
NE1_HEADLINE = {"table": "post|hasan|feud8", "arm": "inv_accidental",
                "statistic": "(outsider MH RR after / before) / (regular MH RR after / before), vis_on over "
                             "inv_accidental, matched within sub",
                "note": "declared Dec 2 2026 before any NE1 outcome was computed (a counts-only look was done); "
                        "development months, description only, counts in no scorecard"}

# [v3] design 8.2 (b4d67bb): similar-sub matching groups for M1b
WINDOW0 = 1780358400                # 2026-06-02 00:00 UTC, start of window E1; windows are 14 days (design calendar)
WINDOW_S = 14 * 86400
TOPICS = ("politics_news", "streamers_creators_drama", "games", "entertainment_sports_culture", "other")


# Owner decision Dec 3 2026 (evening): the window that starts 2026-11-17 00:00 UTC looks back 27 days, not 28. Its
# 28th day back, Oct 20 UTC, holds the last four hours of the sealed window (which ends Oct 20 04:00 UTC, midnight
# US Eastern) and is never known. Every other window keeps 28 days.
SHORT_LOOKBACK = {1794873600: 27}   # window start (UTC epoch) -> look-back days


def window_lookback(ws):
    """-> (first look-back UTC day index, day index of the window start, factor that scales the counts to 28 days)."""
    days = SHORT_LOOKBACK.get(ws, 28)
    return ws // 86400 - days, ws // 86400, 28 / days


def window_start(t):
    """Start of the 14-day design window holding t (UTC days; the design's US Eastern edges are not applied)."""
    return WINDOW0 + (int(t) - WINDOW0) // WINDOW_S * WINDOW_S


def mention_bin(mentions, activity):
    """Design 7.1: tier A-C mentions per 1,000 comments in the 28 days before the window: rare < 1, occasional 1-10,
    frequent >= 10. A sub under 1,000 (activity) is binned by count: rare if 2 mentions or fewer; otherwise by rate
    (the design does not say; provisional). Here the denominator is the activity PROXY (account-days)."""
    if activity is None:
        return None
    if activity < 1000 and mentions <= 2:
        return "rare"
    rate = 1000.0 * mentions / activity if activity else float("inf")
    return "rare" if rate < 1 else "occasional" if rate < 10 else "frequent"


def activity_band(n):
    """Design 8.2 bands on the sub's 28-day count before the window: <1k, 1k-9,999, 10k-99,999, >=100k."""
    if n is None:
        return None
    return "<1k" if n < 1000 else "1k-10k" if n < 10000 else "10k-100k" if n < 100000 else "100k+"


def load_topics(path):
    """Topic-group table {"status": ..., "groups": {sub: topic}}; -> (dict, sha256, status) or (None, None, None)."""
    if not path or not os.path.exists(path):
        return None, None, None
    with open(path, "rb") as fh:
        raw = fh.read()
    d = json.loads(raw.decode("utf-8"))
    g = {k.lower(): v for k, v in d["groups"].items()}
    bad = set(g.values()) - set(TOPICS)
    if bad:
        sys.exit(f"topic table: unknown groups {sorted(bad)}")
    return g, sha256_bytes(raw), d.get("status", "unstated")

TOKEN = re.compile(r"[A-Za-z0-9]+")
URL = re.compile(r"\]\([^)]*\)|https?://\S+|www\.\S+", re.I)
UMENTION = re.compile(r"(?<![A-Za-z0-9_])/?u/[A-Za-z0-9_-]+", re.I)   # account mentions: kept out of the forms file
CAMEL = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|[0-9]+")


# ---------------------------------------------------------------- configuration
def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def load_config(private_terms=None):
    """-> (cfg with compiled regexes, anchors, info dict with sha256 of the terms file and of the config)."""
    raw_terms = b""
    if private_terms and os.path.exists(private_terms):
        with open(private_terms, "rb") as fh:
            raw_terms = fh.read()
        P = json.loads(raw_terms.decode("utf-8"))
    else:
        P = {"dodge": {}, "anchor_extra": {}}
        print("WARNING: private terms file missing; dodge arms will be empty", file=sys.stderr)
    raw = {k: dict(v) for k, v in CFG_RAW.items()}
    for n, rx in P.get("dodge", {}).items():
        raw[n]["dodge"] = rx
    anchors = dict(ANCHOR_RAW)
    for n, rx in P.get("anchor_extra", {}).items():
        anchors[n] = anchors[n] + "|" + rx
    # [review 9] fingerprints, so a later month can be held to the same terms (--expect-*-sha256)
    info = {"terms_file_sha256": sha256_bytes(raw_terms) if raw_terms else None,
            "cfg_sha256": sha256_bytes(json.dumps({"cfg": raw, "anchors": anchors, "headline_kinds": sorted(HEADLINE_KINDS)},
                                                  sort_keys=True).encode())}
    cfg = {}
    for n, c in raw.items():
        c = dict(c)
        for k in ("misspell", "dodge", "other", "glued_skip", "glued_re", "phrase"):
            if k in c:
                c[k] = re.compile(c[k])
        cfg[n] = c
    return cfg, {k: re.compile(v, re.I) for k, v in anchors.items()}, info


# ---------------------------------------------------------------- classification
def glued_ok(c, low):
    """A glued handle: alphabetic, contains the token and is not it; starts with it unless glue_any/glued_re."""
    v = c["v"]
    if not low.isalpha() or v not in low or low == v:
        return False
    if c.get("glued_skip") and c["glued_skip"].search(low):
        return False
    if c.get("glued_re"):
        return bool(c["glued_re"].search(low))
    return bool(c.get("glue_any")) or low.startswith(v)


def classify(c, text):
    """-> ('visible'|'ambiguous'|'invisible'|None, set of invisible kinds). c = one name's config.
    [v3, review Argon 1.3] every token is scanned: a visible item also reports the other kinds it carries (used for
    description only; arms use the class). Visible wins over everything (the item is findable); an untested
    (ambiguous) form beats an invisible one ON PURPOSE: if search did match plurals or camelCase, the item would be
    findable, so it cannot sit in the invisible arm."""
    v = c["v"]
    amb = vis = False; kinds = set()
    for m in TOKEN.finditer(text):
        raw = m.group(0); low = raw.lower()
        if low == v:
            vis = True; continue
        if glued_ok(c, low):
            if low in (v + "s", v + "es"):
                amb = True; continue                       # plural: untested in step zero
            parts = [p.lower() for p in CAMEL.findall(raw)]
            if len(parts) > 1 and v in parts:
                amb = True; continue                       # camelCase glue: untested
            kinds.add("glued"); continue
        for k in ("misspell", "dodge", "other"):
            if c.get(k) and c[k].search(low):
                kinds.add(k)
    if c.get("phrase") and c["phrase"].search(text):
        kinds.add("split")
    if vis:
        return "visible", kinds
    if amb:
        return "ambiguous", kinds
    if kinds:
        return "invisible", kinds
    return None, set()


def visible_names(cfg, text):
    """Names whose search token appears as a whole word (step-zero rules)."""
    toks = {m.group(0).lower() for m in TOKEN.finditer(text)}
    return {n for n, c in cfg.items() if c["v"] in toks}


def name_prefixes(tags):
    """[review 2] every name tag counts, lookalike (x_) flags included. (In kwfilter.py an x_ flag is only ever
    added next to the name's bare tag, so no x_-only item exists in the filter output; this is a safeguard.)"""
    return {t.split(".")[0] for t in tags if not t.startswith(("co.", "phr."))}


TIER_B_NAMES = ("hasan", "destiny")


def tier_b(tags):
    """[v3, review Argon 1.2] design 6.2 / kw.py v2: tier B = the two primary targets' bare names in one text
    (hasan.bare and destiny.bare, neither with an exclusion flag)."""
    return all(f"{n}.bare" in tags and not any(t.startswith(n + ".x_") for t in tags) for n in TIER_B_NAMES)


def context_names(tags):
    """Names for which a text is a tier A or B context (a bare name under it becomes tier C)."""
    out = {t.split(".")[0] for t in tags if ".A" in t}
    if tier_b(tags):
        out |= set(TIER_B_NAMES)
    return out


def tier(name, tags):
    """A/B/C = on-topic; X = lookalike-flagged bare form; D = bare form alone.
    [review 2] A is checked before X. That is right for the filter as written: no NAME.A* pattern in kwfilter.py
    matches a bare first name (hasan.A_* need piker/abi/hasanabi/hasanthehun/piker or a nickname), so an A tag
    always means an unambiguous form is present."""
    if any(t.startswith(name + ".A") for t in tags):
        return "A"
    if any(t.startswith(name + ".x_") for t in tags):
        return "X"
    if name in TIER_B_NAMES and tier_b(tags):
        return "B"
    if "co.context" in tags:
        return "C"
    return "D"


def load_bot_list(path):
    """Frozen utility-bot list (design 4). The list itself is private (socialscope-private
    scripts/kwstudy/utility_bots.json); only its sha256 is recorded. JSON {"accounts": [...]} or one name a line."""
    if not path or not os.path.exists(path):
        return None, None
    with open(path, "rb") as fh:
        raw = fh.read()
    txt = raw.decode("utf-8")
    if txt.lstrip().startswith("{"):
        names = {str(a).strip().lower() for a in json.loads(txt).get("accounts", []) if str(a).strip()}
    else:
        names = {ln.strip().lower() for ln in txt.splitlines() if ln.strip() and not ln.startswith("#")}
    return names, sha256_bytes(raw)


def bot_reason(a, botlist):
    """[review 12] design 4: [deleted], AutoModerator and a frozen list of utility bots. Without a list file the
    old suffix rule is used as a labelled fallback (it also drops ordinary names ending in "bot")."""
    al = a.lower()
    if al in ("", "[deleted]"):
        return "deleted"
    if al == "automoderator":
        return "automoderator"
    if botlist is not None:
        return "utility_bot" if al in botlist else None
    if al.endswith("bot"):
        return "bot_suffix_fallback"
    return None


# ---------------------------------------------------------------- statistics
def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None, None]
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(p, 5), round(max(0, c - h), 5), round(min(1, c + h), 5)]


def rng_for(name):
    """[review 12] one generator per table, seeded from a stable key, so tables do not shift each other."""
    return np.random.default_rng([SEED, zlib.crc32(name.encode())])


def boot_means(x, rng, nboot=NBOOT):
    x = np.asarray(x, dtype=float); n = len(x)
    if n == 0:
        return np.full(nboot, np.nan)
    out = np.empty(nboot)
    step = max(1, min(nboot, int(2e7 // n)))
    for b in range(0, nboot, step):
        m = min(step, nboot - b)
        out[b:b + m] = x[rng.integers(0, n, (m, n))].mean(axis=1)
    return out


def ratio_draws(a, b):
    """a / b per draw; a zero denominator gives +inf (0/0 too: no finite ratio)."""
    a = np.asarray(a, dtype=float); b = np.asarray(b, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = a / b
    r[~np.isfinite(r)] = np.inf
    return r


def ci_ratio(draws):
    """[review 7] 95% percentile interval that keeps the non-finite draws (as +inf) instead of dropping them: when
    more than 2.5% of draws are not finite the upper limit is "unbounded"."""
    d = np.asarray(draws, dtype=float)
    if len(d) == 0:
        return {"lo": None, "hi": None, "nonfinite_share": None}
    d = np.where(np.isfinite(d), d, np.inf)
    lo = float(np.quantile(d, 0.025, method="inverted_cdf"))
    hi = float(np.quantile(d, 0.975, method="inverted_cdf"))
    return {"lo": round(lo, 4) if math.isfinite(lo) else "unbounded",
            "hi": round(hi, 4) if math.isfinite(hi) else "unbounded",
            "nonfinite_share": round(float(np.mean(~np.isfinite(d))), 4)}


def mh_rr(strata):
    """Mantel-Haenszel risk ratio. strata: iterable of (a, n1, b, n0) = (vis events, vis units, inv events, inv
    units). -> (estimate or None, num, den)."""
    num = den = 0.0
    for a, n1, b, n0 in strata:
        N = n1 + n0
        if n1 == 0 or n0 == 0:
            continue
        num += a * n0 / N; den += b * n1 / N
    return (num / den if den > 0 else None), num, den


# ---------------------------------------------------------------- the new-to-sub index
class KeywordRowIndex:
    """FALLBACK ONLY, coverage-biased: built from the filtered keyword rows, so an account's activity in a sub is
    seen only where it sits next to a keyword item. Regulars of keyword-sparse subs look new. Do not read
    anything made with it."""
    label = "keyword-row fallback (filtered keyword rows only): COVERAGE-BIASED, DO NOT READ"
    coverage_biased = True

    def __init__(self, lookback_days=LOOKBACK_DAYS):
        self.lookback = lookback_days * 86400
        self._salt = secrets.token_bytes(16)       # per run; hashes never leave memory
        self.times = collections.defaultdict(list)
        self.seen = set()
        self._dirty = False

    def author_hash(self, author):
        return hashlib.blake2b((author or "").encode(), key=self._salt, digest_size=12).digest()

    def observe(self, d, prefix):
        fid = prefix + str(d.get("id"))
        if fid in self.seen:
            return
        self.seen.add(fid)
        a = d.get("author")
        if not a or a == "[deleted]":
            return
        self.times[(self.author_hash(a), (d.get("subreddit") or "").lower())].append(int(d.get("created_utc") or 0))
        self._dirty = True

    def new_to_sub(self, author_hash, sub, t):
        if self._dirty:
            for v in self.times.values():
                v.sort()
            self._dirty = False
        ts = self.times.get((author_hash, sub), ())
        i = bisect.bisect_left(ts, t - self.lookback)
        return not (i < len(ts) and ts[i] < t)


def load_index(spec, month):
    """[review 1] the pluggable first-seen index; None/"keyword-rows" = the labelled fallback."""
    if not spec or spec == "keyword-rows":
        return KeywordRowIndex()
    sp = importlib.util.spec_from_file_location("kw_newtosub_index", os.path.expanduser(spec))
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    ix = mod.open_index(month=month, lookback_days=LOOKBACK_DAYS, sealed=SEALED)
    for need in ("author_hash", "new_to_sub"):
        if not callable(getattr(ix, need, None)):
            sys.exit(f"index {spec}: missing {need}()")
    return ix


def load_activity(spec, sealed):
    """Per-sub activity for similar-sub matching from the index module (open_sub_activity(months, sealed)), or None.
    Returns a callable months -> object; each read month and the one before it are loaded (28-day look-backs)."""
    if not spec or spec == "keyword-rows":
        return None
    sp = importlib.util.spec_from_file_location("kw_newtosub_index_activity", os.path.expanduser(spec))
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    if not callable(getattr(mod, "open_sub_activity", None)):
        return None

    def prev(ym):
        y, m = (int(x) for x in ym.split("-"))
        return f"{y - (m == 1)}-{(m - 2) % 12 + 1:02d}"

    def make(months):
        ms = sorted(set(months) | {prev(m) for m in months})
        return mod.open_sub_activity(ms, sealed=sealed)
    return make


# ---------------------------------------------------------------- month and input
def month_bounds(month):
    y, m = (int(x) for x in month.split("-"))
    t0 = datetime.datetime(y, m, 1, tzinfo=datetime.timezone.utc)
    t1 = datetime.datetime(y + (m == 12), m % 12 + 1, 1, tzinfo=datetime.timezone.utc)
    t0, t1 = int(t0.timestamp()), int(t1.timestamp())
    return t0, t1 - FOLLOW_H * 3600, t1           # items [t0, item_end); replies to month end


def touches_seal(t):
    """An item at t is out if its 7-day follow window OR the 28-day look-back of any of its replies touches the sealed
    window: the replies' look-backs together cover [t - 28 d, t + 7 d)."""
    return t - LOOKBACK_DAYS * 86400 < SEALED[1] and t + FOLLOW_H * 3600 >= SEALED[0]


def day_clear_of_seal(d):
    """UTC day index d has no second in the sealed window."""
    return (d + 1) * 86400 <= SEALED[0] or d * 86400 >= SEALED[1]


def next_month(ym):
    y, m = (int(x) for x in ym.split("-"))
    return f"{y + (m == 12)}-{m % 12 + 1:02d}"


def month_of(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m")


def parse_when(x):
    """--items-from / --items-to: YYYY-MM-DD is 00:00 UTC of that day (as before); [review lamp-11] an exact time
    with its UTC offset is also taken, e.g. 2026-11-17T00:00:00-05:00 (= TEST_FROM, midnight US Eastern)."""
    dt = datetime.datetime.fromisoformat(x)
    if dt.tzinfo is None:
        if len(x) != 10:
            sys.exit("--items-from/--items-to: give YYYY-MM-DD (UTC) or a time with its UTC offset")
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    return int(dt.timestamp())


def script_sha256(path=None):
    """[review lamp-8] sha256 of this file with CRLF read as LF, so a Windows checkout gives the same hash."""
    with open(path or __file__, "rb") as fh:
        return sha256_bytes(fh.read().replace(b"\r\n", b"\n"))


def git_commit(repo=None):
    """[review2, Dec 3-4 2026] the commit the script runs from, for the record in results["run"]; None if unknown."""
    import subprocess
    repo = repo or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    try:
        r = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 and re.fullmatch(r"[0-9a-f]{40,64}", r.stdout.strip()) else None


def month_has_items(month):
    """False when every item time of the month touches the seal (October 2026 until the seal opens)."""
    t0, item_end, _ = month_bounds(month)
    lo, hi = SEALED[0] - FOLLOW_H * 3600, SEALED[1] + LOOKBACK_DAYS * 86400   # touches_seal(t) <=> lo <= t < hi
    return t0 < min(item_end, lo) or max(t0, hi) < item_end


def item_window_days(lo, hi):
    """[review2 S1] UTC day indexes that hold at least one second of [lo, hi) at which an item is clear of the seal
    rule (touches_seal). Used only to record which days of a run's item window have no trigger row."""
    s_lo, s_hi = SEALED[0] - FOLLOW_H * 3600, SEALED[1] + LOOKBACK_DAYS * 86400     # touches_seal(t) <=> s_lo <= t < s_hi
    out = []
    for d in range(lo // 86400, (hi - 1) // 86400 + 1) if hi > lo else ():
        a, b = max(lo, d * 86400), min(hi, (d + 1) * 86400)
        if a < b and not (s_lo <= a and b <= s_hi):
            out.append(d)
    return out


def check_base(base):
    parts = {p.lower() for p in re.split(r"[\\/]+", os.path.abspath(base))}
    if parts & {"sealed", "_stage"}:
        sys.exit(f"refusing to read {base}: sealed or staging folder")


def file_source(base):
    check_base(base)
    import zstandard   # only needed for real files

    def rows(stream):
        for f in sorted(glob.glob(os.path.join(base, stream, "*.jsonl.zst"))):
            with open(f, "rb") as fh:   # read-only
                r = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8")
                for line in r:
                    if line.strip():
                        yield json.loads(line)
    return rows


class SealedRowError(RuntimeError):
    pass


class TestRowError(RuntimeError):
    pass


def test_lock_status(repo=None):
    """(open?, why). Open only when the predictions file is tracked by git and neither it nor scripts/kwstudy has an
    uncommitted change (design 14: "committed clean"), it is not the draft, and it names this script by its hash."""
    import subprocess
    repo = repo or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if not os.path.isfile(os.path.join(repo, PREDICTIONS_FILE)):
        return False, f"{PREDICTIONS_FILE} does not exist"
    try:
        tracked = subprocess.run(["git", "-C", repo, "ls-files", "--error-unmatch", PREDICTIONS_FILE],
                                 capture_output=True, text=True, timeout=60).returncode == 0
        dirty = subprocess.run(["git", "-C", repo, "status", "--porcelain", "--", PREDICTIONS_FILE, "scripts/kwstudy"],
                               capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        return False, f"git check failed: {e}"
    if not tracked:
        return False, f"{PREDICTIONS_FILE} is not committed"
    if dirty.returncode != 0 or dirty.stdout.strip():
        return False, "uncommitted changes in the predictions file or scripts/kwstudy"
    # [review lamp-9] the committed file must be the frozen text, not the draft with its status box
    with open(os.path.join(repo, PREDICTIONS_FILE), encoding="utf-8", errors="replace") as fh:
        if any("DRAFT" in line for _, line in zip(range(15), fh)):
            return False, f"{PREDICTIONS_FILE} still carries a DRAFT box in its first 15 lines"
        # [review3 S-3, Dec 4 2026] and it must be the predictions for THIS code: the file has to contain this
        # script's own sha256 (CRLF read as LF, the hash its pinned table gives). Before this the lock opened for
        # any committed file at that path without the word DRAFT, a placeholder included.
        fh.seek(0)
        own = script_sha256()
        if own not in fh.read():
            return False, (f"{PREDICTIONS_FILE} does not contain this script's sha256 ({own}): it is not the "
                           "predictions file for this code")
    return True, "predictions committed clean"


def guarded(src, stream):
    """Stop at once if a row from the sealed window appears (it would mean the filter's routing failed)."""
    for d in src(stream):
        try:
            t = int(float(d.get("created_utc") or 0))
        except (TypeError, ValueError):
            t = 0
        if SEALED[0] <= t < SEALED[1]:
            raise SealedRowError(f"a row in {stream} falls in the sealed window; stopped without counting. "
                                 "Check the filter's seal routing before running again.")
        if t >= TEST_FROM and not TEST_LOCK_OPEN:
            raise TestRowError(f"a row in {stream} is dated 2026-11-17 or later and the test lock is closed "
                               f"({test_lock_status()[1]}); stopped without counting.")
        yield d


def read_lookback_mentions(src, month, cfg, mentions, trig_days=None):
    """[review lamp-1] A month that can hold no item (every item time touches the seal: October 2026) still feeds
    the 28-day mention look-back of the next month's windows. Reads the two trigger streams through the same guards
    as any month (a row in the sealed window stops the run; the test lock applies) and counts tier A-C mentions per
    sub, name and UTC day by the item rule (a bare form under a tier A/B post or parent of this month counts as C).
    Nothing else is kept: no item, post, reply, word form or account.
    -> (rows read, the month's UTC days whose counts are known = days with no second in the sealed window).
    [review2 S1] trig_days, when given, counts the trigger rows read per UTC day (for results["data_coverage"])."""
    T0, _, MONTH_END = month_bounds(month)
    post_ctx, com_ctx, bare = {}, {}, []

    def tiers(tags, text):
        pre = name_prefixes(tags)
        return {nm: tier(nm, tags) for nm in cfg if nm in pre and classify(cfg[nm], text)[0] is not None}

    n = 0
    for d in guarded(src, "posts/trig"):
        n += 1
        tags = d.get("kw") or []
        text = URL.sub(" ", (d.get("title") or "") + "\n" + (d.get("selftext") or ""))
        post_ctx["t3_" + d["id"]] = context_names(tags)
        sub, day = (d.get("subreddit") or "").lower(), int(d.get("created_utc") or 0) // 86400
        if trig_days is not None:
            trig_days[day] += 1
        for nm, tr in tiers(tags, text).items():
            if tr in ("A", "B", "C"):
                mentions[(sub, nm, day)] += 1
    for d in guarded(src, "comments/trig"):
        n += 1
        tags = d.get("kw") or []
        an = context_names(tags)
        if an:
            com_ctx["t1_" + d["id"]] = an
        sub, day = (d.get("subreddit") or "").lower(), int(d.get("created_utc") or 0) // 86400
        if trig_days is not None:
            trig_days[day] += 1
        for nm, tr in tiers(tags, URL.sub(" ", d.get("body") or "")).items():
            if tr in ("A", "B", "C"):
                mentions[(sub, nm, day)] += 1
            elif tr == "D":
                bare.append((sub, nm, day, d.get("link_id") or "", d.get("parent_id")))
    for sub, nm, day, thread, parent in bare:            # design 6.2: bare form under a tier A/B post or parent
        if nm in post_ctx.get(thread, ()) or nm in post_ctx.get(parent, ()) or nm in com_ctx.get(parent, ()):
            mentions[(sub, nm, day)] += 1
    return n, {d for d in range(T0 // 86400, MONTH_END // 86400) if day_clear_of_seal(d)}


# ---------------------------------------------------------------- the analysis
def age_bin(item, post_t):
    if item["unit"] == "post":
        return "post"
    h = (item["t"] - post_t) / 3600
    return "<1h" if h < 1 else "1-6h" if h < 6 else "6-24h" if h < 24 else "1-3d" if h < 72 else "3d+"


def size_bin(n):
    if n is None:
        return "na"
    return "0" if n == 0 else "1-9" if n < 10 else "10-49" if n < 50 else "50-199" if n < 200 else "200+"


def run(src, month, cfg, anchors, index, botlist=None, nboot=NBOOT, log=print, **kw):
    """One month. src(stream) -> iterable of row dicts for posts/trig, posts/threads, comments/trig,
    comments/parents, comments/replies. Returns (results, forms)."""
    return run_months([(month, src, index)], cfg, anchors, botlist, nboot, log, **kw)


def run_months(parts, cfg, anchors, botlist=None, nboot=NBOOT, log=print, activity=None, topics=None,
               items_range=None, next_replies=None, name_check=None, next_comments=(), late_index=None):
    """activity: object with account_days(sub, lo, hi) -> int | None and label (or a callable months -> such an
    object, called after all months are read); topics: (groups dict, sha256, status) from load_topics; items_range:
    (lo, hi) epoch limits on item times (e.g. the design's pooled E3-W3); next_replies: {month: src} where src(stream)
    yields the NEXT month's direct replies to this month's posts (NE1: the July pass for June). For such a month,
    POSTS up to the month's end are eligible; comment items keep the 7-day month-end rule unless the month is in
    next_comments [review lamp-2]: months whose next_replies source also holds the replies to the month's COMMENT
    items (the NE1 July pass holds replies to posts only). late_index: callable month -> index, for replies dated in
    a month that is not among parts (January replies to December items); without it such items are dropped."""
    next_replies = next_replies or {}
    next_comments = set(next_comments or ())
    name_check = name_check or {}        # "t3_<id>" -> person key the name check assigned (posts only; Dec 3 2026)
    """Several months pooled. parts: iterable of (month, src, index), consumed one month at a time (a caller can
    open each month's index lazily and let it go after). All months' items, threads and replies go into one set of
    tables; matching strata stay within sub with no month term, so threads are pooled across months."""
    names = list(cfg)
    forms = collections.Counter()
    item_drops = collections.Counter()
    months, labels, month_log = [], [], {}
    biased = False
    has_size = []
    baselines = []
    posts = {}                                     # "t3_<id>" -> dict(t, vis, a, nc)
    items = {}
    a_names_all = {}                               # comment key -> A-tag names (parents of later items)
    s1_check = collections.Counter()
    # thread -> name -> the two earliest comments that carry the name's findable token, [(time, key), ...].
    # [review2 B3, Dec 4 2026] This held the earliest time only (first_vis_comment). Two are kept so that the cut can
    # ask for the first findable comment OTHER than the counted item: a findable counted item is itself in this
    # list, and must not cut its own replies.
    vis_comments = collections.defaultdict(dict)
    reply_drops = collections.defaultdict(collections.Counter)
    bit = {nm: 1 << i for i, nm in enumerate(names)}
    reps = {}
    mentions = collections.Counter()               # (sub, name, UTC day index) -> tier A-C items (posts + comments)
    mention_days = set()                           # UTC day indexes whose filter rows were read
    late = collections.defaultdict(list)           # [review lamp-2] item key -> replies dated after the item's month
    late_seen = set()                              # (parent, reply id) of replies to items near a month's end
    settled = set()                                # months whose replies have been flagged by their own index
    # [review2 S1, Dec 3-4 2026] what was actually read, for results["data_coverage"]. Nothing was recorded before:
    # an empty next-month reply folder, or a month with days missing, gave a results file that looked complete.
    trig_days = collections.Counter()              # UTC day index -> trigger rows read (posts + comments, any name)
    trig_item_days = collections.Counter()         # the same, only rows dated when a comment can be a counted item
    item_span = {}                                 # month -> (first, end) time at which a comment can be an item
    next_rows = {}                                 # month -> rows read from its next-month reply source

    def flagged(ix, rows):
        """outsider flag per reply: True / False / None (index has no answer)"""
        base = getattr(ix, "baseline_outsider_share", None)
        return [(ah, ix.new_to_sub(ah, sub, t), t, am, bm, hb, sub,
                 base(sub, datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d"))
                 if base else None)
                for ah, sub, t, am, bm, hb in rows]

    def settle(ix, ym):
        """[review lamp-2] replies dated in month ym to an earlier month's items, flagged by ym's own index (the
        item month's index does not cover them: its answer would be "unknown" for every one)."""
        for key in list(late):
            now = [r for r in late[key] if month_of(r[2]) == ym]
            if now:
                reps.setdefault(key, []).extend(flagged(ix, now))
                late[key] = [r for r in late[key] if month_of(r[2]) != ym]
            if not late[key]:
                del late[key]
        settled.add(ym)

    for month, src, index in parts:
        months.append(month)
        labels.append(f"{month}: {getattr(index, 'label', type(index).__name__)}")
        biased = biased or bool(getattr(index, "coverage_biased", False))
        if not month_has_items(month):
            if src is None:
                month_log[month] = "not read: every item time touches the sealed window (follow window or 28-day look-back)"
                log(f"{month}: every item touches the sealed window; month not read")
                continue
            # [review lamp-1] no item can come from this month, but its trigger rows are the mention look-back of
            # the next month's windows
            n_rows, known = read_lookback_mentions(src, month, cfg, mentions, trig_days)
            mention_days.update(known)
            month_log[month] = (f"look-back only: {n_rows:,} trigger rows read into the mention counts, no items "
                                f"(every item time touches the sealed window); {len(known)} days known")
            log(f"{month}: {month_log[month]}")
            continue
        T0, ITEM_END, MONTH_END = month_bounds(month)
        defer = not getattr(index, "coverage_biased", False)   # the labelled fallback keeps its old one-index path
        observe = getattr(index, "observe", None)
        thread_size_at = getattr(index, "thread_size_at", None)
        has_size.append(bool(thread_size_at))
        baseline = getattr(index, "baseline_outsider_share", None)
        if baseline:
            baselines.append(month)
        n_items_before = len(items)

        def eligible_time(t, unit="comment", T0=T0, ITEM_END=ITEM_END, MONTH_END=MONTH_END,
                          ext=month in next_replies, ext_c=month in next_replies and month in next_comments):
            # items in the month whose 7-day follow window fits in the month (or, when the next month's replies to
            # that kind of item are supplied, in the month) and that are clear of the sealed window.
            # [review lamp-2] comments too, when the month is in next_comments
            if items_range and not (items_range[0] <= t < items_range[1]):
                return False
            end = MONTH_END if (ext if unit == "post" else ext_c) else ITEM_END
            return T0 <= t < end and not touches_seal(t)

        mention_days.update(range(T0 // 86400, MONTH_END // 86400))
        # [review2 S1] the month's item window for comments (the unit M1b counts), before the seal rule
        end_c = MONTH_END if (month in next_replies and month in next_comments) else ITEM_END
        item_span[month] = (max(T0, items_range[0]), min(end_c, items_range[1])) if items_range else (T0, end_c)

        def seen_trigger(t_):                        # [review2 S1] one trigger row dated t_
            trig_days[t_ // 86400] += 1
            if eligible_time(t_):
                trig_item_days[t_ // 86400] += 1

        # ------------------------------------------------ 1. thread posts and items

        def add_item(d, unit, tags, text, key, thread, parent):
            sr = (d.get("subreddit") or "").lower()
            per = {}
            pre = name_prefixes(tags)
            for nm in names:
                if nm not in pre:
                    continue
                cls, kinds = classify(cfg[nm], text)
                if cls is None:
                    item_drops[f"{unit}|{nm}|name_tag_but_no_classifiable_form"] += 1
                    continue
                per[nm] = (cls, tuple(sorted(kinds)), tier(nm, tags))
                if cls == "invisible" and per[nm][2] in ("A", "B", "C"):
                    c = cfg[nm]
                    for m in TOKEN.finditer(UMENTION.sub(" ", text)):
                        low = m.group(0).lower()
                        if glued_ok(c, low):
                            forms[(unit, nm, "glued", per[nm][2], low)] += 1
                        for k in ("misspell", "dodge", "other"):
                            if c.get(k) and c[k].search(low):
                                forms[(unit, nm, k, per[nm][2], low)] += 1
            an = context_names(tags)
            if an and unit == "comment":
                a_names_all[key] = an          # [review Argon 1.2] kept even when the item itself carries no arm
            hv = per.get("hasan", (None,))[0] == "visible"
            s1_check[(unit, "mine_s1" if (hv and sr not in S1_EXCL) else "mine_not", "filter_s1" if d.get("s1") else "filter_not")] += 1
            if not per:
                return
            a = d.get("author") or ""
            t_item = int(d.get("created_utc") or 0)
            items[key] = dict(unit=unit, sub=sr, t=t_item, a=index.author_hash(a), thread=thread, month=month,
                              parent=parent, depth="post" if unit == "post" else ("top" if (parent or "").startswith("t3_") else "deep"),
                              per=per, vis=visible_names(cfg, text), elig=eligible_time(t_item, unit),
                              late=defer and t_item >= ITEM_END,   # some of its follow window is in the next month
                              size=(0 if unit == "post" else thread_size_at(thread, t_item)) if thread_size_at else None)
            if an:
                a_names_all[key] = an

        n = 0
        for d in guarded(src, "posts/trig"):
            n += 1
            if observe: observe(d, "t3_")
            seen_trigger(int(d.get("created_utc") or 0))
            tags = d.get("kw") or []
            text = URL.sub(" ", (d.get("title") or "") + "\n" + (d.get("selftext") or ""))
            key = "t3_" + d["id"]
            posts[key] = dict(t=int(d.get("created_utc") or 0), vis=visible_names(cfg, text),
                              a=context_names(tags), nc=d.get("num_comments"))
            add_item(d, "post", tags, text, key, key, None)
        log(f"{month} posts/trig: {n:,} rows, {len(items):,} items carry a name")
        n = 0
        for d in guarded(src, "posts/threads"):
            n += 1
            if observe: observe(d, "t3_")
            key = "t3_" + d["id"]
            if key not in posts:
                text = URL.sub(" ", (d.get("title") or "") + "\n" + (d.get("selftext") or ""))
                posts[key] = dict(t=int(d.get("created_utc") or 0), vis=visible_names(cfg, text), a=set(),
                                  nc=d.get("num_comments"))
        log(f"{month} posts/threads: {n:,} rows; {len(posts):,} thread posts known")

        n = 0
        for d in guarded(src, "comments/trig"):
            n += 1
            if observe: observe(d, "t1_")
            tags = d.get("kw") or []
            text = URL.sub(" ", d.get("body") or "")
            th = d.get("link_id") or ""
            t = int(d.get("created_utc") or 0)
            seen_trigger(t)
            ckey = "t1_" + d["id"]
            for nm in visible_names(cfg, text):
                two = vis_comments[th].setdefault(nm, [])
                if all(k_ != ckey for _, k_ in two):     # a row read twice is one comment
                    two.append((t, ckey)); two.sort(); del two[2:]
            add_item(d, "comment", tags, text, "t1_" + d["id"], th, d.get("parent_id"))
        log(f"{month} comments/trig: {n:,} rows; {len(items):,} items in all")
        for d in guarded(src, "comments/parents"):
            if observe: observe(d, "t1_")

        # design 6.2 tier C also covers a bare form under a tier A post or parent
        upgraded = 0
        new_keys = list(items)[n_items_before:]
        for key in new_keys:
            it = items[key]
            if it["unit"] != "comment":
                continue
            up = (posts.get(it["thread"]) or {}).get("a", set()) | a_names_all.get(it["parent"], set())
            for nm, (cls, kinds, tr) in list(it["per"].items()):
                if tr == "D" and nm in up:
                    it["per"][nm] = (cls, kinds, "C"); upgraded += 1
        log(f"{month} tier D -> C under a tier A post or parent: {upgraded:,}")
        for key in new_keys:                         # design 7.1 numerator: tier A-C mentions per sub and day
            it = items[key]
            for nm, (cls, kinds, tr) in it["per"].items():
                if tr in ("A", "B", "C"):
                    mentions[(it["sub"], nm, it["t"] // 86400)] += 1
        # only items with a full follow window clear of the seal are ever used; the rest are let go (memory)
        dropped = [k for k in new_keys if not items[k]["elig"]]
        for k in dropped:
            del items[k]
        month_log[month] = {"items_kept": len(new_keys) - len(dropped), "items_outside_window_or_seal": len(dropped)}

        # ------------------------------------------------ 2. replies
        replies = collections.defaultdict(list)      # item key -> [(author hash, sub, t, anchor mask, bare mask, has body)]
        n = 0
        nxt = next_replies.get(month)
        nstat = {"rows": 0, "lo": None, "hi": None, "used": 0}     # [review2 S1] the next-month source, as read

        def from_next(rows):
            for d_ in rows:
                t_ = int(d_.get("created_utc") or 0)
                nstat["rows"] += 1
                nstat["lo"] = t_ if nstat["lo"] is None else min(nstat["lo"], t_)
                nstat["hi"] = t_ if nstat["hi"] is None else max(nstat["hi"], t_)
                yield dict(d_, _next=True)

        streams = [guarded(src, "comments/replies")] + ([from_next(guarded(nxt, "comments/replies"))] if nxt else [])
        for d in (row for s_ in streams for row in s_):
            n += 1
            if observe: observe(d, "t1_")
            it = items.get(d.get("parent_id"))
            if it is None:
                continue
            t = int(d.get("created_utc") or 0)
            if not (0 <= t - it["t"] <= FOLLOW_H * 3600):
                continue
            if d.get("_next"):
                nstat["used"] += 1                   # a direct reply to a kept item, inside its 7 days
            if it["late"]:                           # [review lamp-2] a reply found in two streams counts once
                rid = (d.get("parent_id"), d.get("id"))
                if rid in late_seen:
                    continue
                late_seen.add(rid)
            a = d.get("author") or ""
            why = bot_reason(a, botlist)
            if why is None and d.get("distinguished") == "moderator":
                why = "mod_distinguished"
            body = d.get("body") if d.get("full") else None   # kwfilter: full rows for every reply to a core item
            if why is None and body in ("[removed]", "[deleted]"):
                why = "removed_body"
            ah = index.author_hash(a)
            if why is None and ah == it["a"]:
                why = "self_reply"
            if why:
                reply_drops[d["parent_id"]][why] += 1; continue
            am = bm = 0
            if body is not None:
                vis = visible_names(cfg, URL.sub(" ", body))
                for nm in it["per"]:
                    if anchors[nm].search(body):
                        am |= bit[nm]
                    if nm in vis:
                        bm |= bit[nm]
            replies[d["parent_id"]].append((ah, (d.get("subreddit") or it["sub"]).lower(), t, am, bm, body is not None))
        log(f"{month} comments/replies: {n:,} rows; {sum(len(v) for v in replies.values()):,} eligible replies to items")
        if nxt:
            iso = lambda x: None if x is None else datetime.datetime.fromtimestamp(x, datetime.timezone.utc).isoformat()
            next_rows[month] = {"rows": nstat["rows"], "created_utc_min": iso(nstat["lo"]),
                                "created_utc_max": iso(nstat["hi"]),
                                "rows_replying_to_a_kept_item_within_7_days": nstat["used"],
                                "holds_replies_to": "posts and comments" if month in next_comments else "posts"}
            log(f"{month} next-month replies: {nstat['rows']:,} rows, {nstat['used']:,} to kept items within 7 days")

        # outsider flag per reply. [review lamp-2] a reply dated after this month waits for that month's index;
        # lists are extended, never replaced (an item near the month's end has replies in two months)
        for key, lst in replies.items():
            here = [r for r in lst if not (defer and r[2] >= MONTH_END)]
            if len(here) < len(lst):
                late[key].extend(r for r in lst if defer and r[2] >= MONTH_END)
            if here:
                reps.setdefault(key, []).extend(flagged(index, here))
        del replies
        if defer:
            settle(index, month)

    # [review lamp-2] replies dated in a month that was not read as a part (January, for December items)
    for ym in sorted({month_of(r[2]) for lst in late.values() for r in lst}):
        if late_index is None:
            break
        ix = late_index(ym)
        labels.append(f"{ym} (replies only): {getattr(ix, 'label', type(ix).__name__)}")
        biased = biased or bool(getattr(ix, "coverage_biased", False))
        settle(ix, ym)
        del ix
    if late_index is not None:                       # a month with no late reply at all still counts as covered
        settled.update(next_month(m) for m in months if m in next_replies)
    # an item whose follow window runs into a month that no index flagged is dropped: its outcome would rest on
    # part of its replies
    no_index = collections.Counter()
    for key in [k for k, it in items.items() if it["late"] and next_month(it["month"]) not in settled]:
        no_index[items[key]["month"]] += 1
        reps.pop(key, None)
        del items[key]
    for m, c in no_index.items():
        month_log[m]["items_kept"] -= c
        month_log[m]["items_dropped_follow_month_has_no_index"] = c

    # ------------------------------------------------ 3. arms
    def first_findable(nm, thread, skip=None):
        """[review2 B3, Dec 4 2026] Time of the earliest comment in the thread that carries nm's findable token and
        is not the item `skip`; NEVER when there is none."""
        for t_, k_ in vis_comments.get(thread, {}).get(nm, ()):
            if k_ != skip:
                return t_
        return NEVER

    def exposure(nm, thread, t, skip=None):
        """'post' | 'comment' | 'none' for a reply at time t, for name nm. [review2 B3, Dec 4 2026] skip = the
        counted item: a findable counted comment is not an "earlier comment" for its own replies. (For an unfindable
        item skip changes nothing: the item does not carry the token.)"""
        p = posts.get(thread)
        if p is not None and nm in p["vis"]:
            return "post"
        if first_findable(nm, thread, skip) < t:
            return "comment"
        return "none"

    def cut_arm(arm):
        """[review2 B3, Dec 4 2026] Does this arm follow CUT_RULE? Until this date: the unfindable arms only."""
        return (arm.startswith("inv") and not arm.endswith("_post_version")) or \
               (arm.startswith("vis") and arm.endswith("_comment_only"))

    def visible_other(it, group):
        """[review 6] the item or its thread post is visible for a name outside the group."""
        pv = (posts.get(it["thread"]) or {}).get("vis", set())
        return bool((it["vis"] | pv) - set(group))

    def excluded(sub, mode):
        return sub in (S1_EXCL if mode == "s1" else FEUD)

    def arm_members(group, unit, mode):
        """group: list of names (one target, or the placebo pool).
        -> (arms: arm -> [keys], drops Counter, cut_items: arm -> [thread of each item the cut's item rule left out],
            other_items: arm -> number of items left out because they or their post name another listed name)."""
        arms, drops = collections.defaultdict(list), collections.Counter()
        cut_items = collections.defaultdict(list)    # [review2 B3, Dec 4 2026] counted per arm, description only
        other_items = collections.Counter()          # [review3 B-1, Dec 4 2026] counted per arm, description only
        for key, it in items.items():
            if it["unit"] != unit or not it["elig"]:
                continue
            ps = [(nm, it["per"][nm]) for nm in group if nm in it["per"]]
            if not ps:
                continue
            if any(c == "ambiguous" for _, (c, _, _) in ps):
                drops["ambiguous"] += 1; continue
            post = posts.get(it["thread"])
            if post is None:
                drops["thread_post_not_in_data"] += 1; continue
            vis_on = [nm for nm, (c, _, t) in ps if c == "visible" and t in ("A", "B", "C")]
            vis_any = [nm for nm, (c, _, _) in ps if c == "visible"]
            inv_on = [(nm, k) for nm, (c, k, t) in ps if c == "invisible" and t in ("A", "B", "C")]
            ex = excluded(it["sub"], mode)
            if vis_any:
                pv = any(nm in post["vis"] for nm in vis_any)
                if vis_on:
                    arm = "vis_on"
                elif any(t == "X" for _, (c, _, t) in ps if c == "visible"):
                    arm = "vis_X"
                else:
                    arm = "vis_D"
                if ex:
                    arm = "excluded_sub_" + arm
                if not pv and not ex:
                    # [review2 B3, Dec 4 2026] The item rule of the cut, now for the findable comment-only arms as
                    # well (it was: every such item is kept, whatever the thread held before it). Wrong because the
                    # unfindable arm dropped items in threads that were already findable and this arm did not, and
                    # because replies in this arm are now cut by the same rule as there (thread_records): an item
                    # in an already-findable thread would be counted with every reply removed.
                    mine = [arm + "_comment_only"]
                    if arm == "vis_on" and it["unit"] == "comment" and any(it["per"][nm][2] == "A" for nm in vis_on):
                        mine.append("vis_A_comment_only")    # Dec 3 2026: strict comment, thread post does not name
                    if any(nm in post["vis"] for nm in group):
                        # the post carries another name of the group (the placebo pool only; never a one-name group)
                        drops["visible_comment_only_item_in_post_exposed_thread"] += 1
                        for a in mine:
                            cut_items[a].append(it["thread"])
                        continue
                    # [review3 B-1, Dec 4 2026] The other-name rule, now for the findable comment-only arms as well.
                    # It was: only an unfindable item was left out when it, or its thread's post, carried the
                    # findable token of a listed name outside the group ([review 6], below); a findable item was
                    # kept. Wrong because comments that also name another listed person stayed in one arm of the
                    # contrast and not in the other: in a world with no effect of the spelling, where such comments
                    # draw more outsiders, the outsider ratio came out near 1.3-1.5 and scored as a hit (third
                    # review). Same test, same place in the order (after the post test, before the item rule of
                    # the cut) as in the unfindable arms.
                    if visible_other(it, group):
                        drops["visible_comment_only_item_visible_for_another_name"] += 1
                        for a in mine:
                            other_items[a] += 1
                        continue
                    if any(first_findable(nm, it["thread"], key) < it["t"] for nm in group):
                        drops["visible_item_in_comment_exposed_thread"] += 1
                        for a in mine:
                            cut_items[a].append(it["thread"])
                        continue
                    for a in mine:
                        arms[a].append(key)
                    continue
                arms[arm if pv else arm + "_comment_only"].append(key)
                if arm == "vis_on" and pv and any(it["per"][nm][2] == "A" for nm in vis_on):
                    arms["vis_A"].append(key)
                if arm == "vis_on" and pv and (any(it["per"][nm][2] == "A" for nm in vis_on)
                                               or name_check.get(key) in vis_on):
                    arms["vis_N"].append(key)           # tier A, or tier B/C that the name check says is the person
                continue
            if not inv_on:
                continue
            if ex:
                arms["excluded_sub_inv_on"].append(key); continue
            if any(nm in post["vis"] for nm in group):
                drops["invisible_item_in_post_exposed_thread"] += 1; continue
            kinds = set().union(*(set(k) for _, k in inv_on))
            # [review2 B3, Dec 4 2026] the strict arms this item belongs to are listed first and filled after the
            # item rule, so that what the rule leaves out can be counted per arm. Which item is in which arm did not
            # change. [review3 B-1, Dec 4 2026] The list is now made before the other-name test (it was made after
            # it), only so that what that test leaves out can be counted per arm too; the test itself, its place in
            # the order and inv_on_post_version are as they were.
            mine = []
            if kinds & HEADLINE_KINDS:
                mine.append("inv_on")
                if "dodge" not in kinds:
                    mine.append("inv_accidental")           # NE2: accidental spellings only
                if any(it["per"][nm][2] == "A" for nm, _ in inv_on):
                    mine.append("inv_A")
                    if "dodge" not in kinds:
                        mine.append("inv_A_accidental")     # strict: tier A and an accidental spelling
                if "dodge" not in kinds and (any(it["per"][nm][2] == "A" for nm, _ in inv_on)
                                             or name_check.get(key) in {nm for nm, _ in inv_on}):
                    mine.append("inv_N_accidental")         # tier A, or tier B/C the name check assigns
            else:
                mine.append("inv_other")
            mine += ["inv_on:" + k for k in kinds]
            if visible_other(it, group):
                drops["invisible_item_visible_for_another_name"] += 1
                for a in mine:
                    other_items[a] += 1
                continue
            if kinds & HEADLINE_KINDS:
                arms["inv_on_post_version"].append(key)
            # an earlier comment in the thread already showed the token: exposed by comment search (confirmed by
            # step zero part 4 on Dec 4 2026; this comment said "unconfirmed" until then);
            # out of the strict arms, kept in the post-only version. [review2 B3] This is the item rule of the cut
            # (CUT_RULE 1). Since Dec 4 2026 the findable comment-only arms have the same rule (above).
            if any(first_findable(nm, it["thread"]) < it["t"] for nm in group):
                drops["invisible_item_in_comment_exposed_thread"] += 1
                for a in mine:
                    cut_items[a].append(it["thread"])
                continue
            for a in mine:
                arms[a].append(key)
        return arms, drops, cut_items, other_items

    def thread_records(keys, group, arm):
        """Per thread: outcome and description.
        [v3, comment unit] ONE counted item per thread: the thread's earliest item in this arm. The outcome is
        "at least one outsider reply to that item". The first version counted replies to every trigger item in the
        thread, so a visible comment thread (about 12 trigger comments in September) had about 10 times the
        chances of an invisible one (about 1.1): the arms were not comparable. Counting one item keeps the thread
        as the unit (design 16), gives both arms one exposure each, and the age stratum belongs to the counted item.
        Posts are unchanged (one item per thread). The other trigger items are reported as description only.
        Invisible arms count only replies unexposed by any route; replies exposed by an earlier comment are counted
        apart (comment search: confirmed Dec 4 2026, step zero part 4). inv_on_post_version counts every reply
        (exposure by post only).
        [review2 B3, Dec 4 2026] The findable comment-only arms (cut_arm) now stop counting replies by the same
        rule: once ANOTHER comment in the thread carries the findable name. See CUT_RULE and the comment below."""
        cut = cut_arm(arm)
        # the counted item is skipped only where it can carry the token itself (a findable arm). In an unfindable
        # arm nothing is skipped, exactly as before Dec 4 2026.
        own = arm.startswith("vis")
        gbits = sum(bit[nm] for nm in group)
        first = {}
        for key in keys:
            it = items[key]
            cur = first.get(it["thread"])
            if cur is None:
                first[it["thread"]] = [key, 1]
            else:
                cur[1] += 1
                if (it["t"], key) < (items[cur[0]]["t"], cur[0]):
                    cur[0] = key
        th = {}
        for thread, (key, n_items) in first.items():
            it = items[key]
            post = posts[thread]
            age = age_bin(it, post["t"])
            proxy = "post" if it["unit"] == "post" else size_bin(post.get("nc"))
            r = th[thread] = dict(sub=it["sub"], month=it["month"], t_item=it["t"], first_rep_t=None, depth=it["depth"],
                                  age=age, size=size_bin(it["size"]),
                                  stratum=(it["sub"], it["depth"], age, size_bin(it["size"])),
                                  stratum_size_proxy=(it["sub"], it["depth"], age, proxy), size_proxy=proxy,
                                  items=n_items, rep=0, out=0, reg=0, unknown=0, comment_exposed_out=0,
                                  comment_exposed_reg=0, cut_after=None,
                                  out_body=0, out_anchor=0, out_bare_only=0, accounts=collections.Counter(),
                                  base=[], drops=collections.Counter(reply_drops.get(key, {})))
            skip = key if own else None
            if cut:
                # [review2 B3, Dec 4 2026] description: when the cut falls in this thread, if it falls inside the
                # item's 7 days (seconds after the item; replies dated later than that are left out)
                ct = min(first_findable(nm, thread, skip) for nm in group)
                if ct - it["t"] < FOLLOW_H * 3600:
                    r["cut_after"] = max(0, ct - it["t"])
            for ah, out, t, am, bm, hb, sub, b in reps.get(key, ()):
                # [review2 B3] THE CUT (CUT_RULE 2). A reply stops counting once the thread holds a findable token
                # in an earlier comment (a post-exposed thread never reaches a cut arm).
                # Dec 3-4 2026: only the unfindable arms had it. The findable arm kept every reply, so with no real
                # effect its threads kept more replies and the outsider ratio was above 1 (synthetic world: 1.96).
                # Dec 4 2026 (owner: "apply the same cut to both arms"): the findable comment-only arms are cut by
                # the same event. There the counted item carries the token itself, so it is skipped: the cut falls
                # when a DIFFERENT comment carries the findable name, never because of the counted item. A reply
                # that itself writes the name is still counted; the replies dated after it are not. score_m1b.py
                # still asks for outsiders relative to regulars as a second guard. What the cut removes is counted
                # (description only).
                if cut and any(exposure(nm, thread, t, skip) != "none" for nm in group):
                    if out:
                        r["comment_exposed_out"] += 1
                    elif out is False:
                        r["comment_exposed_reg"] += 1
                    continue
                r["rep"] += 1
                if r["first_rep_t"] is None or t < r["first_rep_t"]:
                    r["first_rep_t"] = t
                if out is None:
                    r["unknown"] += 1; continue
                if b is not None:
                    r["base"].append(b)
                if out:
                    r["out"] += 1; r["accounts"][ah] += 1
                    if hb:
                        r["out_body"] += 1
                        if am & gbits:
                            r["out_anchor"] += 1
                        elif bm & gbits:
                            r["out_bare_only"] += 1
                else:
                    r["reg"] += 1                    # NE2: a reply from an account not new to the sub
        return th

    def summarize(th, tag, nboot):
        n = len(th)
        if n == 0:
            return {"threads": 0}, None
        y = np.array([1.0 if r["out"] > 0 else 0.0 for r in th.values()])
        acc = collections.Counter(); drops = collections.Counter(); base = []
        for r in th.values():
            acc.update(r["accounts"]); drops.update(r["drops"]); base += r["base"]
        tot_out = sum(r["out"] for r in th.values())
        k = int(y.sum())
        subs = collections.Counter(r["sub"] for r in th.values())
        top_thread = max(r["out"] for r in th.values())
        s = {"threads": n, "items": sum(r["items"] for r in th.values()),
             "items_note": "trigger items in these threads; one item per thread is counted (the earliest)",
             "threads_by_month": dict(sorted(collections.Counter(r["month"] for r in th.values()).items())),
             "size_proxy_bins": dict(sorted(collections.Counter(r["size_proxy"] for r in th.values()).items())),
             "threads_with_outsider_reply": wilson(k, n),
             "threads_with_outsider_reply_n": k,
             "zero_arm_upper_bound_3_over_n": round(3 / n, 5) if k == 0 else None,
             "outsider_accounts": len(acc),
             "top_account_share_of_outsider_replies": round(acc.most_common(1)[0][1] / tot_out, 4) if tot_out else None,
             "top10_accounts_share_of_outsider_replies": round(sum(c for _, c in acc.most_common(10)) / tot_out, 4) if tot_out else None,
             "top_thread_share_of_outsider_replies": round(top_thread / tot_out, 4) if tot_out else None,
             "replies": sum(r["rep"] for r in th.values()), "outsider_replies": tot_out,
             "replies_outsider_unknown": sum(r["unknown"] for r in th.values()),
             "outsider_replies_exposed_by_earlier_comment_left_out": sum(r["comment_exposed_out"] for r in th.values()),
             # [review2 B3] the cut, counted: replies from regulars it removes, and the threads whose outcome it
             # could have changed (no counted reply of that kind, at least one removed). Description only.
             # [Dec 4 2026] also whether this arm has the cut at all, in how many threads it falls inside the 7
             # days, and how soon: the two arms of a contrast are cut by one rule, but not at the same moments.
             "reply_cut": "on (cut_rule)" if cut_arm(tag.rsplit("|", 1)[-1]) else "off (cut_rule: arms_without_the_cut)",
             "threads_where_the_cut_falls_within_7_days": sum(1 for r in th.values() if r["cut_after"] is not None),
             "median_hours_from_item_to_the_cut": (round(float(np.median([r["cut_after"] for r in th.values()
                                                                          if r["cut_after"] is not None])) / 3600, 2)
                                                   if any(r["cut_after"] is not None for r in th.values()) else None),
             "regular_replies_exposed_by_earlier_comment_left_out": sum(r["comment_exposed_reg"] for r in th.values()),
             "threads_with_outsider_reply_only_after_the_cut": sum(1 for r in th.values()
                                                                   if r["out"] == 0 and r["comment_exposed_out"] > 0),
             "threads_with_regular_reply_only_after_the_cut": sum(1 for r in th.values()
                                                                  if r["reg"] == 0 and r["comment_exposed_reg"] > 0),
             "outsider_replies_with_body": sum(r["out_body"] for r in th.values()),
             "outsider_replies_naming_target_unambiguous": sum(r["out_anchor"] for r in th.values()),
             "outsider_replies_bare_token_only": sum(r["out_bare_only"] for r in th.values()),
             "reply_drops": dict(drops),
             "baseline_outsider_share_same_subs_days": round(float(np.mean(base)), 4) if base else None,
             "subs": len(subs), "top5_subs": subs.most_common(5),
             "top5_subs_share_of_threads": round(sum(c for _, c in subs.most_common(5)) / n, 4)}
        return s, boot_means(y, rng_for("crude|" + tag), nboot)

    def mh_matched(thv, thu, tag, nboot, key="stratum", min_vis=30, min_inv=200, note=None, outcome="out"):
        """MH risk ratio of threads with an outsider reply within matching groups; interval by resampling whole subs
        (design 8.2: threads in one sub are not independent). key: a record field, or a function record -> group
        (None = the thread cannot be placed and is counted as unmatched). Every thread of both arms in a group that
        holds both arms is used (no sampling down); a one-arm group adds nothing. outcome "reg" (NE2) counts threads
        with a regular reply instead; the groups and, for the same tag, the resampling draws are the same."""
        kf = key if callable(key) else (lambda r: r[key])
        st = collections.defaultdict(lambda: [0, 0, 0, 0])
        rec = []
        unplaced = [0, 0]
        for arm, th in ((0, thv), (1, thu)):
            for r in th.values():
                g = kf(r)
                if g is None:
                    unplaced[arm] += 1; continue
                s = st[g]
                y = r[outcome] > 0
                if arm == 0:
                    s[0] += y; s[1] += 1
                else:
                    s[2] += y; s[3] += 1
                rec.append((arm, g, r["sub"], y))
        both = {k: v for k, v in st.items() if v[1] and v[3]}
        if not both:
            return {"strata": 0, "threads_not_placed": unplaced, "note": note}, None
        est, _, _ = mh_rr(both.values())
        per_sub = collections.defaultdict(lambda: [0.0, 0.0])
        for arm, g, sub, y in rec:
            if g not in both:
                continue
            a, n1, b, n0 = both[g]
            N = n1 + n0
            if arm == 0:
                per_sub[sub][0] += y * n0 / N
            else:
                per_sub[sub][1] += y * n1 / N
        arr = np.array(list(per_sub.values()))
        rng = rng_for("mh|" + tag)
        idx = rng.integers(0, len(arr), (nboot, len(arr)))
        num_d, den_d = arr[idx, 0].sum(axis=1), arr[idx, 1].sum(axis=1)
        draws = ratio_draws(num_d, den_d)
        # [review lamp-11] one-sided p for "the ratio is above 1" (design 15, M1b): the share of sub-resampling
        # draws at or below 1, i.e. with numerator <= denominator. A 0/0 draw (no event in either arm) is no
        # evidence of a ratio above 1 and counts as at or below 1; x/0 with x > 0 counts as above. Kept unrounded
        # for the comparison with 0.05; the rounded copy is for display.
        p_above = float(np.mean(num_d <= den_d))
        S = np.array(list(both.values()))
        nv, nu = int(S[:, 1].sum()), int(S[:, 3].sum())
        out = {"strata": len(both), "subs": len(per_sub), "vis_threads": nv, "inv_threads": nu,
               "vis_threads_with_outsider": int(S[:, 0].sum()), "inv_threads_with_outsider": int(S[:, 2].sum()),
               "vis_threads_outside_matched_strata": len(thv) - nv,
               "inv_threads_outside_matched_strata": len(thu) - nu,
               "threads_not_placed": unplaced,
               "rr_mh": None if est is None else round(float(est), 4), "ci_subcluster": ci_ratio(draws),
               "p_one_sided_above_1": p_above, "p_one_sided_above_1_shown": round(p_above, 5),
               "minimum": {"vis": min_vis, "inv": min_inv},
               "meets_design_minimum": bool(nv >= min_vis and nu >= min_inv),
               "thread_size_matching": (SIZE_PROXY_NOTE if key == "stratum_size_proxy" else
                                        "on (index thread_size_at)" if has_size and all(has_size) else
                                        "not available (no thread_size_at in the index)")}
        if note:
            out["note"] = note
        if est is None:
            out["note_ratio"] = "no invisible-arm thread with an outsider reply in matched strata: no finite ratio"
        return out, draws

    def ratio_row(sv, su, bv, bu):
        if bv is None or bu is None:
            return {"est": None, "ci": None, "note": "an arm is empty"}
        pv, pu = sv["threads_with_outsider_reply"][0], su["threads_with_outsider_reply"][0]
        est = round(pv / pu, 4) if pu else None
        r = {"est": est, "ci": ci_ratio(ratio_draws(bv, bu))}
        if est is None:
            r["note"] = f"invisible arm has 0 threads with an outsider reply in {su['threads']}: its rate is under " \
                        f"{su['zero_arm_upper_bound_3_over_n']} (3/n); no finite ratio"
        return r

    # ------------------------------------------------ similar-sub groups (design 8.2, b4d67bb)
    read = [m for m in months if isinstance(month_log.get(m), dict)]
    act = (activity(read) if read else None) if callable(activity) and not hasattr(activity, "account_days") else activity
    tgroups, tsha, tstatus = topics if topics else (None, None, None)
    sim_ready = act is not None and tgroups is not None
    sim_why = None if sim_ready else ("not available: " + ", ".join(
        w for w, ok in (("no activity source", act is not None), ("no topic table", tgroups is not None)) if not ok))
    sg_cache, sg_why = {}, collections.Counter()
    topic_missing = set()

    def sub_group(sub, group, t):
        """(mention bin, activity band, topic) of the sub for this name group, from the 28 days before the window
        of t; None if any part is unknown (look-back outside the read months or the activity source, or sealed)."""
        ws = window_start(t)
        k = (sub, tuple(group), ws)
        if k in sg_cache:
            return sg_cache[k]
        lo_d, hi_d, scale = window_lookback(ws)      # 28 days; 27 for the window that starts Nov 17 2026
        g = None
        if not all(day_clear_of_seal(d) for d in range(lo_d, hi_d)):
            sg_why["look-back touches the sealed window"] += 1    # [review lamp-1] stays unknown, whatever was read
        elif not all(d in mention_days for d in range(lo_d, hi_d)):
            sg_why["mention look-back outside the read months"] += 1
        else:
            n_act = act.account_days(sub, lo_d * 86400, hi_d * 86400)
            if n_act is None:
                sg_why["activity look-back not covered"] += 1
            else:
                m = sum(mentions.get((sub, nm, d), 0) for nm in group for d in range(lo_d, hi_d))
                topic = tgroups.get(sub)
                if topic is None:
                    topic_missing.add(sub); topic = "other"
                # both counts are scaled to 28 days before they meet the 28-day thresholds (scale is 1 but for
                # the 27-day window)
                g = (mention_bin(m * scale, n_act * scale), activity_band(n_act * scale), topic)
        sg_cache[k] = g
        return g

    def sim_key_for(group):
        def f(r):
            g = sub_group(r["sub"], group, r["first_rep_t"] if r["first_rep_t"] is not None else r["t_item"])
            return None if g is None else (g, r["depth"], r["age"], r["size"])
        return f

    SIM_NOTE = ("PRIMARY for M1b (design 8.2, b4d67bb): matched across similar subs = mention-rate bin x activity "
                "band x topic group, x item type x thread age x thread size. Activity = " +
                (getattr(act, "label", "?") if act is not None else "none") + "; topic groups: " + str(tstatus) +
                "; window = the 14-day design window of the thread's first counted reply (UTC days)")

    def sim_and_check(thv, thu, tag, group):
        """-> (similar-sub row, draws, same-sub row, draws), with the design's same-sub check rule."""
        same, sd = mh_matched(thv, thu, tag, nboot, min_vis=30, min_inv=30,
                              note="same-sub check (design 8.2): needs 30 matched invisible threads")
        if same.get("inv_threads", 0) < 30:
            same["check_status"] = "not available (under 30 matched invisible threads)"
        else:
            same["check_status"] = "available"
        if not sim_ready:
            return {"strata": 0, "note": "similar-sub matching " + sim_why}, None, same, sd
        sim, dd = mh_matched(thv, thu, tag + "|sim", nboot, key=sim_key_for(group), min_vis=300, min_inv=150,
                             note=SIM_NOTE)
        lc = None
        if same["check_status"] == "available" and sim.get("rr_mh") is not None:
            ci = same["ci_subcluster"]
            lo = ci["lo"] if ci["lo"] != "unbounded" else float("inf")
            hi = ci["hi"] if ci["hi"] != "unbounded" else float("inf")
            lc = not (lo <= sim["rr_mh"] <= hi)
        sim["low_confidence_same_sub_interval_excludes_estimate"] = lc
        # description: the ratio by topic group and by mention-rate bin
        kf = sim_key_for(group)
        for part, pos in (("by_topic_group", 2), ("by_mention_bin", 0)):
            vals = sorted({kf(r)[0][pos] for th in (thv, thu) for r in th.values() if kf(r) is not None})
            sim[part] = {}
            for v in vals:
                kv = (lambda r, v=v, pos=pos: (lambda g: g if g is not None and g[0][pos] == v else None)(kf(r)))
                sub_row, _ = mh_matched(thv, thu, f"{tag}|sim|{part}|{v}", min(nboot, 500), key=kv, min_vis=300,
                                        min_inv=150)
                sim[part][v] = {k: sub_row.get(k) for k in ("rr_mh", "ci_subcluster", "strata", "vis_threads",
                                                            "inv_threads", "vis_threads_with_outsider",
                                                            "inv_threads_with_outsider")}
        return sim, dd, same, sd

    def ne2_block(ths, tag, group, vis="vis_on", inv_arms=NE2_ARMS, declared=True):
        """NE2 (design 9.5): outsiders against regulars, per arm and matching level; description only. With vis and
        inv_arms given, the same table for other arms (the tier-A-only version of Dec 3 2026)."""
        res = {"declared": NE2_HEADLINE if (declared and tag == NE2_HEADLINE["table"]) else None, "arms": {},
               # [review2 B3, Dec 4 2026] which side of this contrast the cut is on (the unfindable arms always are)
               "cut": CUT_BOTH if cut_arm(vis) else CUT_ONE}
        for arm in inv_arms:
            if arm not in ths or vis not in ths:
                res["arms"][arm] = {"note": "an arm is empty"}; continue
            levels = {}
            for lvl, key, sfx in (("same_sub", "stratum", ""),
                                  ("similar_sub", sim_key_for(group) if sim_ready else None, "|sim")):
                if key is None:
                    levels[lvl] = {"matched_inv_threads": 0, "note": "similar-sub matching " + str(sim_why)}; continue
                t = f"{tag}|ne2|{vis}|{arm}{sfx}"  # one tag for both outcomes: same sub draws, so the ratio pairs
                o, do = mh_matched(ths[vis], ths[arm], t, nboot, key=key, min_vis=NE2_MIN_INV,
                                   min_inv=NE2_MIN_INV, outcome="out")
                g, dg = mh_matched(ths[vis], ths[arm], t, nboot, key=key, min_vis=NE2_MIN_INV,
                                   min_inv=NE2_MIN_INV, outcome="reg")
                n_inv = o.get("inv_threads", 0)
                lv = {"matched_inv_threads": n_inv, "matched_vis_threads": o.get("vis_threads", 0),
                      "strata": o.get("strata", 0), "subs": o.get("subs")}
                if n_inv < NE2_MIN_INV:
                    lv["note"] = f"counts only: under {NE2_MIN_INV} matched invisible threads"
                else:
                    for nm_, row_ in (("outsiders", o), ("regulars", g)):
                        lv[nm_] = {"rr_mh": row_.get("rr_mh"), "ci_subcluster": row_.get("ci_subcluster"),
                                   "p_one_sided_above_1": row_.get("p_one_sided_above_1"),
                                   "vis_threads_with": row_.get("vis_threads_with_outsider"),
                                   "inv_threads_with": row_.get("inv_threads_with_outsider")}
                    ro, rg = o.get("rr_mh"), g.get("rr_mh")
                    oor = lv["outsider_rr_over_regular_rr"] = {
                        "est": round(ro / rg, 4) if (ro is not None and rg) else None,
                        "ci": ci_ratio(ratio_draws(do, dg)) if (do is not None and dg is not None) else None}
                    if do is not None and dg is not None:
                        # [review2 B3, Dec 3-4 2026] one-sided p for "the outsider ratio is above the regular
                        # ratio": the share of resamples (the same sub draws for both ratios) in which outsider
                        # ratio / regular ratio is at or below 1. A resample in which that ratio of ratios is not
                        # a finite number (either ratio is x/0 or 0/0, or the regular ratio is 0) is no evidence
                        # and counts as at or below 1. This is stricter than the outsider p above, which counts
                        # x/0 with x > 0 as above 1. Kept unrounded for the comparison with 0.05.
                        rd = ratio_draws(do, dg)
                        p_rel = float(np.mean(~(np.isfinite(rd) & (rd > 1))))
                        oor["p_one_sided_above_1"] = p_rel
                        oor["p_one_sided_above_1_shown"] = round(p_rel, 5)
                levels[lvl] = lv
            head = next((l for l in ("same_sub", "similar_sub") if levels[l]["matched_inv_threads"] >= NE2_MIN_INV),
                        None)
            res["arms"][arm] = {"levels": levels, "headline_level": head or "none: counts only"}
        return res

    def ne1_parts(thv, thu, lo, hi):
        """Per sub: MH numerator and denominator (outsider, regular) for threads with t_item in [lo, hi), strata
        within the sub (posts: stratum = sub)."""
        st = collections.defaultdict(lambda: np.zeros((2, 2, 2)))     # stratum -> [arm][outcome][has, n]
        for arm, th in ((0, thv), (1, thu)):
            for r in th.values():
                if lo <= r["t_item"] < hi:
                    s = st[r["stratum"]]
                    for o, f in enumerate(("out", "reg")):
                        s[arm, o, 0] += r[f] > 0; s[arm, o, 1] += 1
        per_sub = collections.defaultdict(lambda: np.zeros((2, 2)))   # sub -> [outcome][num, den]
        n_inv = 0
        for k, s in st.items():
            n1, n0 = s[0, 0, 1], s[1, 0, 1]
            if not (n1 and n0):
                continue
            n_inv += n0
            for o in range(2):
                per_sub[k[0]][o, 0] += s[0, o, 0] * n0 / (n1 + n0)
                per_sub[k[0]][o, 1] += s[1, o, 0] * n1 / (n1 + n0)
        return per_sub, int(n_inv)

    def ne1_did(thv, thu, event):
        """-> (dict of point estimates, draws dict or None) for an event day; periods as NE1_BEFORE/AFTER shifted."""
        b0, b1 = event - 15 * 86400, event - 86400
        a0, a1 = event + 86400, event + 15 * 86400
        pb, nb = ne1_parts(thv, thu, b0, b1)
        pa, na = ne1_parts(thv, thu, a0, a1)
        subs = sorted(set(pb) | set(pa))
        arr = np.zeros((len(subs), 2, 2, 2))                           # sub, period(before, after), outcome, num/den
        for i, s in enumerate(subs):
            if s in pb: arr[i, 0] = pb[s]
            if s in pa: arr[i, 1] = pa[s]
        tot = arr.sum(axis=0)
        with np.errstate(divide="ignore", invalid="ignore"):
            rr = tot[:, :, 0] / tot[:, :, 1]                           # period x outcome
        f = lambda x: round(float(x), 4) if np.isfinite(x) else None
        pt = {"inv_threads_matched": {"before": nb, "after": na},
              "outsider_rr": {"before": f(rr[0, 0]), "after": f(rr[1, 0])},
              "regular_rr": {"before": f(rr[0, 1]), "after": f(rr[1, 1])}}
        with np.errstate(divide="ignore", invalid="ignore"):
            d_out, d_reg = rr[1, 0] / rr[0, 0], rr[1, 1] / rr[0, 1]
            pt["outsider_after_over_before"], pt["regular_after_over_before"] = f(d_out), f(d_reg)
            pt["outsider_over_regular"] = f(d_out / d_reg)
        return pt, arr, subs

    def ne1_block(thv, thu, tag):
        res = {"declared": NE1_HEADLINE if tag == NE1_HEADLINE["table"] else None,
               "event": "first publicity of the S1 string, Jul 5 2026 00:00 ET (owner decision Dec 2 2026)",
               "matching": "same sub only (similar-sub groups need May mention counts, never filtered)"}
        pt, arr, subs = ne1_did(thv, thu, NE1_EVENT)
        res.update(pt)
        nb, na = pt["inv_threads_matched"]["before"], pt["inv_threads_matched"]["after"]
        if min(nb, na) < NE1_MIN_INV:
            for k in ("outsider_rr", "regular_rr", "outsider_after_over_before", "regular_after_over_before",
                      "outsider_over_regular"):
                res.pop(k, None)
            res["note"] = f"counts only: under {NE1_MIN_INV} matched invisible threads in a period"
        else:
            rng = rng_for("ne1|" + tag)
            idx = rng.integers(0, len(subs), (nboot, len(subs)))
            S = arr[idx].sum(axis=1)                                   # draw, period, outcome, num/den
            rr = ratio_draws(S[..., 0], S[..., 1])
            d_out, d_reg = ratio_draws(rr[:, 1, 0], rr[:, 0, 0]), ratio_draws(rr[:, 1, 1], rr[:, 0, 1])
            res["ci_subcluster"] = {"outsider_after_over_before": ci_ratio(d_out),
                                    "regular_after_over_before": ci_ratio(d_reg),
                                    "outsider_over_regular": ci_ratio(ratio_draws(d_out, d_reg)),
                                    "subs": len(subs), "nboot": nboot}
        # weekly description (crude, unmatched): threads and share with an outsider / a regular, per arm
        wk = {}
        for k in NE1_PLOT_WEEKS:
            lo, hi = NE1_EVENT + k * 7 * 86400, NE1_EVENT + (k + 1) * 7 * 86400
            row = {}
            for nm, th in (("vis", thv), ("inv", thu)):
                rs = [r for r in th.values() if lo <= r["t_item"] < hi
                      and not (NE1_EVENT - 86400 <= r["t_item"] < NE1_EVENT + 86400)]
                row[nm] = {"threads": len(rs), "with_outsider": sum(r["out"] > 0 for r in rs),
                           "with_regular": sum(r["reg"] > 0 for r in rs)}
            tot = row["vis"]["threads"] + row["inv"]["threads"]
            row["invisible_share_of_threads"] = round(row["inv"]["threads"] / tot, 4) if tot else None
            wk[str(k)] = row
        res["weekly"] = wk
        # placebo dates: every day whose 14 + 14 windows lie inside a stretch of item days with outcomes for posts
        # (no month-end gap: an item day counts when eligible posts exist on it), not within 7 days of NE1_AVOID
        days = sorted({(r["t_item"] - NE1_EVENT) // 86400 for th in (thv, thu) for r in th.values()})
        dayset = set(days)
        plac = []
        for dd in range(min(days, default=0), max(days, default=0) + 1):
            e = NE1_EVENT + dd * 86400
            if any(abs(e - x) <= 7 * 86400 for x in NE1_AVOID):
                continue
            if not all((dd + j) in dayset for j in range(-15, 15) if j not in (-1, 0)):
                continue
            p, _, _ = ne1_did(thv, thu, e)
            plac.append({"day": datetime.datetime.fromtimestamp(e, datetime.timezone.utc).strftime("%Y-%m-%d"),
                         "outsider_over_regular": p["outsider_over_regular"],
                         "inv_threads_matched": p["inv_threads_matched"]})
        real = res.get("outsider_over_regular")
        vals = [p["outsider_over_regular"] for p in plac if p["outsider_over_regular"] is not None]
        res["placebo_dates"] = {"n": len(plac), "dates": plac,
                                "real_rank_from_top": (1 + sum(v > real for v in vals)) if real is not None else None,
                                "note": "description: placebo windows overlap each other heavily"}
        return res

    results_tables, mh_store, crude_store = {}, {}, {}
    sim_store = {}
    arm_drops = {}
    for unit in ("post", "comment"):
        groups = [(nm, [nm], ("s1", "feud8") if nm == "hasan" else ("feud8",)) for nm in names]
        groups.append(("placebo_pool", PLACEBOS, ("feud8",)))
        for label, group, modes in groups:
            for mode in modes:
                tag = "|".join((unit, label, mode))
                arms, drops, cut_items, other_items = arm_members(group, unit, mode)
                arm_drops[tag] = dict(drops)
                row = {"arms": {}, "item_drops": dict(drops)}
                ths, boots = {}, {}
                for arm in sorted(arms):
                    ths[arm] = thread_records(arms[arm], group, arm)
                    row["arms"][arm], boots[arm] = summarize(ths[arm], tag + "|" + arm, nboot)
                    if arm.endswith("_comment_only"):
                        # [review3 B-3, Dec 4 2026] it was "comment search unconfirmed (step zero part 4)"; part 4
                        # was done by hand on Dec 4 2026 and comment search matched as post search does
                        row["arms"][arm]["label"] = "rests on comment search (step zero part 4, confirmed Dec 4 2026)"
                    if arm.endswith("_post_version"):
                        row["arms"][arm]["label"] = ("exposure by post only; counts comment-exposed items and replies "
                                                     "as unexposed (valid only if comment search does not match)")
                for arm in ("vis_on", "inv_on"):
                    row["arms"].setdefault(arm, {"threads": 0})   # [review 11] an empty arm is reported, not a crash
                # [review2 B3, Dec 4 2026] what the cut's item rule left out, per arm (description only): items in a
                # thread that was already findable before them, and the threads left with no counted item
                row["items_left_out_thread_already_findable"] = {
                    arm: {"items": len(v), "threads_with_no_counted_item": len(set(v) - set(ths.get(arm, ())))}
                    for arm, v in sorted(cut_items.items())}
                # [review3 B-1, Dec 4 2026] what the other-name rule left out, per arm (description only): items
                # that carry, or whose thread post carries, the findable token of a listed name outside the group.
                # An arm it left nothing out of is not listed.
                row["items_left_out_names_another_listed_name"] = dict(sorted(other_items.items()))
                row["crude_ratio_vis_on_over_inv_on"] = ratio_row(row["arms"]["vis_on"], row["arms"]["inv_on"],
                                                                  boots.get("vis_on"), boots.get("inv_on"))
                if "inv_other" in ths:
                    row["crude_ratio_vis_on_over_inv_other"] = ratio_row(row["arms"]["vis_on"], row["arms"]["inv_other"],
                                                                         boots.get("vis_on"), boots.get("inv_other"))
                if "vis_on" in ths and "inv_on" in ths:
                    row["mh_similar_sub"], sim_store[tag], row["mh_matched"], mh_store[tag] = sim_and_check(
                        ths["vis_on"], ths["inv_on"], tag, group)
                    if unit == "comment":
                        row["mh_matched_size_proxy"], _ = mh_matched(ths["vis_on"], ths["inv_on"], tag + "|sizeproxy",
                                                                     nboot, key="stratum_size_proxy")
                else:
                    row["mh_matched"] = {"strata": 0, "note": "an arm is empty"}
                    row["mh_similar_sub"] = {"strata": 0, "note": "an arm is empty"}
                if unit == "post":
                    row["ne2_regulars"] = ne2_block(ths, tag, group)
                    # Dec 3 2026: the tier B/C posts turned out to be mostly about other people ("hassan" plus any
                    # streamer-context word). The same contrasts on tier A only: an unambiguous form in the post.
                    row["tier_a_only"] = ne2_block(ths, tag, group, vis="vis_A", inv_arms=("inv_A", "inv_A_accidental"),
                                                   declared=False)
                    row["tier_a_only"]["note"] = ("visible arm = vis_A; inv_A = every unsearchable spelling at tier A "
                                                  "(the Lamp contrast, strict); inv_A_accidental = without dodge "
                                                  "spellings (the Misprint contrast, strict)")
                if unit == "comment":
                    # Dec 3 2026 (owner: "comments are the interesting thing"): the strict contrast on comments.
                    # vis_A = tier A comment in a thread whose post names the person (findable by post search);
                    # vis_A_comment_only = tier A comment, post does not name them (findable by comment search or a
                    # stream filter only). Invisible arm: tier A, accidental spellings, unexposed by any route.
                    row["tier_a_only"] = {
                        "post_named_thread": ne2_block(ths, tag, group, vis="vis_A", inv_arms=("inv_A_accidental",),
                                                       declared=False),
                        "comment_only_thread": ne2_block(ths, tag, group, vis="vis_A_comment_only",
                                                         inv_arms=("inv_A_accidental",), declared=False),
                        "note": "one counted item per thread (the earliest); strata sub x depth x age x size"}
                if unit == "post" and name_check:
                    row["name_checked"] = ne2_block(ths, tag, group, vis="vis_N", inv_arms=("inv_N_accidental",),
                                                    declared=False)
                    row["name_checked"]["note"] = ("tier A posts plus tier B/C posts that the fixed-prompt name check "
                                                   "says are about the person; no dodge spellings; visible arm = vis_N")
                if tag in NE1_TABLES and "vis_on" in ths and "inv_accidental" in ths:
                    row["ne1"] = ne1_block(ths["vis_on"], ths["inv_accidental"], tag)
                crude_store[tag] = (boots.get("vis_on"), boots.get("inv_on"))
                results_tables[tag] = row
        # each target against the pooled placebo names
        ptag = f"{unit}|placebo_pool|feud8"
        pmh = results_tables[ptag]["mh_matched"].get("rr_mh")
        for nm in TARGETS:
            for mode in (("s1", "feud8") if nm == "hasan" else ("feud8",)):
                tag = f"{unit}|{nm}|{mode}"
                t = results_tables[tag]
                te = t["mh_matched"].get("rr_mh")
                if mh_store.get(tag) is not None and mh_store.get(ptag) is not None:
                    t["mh_matched_vs_placebo_pool"] = {
                        "est": round(te / pmh, 4) if (te is not None and pmh) else None,
                        "ci": ci_ratio(ratio_draws(mh_store[tag], mh_store[ptag]))}
                se = t.get("mh_similar_sub", {}).get("rr_mh")
                pse = results_tables[ptag].get("mh_similar_sub", {}).get("rr_mh")
                if sim_store.get(tag) is not None and sim_store.get(ptag) is not None:
                    t["mh_similar_sub_vs_placebo_pool"] = {
                        "est": round(se / pse, 4) if (se is not None and pse) else None,
                        "ci": ci_ratio(ratio_draws(sim_store[tag], sim_store[ptag]))}
        log(f"tables done: {unit}")

    # ------------------------------------------------ 4. where replies to visible mentions land (description)
    def avoidance(group, unit):
        mention_in = mention_out = 0
        rep = collections.Counter()
        for key, it in items.items():
            if it["unit"] != unit or not it["elig"]:
                continue
            if not any(nm in it["per"] and it["per"][nm][0] == "visible" for nm in group):
                continue
            ex = it["sub"] in S1_EXCL
            mention_in += ex; mention_out += not ex
            for ah, out, t, *_ in reps.get(key, ()):
                if out is not None:
                    rep[("out" if out else "reg", "in" if ex else "outside")] += 1
        r = {"visible_items_in_s1_subs": wilson(mention_in, mention_in + mention_out)}
        for g in ("out", "reg"):
            r[f"{'outsider' if g == 'out' else 'regular'}_replies_in_s1_subs"] = \
                wilson(rep[(g, "in")], rep[(g, "in")] + rep[(g, "outside")])
        # the first version's account-level permutation is gone [review 1]: it conditioned on the suppressed
        # quantity and its null ignored each account's own sub mix
        return r

    av = {}
    for unit in ("post", "comment"):
        for label, lst in (("hasan", ["hasan"]), ("destiny", ["destiny"]), ("placebo_pool", PLACEBOS)):
            av[f"{unit}|{label}"] = avoidance(lst, unit)

    desc = collections.Counter()
    for it in items.values():
        for nm, (cls, kinds, tr) in it["per"].items():
            desc[f"{it['unit']}|{nm}|{cls}|{tr}"] += 1
            for k in kinds:
                desc[f"{it['unit']}|{nm}|{cls}|kind:{k}"] += 1
    by_day = collections.defaultdict(lambda: [0, 0, 0])
    for key, lst in reps.items():
        for ah, out, t, *_ in lst:
            day = datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d")
            by_day[day][2] += out is None
            if out is not None:
                by_day[day][0] += int(out); by_day[day][1] += 1
    windows = []
    for m in months:
        a, b, _ = month_bounds(m)
        windows.append([m, datetime.datetime.fromtimestamp(a, datetime.timezone.utc).isoformat(),
                        datetime.datetime.fromtimestamp(b, datetime.timezone.utc).isoformat()])
    # [review2 S1, Dec 3-4 2026] days with no trigger row. Item-window days: UTC days holding a time at which a
    # comment can be a counted item in this run; a day counts as empty when no trigger row (post or comment, any
    # name) is dated in that part of it. Look-back days: the days the similar-sub look-backs of this run's design
    # windows use (window of the item or of a reply up to 7 days later); empty = no trigger row that whole day.
    day_str = lambda d: datetime.datetime.fromtimestamp(d * 86400, datetime.timezone.utc).strftime("%Y-%m-%d")
    lb_days = set()
    spans = [sp for sp in item_span.values() if sp[1] > sp[0]]
    if spans:
        ws = window_start(min(sp[0] for sp in spans))
        while ws <= max(sp[1] for sp in spans) - 1 + FOLLOW_H * 3600:
            lo_d, hi_d, _ = window_lookback(ws)
            lb_days.update(range(lo_d, hi_d))
            ws += WINDOW_S
    coverage_months, lb_inside = {}, set()
    for m in months:
        a, _, b = month_bounds(m)
        it_days = item_window_days(*item_span[m]) if m in item_span else []
        lb = [d for d in range(a // 86400, b // 86400) if d in lb_days]
        lb_inside.update(lb)
        coverage_months[m] = {"item_window_days": len(it_days),
                              "item_window_days_with_no_trigger_row": [day_str(d) for d in it_days
                                                                       if not trig_item_days[d]],
                              "lookback_days": len(lb),
                              "lookback_days_with_no_trigger_row": [day_str(d) for d in lb if not trig_days[d]]}
    data_coverage = {"months": coverage_months, "next_replies": next_rows,
                     "lookback_days_outside_the_months_read": len(lb_days - lb_inside),
                     "note": "item-window days: UTC days holding a time at which a comment can be a counted item; "
                             "look-back days: the days the similar-sub look-backs of this run's design windows "
                             "use; trigger rows: posts/trig and comments/trig, any name"}
    results = {
        # [review2 S9, Dec 3-4 2026] was "DEVELOPMENT DATA - not a test of any registered prediction", which would
        # have been false on the registered run's own output
        "label": "M1 run; whether it is the registered M1b run is decided by score_m1b.py, not by this file",
        "month": months[0] if len(months) == 1 else "pooled " + ",".join(months),
        "months": months,
        "months_read": month_log,
        "data_coverage": data_coverage,              # [review2 S1]
        "unit_rule": "one counted item per thread (the earliest in the arm); see thread_records",
        "cut_rule": CUT_RULE,                        # [review2 B3, Dec 4 2026]
        "outsider_flag": {"source": "; ".join(labels), "coverage_biased": biased,
                          "status": "COVERAGE-BIASED, DO NOT READ any outsider number, ratio or avoidance figure"
                                    if biased else "first-seen index"},
        "dev_headline": dict(DEV_HEADLINE, value=results_tables.get(DEV_HEADLINE["table"], {}).get("mh_similar_sub"),
                             same_sub_check=results_tables.get(DEV_HEADLINE["table"], {}).get("mh_matched")),
        "ne2_headline": dict(NE2_HEADLINE, value=(results_tables.get(NE2_HEADLINE["table"], {}).get("ne2_regulars")
                                                  or {}).get("arms", {}).get(NE2_HEADLINE["arm"])),
        "ne1_headline": dict(NE1_HEADLINE, value=results_tables.get(NE1_HEADLINE["table"], {}).get("ne1")),
        "matching": {"primary": "mh_similar_sub" if sim_ready else "NONE: similar-sub " + str(sim_why),
                     "check": "mh_matched (same sub)",
                     "activity_source": getattr(act, "label", None) if act is not None else None,
                     "topic_table": {"sha256": tsha, "status": tstatus,
                                     "subs_not_in_table_counted_as_other": len(topic_missing)},
                     "threads_not_placed_reasons": dict(sg_why),
                     # an open end (only one of --items-from/--items-to given) is written as "open"
                     "items_range_utc": [datetime.datetime.fromtimestamp(x, datetime.timezone.utc).isoformat()
                                         if 0 < x < NEVER else "open" for x in items_range] if items_range else None},
        "params": {"follow_hours": FOLLOW_H, "lookback_days": LOOKBACK_DAYS,
                   "items_created_utc_by_month": windows,
                   "seal_rule": "items out if [t - 28 d, t + 7 d) touches the sealed window",
                   "baseline_share_months": baselines,
                   "sealed_window_utc": list(SEALED), "nboot": nboot, "seed": SEED,
                   "headline_invisible_kinds": sorted(HEADLINE_KINDS),
                   "name_check_posts_assigned": len(name_check),
                   "short_lookback_windows": {datetime.datetime.fromtimestamp(w, datetime.timezone.utc).isoformat():
                                              f"{d} days, counts scaled by 28/{d}" for w, d in SHORT_LOOKBACK.items()},
                   "next_replies_months": {"posts": sorted(next_replies),
                                           "comments": sorted(m for m in next_comments if m in next_replies)},
                   "s1_excluded": sorted(S1_EXCL), "feud_subs": sorted(FEUD),
                   "dates": "items and replies dated in UTC; the design's US Eastern week edges are not applied here"},
        "s1_crosscheck": {"|".join(k): v for k, v in s1_check.items()},
        "item_drops_by_name": dict(item_drops),
        "tables": results_tables,
        "s1_avoidance": av,
        "item_classes": dict(sorted(desc.items())),
        "outsider_share_by_reply_day": {d: {"share": round(a / b, 4) if b else None, "unknown": u}
                                        for d, (a, b, u) in sorted(by_day.items())},
    }
    if biased:
        for t in results_tables.values():
            t["outsider_flag_warning"] = "coverage-biased, do not read"
        for v in av.values():
            v["outsider_flag_warning"] = "coverage-biased, do not read"
    return results, forms


def forms_table(forms):
    grp = collections.defaultdict(list)
    for (unit, nm, k, tr, low), c in forms.items():
        grp[f"{unit}|{nm}|{k}|tier{tr}"].append((low, c))
    return {g: sorted(v, key=lambda x: -x[1])[:12] for g, v in sorted(grp.items())}


def main(argv=None):
    ap = argparse.ArgumentParser(description="M1 literal-string contrast")   # [review2 S9] no "development look"
    ap.add_argument("--month", default=os.environ.get("KW_MONTH", "2026-09"), help="YYYY-MM")
    ap.add_argument("--months", default=os.environ.get("KW_MONTHS"),
                    help="YYYY-MM,YYYY-MM,... pools several months in one run (overrides --month; uses --base-root)")
    ap.add_argument("--base", default=os.environ.get("KW_BASE"), help="one month's filter folder (single month only)")
    ap.add_argument("--base-root", default=os.environ.get("KW_BASE_ROOT", os.path.expanduser("~/socialscope_data/dumps/kwstudy")),
                    help="folder holding <YYYY-MM> filter folders")
    ap.add_argument("--out", default=os.environ.get("KW_OUT"))
    ap.add_argument("--private-terms", default=os.environ.get("KW_PRIVATE_TERMS", os.path.expanduser("~/kwstudy/m1_private_terms.json")))
    ap.add_argument("--index", default=os.environ.get("KW_NEWTOSUB_INDEX"),
                    help="first-seen index module (FILE.py with open_index); omitted = coverage-biased fallback")
    ap.add_argument("--utility-bots", default=os.environ.get("KW_UTILITY_BOTS"), help="frozen utility-bot list, one per line")
    ap.add_argument("--expect-terms-sha256", default=os.environ.get("KW_EXPECT_TERMS_SHA256"))
    ap.add_argument("--expect-cfg-sha256", default=os.environ.get("KW_EXPECT_CFG_SHA256"))
    ap.add_argument("--expect-bots-sha256", default=os.environ.get("KW_EXPECT_BOTS_SHA256"),
                    help="frozen sha256 of the utility-bot list; a missing or different file stops the run")
    ap.add_argument("--topic-groups", default=os.environ.get("KW_TOPIC_GROUPS"),
                    help="topic-group table for similar-sub matching (JSON {status, groups: {sub: topic}})")
    ap.add_argument("--expect-topics-sha256", default=os.environ.get("KW_EXPECT_TOPICS_SHA256"))
    ap.add_argument("--items-from", default=None,
                    help="YYYY-MM-DD (00:00 UTC), e.g. 2026-06-30 for E3, or an exact time with its offset, "
                         "e.g. 2026-11-17T00:00:00-05:00: first item time")
    ap.add_argument("--items-to", default=None, help="same forms: items before this time, e.g. 2026-10-06")
    ap.add_argument("--expect-script-sha256", default=os.environ.get("KW_EXPECT_SCRIPT_SHA256"),
                    help="frozen sha256 of this script (CRLF read as LF); a different script stops the run")
    ap.add_argument("--nboot", type=int, default=NBOOT)
    ap.add_argument("--name-check", default=None,
                    help="name-check answers for posts (JSONL of id/about/why); needs --expect-name-check-sha256")
    ap.add_argument("--expect-name-check-sha256", default=None)
    ap.add_argument("--next-replies", action="append", default=[],
                    help="MONTH=FOLDER: the next month's direct replies to MONTH's posts (NE1: "
                         "2026-06=...dumps/kwstudy/2026-06_julreplies); checked against its SHA256SUMS. "
                         "MONTH+comments=FOLDER when the folder also holds the replies to MONTH's comment items")
    a = ap.parse_args(argv)
    # [review2 B1, Dec 3-4 2026] when the run started, by this machine's clock, in UTC. score_m1b.py refuses a
    # fallback window that was started before its no-data date. Nothing was recorded before.
    run_started = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    script_sha = script_sha256()                     # [review lamp-8] before anything is read
    if a.expect_script_sha256 and a.expect_script_sha256 != script_sha:
        sys.exit(f"script sha256 {script_sha} does not match the frozen {a.expect_script_sha256}; stopping")
    # [review2 B5, Dec 3-4 2026] the index module decides every outsider flag and was pinned by nothing. Its file is
    # hashed here, before it is first loaded (CRLF read as LF, like this script), and the hash goes into
    # results["frozen"]; score_m1b.py holds the value the registered run must show.
    index_sha = None
    if a.index and a.index != "keyword-rows":
        if not os.path.isfile(os.path.expanduser(a.index)):
            sys.exit(f"--index {a.index}: no such file")
        index_sha = script_sha256(os.path.expanduser(a.index))
    months = [m.strip() for m in a.months.split(",") if m.strip()] if a.months else [a.month]
    for m in months:
        if not re.fullmatch(r"\d{4}-\d{2}", m):
            sys.exit("--month/--months must be YYYY-MM")
    if len(set(months)) != len(months):
        sys.exit("--months lists a month twice")
    if a.base and len(months) > 1:
        sys.exit("--base is for one month; use --base-root with --months")
    bases = {m: (a.base if a.base else os.path.join(a.base_root, m)) for m in months}
    out = a.out or os.path.expanduser(f"~/socialscope_data/kwstudy_results/{months[0]}/m1" if len(months) == 1
                                      else "~/socialscope_data/kwstudy_results/pooled/m1")
    global TEST_LOCK_OPEN
    TEST_LOCK_OPEN, lock_why = test_lock_status()
    print(f"test lock: {'OPEN' if TEST_LOCK_OPEN else 'closed'} ({lock_why})", flush=True)
    cfg, anchors, info = load_config(a.private_terms)
    for want, have, what in ((a.expect_terms_sha256, info["terms_file_sha256"], "private terms file"),
                             (a.expect_cfg_sha256, info["cfg_sha256"], "term configuration")):
        if want and want != have:
            sys.exit(f"{what} sha256 {have} does not match the frozen {want}; stopping")
    botlist, bot_sha = load_bot_list(a.utility_bots)
    if a.expect_bots_sha256 and bot_sha != a.expect_bots_sha256:
        sys.exit(f"utility-bot list sha256 {bot_sha} does not match the frozen {a.expect_bots_sha256}; stopping")
    topics = load_topics(a.topic_groups)
    if a.expect_topics_sha256 and topics[1] != a.expect_topics_sha256:
        sys.exit(f"topic table sha256 {topics[1]} does not match the frozen {a.expect_topics_sha256}; stopping")

    items_range = ((parse_when(a.items_from) if a.items_from else 0, parse_when(a.items_to) if a.items_to else NEVER)
                   if (a.items_from or a.items_to) else None)
    for m in months:
        check_base(bases[m])
        if not os.path.isdir(bases[m]):              # [review lamp-1] a look-back-only month is read too
            sys.exit(f"no filter folder for {m}: {bases[m]}")
    os.makedirs(out, exist_ok=True)
    log_path = os.path.join(out, "run.log")

    def log(msg):
        line = f"{datetime.datetime.now().strftime('%H:%M:%S')} {msg}"
        print(line, flush=True)
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    t_start = time.time()
    log(f"m1 start, months {','.join(months)} (read-only on dumps)")       # [review2 S9]

    def parts():
        # one month at a time: its index is opened here and let go before the next month's
        for m in months:
            if not month_has_items(m):               # [review lamp-1] look-back only: rows read, no index needed
                yield m, file_source(bases[m]), type("Skipped", (), {"label": "not opened (look-back only)"})()
                continue
            ix = load_index(a.index, m)
            if getattr(ix, "coverage_biased", False):
                log("WARNING: no first-seen index given; outsider flag from keyword rows: COVERAGE-BIASED, DO NOT READ")
            yield m, file_source(bases[m]), ix
            del ix

    nxt, nxt_comments = {}, set()
    for spec in a.next_replies:
        m, _, folder = spec.partition("=")
        m, plus, what = m.partition("+")
        if plus and what != "comments":
            sys.exit(f"--next-replies {spec}: only MONTH=FOLDER or MONTH+comments=FOLDER")
        if m not in months or not os.path.isdir(folder):
            sys.exit(f"--next-replies {spec}: month not read or folder missing")
        if what:
            nxt_comments.add(m)
        for line in open(os.path.join(folder, "SHA256SUMS"), encoding="utf-8"):
            h, f = line.rstrip().split("  ", 1)
            with open(os.path.join(folder, f), "rb") as fh:
                if sha256_bytes(fh.read()) != h:
                    sys.exit(f"--next-replies {m}: {f} does not match SHA256SUMS; stopping")
        nxt[m] = file_source(folder)
        # [review2 S1, Dec 3-4 2026] an empty folder (or one whose reply files are missing) used to pass: the run
        # then dropped no item and counted the month's last week on no next-month reply at all. The rows are
        # counted here, through the same guards as any read, before anything else is read.
        n_next = sum(1 for _ in guarded(nxt[m], "comments/replies"))
        if n_next == 0:
            sys.exit(f"--next-replies {m}: {folder} holds no reply row (comments/replies is empty); stopping")
        log(f"{m}: next month's replies to its posts{' and comments' if what else ''} from {folder} (sha256 checked; "
            f"{n_next:,} rows)")
    activity = load_activity(a.index, SEALED)
    name_check = {}
    if a.name_check:
        raw_nc = open(a.name_check, "rb").read()
        if not a.expect_name_check_sha256 or sha256_bytes(raw_nc) != a.expect_name_check_sha256:
            sys.exit(f"name-check file sha256 {sha256_bytes(raw_nc)} does not match --expect-name-check-sha256; stopping")
        for line in raw_nc.decode("utf-8").splitlines():
            if line.strip():
                j = json.loads(line)
                if j["about"] in cfg:
                    name_check["t3_" + j["id"]] = j["about"]
        log(f"name check: {len(name_check):,} posts assigned to a listed person")
    results, forms = run_months(parts(), cfg, anchors, botlist, a.nboot, log, activity=activity, name_check=name_check,
                                topics=topics if topics[0] is not None else None, items_range=items_range,
                                next_replies=nxt, next_comments=nxt_comments,
                                late_index=lambda ym: load_index(a.index, ym))
    results["frozen"] = dict(info, script_sha256=script_sha,
                             index_module_sha256=index_sha,          # [review2 B5] None = no index module given
                             utility_bots={"file_sha256": bot_sha} if botlist is not None else
                             "no list given: suffix fallback (drops ordinary names ending in 'bot')")
    # [review2 B1 and nits] the record of the run itself
    results["run"] = {"started_utc": run_started.isoformat(), "git_commit": git_commit(),
                      "python": sys.version.split()[0], "numpy": np.__version__,
                      "note": "started_utc is this machine's clock at the start of main(), in UTC"}
    results["generated"] = datetime.datetime.now().isoformat(timespec="seconds")
    results["seconds"] = round(time.time() - t_start)
    with open(os.path.join(out, "m1_results.json"), "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=1, default=str)
    # [review 10] raw word forms (dodge spellings, glued handles) go to a separate private file only
    with open(os.path.join(out, "m1_forms_PRIVATE.json"), "w", encoding="utf-8") as fh:
        json.dump({"PRIVATE": "raw word forms; never commit or quote publicly", "forms": forms_table(forms)}, fh, indent=1)
    log(f"done in {results['seconds']} s; wrote m1_results.json and m1_forms_PRIVATE.json")


if __name__ == "__main__":
    main()
