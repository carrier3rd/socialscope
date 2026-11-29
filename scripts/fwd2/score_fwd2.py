#!/usr/bin/env python3
"""Second forward test, Dec 1 step: fix the cohort and freeze its scores.

Run after exclude_listed.py. No refitting, no Bot Bouncer data read here.

Cohort: the first 2,000 accounts of the draw, in draw order, that
  - are not in listed_before_dec1_private.txt,
  - have a finished history pull, and
  - have at least one item before the data cutoff (Nov 28, 2026 00:00 ET).
Score: the frozen v7.1 full model exactly as the public lookup runs it (socialscope/lookup_core.analyze with
site/public/lookup/model.json, whose sha256 is checked first), on the account's items before the data cutoff,
anchored at its last such item. Flags: score at or above the model's strict (1%), 2% and 5% lines; gate = strict
line and a solicitation sign.

Writes to <out_dir> (default <data>/forward_test_2/frozen):
  scores_frozen.csv     hashed accounts only (project salt), sorted by account, "\n" line ends, UTF-8
  cohort_private.txt    the cohort's usernames in draw order (private; needed to join outcomes on Jan 1)
  freeze_summary.json   counts, thresholds, model and input sha256, Python version
and prints the sha256 of scores_frozen.csv. Prints no username.

Usage: python -I scripts/fwd2/score_fwd2.py [--out DIR] [--users FILE --hist DIR --no-exclusion-file (tests only)]
"""
import argparse, csv, json, os, platform, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fwd2 as F
C = F.C
from socialscope import lookup_core as LC  # noqa: E402

COLS = ["account", "score", "strict", "line2", "line5", "solicit_handle", "solicit_broad", "gate", "n_items", "age_days"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(F.DIR, "frozen"))
    ap.add_argument("--users", default=F.USERS)
    ap.add_argument("--hist", default=F.HIST)
    ap.add_argument("--name", default="fwd2")
    ap.add_argument("--no-exclusion-file", action="store_true", help="tests on other data only")
    a = ap.parse_args()
    assert F.sha256_file(F.MODEL) == F.MODEL_SHA256, "site/public/lookup/model.json is not the frozen model"
    M = json.load(open(F.MODEL))
    th = M["thresholds"]
    users = [l.strip() for l in open(a.users, encoding="utf-8") if l.strip()]
    if a.no_exclusion_file:
        excluded = set()
    else:
        if not os.path.exists(F.EXCLUDED):
            sys.exit("listed_before_dec1_private.txt is missing: run exclude_listed.py first")
        excluded = {l.strip().lower() for l in open(F.EXCLUDED, encoding="utf-8") if l.strip()}
    paths = {k: os.path.join(a.hist, f"{a.name}_{k}") for k in ("posts.zip", "comments.zip", "oldest.json")}
    oldest = json.load(open(paths["oldest.json"]))
    parts = os.path.join(a.hist, "_parts")
    done = lambda u: u in oldest and all(os.path.exists(os.path.join(parts, f"{u}_{k}.jsonl.done")) for k in ("posts", "comments"))
    wanted = set(users)
    by, late = {}, 0
    for k in ("posts.zip", "comments.zip"):
        for r in C.iter_jsonl(paths[k]):
            u = r.get("author")
            if u in wanted:
                if float(r.get("created_utc") or 0) >= F.DATA_CUTOFF:
                    late += 1
                    continue
                by.setdefault(u, []).append(r)
    counts = {"drawn": len(users), "listed_before_dec1": 0, "pull_not_finished": 0, "no_items": 0,
              "items_at_or_after_cutoff_dropped": late}
    rows, cohort = [], []
    for u in users:
        if len(cohort) >= F.N_COHORT:
            break
        if u.lower() in excluded:
            counts["listed_before_dec1"] += 1
            continue
        if not a.no_exclusion_file and not done(u):
            counts["pull_not_finished"] += 1
            continue
        R = LC.analyze(u, by.get(u, []), oldest.get(u), M)
        if "error" in R:
            counts["no_items"] += 1
            continue
        p = R["score"]
        sh, sb = int(R["solicit_handle"]), int(R["solicit_broad"])
        rows.append({"account": C.H(u), "score": f"{p:.6f}", "strict": int(p >= th["1%"]), "line2": int(p >= th["2%"]),
                     "line5": int(p >= th["5%"]), "solicit_handle": sh, "solicit_broad": sb,
                     "gate": int(p >= th["1%"] and bool(sh or sb)), "n_items": R["n_items"],
                     "age_days": f"{R['age_days']:.1f}" if R["age_days"] is not None else ""})
        cohort.append(u)
        if len(cohort) % 100 == 0:
            print(f"scored {len(cohort)}", flush=True)
    os.makedirs(a.out, exist_ok=True)
    sf = os.path.join(a.out, "scores_frozen.csv")
    with open(sf, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: r["account"]))
    with open(os.path.join(a.out, "cohort_private.txt"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(cohort) + "\n")
    assert len({r["account"] for r in rows}) == len(rows), "two accounts share a hash"
    counts.update(cohort=len(rows), drawn_accounts_looked_at=counts["listed_before_dec1"] + counts["pull_not_finished"]
                  + counts["no_items"] + len(rows),
                  flagged_strict=sum(r["strict"] for r in rows), flagged_line2=sum(r["line2"] for r in rows),
                  flagged_line5=sum(r["line5"] for r in rows), gate=sum(r["gate"] for r in rows),
                  thresholds=th, model_tag=M.get("tag"), model_json_sha256=F.MODEL_SHA256,
                  inputs={os.path.basename(p): F.sha256_file(p) for p in paths.values()},
                  users_list_sha256=F.sha256_file(a.users), python=platform.python_version(),
                  scores_frozen_sha256=F.sha256_file(sf),
                  cohort_private_sha256=F.sha256_file(os.path.join(a.out, "cohort_private.txt")))
    json.dump(counts, open(os.path.join(a.out, "freeze_summary.json"), "w"), indent=1)
    print(json.dumps(counts, indent=1))
    print("sha256", counts["scores_frozen_sha256"])


if __name__ == "__main__":
    main()
