#!/usr/bin/env python3
"""Score the primary prediction M1b ("Lamp", comment unit) from one m1_sep.py results file.

Design: docs/drafts/keyword-bot-study-design.md, section 8.2 "M1b redefined on comments" (owner decisions Dec 3
2026), section 15 (row M1b P) and section 16; the predictions file governs where they differ. The numbers scored are
Mantel-Haenszel risk ratios of threads with at least one reply of a kind, comments that a name search finds (tier
A, in threads whose post does not name the target) over comments with an accidental unsearchable spelling, matched
across similar subs: the ratio for OUTSIDERS' replies, and that ratio divided by the same ratio for REGULARS'
replies. They are read from

  tables["comment|hasan|s1"]["tier_a_only"]["comment_only_thread"]["arms"]["inv_A_accidental"]["levels"]

Outcomes (owner decisions Dec 3 2026; "[review lamp-N]" = the independent review before the freeze, "[review2 Bn]" /
"[review2 Sn]" = the second independent review, Dec 3-4 2026):
  hit           BOTH one-sided p < 0.05 for "the outsider ratio is above 1" AND one-sided p < 0.05 for "the outsider
                ratio is above the regulars' ratio" (outsider_rr_over_regular_rr); each p is the share of the
                10,000 whole-sub resamples at or below 1. [review2 B3] Until Dec 3-4 2026 the first p alone made a
                hit. m1_sep.py stops counting replies to an unfindable comment once a findable spelling appears
                later in the thread. Until Dec 4 2026 it had no such cut for the findable arm, so with no real
                effect the outsider ratio alone was above 1; the second p was added against that, and holds only
                if outsiders and regulars reply at the same times. [review2 B3, Dec 4 2026] m1_sep.py now applies
                the same cut to both arms (its CUT_RULE; owner decision). The second p stays as a second guard:
                one rule can still fall at different moments in the two arms.
  hit_small     "hit, smaller than 1.25": hit AND the upper end of the outsider ratio's interval is below r0
                [review lamp-6]
  miss          not a hit, and the upper end of the outsider ratio's two-sided 95% interval is below r0 = 1.25
  undetermined  none of these
  unscorable    fewer than 150 matched invisible or 300 matched visible threads at the similar-sub level
                [review lamp-3]; the block, a one-sided p or the outsiders-over-regulars block is missing
                [review2 B3]; or the run is not the registered run [review lamp-7]: wrong settings or hashes
                (the index module's too [review2 B5]), a window that is not listed, a fallback window started
                before its no-data date [review2 B1], an empty next-month reply source or a day of the item
                window with no trigger row [review2 S1], or a next-month reply source that does not start on
                the next month's first day or stops before the end of its 7th day [review3 B-2, Dec 4 2026]
An upper or lower end written "unbounded" is read as +infinity [review lamp-4].
Zero events [review lamp-5]: with no matched invisible thread drawing an outsider there is no finite ratio. The
result then states the bound (the invisible rate is under about 3/n; the ratio is at least the visible rate over
that), and the outcome comes from Fisher's exact test on the matched counts (design 16, events not rare),
one-sided: hit below 0.05, otherwise undetermined. It ignores the matching groups and does not compare outsiders
with regulars; it is used in this case only. [review2 B3] Low confidence is added there when the regulars' own
one-sided p is below 0.05 (regulars favour the findable arm too).
Low confidence: the same-sub interval (when the same sub has 30+ matched invisible threads and a finite estimate)
excludes the similar-sub estimate (in the zero-event case: lies wholly below the stated lower bound). A same-sub
interval that is unbounded at both ends says nothing and is not a reason [review2 nit].

No-data dates [review2 B1] (00:00 UTC on the date; the predictions file states the rules): November 2026 dump by
2027-01-15, December 2026 dump by 2027-02-15, January 2027 dump and January first-seen index by 2027-03-15.
Fallback 1 is scored only if its run started on or after 2027-03-15, fallback 2 only on or after 2027-02-15, by the
start time m1_sep.py writes into the results. The first registered run that is scored is the verdict; that rule is
kept by the people running it, not by this code.
[review3 S-2, Dec 4 2026] "Scored" means the registered-run check passed. When it does not pass, the reason starts
"not the registered run" or "not scored", no number has been read, and the verdict carries
refused_before_scoring = true: such a run is not the verdict and does not use the window up (the predictions file
says when it may be run again). Any other "unscorable" (under the minimum, a missing block or p) is a scored
verdict and is final. This code cannot know whether an earlier run was scored; the dated record decides that.

Prints the verdict and writes it as JSON next to nothing else: the caller decides where (--out).
usage: python -I score_m1b.py RESULTS_JSON [--out FILE]
"""
import argparse, datetime, hashlib, json, math, sys

