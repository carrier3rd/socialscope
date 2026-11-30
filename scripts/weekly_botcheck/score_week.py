#!/usr/bin/env python3
"""Weekly bot check, part 2: score a past week's predictions into a results file. Written Nov 30, 2026.

  python -I scripts/weekly_botcheck/score_week.py 2026-11-24
  python -I scripts/weekly_botcheck/score_week.py 2026-11-17 --spec docs/nov17-botcheck-predictions.json

Needs part 1 (run_week.py) finished for that week. Two things happen here:

1. The later bots. Accounts first listed by Bot Bouncer during the week, and banned, that were active in the week.
   Read only when Guard allows the week's listings (wbc.LOCKS) and 13 or more days have passed since the week's
   start (so the newest listing is a week old). The week's listings are then pulled into
   reddit_pulls/bb_botcheck/ (that week only, so the file never holds a locked day). Later bots not already
   scored get their history pulled and scored exactly as in part 1. Until then every prediction that needs them
   is "deferred".
2. The verdicts. Each prediction in the spec is a list of parts; a part is a number or a rate with a lowest and a
   highest value (both ends count as inside). A part is a hit or a miss, "unscorable" when its rate has fewer
   accounts than its min_n or its number does not exist (a ratio over zero), and "deferred" when its number is not
   in yet. The prediction is: deferred if any part is; unscorable if every part is; otherwise a hit if every
   scorable part hit, a miss if none did, and partial in between.

A verdict, once written as hit, miss, partial or unscorable, is never changed by a later run: a rerun only fills in
deferred ones. Outputs go to <data>/weekly_botcheck/<week>/public/: result.json (counts and verdicts) and the
results document, both aggregates only, ready to be copied into the repo at the path the spec names. Nothing here
writes into the repo, commits or pushes.
"""
import argparse, csv, glob, json, os, sys, time, zipfile
from datetime import timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wbc as W
import run_week as R
C = W.C
from socialscope import arctic  # noqa: E402

FINAL = ("hit", "miss", "partial", "unscorable")
LATER_WAIT_DAYS = 13


# ---------------------------------------------------------------------------------------------------------------
# Verdicts
# ---------------------------------------------------------------------------------------------------------------
def pct(x):
    return f"{100 * x:.1f}%"


def score_part(part, agg):
    """(verdict, text shown) for one part."""
    lo, hi = part.get("min"), part.get("max")
    if "value" in part:
        if part["value"] not in agg:
            return "deferred", "not in yet"
        v = agg[part["value"]]
        if v is None:
            return "unscorable", "no value"
        shown = f"{v:,}" if isinstance(v, int) else f"{v:g}"
    else:
        if part["k"] not in agg or part["n"] not in agg:
            return "deferred", "not in yet"
        k, n = agg[part["k"]], agg[part["n"]]
        if n < part.get("min_n", 1):
            return "unscorable", f"{k}/{n}, too few to judge"
        v = k / n
        w = W.wilson(k, n)
        shown = f"{pct(v)} ({k}/{n}, {pct(w[0])}-{pct(w[1])})"
    ok = (lo is None or v >= lo) and (hi is None or v <= hi)
    return ("hit" if ok else "miss"), shown


def score_prediction(pred, agg):
    parts = [score_part(p, agg) for p in pred["parts"]]
    verdicts = [v for v, _ in parts]
    shown = "; ".join((f"{p['label']}: " if p.get("label") else "") + s for p, (_, s) in zip(pred["parts"], parts))
    if "deferred" in verdicts:
        return "deferred", shown
    live = [v for v in verdicts if v != "unscorable"]
    if not live:
        return "unscorable", shown
    hits = live.count("hit")
    return ("hit" if hits == len(live) else "miss" if hits == 0 else "partial"), shown


# ---------------------------------------------------------------------------------------------------------------
# The later bots
# ---------------------------------------------------------------------------------------------------------------
def pull_week_listings(week):
    """Pull r/BotBouncer posts created in the week into reddit_pulls/bb_botcheck/. Returns the zip, or None if the
    pull did not finish (a rerun resumes it). Only called after Guard.require_open says the week is open."""
    out = os.path.join(week.data, "reddit_pulls", "bb_botcheck")
    z = os.path.join(out, week.label, f"r_BotBouncer_posts_{week.label}.zip")
    if not (os.path.exists(z) and not os.path.exists(z[:-4] + ".jsonl")):
        arctic.pull_subreddits(["BotBouncer"], week.start.isoformat(), week.end.isoformat(), kinds=("posts",), out_dir=out)
    if os.path.exists(z) and not os.path.exists(z[:-4] + ".jsonl") and zipfile.ZipFile(z).testzip() is None:
        return z
    return None


