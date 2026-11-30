#!/usr/bin/env python3
"""Weekly bot check, part 1: run the frozen steps for one panel week. Written Nov 30, 2026.

  python -I scripts/weekly_botcheck/run_week.py 2026-11-24 --spec docs/weekly-botcheck-predictions.json
  python -I scripts/weekly_botcheck/run_week.py 2026-11-17 --spec docs/nov17-botcheck-predictions.json

The steps are the Nov 10 check's (docs/nov10-botcheck-predictions.md), in this order, each done once and recorded in
<data>/weekly_botcheck/<week>/state.json, so a rerun continues where the last run stopped:

  1 completeness  the week's pull is whole (completeness.py); otherwise stop
  2 known         known bots = accounts with a Bot Bouncer "banned" listing created before the week (Guard decides
                  which listings may be read, and the cutoff when some are locked)
  3 shortlist     screen.shortlist with its defaults (300 by rule strength, 300 random controls, seed 7), plus
                  every known bot active that week
  4 histories     each account's history, newest first, up to 1,000 posts and 1,000 comments, ending with the week
  5 score         the frozen v7.1 model as the public lookup runs it, scored twice and compared; flags at the
                  strict, 2% and 5% lines; the gate; the review queue

It refuses to start unless the predictions it will be scored against are committed: the spec file (a JSON twin of
the predictions document, see score_week.py) and the document it names must both be in git with no uncommitted
change, and the spec must cover this week. It also refuses while the first forward test's lock is closed.

Private outputs (usernames; never committed): known_private.txt, listed_private.txt, authors_private.txt,
shortlist/, histories/, scored_private.csv, review_candidates_private.csv, held_fwd2_private.csv.
Counts only: completeness.json, aggregates.json, manifest.json. stdout carries counts only.
"""
import argparse, csv, json, os, platform, statistics, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wbc as W
import completeness
C = W.C
from socialscope import arctic, screen  # noqa: E402
from socialscope import lookup_core as LC  # noqa: E402

GROUPS = ("known_bot", "control", "shortlist")
COLS = ["account", "username", "group", "reasons", "status", "n_items", "score", "rating", "strict", "line2", "line5",
        "sh", "sb", "gate", "last_item", "age_days"]
AGED_DAYS = 365


def say(msg):
    print(time.strftime("%Y-%m-%d %H:%M:%S ") + msg, flush=True)


# ---------------------------------------------------------------------------------------------------------------
# The spec: the committed predictions this week will be scored against
# ---------------------------------------------------------------------------------------------------------------
def load_spec(repo, rel, week, committed=None):
    """Read the spec and check it is committed, covers this week, and that its document is committed too."""
    committed = committed or (lambda r: W.git_committed(repo, r))
    path = os.path.join(repo, rel)
    if not os.path.exists(path):
        sys.exit(f"{rel} does not exist: the predictions must be written and committed before a week is run")
    spec = json.load(open(path, encoding="utf-8"))
    doc = spec.get("document")
    for f in (rel, doc):
        if not f or not committed(f):
            sys.exit(f"{f} is not committed (or has uncommitted changes): commit the predictions before running")
    weeks = spec.get("weeks") or {}
    day = week.start.isoformat()
    if not (weeks.get("only") == day or ("from" in weeks and day >= weeks["from"])):
        sys.exit(f"{rel} does not cover the week of {day}")
    return spec