R0 = 1.25
ALPHA = 0.05
MIN_INV = 150                       # [review lamp-3] design 16: matched invisible threads, similar-sub level
MIN_VIS = 300                       # and matched visible threads; both are enforced
SAME_MIN_INV = 30                   # the same-sub check needs this many matched invisible threads
PATH = ("tables", "comment|hasan|s1", "tier_a_only", "comment_only_thread", "arms", "inv_A_accidental", "levels")
# [review2 B3, Dec 4 2026] the two arms of the contrast and the counts of what the cut removed in each (m1_sep.py
# summarize); copied into the verdict as description
CUT_ARMS = ("vis_A_comment_only", "inv_A_accidental")
# [review3 B-1, Dec 4 2026] and, per arm, the items the other-name rule left out (they or their thread's post
# carry the findable token of another listed name); since that date the rule is the same in both arms
CUT_FIELDS = ("reply_cut", "threads", "replies", "outsider_replies_exposed_by_earlier_comment_left_out",
              "regular_replies_exposed_by_earlier_comment_left_out", "threads_with_outsider_reply_only_after_the_cut",
              "threads_with_regular_reply_only_after_the_cut", "threads_where_the_cut_falls_within_7_days",
              "median_hours_from_item_to_the_cut")

# [review lamp-7] the registered run. Hashes as in the predictions file (scripts: sha256 with CRLF read as LF).
NBOOT = 10000
SEED = 20260930
M1_SEP_SHA256 = "d47ff209286338b813d5e3ec4aabd5e022a74ac6a45ec0d52d5da36ca833a3a3"
# [review2 B5, Dec 3-4 2026] the first-seen index module given as --index. It answers every "new to the sub"
# question and was pinned by nothing. sha256 of the file with CRLF read as LF, as m1_sep.py records it.
INDEX_SHA256 = "862b892e8e90d626d9b9a791adddc0d24af3e5e94d69c4dd6cd3f077eaf61070"
TERMS_SHA256 = "4c1fa2b8325dac1426a7f2602f80973bce9da4e1d5a5adc54d732b2448110a41"
CFG_SHA256 = "bd20e3bd0757e600397eac64a5b57bd757e4361c780792351278b7da8bda2c49"
BOTS_SHA256 = "44e7e7bfca555d35595e19694fa4ac2726d9d6a3bb302a5d1eec5e9823997198"
TOPICS_SHA256 = "88c33956be752d75fe560267148e19bba5c871e57e08ee974b8c91389061dcbd"
MONTHS = ["2026-10", "2026-11", "2026-12"]
ITEMS_FROM = "2026-11-17T05:00:00+00:00"            # 2026-11-17 00:00 US Eastern = 1794891600 = m1_sep.TEST_FROM
# [review2 B1, Dec 3-4 2026] no-data dates (owner decision): the moment, 00:00 UTC, from which a fallback may run.
# Before this fix nothing said when a missing dump counts as missing, or which of two runs is the verdict.
NOV_DUMP_BY = "2027-01-15T00:00:00+00:00"           # no November dump by then: unscorable (nothing to score here)
DEC_DUMP_BY = "2027-02-15T00:00:00+00:00"           # no December dump by then: fallback 2 may run
JAN_DATA_BY = "2027-03-15T00:00:00+00:00"           # no January dump or January index by then: fallback 1 may run
# [review3 B-2, Dec 4 2026] A next-month reply source must cover the next month's first 7 days whole: an item of
# a month's last second counts replies through the last second of the next month's 7th day. The reply pass keeps
# every direct reply dated in the next month, so in a complete folder the first row falls on the 1st and the last
# row on the 8th or later.
NEXT_FIRST_ROW_WITHIN_DAYS = 1                      # the first row is dated on the next month's first day (UTC)
NEXT_LAST_ROW_AFTER_DAYS = 7                        # the last row is dated after the end of its 7th day (UTC)
# name, months read, item range (UTC), months whose next-month replies to comment items were supplied,
# [review2 S1] days of the item window in each month, [review2 B1] earliest start of the run (None = any time)
WINDOWS = (
    ("Nov 17 - Dec 31, with January replies", MONTHS, [ITEMS_FROM, "2027-01-01T00:00:00+00:00"],
     ["2026-11", "2026-12"], {"2026-11": 14, "2026-12": 31}, None),
    ("fallback 1: no January replies, items through Dec 24", MONTHS, [ITEMS_FROM, "2026-12-25T00:00:00+00:00"],
     ["2026-11"], {"2026-11": 14, "2026-12": 24}, JAN_DATA_BY),
    ("fallback 2: no December dump, items Nov 17-23", MONTHS[:2], [ITEMS_FROM, "2026-11-24T00:00:00+00:00"], [],
     {"2026-11": 7}, DEC_DUMP_BY),
)