def later_part(week, guard, M, pull=None, finalize=False, bb_pull=None):
    """Returns (counts or None, note). None with a note when the later bots cannot be read or scored yet."""
    try:
        guard.require_open(week.t0, week.t1, "the later bots of this week")
    except W.Locked as e:
        return None, str(e)
    need = week.start + timedelta(days=LATER_WAIT_DAYS)
    if guard.now < W.ts(need):
        return None, f"the week's listings are read on or after {need}, when the newest is a week old"
    if "later_listings" not in week.state():
        z = (bb_pull or pull_week_listings)(week)
        if not z:
            return None, "the pull of the week's Bot Bouncer listings did not finish; rerun"
        week.mark("later_listings", sha256=W.sha256_file(z))
    files = guard.readable(W.bb_files(week.data))
    missing = W.bb_missing_days(files, week.end)
    if missing:
        return None, f"no readable Bot Bouncer pull covers: {', '.join(missing[:10])}"
    first, first_banned = W.listing_table(guard, files)
    known = set(R.read_names(week.path("known_private.txt")))
    later = {u for u, t in first_banned.items() if week.t0 <= first.get(u, t) < week.t1 and u not in known}
    authors = {a.lower(): a for a in R.read_names(week.path("authors_private.txt"))}
    active = sorted(authors[u] for u in later if u in authors)
    scored = {r["username"].lower(): r for r in csv.DictReader(open(week.path("scored_private.csv"), encoding="utf-8"))}
    extra = [u for u in active if u.lower() not in scored]
    hist = week.path("histories_later")
    if extra:
        left = R.pull_histories(week, extra, hist, "later", pull)
        if left and not finalize:
            return None, f"{left} of {len(extra)} later-bot histories not finished; rerun"
    rows = R.score_rows([(u, "later_bot", "") for u in extra], hist, "later", M) if extra else []
    for u in active:
        r = scored.get(u.lower())
        if r:
            rows.append({**r, **{k: int(r[k]) for k in ("strict", "line2", "line5", "gate") if r.get(k) not in ("", None)}})
    R.write_rows(week.path("later_scored_private.csv"), rows)
    ok = [r for r in rows if r["status"] == "ok"]
    out = {"later_active": len(active), "later_n": len(ok), "later_not_scored": len(rows) - len(ok),
           "later_strict": sum(r["strict"] for r in ok), "later_gate": sum(r["gate"] for r in ok),
           "later_line5": sum(r["line5"] for r in ok),
           "later_in_shortlist": sum(r["group"] == "shortlist" for r in rows),
           "later_in_control": sum(r["group"] == "control" for r in rows)}
    week.mark("later", **out)
    return out, ""


# ---------------------------------------------------------------------------------------------------------------
# Pooled predictions (standing design only): one verdict, in the first week where enough accounts have piled up
# ---------------------------------------------------------------------------------------------------------------
def earlier_results(week, spec_rel):
    """result.json of every earlier week scored under the same spec, oldest first."""
    out = []
    for p in sorted(glob.glob(os.path.join(week.data, "weekly_botcheck", "*", "public", "result.json"))):
        try:
            r = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if r.get("spec") == spec_rel and r.get("week_start", "") < week.start.isoformat():
            out.append(r)
    return sorted(out, key=lambda r: r["week_start"])


def score_pooled(pool, agg, earlier, first_week, week_start):
    """A pooled prediction adds k and n over every week from the first one. It gets its verdict in the first week
    where the total n reaches reach_n, and only if no week is missing or still waiting for its numbers."""
    for r in earlier:
        v = (r.get("pooled") or {}).get(pool["id"], {})
        if v.get("verdict") in FINAL:
            return {"verdict": "scored earlier", "shown": f"see the week of {r['week_start']}"}
    weeks = [r["week_start"] for r in earlier] + [week_start]
    d, want = W.date.fromisoformat(first_week), []
    while d.isoformat() <= week_start:
        want.append(d.isoformat())
        d += timedelta(days=7)
    aggs = [r["aggregates"] for r in earlier] + [agg]
    if weeks != want or any(pool["k"] not in a or pool["n"] not in a for a in aggs):
        return {"verdict": "deferred", "shown": "an earlier week is not scored yet", "waiting": True}
    k, n = sum(a[pool["k"]] for a in aggs), sum(a[pool["n"]] for a in aggs)
    if n < pool["reach_n"]:
        return {"verdict": "deferred", "shown": f"{k}/{n} so far; scored when the total reaches {pool['reach_n']}"}
    v, shown = score_part({"k": "k", "n": "n", "min": pool.get("min"), "max": pool.get("max")}, {"k": k, "n": n})
    return {"verdict": v, "shown": shown + f", weeks {want[0]} to {want[-1]}"}


