#!/usr/bin/env python3
"""First forward test, Dec 1, 2026: score it exactly as docs/forward-test-deviation-2026-11-28.md fixes it.

Written Nov 30, 2026 (Dec 1 rehearsal, on dummy data only; no Bot Bouncer listing dated Nov 3 or later was read to
write it). It adds no rule: every number and verdict rule below is copied from that file and from
docs/forward-test-predictions.md. If a check fails it stops and says why; it never picks a way around it.

  - Cohort: the 2,000 names of users_to_pull_fwd.txt (sha256 checked). Account id = "acct_" + sha256(salt + name)[:10]
    with the project salt (scripts/repull_run/common.py H), where name is the author's spelling in the Nov 2 history
    records (fwd_posts.zip / fwd_comments.zip, sha256 checked), as archive/scripts/fwd_recovery/score_fwd.py hashed
    it. The list itself is lowercase, so hashing the list's names joins only the all-lowercase accounts (656 of
    2,000, found in the Nov 30 rehearsal; forward-test-recovery-locations.md says "as written in that list", which
    is wrong for mixed-case names).
  - Scores: scores_rebuilt_2026-11-28.csv (sha256 checked). Every cohort id must be in it, and it must flag 42
    (flag_1pct) and 92 (flag_5pct), as recorded; version B is the 22 and 108 highest scores, with no tie at rank
    22, 42, 92 or 108.
  - Outcome: listings created from Nov 3 00:00 ET up to, not including, Dec 1 00:00 ET (EST, UTC-5). Listings at or
    after Dec 1 00:00 ET are the second test's outcomes: counted as ignored, their usernames are not read. Latest
    listing per account inside the window (scripts/bb_inventory.py build_inventory); banned = flair "banned". Other
    flairs are counted separately. The files must have a listing on every day Nov 3-30.

Writes to --out (default <data>/forward_test_1_dec1/):
  fwd1_summary.json              counts and verdicts only, plus every input's sha256
  fwd1_results_draft.md          the text for docs/forward-test-results.md (counts only, no username)
  fwd1_outcomes_private.csv      private: per cohort account, its outcome and flags (usernames)
  fwd1_handcheck_private.txt     private: prediction 5's read list (flagged under A, not banned), sorted by name,
                                 no score or rank, for a blind read
  fwd1_handcheck_key_private.csv private: which of those are in version B's 22 (not for the reader)
Prints counts only.

Usage:
  python -I -X utf8 scripts/fwd1/score_fwd1.py --join-check        (reads no listing: checks hashes and the join)
  python -I -X utf8 scripts/fwd1/score_fwd1.py <BotBouncer posts zip or jsonl> [more ...] [--out DIR]
Rehearsal on other data: --cohort FILE --scores FILE --cohort-sha256 HEX --scores-sha256 HEX.
"""
import argparse, csv, hashlib, json, math, os, sys, time
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "repull_run"))
import common as C  # noqa: E402  (also puts the repo on sys.path)
sys.path.insert(0, os.path.dirname(HERE))
import bb_inventory as bi  # noqa: E402

ET = timezone(timedelta(hours=-5))                                   # EST: DST ended Nov 1, 2026
WIN_START = datetime(2026, 11, 3, tzinfo=ET).timestamp()             # 1793682000
WIN_END = datetime(2026, 12, 1, tzinfo=ET).timestamp()               # 1796101200, exclusive
COHORT = os.path.join(C.DATA, "users_to_pull_fwd.txt")
COHORT_SHA256 = "4e0d75129fa8c3d5c5d41cb463221c2556941f84349f8032027c145e1065f1d7"
SCORES = os.path.join(C.DATA, "forward_test_recovery_2026-11-28", "scores_rebuilt_2026-11-28.csv")
SCORES_SHA256 = "bcaa5bb6d69557ae15ac6e24e67d35cac51b08f60bfc3ecec5567709261775c5"
HIST = os.path.join(C.DATA, "forward_test_1_inputs")                 # the Nov 2 history zips (copied from the PC)
POSTS_SHA256 = "d97d0c00ac24d2e2414a0bf97ab2dd77d628afaf138461d6806cefd9013463b1"
COMMENTS_SHA256 = "9dfb715c896cef4285a4f35c509ffe408e5ac015617feec1bbef19d085b547ce"
CUTOFF = 1793682000.0                                                # score_fwd.py kept items with created_utc <= this
N_COHORT, A1, A5, B1, B5 = 2000, 42, 92, 22, 108
P1_LO, P1_HI = 10, 60                                                # prediction 1: 0.5-3% of 2,000
P2_RATIO = 10                                                        # prediction 2: 10x or more
P3_LO, P3_HI, P3_MIN = 0.35, 0.65, 5                                 # prediction 3: 35-65%, judged from 5 banned
P5_SHARE = 1 / 3                                                     # prediction 5: at least a third
DEV = "Deviation (rebuilt Nov 28, not the frozen scores):"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def wilson(k, n, z=1.959964):
    """95% Wilson score interval for k of n, or None when n == 0."""
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def pct(x):
    return f"{100 * x:.1f}%"