def block(res):
    b = res
    for k in PATH:
        if not isinstance(b, dict) or k not in b:
            return None
        b = b[k]
    return b


def get(d, *keys):
    for k in keys:
        d = d.get(k) if isinstance(d, dict) else None
    return d


def num(x):
    """[review lamp-4] an interval end as a number: "unbounded" is +infinity (m1_sep.ci_ratio writes it when the
    end falls on resamples with no finite ratio, which it keeps as +inf); None stays None."""
    return float("inf") if x == "unbounded" else x


def is_p(x):
    """[review2 nit] a usable p-value: a real number from 0 to 1 (None, a string, NaN or a bool is not one)."""
    return isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x <= 1


def when(x):
    """An ISO time with its UTC offset -> aware datetime; anything else -> None."""
    try:
        t = datetime.datetime.fromisoformat(x)
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo is not None else None


def next_month_start(ym):
    """'2026-12' -> 2027-01-01 00:00 UTC."""
    y, mo = int(ym[:4]), int(ym[5:7])
    return datetime.datetime(y + mo // 12, mo % 12 + 1, 1, tzinfo=datetime.timezone.utc)


def check_run(res):
    """[review lamp-7] -> (window name, None) when res is the registered run; else (window name or None, the reason
    it is not scored)."""
    checks = (
        ("nboot", get(res, "params", "nboot"), NBOOT),
        ("seed", get(res, "params", "seed"), SEED),
        ("primary matching", get(res, "matching", "primary"), "mh_similar_sub"),
        ("coverage-biased outsider flag", get(res, "outsider_flag", "coverage_biased"), False),
        ("m1_sep.py sha256", get(res, "frozen", "script_sha256"), M1_SEP_SHA256),
        ("first-seen index module sha256", get(res, "frozen", "index_module_sha256"), INDEX_SHA256),   # [review2 B5]
        ("private terms sha256", get(res, "frozen", "terms_file_sha256"), TERMS_SHA256),
        ("term configuration sha256", get(res, "frozen", "cfg_sha256"), CFG_SHA256),
        ("utility-bot list sha256", get(res, "frozen", "utility_bots", "file_sha256"), BOTS_SHA256),
        ("topic table sha256", get(res, "matching", "topic_table", "sha256"), TOPICS_SHA256),
    )
    for what, have, want in checks:
        if have != want or type(have) is not type(want):
            return None, f"not the registered run: {what} is {have!r}, must be {want!r}"
    rng, nxt = get(res, "matching", "items_range_utc"), get(res, "params", "next_replies_months", "comments")
    for name, want_months, want_rng, want_nxt, want_days, not_before in WINDOWS:
        if res.get("months") == want_months and rng == want_rng and nxt == want_nxt:
            break
    else:
        return None, (f"not the registered run: months {res.get('months')!r}, item range {rng!r} and next-month "
                      f"replies for {nxt!r} are not a listed window")
    # [review2 B1, Dec 3-4 2026] a fallback window is scored only if its run started on or after its no-data date
    started = when(get(res, "run", "started_utc"))
    if started is None:
        return name, "not the registered run: no readable start time (run.started_utc) in the results"
    if not_before is not None and started < when(not_before):
        return name, (f"not scored: this is {name}, and its run started {started.isoformat()}, before the no-data "
                      f"date {not_before}; until that date the missing data may still appear")
    # [review2 S1, Dec 3-4 2026] the data the window needs was really read: every next-month reply source holds
    # rows, and every day of the item window holds at least one trigger row. (An empty January reply folder used
    # to score as the full window.)
    for m in want_nxt:
        rows = get(res, "data_coverage", "next_replies", m, "rows")
        if type(rows) is not int or rows <= 0:
            return name, (f"not scored: the next-month reply source for {m} is absent or empty in the results "
                          f"(rows: {rows!r})")
        # [review3 B-2, Dec 4 2026] and it covers the 7 days: "rows > 0" alone let a next-month dump that was cut
        # short (the review's case: January rows up to Jan 2 only) score as the full window, with the last-week
        # items counted on part of their replies. The first and last row times are the ones m1_sep.py records.
        nm = next_month_start(m)
        lo = when(get(res, "data_coverage", "next_replies", m, "created_utc_min"))
        hi = when(get(res, "data_coverage", "next_replies", m, "created_utc_max"))
        if lo is None or hi is None:
            return name, (f"not scored: the next-month reply source for {m} has no readable first and last row "
                          "time in the results (created_utc_min, created_utc_max)")
        if not (nm <= lo < nm + datetime.timedelta(days=NEXT_FIRST_ROW_WITHIN_DAYS)):
            return name, (f"not scored: the next-month reply source for {m} starts at {lo.isoformat()}, not on "
                          f"{nm.date().isoformat()} (UTC), the first day of the next month")
        if hi < nm + datetime.timedelta(days=NEXT_LAST_ROW_AFTER_DAYS):
            return name, (f"not scored: the next-month reply source for {m} stops at {hi.isoformat()}, before the "
                          f"end of the next month's 7th day (UTC); the 7 days of the month's last items are not "
                          f"all there (a dump cut short?)")
    for m, days in want_days.items():
        cov = get(res, "data_coverage", "months", m)
        have, empty = get(cov, "item_window_days"), get(cov, "item_window_days_with_no_trigger_row")
        if have != days or type(have) is not int:
            return name, f"not scored: {m} shows {have!r} days in the item window, must be {days}"
        if empty != []:
            return name, f"not scored: days of the item window in {m} with no trigger row: {empty!r}"
    return name, None


def fisher_zero(a, n1, n0):
    """Fisher's exact test, one-sided, when the invisible arm has no event: the chance that all a events fall among
    the n1 visible threads, given a events in n1 + n0 threads."""
    return math.comb(n1, a) / math.comb(n1 + n0, a)


def score(res, r0=R0, alpha=ALPHA, check=True):
    """check=False skips the registered-run check (tests of the outcome rules only)."""
    out = {"measure": "M1b, comment unit, Hasan, S1 exclusions, similar subs", "r0": r0, "alpha_one_sided": alpha,
           "minimum": {"inv": MIN_INV, "vis": MIN_VIS}}

    def unscorable(why):
        out.update(outcome="unscorable", why=why)
        return out

    if check:
        out["window"], why = check_run(res)
        # [review3 S-2, Dec 4 2026] says in the output which kind of "unscorable" this is: True = the run was
        # refused before any number was read (not the verdict); False = the check passed, what follows is the verdict
        out["refused_before_scoring"] = bool(why)
        if why:
            return unscorable(why)
        out["run_started_utc"] = get(res, "run", "started_utc")
        out["data_read"] = {                         # [review2 S1] shown beside the verdict
            "next_month_reply_rows": {m: get(v, "rows")
                                      for m, v in (get(res, "data_coverage", "next_replies") or {}).items()},
            "next_month_reply_first_and_last_row": {                                        # [review3 B-2]
                m: [get(v, "created_utc_min"), get(v, "created_utc_max")]
                for m, v in (get(res, "data_coverage", "next_replies") or {}).items()},
            "lookback_days_with_no_trigger_row": {m: get(v, "lookback_days_with_no_trigger_row")
                                                  for m, v in (get(res, "data_coverage", "months") or {}).items()}}
    # [review2 B3, Dec 4 2026] what the cut removed in each arm, shown beside the verdict (description; no rule
    # reads it). The predictions file promised these numbers "beside the result" and nothing printed them.
    arms = get(res, "tables", PATH[1], "arms")
    left = get(res, "tables", PATH[1], "items_left_out_thread_already_findable")
    other = get(res, "tables", PATH[1], "items_left_out_names_another_listed_name")     # [review3 B-1]
    out["cut"] = {"contrast": get(res, "tables", PATH[1], "tier_a_only", "comment_only_thread", "cut"),
                  "arms": {a: dict({k: get(arms, a, k) for k in CUT_FIELDS},
                                   # an arm the item rule left nothing out of is not listed in the table: 0
                                   items_left_out_thread_already_findable=(get(left, a, "items") or 0)
                                   if isinstance(left, dict) else None,
                                   items_left_out_names_another_listed_name=(get(other, a) or 0)
                                   if isinstance(other, dict) else None)
                           for a in CUT_ARMS}}
    lv = block(res)
    if lv is None or "similar_sub" not in lv:
        return unscorable("results block missing")
    sim = lv["similar_sub"]
    n0 = out["matched_inv_threads"] = sim.get("matched_inv_threads", 0)
    n1 = out["matched_vis_threads"] = sim.get("matched_vis_threads", 0)
    if n0 < MIN_INV or n1 < MIN_VIS:
        return unscorable(f"under the minimum of {MIN_INV} matched invisible and {MIN_VIS} matched visible threads "
                          f"({n0} and {n1})")
    o = sim.get("outsiders")
    if not o or not o.get("ci_subcluster"):
        return unscorable("no estimate in the results block")
    rr, ci, p = o.get("rr_mh"), o["ci_subcluster"], o.get("p_one_sided_above_1")
    hi = num(ci.get("hi"))
    # [review2 B3, Dec 3-4 2026] outsiders relative to regulars. The outsider ratio alone was above 1 with no real
    # effect, because the cut was on the unfindable arm only (see the docstring); regulars lost replies to the same
    # cut. [Dec 4 2026] The cut is now on both arms in m1_sep.py. This requirement stays, as a second guard.
    g, rel = sim.get("regulars"), sim.get("outsider_rr_over_regular_rr")
    p_reg, p_rel = get(g, "p_one_sided_above_1"), get(rel, "p_one_sided_above_1")
    out.update(rr_mh=rr, ci95=[ci.get("lo"), ci.get("hi")], p_one_sided=p,
               regulars={"rr_mh": get(g, "rr_mh"),
                         "ci95": [get(g, "ci_subcluster", "lo"), get(g, "ci_subcluster", "hi")], "p_one_sided": p_reg},
               outsiders_over_regulars={"est": get(rel, "est"), "ci95": [get(rel, "ci", "lo"), get(rel, "ci", "hi")],
                                        "p_one_sided": p_rel})
    # [review2 nit] a missing p used to read as "not a hit" (and could then score as a miss); it is unscorable
    if not is_p(p):
        return unscorable("no one-sided p for the outsider ratio in the results block")
    if not is_p(p_rel):
        return unscorable("the outsiders-over-regulars block or its one-sided p is missing from the results block")
    bound = None
    low_why = []
    if rr is None:
        # [review lamp-5] no invisible thread with an outsider: state the bound, never an infinite ratio
        a, b = o.get("vis_threads_with"), o.get("inv_threads_with")
        if b != 0 or a is None:
            return unscorable("no ratio, and the counts do not show a zero-event invisible arm")
        if not is_p(p_reg):
            return unscorable("zero-event case: no one-sided p for the regulars' ratio in the results block")
        pf = fisher_zero(a, n1, n0)
        bound = (a / n1) / (3 / n0)
        out["zero_event"] = {"inv_threads_with_outsider": 0, "inv_threads": n0, "vis_threads_with_outsider": a,
                             "vis_threads": n1, "inv_rate_upper_bound_3_over_n": round(3 / n0, 5),
                             "ratio_at_least": round(bound, 4), "fisher_p_one_sided": pf,
                             "note": "no finite ratio: the invisible rate is under about 3/n; outcome from Fisher's "
                                     "exact test on the matched counts, which does not compare outsiders with "
                                     "regulars"}
        out["outcome"] = "hit" if pf < alpha else "undetermined"
        if p_reg < alpha:                            # [review2 B3] regulars favour the findable arm too
            low_why.append(f"zero-event case: the regulars' ratio is also above 1 (one-sided p below {alpha}), and "
                           "the Fisher test does not compare outsiders with regulars")
    else:
        if hi is None:
            return unscorable("no upper end for the outsider ratio's interval in the results block")
        hit = p < alpha and p_rel < alpha            # [review2 B3] both; it was the first alone. Kept Dec 4 2026.
        small = hi < r0                              # [review lamp-4] "unbounded" is +inf: never below r0
        out["hit_rule"] = {"outsider_ratio_above_1": p < alpha, "outsiders_over_regulars_above_1": p_rel < alpha}
        out["outcome"] = "hit_small" if hit and small else "hit" if hit else "miss" if small else "undetermined"
    out["outcome_text"] = {"hit_small": f"hit, smaller than {r0}"}.get(out["outcome"], out["outcome"])
    same = lv.get("same_sub", {})
    so = same.get("outsiders") if same.get("matched_inv_threads", 0) >= SAME_MIN_INV else None
    sc = (so or {}).get("ci_subcluster") or {}
    slo, shi = num(sc.get("lo")), num(sc.get("hi"))
    if not so:
        out["same_sub"] = f"counts only (under {SAME_MIN_INV} matched invisible threads)"
    elif so.get("rr_mh") is None or slo is None or shi is None:
        out["same_sub"] = "no finite same-sub ratio (an arm has no event): the check cannot be made"
    elif slo == float("inf") and shi == float("inf"):
        # [review2 nit] both ends "unbounded": the interval says nothing. It used to count as excluding the estimate.
        out["same_sub"] = {"rr_mh": so["rr_mh"], "ci95": [sc["lo"], sc["hi"]],
                           "note": "interval unbounded at both ends: the check cannot be made"}
    else:
        out["same_sub"] = {"rr_mh": so["rr_mh"], "ci95": [sc["lo"], sc["hi"]]}
        if (shi < bound) if rr is None else not (slo <= rr <= shi):
            low_why.append("the same-sub interval lies wholly below the stated bound" if rr is None else
                           "the same-sub interval excludes the similar-sub estimate")
    out["low_confidence"] = bool(low_why)
    if low_why:
        out["low_confidence_why"] = low_why
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    res = json.load(open(a.results, encoding="utf-8"))
    s = score(res)
    s["results_file"] = a.results
    with open(__file__, "rb") as fh:                 # shown beside the verdict; the predictions file pins it
        s["scorer_sha256"] = hashlib.sha256(fh.read().replace(b"\r\n", b"\n")).hexdigest()
    print(json.dumps(s, indent=1))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(s, fh, indent=1)
    return s


if __name__ == "__main__":
    main()