# ---------------------------------------------------------------------------------------------------------------
# The results document
# ---------------------------------------------------------------------------------------------------------------
def render(res, spec):
    a = res["aggregates"]
    P = res["predictions"]
    final = [p for p in P.values() if p["verdict"] in FINAL]
    count = lambda v: sum(p["verdict"] == v for p in P.values())
    head = f"**Score: {count('hit')} of {len(final)} scored predictions hit**"
    extra = [f"{count(v)} {v}" for v in ("partial", "miss", "unscorable", "deferred") if count(v)]
    L = [f"# {spec['name']}, week of {res['week']}: results" if "{week}" in spec.get("results", "") else f"# {spec['name']}: results",
         "",
         f"Scores `{spec['document']}` (committed as `{res['document_commit'][:7]}` before this week's shortlist was "
         f"built or any history pulled). Written by `scripts/weekly_botcheck/score_week.py`; last run "
         f"{res['scored_at']}. Aggregates only; usernames stay private.",
         "", head + (" (" + ", ".join(extra) + ")." if extra else "."), "",
         "## How it ran", "",
         f"- Week: {res['week']} (Eastern days). {a['authors_week']:,} distinct authors.",
         f"- Known bots: Bot Bouncer \"banned\" listings created before {a['known_cutoff']}; "
         f"{a['known_active']} of them active this week.",
         f"- Groups scored: shortlist {a['shortlist_n']}, random controls {a['control_n']}, known bots "
         f"{a['known_bot_n']}. Not scored (no finished history or no items): "
         f"{a['shortlist_not_scored'] + a['control_not_scored'] + a['known_bot_not_scored']}.",
         "- Scoring ran twice and the two runs matched.", "",
         "## Results", "",
         "| Group | n | Strict line (1%) | Strict + solicitation (gate) | 2% line | 5% line |", "|---|---|---|---|---|---|"]

    def row(name, g, n_key=None):
        n = a[n_key or f"{g}_n"]
        cell = lambda k: (f"{a[f'{g}_{k}']} ({pct(a[f'{g}_{k}'] / n)}, " + "-".join(pct(x) for x in W.wilson(a[f"{g}_{k}"], n)) + ")") if n else "0"
        return f"| {name} | {n} | {cell('strict')} | {cell('gate')} | {cell('line2')} | {cell('line5')} |"
    L += [row(f"Known bots (listed before {a['known_cutoff']})", "known_bot"), row("Random controls", "control"),
          row("Shortlist", "shortlist")]
    if "later_n" in a:
        n = a["later_n"]
        f = lambda k: f"{a[k]} ({pct(a[k] / n)})" if n else "0"
        L.append(f"| Later bots (first listed in the week) | {n} | {f('later_strict')} | {f('later_gate')} | n/a | {f('later_line5')} |")
    L += ["", "Intervals are 95% Wilson.",
          f"Known bots by account age: {a['known_aged_n']} a year or older ({a['known_aged_strict']} at the strict "
          f"line), {a['known_young_n']} younger ({a['known_young_strict']} at the strict line); median age "
          f"{a['known_median_age_years']} years (flagged at the strict line: {a['known_median_age_years_flagged']}, "
          f"not flagged: {a['known_median_age_years_unflagged']})."]
    if "later_active" in a:
        L.append(f"Later bots: {a['later_active']} active in the week; {a['later_in_shortlist']} were in the "
                 f"shortlist and {a['later_in_control']} in the controls.")
    L += ["", "## Predictions", "", "| # | Prediction | Result |", "|---|---|---|"]
    for p in spec["predictions"]:
        r = P[p["id"]]
        L.append(f"| {p['id']} | {p['text']} | **{r['verdict'].capitalize()}** ({r['shown']}) |")
    for p in spec.get("pooled", []):
        r = res["pooled"][p["id"]]
        L.append(f"| {p['id']} | {p['text']} | **{r['verdict'].capitalize()}** ({r['shown']}) |")
    if res.get("deferred_note"):
        L += ["", "## Deferred", "", f"Not scored yet: {res['deferred_note']}. This file is written again, with the "
              "verdicts above unchanged, when those numbers can be read."]
    L += ["", "## Review queue", "",
          f"{a['review_n']} shortlisted account(s) passed the gate with no Bot Bouncer listing that could be read. "
          f"{a['review_held_for_forward_test_2']} of them are in the second forward test's draw and are held back "
          "until that test's window closes. The rest are in a private review file for the owner. Nothing was "
          "submitted or published; they are leads only.", ""]
    return "\n".join(L)


