#!/usr/bin/env python3
"""Score the primary prediction M1b ("Lamp", comment unit) from one m1_sep.py results file.

Design: docs/drafts/keyword-bot-study-design.md, section 8.2 "M1b redefined on comments" (owner decisions Dec 3
2026) and section 15 (row M1b P). The number scored is the Mantel-Haenszel risk ratio of threads with at least one
outsider reply, comments that a name search finds (tier A, in threads whose post does not name the target) over
comments with an accidental unsearchable spelling, matched across similar subs. It is read from

  tables["comment|hasan|s1"]["tier_a_only"]["comment_only_thread"]["arms"]["inv_A_accidental"]["levels"]

Outcomes (section 16):
  hit           one-sided p < 0.05 for "ratio above 1" (the share of the 10,000 whole-sub resamples at or below 1)
  miss          the upper end of the 95% interval is below r0 = 1.25 (the smallest ratio worth caring about)
  undetermined  neither
  unscorable    fewer than 30 matched invisible threads at the similar-sub level, or the block is missing
Low confidence: the same-sub interval (when the same sub has 30+ matched invisible threads) excludes the
similar-sub estimate.

Prints the verdict and writes it as JSON next to nothing else: the caller decides where (--out).
usage: python -I score_m1b.py RESULTS_JSON [--out FILE]
"""
import argparse, json, sys

R0 = 1.25
ALPHA = 0.05
MIN_INV = 30
PATH = ("tables", "comment|hasan|s1", "tier_a_only", "comment_only_thread", "arms", "inv_A_accidental", "levels")


def block(res):
    b = res
    for k in PATH:
        if not isinstance(b, dict) or k not in b:
            return None
        b = b[k]
    return b


def score(res, r0=R0, alpha=ALPHA, min_inv=MIN_INV):
    lv = block(res)
    out = {"measure": "M1b, comment unit, Hasan, S1 exclusions, similar subs", "r0": r0, "alpha_one_sided": alpha}
    if lv is None or "similar_sub" not in lv:
        out.update(outcome="unscorable", why="results block missing")
        return out
    sim = lv["similar_sub"]
    out["matched_inv_threads"] = sim.get("matched_inv_threads", 0)
    out["matched_vis_threads"] = sim.get("matched_vis_threads", 0)
    o = sim.get("outsiders")
    if out["matched_inv_threads"] < min_inv or not o or o.get("rr_mh") is None or not o.get("ci_subcluster"):
        out.update(outcome="unscorable", why=f"under {min_inv} matched invisible threads or no estimate")
        return out
    rr, ci, p = o["rr_mh"], o["ci_subcluster"], o.get("p_one_sided_above_1")
    out.update(rr_mh=rr, ci95=[ci["lo"], ci["hi"]], p_one_sided=p)
    if p is not None and p < alpha:
        out["outcome"] = "hit"
    elif ci["hi"] is not None and ci["hi"] < r0:
        out["outcome"] = "miss"
    else:
        out["outcome"] = "undetermined"
    same = lv.get("same_sub", {})
    so = same.get("outsiders") if same.get("matched_inv_threads", 0) >= min_inv else None
    if so and so.get("ci_subcluster"):
        sc = so["ci_subcluster"]
        out["same_sub"] = {"rr_mh": so.get("rr_mh"), "ci95": [sc["lo"], sc["hi"]]}
        out["low_confidence"] = not (sc["lo"] <= rr <= sc["hi"])
    else:
        out["same_sub"] = "counts only (under 30 matched invisible threads)"
        out["low_confidence"] = False
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    res = json.load(open(a.results, encoding="utf-8"))
    s = score(res)
    s["results_file"] = a.results
    print(json.dumps(s, indent=1))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(s, fh, indent=1)
    return s


if __name__ == "__main__":
    main()