def rate_text(k, n):
    w = wilson(k, n)
    return f"{k}/{n} = {pct(k / n)} (95% CI {pct(w[0])}-{pct(w[1])})" if n else f"{k}/0"


def verdict_p1(n_banned):
    return "hit" if P1_LO <= n_banned <= P1_HI else "miss"


def verdict_p2(fb, fn, ub, un):
    """(verdict, ratio or None). Rules from the deviation file, in this order: nobody banned -> unscorable; no
    flagged account banned -> missed; no unflagged account banned -> unbounded, held; else held if ratio >= 10."""
    if fb + ub == 0:
        return "unscorable (nobody in the cohort banned)", None
    if fb == 0:
        return "missed", 0.0
    if ub == 0:
        return "held (ratio unbounded: no unflagged account banned)", math.inf
    r = (fb / fn) / (ub / un)
    return ("held" if r >= P2_RATIO else "missed"), r


def verdict_p3(k, n):
    if n < P3_MIN:
        return f"too few to judge ({n} banned, fewer than {P3_MIN})"
    return "held" if P3_LO <= k / n <= P3_HI else "missed"


def load_scores(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8", newline="")))
    by = {r["account"]: r for r in rows}
    if len(by) != len(rows):
        sys.exit("the scores file has a repeated account id")
    ranked = sorted(rows, key=lambda r: float(r["score"]), reverse=True)
    for k in (B1, A1, A5, B5):
        if len(ranked) > k and float(ranked[k - 1]["score"]) == float(ranked[k]["score"]):
            sys.exit(f"tie in score at rank {k}: stop, the deviation file says there is none")
    top = lambda k: {r["account"] for r in ranked[:k]}
    sets = {"A1": {a for a, r in by.items() if r["flag_1pct"] == "1"},
            "A5": {a for a, r in by.items() if r["flag_5pct"] == "1"},
            "B1": top(B1), "B5": top(B5)}
    for k, n in (("A1", A1), ("A5", A5)):
        if len(sets[k]) != n:
            sys.exit(f"the scores file flags {len(sets[k])} for {k}, the record says {n}")
    if sets["A1"] != top(A1) or sets["A5"] != top(A5):
        sys.exit("the flag columns are not the top scores: stop and report")
    if not sets["B1"] <= sets["A1"]:
        sys.exit("version B's 22 are not all among A's 42: stop and report")
    return by, sets


def load_cohort(path):
    names = [l.strip() for l in open(path, encoding="utf-8") if l.strip()]
    if len(names) != N_COHORT or len({n.lower() for n in names}) != N_COHORT:
        sys.exit(f"the cohort list has {len(names)} names ({len({n.lower() for n in names})} distinct), not {N_COHORT}")
    return names


def spellings(names, files):
    """{lowercase name: author spelling} from the history records score_fwd.py used (created_utc <= CUTOFF)."""
    want = {n.lower() for n in names}
    seen = {}
    for f in files:
        for r in C.iter_jsonl(f):
            a = r.get("author")
            if a and a.lower() in want and float(r.get("created_utc") or 0) <= CUTOFF:
                seen.setdefault(a.lower(), set()).add(a)
    if any(len(v) > 1 for v in seen.values()):
        sys.exit("an account appears under two spellings in the histories: stop and report")
    return {k: next(iter(v)) for k, v in seen.items()}


def read_window(files):
    """Listings inside the window, plus counts. Records at or after WIN_END are counted and not looked at."""
    keep, after, before, n, days, last_hour = [], 0, 0, 0, set(), False
    for r in bi.iter_records(files):
        try:
            t = float(r.get("created_utc"))
        except (TypeError, ValueError):
            continue
        n += 1
        if t >= WIN_END:
            after += 1
            continue
        if t < WIN_START:
            before += 1
            continue
        days.add(datetime.fromtimestamp(t, ET).strftime("%Y-%m-%d"))
        last_hour = last_hour or t >= WIN_END - 3600
        keep.append(r)
    want = {(datetime(2026, 11, 3) + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(28)}
    missing = sorted(want - days)
    if missing:
        sys.exit(f"the files do not cover every day from Nov 3 to Nov 30; no listing seen on: {', '.join(missing)}")
    # a pull ended an hour early (reddit_pull.py's -4 default in winter) still has every day; the final hour shows it.
    # Nov 2026 had at least 57 listings in every hour, 234 in the final one (review finding 5, checked Dec 2 2026).
    if not last_hour:
        sys.exit("no listing in the final hour before the window ends: the pull probably stopped an hour early "
                 "(re-pull with --utc-offset -5)")
    return keep, dict(listing_records_read=n, in_window=len(keep), before_nov3_skipped=before,
                      dec1_or_later_ignored_not_read=after)


def score(names, by, sets, latest, spell):
    ids = [C.H(spell.get(u.lower(), u)) for u in names]
    flair = {}
    for u, a in zip(names, ids):
        v = latest.get(u.lower())
        flair[a] = v[1] if v else None
    banned = {a for a in ids if flair[a] == "banned"}
    others = {}
    for a in ids:
        if flair[a] not in (None, "banned"):
            others[flair[a]] = others.get(flair[a], 0) + 1
    allids = set(ids)
    out = {"cohort": len(ids), "banned": len(banned), "listed_in_window_other_flair": dict(sorted(others.items())),
           "listed_in_window_any": sum(1 for a in ids if flair[a] is not None)}
    out["p1"] = dict(verdict=verdict_p1(len(banned)), rate=rate_text(len(banned), len(ids)))
    for v, k1, k5 in (("A", "A1", "A5"), ("B", "B1", "B5")):
        f = sets[k1]
        fb, fn = len(banned & f), len(f)
        ub, un = len(banned - f), len(allids - f)
        verd, ratio = verdict_p2(fb, fn, ub, un)
        out[f"p2_{v}"] = dict(flagged=fn, flagged_banned=fb, unflagged=un, unflagged_banned=ub,
                              flagged_rate=rate_text(fb, fn), unflagged_rate=rate_text(ub, un),
                              ratio=("unbounded" if ratio == math.inf else ratio), verdict=verd)
        k = len(banned & sets[k5])
        out[f"p3_{v}"] = dict(above_5pct=len(sets[k5]), banned=len(banned), banned_above_5pct=k,
                              share=(rate_text(k, len(banned)) if banned else "no banned account"),
                              verdict=verdict_p3(k, len(banned)))
    read = sorted((u for u, a in zip(names, ids) if a in sets["A1"] and a not in banned), key=str.lower)
    in_b = {u for u, a in zip(names, ids) if a in sets["B1"]}
    out["p5"] = dict(to_read_A=len(read), to_read_also_in_B=sum(1 for u in read if u in in_b),
                     verdict="pending the blind hand check")
    rows = [dict(username=u, account=a, flair=flair[a] or "", flag_A1=int(a in sets["A1"]), flag_A5=int(a in sets["A5"]),
                 top_B22=int(a in sets["B1"]), top_B108=int(a in sets["B5"]), score=by[a]["score"]) for u, a in zip(names, ids)]
    return out, rows, read, in_b


def draft(s, inputs):
    ratio = lambda r: "n/a" if r is None else r if isinstance(r, str) else f"{r:.1f}"
    p2 = lambda v: (f"{s[v]['verdict']}. Flagged {s[v]['flagged_rate']}; unflagged {s[v]['unflagged_rate']}; "
                    f"ratio {ratio(s[v]['ratio'])}.")
    p3 = lambda v: f"{s[v]['verdict']}. Banned accounts above the 5% threshold: {s[v]['share']}."
    o = s["listed_in_window_other_flair"]
    L = [
        "# Forward test: results",
        "",
        f"Written {time.strftime('%b %d, %Y, %H:%M')} (server clock, Eastern) from `scripts/fwd1/score_fwd1.py`, "
        "scored as fixed in `docs/forward-test-deviation-2026-11-28.md`. Predictions: `docs/forward-test-predictions.md`.",
        "",
        "## Outcome data",
        "",
        f"- Bot Bouncer posts pulled after Nov 30: {s['listings']['listing_records_read']} records read, "
        f"{s['listings']['in_window']} created Nov 3 00:00 ET - Dec 1 00:00 ET, "
        f"{s['listings']['dec1_or_later_ignored_not_read']} dated Dec 1 or later (not read: the second test's outcome), "
        f"{s['listings']['before_nov3_skipped']} before Nov 3 (skipped).",
        *[f"- input `{k}` sha256 `{v}`" for k, v in inputs.items()],
        f"- Cohort: {s['cohort']} accounts. Listed in the window: {s['listed_in_window_any']}; latest flair banned: "
        f"{s['banned']}; other flairs (not counted as banned): " + (", ".join(f"{k} {v}" for k, v in o.items()) or "none") + ".",
        "",
        "## Predictions",
        "",
        f"1. **{s['p1']['verdict']}** (registered). Banned by Nov 30: {s['p1']['rate']}; predicted 10-60 (0.5-3%).",
        "2. Registered: **unscorable (frozen file lost)**.",
        f"   - {DEV} version A (rebuilt thresholds, 42 flagged): {p2('p2_A')}",
        f"   - {DEV} version B (frozen counts, top 22): {p2('p2_B')}",
        "3. Registered: **unscorable (frozen file lost)**.",
        f"   - {DEV} version A (92 above the 5% threshold): {p3('p3_A')}",
        f"   - {DEV} version B (top 108): {p3('p3_B')}",
        "4. **held**, as recorded Nov 3 from the frozen file (22 flagged, 1.1%). For reference only, the rebuilt file "
        "flags 42 (2.1%).",
        "5. Registered: **unscorable (frozen file lost)**.",
        f"   - {DEV} pending the blind hand check of the {s['p5']['to_read_A']} accounts flagged under A that are not "
        f"banned ({s['p5']['to_read_also_in_B']} of them are in version B's 22). Held on the rebuilt file if at "
        "least a third are judged hijacked solicitation accounts. Added here as a dated addendum after the read.",
        "",
        "Every deviation line is second-best evidence (a refit made on day 26 of the window) and counts in no scorecard total.",
        "",
    ]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--join-check", action="store_true", help="check hashes and the cohort-scores join; read no listing")
    ap.add_argument("--out", default=os.path.join(C.DATA, "forward_test_1_dec1"))
    ap.add_argument("--cohort", default=COHORT)
    ap.add_argument("--scores", default=SCORES)
    ap.add_argument("--cohort-sha256", default=COHORT_SHA256)
    ap.add_argument("--scores-sha256", default=SCORES_SHA256)
    ap.add_argument("--histories", nargs=2, metavar=("POSTS_ZIP", "COMMENTS_ZIP"),
                    default=[os.path.join(HIST, "fwd_posts.zip"), os.path.join(HIST, "fwd_comments.zip")])
    ap.add_argument("--histories-sha256", nargs=2, default=[POSTS_SHA256, COMMENTS_SHA256])
    a = ap.parse_args()
    for p, want in ((a.cohort, a.cohort_sha256), (a.scores, a.scores_sha256), *zip(a.histories, a.histories_sha256)):
        got = sha256_file(p)
        if got != want:
            sys.exit(f"{os.path.basename(p)}: sha256 {got[:12]}... is not the recorded {want[:12]}...")
    names = load_cohort(a.cohort)
    by, sets = load_scores(a.scores)
    spell = spellings(names, a.histories)
    found = sum(1 for u in names if C.H(spell.get(u.lower(), u)) in by)
    if found != len(names) or len(by) != len(names):
        sys.exit(f"join failed: {found} of {len(names)} cohort ids are in the scores file ({len(by)} rows). "
                 "Wrong salt or wrong file: stop.")
    print(f"hashes match; {len(spell)}/{len(names)} names found in the histories; {found}/{len(names)} cohort accounts joined to the scores; A {len(sets['A1'])}/{len(sets['A5'])}, "
          f"B {len(sets['B1'])}/{len(sets['B5'])}, no tie at the cut ranks", flush=True)
    if a.join_check:
        return 0
    if not a.files:
        sys.exit("give the Bot Bouncer posts file(s) for Nov 3-30")
    keep, counts = read_window(a.files)
    latest, _ = bi.build_inventory(keep)
    s, rows, read, in_b = score(names, by, sets, latest, spell)
    s["listings"] = counts
    inputs = {os.path.basename(f): sha256_file(f) for f in a.files}
    inputs[os.path.basename(a.cohort)] = a.cohort_sha256
    inputs[os.path.basename(a.scores)] = a.scores_sha256
    for p, h in zip(a.histories, a.histories_sha256):
        inputs[os.path.basename(p)] = h
    s["inputs"] = inputs
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "fwd1_summary.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(s, fh, indent=1)
    with open(os.path.join(a.out, "fwd1_results_draft.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(draft(s, inputs))
    with open(os.path.join(a.out, "fwd1_outcomes_private.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    with open(os.path.join(a.out, "fwd1_handcheck_private.txt"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("".join(u + "\n" for u in read))
    with open(os.path.join(a.out, "fwd1_handcheck_key_private.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["username", "top_B22"])
        w.writerows([u, int(u in in_b)] for u in read)
    print(json.dumps({k: v for k, v in s.items() if k != "inputs"}, indent=1))
    print("wrote", os.path.join(a.out, "fwd1_results_draft.md"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