# ---------------------------------------------------------------------------------------------------------------
# Steps
# ---------------------------------------------------------------------------------------------------------------
def step_known(week, guard, files):
    """Known bots and every listed account, from the listings the guard lets through."""
    cutoff = guard.known_cutoff(week.t0)
    cutoff_day = W.et_day(cutoff)
    files = guard.readable(files)                    # locked pulls are left unopened
    missing = W.bb_missing_days(files, W.date.fromisoformat(cutoff_day))
    _, newest = W.bb_days(files)
    if missing:
        sys.exit(f"no readable Bot Bouncer pull covers {len(missing)} day(s) before {cutoff_day}: {', '.join(missing[:10])}")
    if not W.bb_whole_before(files, cutoff):
        sys.exit(f"no readable Bot Bouncer pull made on or after {cutoff_day} covers the day before it; that day "
                 "may be cut short")
    first, first_banned = W.listing_table(guard, files)
    known = sorted(u for u, t in first_banned.items() if t < cutoff)
    with open(week.path("known_private.txt"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(known) + ("\n" if known else ""))
    with open(week.path("listed_private.txt"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(sorted(first)) + ("\n" if first else ""))
    info = {"known_cutoff": cutoff_day, "known_cutoff_is_week_start": cutoff == week.t0, "known_listed": len(known),
            "bb_files": len(files), "bb_newest_day": newest.isoformat(),
            "locks_closed": [l.name for l in guard.closed()]}
    week.mark("known", **info)
    return info


def read_names(path):
    return [l.strip() for l in open(path, encoding="utf-8") if l.strip()]


def step_shortlist(week):
    """screen.shortlist, defaults, with the known list of step 2 and the memory-light loader."""
    known = set(read_names(week.path("known_private.txt")))
    old = screen._known, screen.load_reddit
    screen._known = lambda known_bots, known_before: known        # one list, one cutoff, for both steps
    screen.load_reddit = W.slim_load_reddit
    out = week.path("shortlist")
    try:
        real = sys.stdout
        with open(week.path("shortlist_log.txt"), "w", encoding="utf-8") as fh:
            sys.stdout = fh                                       # its summary holds counts only; kept with the run
            try:
                screen.shortlist(week.zips(), out_dir=out, known_bots="step 2", known_before=None)
            finally:
                sys.stdout = real
    finally:
        screen._known, screen.load_reddit = old
    groups = list(csv.DictReader(open(os.path.join(out, "groups.csv"), encoding="utf-8")))
    n = {g: sum(r["group"] == g for r in groups) for g in GROUPS}
    week.mark("shortlist", groups_sha256=W.sha256_file(os.path.join(out, "groups.csv")), **n)
    return n


def _finished(hist, name, u, old):
    return u in old and all(os.path.exists(os.path.join(hist, "_parts", f"{u}_{k}.jsonl.done")) for k in W.KINDS)


def _oldest(hist, name):
    try:
        return json.load(open(os.path.join(hist, f"{name}_oldest.json")))
    except (OSError, ValueError):
        return {}


def pull_histories(week, users, hist, name, pull=None):
    """Pull until every account is finished, a stop is asked for, or three passes in a row finish nobody new.
    Returns the number of accounts still unfinished. `pull` is arctic.pull_user_histories (tests pass a fake)."""
    pull = pull or arctic.pull_user_histories
    os.makedirs(hist, exist_ok=True)
    end = week.end.isoformat()                       # Eastern, exclusive: the history ends with the week
    idle = 0
    while idle < 3 and not arctic.stop_reason():
        old = _oldest(hist, name)
        todo = [u for u in users if not _finished(hist, name, u, old)]
        if not todo:
            break
        with open(os.path.join(hist, "pull_log.txt"), "a", encoding="utf-8") as fh:
            real, sys.stdout = sys.stdout, fh        # the pull's progress lines name accounts: private log
            try:
                for i in range(0, len(todo), 20):
                    if arctic.stop_reason():
                        break
                    pull(todo[i:i + 20], end=end, max_items=1000, out_dir=hist, name=name, oldest=True)
            finally:
                sys.stdout = real
        old = _oldest(hist, name)
        left = sum(1 for u in users if not _finished(hist, name, u, old))
        idle = idle + 1 if left == len(todo) else 0
        say(f"histories ({name}): {len(users) - left}/{len(users)} accounts finished")
    old = _oldest(hist, name)
    left = sum(1 for u in users if not _finished(hist, name, u, old))
    if not left and users:
        # every batch call rewrote <name>_posts.zip / _comments.zip with only its own 20 accounts; with everyone
        # finished this call pulls nothing and only writes the full zips (scoring reads _parts either way)
        with open(os.path.join(hist, "pull_log.txt"), "a", encoding="utf-8") as fh:
            real, sys.stdout = sys.stdout, fh
            try:
                pull(users, end=end, max_items=1000, out_dir=hist, name=name, oldest=True)
            finally:
                sys.stdout = real
    return left


def read_parts(hist, u):
    """One account's pulled records, posts file then comments file (the order the Nov 10 scorer read them in)."""
    out = []
    for k in W.KINDS:
        p = os.path.join(hist, "_parts", f"{u}_{k}.jsonl")
        if not os.path.exists(p):
            continue
        with open(p, "rb") as fh:
            for line in fh:
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return out


def score_rows(accounts, hist, name, M):
    """One row per (username, group, reasons): the lookup's analyze(), anchored at the account's last item."""
    th = M["thresholds"]
    oldest = _oldest(hist, name)
    rows = []
    for u, group, reasons in accounts:
        row = {"account": C.H(u), "username": u, "group": group, "reasons": reasons}
        if not _finished(hist, name, u, oldest):
            row.update(status="pull not finished")
            rows.append(row)
            continue
        R = LC.analyze(u, read_parts(hist, u), oldest.get(u), M)
        if "error" in R:
            row.update(status=R["error"])
        else:
            p = R["score"]
            sol = bool(R["solicit_handle"] or R["solicit_broad"])
            row.update(status="ok", n_items=R["n_items"], score=round(p, 6), rating=R["rating_text"],
                       strict=int(p >= th["1%"]), line2=int(p >= th["2%"]), line5=int(p >= th["5%"]),
                       sh=int(R["solicit_handle"]), sb=int(R["solicit_broad"]), gate=int(p >= th["1%"] and sol),
                       last_item=int(R["last_item"]),
                       age_days=round(R["age_days"], 1) if R["age_days"] is not None else "")
        rows.append(row)
    return rows


def write_rows(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def _median_years(rows):
    ages = [float(r["age_days"]) for r in rows if r.get("age_days") not in ("", None)]
    return round(statistics.median(ages) / 365.25, 2) if ages else None


def aggregate(rows, authors, known, listed, cohort, hold):
    """Counts only. `known`, `listed`, `cohort`: sets of lower-cased names; `authors`: the week's lower-cased names.
    Returns (aggregates, review rows, rows held for the second forward test)."""
    ok = [r for r in rows if r["status"] == "ok"]
    grp = lambda g: [r for r in ok if r["group"] == g]
    out = {"authors_week": len(authors), "known_active": len(known & authors)}
    out["known_per_10k"] = round(1e4 * out["known_active"] / len(authors), 3) if authors else None
    for g in GROUPS:
        rs = grp(g)
        out[f"{g}_n"] = len(rs)
        out[f"{g}_not_scored"] = sum(1 for r in rows if r["group"] == g and r["status"] != "ok")
        for key in ("strict", "gate", "line2", "line5"):
            out[f"{g}_{key}"] = sum(r[key] for r in rs)
    c, s = out["control_strict"], out["shortlist_strict"]
    out["ratio_shortlist_control_strict"] = (round((s / out["shortlist_n"]) / (c / out["control_n"]), 4)
                                             if c and out["shortlist_n"] else None)
    # known bots by account age at the last item (the Nov 10 results' lead, now measured on purpose)
    kb = [r for r in grp("known_bot") if r.get("age_days") not in ("", None)]
    aged = [r for r in kb if float(r["age_days"]) >= AGED_DAYS]
    young = [r for r in kb if float(r["age_days"]) < AGED_DAYS]
    out.update(known_with_age_n=len(kb), known_aged_n=len(aged), known_aged_strict=sum(r["strict"] for r in aged),
               known_young_n=len(young), known_young_strict=sum(r["strict"] for r in young),
               known_median_age_years=_median_years(kb),
               known_median_age_years_flagged=_median_years([r for r in kb if r["strict"]]),
               known_median_age_years_unflagged=_median_years([r for r in kb if not r["strict"]]))
    a, b = out["known_median_age_years_flagged"], out["known_median_age_years_unflagged"]
    out["known_flagged_older"] = None if a is None or b is None else int(a > b)
    review = [r for r in grp("shortlist") if r["gate"] and r["username"].lower() not in listed]
    held = [r for r in review if hold and r["username"].lower() in cohort]
    out["review_n"] = len(review)
    out["review_held_for_forward_test_2"] = len(held)
    return out, [r for r in review if r not in held], held


def step_score(week, guard, M):
    groups = list(csv.DictReader(open(week.path("shortlist", "groups.csv"), encoding="utf-8")))
    accounts = [(r["username"], r["group"], r.get("reasons", "")) for r in groups]
    hist = week.path("histories")
    rows = score_rows(accounts, hist, "week", M)
    again = score_rows(accounts, hist, "week", M)           # scored twice, as on Nov 10: a check against bad hardware
    if rows != again:
        sys.exit("the two scoring runs differ; nothing written")
    write_rows(week.path("scored_private.csv"), rows)
    authors = W.week_authors(week)
    with open(week.path("authors_private.txt"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(authors[k] for k in sorted(authors)) + "\n")
    known = set(read_names(week.path("known_private.txt")))
    listed = set(read_names(week.path("listed_private.txt")))
    cohort = guard.need_cohort()
    hold = guard.now < W.ts(W.FWD2_HOLD_UNTIL)
    agg, review, held = aggregate(rows, set(authors), known, listed, cohort, hold)
    write_rows(week.path("review_candidates_private.csv"), review)
    write_rows(week.path("held_fwd2_private.csv"), held)
    agg["week"] = week.label
    agg["known_cutoff"] = week.state()["known"]["known_cutoff"]
    json.dump(agg, open(week.path("aggregates.json"), "w", encoding="utf-8"), indent=1)
    week.mark("score", scored_sha256=W.sha256_file(week.path("scored_private.csv")), accounts=len(rows))
    return agg


# ---------------------------------------------------------------------------------------------------------------
def run(week, spec_rel, repo=None, guard=None, pull=None, committed=None, finalize=False):
    """Do every step that is not done yet. Returns "done", or "stopped: <why>" when the histories are not all in."""
    repo = repo or C.REPO
    spec_rel = spec_rel.replace("\\", "/")           # one spelling, whichever slash the command line used
    guard = guard or W.Guard(repo=repo, cohort=W.read_cohort(week.data))
    if guard.is_closed("forward test 1"):
        raise W.Locked("nothing runs before the first forward test is scored. "
                       + guard.why([l for l in guard.closed() if l.name == "forward test 1"][0]))
    spec = load_spec(repo, spec_rel, week, committed)
    guard.need_cohort()
    model = os.path.join(repo, "site", "public", "lookup", "model.json")
    if W.sha256_file(model) != spec.get("model_sha256", W.MODEL_SHA256):
        sys.exit("site/public/lookup/model.json is not the model the predictions name")
    M = json.load(open(model, encoding="utf-8"))
    os.makedirs(week.work, exist_ok=True)
    st = week.state()
    if "manifest" not in st:
        man = {"week": week.label, "spec": spec_rel, "spec_sha256": W.sha256_file(os.path.join(repo, spec_rel)),
               "spec_commit": W.git_commit_of(repo, spec_rel), "document": spec["document"],
               "document_sha256": W.sha256_file(os.path.join(repo, spec["document"])),
               "document_commit": W.git_commit_of(repo, spec["document"]),
               "model_json_sha256": W.sha256_file(model), "python": platform.python_version(),
               "started": time.strftime("%Y-%m-%d %H:%M:%S")}
        json.dump(man, open(week.path("manifest.json"), "w", encoding="utf-8"), indent=1)
        week.mark("manifest", spec_sha256=man["spec_sha256"])
    else:
        man = json.load(open(week.path("manifest.json"), encoding="utf-8"))
        if man["spec_sha256"] != W.sha256_file(os.path.join(repo, spec_rel)):
            sys.exit("the spec changed after this week's run started; a week is scored against the predictions it "
                     "started with")
    if "completeness" not in st:
        comp = completeness.check(week)
        json.dump(comp, open(week.path("completeness.json"), "w", encoding="utf-8"), indent=1)
        if not comp["ok"]:
            say(f"the pull of {week.label} is not complete: {comp['zips']}/{comp['zips_expected']} zips, "
                f"{comp['unfinished_jsonl']} unfinished, {len(comp['failed_crc'])} failed CRC")
            return "stopped: the week's pull is not complete"
        week.mark("completeness", posts=comp["kinds"]["posts"]["records"], comments=comp["kinds"]["comments"]["records"])
        say(f"completeness ok: {comp['kinds']['posts']['records']:,} posts, {comp['kinds']['comments']['records']:,} comments")
    if "known" not in st:
        info = step_known(week, guard, W.bb_files(week.data))
        say(f"known bots listed before {info['known_cutoff']}: {info['known_listed']:,}")
    if "shortlist" not in st:
        n = step_shortlist(week)
        say(f"groups: shortlist {n['shortlist']}, control {n['control']}, known bots active {n['known_bot']}")
    if "histories" not in st:
        users = read_names(week.path("shortlist", "users_to_pull.txt"))
        left = pull_histories(week, users, week.path("histories"), "week", pull)
        if left and not finalize:
            return f"stopped: {left} of {len(users)} histories not finished ({arctic.stop_reason() or 'pulls failed; rerun'})"
        week.mark("histories", accounts=len(users), not_finished=left)
    if "score" not in st:
        agg = step_score(week, guard, M)
        say("scored: " + ", ".join(f"{g} {agg[g + '_strict']}/{agg[g + '_n']} at the strict line" for g in GROUPS)
            + f"; review queue {agg['review_n']} ({agg['review_held_for_forward_test_2']} held)")
    return "done"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("week", help="the week's Tuesday, YYYY-MM-DD")
    ap.add_argument("--spec", default="docs/weekly-botcheck-predictions.json")
    ap.add_argument("--finalize", action="store_true",
                    help="score even if a few histories never finished (they are counted as not scored)")
    ap.add_argument("--budget-minutes", type=float, default=None)
    a = ap.parse_args()
    if a.budget_minutes and "RUNGUARD_DEADLINE" not in os.environ:
        os.environ["RUNGUARD_DEADLINE"] = str(time.time() + a.budget_minutes * 60)
    try:
        res = run(W.Week(a.week), a.spec, finalize=a.finalize)
    except W.Locked as e:
        say(f"refused: {e}")
        return 3
    say(f"week {a.week}: {res}")
    return 0 if res == "done" else 2


if __name__ == "__main__":
    sys.exit(main())
