#!/usr/bin/env python3
"""Second forward test, step 1: draw the accounts whose histories get pulled.

Candidates: every account with a post or comment in the 18 panel subs during Nov 17-23, 2026 (Eastern days), from
the weekly pull in reddit_pulls/nov17. Left out:
  - "[deleted]" and AutoModerator;
  - the 2,000 accounts of the first forward test;
  - every account in the model's study lists (insub, train, augpanel, septest, round4);
  - every account with a Bot Bouncer listing of any kind created before Nov 3, 2026.
The Bot Bouncer files read here are the four pulls that end before Nov 3. A file that ends on or after Nov 3 is
refused, and so is any listing dated Nov 3 or later: those are the first forward test's outcomes. Listings from
Nov 3 to Nov 30 are removed later, on Dec 1, by exclude_listed.py.

The candidates are sorted and 2,100 are drawn with seed 20261128; the file keeps the draw order. The cohort will be
the first 2,000 in that order that have a history and no listing before Dec 1.

Writes <data>/forward_test_2/users_to_pull_fwd2.txt (private) and draw_summary.json (counts only). Refuses to
overwrite an existing draw. Prints counts and the list's sha256, never a username.

Usage: python -I scripts/fwd2/draw_cohort.py
"""
import glob, json, os, random, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fwd2 as F
C = F.C
sys.path.insert(0, os.path.join(C.REPO, "scripts"))
import bb_inventory as bi  # noqa: E402

BB_PRE_NOV3 = ["bb_julaug/2026-07-01_to_2026-08-31/r_BotBouncer_posts_2026-07-01_to_2026-08-31.zip",
               "bb_pre_oct20/2026-09-01_to_2026-10-19/r_BotBouncer_posts_2026-09-01_to_2026-10-19.zip",
               "bb_oct20_27/2026-10-20_to_2026-10-27/r_BotBouncer_posts_2026-10-20_to_2026-10-27.zip",
               "bb_nov/2026-10-28_to_2026-11-02/r_BotBouncer_posts_2026-10-28_to_2026-11-02.zip"]


def listed_before_nov3():
    out = set()
    for rel in BB_PRE_NOV3:
        m = re.search(r"_to_(\d{4}-\d\d-\d\d)\.zip$", rel)
        assert m and m.group(1) < "2026-11-03", "refusing a Bot Bouncer file that ends on or after Nov 3"
        for r in bi.iter_records([os.path.join(C.DATA, "reddit_pulls", rel)]):
            assert float(r.get("created_utc") or 0) < F.OLD_TEST_START, "a listing dated Nov 3 or later was found; stop"
            u = bi.extract_username(r)
            if u:
                out.add(u.lower())
    return out


def main():
    if os.path.exists(F.USERS):
        sys.exit(f"the draw already exists ({F.sha256_file(F.USERS)}); not drawing again")
    os.makedirs(F.DIR, exist_ok=True)
    zips = sorted(glob.glob(os.path.join(F.WEEK_DIR, "**", "*.zip"), recursive=True))
    subs_seen, name = set(), {}
    for p in zips:
        for r in C.iter_jsonl(p):
            a = r.get("author")
            try:
                t = float(r.get("created_utc") or 0)
            except (TypeError, ValueError):
                continue
            s = str(r.get("subreddit") or "").lower()
            if a and a not in F.NOT_ACCOUNTS and F.WEEK_START <= t < F.WEEK_END and s in C.SUBS:
                name.setdefault(a.lower(), a)
                subs_seen.add(s)
    counts = {"week_zips": len(zips), "subs_with_items": len(subs_seen), "authors_week": len(name)}
    first = {u.lower() for u in C.read_names(os.path.join(C.DATA, "users_to_pull_fwd.txt"))}
    study = {u.lower() for k in C.LISTS for u in C.read_names(C.LISTS[k])}
    listed = listed_before_nov3()
    counts.update(in_first_forward_test=len(first & set(name)), in_study_lists=len(study & set(name)),
                  listed_before_nov3=len(listed & set(name)))
    cand = sorted(k for k in name if k not in first and k not in study and k not in listed)
    counts["candidates"] = len(cand)
    draw = random.Random(F.SEED).sample(cand, F.N_DRAW)
    with open(F.USERS, "w", encoding="utf-8", newline="\n") as fh:
        for k in draw:
            fh.write(name[k] + "\n")
    counts.update(drawn=len(draw), seed=F.SEED, list_sha256=F.sha256_file(F.USERS),
                  week=["2026-11-17", "2026-11-23"])
    json.dump(counts, open(os.path.join(F.DIR, "draw_summary.json"), "w"), indent=1)
    print(json.dumps(counts, indent=1))


if __name__ == "__main__":
    main()