def score(week, spec_rel, repo=None, guard=None, pull=None, now_text=None, finalize=False, bb_pull=None):
    repo = repo or C.REPO
    spec_rel = spec_rel.replace("\\", "/")
    if "score" not in week.state():
        return None, "part 1 (run_week.py) has not finished for this week"
    guard = guard or W.Guard(repo=repo, cohort=W.read_cohort(week.data))
    if guard.is_closed("forward test 1"):
        raise W.Locked("nothing runs before the first forward test is scored")
    man = json.load(open(week.path("manifest.json"), encoding="utf-8"))
    if man["spec"] != spec_rel or man["spec_sha256"] != W.sha256_file(os.path.join(repo, spec_rel)):
        sys.exit("this week was run against a different spec; it is scored against the predictions it started with")
    spec = json.load(open(os.path.join(repo, spec_rel), encoding="utf-8"))
    agg = json.load(open(week.path("aggregates.json"), encoding="utf-8"))
    out_json = week.path("public", "result.json")
    try:
        old = json.load(open(out_json, encoding="utf-8"))
    except (OSError, ValueError):
        old = {}
    note = ""
    if "later_n" in old.get("aggregates", {}):
        agg.update({k: v for k, v in old["aggregates"].items() if k.startswith("later_")})
    else:
        guard.need_cohort()
        M = json.load(open(os.path.join(repo, "site", "public", "lookup", "model.json"), encoding="utf-8"))
        later, note = later_part(week, guard, M, pull, finalize, bb_pull)
        if later:
            agg.update(later)
    stamp = now_text or time.strftime("%Y-%m-%d %H:%M")
    preds, kept = {}, 0
    for p in spec["predictions"]:
        was = old.get("predictions", {}).get(p["id"])
        if was and was["verdict"] in FINAL:
            preds[p["id"]] = was                       # written once, never changed
            kept += 1
            continue
        v, shown = score_prediction(p, agg)
        preds[p["id"]] = {"verdict": v, "shown": shown, "scored_at": stamp if v in FINAL else None}
    res = {"week": week.label, "week_start": week.start.isoformat(), "spec": spec_rel, "spec_sha256": man["spec_sha256"],
           "document_commit": man["document_commit"], "scored_at": stamp, "aggregates": agg, "predictions": preds,
           "deferred_note": note if any(p["verdict"] == "deferred" for p in preds.values()) else ""}
    if spec.get("pooled"):
        earlier = earlier_results(week, spec_rel)
        res["pooled"] = {}
        for pool in spec["pooled"]:
            was = old.get("pooled", {}).get(pool["id"])
            res["pooled"][pool["id"]] = was if was and was["verdict"] in FINAL else \
                score_pooled(pool, agg, earlier, spec["weeks"]["from"], week.start.isoformat())
    os.makedirs(week.path("public"), exist_ok=True)
    json.dump(res, open(out_json, "w", encoding="utf-8"), indent=1)
    name = os.path.basename(spec["results"].replace("{week}", week.start.isoformat()))
    with open(week.path("public", name), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(render(res, spec))
    week.mark("results", file=name, deferred=sum(p["verdict"] == "deferred" for p in preds.values())
              + sum(bool(p.get("waiting")) for p in res.get("pooled", {}).values()))
    return res, note


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("week", help="the week's Tuesday, YYYY-MM-DD")
    ap.add_argument("--spec", default="docs/weekly-botcheck-predictions.json")
    ap.add_argument("--finalize", action="store_true",
                    help="score the later bots even if a few of their histories never finished")
    a = ap.parse_args()
    week = W.Week(a.week)
    try:
        res, note = score(week, a.spec, finalize=a.finalize)
    except W.Locked as e:
        print(f"refused: {e}")
        return 3
    if res is None:
        print(note)
        return 2
    c = {v: sum(p["verdict"] == v for p in res["predictions"].values()) for v in FINAL + ("deferred",)}
    print(f"week {a.week}: " + ", ".join(f"{n} {v}" for v, n in c.items() if n) + (f". Deferred: {note}" if note else ""))
    print("results in", week.path("public"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
